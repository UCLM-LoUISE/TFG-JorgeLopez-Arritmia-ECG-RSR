"""Regresiones del detector, G1, matching y métricas con datos fabricados.

Las referencias escalares y el oráculo exhaustivo son independientes del
algoritmo comprobado. Los tres casos XQRS reales usan arrays artificiales.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))

from contextlib import ExitStack
import copy
import io
import json
import math
import unittest
from unittest.mock import patch
import warnings
import numpy as np
import wfdb
from wfdb.processing import XQRS
from xqrs_rr import G1_FEATURE_NAMES, PREPARATION_ID, default_detector_config, detect_window, extract_g1
from itertools import combinations
from math import comb
import builtins
import qrs_metrics as matcher
from qrs_metrics import match_events, matcher_contract
from copy import deepcopy
from wfdb.io import annotation
from wfdb.processing import compare_annotations
from qrs_metrics import UnknownReferenceSymbol, aggregate_qrs_evaluations, evaluate_qrs, evaluate_rr, filter_reference_annotations, reference_mapping, validate_peaks, validate_reference_mapping
import hashlib
from qrs_metrics import evaluate_qrs, evaluate_rr
from qrs_metrics import evaluation_identity, validate_window_evaluation
from qrs_reporting import quality_stratum_report


def fake_factory(peaks=(0, 360, 1080, 2160), learned=True, action=None):
    """Cada invocación crea un detector ficticio; no contiene datos reales."""

    class FakeDetector:

        def __init__(self, *, sig, fs, conf):
            self.sig, self.fs, self.conf = (sig, fs, conf)

        def detect(self, **kwargs):
            if learned is not None:
                self.learned_init_params = learned
            if action is not None:
                action(self, kwargs)
            self.qrs_inds = np.asarray(peaks)
    return FakeDetector

class ArtificialOnlyTest(unittest.TestCase):

    def setUp(self):
        self.guards = ExitStack()
        self.addCleanup(self.guards.close)
        for target in ('builtins.open', 'io.open', 'os.open', 'numpy.load', 'wfdb.rdann', 'wfdb.rdrecord', 'wfdb.rdsamp', 'socket.socket'):
            self.guards.enter_context(patch(target, side_effect=AssertionError('Test artificial: E/S prohibida')))
        self.signal = np.linspace(-0.2, 0.3, 3600, dtype=np.float64)

    def detect_fake(self, **kwargs):
        kwargs.setdefault('detector_factory', fake_factory())
        return detect_window(self.signal, **kwargs)

class G1FeaturesTest(ArtificialOnlyTest):

    def test_manual_formulas_population_std_cv_and_linear_iqr(self):
        result = extract_g1([0, 360, 1080, 2160])
        expected = [2, 2, math.sqrt(2 / 3), math.sqrt(2 / 3) / 2, 1, 1, 1]
        self.assertTrue(result['available'])
        self.assertIsNone(result['reason'])
        self.assertEqual(result['rr_seconds'], [1, 2, 3])
        self.assertEqual(result['feature_names'], list(G1_FEATURE_NAMES))
        self.assertTrue(all((type(value) is float for value in result['features'])))
        np.testing.assert_allclose(result['features'], expected, rtol=0, atol=1e-14)
        self.assertNotEqual(result['features'][2], 1)

    def test_mean_absolute_difference_and_rmssd_are_distinct(self):
        result = extract_g1([0, 360, 1440, 2160])
        self.assertEqual(result['features'][5], 1.5)
        self.assertAlmostEqual(result['features'][6], math.sqrt(2.5))
        self.assertAlmostEqual(result['features'][3], math.sqrt(2 / 3) / 2)

    def test_two_rr_are_unavailable_three_rr_are_available(self):
        two = extract_g1([0, 360, 1080])
        self.assertFalse(two['available'])
        self.assertEqual(two['reason'], 'insufficient_rr')
        self.assertEqual(two['rr_seconds'], [1, 2])
        self.assertIsNone(two['features'])
        self.assertTrue(extract_g1([0, 360, 1080, 2160])['available'])
        for peaks, expected_rr in (([], []), ([0], []), ([0, 360], [1])):
            with self.subTest(peaks=peaks):
                result = extract_g1(peaks)
                self.assertFalse(result['available'])
                self.assertEqual(result['rr_seconds'], expected_rr)

    def test_constant_positive_rr_are_valid_without_imputation(self):
        result = extract_g1([0, 360, 720, 1080])
        self.assertTrue(result['available'])
        self.assertEqual(result['features'], [1, 1, 0, 0, 0, 0, 0])

    def test_invalid_peaks_disable_whole_block_without_correction(self):
        invalid = ([0, 360, 360, 720], [720, 360, 0], [-1, 360, 720, 1080], [0, 360, 720, 3600], [0.0, 360.0, 720.0, 1080.0], [0, 360, np.nan, 1080], [0, 360, np.inf, 1080], [[0, 360, 720, 1080]], [False, True], None, np.ma.array([0, 360, 720, 1080], mask=False), np.array([0, 360, 720, 2 ** 64 - 1], dtype=np.uint64))
        for peaks in invalid:
            with self.subTest(peaks=repr(peaks)):
                result = extract_g1(peaks)
                self.assertFalse(result['available'])
                self.assertTrue(result['reason'].startswith('invalid_peaks:'))
                self.assertIsNone(result['features'])
                self.assertIsNone(result['rr_seconds'])
                json.dumps(result, allow_nan=False)

    def test_non_finite_feature_is_not_replaced_by_zero(self):
        with patch('xqrs_rr.np.std', return_value=np.nan):
            result = extract_g1([0, 360, 720, 1080])
        self.assertFalse(result['available'])
        self.assertEqual(result['reason'], 'non_finite_features')
        self.assertIsNone(result['features'])
        json.dumps(result, allow_nan=False)

    def test_mixed_boolean_peaks_are_rejected_before_numpy_coercion(self):
        for boolean in (False, True, np.bool_(False), np.bool_(True)):
            for container in (list, tuple):
                peaks = container([boolean, 360, 720, 1080])
                with self.subTest(boolean=repr(boolean), container=container):
                    result = extract_g1(peaks)
                    self.assertFalse(result['available'])
                    self.assertEqual(result['reason'], 'invalid_peaks:boolean')
                    self.assertIsNone(result['features'])
                    self.assertIsNone(result['rr_seconds'])

    def test_extraction_preserves_input_and_has_no_memory(self):
        peaks = np.array([0, 360, 1080, 2160], dtype=np.int64)
        before = peaks.copy()
        first = extract_g1(peaks)
        extract_g1([0, 10])
        self.assertEqual(first, extract_g1(peaks))
        np.testing.assert_array_equal(peaks, before)

class DetectorWindowTest(ArtificialOnlyTest):

    def test_effective_defaults_match_installed_conf_without_creating_detector(self):
        config = default_detector_config()
        self.assertEqual(wfdb.__version__, '4.3.1')
        self.assertEqual(config['conf'], {name: getattr(XQRS.Conf(), name) for name in config['conf']})
        self.assertEqual(config['detect'], {'sampfrom': 0, 'sampto': 'end', 'learn': True, 'verbose': False})
        config['conf']['hr_init'] = 99
        self.assertEqual(default_detector_config()['conf']['hr_init'], 75)

    def test_bad_signal_shape_dtype_or_finiteness_rejected_before_factory(self):
        invalid = ([], [0.0] * 3600, np.zeros(3599), np.zeros(3601), np.zeros((1, 3600)), np.zeros((3600, 1)), np.zeros(3600, dtype=np.int16), np.zeros(3600, dtype=bool), np.zeros(3600, dtype=np.float16), np.zeros(3600, dtype=complex), np.array(['0'] * 3600), np.array([None] * 3600), np.ma.array(np.zeros(3600), mask=False))
        from unittest.mock import Mock
        factory = Mock(side_effect=AssertionError('No debe crearse un detector'))
        for signal in invalid:
            with self.subTest(kind=type(signal), shape=np.shape(signal)):
                with self.assertRaises(ValueError):
                    detect_window(signal, detector_factory=factory)
        for invalid_value in (np.nan, np.inf, -np.inf):
            signal = self.signal.copy()
            signal[23] = invalid_value
            with self.subTest(value=invalid_value), self.assertRaises(ValueError):
                detect_window(signal, detector_factory=factory)
            self.assertFalse(np.isfinite(signal[23]))
        factory.assert_not_called()

    def test_contract_metadata_rejected_before_factory(self):
        from unittest.mock import Mock
        factory = Mock(side_effect=AssertionError('No debe crearse un detector'))
        invalid = ({'fs': 200}, {'fs': True}, {'fs': np.inf}, {'fs': '360'}, {'fs': 10 ** 400}, {'fs': np.nan}, {'fs': 360 + 0j}, {'channel': 'V1'}, {'channel': 0}, {'units': 'uV'}, {'preparation_id': 'other'})
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                detect_window(self.signal, detector_factory=factory, **kwargs)
        factory.assert_not_called()

    def test_float32_and_float64_copy_to_owned_float64(self):
        for dtype in (np.float32, np.float64):
            signal = self.signal.astype(dtype)

            def action(detector, kwargs):
                self.assertEqual(detector.sig.dtype, np.dtype('float64'))
                self.assertIsNone(detector.sig.base)
                self.assertFalse(np.shares_memory(detector.sig, signal))
                np.testing.assert_array_equal(detector.sig, signal)
            result = detect_window(signal, detector_factory=fake_factory(action=action))
            self.assertTrue(result['available'])

    def test_fresh_object_and_config_per_window_no_memory_or_input_mutation(self):
        instances = []
        config = default_detector_config()
        config_before = copy.deepcopy(config)
        original = self.signal.copy()

        def factory(**kwargs):
            obj = fake_factory()(**kwargs)
            instances.append(obj)
            return obj
        first = self.detect_fake(config=config, detector_factory=factory)
        instances[0].sig[:] = 99
        instances[0].conf['hr_init'] = 999
        second = self.detect_fake(config=config, detector_factory=factory)
        self.assertEqual(len(instances), 2)
        self.assertIsNot(instances[0], instances[1])
        self.assertIsNot(instances[0].sig, instances[1].sig)
        self.assertEqual(first, second)
        self.assertEqual(config, config_before)
        np.testing.assert_array_equal(self.signal, original)

    def test_detector_that_mutates_its_copy_cannot_modify_source(self):
        before = self.signal.copy()

        def action(detector, kwargs):
            detector.sig[:] = 0
        result = self.detect_fake(detector_factory=fake_factory(action=action))
        self.assertTrue(result['available'])
        np.testing.assert_array_equal(self.signal, before)

    def test_external_samples_of_fake_container_are_inaccessible_and_irrelevant(self):
        container = np.arange(7200, dtype=np.float64)
        window = container[:3600]
        expected = window.copy()

        def action(detector, kwargs):
            container[3600:] = -999
            self.assertIsNone(detector.sig.base)
            np.testing.assert_array_equal(detector.sig, expected)
        factory = fake_factory(action=action)
        first = detect_window(window, detector_factory=factory)
        container[3600:] = 1000000.0
        second = detect_window(window, detector_factory=factory)
        self.assertEqual(first, second)
        np.testing.assert_array_equal(window, expected)

    def test_half_open_window_keeps_zero_and_last_interior_sample(self):
        result = self.detect_fake(detector_factory=fake_factory((0, 360, 720, 3599)))
        self.assertEqual(result['peaks'], [0, 360, 720, 3599])
        self.assertTrue(result['available'])
        outside = self.detect_fake(detector_factory=fake_factory((0, 360, 720, 3600)))
        self.assertEqual(outside['status'], 'invalid_output')
        self.assertEqual(outside['reason'], 'invalid_peaks:outside_window')
        self.assertIsNone(outside['peaks'])

    def test_bad_detector_outputs_are_recorded_and_never_repaired(self):
        for peaks in ([0, 720, 360, 1080], [0, 360, 360, 1080], [-1, 360, 720, 1080], [0.0, 360.0, 720.0, 1080.0], [0, 360, np.nan, 1080], [[0, 360]], [False, True]):
            with self.subTest(peaks=peaks):
                result = self.detect_fake(detector_factory=fake_factory(peaks))
                self.assertEqual(result['status'], 'invalid_output')
                self.assertFalse(result['available'])
                self.assertIsNone(result['peaks'])
                self.assertIsNone(result['features'])
                json.dumps(result, allow_nan=False)

    def test_empty_float_detector_output_is_valid_but_g1_unavailable(self):
        result = self.detect_fake(detector_factory=fake_factory(np.empty(0)))
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['peaks'], [])
        self.assertEqual(result['rr_seconds'], [])
        self.assertEqual(result['reason'], 'insufficient_rr')

    def test_references_labels_and_groups_are_not_detector_arguments(self):
        fictitious = {'references': [10, 100], 'label': 0, 'group': 'invented-A'}
        first = self.detect_fake()
        fictitious.update(references=[1, 999], label=1, group='invented-B')
        self.assertEqual(first, self.detect_fake())
        for key, value in fictitious.items():
            with self.subTest(key=key), self.assertRaises(TypeError):
                detect_window(self.signal, **{key: value})

    def test_invalid_or_extra_configuration_fields_are_rejected(self):
        cases = []
        for mutate in (lambda c: c.update(annotations=[]), lambda c: c.update(family='GQRS'), lambda c: c.update(wfdb_version='other'), lambda c: c['conf'].update(extra=1), lambda c: c['conf'].update(hr_min=0), lambda c: c['conf'].update(hr_init=True), lambda c: c['conf'].update(qrs_width=np.nan), lambda c: c['conf'].update(qrs_width=10 ** 400), lambda c: c['conf'].update(qrs_thr_min=1), lambda c: c['detect'].update(sampfrom=1), lambda c: c['detect'].update(sampto=3599), lambda c: c['detect'].update(learn=1), lambda c: c['detect'].update(verbose=True)):
            case = default_detector_config()
            mutate(case)
            cases.append(case)
        for config in cases:
            with self.subTest(config=config), self.assertRaises(ValueError):
                self.detect_fake(config=config)

    def test_success_failed_disabled_and_unobservable_learning(self):
        for observed, expected, fallback, defaults in ((True, 'succeeded', False, False), (False, 'failed', True, True), (None, 'not_observable', None, None)):
            with self.subTest(observed=observed):
                result = self.detect_fake(detector_factory=fake_factory(learned=observed))
                self.assertEqual(result['learning']['observed'], expected)
                self.assertIs(result['learning']['fallback_used'], fallback)
                self.assertIs(result['learning']['defaults_used'], defaults)
        config = default_detector_config()
        config['detect']['learn'] = False
        result = self.detect_fake(config=config, detector_factory=fake_factory(learned=False))
        self.assertEqual(result['learning']['observed'], 'disabled')
        self.assertFalse(result['learning']['fallback_used'])
        self.assertTrue(result['learning']['defaults_used'])

    def test_exception_alone_does_not_imply_failed_learning_or_fallback(self):

        def raise_error(detector, kwargs):
            raise RuntimeError('Fallo artificial antes de inicializar')
        result = self.detect_fake(detector_factory=fake_factory(learned=None, action=raise_error))
        self.assertEqual(result['status'], 'detector_error')
        self.assertFalse(result['available'])
        self.assertEqual(result['learning']['observed'], 'not_observable')
        self.assertIsNone(result['learning']['fallback_used'])
        self.assertEqual(result['error']['type'], 'RuntimeError')
        json.dumps(result, allow_nan=False)

    def test_observable_fallback_is_preserved_if_later_detection_raises(self):

        def raise_error(detector, kwargs):
            raise RuntimeError('Fallo artificial tras inicializar')
        result = self.detect_fake(detector_factory=fake_factory(learned=False, action=raise_error))
        self.assertEqual(result['status'], 'detector_error')
        self.assertEqual(result['learning']['observed'], 'failed')
        self.assertTrue(result['learning']['fallback_used'])

    def test_factory_exception_is_recorded_and_not_retried(self):
        from unittest.mock import Mock
        factory = Mock(side_effect=RuntimeError('Fallo artificial de creación'))
        result = self.detect_fake(detector_factory=factory)
        self.assertEqual(result['status'], 'detector_error')
        factory.assert_called_once()
        self.assertIsNone(result['learning']['fallback_used'])

    def test_warnings_recorded_without_silencing_failure_or_printing_progress(self):

        def action(detector, kwargs):
            self.assertEqual(kwargs, {'sampfrom': 0, 'sampto': 'end', 'learn': True, 'verbose': False})
            warnings.warn('Aviso artificial', RuntimeWarning)
        with patch('sys.stdout', new_callable=io.StringIO) as output:
            result = self.detect_fake(detector_factory=fake_factory(action=action))
        self.assertEqual(output.getvalue(), '')
        self.assertEqual(result['warnings'], [{'category': 'RuntimeWarning', 'message': 'Aviso artificial'}])
        json.dumps(result, allow_nan=False)

    def test_installed_xqrs_constant_artificial_fixture_has_no_observable_initialization(self):
        result = detect_window(np.zeros(3600, dtype=np.float64))
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['peaks'], [])
        self.assertFalse(result['available'])
        self.assertEqual(result['learning']['observed'], 'not_observable')
        self.assertIsNone(result['learning']['fallback_used'])
        json.dumps(result, allow_nan=False)

    def test_installed_xqrs_nonconstant_artificial_fixture_only_checks_api(self):
        result = detect_window(self.signal)
        self.assertEqual(result['status'], 'ok')
        self.assertIn(result['learning']['observed'], ('succeeded', 'failed'))
        self.assertTrue(all((0 <= p < 3600 for p in result['peaks'])))
        self.assertTrue(all((a < b for a, b in zip(result['peaks'], result['peaks'][1:]))))
        json.dumps(result, allow_nan=False)

    def test_installed_xqrs_disabled_learning_on_artificial_fixture(self):
        config = default_detector_config()
        config['detect']['learn'] = False
        result = detect_window(self.signal, config=config)
        self.assertEqual(result['status'], 'ok')
        self.assertEqual(result['learning']['observed'], 'disabled')
        self.assertFalse(result['learning']['fallback_used'])
        self.assertTrue(result['learning']['defaults_used'])
        self.assertEqual(PREPARATION_ID, 'mitbih_mlii_identity_v1')

ORACLE_GRID = (0, 1, 35, 36, 37, 71, 72, 107)
ORACLE_MAX_LENGTH = 4
ORACLE_SEQUENCE_COUNT = sum((comb(len(ORACLE_GRID), k) for k in range(ORACLE_MAX_LENGTH + 1)))
ORACLE_CASE_COUNT = ORACLE_SEQUENCE_COUNT ** 2
ORACLE_RUN_EVIDENCE = {}

def enumerate_matching_oracle(reference, detected):
    """Enumerate every ordered pairing of index subsets, without a DP/matcher.

    Selecting equally sized subsets from both index ranges and zipping them
    enumerates all ordered one-to-one matchings, including the empty matching.
    The numeric tolerance below is literal, independent of module constants.
    """
    candidates = []
    for size in range(min(len(reference), len(detected)) + 1):
        for refs in combinations(range(len(reference)), size):
            for dets in combinations(range(len(detected)), size):
                pairs = tuple(zip(refs, dets))
                distances = [abs(reference[ri] - detected[di]) for ri, di in pairs]
                if all((distance < 36 for distance in distances)):
                    candidates.append((-size, sum(distances), pairs))
    return [list(pair) for pair in min(candidates)[2]]

def run_exhaustive_oracle_checks():
    """Return exact fixture counts after comparison with the independent oracle."""
    sequences = [peaks for size in range(ORACLE_MAX_LENGTH + 1) for peaks in combinations(ORACLE_GRID, size)]
    checked = 0
    for reference in sequences:
        for detected in sequences:
            expected = enumerate_matching_oracle(reference, detected)
            actual = match_events(reference, detected)
            if actual != expected:
                raise AssertionError((reference, detected, expected, actual))
            checked += 1
    if checked != ORACLE_CASE_COUNT:
        raise AssertionError((checked, ORACLE_CASE_COUNT))
    return {'oracle': 'independent_enumeration_of_equal_size_ordered_index_subsets', 'grid': list(ORACLE_GRID), 'maximum_sequence_length': ORACLE_MAX_LENGTH, 'sequences_per_side': len(sequences), 'cases_checked': checked, 'mismatches': 0, 'counted_as_unittest_tests': False}

class EventMatchingTests(unittest.TestCase):

    def test_original_collision_fixture_has_two_pairs_and_minimum_error(self):
        reference, detected = ([100, 110, 115, 130], [100, 130])
        pairs = match_events(reference, detected)
        self.assertEqual(pairs, [[0, 0], [3, 1]])
        self.assertEqual((len(pairs), len(detected) - len(pairs), len(reference) - len(pairs)), (2, 0, 2))

    def test_empty_sequences_are_valid_but_do_not_bypass_validation(self):
        for reference, detected in (([], []), ([], [100]), ([100], [])):
            self.assertEqual(match_events(reference, detected), [])
        for invalid in ([True], [3600], [2, 1]):
            with self.assertRaises(ValueError):
                match_events([], invalid)
            with self.assertRaises(ValueError):
                match_events(invalid, [])

    def test_strict_tolerance_at_both_signed_boundaries(self):
        for delta in (-37, -36, -35, 0, 35, 36, 37):
            with self.subTest(delta=delta):
                self.assertEqual(match_events([100], [100 + delta]), [[0, 0]] if abs(delta) < 36 else [])

    def test_cardinality_precedes_absolute_error(self):
        self.assertEqual(match_events([100, 130], [129, 164]), [[0, 0], [1, 1]])

    def test_total_error_precedes_lexicographic_first_pair(self):
        self.assertEqual(match_events([100, 110], [109]), [[1, 0]])
        self.assertEqual(match_events([109], [100, 110]), [[0, 1]])
        self.assertEqual(match_events([100, 130, 140], [129, 140]), [[1, 0], [2, 1]])

    def test_remaining_ties_use_full_pair_list_lexicographic_order(self):
        cases = [([100], [90, 110], [[0, 0]]), ([90, 110], [100], [[0, 0]]), ([100, 120, 140], [110, 130], [[0, 0], [1, 1]]), ([50, 100, 120], [50, 110], [[0, 0], [1, 1]])]
        for reference, detected, expected in cases:
            self.assertEqual(match_events(reference, detected), expected)

    def test_collisions_multiple_candidates_order_and_no_reuse(self):
        reference = [10, 11, 12, 13, 40, 41, 42]
        detected = [11, 12, 41]
        pairs = match_events(reference, detected)
        self.assertEqual(pairs, [[1, 0], [2, 1], [5, 2]])
        self.assertEqual(len({pair[0] for pair in pairs}), len(pairs))
        self.assertEqual(len({pair[1] for pair in pairs}), len(pairs))
        self.assertTrue(all((a[0] < b[0] and a[1] < b[1] for a, b in zip(pairs, pairs[1:]))))

    def test_symmetry_of_counts_and_optimal_absolute_error(self):
        cases = [([], [100]), ([100, 110, 115, 130], [100, 130]), ([100, 120, 140], [110, 130]), ([0, 36, 72], [35, 37, 107]), ([0, 3599], [36, 3563])]
        for reference, detected in cases:
            forward = match_events(reference, detected)
            reverse = match_events(detected, reference)
            self.assertEqual(len(forward), len(reverse))
            self.assertEqual(sum((abs(reference[r] - detected[d]) for r, d in forward)), sum((abs(detected[d] - reference[r]) for d, r in reverse)))
            forward_fp, forward_fn = (len(detected) - len(forward), len(reference) - len(forward))
            reverse_fp, reverse_fn = (len(reference) - len(reverse), len(detected) - len(reverse))
            self.assertEqual((forward_fp, forward_fn), (reverse_fn, reverse_fp))

    def test_translation_inside_domain_preserves_original_index_pairs(self):
        reference, detected = ([100, 110, 115, 130, 200], [100, 130, 236])
        expected = [[0, 0], [3, 1]]
        for offset in (-100, -1, 0, 500, 3363):
            self.assertEqual(match_events([p + offset for p in reference], [p + offset for p in detected]), expected)

    def test_peak_domain_includes_zero_and_3599(self):
        self.assertEqual(match_events([0, 3599], [0, 3599]), [[0, 0], [1, 1]])
        self.assertEqual(match_events([0], [35]), [[0, 0]])
        self.assertEqual(match_events([3599], [3564]), [[0, 0]])
        self.assertEqual(match_events([0], [36]), [])
        self.assertEqual(match_events([3599], [3563]), [])

    def test_invalid_types_bounds_shape_order_and_duplicates_are_rejected(self):
        invalid = [None, 1, '12', b'12', bytearray(b'12'), {}, {1, 2}, frozenset({1}), [True], [False], [np.bool_(True)], [1.0], [np.nan], [np.inf], ['1'], [[1]], [-1], [3600], [1, 1], [2, 1], np.array([[1]]), np.empty((0, 2)), np.array(1)]
        for peaks in invalid:
            with self.subTest(peaks=repr(peaks)):
                with self.assertRaises(ValueError):
                    match_events(peaks, [1])
                with self.assertRaises(ValueError):
                    match_events([1], peaks)

    def test_integer_arrays_and_inputs_are_preserved_without_normalization(self):
        reference = np.array([0, 100, 3599], dtype=np.int64)
        detected = np.array([0, 101, 3599], dtype=np.int32)
        reference.flags.writeable = detected.flags.writeable = False
        self.assertEqual(match_events(reference, detected), [[0, 0], [1, 1], [2, 2]])
        self.assertEqual(reference.tolist(), [0, 100, 3599])
        self.assertEqual(detected.tolist(), [0, 101, 3599])
        original_ref, original_det = ([5, 6], [6])
        self.assertEqual(match_events(original_ref, original_det), [[1, 0]])
        self.assertEqual((original_ref, original_det), ([5, 6], [6]))
        self.assertEqual(match_events((np.int64(1),), (np.uint32(1),)), [[0, 0]])

    def test_repeated_calls_are_deterministic_and_return_independent_lists(self):
        expected = [[0, 0], [1, 1]]
        for _ in range(20):
            actual = match_events([100, 120, 140], [110, 130])
            self.assertEqual(actual, expected)
            actual[0][0] = 99

    def test_declared_resource_boundary_is_admitted_and_excess_is_technical_error(self):
        self.assertEqual(match_events(range(999), range(999)), [[i, i] for i in range(999)])
        with patch.object(matcher, 'array', side_effect=AssertionError('allocated')):
            with self.assertRaisesRegex(ValueError, 'MATCHER_RESOURCE_LIMIT'):
                match_events(range(1000), range(999))
            with self.assertRaisesRegex(ValueError, 'MATCHER_RESOURCE_LIMIT'):
                match_events(range(3600), range(3600))

    def test_contract_names_objectives_limits_and_returns_fresh_content(self):
        contract = matcher_contract()
        self.assertEqual((contract['id'], contract['version']), ('issue121_ordered_event_matching', '1.0.0'))
        self.assertEqual(contract['tolerance'], {'absolute_difference_samples': 36, 'operator': 'strict_less_than'})
        self.assertEqual(contract['objectives_in_order'], ['maximize_pair_count', 'minimize_total_absolute_error_samples', 'lexicographically_smallest_list_of_reference_detection_index_pairs'])
        limits = contract['resources']
        self.assertEqual(limits['maximum_dp_cells_including_boundaries'], 1000000)
        self.assertEqual(limits['maximum_score_array_bytes'], 1000000 * limits['score_bytes_per_cell'])
        contract['input']['window_samples'] = 1
        self.assertEqual(matcher_contract()['input']['window_samples'], 3600)

    def test_module_body_performs_no_io_and_does_not_import_wfdb(self):
        source = Path(matcher.__file__).read_text(encoding='utf-8')
        code = compile(source, matcher.__file__, 'exec')
        original_import = builtins.__import__

        def checked_import(name, *args, **kwargs):
            if name.split('.')[0] == 'wfdb':
                raise AssertionError('matcher must not import WFDB')
            return original_import(name, *args, **kwargs)

        def denied(*args, **kwargs):
            raise AssertionError('module body performed I/O')
        namespace = {'__name__': 'fixture_matcher_import'}
        with patch('builtins.open', side_effect=denied), patch('io.open', side_effect=denied), patch('os.open', side_effect=denied), patch('builtins.__import__', side_effect=checked_import):
            exec(code, namespace)
            self.assertEqual(namespace['match_events']([100], [101]), [[0, 0]])
            self.assertEqual(namespace['matcher_contract']()['version'], '1.0.0')

    def test_exhaustive_independent_enumeration(self):
        evidence = run_exhaustive_oracle_checks()
        self.assertEqual(evidence['sequences_per_side'], 163)
        self.assertEqual(evidence['cases_checked'], 26569)
        ORACLE_RUN_EVIDENCE.update(evidence)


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
        with patch('qrs_metrics.match_events', wraps=match_events) as comparator:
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


if __name__ == "__main__":
    unittest.main()
