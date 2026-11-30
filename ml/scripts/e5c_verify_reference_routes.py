"""Two frozen supports through original preparation/model classes: 12 forwards.

This is a technical cross-check, not a new evaluation campaign. It never calls
CommitteeResident, its prepare(), expert_outputs() or predict(). Original
model classes and preparation functions are shared intentionally; therefore
this is an independent invocation path, not an independent implementation of
those scientific algorithms. No operational V3 session is created or changed.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import io
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'ml/src')]
from ml.scripts.e5c_verify_runtime import window_for_support
from rhythm.e5c_budget import VerificationBudget
from rhythm.e5c_worker import read_pinned

TARGETS = (('108', 3600, 7200), ('203', 3600, 7200))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def select_supports(protocol, parity):
    if protocol['plan']['reference_routes_equivalence'] != {'windows': 2, 'checkpoint_calls': 12}:
        raise ValueError('Reference route verification not frozen as two supports/12 calls')
    if protocol['runtime']['torch_threads'] != 2 or parity['status'] != 'PASSED':
        raise ValueError('Runtime or archived parity incompatible')
    supports = {(str(s['record_id']), s['start_tick'], s['end_tick']): s for s in protocol['supports']}
    cases = {(str(s['record_id']), s['start_tick'], s['end_tick']): s for s in parity['cases']}
    if len(supports) != len(protocol['supports']) or len(cases) != len(parity['cases']):
        raise ValueError('Duplicate support')
    return [(supports[key], cases[key]) for key in TARGETS]


def run(protocol_path, ledger_path, parity_path, output, preflight=False):
    import numpy as np
    import torch
    from rhythm.own_preparation import prepare_window as original_c2_prepare
    from rhythm.own_preparation_v2 import prepare_window as original_v3_prepare
    from rhythm.own_ensemble_v3 import combine_scores as original_v3_mean
    from rhythm.own_model import OwnRhythmNet
    from rhythm.fcn_model import FCN, normalize_windows, validate_normalizer
    from rhythm.sequence_models import build_model

    protocol_path, parity_path = Path(protocol_path).absolute(), Path(parity_path).absolute()
    protocol_bytes, parity_bytes = protocol_path.read_bytes(), parity_path.read_bytes()
    protocol, parity = json.loads(protocol_bytes), json.loads(parity_bytes)
    if parity['protocol_sha256'] != sha(protocol_bytes):
        raise ValueError('Archived parity used another protocol')
    supports = select_supports(protocol, parity)
    policy_relative = 'private/e5c-criterio-expertos/revision-20261110-01/offline/policy.json'
    policy = json.loads(read_pinned(ROOT, policy_relative, protocol['policy_sha256'], 200000))
    for relative, expected in protocol['source_files_sha256'].items():
        read_pinned(ROOT, relative, expected)
    inventory = json.loads((ROOT / 'private/e5c-criterio-expertos/revision-20261110-01/inventory-before.json').read_bytes())
    original_files = ['ml/src/rhythm/own_model.py', 'ml/src/rhythm/own_preparation.py', 'ml/src/rhythm/own_preparation_v2.py',
                      'ml/src/rhythm/own_ensemble_v3.py', 'ml/src/rhythm/fcn_model.py', 'ml/src/rhythm/sequence_models.py']
    for relative in original_files:
        read_pinned(ROOT, relative, inventory['tracked_sha256'][relative])
    normalizer = json.loads(read_pinned(ROOT, policy['normalizer_path'], policy['model_metadata_hashes'][policy['normalizer_path']]))
    validate_normalizer(normalizer)
    tcn_config = json.loads(read_pinned(ROOT, policy['tcn_config_path'], policy['model_metadata_hashes'][policy['tcn_config_path']]))
    checkpoints = protocol['checkpoints']
    if [m['id'] for m in checkpoints] != ['C1_42', 'C1_43', 'C1_44', 'C2_42', 'FCN_42', 'TCN']:
        raise ValueError('Frozen member order mismatch')
    blobs = {m['id']: read_pinned(ROOT, m['path'], m['sha256']) for m in checkpoints}
    prepared = []
    for support, expected in supports:
        window = window_for_support(support)
        if any(k in window for k in ('annotations', 'reference', 'expected', 'truth', 'target')):
            raise ValueError('Labels cannot be model input')
        v3 = original_v3_prepare(window).tensor
        c2 = original_c2_prepare(window).tensor
        raw = np.asarray(window['X'], dtype=np.float64).reshape(1, 3600, 1)
        arrays = {**{key: np.ascontiguousarray(v3[None, ...]) for key in ('C1_42', 'C1_43', 'C1_44')},
                  'C2_42': np.ascontiguousarray(c2[None, ...]),
                  'FCN_42': normalize_windows(raw, normalizer), 'TCN': np.ascontiguousarray(raw.astype(np.float32))}
        prior = {m['id']: m for m in expected['result']['execution_receipt']['member_results']}
        for key, array in arrays.items():
            if array.shape != (1, 3600, 1) or array.dtype != np.float32 or not np.isfinite(array).all():
                raise ValueError('Original preparation shape/dtype/finiteness')
            if sha(array.astype('<f4').tobytes()) != prior[key]['tensor_sha256']:
                raise ValueError('Original preparation differs from archived resident: ' + key)
        prepared.append((support, expected, arrays, prior))
    if preflight:
        return {'status': 'PREFLIGHT_PASSED', 'supports': 2, 'prepared_tensors_compared': 12,
                'model_constructors': 0, 'checkpoint_calls': 0, 'original_source_hashes_match_initial_inventory': True}

    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    sources = ['ml/scripts/e5c_verify_reference_routes.py', 'ml/scripts/e5c_verify_runtime.py',
               'ml/src/rhythm/e5c_budget.py', *original_files]
    source_hashes = {}
    for name in sources:
        destination = output / 'code' / name; destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / name).read_bytes()); source_hashes[name] = sha(destination.read_bytes())
    budget = VerificationBudget(ledger_path, protocol_path)
    receipt = {'schema': 'e5c_reference_routes_equivalence/1', 'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
               'protocol_sha256': sha(protocol_bytes), 'archived_parity_sha256': sha(parity_bytes), 'source_sha256': source_hashes,
               'scope': __doc__, 'torch_threads': 2, 'original_sources_verified': original_files,
               'budget_before': budget.snapshot(), 'atol': 1e-5, 'rtol': 1e-4, 'cases': [], 'status': 'STARTED'}
    def save():
        receipt['budget_after'] = budget.snapshot()
        (output / 'receipt.json').write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    save()
    operations, finished = [], set()
    try:
        torch.set_num_threads(2)
        if torch.get_num_interop_threads() != 1:
            torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True); torch.set_float32_matmul_precision('highest')
        models, original_states = {}, {}
        for member in checkpoints:
            key = member['id']; checkpoint = torch.load(io.BytesIO(blobs[key]), map_location='cpu', weights_only=True)
            model = OwnRhythmNet(key.split('_')[0]) if key.startswith(('C1_', 'C2_')) else FCN() if key == 'FCN_42' else build_model(tcn_config)
            model.load_state_dict(checkpoint['state_dict'], strict=True); model.to(device='cpu', dtype=torch.float32).eval().requires_grad_(False)
            models[key] = model; original_states[key] = {name: value.clone() for name, value in model.state_dict().items()}
        if budget.snapshot()['invoked_calls'] < receipt['budget_before']['invoked_calls']:
            raise ValueError('Budget rewound')
        # Both reservations are durable before the first original-route forward.
        for support, _, _, _ in prepared:
            operation_id = 'reference-routes-01-' + str(support['record_id']) + '-' + str(support['start_tick'])
            budget.reserve(operation_id, {k: support[k] for k in ('record_id', 'start_tick', 'end_tick')}, [m['sha256'] for m in checkpoints])
            operations.append(operation_id)
        for operation_id, (support, expected, arrays, prior) in zip(operations, prepared):
            case = {'record_id': support['record_id'], 'start_tick': support['start_tick'], 'end_tick': support['end_tick'],
                    'operation_id': operation_id, 'reference_archived_not_input': support['truth'], 'members': []}
            receipt['cases'].append(case); save()
            for member in checkpoints:
                key = member['id']; tensor = torch.from_numpy(arrays[key].copy()); original_tensor = tensor.clone()
                read_pinned(ROOT, member['path'], member['sha256'])
                budget.invoking_member(operation_id, member['sha256'])
                started = time.perf_counter()
                with torch.inference_mode():
                    logits = models[key](tensor); scores = torch.softmax(logits, dim=1)
                elapsed = time.perf_counter() - started
                actual_logits, actual_scores = logits[0].tolist(), scores[0].tolist()
                passed = (logits.shape == (1, 2) and torch.isfinite(logits).all().item() and torch.isfinite(scores).all().item()
                          and torch.equal(tensor, original_tensor)
                          and all(torch.equal(value, models[key].state_dict()[name]) for name, value in original_states[key].items())
                          and np.allclose(actual_logits, prior[key]['logits'], atol=1e-5, rtol=1e-4)
                          and np.allclose(actual_scores, prior[key]['scores'], atol=1e-5, rtol=1e-4))
                case['members'].append({'id': key, 'checkpoint_sha256': member['sha256'], 'tensor_sha256': sha(arrays[key].astype('<f4').tobytes()),
                    'original_logits': actual_logits, 'resident_logits': prior[key]['logits'], 'original_scores': actual_scores,
                    'resident_scores': prior[key]['scores'], 'seconds_measured': elapsed, 'pass': bool(passed)})
                save()
                if not passed:
                    raise ValueError('Original route/resident discrepancy: ' + key)
            v3_score = original_v3_mean([m['original_scores'][1] for m in case['members'][:3]])
            opinions = {'V3': 'AFIB' if v3_score > policy['v3_threshold'] else 'N'}
            for row in case['members'][3:]:
                opinions[row['id']] = 'AFIB' if row['original_logits'][1] > row['original_logits'][0] else 'N'
            expected_votes = {e['id']: e['vote'] for e in expected['result']['experts']}
            if opinions != expected_votes:
                raise ValueError('Original native opinions differ from resident')
            case.update(native_votes=opinions, v3_original_mean=v3_score, pass_all_members=True)
            budget.finish(operation_id, 'COMPLETED'); finished.add(operation_id); save()
        receipt['status'] = 'PASSED'; receipt['checkpoint_calls_this_run'] = 12
    except BaseException as error:
        receipt['status'] = 'FAILED'; receipt['error'] = type(error).__name__ + ': ' + str(error)
        for operation_id in operations:
            if operation_id not in finished:
                budget.finish(operation_id, 'FAILED'); finished.add(operation_id)
        raise
    finally:
        save()
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', required=True); parser.add_argument('--ledger', required=True)
    parser.add_argument('--parity', required=True); parser.add_argument('--output', required=True)
    parser.add_argument('--preflight', action='store_true')
    args = parser.parse_args()
    result = run(args.protocol, args.ledger, args.parity, args.output, args.preflight)
    print(json.dumps({k: result[k] for k in ('status', 'checkpoint_calls_this_run', 'checkpoint_calls', 'prepared_tensors_compared') if k in result}))
