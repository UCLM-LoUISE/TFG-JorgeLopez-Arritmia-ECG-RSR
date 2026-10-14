"""Regresiones de software #121 con datos inventados, nunca ECG real.

Los arrays y bytes se construyen en memoria o directorios temporales de prueba.
Los métodos XQRS de arrays artificiales no son pilotos ni intentos científicos.
"""
from __future__ import annotations
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))

from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import numpy as np
from wfdb.io import annotation
from wfdb.processing import compare_annotations
from qrs_rr.matching import match_events, matcher_contract
from qrs_rr.evaluation import UnknownReferenceSymbol, aggregate_qrs_evaluations, evaluate_qrs, evaluate_rr, filter_reference_annotations, reference_mapping, validate_peaks, validate_reference_mapping

class ReferenceMappingTests(unittest.TestCase):

    def test_complete_installed_standard_mapping_and_explicit_sources(self):
        table = validate_reference_mapping()
        self.assertEqual(len(table), len(annotation.ann_label_table))
        self.assertEqual({row['code'] for row in table}, set(range(42)) - {15, 17})
        for row in table:
            self.assertIs(type(row['include']), bool)
            self.assertTrue(row['reason'])
            self.assertEqual(len(row['sources']), 3)
        changed = deepcopy(table)
        changed[1]['include'] = False
        with self.assertRaisesRegex(ValueError, 'mapping'):
            validate_reference_mapping(changed)

    def test_all_ectopic_difficult_beats_and_learning_are_included(self):
        beats = set('NLRaVFJASEj/QB?enfr')
        included = {row['symbol'] for row in reference_mapping() if row['include']}
        self.assertEqual(included, beats)
        symbols = sorted(beats)
        result = filter_reference_annotations(list(range(len(symbols))), symbols, start_sample=0, end_sample=3600)
        self.assertEqual(result['peaks'], list(range(len(symbols))))
        self.assertIn('?', symbols)
        self.assertIn('Q', symbols)

    def test_nonbeats_are_excluded_by_mapping_not_by_annotation_position(self):
        result = filter_reference_annotations(list(range(14)), ['N', '|', '^', '+', 'p', 't', 'u', 'x', '[', ']', '!', '(', ')', 'Q'], start_sample=0, end_sample=3600)
        self.assertEqual(result['peaks'], [0, 13])
        self.assertEqual(sum(result['excluded_nonbeat_by_symbol'].values()), 12)

    def test_unknown_symbol_blocks_and_retains_evidence(self):
        with self.assertRaises(UnknownReferenceSymbol) as context:
            filter_reference_annotations([1, 2, 3], ['N', 'new', 'Q'], start_sample=0, end_sample=3600)
        self.assertEqual(context.exception.unknown_annotations, [{'index': 1, 'sample': 2, 'symbol': 'new'}])
        json.dumps(context.exception.unknown_annotations, allow_nan=False)

    def test_semiclosed_interval_and_explicit_rdann_origin_are_equivalent(self):
        absolute = filter_reference_annotations([99, 100, 3699, 3700], ['N'] * 4, start_sample=100, end_sample=3700)
        shifted = filter_reference_annotations([0, 3599, 3600], ['N'] * 3, start_sample=100, end_sample=3700, sample_origin=100)
        self.assertEqual(absolute['peaks'], [0, 3599])
        self.assertEqual(shifted['peaks'], absolute['peaks'])
        self.assertEqual(absolute['outside_window_count'], 2)
        self.assertEqual(shifted['outside_window_count'], 1)

    def test_rdann_installed_range_is_inclusive_without_opening_a_file(self):
        fabricated = annotation.Annotation('fabricated', 'atr', sample=np.array([99, 100, 3699, 3700, 3701]), symbol=['N'] * 5, label_store=np.ones(5, dtype=int), subtype=np.zeros(5, dtype=int), chan=np.zeros(5, dtype=int), num=np.zeros(5, dtype=int), aux_note=[''] * 5)
        fabricated.apply_range(100, 3700)
        self.assertEqual(fabricated.sample.tolist(), [100, 3699, 3700])
        result = filter_reference_annotations(fabricated.sample, ['N'] * 3, start_sample=100, end_sample=3700)
        self.assertEqual(result['peaks'], [0, 3599])

    def test_duplicate_beats_and_unsorted_annotations_are_rejected(self):
        for samples, symbols in [([1, 1], ['N', 'Q']), ([2, 1], ['N', 'N'])]:
            with self.subTest(samples=samples), self.assertRaises(ValueError):
                filter_reference_annotations(samples, symbols, start_sample=0, end_sample=3600)
        result = filter_reference_annotations([1, 1], ['+', 'N'], start_sample=0, end_sample=3600)
        self.assertEqual(result['peaks'], [1])

    def test_record_identity_and_window_length_are_checked(self):
        with self.assertRaisesRegex(ValueError, 'otro registro'):
            filter_reference_annotations([1], ['N'], start_sample=0, end_sample=3600, annotation_record_id='202', expected_record_id='201')
        with self.assertRaises(ValueError):
            filter_reference_annotations([1], ['N'], start_sample=0, end_sample=3600, expected_record_id='201')
        with self.assertRaisesRegex(ValueError, '3.600'):
            filter_reference_annotations([1], ['N'], start_sample=0, end_sample=3599)

