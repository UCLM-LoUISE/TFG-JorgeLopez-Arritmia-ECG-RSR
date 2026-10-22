"""#138: isolated future campaign, guarded by a separate GO per attempt.

Import/describe never read ECG or reserve. Shared immutable #120 ledger,
#127 spawn supervisor and #136 resource probes; no CPU scientific fallback.
"""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import time

import numpy as np
import torch

import classical_g2_workflow as workflow
from cost_protocol import validate_cost_record
from evaluation_guards import checked_path, digest_json, load_evaluation_contract, sha256_file
from fcn_costs import measure_inference_costs, build_cost_record
from fcn_data import load_metadata, load_amplitudes, load_smoke_train
from fcn_experiment import Guard, ignored, ledger_for, peak_rss, read_json, write_bytes, write_json
from fcn_model import (RELOAD_ATOL, RELOAD_RTOL, class_weights, configure_determinism,
                       make_optimizer, predict_from_logits, weighted_cross_entropy)
from sequence_experiment import (parent_environment, _worker_environment,
                                 validate_live_ledger, ensure_no_active_attempts)
from sequence_training import require_finite_tensors
from andreotti_model import build_model, prepare_windows
from andreotti_preregistration import (CONFIG_PATH, FAMILY, SHA, build_preregistration,
    implementation_identity, load_config, validate_authorization)
import andreotti_training as training

LEDGER = 'ml/reports/rhythm_v1/sprint09/attempts.json'
CAMPAIGN = 'ml/reports/rhythm_v1/issue138_campaign_v1'
GLOBAL_CAMPAIGN = Path(LEDGER).parent.as_posix()
SEAL_SCHEMA = 'rhythm_andreotti_seal/1.0.0'
PAYLOAD_SCHEMA = 'rhythm_andreotti_worker_result/1.0.0'
SMOKE_FILES = {'reports/smoke.json','models/smoke_artificial.pt','models/smoke_train.pt'}
FIT_FILES = {'reports/preparation.json','reports/curve.json','reports/fit_telemetry.json',
    'reports/selected_predictions.json','reports/reload_predictions.json',
    'reports/prebenchmark_summary.json','reports/costs.json','reports/cost_observations.json',
    'reports/summary.json','models/checkpoint.pt','models/executed_config.json'}


def scopes(root, config, kind):
    if kind not in ('smoke','screening'):
        raise ValueError('Only initial smoke or screening.')
    output={k:checked_path(root,v+'/'+config['attempt_ids'][kind]) for k,v in config['paths'].items()}
    output['campaign']=checked_path(root,GLOBAL_CAMPAIGN)
    ignored(Path(root),*output.values())
    return output


def artifact(output,name):
    part,filename=name.split('/',1)
    if part not in ('reports','models') or '/' in filename or filename in ('','.','..'):
        raise PermissionError('Artifact outside this attempt.')
    path=output[part]/filename
    if path!=path.resolve():
        raise PermissionError('Artifact symlink/alias rejected.')
    return path


def read_authorization(root,relative,config,impl,kind):
    if not isinstance(relative,str) or not relative.startswith(CAMPAIGN+'/authorizations/'):
        raise PermissionError('Private external individual authorization required.')
    path=checked_path(root,relative)
    if path.suffix!='.json':
        raise PermissionError('Authorization must be strict JSON.')
    ignored(Path(root),path)
    auth=read_json(path)
    validate_authorization(auth,config,impl,kind)
    return auth,sha256_file(path)


def check_reload(saved, predictions, scores, reasons):
    return training.compare_reload(predictions, scores, reasons, saved)


class _UnreservedAttempt:
    """Entry guard only; all persistence, quotas and transitions stay historical."""

    def __init__(self, ledger, attempt):
        self.ledger, self.attempt = ledger, attempt
        self.path = ledger.path
        self.reserved_here = False
        self.reservation_called = False

    def read(self):
        data = self.ledger.read()
        if not self.reserved_here and any(e['attempt_id'] == self.attempt for e in data['events']):
            raise RuntimeError('Attempt ID already exists; no automatic recovery.')
        return data

    def reserve(self, attempt, preregistration):
        if attempt != self.attempt or self.reservation_called:
            raise RuntimeError('Only one reservation of the authorized attempt is permitted.')
        self.read()
        self.reservation_called = True
        result = self.ledger.reserve(attempt, preregistration)
        self.reserved_here = True
        return result

    def transition(self, attempt, state, **kwargs):
        if attempt != self.attempt or not self.reserved_here:
            raise RuntimeError('No transition without this call\'s successful reservation.')
        return self.ledger.transition(attempt, state, **kwargs)


