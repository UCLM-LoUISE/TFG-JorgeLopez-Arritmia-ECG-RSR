"""Artificial archive-to-web export checks; no estimator fitting or inference."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import tempfile
import unittest

from ml.scripts.e5b_export import AUDITED_FILES, agreement, export, make_decision
from ml.src.rhythm.e5b_data import digest


def fixture(level='A'):
    leaves = [f'{family}_{seed}' for family in ('C1', 'C2', 'FCN') for seed in (42, 43, 44)]
    leaves += ['TCN', 'TST', 'SVM', 'LGBM']
    experts = {name: {'id': name, 'family': name.split('_')[0], 'preparation': 'artificial identity',
                      'checkpoint_hashes': [hashlib.sha256(name.encode()).hexdigest()],
                      'score_kind': 'margin' if name == 'SVM' else 'afib_score'} for name in leaves}
    experts['V3'] = {'id': 'V3', 'family': 'C1', 'preparation': 'artificial V3', 'score_kind': 'afib_score',
                      'checkpoint_hashes': [experts[f'C1_{seed}']['checkpoint_hashes'][0] for seed in (42, 43, 44)]}
    sets = {
        'A': {'V3': ['V3'], 'C2_42': ['C2_42']},
        'B': {name: [name] for name in ('V3', 'C2_42', 'FCN_42', 'TCN', 'TST', 'SVM', 'LGBM')},
        'C_flat': {name: [name] for name in leaves},
        'C_hier': {family: [name for name in leaves if name.split('_')[0] == family]
                   for family in ('C1', 'C2', 'FCN', 'TCN', 'TST', 'SVM', 'LGBM')},
    }
    manifest = {'schema': 'artificial', 'experts': experts,
                'sets': {name: {'blocks': blocks, 'block_order': list(blocks)} for name, blocks in sets.items()}}
    supports = [{'id': record + ':0', 'dataset': 'mitbih_original', 'version': '1.0.0',
                 'participant': record, 'participant_id': 'mitdb_subject_' + record, 'record_id': record,
                 'split': 'validation', 'channel': 'MLII', 'unit': 'mV', 'fs': 360,
                 'source_ref': f'mitbih_original/1.0.0/{record}/MLII',
                 'clock_id': f'mitbih_original/1.0.0/{record}/source-index',
                 'start_tick': 0, 'end_tick': 3600, 'truth': 'N' if record in ('108', '116') else 'AFIB'}
                for record in ('108', '203', '116', '217')]
    # These are invented test values, never presented as learned-model outputs.
    scores = {name: {row['id']: (.9 if row['truth'] == 'AFIB' else .1) for row in supports} for name in experts}
    scores['SVM'] = {row['id']: math.log(.9 / .1) if row['truth'] == 'AFIB' else math.log(.1 / .9) for row in supports}
    transformed = {name: {row['id']: (.9 if row['truth'] == 'AFIB' else .1) for row in supports} for name in experts}
    cohort = {'supports': supports, 'native_scores': scores,
              'native_predictions': {name: {row['id']: row['truth'] for row in supports} for name in experts},
              'execution_context': 'artificial fixture; no trained models'}
    parameters = {'penalty': 'l2', 'C': 1., 'fit_intercept': True, 'class_weight': None,
                  'solver': 'lbfgs', 'max_iter': 100, 'tol': 1e-6}
    calibrators = {name: {'id': name, 'expert': name, 'schema': 'e5b.sigmoid.v1', 'status': 'completed',
                          'kind': info['score_kind'], 'classes': ['N', 'AFIB'], 'parameters': dict(parameters),
                          'clip': None if name == 'SVM' else 1e-6, 'coef': 1., 'intercept': 0.,
                          'negative_slope': False, 'fit_participants': ['108', '203']}
                   for name, info in experts.items()}
    blocks = sets[level]
    row = {'id': f'P_to_Q/{level}/uniform', 'level': level, 'method': 'uniform', 'rep_id': 'P_to_Q',
           'sensitivity': False, 'status': 'completed', 'ids': ['116:0', '217:0'],
           'fit_participants': ['108', '203'], 'evaluation_participants': ['116', '217'],
           'blocks': blocks, 'block_order': list(blocks), 'weights': [1 / len(blocks)] * len(blocks),
           'calibrator_ids': {name: name for names in blocks.values() for name in names},
           'reported_scores': [.1, .9], 'decisions': ['N', 'AFIB'], 'selected_candidate_id': None,
           'metrics': {'macro_f1': 1.}}
    weighting = {'method': 'uniform', 'explanation': 'Artificial equal weights', 'vector_id': 'uniform',
                 'adjustment_participants': ['108', '203']}
    hashes = {'manifest': digest(manifest), 'cohort': digest(cohort)}
    return row, supports[2], manifest, cohort, calibrators, transformed, weighting, hashes


def make(values, index=0):
    row, support, manifest, cohort, calibrators, transformed, weighting, hashes = values
    return make_decision(row, index, support, manifest, cohort, calibrators, transformed, weighting, hashes)


def write_campaign(directory):
    row, _, manifest, cohort, calibrators, _, _, _ = fixture()
    manifest['cohort_hash'] = digest(cohort)
    values = {'manifest.json': manifest, 'cohort.json': cohort, 'calibrators.json': calibrators,
              'evaluations.json': [row], 'candidates.json': {'P_to_Q': {'A': []}}, 'ledger.json': [],
              'audit.json': {'status': 'passed', 'fixture': True},
              'freeze-receipt.json': {'manifest_hash': digest(manifest)}}
    for name, value in values.items():
        (directory / name).write_text(json.dumps(value, sort_keys=True))
    receipt = {'inputs': {name: hashlib.sha256((directory / name).read_bytes()).hexdigest() for name in AUDITED_FILES}}
    (directory / 'audit-receipt.json').write_text(json.dumps(receipt))
    return values


class DecisionExport(unittest.TestCase):
    def test_reference_is_attached_separately_and_cannot_change_decision(self):
        original = fixture()
        before = make(original)
        changed = deepcopy(original)
        changed[1]['truth'] = 'AFIB'
        after = make(changed)
        self.assertNotEqual(before['reference'], after['reference'])
        for field in ('result', 'experts', 'agreement', 'weighting'):
            self.assertEqual(before[field], after[field])

    def test_flat_checkpoints_are_not_claimed_as_family_votes(self):
        result = make(fixture('C_flat'))
        self.assertEqual(len(result['experts']), 13)
        self.assertNotIn('leaf_agreement', result)
        self.assertFalse(any('leaves' in row for row in result['experts']))

    def test_hierarchy_exposes_seven_families_and_thirteen_leaf_votes(self):
        result = make(fixture('C_hier'))
        self.assertEqual(len(result['experts']), 7)
        self.assertEqual(result['agreement']['counts']['N'], 7)
        self.assertEqual(result['leaf_agreement']['counts']['N'], 13)
        c1 = result['experts'][0]
        self.assertEqual(len(c1['leaves']), 3)
        self.assertAlmostEqual(sum(leaf['effective_weight'] for leaf in c1['leaves']), c1['effective_weight'])
        self.assertAlmostEqual(c1['leaves'][0]['effective_weight'], 1 / 21)

    def test_v3_is_one_calibrated_block_with_three_checkpoint_ids(self):
        result = make(fixture())
        self.assertEqual(result['agreement']['counts']['N'], 2)
        self.assertEqual(len(result['experts'][0]['checkpoint_sha256s']), 3)
        self.assertNotIn('leaf_agreement', result)

    def test_duplicate_checkpoint_influence_rejected(self):
        data = fixture()
        data[2]['experts']['C2_42']['checkpoint_hashes'] = data[2]['experts']['C1_42']['checkpoint_hashes'][:]
        with self.assertRaisesRegex(ValueError, 'duplicate checkpoint'):
            make(data)

    def test_duplicate_leaf_and_wrong_manifest_order_rejected(self):
        data = fixture()
        data[0]['blocks']['C2_42'] = ['V3']
        with self.assertRaises(ValueError):
            make(data)
        data = fixture()
        data[0]['block_order'].reverse()
        with self.assertRaisesRegex(ValueError, 'manifest block order'):
            make(data)

    def test_calibrator_population_and_expert_identity_are_bound(self):
        for field, value in (('fit_participants', ['116', '217']), ('expert', 'C2_42')):
            data = fixture()
            data[4]['V3'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'calibrator'):
                make(data)

    def test_native_transformed_and_calibrator_scores_are_traceable(self):
        result = make(fixture())
        expert = result['experts'][0]
        self.assertEqual(expert['native_prediction'], 'N')
        self.assertEqual(expert['native_score'], .1)
        self.assertEqual(expert['calibrator']['slope'], 1.)
        self.assertEqual(expert['calibrator']['sha256'], digest(fixture()[4]['V3']))
        data = fixture()
        data[5]['V3']['116:0'] = .2
        with self.assertRaisesRegex(ValueError, 'does not match calibrator'):
            make(data)

    def test_native_svm_margin_remains_distinct_from_transformed_score(self):
        result = make(fixture('B'))
        svm = next(row for row in result['experts'] if row['id'] == 'SVM')
        self.assertEqual(svm['native_kind'], 'margin')
        self.assertLess(svm['native_score'], 0)
        self.assertAlmostEqual(svm['transformed_score'], .1)

    def test_weights_must_have_full_length_and_sum_one(self):
        for weights in ([1.], [.2, .2], [-.1, 1.1], [float('nan'), 1.]):
            data = fixture()
            data[0]['weights'] = weights
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                make(data)

    def test_required_expert_missing_with_zero_weight_does_not_renormalize(self):
        data = fixture()
        data[0].update(weights=[1., 0.], reported_scores=[None, None], decisions=[None, None])
        data[4]['C2_42']['status'] = 'not_estimable'
        data[5]['C2_42']['116:0'] = None
        result = make(data)
        self.assertEqual(result['result']['status'], 'unavailable')
        self.assertIsNone(result['result']['decision'])
        self.assertEqual(result['agreement']['status'], 'not_estimable')
        self.assertEqual(result['result']['missing'], ['C2_42'])

    def test_reported_score_and_decision_must_match(self):
        for field, values in (('reported_scores', [.2, .9]), ('decisions', ['AFIB', 'AFIB'])):
            data = fixture()
            data[0][field] = values
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'export .* disagreement'):
                make(data)

    def test_unknown_method_or_wrong_temporal_identity_rejected(self):
        for field, value in (('method', 'medical_confidence'), ('ids', ['other', '217:0'])):
            data = fixture()
            data[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                make(data)
        data = fixture()
        data[1]['end_tick'] = 1800
        with self.assertRaisesRegex(ValueError, 'unsupported archive'):
            make(data)

    def test_attribution_and_professional_review_remain_pending(self):
        result = make(fixture())
        self.assertEqual(result['explanation'], {'signal_attribution': 'not_calculated', 'expert_review': 'pending'})
        self.assertEqual(result['provenance']['kind'], 'archived_experimental')
        self.assertEqual(result['timings']['base_inference'], 'not_measured')

    def test_agreement_is_not_the_weighted_decision(self):
        rows = [{'vote': vote, 'effective_weight': weight, 'status': 'available'} for vote, weight
                in (('AFIB', .1), ('AFIB', .1), ('N', .8))]
        result = agreement(rows)
        self.assertEqual(result['status'], 'majority_AFIB')
        self.assertEqual(result['weight_mass']['N'], .8)
        with self.assertRaisesRegex(ValueError, 'requires experts'):
            agreement([])


class ArchiveExport(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.originals = write_campaign(self.directory)

    def test_audited_export_binds_index_and_decision_file_hashes(self):
        result = export(self.directory)
        self.assertEqual(result['configurations'], 1)
        self.assertEqual(result['decisions'], 2)
        index = json.loads(Path(result['index']).read_text())
        config = index['configurations'][0]
        content = self.directory / 'web' / config['decisions_file']
        self.assertEqual(config['decisions_sha256'], hashlib.sha256(content.read_bytes()).hexdigest())
        self.assertEqual(json.loads(content.read_text())['decisions'][0]['result']['decision'], 'N')
        for name, value in self.originals.items():
            self.assertEqual(json.loads((self.directory / name).read_text()), value)

    def test_does_not_overwrite_an_existing_export(self):
        export(self.directory)
        original = (self.directory / 'web' / 'index.json').read_bytes()
        with self.assertRaises(FileExistsError):
            export(self.directory)
        self.assertEqual((self.directory / 'web' / 'index.json').read_bytes(), original)

    def test_passed_flag_alone_cannot_replace_bound_audit(self):
        (self.directory / 'audit-receipt.json').write_text(json.dumps({'inputs': {}}))
        with self.assertRaisesRegex(ValueError, 'lacks required artifact hashes'):
            export(self.directory)
        self.assertFalse((self.directory / 'web').exists())

    def test_changed_audited_evaluations_and_audit_receipt_fail(self):
        (self.directory / 'evaluations.json').write_text('[]')
        with self.assertRaisesRegex(ValueError, 'audited artifact changed'):
            export(self.directory)

    def test_changed_audit_json_cannot_reuse_an_old_receipt(self):
        (self.directory / 'audit.json').write_text(json.dumps({'status': 'passed', 'fixture': 'different'}))
        with self.assertRaisesRegex(ValueError, 'audited artifact changed: audit.json'):
            export(self.directory)

    def test_receipt_traversal_is_rejected(self):
        path = self.directory / 'audit-receipt.json'
        receipt = json.loads(path.read_text())
        receipt['inputs']['../outside.json'] = 'a' * 64
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, 'unsafe audit receipt path'):
            export(self.directory)

    def test_failed_independent_audit_does_not_export(self):
        (self.directory / 'audit.json').write_text(json.dumps({'status': 'failed'}))
        with self.assertRaisesRegex(ValueError, 'independent audit required'):
            export(self.directory)


if __name__ == '__main__':
    unittest.main()