class QrsMatchingTests(unittest.TestCase):

    def test_strict_tolerance_both_signs(self):
        for delta in (-37, -36, -35, 35, 36, 37):
            with self.subTest(delta=delta):
                result = evaluate_qrs([100], [100 + delta])
                accepted = abs(delta) < 36
                self.assertEqual(result['TP'], int(accepted))
                self.assertEqual(result['FP'], int(not accepted))
                self.assertEqual(result['FN'], int(not accepted))
                self.assertEqual(result['signed_errors_samples'], [delta] if accepted else [])
                self.assertEqual(result['F1'], float(accepted))

    def test_nonempty_calls_declared_local_matcher(self):
        with patch('qrs_rr.evaluation.match_events', wraps=match_events) as comparator:
            result = evaluate_qrs([100, 300], [101, 300])
        self.assertEqual(comparator.call_count, 1)
        self.assertEqual(comparator.call_args.kwargs, {})
        self.assertEqual(result['matching_method'], matcher_contract()['id'])
        self.assertEqual(result['matching_version'], matcher_contract()['version'])
        self.assertEqual(result['matches'], [[0, 0], [1, 1]])

    def test_empty_wrapper_metrics_na_and_zero_are_distinct(self):
        cases = [([], [], None, None, None, 0, 0), ([], [10], None, 0, 0, 1, 0), ([10], [], 0, None, 0, 0, 1)]
        with patch('wfdb.processing.compare_annotations', side_effect=AssertionError('must not call')):
            for ref, det, se, ppv, f1, fp, fn in cases:
                with self.subTest(ref=ref, det=det):
                    result = evaluate_qrs(ref, det)
                    self.assertEqual((result['Se'], result['PPV'], result['F1']), (se, ppv, f1))
                    self.assertEqual((result['TP'], result['FP'], result['FN']), (0, fp, fn))
                    self.assertEqual(result['matches'], [])
                    self.assertIsNone(result['error_summary']['signed_errors_samples']['mean'])
                    json.dumps(result, allow_nan=False)

    def test_installed_comparator_cannot_handle_empty_sequences(self):
        for ref, det in [([], []), ([], [10]), ([10], [])]:
            with self.subTest(ref=ref, det=det), self.assertRaises((IndexError, ZeroDivisionError)):
                compare_annotations(np.array(ref, dtype=int), np.array(det, dtype=int), 36)

    def test_ties_follow_explicit_index_order_without_peak_reuse(self):
        self.assertEqual(evaluate_qrs([100], [90, 110])['matches'], [[0, 0]])
        result = evaluate_qrs([90, 110], [100])
        self.assertEqual(result['matches'], [[0, 0]])
        self.assertEqual((result['TP'], result['FP'], result['FN']), (1, 0, 1))

    def test_material_wfdb_collision_defect_preserved_separate_from_local_evaluation(self):
        ref, det = ([100, 110, 115, 130], [100, 130])
        raw = compare_annotations(np.array(ref), np.array(det), 36)
        self.assertEqual(raw.matching_sample_nums.tolist(), [0, -1, 0, 1])
        self.assertEqual((raw.tp, raw.fp, raw.fn), (3, -1, 1))
        local = evaluate_qrs(ref, det)
        self.assertEqual(local['matches'], [[0, 0], [3, 1]])
        self.assertEqual((local['TP'], local['FP'], local['FN']), (2, 0, 2))

    def test_peak_types_order_bounds_and_frozen_frequency(self):
        invalid = [[2, 1], [1, 1], [-1], [3600], [1.0], [True], [False, 1], np.array([True]), [[1]], [np.nan], [np.inf], '12', None, {1, 2}, frozenset({1}), bytearray(b'12')]
        for peaks in invalid:
            with self.subTest(peaks=peaks), self.assertRaises(ValueError):
                validate_peaks(peaks)
        for fs in (250, True, float('nan'), '360'):
            with self.subTest(fs=fs), self.assertRaises(ValueError):
                evaluate_qrs([1], [1], fs=fs)

    def test_signed_absolute_errors_units_and_linear_quantiles(self):
        result = evaluate_qrs([100, 300, 500], [65, 300, 535])
        self.assertEqual(result['signed_errors_samples'], [-35, 0, 35])
        self.assertEqual(result['absolute_errors_samples'], [35, 0, 35])
        self.assertEqual(result['signed_errors_seconds'], [-35 / 360, 0, 35 / 360])
        summary = result['error_summary']['signed_errors_samples']
        self.assertEqual(summary['mean'], 0)
        self.assertEqual(summary['p25'], -17.5)
        self.assertEqual(summary['p50'], 0)
        self.assertEqual(summary['p75'], 17.5)
        self.assertAlmostEqual(summary['p95'], 31.5)
        self.assertEqual(summary['quantile_method'], 'linear')
        json.dumps(result, allow_nan=False)

