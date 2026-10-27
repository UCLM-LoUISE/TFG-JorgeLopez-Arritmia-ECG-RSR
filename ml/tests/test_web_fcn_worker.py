"""#142 CPU engineering fixtures only: manufactured weights, no train or dataset."""
import hashlib
import copy
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rhythm.fcn_model import FCN
from rhythm.web_fcn_worker import (ResidentFcn, validate_configuration, validate_scientific_approvals,
                                  validate_authority_scope, PROFILE, POLICY, REAL_HASHES, REAL_RECIPE_HASH,
                                  TECHNICAL_AUTHORITY, SCIENTIFIC_AUTHORITY, TECHNICAL_LIMITS, TECHNICAL_CAMPAIGN,
                                  BINDING, RUNTIME_FILES)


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


def technical_scope_fixture(root):
    """Manufactured authority metadata only, without even manufacturing weights."""
    manifest, approvals, _ = approval_fixture(root)
    del manifest['approvals'], manifest['academic_resolution']
    manifest.update(authority_profile=TECHNICAL_AUTHORITY, model_id='fcn-wang-seed42',
                    model_version='issue123_fcn_screening_01', checkpoint_epoch=14)
    subjects = {key: {'path': row['subject_path'], 'document_sha256': row['subject_sha256'],
                      'object_sha256': row['subject_object_sha256'], 'object_hash_algorithm': row['subject_object_hash_algorithm']}
                for key, row in approvals.items()}
    d01 = {'schema': 'issue142_documentary_author_decision_record/1.0.0',
           'decision_id': 'H142-D01-MANIFEST-POLICY', 'decision': 'ACCEPTED_FOR_ISSUE142_EXPERIMENTAL_INTEGRATION_ONLY',
           'author': 'ARTIFICIAL TEST', 'D02': 'PENDING_ACADEMIC_SCOPE_RESOLUTION',
           'operational_authority_created': False, 'verified_subjects': copy.deepcopy(subjects)}
    windows = [{'window_id': f'artificial-window/{rid}/{start}', 'record_id': rid, 'split': split,
                'source_ref': f'artificial/{rid}', 'clock_id': f'artificial/{rid}/clock',
                'signal_epoch_id': f'artificial/{rid}/epoch', 'start_tick': start, 'end_tick': start + 3600,
                'x_sha256': 'a' * 64, 'tensor_sha256': 'b' * 64}
               for rid, split in [('100', 'train'), ('203', 'validation')] for start in [0, 3600]]
    proposal = {'schema': 'issue142_preregistration_proposal/1.0.0', 'status': 'PREPARED_NOT_APPROVED', 'approved': False,
                'profile': {**PROFILE, 'dtype': 'float32'}, 'device': 'cpu', 'threads': 4, 'batch': 1,
                'tolerances': {'atol': 0, 'rtol': 0}, 'max_total_campaign_forwards': 8, 'routes': ['offline', 'web'],
                'windows': copy.deepcopy(windows), 'model': {'selected_attempt': 'issue123_fcn_screening_01', 'seed': 42,
                'checkpoint_epoch': 14, 'refit': 'NO_REFIT_THIS_VERSION', 'recipe_sha256': REAL_RECIPE_HASH,
                'artifact_hashes': {manifest['paths'][key]: value for key, value in REAL_HASHES.items()}},
                'runtime_sources': {'historical/source.py': 'historical_only_not_current_execution_identity'}}
    scope = {'schema': 'issue142_engineering_equivalence_scope/1.0.0', 'approved': True, 'revoked': False,
             'execution_authorized': False, 'allows_scientific_promotion': False,
             'decision': 'APPROVE_TECHNICAL_SCOPE_SEPARATION', 'purpose': 'BOUNDED_SOFTWARE_EQUIVALENCE_ONLY',
             'author': 'ARTIFICIAL TEST', 'decided_at': '2026-10-27T10:00:00Z', 'campaign_id': TECHNICAL_CAMPAIGN,
             'model_id': manifest['model_id'], 'model_version': manifest['model_version'], 'seed': 42,
             'checkpoint_epoch': 14, 'refit': 'NO_REFIT_THIS_VERSION',
             'academic_scope_status': 'PENDING_ACADEMIC_SCOPE_RESOLUTION', 'scientific_freeze_status': 'FREEZE_BLOCKED',
             'rf_g1g2_status': 'NOT_PERFORMED/BLOCKED', 'incremental_rr_status': 'PENDING',
             'limits': copy.deepcopy(TECHNICAL_LIMITS), 'subjects': subjects, 'windows': copy.deepcopy(windows),
             'd01_ref': {'path': 'private/d01.json', 'sha256': write(root, 'private/d01.json', d01)},
             'preregistration_ref': {'path': 'private/preregistration.json', 'sha256': write(root, 'private/preregistration.json', proposal)}}
    manifest['technical_scope'] = {'path': 'private/technical-scope.json', 'sha256': write(root, 'private/technical-scope.json', scope)}
    grant = {'schema': 'issue142_bounded_inference/1.0.0', 'approved': True, 'revoked': False,
             'operation': 'bounded_fcn_equivalence', 'author': 'ARTIFICIAL TEST', 'authorization_id': TECHNICAL_CAMPAIGN,
             'model_id': manifest['model_id'], 'model_version': manifest['model_version'], 'max_forwards': 8,
             'routes': ['offline', 'web'], 'tolerances': {'atol': 0, 'rtol': 0}, 'windows': copy.deepcopy(windows),
             'created_at': '2026-10-27T11:00:00Z', 'expires_at': '2026-10-27T13:00:00Z'}
    return manifest, grant, scope, d01, proposal


class TechnicalScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='issue142-technical-authority-fixture-')
        self.root = Path(self.temp.name)
        self.manifest, self.grant, self.scope, self.d01, self.proposal = technical_scope_fixture(self.root)
        self.now = datetime(2026, 10, 27, 12, tzinfo=timezone.utc)

    def tearDown(self):
        self.temp.cleanup()

    def save(self):
        self.scope['d01_ref']['sha256'] = write(self.root, 'private/d01.json', self.d01)
        self.scope['preregistration_ref']['sha256'] = write(self.root, 'private/preregistration.json', self.proposal)
        self.manifest['technical_scope']['sha256'] = write(self.root, 'private/technical-scope.json', self.scope)

    def validate(self):
        return validate_authority_scope(self.root, self.manifest, self.grant, self.now)

    def test_technical_scope_passes_without_promoting_or_loading_weights(self):
        before = copy.deepcopy((self.manifest, self.scope, self.d01, self.proposal))
        with patch('torch.load', side_effect=AssertionError('no trained weights')), \
             patch.object(FCN, 'forward', side_effect=AssertionError('no forward')):
            self.validate()
        self.assertEqual(before, (self.manifest, self.scope, self.d01, self.proposal))
        self.assertNotIn('freeze_decision', self.scope)
        self.assertFalse(self.scope['execution_authorized'])

    def test_technical_scope_cannot_be_used_by_scientific_promotion_validator(self):
        with self.assertRaisesRegex(PermissionError, 'authority_profile_invalid'):
            validate_scientific_approvals(self.root, self.manifest)

    def test_unknown_null_empty_profile_never_falls_back(self):
        for value in (None, '', False, 'engineering_equivalence/2.0.0', {}):
            with self.subTest(value=value):
                self.manifest['authority_profile'] = value
                with self.assertRaisesRegex(PermissionError, 'authority_profile_invalid'):
                    self.validate()

    def test_historical_profile_still_requires_scientific_decisions(self):
        manifest, _, resolution = approval_fixture(self.root)
        for explicit in (False, True):
            with self.subTest(explicit=explicit):
                if explicit:
                    manifest['authority_profile'] = SCIENTIFIC_AUTHORITY
                validate_authority_scope(self.root, manifest, self.grant, self.now)
        resolution['decision'] = 'PENDING_ACADEMIC_SCOPE_RESOLUTION'
        manifest['academic_resolution']['sha256'] = write(self.root, 'private/scope.json', resolution)
        with self.assertRaisesRegex(PermissionError, 'academic_dependency_not_resolved'):
            validate_authority_scope(self.root, manifest, self.grant, self.now)

    def test_mixed_manifest_authorities_rejected_even_empty(self):
        for key in ('approvals', 'academic_resolution', 'academic_dependency_applicable', 'freeze_decision'):
            with self.subTest(key=key):
                self.manifest[key] = {}
                with self.assertRaisesRegex(PermissionError, 'technical_scope_invalid'):
                    self.validate()
                del self.manifest[key]

    def test_scope_cannot_assert_promotion_or_resolve_academic_scope(self):
        for key in ('freeze_decision', 'academic_resolution', 'academic_dependency_applicable', 'promotion_approved'):
            with self.subTest(key=key):
                self.scope[key] = False
                self.save()
                with self.assertRaisesRegex(PermissionError, 'technical_scope_invalid'):
                    self.validate()
                del self.scope[key]

    def test_scope_exact_flags_identity_and_pending_statuses(self):
        cases = {'schema': 'wrong', 'approved': 1, 'revoked': True, 'execution_authorized': True,
                 'allows_scientific_promotion': True, 'decision': 'APPROVED', 'purpose': 'SCIENTIFIC_PROMOTION',
                 'campaign_id': 'replacement-id', 'model_id': 'other', 'model_version': 'other', 'seed': 43,
                 'checkpoint_epoch': 15, 'refit': 'REFIT', 'academic_scope_status': 'REQUIREMENT_SATISFIED',
                 'scientific_freeze_status': 'APPROVED', 'rf_g1g2_status': 'COMPLETED',
                 'incremental_rr_status': 'ANSWERED', 'author': '  '}
        for key, bad in cases.items():
            with self.subTest(key=key):
                original = self.scope[key]
                self.scope[key] = bad
                self.save()
                with self.assertRaises(PermissionError):
                    self.validate()
                self.scope[key] = original

    def test_manifest_model_identity_matches_scope(self):
        for key in ('model_id', 'model_version', 'checkpoint_epoch'):
            with self.subTest(key=key):
                original = self.manifest[key]
                self.manifest[key] = 'other'
                with self.assertRaisesRegex(PermissionError, 'technical_scope_invalid'):
                    self.validate()
                self.manifest[key] = original

    def test_limits_exact_zero_and_cpu_no_extra_operations(self):
        for key, bad in [('device', 'cuda'), ('precision', 'float16'), ('batch', True), ('threads', 8),
                         ('max_forwards', 9), ('routes', ['web', 'offline']), ('tolerances', {'atol': 1e-6, 'rtol': 0})]:
            with self.subTest(key=key):
                original = self.scope['limits'][key]
                self.scope['limits'][key] = bad
                self.save()
                with self.assertRaises(PermissionError):
                    self.validate()
                self.scope['limits'][key] = original

    def test_decision_dates_require_utc_real_calendar_and_precede_grant(self):
        for bad in ('2026-02-30T10:00:00Z', '2026-10-27T10:00:00+00:00', '2026-10-27',
                    '2026-10-27T10:00:00.1234567Z', '2026-10-27T11:00:01Z', '2026-10-28T10:00:00Z'):
            with self.subTest(bad=bad):
                self.scope['decided_at'] = bad
                self.save()
                with self.assertRaises(PermissionError):
                    self.validate()

    def test_utc_microseconds_valid(self):
        self.scope['decided_at'] = '2026-10-27T10:00:00.123456Z'
        self.save()
        self.validate()

    def test_separate_operational_go_required_even_valid_scope(self):
        cases = {'approved': False, 'revoked': True, 'schema': 'wrong', 'author': '',
                 'operation': 'scientific_promotion', 'authorization_id': 'new-budget', 'model_id': 'other',
                 'model_version': 'other', 'max_forwards': 9, 'routes': ['web'], 'tolerances': {'atol': 1e-6, 'rtol': 0}}
        for key, bad in cases.items():
            with self.subTest(key=key):
                original = self.grant[key]
                self.grant[key] = bad
                with self.assertRaises(PermissionError):
                    self.validate()
                self.grant[key] = original

    def test_operational_go_dates_expiry_future_lifetime_and_calendar(self):
        cases = [('expires_at', '2026-10-27T12:00:00Z'), ('created_at', '2026-10-27T12:00:01Z'),
                 ('expires_at', '2026-10-28T11:00:01Z'), ('created_at', '2026-02-30T11:00:00Z'),
                 ('expires_at', '2026-10-27T13:00:00+00:00'), ('expires_at', '2026-10-27T13:00:00.1234567Z')]
        for key, bad in cases:
            with self.subTest(key=key, bad=bad):
                original = self.grant[key]
                self.grant[key] = bad
                with self.assertRaises(PermissionError):
                    self.validate()
                self.grant[key] = original

    def test_pinned_scope_integrity_permissions_and_symlink(self):
        target = self.root / 'private/technical-scope.json'
        target.write_bytes(target.read_bytes() + b' ')
        with self.assertRaisesRegex(ValueError, 'artifact_hash_mismatch'):
            self.validate()
        self.save()
        target.chmod(0o644)
        with self.assertRaisesRegex(PermissionError, 'private_file_required'):
            self.validate()
        target.chmod(0o600)
        (self.root / 'private/link').symlink_to(target)
        self.manifest['technical_scope']['path'] = 'private/link'
        with self.assertRaisesRegex(PermissionError, 'symlink_not_allowed'):
            self.validate()

    def test_d01_and_preregistration_files_require_private_permissions_and_integrity(self):
        for name in ('d01.json', 'preregistration.json'):
            with self.subTest(name=name):
                target = self.root / 'private' / name
                target.chmod(0o644)
                with self.assertRaisesRegex(PermissionError, 'private_file_required'):
                    self.validate()
                target.chmod(0o600)
                original = target.read_bytes()
                target.write_bytes(original + b' ')
                with self.assertRaisesRegex(ValueError, 'artifact_hash_mismatch'):
                    self.validate()
                target.write_bytes(original)

    def test_d01_integrity_and_exact_decision(self):
        for key, bad in [('schema', 'wrong'), ('decision_id', 'other'), ('decision', 'ACCEPT_COMPLETE_MANIFEST'),
                         ('author', ' '), ('D02', 'REQUIREMENT_SATISFIED'), ('operational_authority_created', True)]:
            with self.subTest(key=key):
                original = self.d01[key]
                self.d01[key] = bad
                self.save()
                with self.assertRaises(PermissionError):
                    self.validate()
                self.d01[key] = original

    def test_subject_metadata_cannot_be_rebound(self):
        for key in ('path', 'document_sha256', 'object_sha256', 'object_hash_algorithm'):
            with self.subTest(key=key):
                original = self.scope['subjects']['academic_manifest'][key]
                self.scope['subjects']['academic_manifest'][key] = 'other'
                self.save()
                with self.assertRaises(PermissionError):
                    self.validate()
                self.scope['subjects']['academic_manifest'][key] = original

    def test_document_tampering_rejected_without_changing_d01(self):
        target = self.root / self.scope['subjects']['academic_manifest']['path']
        target.write_bytes(target.read_bytes() + b'tampered')
        with self.assertRaisesRegex(ValueError, 'artifact_hash_mismatch'):
            self.validate()

    def test_d01_and_scope_consistent_wrong_object_still_rejected(self):
        for key in ('academic_manifest', 'temporal_policy'):
            with self.subTest(key=key):
                original = self.scope['subjects'][key]['object_sha256']
                self.scope['subjects'][key]['object_sha256'] = '0' * 64
                self.d01['verified_subjects'][key]['object_sha256'] = '0' * 64
                self.save()
                with self.assertRaisesRegex(PermissionError, 'technical_scope_subject_mismatch'):
                    self.validate()
                self.scope['subjects'][key]['object_sha256'] = original
                self.d01['verified_subjects'][key]['object_sha256'] = original

    def test_proposal_is_fixed_inputs_not_historical_runtime_authority(self):
        self.proposal['runtime_sources'] = {'different/historical/runtime': 'not-current'}
        self.save()
        self.validate()

    def test_proposal_scientific_recipe_and_constraints_immutable(self):
        for key, bad in [('approved', True), ('status', 'APPROVED'), ('device', 'cuda'), ('threads', 8),
                         ('batch', True), ('max_total_campaign_forwards', 9), ('profile', {**PROFILE, 'dtype': 'float64'}),
                         ('routes', ['web']), ('tolerances', {'atol': 0, 'rtol': 1e-6})]:
            with self.subTest(key=key):
                original = self.proposal[key]
                self.proposal[key] = bad
                self.save()
                with self.assertRaisesRegex(PermissionError, 'technical_scope_preregistration_mismatch'):
                    self.validate()
                self.proposal[key] = original

    def test_proposal_model_artifact_or_recipe_change_rejected(self):
        cases = {'selected_attempt': 'other', 'seed': 43, 'checkpoint_epoch': 15, 'refit': 'REFIT',
                 'recipe_sha256': '0' * 64, 'artifact_hashes': {}}
        for key, bad in cases.items():
            with self.subTest(key=key):
                original = self.proposal['model'][key]
                self.proposal['model'][key] = bad
                self.save()
                with self.assertRaisesRegex(PermissionError, 'technical_scope_preregistration_mismatch'):
                    self.validate()
                self.proposal['model'][key] = original

    def test_scope_windows_are_exact_ordered_ten_field_binding(self):
        original = copy.deepcopy(self.scope['windows'])
        for mutation in ('extra', 'missing', 'reorder', 'hash', 'fifth'):
            with self.subTest(mutation=mutation):
                self.scope['windows'] = copy.deepcopy(original)
                if mutation == 'extra':
                    self.scope['windows'][0]['label'] = 'AFIB'
                elif mutation == 'missing':
                    del self.scope['windows'][0]['tensor_sha256']
                elif mutation == 'reorder':
                    self.scope['windows'].reverse()
                elif mutation == 'hash':
                    self.scope['windows'][0]['x_sha256'] = '0' * 64
                else:
                    self.scope['windows'].append(copy.deepcopy(original[0]))
                self.save()
                with self.assertRaises(PermissionError):
                    self.validate()

    def test_identically_mutated_window_boolean_tick_or_test_record_rejected(self):
        originals = copy.deepcopy((self.scope['windows'], self.grant['windows'], self.proposal['windows']))
        for key, bad in [('start_tick', False), ('record_id', '999'), ('split', 'test'), ('x_sha256', 'bad')]:
            with self.subTest(key=key):
                for rows in (self.scope['windows'], self.grant['windows'], self.proposal['windows']):
                    rows[0][key] = bad
                self.save()
                with self.assertRaises(PermissionError):
                    self.validate()
                self.scope['windows'], self.grant['windows'], self.proposal['windows'] = copy.deepcopy(originals)

    def test_real_configuration_dispatch_precedes_artifact_read_and_deserialization(self):
        self.manifest.update(schema='issue142_fcn_operational/1.0.0', approved=True, kind='real',
                             profile=PROFILE, temporal_policy_ref=POLICY, hashes=REAL_HASHES,
                             recipe_sha256=REAL_RECIPE_HASH,
                             runtime_sources={source: write(self.root, source, b'ARTIFICIAL RUNTIME') for source in RUNTIME_FILES})
        config = {'schema': 'issue142_fcn_executor_config/1.0.0', 'manifest_path': 'private/manifest.json',
                  'manifest_sha256': write(self.root, 'private/manifest.json', self.manifest),
                  'authorization_path': 'private/authorization.json',
                  'authorization_sha256': write(self.root, 'private/authorization.json', self.grant)}
        write(self.root, 'private/config.json', config)
        with patch('rhythm.web_fcn_worker.validate_authority_scope', side_effect=PermissionError('authority_scope_gate')) as gate, \
             patch('torch.load', side_effect=AssertionError('must not deserialize')):
            with self.assertRaisesRegex(PermissionError, 'authority_scope_gate'):
                validate_configuration(self.root, 'private/config.json')
        gate.assert_called_once()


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

    def test_explicit_revoked_flag_before_deserialization(self):
        self.grant['revoked'] = True
        self.update_grant()
        with patch('torch.load', side_effect=AssertionError('must not deserialize')):
            with self.assertRaisesRegex(PermissionError, 'authorization_invalid'):
                self.resident()

    def test_duplicate_window_identity_cannot_alias_pairs(self):
        self.grant['windows'][1]['window_id'] = self.grant['windows'][0]['window_id']
        self.update_grant()
        with patch('torch.load', side_effect=AssertionError('must not deserialize')):
            with self.assertRaisesRegex(PermissionError, 'window_scope_invalid'):
                self.resident()

    def test_stop_marker_blocks_reserved_forward_before_claim(self):
        worker = self.resident()
        request = self.reserve()
        write(self.root, 'private/state/STOP_REQUESTED.json', {'error_code': 'fixture_stop'})
        with patch.object(worker.model, 'forward', side_effect=AssertionError('stopped campaign')):
            with self.assertRaisesRegex(PermissionError, 'campaign_stopped'):
                worker.predict(request)
        self.assertFalse((self.root / 'private/state' / ('forward-' + request['key'] + '.claim')).exists())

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

    def test_concurrent_workers_only_one_can_claim_a_reserved_forward(self):
        workers = [self.resident(), self.resident()]
        request = self.reserve()
        barrier = threading.Barrier(2)
        def execute(worker):
            barrier.wait(timeout=5)
            try:
                return worker.predict(request)
            except FileExistsError as exc:
                return exc
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(execute, workers))
        self.assertEqual(sum(isinstance(value, dict) for value in results), 1)
        self.assertEqual(sum(isinstance(value, FileExistsError) for value in results), 1)

    def test_ninth_persistent_operation_rejected_before_forward(self):
        worker = self.resident()
        request = self.reserve()
        state = json.loads((self.root / 'private/state/state.json').read_bytes())
        for index in range(8):
            state['operations'][str(index) * 64] = copy.deepcopy(state['operations'][request['key']])
        request['state_sha256'] = write(self.root, 'private/state/state.json', state)
        with patch.object(worker.model, 'forward', side_effect=AssertionError('ninth forward denied')):
            with self.assertRaisesRegex(PermissionError, 'persistent_reservation_required'):
                worker.predict(request)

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