def _preflight_snapshot(output):
    """Recognize only an immutable seal and historical pre-reservation observations."""
    snapshot = {}
    for part in ('reports', 'models'):
        directory = output[part]
        if directory.is_symlink() or not directory.is_dir() or directory != directory.resolve():
            raise RuntimeError('Existing scientific destination is not a complete unreserved preflight.')
        for path in sorted(directory.iterdir()):
            if (part != 'reports' or path.is_symlink() or not path.is_file()
                or path != path.resolve()
                or not (path.name == 'attempt_seal.json' or path.name == 'resource_precheck.json'
                        or re.fullmatch(r'resource_precheck_[0-9]{6}\.json', path.name))):
                raise RuntimeError('Existing scientific destination contains unrecognized evidence.')
            snapshot[part + '/' + path.name] = sha256_file(path)
    if 'reports/attempt_seal.json' not in snapshot:
        raise RuntimeError('Existing scientific destination lacks its immutable seal.')
    # The historical supervisor validates the contents and SHA chain of every
    # recognized resource observation under the common mutex before reserving.
    return snapshot


def _prepare_preflight(output, candidate):
    """Continue only a never-reserved preflight; never rewrite its evidence."""
    path = output['reports'] / 'attempt_seal.json'
    existing = any(output[k].exists() or output[k].is_symlink() for k in ('reports', 'models'))
    if existing:
        snapshot = _preflight_snapshot(output)
        sealed = read_json(path)
        if (not isinstance(sealed, dict) or set(sealed) != set(candidate)
            or not isinstance(sealed.get('parent_diagnostics'), dict)
            or sealed['parent_diagnostics'].get('gpu_uuid') != candidate['parent_diagnostics']['gpu_uuid']
            or digest_json({k:v for k,v in sealed.items() if k != 'parent_diagnostics'})
               != digest_json({k:v for k,v in candidate.items() if k != 'parent_diagnostics'})):
            raise RuntimeError('Unreserved preflight identity changed; manual review required.')
        # Keep the original RAM/VRAM/PID observations byte for byte. Fresh
        # resource gates apply independently; a new observation is not a new seal.
        if _preflight_snapshot(output) != snapshot:
            raise RuntimeError('Unreserved preflight evidence changed during inspection.')
    else:
        for part in ('reports', 'models'):
            output[part].mkdir(parents=True, exist_ok=False)
        workflow.create_json(path, candidate)
        sealed, snapshot = candidate, _preflight_snapshot(output)
    return sealed, snapshot['reports/attempt_seal.json'], snapshot


