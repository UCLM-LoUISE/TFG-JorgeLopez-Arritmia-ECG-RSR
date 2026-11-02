"""Read-only development inputs and isolated, budgeted v1 CPU reevaluation.

No data/weights are read on import. No test partition is opened. Execution is
explicit and uses the committed v1 scientific modules from a separate root.
Individual results and raw arrays stay in ignored local evidence directories.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time

CONFIG = 'ml/configs/rhythm_v1/own_nafib_20261030_v2.json'
V1_REPORTS = 'ml/reports/rhythm_v1/own_nafib_20261030_v1'
V1_MODELS = 'ml/models/rhythm_v1/own_nafib_20261030_v1'
EVIDENCE = 'private/modelo-propio-v2-20261030'
TEMPORAL = 'rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731'


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def load_module(root, name):
    spec = importlib.util.spec_from_file_location('audit_' + name, root / 'ml/src/rhythm' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def development_rows(root):
    """Verified development-only indices; never parse the reserved split file."""
    root = Path(root)
    prereg = read(root / V1_REPORTS / 'preregistration.json')
    contract_path = root / 'ml/configs/rhythm_v1/evaluacion_preregistro_v1.json'
    if sha(contract_path) != prereg['data_contract_sha256']:
        raise ValueError('development_contract_changed')
    contract = read(contract_path)
    ref = contract['development_index_refs']['main_index.jsonl']
    index_path = root / ref['path']
    if sha(index_path) != ref['sha256']:
        raise ValueError('development_index_changed')
    rows = {'train': [], 'validation': []}
    with index_path.open() as stream:
        for line in stream:
            row = json.loads(line)
            split = row.get('split')
            if split not in rows:
                raise PermissionError('reserved_partition_in_development_index')
            if row.get('eligible') and row.get('duration_s') == 10:
                if row['record_id'] not in contract['development_partitions'][split]['records']:
                    raise PermissionError('unauthorized_development_record')
                if (row['target_class'] not in (0, 1) or row['target_purity'].get('(AFIB' if row['target_class'] == 1 else '(N') != 1
                        or row['channel_name'] != 'MLII' or row['units'] != 'mV' or row['fs_hz'] != 360
                        or row['end_sample'] - row['start_sample'] != 3600 or row['start_sample'] % 3600):
                    raise ValueError('changed_window_contract')
                rows[split].append(row)
    for split, count, afib in [('train', 4165, 282), ('validation', 1154, 135)]:
        if len(rows[split]) != count or sum(r['target_class'] for r in rows[split]) != afib:
            raise ValueError('changed_development_population')
        if hashlib.sha256(canonical(rows[split]).encode()).hexdigest() != prereg['population'][split]['rows_sha256']:
            raise ValueError('changed_order_or_reference_rows')
    return contract, rows


def load_validation_signals(root, contract, rows):
    """Yield original approved validation records after a byte-hash check."""
    import numpy as np
    relative = 'ml/data/manifests/rhythm_development_build_v1.json'
    if sha(root / relative) != contract['source_refs'][relative]:
        raise ValueError('development_build_changed')
    build = read(root / relative)
    output = {}
    for record in sorted({r['record_id'] for r in rows}):
        if record not in contract['development_partitions']['validation']['records']:
            raise PermissionError('validation_only')
        item = next(r for r in build['records'] if r['record_id'] == record)
        if item['split'] != 'validation' or item['channel']['name'] != 'MLII' or item['channel']['units'] != 'mV':
            raise ValueError('signal_descriptor_mismatch')
        relative = f'signals/{record}.npy'
        path = root / 'ml/data/processed/rhythm_v1/development_build_v1' / relative
        if path.is_symlink() or sha(path) != build['artifacts'][relative]:
            raise ValueError('signal_integrity_mismatch')
        array = np.load(path, mmap_mode='r', allow_pickle=False)
        if array.ndim != 1 or array.dtype.str != '<f8' or len(array) != item['samples_per_channel']:
            raise ValueError('signal_shape_mismatch')
        output[record] = array
    return output


def reference_window(row, values, execution='v2-development-audit'):
    """Inference-only metadata: no target, group, annotations or expected class."""
    source = f"mitbih_original/1.0.0/{row['record_id']}"
    clock, epoch = source + '/clock/source-index', source + '/epoch/0'
    start, end = row['start_sample'], row['end_sample']
    policy = dict(window_policy_id=f'own-library/{source}/MLII', revision='1.0.0',
                  temporal_policy_ref=TEMPORAL, clock_id=clock, signal_epoch_id=epoch,
                  ticks_per_second=360, duration_ticks=3600, stride_ticks=3600,
                  grid_origin_tick=0, first_decision_tick=3600, purpose='application',
                  quality_policy_ref='own_library_native_support/1.0.0',
                  context_before_ticks=0, context_after_ticks=0, warmup_ticks=0)
    policy_hash = hashlib.sha256(canonical(policy).encode()).hexdigest()
    ref = f"{policy['window_policy_id']}/{policy['revision']}/sha256:{policy_hash}"
    indices = list(range(start, end))
    samples = values.tolist() if hasattr(values, 'tolist') else list(values)
    return dict(contract_version='ecg_signal_inference/1.0.0', window_id=row['window_id'],
                execution_id=execution, source_ref=source,
                identity=dict(source_type='annotated_reference', source_id=source, record_id=row['record_id']),
                split='validation', signal_epoch_id=epoch, clock_id=clock, channel_ref='MLII',
                channel=dict(channel_id='MLII', name='MLII', unit='mV', lead='MLII'),
                timebase=dict(clock_id=clock, grid_origin_tick=0, ticks_per_second=360,
                              uniform_period_ticks=1, timestamp_origin='uniform_source_reconstructed'),
                start_tick=start, end_tick=end, decision_time=end,
                window_policy_ref=ref, window_policy={**policy, 'sha256': policy_hash, 'ref': ref},
                temporal_policy_ref=TEMPORAL, availability='ready', reason_code=None,
                technical_quality=dict(status='pass', policy_ref=policy['quality_policy_ref']),
                raw_sample_count=3600, prepared_sample_count=3600, X=samples,
                samples=dict(values=samples.copy(), source_indices=indices, time_ticks=indices.copy()),
                preparation_ref=None, representation_ref=None, continuity_events=[],
                raw_ref=source, provenance=dict(dataset='mitbih_original', version='1.0.0'))


def baseline_cpu(root, seed):
    """One complete fixed-seed CPU audit; no new fits or in-place v1 changes."""
    root = Path(root).resolve()
    out = root / EVIDENCE
    frozen = out / 'frozen-v1'
    prereg_path = out / 'decision-preregistration.json'
    prereg = read(prereg_path)
    for name, digest in prereg['implementation'].items():
        if sha(root / name) != digest:
            raise ValueError('v2_audit_implementation_changed:' + name)
    if seed not in (42, 43, 44):
        raise ValueError('unregistered_seed')
    output = out / f'baseline-cpu-seed{seed}.json'
    if output.exists():
        raise FileExistsError('No repeat or overwrite of completed baseline')
    frozen_manifest = read(out / 'frozen-v1-manifest.json')
    for name, digest in frozen_manifest['files'].items():
        if sha(frozen / name) != digest:
            raise ValueError('frozen_v1_changed:' + name)
    # All scientific v1 imports resolve through the isolated committed copy.
    import rhythm
    rhythm.__path__.insert(0, str(frozen / 'ml/src/rhythm'))
    for name in ('rhythm.own_model', 'rhythm.own_preparation', 'rhythm.own_worker'):
        if name in sys.modules:
            raise RuntimeError('Load v1 audit in a fresh process')
    from rhythm.own_worker import OwnResident, validate_window
    from rhythm.own_model import OwnRhythmNet
    from rhythm.own_preparation import prepare_window
    from rhythm.own_budget_v2 import DurableBudget
    from rhythm.own_decision_v2 import operational_metrics
    import numpy as np
    import torch
    config = read(root / CONFIG)
    budget = DurableBudget(out / 'evaluation-budget',
                           {'campaign_id': config['campaign_id'], 'preregistration_sha256': sha(prereg_path), 'purpose': 'evaluation'},
                           config['budget']['evaluation_stages'], config['budget']['max_evaluation_forwards'])
    contract, all_rows = development_rows(root)
    rows = all_rows['validation']
    signals = load_validation_signals(root, contract, rows)
    gpu_path = root / V1_REPORTS / f'C1_seed{seed}/predictions.json'
    gpu = read(gpu_path)
    selected_gpu = read(root / V1_REPORTS / f'C1_seed{seed}/selected-predictions.json')
    original_result = read(root / V1_REPORTS / f'C1_seed{seed}/result.json')
    if (gpu['rows'] != rows or original_result.get('status') != 'COMPLETED'
            or any(gpu[k] != selected_gpu[k] or len(gpu[k]) != 1154 for k in ('logits', 'scores', 'predictions'))):
        raise ValueError('GPU_prediction_row_provenance_failed')
    for pair, scores, prediction in zip(gpu['logits'], gpu['scores'], gpu['predictions']):
        if (len(pair) != 2 or len(scores) != 2 or any(not math.isfinite(x) for x in pair + scores)
                or prediction != int(pair[1] > pair[0]) or not all(0 <= x <= 1 for x in scores)
                or abs(sum(scores) - 1.0) > 1e-6):
            raise ValueError('Persisted_GPU_output_invalid')
    gpu_metrics = operational_metrics([r['target_class'] for r in rows], gpu['predictions'])
    if gpu_metrics['matrix'] != original_result['metrics']['confusion_matrix']:
        raise ValueError('Persisted_original_matrix_not_reproduced')
    metadata_path = root / V1_REPORTS / 'prepared-validation.json'
    registry = read(root / V1_REPORTS / 'prepared-registry.json')
    info = read(metadata_path)
    if sha(metadata_path) != registry['validation'] or [r['window_id'] for r in info['windows']] != [r['window_id'] for r in rows]:
        raise ValueError('Prepared_rows_not_aligned')
    checkpoint_path = frozen / V1_MODELS / f'C1_seed{seed}/checkpoint.pt'
    if sha(checkpoint_path) != original_result['checkpoint_sha256']:
        raise ValueError('Checkpoint_identity_failed')
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    resident = None
    if seed == 42:
        relative = V1_MODELS + '/selected.json'
        resident = OwnResident(frozen, relative, sha(frozen / relative))
        model = resident.model
    else:
        saved = torch.load(checkpoint_path, map_location='cpu', weights_only=True)
        if saved['seed'] != seed or saved['configuration'] != 'C1' or saved['epoch'] != original_result['checkpoint_epoch']:
            raise ValueError('Checkpoint_metadata_failed')
        model = OwnRhythmNet('C1')
        model.load_state_dict(saved['state_dict'], strict=True)
        model.eval().requires_grad_(False)
    state = {k: v.clone() for k, v in model.state_dict().items()}
    results, mismatches, allclose_failures = [], [], []
    max_logit_difference = max_score_difference = 0.0
    partial = out / f'baseline-cpu-seed{seed}-rows.jsonl'
    partial.touch(exist_ok=False)
    started = time.perf_counter()
    for index, row in enumerate(rows):
        w = reference_window(row, signals[row['record_id']][row['start_sample']:row['end_sample']], f'v2-v1-audit-seed{seed}')
        validate_window(w)
        prep_start = time.perf_counter()
        prepared = prepare_window(w)
        prep_seconds = time.perf_counter() - prep_start
        if prepared.tensor_sha256 != info['windows'][index]['tensor_sha256']:
            raise ValueError('Production_preparation_differs_from_training_tensor')
        key = f'baseline_cpu/seed{seed}/{index}'
        budget.reserve('baseline_cpu', key, {'seed': seed, 'window_id': row['window_id'], 'checkpoint_sha256': sha(checkpoint_path)})
        try:
            tick = time.perf_counter()
            if resident:
                response = resident.predict(w)
                if response['status'] != 'COMPLETED' or response['tensor_sha256'] != prepared.tensor_sha256:
                    raise ValueError('Exact_v1_worker_unavailable_or_changed')
                logits, scores = response['logits'], response['scores']
                prediction = 1 if response['predicted_class'] == 'AFIB' else 0
                timing = response['timing']
            else:
                with torch.inference_mode():
                    output_logits = model(torch.from_numpy(np.array(prepared.tensor, copy=True)[None]))
                    output_scores = output_logits.softmax(dim=1)
                logits, scores = output_logits[0].tolist(), output_scores[0].tolist()
                prediction = int(logits[1] > logits[0])
                timing = {'preparation_seconds': prep_seconds, 'resident_inference_seconds': time.perf_counter() - tick}
            if prediction != int(float(logits[1]) - float(logits[0]) > 0.0):
                raise ValueError('delta_zero_not_argmax')
            if any(not torch.equal(state[k], v) for k, v in model.state_dict().items()):
                raise ValueError('Model_state_mutated')
            entry = {'window_id': row['window_id'], 'record_id': row['record_id'], 'group_id': row['group_id'],
                     'start_tick': row['start_sample'], 'end_tick': row['end_sample'], 'target_class': row['target_class'],
                     'availability': 'available', 'tensor_sha256': prepared.tensor_sha256, 'logits': logits,
                     'scores': scores, 'predicted_class': prediction, 'timing': timing}
            a, b = np.array(logits), np.array(gpu['logits'][index])
            c, d = np.array(scores), np.array(gpu['scores'][index])
            max_logit_difference = max(max_logit_difference, float(np.max(np.abs(a - b))))
            max_score_difference = max(max_score_difference, float(np.max(np.abs(c - d))))
            if not np.allclose(a, b, atol=1e-5, rtol=1e-5) or not np.allclose(c, d, atol=1e-5, rtol=1e-5):
                allclose_failures.append({'window_id': row['window_id'], 'cpu_logits': logits, 'gpu_logits': gpu['logits'][index]})
            if prediction != gpu['predictions'][index]:
                mismatches.append({'window_id': row['window_id'], 'cpu': prediction, 'gpu': gpu['predictions'][index]})
            closed = budget.finish(key, 'COMPLETED', {'tensor_sha256': prepared.tensor_sha256})
            if closed['status'] != 'COMPLETED':
                raise PermissionError('Baseline_STOP_before_completion')
            with partial.open('a') as stream:
                stream.write(canonical(entry) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
            results.append(entry)
        except BaseException as error:
            if budget.state()['reservations'][key]['status'] == 'RUNNING':
                budget.finish(key, 'FAILED', {'error': type(error).__name__})
            raise
        if (index + 1) % 100 == 0:
            print(json.dumps({'seed': seed, 'completed': index + 1, 'seconds': time.perf_counter() - started}), flush=True)
    labels = [r['target_class'] for r in results]
    predictions = [r['predicted_class'] for r in results]
    by_group = {g: operational_metrics([r['target_class'] for r in results if r['group_id'] == g],
                                       [r['predicted_class'] for r in results if r['group_id'] == g])
                for g in sorted({r['group_id'] for r in results})}
    report = {'schema': 'own_nafib_v2_baseline_cpu/1.0.0', 'seed': seed, 'rows': results,
              'checkpoint_sha256': sha(checkpoint_path), 'gpu_predictions_sha256': sha(gpu_path),
              'metrics': operational_metrics(labels, predictions), 'gpu_metrics': gpu_metrics,
              'by_group': by_group, 'max_logit_abs_difference': max_logit_difference,
              'max_score_abs_difference': max_score_difference, 'allclose_failures': allclose_failures,
              'class_disagreements': mismatches, 'all_tensors_equal_training': True,
              'actual_forwards': len(results), 'seconds': time.perf_counter() - started,
              'device': 'cpu', 'batch': 1, 'threads': 4, 'precision': 'float32',
              'exact_original_worker': seed == 42, 'test_executed': False, 'new_fits': 0}
    with output.open('x') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ('rows', 'by_group', 'allclose_failures', 'class_disagreements')}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['baseline'])
    parser.add_argument('--seed', type=int, choices=[42, 43, 44], required=True)
    parser.add_argument('--root', default='.')
    arguments = parser.parse_args()
    baseline_cpu(Path(arguments.root), arguments.seed)