class RrEvaluationTests(unittest.TestCase):

    def rr(self, reference, detected):
        qrs = evaluate_qrs(reference, detected)
        result = evaluate_rr(reference, detected, qrs['matches'])
        for sequence in ('reference', 'detected'):
            total = sum((counts[sequence + '_intervals'] for counts in result['interval_accounting'].values()))
            total += result['unmatched_endpoint_' + sequence + '_interval_count']
            self.assertEqual(total, result[sequence + '_rr_count'])
        json.dumps(result, allow_nan=False)
        return result

    def test_consecutive_original_pairs_and_hand_calculated_error(self):
        result = self.rr([100, 460, 1000], [102, 459, 1003])
        self.assertEqual(result['comparable_count'], 2)
        self.assertEqual(result['signed_errors_samples'], [-3, 4])
        self.assertEqual(result['signed_errors_seconds'], [-3 / 360, 4 / 360])
        self.assertEqual(result['reference_comparable_coverage'], 1)

    def test_relative_rr_error_and_delta_rr_error_use_distinct_denominators(self):
        result = self.rr([100, 460, 1180], [105, 475, 1170])
        self.assertEqual(result['relative_absolute_errors'], [10 / 360, 25 / 720])
        self.assertAlmostEqual(result['relative_absolute_error_summary']['mean'], (10 / 360 + 25 / 720) / 2)
        self.assertEqual(result['relative_absolute_error_summary']['quantile_method'], 'linear')
        self.assertEqual(result['reference_delta_rr_count'], 1)
        self.assertEqual(result['detected_delta_rr_count'], 1)
        self.assertEqual(result['comparable_delta_rr_count'], 1)
        self.assertEqual(result['reference_delta_rr_comparable_coverage'], 1)
        self.assertEqual(result['detected_delta_rr_comparable_coverage'], 1)
        self.assertEqual(result['delta_rr_errors']['signed_errors_samples'], [-35])
        self.assertEqual(result['delta_rr_errors']['absolute_errors_seconds'], [35 / 360])

    def test_delta_rr_coverage_requires_three_original_consecutive_matched_peaks(self):
        split = self.rr([100, 460, 820, 1180], [100, 460, 650, 820, 1180])
        self.assertEqual(split['comparable_count'], 2)
        self.assertEqual(split['comparable_delta_rr_count'], 0)
        self.assertEqual(split['reference_delta_rr_count'], 2)
        self.assertEqual(split['detected_delta_rr_count'], 3)
        self.assertEqual(split['reference_delta_rr_comparable_coverage'], 0)
        merge = self.rr([100, 460, 650, 820, 1180], [100, 460, 820, 1180])
        self.assertEqual(merge['comparable_count'], 2)
        self.assertEqual(merge['comparable_delta_rr_count'], 0)

    def test_delta_rr_keeps_unmatched_edges_and_zero_reference_delta(self):
        result = self.rr([10, 100, 460, 820], [100, 461, 820])
        self.assertEqual(result['comparable_delta_rr_count'], 1)
        self.assertEqual(result['reference_delta_rr_comparable_coverage'], 0.5)
        self.assertEqual(result['detected_delta_rr_comparable_coverage'], 1)
        self.assertEqual(result['comparable_delta_rr_pairs'][0]['reference_peak_indices'], [1, 2, 3])
        self.assertEqual(result['comparable_delta_rr_pairs'][0]['reference_delta_rr_seconds'], 0)
        self.assertEqual(result['delta_rr_errors']['signed_errors_samples'], [-2])
        self.assertEqual(result['delta_rr_errors']['absolute_errors_seconds'], [2 / 360])

    def test_extra_detection_splits_and_prevents_false_rr_comparison(self):
        result = self.rr([100, 500, 900], [100, 300, 500, 900])
        self.assertEqual(result['comparable_count'], 1)
        self.assertEqual(result['interval_accounting']['split'], {'events': 1, 'reference_intervals': 1, 'detected_intervals': 2})
        self.assertEqual(result['reference_comparable_coverage'], 1 / 2)
        self.assertEqual(result['detected_comparable_coverage'], 1 / 3)

    def test_missing_reference_detection_merges_original_rr(self):
        result = self.rr([100, 300, 500, 900], [100, 500, 900])
        self.assertEqual(result['comparable_count'], 1)
        self.assertEqual(result['interval_accounting']['merge'], {'events': 1, 'reference_intervals': 2, 'detected_intervals': 1})
        self.assertEqual(result['reference_comparable_coverage'], 1 / 3)

    def test_complex_block_and_unmatched_edges_have_separate_denominators(self):
        result = self.rr([10, 100, 250, 500, 700], [100, 350, 500])
        self.assertEqual(result['comparable_count'], 0)
        self.assertEqual(result['interval_accounting']['complex'], {'events': 1, 'reference_intervals': 2, 'detected_intervals': 2})
        self.assertEqual(result['unmatched_endpoint_reference_interval_indices'], [0, 3])
        self.assertEqual(result['unmatched_endpoint_detected_interval_indices'], [])
        self.assertEqual(result['reference_comparable_coverage'], 0)
        self.assertIsNone(result['error_summary']['absolute_errors_seconds']['mean'])

    def test_empty_singleton_and_no_match_rr(self):
        for ref, det in [([], []), ([100], []), ([], [100, 300]), ([100, 300], [900, 1100])]:
            with self.subTest(ref=ref, det=det):
                result = self.rr(ref, det)
                self.assertEqual(result['comparable_count'], 0)
                if len(ref) < 2:
                    self.assertIsNone(result['reference_comparable_coverage'])
                if len(ref) < 3:
                    self.assertIsNone(result['reference_delta_rr_comparable_coverage'])
                self.assertEqual(result['relative_absolute_error_summary']['count'], 0)

    def test_invalid_match_indices_order_reuse_and_tolerance_are_rejected(self):
        for matches in ([[0, 0], [0, 1]], [[1, 1], [0, 0]], [[0, 0], [1, 0]], [[0, 2]], [[True, 0]], [[0]], [[0, 1]]):
            with self.subTest(matches=matches), self.assertRaises(ValueError):
                evaluate_rr([100, 500], [100, 500], matches)

    def test_two_records_in_same_group_do_not_create_cross_record_rr(self):
        first = self.rr([3590], [3591])
        second = self.rr([10], [11])
        self.assertEqual(first['reference_rr_count'] + second['reference_rr_count'], 0)
        rows = [{'window_id': f'{record}:0', 'split': 'train', 'group_id': '201/202', 'rhythm_class': 1, 'qrs': evaluate_qrs([sample], [sample + 1])} for record, sample in [('201', 3590), ('202', 10)]]
        aggregate = aggregate_qrs_evaluations(rows)
        self.assertEqual(aggregate['overall']['TP'], 2)
        self.assertEqual(len(aggregate['by_group']), 1)