def validate_fit_evidence(output, seal, rows, saved, metrics, early, pre, summary, preparation):
    """Reconcile persisted fit metadata without opening amplitudes or loading weights.

    Hashes alone cannot establish coherence between re-hashed JSON artifacts.
    Rebuild population accounting, class weights and checkpoint selection from
    the authorized rows and retained masks/curve before accepting completion.
    """
    config, implementation = seal['config'], seal['implementation']
    training._identities(config, implementation)
    expected_preparation = {
        'schema': training.PREPARATION_SCHEMA, 'family': FAMILY, 'fixture': False,
        'method': 'window_zscore_float64_ddof0_to_float32',
        'training_policy': 'record_exclusions_fit_valid_effective_train_only',
        'validation_policy': 'all_original_ids_unavailable_with_reason',
    }
    if (not isinstance(preparation, dict)
        or any(type(preparation.get(k)) is not type(v) or preparation[k] != v
               for k, v in expected_preparation.items())
        or set(preparation) != set(expected_preparation) | {'partitions', 'effective_train_class_weights'}
        or not isinstance(preparation['partitions'], dict)
        or set(preparation['partitions']) != {'train', 'validation'}):
        raise ValueError('Preparation schema, method or fixture marker mismatch.')
    effective = {}
    reasons_allowed = {'invalid_length', 'input_nonfinite', 'sigma_nonfinite',
                       'sigma_zero', 'normalized_or_cast_output_nonfinite'}
    for split in ('train', 'validation'):
        original = rows[split]
        part = preparation['partitions'][split]
        if not isinstance(part, dict):
            raise ValueError('Preparation partition must be an object.')
        mask, reasons = part.get('valid_mask'), part.get('reasons')
        if (not isinstance(mask, list) or len(mask) != len(original)
            or any(type(valid) is not bool for valid in mask)
            or not isinstance(reasons, list) or len(reasons) != len(mask)
            or any((reason is not None if valid else reason not in reasons_allowed)
                   for valid, reason in zip(mask, reasons))):
            raise ValueError('Preparation mask/reasons inconsistent with original population.')
        effective[split] = [row for row, valid in zip(original, mask) if valid]
        try:
            support = training.validate_effective_support(original, np.asarray(mask, dtype=np.bool_), split)
        except RuntimeError as error:
            raise ValueError('Persisted fit violates effective support gate.') from error
        expected = {'original_rows_sha256': digest_json(original), 'original_windows': len(original),
            'original_window_ids': [r['window_id'] for r in original],
            'effective_rows_sha256': digest_json(effective[split]),
            'effective_windows': len(effective[split]),
            'effective_by_class': {str(label): sum(r['target_class'] == label for r in effective[split])
                                   for label in (0, 1)},
            'effective_support': support, 'valid_mask': mask, 'reasons': reasons,
            'excluded': [{'window_id': r['window_id'], 'group_id': r['group_id'],
                          'target_class': r['target_class'], 'reason': reason}
                         for r, valid, reason in zip(original, mask, reasons) if not valid]}
        if digest_json(part) != digest_json(expected):
            raise ValueError('Preparation counts, population identities or exclusions changed.')
    if ({r['window_id'] for r in rows['train']} & {r['window_id'] for r in rows['validation']}
        or {r['group_id'] for r in rows['train']} & {r['group_id'] for r in rows['validation']}):
        raise ValueError('Persisted training/validation populations overlap.')
    weights = class_weights(np.asarray([r['target_class'] for r in effective['train']])).tolist()
    if digest_json(preparation['effective_train_class_weights']) != digest_json(weights):
        raise ValueError('Class weights are not derived exclusively from effective train.')
    validation_part = preparation['partitions']['validation']
    if (saved['reasons'] != validation_part['reasons']
        or [p != 'unavailable' for p in saved['predictions']] != validation_part['valid_mask']):
        raise ValueError('Validation predictions do not preserve preparation availability.')
    prep_sha = sha256_file(output['reports'] / 'preparation.json')
    exact = {'schema': training.FIT_SCHEMA, 'family': FAMILY, 'fixture': False,
        'state': 'FIT_FINISHED_NOT_CAMPAIGN_COMPLETED', 'cost_status': 'NOT_MEASURED',
        'config_hash': config['config_hash'], 'implementation_hash': implementation['sha256'],
        'boundary': 'epoch_loop_including_training_validation_selection_before_reload_and_costs',
        'class_weights': weights, 'train_rows_sha256': digest_json(rows['train']),
        'effective_train_rows_sha256': digest_json(effective['train']),
        'preparation_sha256': prep_sha, 'original_train_windows': len(rows['train']),
        'effective_train_windows': len(effective['train'])}
    if (not isinstance(early, dict)
        or any(type(early.get(k)) is not type(v) or digest_json(early[k]) != digest_json(v)
               for k, v in exact.items())
        or saved.get('preparation_sha256') != prep_sha):
        raise ValueError('Fit telemetry identity, population, weights or provenance mismatch.')
    for key, part, name in (
        ('checkpoint_sha256', 'models', 'checkpoint.pt'),
        ('selected_predictions_sha256', 'reports', 'selected_predictions.json'),
        ('curve_sha256', 'reports', 'curve.json'),
    ):
        if early.get(key) != sha256_file(output[part] / name):
            raise ValueError('Early fit artifact hash mismatch: ' + key)
    if read_json(output['models'] / 'executed_config.json') != config:
        raise ValueError('Executed configuration differs from sealed recipe.')

    def nonnegative(value):
        return type(value) in (int, float) and np.isfinite(value) and value >= 0

    phases = early.get('phase_times')
    if (not nonnegative(early.get('fit_wall_seconds'))
        or not nonnegative(early.get('preparation_seconds_before_fit'))
        or not isinstance(phases, dict)
        or set(phases) != {'training_seconds', 'validation_seconds', 'selection_seconds'}
        or any(not nonnegative(value) for value in phases.values())
        or sum(phases.values()) > early['fit_wall_seconds'] + 1e-6
        or any(type(early.get(key)) is not int or early[key] < 0 for key in
               ('peak_rss_bytes', 'peak_cuda_allocated_bytes', 'peak_cuda_reserved_bytes'))
        or early['peak_cuda_allocated_bytes'] > early['peak_cuda_reserved_bytes']):
        raise ValueError('Persisted fit timings/resources are inconsistent.')
    curve = read_json(output['reports'] / 'curve.json')
    if not isinstance(curve, list) or not 1 <= len(curve) <= config['training']['max_epochs']:
        raise ValueError('Fit curve epoch budget invalid.')
    selector = training.EarlyStopping(config['training']['patience'])
    stop = False
    expected_counts = [sum(r['target_class'] == label for r in rows['validation']) for label in (0, 1)]
    for epoch, point in enumerate(curve, 1):
        if (not isinstance(point, dict) or type(point.get('epoch')) is not int
            or point['epoch'] != epoch or not nonnegative(point.get('train_weighted_loss'))
            or not nonnegative(point.get('validation_macro_f1')) or point['validation_macro_f1'] > 1):
            raise ValueError('Fit curve has invalid loss, metric or epoch.')
        confusion = point.get('validation_confusion')
        if (not isinstance(confusion, list) or len(confusion) != 2
            or any(not isinstance(row, list) or len(row) != 3
                   or any(type(value) is not int or value < 0 for value in row)
                   or sum(row) != expected_counts[index] for index, row in enumerate(confusion))):
            raise ValueError('Curve confusion matrix loses operational denominators.')
        improved, stop = selector.update(epoch, point['validation_macro_f1'])
        if (type(point.get('improved')) is not bool or point['improved'] != improved
            or type(point.get('patience_counter')) is not int or point['patience_counter'] != selector.bad
            or stop and epoch != len(curve)):
            raise ValueError('Curve violates first maximum or early-stopping decision.')
    expected_stop = 'patience_8' if stop else 'max_epochs'
    if (not stop and len(curve) != config['training']['max_epochs']
        or type(early.get('epochs')) is not int or early['epochs'] != len(curve)
        or type(early.get('best_epoch')) is not int or early['best_epoch'] != selector.best_epoch
        or early.get('best_macro_f1') != selector.best or early.get('stop_reason') != expected_stop
        or metrics['macro_f1'] != selector.best
        or curve[selector.best_epoch - 1]['validation_confusion'] != metrics['confusion_matrix']):
        raise ValueError('Persisted checkpoint selection/stop does not match the curve.')
    common = ('best_epoch', 'best_macro_f1', 'epochs', 'stop_reason', 'phase_times', 'class_weights',
              'fit_wall_seconds', 'preparation_seconds_before_fit', 'train_rows_sha256',
              'effective_train_rows_sha256', 'preparation_sha256', 'effective_train_windows',
              'original_train_windows')
    for report in (pre, summary):
        if (any(report.get(k) != early[k] for k in common)
            or report.get('metrics') != metrics
            or report.get('fit_telemetry_sha256') != sha256_file(output['reports'] / 'fit_telemetry.json')
            or report.get('test_access') != 'NONE'
            or report.get('historical_comparison') != 'NOT_PERFORMED_BY_RUNNER'
            or not nonnegative(report.get('loading_data_seconds'))):
            raise ValueError('Summary does not preserve the preceding fit evidence.')
    if (pre.get('cost_status') != 'NOT_MEASURED' or summary.get('cost_status') != 'MEASURED'
        or summary.get('scientific_issue_closed') is not False):
        raise ValueError('Completion/cost status cannot rewrite the prebenchmark evidence.')


