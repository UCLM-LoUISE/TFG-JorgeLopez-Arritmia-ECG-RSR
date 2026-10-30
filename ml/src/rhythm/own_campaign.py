"""Prospective own-model campaign. No data, CUDA or weights opened on import.

This runner owns an independent, exclusive, durable budget. Historical ledgers
are only integrity references; failed/reserved attempts are never refunded.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import time

CONFIG = 'ml/configs/rhythm_v1/own_nafib_20261030_v1.json'
CAMPAIGN = 'own-nafib-20261030-v1'
MODEL_FILES = ['ml/src/rhythm/own_model.py', 'ml/src/rhythm/own_preparation.py']


def stamp():
    return datetime.now(timezone.utc).isoformat()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def atomic_bytes(path, payload, *, replace=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink() or path.absolute() != path.resolve():
        raise PermissionError('No aliased artifact destinations')
    fd, temp = tempfile.mkstemp(prefix='.' + path.name, dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temp, path)
        else:
            os.link(temp, path)
        directory = os.open(path.parent, os.O_DIRECTORY)
        try: os.fsync(directory)
        finally: os.close(directory)
    finally:
        if os.path.exists(temp): os.unlink(temp)


def write(path, value, *, replace=False):
    atomic_bytes(path, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode(), replace=replace)


def read(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result: raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(Path(path).read_text(), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


class CampaignLedger:
    def __init__(self, directory, prereg_hash, allowed_ids):
        self.directory = Path(directory)
        self.path = self.directory / 'attempts.json'
        self.prereg_hash = prereg_hash
        self.allowed_ids = tuple(allowed_ids)

    @contextmanager
    def lock(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / 'campaign.lock').open('a') as handle:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield

    def state(self):
        state = read(self.path)
        if (state.get('schema') != 'own_nafib_ledger/1.0.0' or state['campaign_id'] != CAMPAIGN
                or state['preregistration_sha256'] != self.prereg_hash):
            raise PermissionError('Campaign identity/integrity mismatch')
        attempts = state['attempts']
        if (not isinstance(attempts, dict) or len(attempts) > len(self.allowed_ids)
                or any(k not in self.allowed_ids for k in attempts)
                or any(not isinstance(v,dict) or v.get('consumed') is not True
                       or v.get('state') not in ('RUNNING','COMPLETED','FAILED','INTERRUPTED')
                       for v in attempts.values())):
            raise PermissionError('Budget ledger outside prospective scope')
        return state

    def initialize(self):
        write(self.path, {'schema': 'own_nafib_ledger/1.0.0', 'campaign_id': CAMPAIGN,
                         'preregistration_sha256': self.prereg_hash, 'attempts': {}})

    def check_stop(self):
        if (self.directory / 'STOP').exists(): raise InterruptedError('Campaign STOP marker')

    def reserve(self, run_id):
        self.check_stop()
        state = self.state()
        if run_id not in self.allowed_ids or run_id in state['attempts']:
            raise PermissionError('Unknown/already consumed attempt; no reset, retry or resume')
        if any(v['state'] == 'RUNNING' for v in state['attempts'].values()):
            raise PermissionError('Unfinished prior attempt; preserve it and audit before continuation')
        state['attempts'][run_id] = {'state': 'RUNNING', 'reserved_at': stamp(), 'consumed': True}
        write(self.path, state, replace=True)

    def finish(self, run_id, status, details):
        if status not in ('COMPLETED', 'FAILED', 'INTERRUPTED'): raise ValueError('Invalid terminal state')
        state = self.state()
        if state['attempts'].get(run_id, {}).get('state') != 'RUNNING': raise ValueError('Invalid transition')
        state['attempts'][run_id].update(state=status, ended_at=stamp(), details=details)
        write(self.path, state, replace=True)


def allowed_ids(config):
    return [f'{c}_seed{s}' for c in config['configurations'] for s in config['training']['seeds']] + [
        'control_' + g.removeprefix('mitdb_subject_') for g in config['controls']['afib_groups']]


def metrics(rows, predictions):
    """Explicit fixed denominator; unavailable adds FN only to its true class."""
    if len(rows) != len(predictions) or not rows: raise ValueError('Alignment required')
    matrix = [[0, 0, 0], [0, 0, 0]]
    for row, prediction in zip(rows, predictions):
        target = row['target_class']
        if target not in (0, 1) or prediction not in (0, 1, None): raise ValueError('Binary labels required')
        matrix[target][2 if prediction is None else prediction] += 1
    classes = []
    for cls in (0, 1):
        tp = matrix[cls][cls]
        fp = matrix[1-cls][cls]
        fn = matrix[cls][1-cls] + matrix[cls][2]
        support = sum(matrix[cls])
        classes.append({'precision': tp/(tp+fp) if tp+fp else 0.0,
                        'recall': tp/support if support else 0.0,
                        'f1': 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0,
                        'support': support})
    return {'confusion_matrix': matrix, 'row_order': ['N','AFIB'], 'column_order': ['N','AFIB','unavailable'],
            'macro_f1': sum(c['f1'] for c in classes)/2, 'by_class': classes,
            'specificity_AFIB': classes[0]['recall'], 'windows': len(rows),
            'coverage': sum(p is not None for p in predictions)/len(rows),
            'binary_representative': all(c['support'] for c in classes), 'zero_division': 0}


def grouped_metrics(rows, predictions):
    return {group: metrics([r for r in rows if r['group_id'] == group],
                           [p for r,p in zip(rows,predictions) if r['group_id'] == group])
            for group in sorted({r['group_id'] for r in rows})}


def context(root):
    root = Path(root).resolve()
    config = read(root / CONFIG)
    if config['campaign_id'] != CAMPAIGN or config['budget']['max_fits'] != 11:
        raise PermissionError('Unrecognized campaign configuration')
    reports = root / config['paths']['reports']
    models = root / config['paths']['models']
    prereg = read(reports / 'preregistration.json')
    if prereg['config_sha256'] != sha(root / CONFIG): raise ValueError('Protocol changed after preregistration')
    for relative, expected in prereg['implementation'].items():
        if sha(root / relative) != expected: raise ValueError('Implementation changed: ' + relative)
    for relative, expected in prereg['protected'].items():
        if sha(root / relative) != expected: raise ValueError('Historical object changed: ' + relative)
    return root, config, reports, models, prereg


def preregister(root):
    from fcn_data import load_metadata
    root = Path(root).resolve()
    config = read(root / CONFIG)
    contract, rows = load_metadata(root)
    reports = root / config['paths']['reports']
    code = MODEL_FILES + ['ml/src/rhythm/own_campaign.py', 'ml/src/rhythm/fcn_data.py',
                         'ml/src/rhythm/fcn_model.py', 'ml/src/rhythm/evaluation_guards.py',
                         'ml/src/rhythm/operational_evaluation.py']
    ledger = 'ml/reports/rhythm_v1/sprint09/attempts.json'
    if sha(root / ledger) != config['historical_ledger_sha256']: raise ValueError('Historical ledger mismatch')
    authorization = root / 'private/modelo-propio-20261030/user-authorization.txt'
    expected_source = Path('/home/jorgegmen/Escritorio/PROMPT_CODEX_MODELO_PROPIO_N_AFIB_MITBIH_ECG_DEVICE_80_85_2026-10-30.txt')
    if sha(authorization) != sha(expected_source): raise ValueError('Author prompt changed')
    initial = read(root / 'private/modelo-propio-20261030/initial-integrity.json')
    protected = {k: v for k,v in initial['files'].items() if not k.startswith('frontend/')}
    value = {'schema': 'own_nafib_preregistration/1.0.0', 'campaign_id': CAMPAIGN,
             'created_at': stamp(), 'base_head': initial['head'], 'config': config,
             'config_sha256': sha(root / CONFIG), 'authorization_sha256': sha(authorization),
             'implementation': {f: sha(root / f) for f in code}, 'protected': protected,
             'population': {s: {'rows_sha256': digest(r), 'windows': len(r),
                  'groups': sorted({x['group_id'] for x in r}),
                  'support': [sum(x['target_class'] == c for x in r) for c in (0,1)]} for s,r in rows.items()},
             'fit_ids': allowed_ids(config), 'data_contract_sha256': sha(root / config['data']['contract']),
             'scientific_freeze': 'FREEZE_BLOCKED', 'academic_D02': 'PENDING_ACADEMIC_SCOPE_RESOLUTION',
             'test_executed': False, 'andreotti_used': False}
    with CampaignLedger(reports, 'initializing', allowed_ids(config)).lock():
        write(reports / 'preregistration.json', value)
        CampaignLedger(reports, sha(reports / 'preregistration.json'), allowed_ids(config)).initialize()
    print(json.dumps({'preregistered': str(reports / 'preregistration.json'), 'sha256': sha(reports / 'preregistration.json')}))


def _prepared(root, reports, prereg):
    import numpy as np
    from fcn_data import load_metadata, load_amplitudes
    from own_preparation import prepare_mitbih, PreparationError
    contract, rows = load_metadata(root)
    arrays, valid = {}, {}
    registry_path = reports / 'prepared-registry.json'
    registry = read(registry_path) if registry_path.exists() else {}
    for split in ('train','validation'):
        if digest(rows[split]) != prereg['population'][split]['rows_sha256']: raise ValueError('Population changed')
        cache = reports / ('prepared-' + split + '.npy')
        info_path = reports / ('prepared-' + split + '.json')
        if cache.exists() or info_path.exists():
            info = read(info_path)
            if (registry.get(split) != sha(info_path) or info['data_sha256'] != sha(cache)
                    or info['preregistration_sha256'] != sha(reports / 'preregistration.json')
                    or len(info['valid']) != len(rows[split])
                    or any(type(v) is not bool for v in info['valid'])
                    or [r['window_id'] for r in info['windows']] != [r['window_id'] for r in rows[split]]
                    or [r['status']=='ready' for r in info['windows']] != info['valid']):
                raise ValueError('Prepared data integrity mismatch')
            arrays[split] = np.load(cache, allow_pickle=False, mmap_mode='r')
            if arrays[split].shape != (len(rows[split]),3600,1) or arrays[split].dtype != np.dtype('float32'):
                raise ValueError('Prepared tensor shape/dtype mismatch')
            valid[split] = np.asarray(info['valid'], dtype=bool)
            continue
        raw = load_amplitudes(root, contract, rows, split)
        values = np.zeros((len(raw),3600,1), dtype=np.float32)
        accepted, window_evidence = [], []
        for i, (row, signal_values) in enumerate(zip(rows[split],raw)):
            try:
                prepared = prepare_mitbih(signal_values.reshape(-1), window_start_tick=row['start_sample'],
                    source_id=row['record_id'], signal_epoch_id='record/' + row['record_id'],
                    clock_id='native360/' + row['record_id'], data_complete_until_tick=row['end_sample'])
                ok, reason, tensor_sha, detail = True, None, prepared.tensor_sha256, prepared.metadata
                values[i] = prepared.tensor
            except PreparationError as error:
                ok, reason, tensor_sha, detail = False, error.code, None, {'detail':error.detail}
            accepted.append(ok)
            window_evidence.append({'window_id': row['window_id'], 'status': 'ready' if ok else 'unavailable',
                                    'reason': reason, 'tensor_sha256': tensor_sha, 'preparation':detail})
        del raw
        buffer = io.BytesIO()
        np.save(buffer, values, allow_pickle=False)
        atomic_bytes(cache, buffer.getvalue())
        info = {'valid': accepted, 'windows': window_evidence, 'data_sha256': sha(cache),
                'preregistration_sha256': sha(reports / 'preregistration.json')}
        write(info_path, info)
        registry[split] = sha(info_path)
        write(registry_path,registry,replace=True)
        arrays[split], valid[split] = values, np.asarray(accepted, dtype=bool)
    return arrays, valid, rows


def control_indices(rows, config, held):
    groups = sorted({r['group_id'] for r in rows})
    afib = config['controls']['afib_groups']
    if held not in afib: raise ValueError('Unknown control subject')
    normals = sorted([g for g in groups if g not in afib], key=lambda g: hashlib.sha256(('42|' + g).encode()).hexdigest())
    evaluated = {held, *[g for i,g in enumerate(normals) if i % 5 == afib.index(held)]}
    train = [i for i,r in enumerate(rows) if r['group_id'] not in evaluated]
    evaluate = [i for i,r in enumerate(rows) if r['group_id'] in evaluated]
    return train, evaluate


def train(root, run_id):
    root, config, reports, models, prereg = context(root)
    ledger = CampaignLedger(reports, sha(reports / 'preregistration.json'), allowed_ids(config))
    with ledger.lock():
        ledger.check_stop()
        if run_id not in ledger.allowed_ids or run_id in ledger.state()['attempts']:
            raise PermissionError('Attempt is not fresh and authorized')
        cgroup = Path('/sys/fs/cgroup' + Path('/proc/self/cgroup').read_text().strip().split('::')[1])
        maximum = (cgroup/'memory.max').read_text().strip()
        if (not maximum.isdigit() or int(maximum)>config['resources']['memory_max_mib']*1024**2
                or (cgroup/'memory.swap.max').read_text().strip()!='0'):
            raise RuntimeError('Training requires bounded cgroup RAM and disabled swap')
        import numpy as np
        import torch
        from own_model import OwnRhythmNet
        from own_preparation import preparation_spec, preparation_hash
        from fcn_model import configure_determinism
        if not torch.cuda.is_available(): raise RuntimeError('CUDA unavailable; no unregistered CPU fit')
        free,_ = torch.cuda.mem_get_info()
        if free < config['resources']['cuda_free_min_mib'] * 1024**2: raise RuntimeError('Insufficient free GPU memory')
        is_control = run_id.startswith('control_')
        if is_control:
            selection = read(reports / 'selection.json')
            if selection != compute_selection(reports, config, ledger):
                raise ValueError('Selection integrity/completeness mismatch')
            configuration, seed = selection['configuration'], 42
        else:
            configuration, seed_text = run_id.split('_seed')
            seed = int(seed_text)
        configure_determinism(seed=seed, threads=4, cuda=True)
        arrays, valid, metadata = _prepared(root, reports, prereg)
        if is_control:
            all_rows = metadata['train'] + metadata['validation']
            all_values = np.concatenate((arrays['train'],arrays['validation']))
            all_valid = np.concatenate((valid['train'],valid['validation']))
            ix_train, ix_eval = control_indices(all_rows, config, 'mitdb_subject_' + run_id.removeprefix('control_'))
            train_x, eval_x = all_values[ix_train], all_values[ix_eval]
            train_valid, eval_valid = all_valid[ix_train], all_valid[ix_eval]
            train_rows, eval_rows = [all_rows[i] for i in ix_train], [all_rows[i] for i in ix_eval]
            del all_values, arrays
        else:
            train_x, eval_x = arrays['train'], arrays['validation']
            train_valid, eval_valid = valid['train'], valid['validation']
            train_rows, eval_rows = metadata['train'], metadata['validation']
        if {r['group_id'] for r in train_rows} & {r['group_id'] for r in eval_rows}: raise ValueError('Subject leakage')
        if not eval_valid.any(): raise ValueError('No technically available evaluation windows; no fit consumed')
        labels = np.asarray([r['target_class'] for r in train_rows], dtype=np.int64)
        fit_indices = np.flatnonzero(train_valid)
        counts = np.bincount(labels[fit_indices], minlength=2)
        if not np.all(counts): raise ValueError('Missing training class')
        weights = torch.tensor(len(fit_indices)/(2*counts), dtype=torch.float32, device='cuda:0')
        model = OwnRhythmNet(configuration).to('cuda:0')
        optimizer = torch.optim.Adam(model.parameters(), lr=.001, betas=(.9,.999), eps=1e-8, weight_decay=0, foreach=False)
        rng = np.random.default_rng(seed)
        report_dir, model_dir = reports / run_id, models / run_id
        if report_dir.exists() or model_dir.exists(): raise FileExistsError('Existing artifacts without new budget forbidden')
        ledger.reserve(run_id)  # durable consumption BEFORE optimizer update on real data
        start = time.monotonic()
        curve, best, bad, selected_epoch = [], -1., 0, None
        implementation = {f: sha(root/f) for f in MODEL_FILES}

        def guard():
            ledger.check_stop()
            if time.monotonic()-start > config['resources']['fit_timeout_seconds']: raise TimeoutError('Fit wall budget exhausted')

        def infer(network):
            network.eval()
            predictions, scores, logits_all = [None]*len(eval_rows), [None]*len(eval_rows), [None]*len(eval_rows)
            with torch.inference_mode():
                indices = np.flatnonzero(eval_valid)
                for pos in range(0,len(indices),16):
                    guard()
                    selected = indices[pos:pos+16]
                    logits = network(torch.from_numpy(np.array(eval_x[selected],copy=True)).to('cuda:0'))
                    if not torch.isfinite(logits).all(): raise FloatingPointError('Nonfinite evaluation logits')
                    probs = logits.softmax(dim=1).cpu().numpy()
                    logits_np = logits.cpu().numpy()
                    classes = logits.argmax(dim=1).cpu().numpy()
                    for j,i in enumerate(selected):
                        predictions[i], scores[i], logits_all[i] = int(classes[j]), probs[j].tolist(), logits_np[j].tolist()
            return predictions, scores, logits_all

        try:
            write(report_dir/'execution.json', {'campaign_id': CAMPAIGN, 'configuration':configuration,'seed':seed,
                  'config_sha256':sha(root/CONFIG),'implementation':implementation,'preregistration_sha256':ledger.prereg_hash,
                  'train_ids':[r['window_id'] for r in train_rows], 'evaluation_ids':[r['window_id'] for r in eval_rows],
                  'train_available':int(train_valid.sum()),'train_total':len(train_rows),'train_support_available':counts.tolist(),
                  'class_weights':weights.cpu().tolist(),'device':'cuda:0','torch':torch.__version__, 'numpy':np.__version__,
                  'cuda_runtime':torch.version.cuda,'gpu':torch.cuda.get_device_name(0),'python':sys.version})
            epochs = config['controls']['epochs'] if is_control else config['training']['max_epochs']
            for epoch in range(1,epochs+1):
                guard()
                epoch_start = time.monotonic()
                model.train()
                order = rng.permutation(fit_indices)
                numerator, denominator = 0.,0.
                for pos in range(0,len(order),16):
                    guard()
                    indices = order[pos:pos+16]
                    x = torch.from_numpy(np.array(train_x[indices], copy=True)).to('cuda:0')
                    y = torch.from_numpy(labels[indices]).to('cuda:0')
                    optimizer.zero_grad(set_to_none=True)
                    loss = torch.nn.functional.cross_entropy(model(x), y, weight=weights)
                    if not torch.isfinite(loss): raise FloatingPointError('Nonfinite loss')
                    loss.backward()
                    if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()): raise FloatingPointError('Nonfinite gradients')
                    optimizer.step()
                    mass = float(weights[y].sum().item())
                    numerator += float(loss.item())*mass
                    denominator += mass
                torch.cuda.synchronize()
                row = {'epoch':epoch,'train_weighted_loss':numerator/denominator,'training_seconds':time.monotonic()-epoch_start}
                if is_control:
                    improved = epoch == epochs
                else:
                    predicted, scores, logits = infer(model)
                    measured = metrics(eval_rows,predicted)
                    improved = measured['macro_f1'] > best
                    available_logits = torch.tensor([v for v in logits if v is not None], dtype=torch.float32, device='cuda:0')
                    available_labels = torch.tensor([r['target_class'] for r,v in zip(eval_rows,logits) if v is not None], dtype=torch.int64, device='cuda:0')
                    row.update(validation=measured,improved=improved,
                        validation_weighted_loss=float(torch.nn.functional.cross_entropy(available_logits,available_labels,weight=weights).item()))
                    if improved: best, bad = measured['macro_f1'],0
                    else: bad += 1
                if improved:
                    selected_epoch = epoch
                    state = {k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
                    if any(not torch.isfinite(v).all() for v in state.values()): raise FloatingPointError('Nonfinite state')
                    checkpoint = {'schema':'own_nafib_checkpoint/1.0.0','state_dict':state,'configuration':configuration,
                        'seed':seed,'epoch':epoch,'preparation':preparation_spec(),'preparation_sha256':preparation_hash(),'config_sha256':sha(root/CONFIG),
                        'implementation':implementation,'campaign_id':CAMPAIGN}
                    buffer=io.BytesIO(); torch.save(checkpoint,buffer)
                    atomic_bytes(model_dir/'checkpoint.pt',buffer.getvalue(),replace=True)
                    if not is_control:
                        write(report_dir/'selected-predictions.json', {'predictions':predicted,'scores':scores,'logits':logits},replace=True)
                curve.append(row)
                write(report_dir/'curve.json',curve,replace=True)
                print(json.dumps({'run':run_id,**row}),flush=True)
                if not is_control and bad>=8: break
            # Reload exact same selected state, verify output equivalence rather than merely successful loading.
            saved = torch.load(model_dir/'checkpoint.pt',map_location='cpu',weights_only=True)
            model.load_state_dict(saved['state_dict'])
            predicted,scores,logits = infer(model)
            clone = OwnRhythmNet(configuration).to('cuda:0'); clone.load_state_dict(saved['state_dict'])
            second,_,second_logits = infer(clone)
            if logits != second_logits or predicted != second: raise AssertionError('Reload equivalence failed')
            if not is_control and read(report_dir/'selected-predictions.json')['logits'] != logits:
                raise AssertionError('Reload differs from original selection output')
            # CPU costs and cross-device agreement, no test inputs; first available validation/holdout window.
            del clone
            cpu = OwnRhythmNet(configuration); cpu.load_state_dict(saved['state_dict']); cpu.eval()
            first = int(np.flatnonzero(eval_valid)[0]); sample = torch.from_numpy(np.array(eval_x[first:first+1],copy=True))
            with torch.inference_mode():
                cpu_logits = cpu(sample).numpy()
                model.eval(); gpu_logits = model(sample.to('cuda:0')).cpu().numpy()
                np.testing.assert_allclose(cpu_logits,gpu_logits,rtol=1e-5,atol=1e-5)
                times=[]
                for _ in range(10):
                    tick=time.perf_counter(); cpu(sample); times.append((time.perf_counter()-tick)*1000)
            guard()
            result = {'status':'COMPLETED','run_id':run_id,'configuration':configuration,'seed':seed,
                      'checkpoint_epoch':selected_epoch,'epochs':len(curve),'metrics':metrics(eval_rows,predicted),
                      'by_group':grouped_metrics(eval_rows,predicted),'checkpoint_sha256':sha(model_dir/'checkpoint.pt'),
                      'fit_and_verification_seconds':time.monotonic()-start,'reload_equal':True,
                      'cpu_gpu_equivalent':True,'cpu_latency_ms_median':float(np.median(times)),
                      'cpu_latency_ms_p95':float(np.percentile(times,95)), 'latency_scope':'model only batch1 FP32 CPU4, ten warm forwards; preparation excluded',
                      'cuda_peak_allocated_bytes':torch.cuda.max_memory_allocated(),'control':is_control,
                      'test_executed':False,'device_efficacy':'NOT_EVALUABLE','preparation':preparation_spec()}
            write(report_dir/'predictions.json', {'rows':eval_rows,'predictions':predicted,'scores':scores,'logits':logits})
            write(report_dir/'result.json',result)
            ledger.finish(run_id,'COMPLETED',{'result_sha256':sha(report_dir/'result.json')})
            print(json.dumps({'completed':run_id,'macro_f1':result['metrics']['macro_f1']}),flush=True)
        except BaseException as error:
            status = 'INTERRUPTED' if isinstance(error,(KeyboardInterrupt,InterruptedError)) else 'FAILED'
            write(report_dir/'failure.json',{'status':status,'type':type(error).__name__,'reason':str(error),'epochs_persisted':len(curve),'consumed':True},replace=True)
            ledger.finish(run_id,status,{'type':type(error).__name__,'reason':str(error)})
            raise


def compute_selection(reports, config, ledger):
    import statistics
    ledger.check_stop()
    states=ledger.state()['attempts']; configurations={}
    for c in config['configurations']:
        runs=[]
        for seed in (42,43,44):
            rid=f'{c}_seed{seed}'
            if states.get(rid,{}).get('state')!='COMPLETED': raise ValueError('Complete three-seed comparison required')
            path=reports/rid/'result.json'
            if sha(path)!=states[rid]['details']['result_sha256']: raise ValueError('Result changed')
            runs.append(read(path))
        scores=[r['metrics']['macro_f1'] for r in runs]
        configurations[c]={'macro_f1_by_seed':dict(zip(('42','43','44'),scores)),'mean':statistics.mean(scores),
            'std_ddof1':statistics.stdev(scores),'min':min(scores),'max':max(scores),'all_at_least_080':min(scores)>=.8,
            'mean_at_least_080':statistics.mean(scores)>=.8,'representative_at_least_080':scores[0]>=.8}
    chosen='C2' if configurations['C2']['mean']>configurations['C1']['mean']+1e-12 else 'C1'
    return {'configuration':chosen,'representative_seed':42,'configurations':configurations,
            'preregistration_sha256':ledger.prereg_hash,'validation_reused':True,'test_executed':False}


def select(root):
    root,config,reports,models,prereg=context(root)
    ledger=CampaignLedger(reports,sha(reports/'preregistration.json'),allowed_ids(config))
    with ledger.lock():
        selection=compute_selection(reports,config,ledger)
        write(reports/'selection.json',selection)
        print(json.dumps(selection),flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('operation',choices=['preregister','train','select'])
    parser.add_argument('--root',default=str(Path(__file__).resolve().parents[3]))
    parser.add_argument('--run-id')
    args=parser.parse_args()
    if args.operation=='preregister': preregister(args.root)
    elif args.operation=='select': select(args.root)
    else:
        if not args.run_id: parser.error('--run-id required')
        train(args.root,args.run_id)


if __name__=='__main__':
    def interrupted(signum, frame): raise InterruptedError(f'Signal {signum}; attempt remains consumed')
    signal.signal(signal.SIGTERM,interrupted)
    raise SystemExit(main())