class AggregationTests(unittest.TestCase):

    def test_counts_are_pooled_before_metrics_and_failed_rows_are_retained(self):
        rows = [{'window_id': 'a', 'split': 'train', 'group_id': 'gA', 'rhythm_class': 0, 'qrs': evaluate_qrs([100], [100]), 'fallback_used': False}, {'window_id': 'b', 'split': 'train', 'group_id': 'gA', 'rhythm_class': 1, 'qrs': evaluate_qrs([100, 300, 500], [100]), 'fallback_used': True}, {'window_id': 'c', 'split': 'validation', 'group_id': 'gB', 'rhythm_class': 1, 'qrs': evaluate_qrs([100], []), 'fallback_used': None}, {'window_id': 'd', 'split': 'validation', 'group_id': 'gB', 'rhythm_class': 1, 'qrs': None, 'fallback_used': None}]
        result = aggregate_qrs_evaluations(rows)
        overall = result['overall']
        self.assertEqual((overall['TP'], overall['FP'], overall['FN']), (2, 0, 3))
        self.assertEqual(overall['Se'], 2 / 5)
        self.assertEqual(overall['window_count'], 4)
        self.assertEqual(overall['failed_window_count'], 1)
        self.assertEqual(overall['no_detections_window_count'], 1)
        self.assertEqual(overall['fallback_window_count'], 1)
        self.assertFalse(overall['complete'])
        self.assertEqual(len(result['by_split_group_class']), 3)
        self.assertEqual(result['by_group'][0]['Se'], 0.5)
        json.dumps(result, allow_nan=False)
        with self.assertRaisesRegex(ValueError, 'duplicado'):
            aggregate_qrs_evaluations(rows + [rows[0]])

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
import numpy as np
from qrs_rr.evaluation import evaluate_qrs, evaluate_rr
from qrs_rr.validation import evaluation_identity, validate_window_evaluation
from qrs_rr.reporting import quality_stratum_report

