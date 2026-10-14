"""Regresiones de software #121 con datos inventados, nunca ECG real.

Los arrays y bytes se construyen en memoria o directorios temporales de prueba.
Los métodos XQRS de arrays artificiales no son pilotos ni intentos científicos.
"""
from __future__ import annotations
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))

from contextlib import ExitStack
import copy
import io
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import warnings
import numpy as np
import wfdb
from wfdb.processing import XQRS
from qrs_rr.detector import G1_FEATURE_NAMES, PREPARATION_ID, default_detector_config, detect_window, extract_g1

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
        with patch('qrs_rr.detector.np.std', return_value=np.nan):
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

from itertools import combinations
from math import comb
from pathlib import Path
import builtins
import sys
import unittest
from unittest.mock import patch
import numpy as np
from qrs_rr import matching as matcher
from qrs_rr.matching import match_events, matcher_contract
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