def validate_result(root,output,seal,seal_sha,payload):
    kind=seal['kind']
    expected=SMOKE_FILES if kind=='smoke' else FIT_FILES
    exact={'schema':PAYLOAD_SCHEMA,'family':FAMILY,'kind':kind,
           'attempt_id':seal['attempt_id'],'seal_sha256':seal_sha}
    if (not isinstance(payload,dict) or set(payload)!=set(exact)|{'artifacts'}
        or any(payload[k]!=v for k,v in exact.items())
        or not isinstance(payload['artifacts'],dict) or set(payload['artifacts'])!=expected):
        raise ValueError('Wrong attempt artifact manifest.')
    for name,sha in payload['artifacts'].items():
        if not isinstance(sha,str) or not SHA.fullmatch(sha) or sha256_file(artifact(output,name))!=sha:
            raise ValueError('Artifact hash mismatch: '+name)
    if kind=='smoke':
        smoke=read_json(output['reports']/'smoke.json')
        if (smoke.get('status')!='PASS' or smoke.get('family')!=FAMILY
            or smoke.get('cases')!=['artificial','fixed_train_minibatch']
            or smoke.get('optimizer_steps')!=2 or smoke.get('reload_classes_exact') is not True):
            raise ValueError('Smoke evidence incomplete.')
        return
    contract,rows=load_metadata(root)
    saved=read_json(output['reports']/'selected_predictions.json')
    reload=read_json(output['reports']/'reload_predictions.json')
    summary=read_json(output['reports']/'summary.json')
    early=read_json(output['reports']/'fit_telemetry.json')
    pre=read_json(output['reports']/'prebenchmark_summary.json')
    preparation=read_json(output['reports']/'preparation.json')
    if saved['ids']!=[r['window_id'] for r in rows['validation']] or reload['ids']!=saved['ids']:
        raise ValueError('Validation IDs changed.')
    metrics=training.evaluate(rows['validation'],saved['predictions'],saved['scores'],
        contract['evaluation_identity'],reasons=saved['reasons'])
    training.evaluate(rows['validation'],reload['predictions'],reload['scores'],
        contract['evaluation_identity'],reasons=reload['reasons'])
    check_reload(saved,reload['predictions'],reload['scores'],reload['reasons'])
    if saved['metrics'] != metrics:
        raise ValueError('Persisted metrics differ from operational evaluation.')
    validate_fit_evidence(output, seal, rows, saved, metrics, early, pre, summary, preparation)
    costs=read_json(output['reports']/'costs.json')
    validate_cost_record(costs,contract['cost_policy'])
    observations=read_json(output['reports']/'cost_observations.json')
    validate_cost_evidence(costs, observations, contract['cost_policy'], early['fit_wall_seconds'])
    if summary.get('historical_comparison')!='NOT_PERFORMED_BY_RUNNER':
        raise ValueError('Historical comparison must not be invented.')


