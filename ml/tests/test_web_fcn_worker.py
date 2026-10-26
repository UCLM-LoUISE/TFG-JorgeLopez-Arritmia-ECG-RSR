"""#142 CPU engineering fixtures only: manufactured weights, no train or dataset."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rhythm.fcn_model import FCN
from rhythm.web_fcn_worker import ResidentFcn, validate_configuration, validate_scientific_approvals, PROFILE, POLICY, REAL_HASHES, REAL_RECIPE_HASH


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(root, name, value):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    data = value if isinstance(value, bytes) else json.dumps(value).encode()
    target.write_bytes(data)
    target.chmod(0o600)
    return digest(data)


def fixture(root):
    # No optimizer, gradients, normalizer fitting or genuine checkpoint loading.
    torch.set_num_threads(4)
    model = FCN()
    state = model.state_dict()
    for name, value in state.items():
        value.zero_()
        if name.endswith('running_var'):
            value.fill_(1)
    normalizer = {'method': 'train_global_zscore_v1', 'mu': 0, 'sigma': 1, 'n': 3600,
                  'window_count': 1, 'window_samples': 3600, 'ddof': 0, 'epsilon': 1e-8,
                  'dtype_accumulation': 'float64', 'dtype_output': 'float32'}
    buffer = io.BytesIO()
    torch.save({'state_dict': state, 'normalizer': normalizer, 'class_weights': [1, 1], 'epoch': 14}, buffer)
    recipe = {'seed': 42, 'fixture_only': True}
    blobs = {'checkpoint': buffer.getvalue(), 'transform': json.dumps(normalizer).encode(),
             'executed_config': json.dumps({'design': recipe, 'batch': 16}).encode()}
    manifest = {'schema': 'issue142_fcn_operational/1.0.0', 'kind': 'fixture', 'approved': True,
                'model_id': 'manufactured-fcn', 'model_version': 'fixture-only', 'profile': PROFILE,
                'temporal_policy_ref': POLICY, 'checkpoint_epoch': 14,
                'paths': {k: f'private/{k}' for k in blobs}, 'hashes': {}, 'recipe_path': 'private/recipe.json',
                'recipe_sha256': write(root, 'private/recipe.json', recipe)}
    for key, data in blobs.items():
        manifest['hashes'][key] = write(root, manifest['paths'][key], data)
    manifest_sha = write(root, 'private/manifest.json', manifest)
    values = ((np.arange(3600) % 64) / 64 - .5).tolist()
    now = datetime.now(timezone.utc)
    windows = [{'window_id': f'artificial-window/{rid}/{start}', 'record_id': rid, 'split': split, 'source_ref': f'artificial/{rid}',
                'clock_id': f'artificial/{rid}/clock', 'signal_epoch_id': f'artificial/{rid}/epoch',
                'start_tick': start, 'end_tick': start + 3600,
                'x_sha256': digest(np.asarray(values, dtype='<f8').tobytes()),
                'tensor_sha256': digest(np.asarray(values, dtype='<f4').tobytes())}
               for rid, split in [('100', 'train'), ('203', 'validation')] for start in [0, 3600]]
    grant = {'schema': 'issue142_bounded_inference/1.0.0', 'approved': True, 'operation': 'bounded_fcn_equivalence',
             'author': 'ARTIFICIAL TEST', 'authorization_id': 'fixture-only', 'manifest_sha256': manifest_sha,
             'model_id': manifest['model_id'], 'model_version': manifest['model_version'], 'max_forwards': 8,
             'routes': ['offline', 'web'], 'tolerances': {'atol': 0, 'rtol': 0}, 'windows': windows,
             'created_at': now.isoformat(), 'expires_at': (now + timedelta(hours=1)).isoformat()}
    config = {'schema': 'issue142_fcn_executor_config/1.0.0', 'manifest_path': 'private/manifest.json',
              'manifest_sha256': manifest_sha, 'authorization_path': 'private/authorization.json',
              'authorization_sha256': write(root, 'private/authorization.json', grant), 'state_dir': 'private/state'}
    write(root, 'private/config.json', config)
    return config, manifest, grant, values


def approval_fixture(root):
    base = 'ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/'
    manifest = {'paths': {'checkpoint': base + 'checkpoint.pt', 'transform': base + 'transform.json',
                          'executed_config': base + 'executed_config.json'}, 'approved_subjects': {}, 'approvals': {}}
    academic = {'issue': 139, 'proposed_schema_label': 'rhythm_freeze_draft/1.0.0', 'scenario': 'A',
                'limited_author_decisions': {'selected_attempt': 'issue123_fcn_screening_01', 'selected_seed': 42,
                                            'selected_checkpoint_epoch': 14, 'refit': 'NO_REFIT_THIS_VERSION'},
                'artifact': {'selected_checkpoint': {'path': manifest['paths']['checkpoint'], 'sha256': REAL_HASHES['checkpoint']}},
                'preparation': {'normalizer': {'path': manifest['paths']['transform'], 'sha256': REAL_HASHES['transform']}},
                'recipe': {'executed_config': {'path': manifest['paths']['executed_config'], 'sha256': REAL_HASHES['executed_config']},
                           'source_config': {'sha256': REAL_RECIPE_HASH}, 'seed': 42, 'checkpoint_epoch': 14}}
    temporal = {'temporal_policy_id': 'rhythm_nonoverlap_10s', 'revision': '1.0.0', 'duration_seconds': 10,
                'stride_seconds': 10, 'first_decision_offset_seconds': 10}
    paths = {'academic_manifest': 'docs/ml/issue_139_finalistas_estabilidad_freeze.md',
             'temporal_policy': 'docs/architecture/temporal_policy_10s_nonoverlap_v1.md'}
    approvals = {}
    for key, subject in [('academic_manifest', academic), ('temporal_policy', temporal)]:
        block = json.dumps(subject, indent=2)
        doc_sha = write(root, paths[key], ('ARTIFICIAL TEST ONLY\n```json\n' + block + '\n```\n').encode())
        approval = {'schema': 'issue142_scientific_acceptance/1.0.0', 'approved': True, 'author': 'ARTIFICIAL TEST',
                    'approved_at': datetime.now(timezone.utc).isoformat(), 'subject_path': paths[key], 'subject_sha256': doc_sha,
                    'decision': 'ACCEPT_COMPLETE_MANIFEST' if key == 'academic_manifest' else 'ACCEPT_TEMPORAL_POLICY',
                    'freeze_decision': 'APPROVED', 'subject_object_sha256': digest(block.encode()) if key == 'academic_manifest' else POLICY.rsplit(':', 1)[1],
                    'subject_object_hash_algorithm': 'sha256_utf8_json_block' if key == 'academic_manifest' else 'sha256_canonical_issue120'}
        approvals[key] = approval
        manifest['approved_subjects'][key] = doc_sha
        manifest['approvals'][key] = {'path': f'private/{key}-acceptance.json',
                                     'sha256': write(root, f'private/{key}-acceptance.json', approval)}
    resolution = {'schema': 'issue142_academic_applicability/1.0.0', 'author': 'ARTIFICIAL TEST',
                  'decided_at': datetime.now(timezone.utc).isoformat(), 'rationale': 'Manufactured documented decision',
                  'academic_object_sha256': approvals['academic_manifest']['subject_object_sha256'], 'decision': 'NOT_APPLICABLE',
                  'evidence': [{'path': 'private/artificial-evidence.txt', 'sha256': write(root, 'private/artificial-evidence.txt', b'ARTIFICIAL TEST')} ]}
    manifest['academic_resolution'] = {'path': 'private/scope.json', 'sha256': write(root, 'private/scope.json', resolution)}
    return manifest, approvals, resolution


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='issue142-fcn-fixture-')
        self.root = Path(self.temp.name)
        self.config, self.manifest, self.grant, self.values = fixture(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def resident(self):
        return ResidentFcn(self.root, 'private/config.json', fixture_only=True)

    def update_grant(self):
        self.config['authorization_sha256'] = write(self.root, 'private/authorization.json', self.grant)
        write(self.root, 'private/config.json', self.config)

    def reserve(self, key='a' * 64, route='web', index=0):
        binding = self.grant['windows'][index]
        state = {'authorization_sha256': self.config['authorization_sha256'], 'stopped': False,
                 'operations': {key: {'status': 'RESERVED', 'token': 'fixture-token', 'binding': binding, 'route': route}}}
        sha = write(self.root, 'private/state/state.json', state)
        return {'key': key, 'token': 'fixture-token', 'route': route, 'binding': binding,
                'state_sha256': sha, 'X': list(self.values)}

    def test_load_has_no_forward(self):
        with patch.object(FCN, 'forward', side_effect=AssertionError('implicit forward')):
            worker = self.resident()
        self.assertFalse(worker.model.training)
        self.assertTrue(all(p.device.type == 'cpu' and p.dtype == torch.float32 and not p.requires_grad for p in worker.model.parameters()))

    def test_two_independent_routes_exact_with_immutable_bn(self):
        worker = self.resident()
        web = worker.predict(self.reserve())
        offline = worker.predict(self.reserve('b' * 64, 'offline'))
        self.assertEqual(web['scores'], [0.5, 0.5])
        self.assertEqual(web['scores'], offline['scores'])
        self.assertEqual(web['predicted_class'], 'N')
        self.assertTrue(web['batchnorm_unchanged'])
        self.assertEqual(web['tensor_sha256'], self.grant['windows'][0]['tensor_sha256'])

    def test_cpu_does_not_query_or_initialize_cuda(self):
        with patch('torch.cuda.is_available', side_effect=AssertionError('CUDA query')), \
             patch('torch.cuda.init', side_effect=AssertionError('CUDA initialization')):
            worker = self.resident()
            worker.predict(self.reserve())

    def test_denied_before_deserialization(self):
        self.grant['approved'] = False
        self.update_grant()
        with patch('torch.load', side_effect=AssertionError('must not deserialize')):
            with self.assertRaises(PermissionError):
                self.resident()

    def test_expired_before_deserialization(self):
        self.grant['expires_at'] = '2020-01-01T00:00:00Z'
        self.update_grant()
        with patch('torch.load', side_effect=AssertionError('must not deserialize')):
            with self.assertRaises(PermissionError):
                self.resident()

    def test_hash_mismatch_before_deserialization(self):
        (self.root / 'private/checkpoint').write_bytes(b'not the original fake checkpoint')
        with patch('torch.load', side_effect=AssertionError('must not deserialize')):
            with self.assertRaises(ValueError):
                self.resident()

    def test_fixture_cannot_be_loaded_as_real(self):
        with self.assertRaises(PermissionError):
            validate_configuration(self.root, 'private/config.json', fixture_only=False)

    def test_profile_mismatch(self):
        self.manifest['profile'] = {**PROFILE, 'unit': 'ADC_count'}
        self.config['manifest_sha256'] = write(self.root, 'private/manifest.json', self.manifest)
        write(self.root, 'private/config.json', self.config)
        with self.assertRaises(PermissionError):
            self.resident()

    def test_path_escape_and_symlink_rejected(self):
        self.config['manifest_path'] = '../not-permitted'
        write(self.root, 'private/config.json', self.config)
        with self.assertRaises((PermissionError, FileNotFoundError)):
            self.resident()
        self.config['manifest_path'] = 'private/link'
        (self.root / 'private/link').symlink_to(self.root / 'private/manifest.json')
        write(self.root, 'private/config.json', self.config)
        with self.assertRaises(PermissionError):
            self.resident()

    def test_invalid_tensor_has_no_forward(self):
        worker = self.resident()
        for values in ([0] * 3599, [True] * 3600, [math_nan()] * 3600):
            request = self.reserve()
            request['X'] = values
            with patch.object(worker.model, 'forward', side_effect=AssertionError('invalid input')):
                with self.assertRaises(ValueError):
                    worker.predict(request)

    def test_input_hash_and_preparation_hash_rejected(self):
        worker = self.resident()
        request = self.reserve()
        request['X'][0] += 1
        with self.assertRaisesRegex(ValueError, 'input_hash'):
            worker.predict(request)
        self.grant['windows'][0]['tensor_sha256'] = '0' * 64
        self.update_grant()
        worker = self.resident()
        with self.assertRaisesRegex(ValueError, 'prepared_tensor_hash'):
            worker.predict(self.reserve())

    def test_reservation_required(self):
        worker = self.resident()
        request = self.reserve()
        request['token'] = 'another'
        with self.assertRaises(PermissionError):
            worker.predict(request)

    def test_claim_survives_restart(self):
        worker = self.resident()
        request = self.reserve()
        worker.predict(request)
        another = self.resident()
        with self.assertRaises(FileExistsError):
            another.predict(request)

    def test_resident_revocation_blocks_before_forward(self):
        worker = self.resident()
        request = self.reserve()
        self.grant['approved'] = False
        self.update_grant()
        with patch.object(worker.model, 'forward', side_effect=AssertionError('revoked')):
            with self.assertRaises(PermissionError):
                worker.predict(request)

    def test_source_scope_mismatch(self):
        worker = self.resident()
        request = self.reserve()
        request['binding'] = {**request['binding'], 'record_id': '999'}
        with self.assertRaises(PermissionError):
            worker.predict(request)

    def test_scientific_subject_mapping_and_both_resolution_paths(self):
        manifest, _, resolution = approval_fixture(self.root)
        validate_scientific_approvals(self.root, manifest)
        resolution['decision'] = 'REQUIREMENT_SATISFIED'
        manifest['academic_resolution']['sha256'] = write(self.root, 'private/scope.json', resolution)
        validate_scientific_approvals(self.root, manifest)
        del manifest['academic_resolution']
        manifest['academic_dependency_applicable'] = False
        with self.assertRaises((PermissionError, ValueError)):
            validate_scientific_approvals(self.root, manifest)

    def test_unrelated_subject_approval_rejected(self):
        manifest, approvals, _ = approval_fixture(self.root)
        approvals['academic_manifest']['subject_path'] = 'private/unrelated.json'
        manifest['approvals']['academic_manifest']['sha256'] = write(self.root, 'private/academic_manifest-acceptance.json', approvals['academic_manifest'])
        with self.assertRaisesRegex(PermissionError, 'scientific_approval_missing'):
            validate_scientific_approvals(self.root, manifest)

    def test_temporal_approval_requires_exact_canonical_hash(self):
        manifest, approvals, _ = approval_fixture(self.root)
        approvals['temporal_policy']['subject_object_sha256'] = '0' * 64
        manifest['approvals']['temporal_policy']['sha256'] = write(self.root, 'private/temporal_policy-acceptance.json', approvals['temporal_policy'])
        with self.assertRaisesRegex(ValueError, 'temporal_subject_mismatch'):
            validate_scientific_approvals(self.root, manifest)

    def test_wrong_checkpoint_epoch(self):
        checkpoint = torch.load(io.BytesIO((self.root / 'private/checkpoint').read_bytes()), weights_only=True)
        checkpoint['epoch'] = 15
        buffer = io.BytesIO(); torch.save(checkpoint, buffer)
        self.manifest['hashes']['checkpoint'] = write(self.root, 'private/checkpoint', buffer.getvalue())
        self.config['manifest_sha256'] = write(self.root, 'private/manifest.json', self.manifest)
        self.grant['manifest_sha256'] = self.config['manifest_sha256']
        self.update_grant()
        with self.assertRaisesRegex(ValueError, 'checkpoint_metadata'):
            self.resident()


def math_nan():
    return float('nan')


if __name__ == '__main__':
    unittest.main()