def metadata(window='fixture-a', configuration='a' * 64, record='fixture-record', start=0):
    return {'window_id': window, 'configuration_sha256': configuration, 'record_id': record, 'start_sample': start, 'end_sample': start + 3600}

def evaluated(reference=None, detected=None, *, identity=None):
    reference = [100, 460, 820, 1180] if reference is None else reference
    detected = list(reference) if detected is None else detected
    kwargs = {} if identity is None else {'window_identity': identity}
    qrs = evaluate_qrs(reference, detected, **kwargs)
    rr = evaluate_rr(reference, detected, qrs['matches'], **kwargs)
    return (qrs, rr)

class EvaluationIdentityTests(unittest.TestCase):

    def test_evaluators_stamp_canonical_snapshots_and_deterministic_fixture_identity(self):
        qrs, rr = evaluated()
        self.assertEqual(qrs['evaluation_identity'], rr['evaluation_identity'])
        self.assertTrue(qrs['evaluation_identity']['window_id'].startswith('fixture:'))
        expected_hash = hashlib.sha256(b'[100,460,820,1180]').hexdigest()
        self.assertEqual(qrs['evaluation_identity']['reference_peaks_sha256'], expected_hash)
        self.assertEqual(rr['matches'], qrs['matches'])
        self.assertEqual(validate_window_evaluation(qrs, rr), qrs['evaluation_identity'])
        self.assertEqual(evaluated()[0]['evaluation_identity'], qrs['evaluation_identity'])
        json.dumps((qrs, rr), allow_nan=False)

    def test_explicit_metadata_and_expected_identity_are_checked(self):
        qrs, rr = evaluated(identity=metadata(start=7200))
        validate_window_evaluation(qrs, rr, expected_identity=metadata(start=7200))
        validate_window_evaluation(qrs, rr, expected_identity={'window_id': 'fixture-a'})
        for name, value in (('window_id', 'foreign'), ('record_id', 'foreign'), ('configuration_sha256', 'b' * 64), ('start_sample', 0)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_window_evaluation(qrs, rr, expected_identity={name: value})

    def test_identity_constructor_rejects_invalid_metadata_and_peak_coercion(self):
        cases = [dict(metadata(), start_sample=True), dict(metadata(), end_sample=3599), dict(metadata(), configuration_sha256='bad'), dict(metadata(), window_id=''), {'window_id': 'incomplete'}, dict(metadata(), extra='unknown')]
        for identity in cases:
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                evaluation_identity([100], [100], identity)
        for peaks in ([True], [1.0], [3600], [-1], [2, 1], [1, 1], [[1]], None):
            with self.subTest(peaks=peaks), self.assertRaises(ValueError):
                evaluation_identity(peaks, [100])

    def test_same_length_reordered_windows_are_rejected_before_gate(self):
        first = evaluated(identity=metadata('first', start=0))
        second = evaluated(identity=metadata('second', start=3600))
        with self.assertRaises(ValueError):
            quality_stratum_report([first[0], second[0]], [second[1], first[1]])

    def test_gate_rejects_duplicate_ids_mixed_configurations_and_wrong_expected_order(self):
        first = evaluated(identity=metadata('first'))
        with self.assertRaises(ValueError):
            quality_stratum_report([first[0], first[0]], [first[1], first[1]])
        second = evaluated(identity=metadata('second', configuration='b' * 64))
        with self.assertRaises(ValueError):
            quality_stratum_report([first[0], second[0]], [first[1], second[1]])
        second = evaluated(identity=metadata('second'))
        with self.assertRaises(ValueError):
            quality_stratum_report([first[0], second[0]], [first[1], second[1]], expected_identities=[metadata('second'), metadata('first')])
        report = quality_stratum_report([first[0], second[0]], [first[1], second[1]], expected_identities=[metadata('first'), metadata('second')])
        self.assertEqual(report['state'], 'PASS')

    def test_configuration_or_record_mismatch_is_technical_error(self):
        qrs, rr = evaluated(identity=metadata())
        for name, value in (('configuration_sha256', 'b' * 64), ('record_id', 'another'), ('window_id', 'other'), ('start_sample', 3600), ('reference_peaks_sha256', '0' * 64)):
            altered = deepcopy(rr)
            altered['evaluation_identity'][name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_window_evaluation(qrs, altered)

    def test_snapshots_and_hashes_must_match_both_original_sequences(self):
        qrs, rr = evaluated()
        for destination, name in (('qrs', 'reference_peaks'), ('rr', 'reference_peaks'), ('qrs', 'detected_peaks'), ('rr', 'detected_peaks')):
            left, right = (deepcopy(qrs), deepcopy(rr))
            result = left if destination == 'qrs' else right
            result[name][0] += 1
            with self.subTest(destination=destination, name=name), self.assertRaises(ValueError):
                validate_window_evaluation(left, right)
        for result in (qrs, rr):
            result['evaluation_identity']['reference_peaks_sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            validate_window_evaluation(qrs, rr)

class EvaluationAccountingTests(unittest.TestCase):

    def test_auditor_impossible_counts_never_reach_scientific_decision(self):
        qrs = {'TP': 11, 'FP': 0, 'FN': 0, 'reference_count': 11, 'detected_count': 11}
        rr = {'reference_rr_count': 10, 'detected_rr_count': 10, 'comparable_count': 20, 'reference_delta_rr_count': 9, 'detected_delta_rr_count': 9, 'comparable_delta_rr_count': 18, 'relative_absolute_errors': [0.0] * 20}
        for fp, fn in ((0, 0), (-1, 1)):
            qrs.update(FP=fp, FN=fn)
            with self.subTest(fp=fp, fn=fn), self.assertRaises(ValueError):
                quality_stratum_report([qrs], [rr])

    def test_each_counter_rejects_boolean_float_and_negative_before_summing(self):
        qrs, rr = evaluated()
        for destination, names in (('qrs', ('TP', 'FP', 'FN', 'reference_count', 'detected_count')), ('rr', ('reference_rr_count', 'detected_rr_count', 'comparable_count', 'reference_delta_rr_count', 'detected_delta_rr_count', 'comparable_delta_rr_count'))):
            for name in names:
                for bad in (True, False, np.bool_(True), -1, 1.0, '1'):
                    left, right = (deepcopy(qrs), deepcopy(rr))
                    (left if destination == 'qrs' else right)[name] = bad
                    with self.subTest(destination=destination, name=name, bad=bad), self.assertRaises(ValueError):
                        validate_window_evaluation(left, right)

    def test_negative_individual_errors_cannot_cancel_and_pass(self):
        qrs, rr = evaluated()
        qrs.update(FP=-1, FN=1)
        self.assertEqual(qrs['FP'] + qrs['FN'], 0)
        with self.assertRaises(ValueError):
            quality_stratum_report([qrs], [rr])

    def test_incomplete_window_cannot_hide_another_impossible_evaluation(self):
        qrs, rr = evaluated()
        qrs['FP'] = -1
        with self.assertRaises(ValueError):
            quality_stratum_report([qrs, None], [rr, None])
        with self.assertRaises(ValueError):
            quality_stratum_report([qrs], [rr, None])

    def test_totals_and_pair_cardinality_are_checked(self):
        qrs, rr = evaluated()
        for name in ('TP', 'FP', 'FN', 'reference_count', 'detected_count'):
            altered = deepcopy(qrs)
            altered[name] += 1
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_window_evaluation(altered, rr)
        qrs.update(TP=3, FP=1, FN=1)
        with self.assertRaises(ValueError):
            validate_window_evaluation(qrs, rr)

    def test_another_matching_policy_cannot_emit_the_registered_gate(self):
        qrs, rr = evaluated()
        for name, value in (('matching_method', 'wfdb.processing.compare_annotations'), ('matching_version', 'unregistered')):
            altered = deepcopy(qrs)
            altered[name] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                quality_stratum_report([altered], [rr])

    def test_rr_delta_totals_are_per_window_and_never_concatenated(self):
        first = evaluated([3590], [3591], identity=metadata('first', record='record-a'))
        second = evaluated([10], [11], identity=metadata('second', record='record-b'))
        report = quality_stratum_report([first[0], second[0]], [first[1], second[1]])
        self.assertEqual(report['counts']['reference_rr_count'], 0)
        self.assertEqual(report['counts']['reference_delta_rr_count'], 0)
        self.assertEqual(report['state'], 'NOT_EVALUABLE')
        qrs, rr = evaluated([100, 460], identity=metadata('two-peaks'))
        rr['reference_delta_rr_count'] = 1
        with self.assertRaises(ValueError):
            validate_window_evaluation(qrs, rr)

    def test_comparable_counts_cannot_exceed_either_denominator(self):
        qrs, rr = evaluated()
        for name in ('comparable_count', 'comparable_delta_rr_count'):
            altered = deepcopy(rr)
            altered[name] = 100
            with self.subTest(name=name), self.assertRaises(ValueError):
                validate_window_evaluation(qrs, altered)

    def test_coverage_is_bounded_and_zero_denominators_require_na(self):
        qrs, rr = evaluated()
        for name in ('reference_comparable_coverage', 'detected_comparable_coverage', 'reference_delta_rr_comparable_coverage', 'detected_delta_rr_comparable_coverage'):
            for bad in (-1.0, 2.0, 1 + 1e-13, float('nan'), float('inf'), 10 ** 1000, True):
                altered = deepcopy(rr)
                altered[name] = bad
                with self.subTest(name=name, bad=bad), self.assertRaises(ValueError):
                    validate_window_evaluation(qrs, altered)
        for reference, detected in (([], []), ([100], []), ([], [100]), ([100], [100])):
            left, right = evaluated(reference, detected)
            validate_window_evaluation(left, right)
            self.assertIsNone(right['reference_comparable_coverage'])
            right['reference_comparable_coverage'] = 0
            with self.assertRaises(ValueError):
                validate_window_evaluation(left, right)

    def test_matches_cannot_reuse_indices_exceed_bounds_or_drift_between_results(self):
        qrs, rr = evaluated()
        for matches in ([[0, 0], [0, 1]], [[0, 0], [1, 0]], [[1, 1], [0, 0]], [[4, 4]], [[True, 0]], [[0, 1]], [[0]], None):
            altered = deepcopy(qrs)
            altered['matches'] = matches
            with self.subTest(matches=matches), self.assertRaises(ValueError):
                validate_window_evaluation(altered, rr)
        rr['matches'] = rr['matches'][:-1]
        with self.assertRaises(ValueError):
            validate_window_evaluation(qrs, rr)

    def test_vector_lengths_values_units_and_summaries_are_verified(self):
        qrs, rr = evaluated([100, 460, 1180], [105, 475, 1170])
        validate_window_evaluation(qrs, rr)
        self.assertEqual(rr['relative_absolute_errors'], [10 / 360, 25 / 720])
        self.assertEqual(rr['delta_rr_errors']['signed_errors_samples'], [-35])
        for destination, name in (('qrs', 'signed_errors_samples'), ('qrs', 'absolute_errors_seconds'), ('rr', 'signed_errors_seconds'), ('rr', 'relative_absolute_errors')):
            left, right = (deepcopy(qrs), deepcopy(rr))
            vector = (left if destination == 'qrs' else right)[name]
            for operation in ('remove', 'change', 'nonfinite', 'boolean'):
                lcopy, rcopy = (deepcopy(left), deepcopy(right))
                target = (lcopy if destination == 'qrs' else rcopy)[name]
                if operation == 'remove':
                    target.pop()
                else:
                    target[0] = {'change': 99, 'nonfinite': float('nan'), 'boolean': True}[operation]
                with self.subTest(destination=destination, name=name, operation=operation), self.assertRaises(ValueError):
                    validate_window_evaluation(lcopy, rcopy)
        rr['relative_absolute_error_summary']['mean'] = 0.0
        with self.assertRaises(ValueError):
            validate_window_evaluation(qrs, rr)

    def test_interval_partition_and_noncomparable_counts_cannot_be_forged(self):
        qrs, rr = evaluated([10, 100, 250, 500, 700], [100, 350, 500])
        validate_window_evaluation(qrs, rr)
        self.assertEqual(rr['interval_accounting']['complex'], {'events': 1, 'reference_intervals': 2, 'detected_intervals': 2})
        self.assertEqual(rr['unmatched_endpoint_reference_interval_indices'], [0, 3])
        for field in ('unmatched_endpoint_reference_interval_count', 'noncomparable_reference_rr_count', 'noncomparable_detected_rr_count'):
            altered = deepcopy(rr)
            altered[field] += 1
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_window_evaluation(qrs, altered)
        rr['blocks'][0]['reference_interval_indices'] = [0, 1]
        with self.assertRaises(ValueError):
            validate_window_evaluation(qrs, rr)

    def test_split_merge_and_disconnected_rr_never_create_delta_pairs(self):
        for reference, detected in (([100, 460, 820, 1180], [100, 460, 650, 820, 1180]), ([100, 460, 650, 820, 1180], [100, 460, 820, 1180])):
            qrs, rr = evaluated(reference, detected)
            validate_window_evaluation(qrs, rr)
            self.assertEqual(rr['comparable_count'], 2)
            self.assertEqual(rr['comparable_delta_rr_count'], 0)
            rr['comparable_delta_rr_count'] = 1
            with self.assertRaises(ValueError):
                validate_window_evaluation(qrs, rr)

    def test_missing_full_schema_is_technical_error(self):
        qrs, rr = evaluated()
        for destination, field in (('qrs', 'evaluation_identity'), ('rr', 'matches'), ('qrs', 'reference_peaks'), ('rr', 'blocks'), ('rr', 'delta_rr_errors')):
            left, right = (deepcopy(qrs), deepcopy(rr))
            del (left if destination == 'qrs' else right)[field]
            with self.subTest(destination=destination, field=field), self.assertRaises(ValueError):
                validate_window_evaluation(left, right)
        for left, right in ((None, rr), (qrs, None), ([], rr), (qrs, [])):
            with self.assertRaises(ValueError):
                validate_window_evaluation(left, right)