def matching_smoke(root,config,impl):
    output=scopes(root,config,'smoke')
    path=output['reports']/'attempt_seal.json'
    if not path.is_file():
        raise RuntimeError('BLOCKED_MATCHING_SMOKE_REQUIRED')
    seal=read_json(path)
    if (seal.get('schema')!=SEAL_SCHEMA or seal.get('family')!=FAMILY
        or seal.get('config')!=config or seal.get('implementation')!=impl
        or seal.get('kind')!='smoke' or seal.get('attempt_id')!=config['attempt_ids']['smoke']):
        raise RuntimeError('BLOCKED_SMOKE_IDENTITY')
    validate_authorization(seal['authorization'],config,impl,'smoke')
    ledger=ledger_for(root,load_evaluation_contract(root))
    event=workflow.attempt_state(ledger,seal['attempt_id'])
    if not event or event['state']!='COMPLETED':
        raise RuntimeError('BLOCKED_SMOKE_NOT_COMPLETED')
    result=workflow.reconcile(ledger,output['reports'],seal['attempt_id'],
        lambda _p,payload:validate_result(root,output,seal,sha256_file(path),payload))
    if result['state']!='COMPLETED':
        raise RuntimeError('BLOCKED_SMOKE_NOT_COMPLETED')
    return seal


def execute(root,kind,authorization,ledger_sha256):
    root=Path(root).absolute()
    if kind not in ('smoke','screening'):
        raise ValueError('Unknown attempt; no retries.')
    config,impl=load_config(root),implementation_identity(root)
    auth,auth_sha=read_authorization(root,authorization,config,impl,kind)
    if ledger_sha256!=auth['ledger_sha256']:
        raise PermissionError('CLI ledger must match individual GO.')
    validate_live_ledger(root,ledger_sha256)
    contract,rows=load_metadata(root)
    if contract.get('future_ledger_path')!=LEDGER:
        raise PermissionError('Noncanonical ledger.')
    environment,diagnostics=parent_environment(config)
    prereg=build_preregistration(config,contract,rows,impl,environment,kind)
    output=scopes(root,config,kind)
    ledger=ledger_for(root,contract)
    attempt=config['attempt_ids'][kind]
    if workflow.attempt_state(ledger,attempt) is not None:
        raise RuntimeError('Attempt ID already exists; never train again.')
    if kind=='screening':
        previous=matching_smoke(root,config,impl)
        if previous['preregistration']['population_sha256']!=prereg['population_sha256']:
            raise RuntimeError('Smoke population differs.')
    seal={'schema':SEAL_SCHEMA,'family':FAMILY,'kind':kind,'attempt_id':attempt,
          'config':config,'implementation':impl,'authorization':auth,'authorization_sha256':auth_sha,
          'preregistration':prereg,'parent_environment':environment,'parent_diagnostics':diagnostics}
    path=output['reports']/'attempt_seal.json'
    seal,seal_sha,snapshot=_prepare_preflight(output,seal)
    def before_reserve():
        validate_live_ledger(root,ledger_sha256)
        ensure_no_active_attempts(ledger,attempt)
        if workflow.attempt_state(ledger,attempt) is not None:
            raise RuntimeError('Attempt ID already exists; no automatic recovery.')
        if implementation_identity(root)!=impl or load_config(root)!=config:
            raise RuntimeError('Code/recipe changed before reservation.')
        if read_authorization(root,authorization,config,impl,kind)!=(auth,auth_sha):
            raise PermissionError('Authorization changed before reservation.')
        if _preflight_snapshot(output)!=snapshot:
            raise RuntimeError('Unreserved preflight evidence changed before reservation.')
        fresh_environment,fresh_diagnostics=parent_environment(config)
        if (fresh_diagnostics.get('gpu_uuid') != diagnostics['gpu_uuid']
            or fresh_environment != environment):
            raise RuntimeError('GPU UUID/environment changed before reservation.')
        if kind=='screening':
            matching_smoke(root,config,impl)
    return workflow.run_attempt(_UnreservedAttempt(ledger,attempt),output['campaign'],output['reports'],attempt,prereg,
        worker,(str(root),kind,authorization,seal_sha),
        lambda _p,payload:validate_result(root,output,seal,seal_sha,payload),
        limits=config['resources'],expected_ledger_sha=ledger_sha256,prerequisite=before_reserve)


def smoke(root,config,impl,contract,rows,output,guard):
    real=load_smoke_train(root,contract,rows,16)
    # No replacement of an invalid fixed ID by another train example.
    _,mask,reasons=prepare_windows(real)
    if not mask.all():
        write_json(output['reports']/'smoke_preparation_failure.json',
                   {'ids':[r['window_id'] for r in rows['train'][:16]],'reasons':reasons})
        raise ValueError('Fixed smoke train minibatch unavailable; no imputation or substitution.')
    synthetic=np.sin(np.arange(16*3600,dtype=np.float64).reshape(16,3600,1)/17.)
    cases=[('artificial',synthetic,np.arange(16)%2,class_weights(np.arange(16)%2)),
        ('train',real,np.asarray([r['target_class'] for r in rows['train'][:16]]),
         class_weights(np.asarray([r['target_class'] for r in rows['train']])))]
    checks=[]
    for name,raw,labels,weights in cases:
        configure_determinism(seed=42,threads=4,cuda=True)
        model=build_model(config).to('cuda:0')
        opt=make_optimizer(model)
        x,valid,reasons=prepare_windows(raw)
        if not valid.all():
            raise ValueError('Invalid smoke input.')
        model.train()
        opt.zero_grad(set_to_none=True)
        guard.check()
        loss=weighted_cross_entropy(model(torch.from_numpy(x).to('cuda:0')),
                                    torch.as_tensor(labels,dtype=torch.int64,device='cuda:0'),weights)
        require_finite_tensors([loss],'Nonfinite smoke loss.')
        loss.backward()
        require_finite_tensors((p.grad for p in model.parameters() if p.grad is not None),'Nonfinite smoke gradients.')
        opt.step()
        require_finite_tensors(model.state_dict().values(),'Nonfinite smoke state.')
        pred,scores,reasons=training.infer_batches(model,raw,16,'cuda:0',guard)
        rowsha=digest_json(rows['train'][:16] if name=='train' else {'fabricated':'sine16'})
        preparation_sha=digest_json({'case':name,'mask':valid.tolist(),'reasons':reasons})
        path=output['models']/('smoke_'+name+'.pt')
        write_bytes(path,training.checkpoint_bytes(model,config,impl,weights,1,rowsha,
            effective_train_rows_sha256=rowsha,preparation_sha256=preparation_sha))
        restored,_=training.load_checkpoint(path,config,impl,expected_epoch=1,expected_weights=weights,
            train_rows_sha256=rowsha,effective_train_rows_sha256=rowsha,preparation_sha256=preparation_sha)
        after=training.infer_batches(restored.to('cuda:0'),raw,16,'cuda:0',guard)
        check_reload({'predictions':pred,'scores':scores,'reasons':reasons},*after)
        checks.append({'case':name,'weighted_loss':float(loss.detach().cpu()),
                       'class_weights':weights.tolist(),'reload_classes_exact':True})
        del model,opt,restored
        guard.check()
    write_json(output['reports']/'smoke.json',{'status':'PASS','family':FAMILY,
        'cases':['artificial','fixed_train_minibatch'],'optimizer_steps':2,
        'reload_classes_exact':True,'checks':checks,
        'balance_scope':'synthetic_labels_or_full_frozen_train_metadata_for_technical_smoke',
        'evaluation':'TECHNICAL_ONLY_NO_SCIENTIFIC_METRICS'})


def cost_provenance(record):
    """Only textual method attribution of immutable FCN cost helper."""
    result=deepcopy(record)
    def visit(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if key in ('source','reason') and isinstance(item,str) and 'FCN' in item:
                    replacements={'reserved_FCN_fit_wall':'reserved_Andreotti_fit_wall',
                        'FCN_parameter_inventory':'Andreotti_parameter_inventory',
                        'explicit_FCN_artifact_inventory':'explicit_Andreotti_artifact_inventory',
                        'La FCN recibe solo amplitudes.':'Andreotti recibe solo amplitudes.'}
                    if item in replacements:
                        value[key]=replacements[item]
                    elif item.endswith(' during FCN cost observation'):
                        value[key]=item.replace(' during FCN cost observation',' during Andreotti cost observation')
                    else:
                        raise ValueError('Unknown inherited cost attribution.')
                else:
                    visit(item)
        elif isinstance(value,list):
            for item in value: visit(item)
    visit(result)
    return result



def validate_cost_evidence(costs, observations, policy, fit_seconds):
    """Rebuild #120 arithmetic from persisted observations, never a prediction."""
    if not isinstance(observations,dict) or set(observations)!={'warmups','measurements'}:
        raise ValueError('Cost observations schema mismatch.')
    validate_cost_record(costs,policy)
    resources=costs['resources']
    rebuilt=build_cost_record(policy=policy,observations=observations['measurements'],
        warmup_observations=observations['warmups'],environment=costs['environment'],
        artifacts=costs['artifacts'],fit_wall_seconds=fit_seconds,
        peak_rss_bytes=resources['process_peak_RSS_bytes']['value'],
        peak_cuda_allocated_bytes=resources['cuda_peak_allocated_bytes']['value'],
        peak_cuda_reserved_bytes=resources['cuda_peak_reserved_bytes']['value'],
        parameter_counts={key:value['value'] for key,value in costs['parameters'].items()},
        execution_context=costs['execution_context'])
    if costs['status']!='MEASURED' or costs!=cost_provenance(rebuilt):
        raise ValueError('Cost record differs from persisted measurements/fit telemetry.')


def benchmark(root,config,impl,contract,rows,output,model,validation,summary,environment,guard):
    def one(raw):
        guard.check()
        start=time.perf_counter()
        x,mask,reasons=prepare_windows(raw[np.newaxis,...])
        prep=time.perf_counter()-start
        if not mask[0]:
            return 'unavailable',None,{'preparation_wall_seconds':prep,
                                      'transfer_wall_seconds':0.,'model_wall_seconds':0.}
        torch.cuda.synchronize()
        start=time.perf_counter()
        tensor=torch.from_numpy(x).to('cuda:0')
        torch.cuda.synchronize()
        transfer=time.perf_counter()-start
        start=time.perf_counter()
        with torch.inference_mode():
            predicted,probability=predict_from_logits(model(tensor))
        torch.cuda.synchronize()
        inference=time.perf_counter()-start
        start=time.perf_counter()
        prediction=int(predicted.cpu().item()); score=float(probability[0,1].cpu())
        torch.cuda.synchronize()
        transfer+=time.perf_counter()-start
        guard.check()
        return prediction,score,{'preparation_wall_seconds':prep,'transfer_wall_seconds':transfer,
                                 'model_wall_seconds':inference}
    artifacts=[{'path':(output['models']/name).relative_to(root).as_posix(),'format':fmt,'role':role}
        for name,fmt,role in (('checkpoint.pt','torch_state_dict','model'),('executed_config.json','json','recipe'))]
    artifacts += [{'path':CONFIG_PATH,'format':'json','role':'recipe'}]
    artifacts += [{'path':name,'format':'python' if name.endswith('.py') else 'json',
                   'role':'implementation' if name.endswith('.py') else 'recipe'}
                  for name in impl['files'] if name != CONFIG_PATH]
    costs,observations=measure_inference_costs(policy=contract['cost_policy'],validation_rows=rows['validation'],
        windows=validation,predict_one=one,environment=environment,artifact_paths=artifacts,root=root,
        fit_wall_seconds=summary['fit_wall_seconds'],peak_rss_bytes=peak_rss(),
        peak_cuda_allocated_bytes=torch.cuda.max_memory_allocated(),peak_cuda_reserved_bytes=torch.cuda.max_memory_reserved(),
        parameter_counts={'total':sum(p.numel() for p in model.parameters()),
                          'trainable':sum(p.numel() for p in model.parameters() if p.requires_grad)},
        synchronize=torch.cuda.synchronize,execution_context={'method_id':FAMILY,'backend':'pytorch',
            'device_type':'cuda','uses_g1':False,'uses_g2':False,'uses_host_device_transfer':True,
            'parameter_count_policy':'COUNTED'})
    costs=cost_provenance(costs)
    validate_cost_record(costs,contract['cost_policy'])
    write_json(output['reports']/'costs.json',costs)
    write_json(output['reports']/'cost_observations.json',observations)
    if costs['status']!='MEASURED':
        raise RuntimeError('Partial costs preserved, no retry/refit.')
    return costs


def screening(root,config,impl,contract,rows,output,guard,environment,diagnostics):
    start=time.perf_counter()
    x=load_amplitudes(root,contract,rows,'train')
    validation=load_amplitudes(root,contract,rows,'validation')
    loading=time.perf_counter()-start
    configure_determinism(seed=42,threads=4,cuda=True)
    torch.cuda.reset_peak_memory_stats()
    model=build_model(config).to('cuda:0')
    opt=make_optimizer(model)
    trainsha=digest_json(rows['train'])
    summary=training.train_epochs(model,opt,x,[r['target_class'] for r in rows['train']],
        validation,rows['validation'],config,impl,contract['evaluation_identity'],output['reports'],
        device='cuda:0',guard=guard,train_rows=rows['train'],train_rows_sha256=trainsha,
        checkpoint_directory=output['models'])
    # train_epochs already persisted measured fit times BEFORE reload/benchmark.
    del model,opt
    model,_=training.load_checkpoint(output['models']/'checkpoint.pt',config,impl,
        expected_epoch=summary['best_epoch'],expected_weights=summary['class_weights'],
        train_rows_sha256=trainsha,effective_train_rows_sha256=summary['effective_train_rows_sha256'],
        preparation_sha256=summary['preparation_sha256'])
    model=model.to('cuda:0'); model.eval()
    before={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
    saved=read_json(output['reports']/'selected_predictions.json')
    pred,scores,reasons=training.infer_batches(model,validation,16,'cuda:0',guard)
    difference=check_reload(saved,pred,scores,reasons)
    # Validate reload independently, while keeping the selected scores canonical.
    # A permitted reload drift must not change the persisted scientific report.
    training.evaluate(rows['validation'],pred,scores,contract['evaluation_identity'],reasons=reasons)
    metrics=training.evaluate(rows['validation'],saved['predictions'],saved['scores'],
        contract['evaluation_identity'],reasons=saved['reasons'])
    if metrics != saved['metrics']:
        raise ValueError('Selected predictions disagree with their scientific metrics.')
    write_json(output['reports']/'reload_predictions.json',{'ids':saved['ids'],'predictions':pred,
        'scores':scores,'reasons':reasons,'classes_exact':True,
        'maximum_score_absolute_difference':difference,'tolerance':{'atol':RELOAD_ATOL,'rtol':RELOAD_RTOL}})
    write_json(output['models']/'executed_config.json',config)
    pre={**summary,'metrics':metrics,'loading_data_seconds':loading,
        'fit_telemetry_sha256':sha256_file(output['reports']/'fit_telemetry.json'),
        'worker_diagnostics':diagnostics,'cost_status':'NOT_MEASURED',
        'historical_comparison':'NOT_PERFORMED_BY_RUNNER','test_access':'NONE'}
    write_json(output['reports']/'prebenchmark_summary.json',pre)
    costs=benchmark(root,config,impl,contract,rows,output,model,validation,summary,environment,guard)
    if any(not torch.equal(v,model.state_dict()[k].detach().cpu()) for k,v in before.items()):
        raise ValueError('Inference changed model state.')
    write_json(output['reports']/'summary.json',{**pre,'cost_status':costs['status'],
                                               'scientific_issue_closed':False})


def worker(directory,root,kind,authorization,expected_seal_sha):
    root=Path(root)
    config,impl=load_config(root),implementation_identity(root)
    auth,auth_sha=read_authorization(root,authorization,config,impl,kind)
    output=scopes(root,config,kind)
    path=output['reports']/'attempt_seal.json'
    seal=read_json(path)
    if (Path(directory)!=output['reports'] or sha256_file(path)!=expected_seal_sha
        or seal.get('schema')!=SEAL_SCHEMA or seal.get('family')!=FAMILY or seal.get('kind')!=kind
        or seal.get('attempt_id')!=config['attempt_ids'][kind] or seal.get('config')!=config
        or seal.get('implementation')!=impl or seal.get('authorization')!=auth
        or seal.get('authorization_sha256')!=auth_sha):
        raise PermissionError('Worker seal does not match immutable authority.')
    contract,rows=load_metadata(root)
    ledger=ledger_for(root,contract)
    events=[e for e in ledger.read()['events'] if e['attempt_id']==seal['attempt_id']]
    if (not events or events[-1]['state']!='STARTED'
        or len([e for e in events if e['state']=='RESERVED'])!=1
        or events[0]['preregistration']!=seal['preregistration']):
        raise PermissionError('Worker needs unique STARTED reservation.')
    environment,diagnostics=_worker_environment(config)
    if (diagnostics.get('gpu_uuid')!=seal['parent_diagnostics']['gpu_uuid']
        or environment['gpu_model']!=seal['parent_environment']['gpu_model']
        or environment['libraries']!=seal['parent_environment']['libraries']
        or build_preregistration(config,contract,rows,impl,environment,kind)!=seal['preregistration']):
        raise ValueError('Worker population/environment changed.')
    if (implementation_identity(root)!=impl or load_config(root)!=config
        or read_authorization(root,authorization,config,impl,kind)!=(auth,auth_sha)):
        raise RuntimeError('Identity changed before amplitudes.')
    guard=Guard(config['resources']['maximum_wall_seconds'],config['resources']['maximum_process_rss_bytes'])
    if kind=='smoke':
        smoke(root,config,impl,contract,rows,output,guard)
    else:
        matching_smoke(root,config,impl)
        screening(root,config,impl,contract,rows,output,guard,environment,diagnostics)
    guard.check()
    return {'schema':PAYLOAD_SCHEMA,'family':FAMILY,'kind':kind,'attempt_id':seal['attempt_id'],
            'seal_sha256':expected_seal_sha,'artifacts':{name:sha256_file(artifact(output,name))
                for name in sorted(SMOKE_FILES if kind=='smoke' else FIT_FILES)}}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kind',choices=('smoke','screening'))
    parser.add_argument('--authorization'); parser.add_argument('--ledger-sha256')
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--describe',action='store_true'); action.add_argument('--execute',action='store_true')
    args=parser.parse_args(argv)
    root=Path(__file__).resolve().parents[3]
    if args.execute:
        if not all((args.kind,args.authorization,args.ledger_sha256)):
            parser.error('Individual kind/authorization/ledger-sha256 required.')
        result=execute(root,args.kind,args.authorization,args.ledger_sha256)
    else:
        if any((args.kind,args.authorization,args.ledger_sha256)):
            parser.error('Description accepts no campaign arguments.')
        result={'state':'STATIC_DESCRIPTION_NOT_AUTHORIZATION_OR_ATTEMPT_COUNT',
                'config':load_config(root),'implementation':implementation_identity(root)}
    print(json.dumps(result,ensure_ascii=False,allow_nan=False,sort_keys=True))
    return (0 if result.get('state')=='COMPLETED' else 1) if args.execute else 0


if __name__=='__main__':
    raise SystemExit(main())
