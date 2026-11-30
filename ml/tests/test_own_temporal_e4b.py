"""Temporal/numerical fixtures only: no trained weights, data or forwards."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rhythm.own_preparation import prepare_window as numerical_prepare
from rhythm.own_preparation_v2 import validate_window_policy as legacy_guard, TEMPORAL_POLICY_REF
from rhythm.own_temporal_v3 import read_contract, validate_window, prepare_window, eligible_windows
from rhythm.own_sessions_e4b import Sessions, validate_scope
from rhythm.own_sessions_v3 import Sessions as LegacySessions, validate_scope as legacy_scope, now_ms
from test_own_worker_v2 import valid_window
from test_own_decision_v2 import rehash

OVERLAP_REF = read_contract()["policies"][1]["ref"]


def cadence_window(adc=False, start=0, stride=5):
    window = valid_window(adc, start)
    if stride == 5:
        window["temporal_policy_ref"] = OVERLAP_REF
        window["window_policy"].update(temporal_policy_ref=OVERLAP_REF,
            stride_ticks=5 * window["timebase"]["ticks_per_second"])
        rehash(window)
    return window


def cadence_scope(window, seconds=40, *, start=None):
    frequency = window["timebase"]["ticks_per_second"]
    scope = {key: window[key] for key in ("source_ref", "signal_epoch_id", "clock_id", "channel_ref", "execution_id")}
    scope.update(source_type=window["identity"]["source_type"], start_tick=window["start_tick"] if start is None else start,
        end_tick=(window["start_tick"] if start is None else start) + seconds * frequency,
        ticks_per_second=frequency, expires_at_unix_ms=now_ms() + 60000, purpose="verification",
        temporal_policy_ref=window["temporal_policy_ref"], grid_origin_tick=window["timebase"]["grid_origin_tick"])
    if scope["source_type"] == "annotated_reference":
        scope["record_id"] = window["identity"]["record_id"]
    scope["max_windows"] = eligible_windows(scope["start_tick"], scope["end_tick"], frequency,
                                            scope["grid_origin_tick"], scope["temporal_policy_ref"])
    return scope


class TemporalTests(unittest.TestCase):
    def test_only_ten_second_context_and_five_or_ten_strides(self):
        contract = read_contract()
        self.assertEqual(contract["default_ref"], TEMPORAL_POLICY_REF)
        self.assertEqual([(p["context_seconds"], p["stride_seconds"]) for p in contract["policies"]], [(10, 10), (10, 5)])
        with self.assertRaises(ValueError):
            eligible_windows(0, 20000, 1000, 0, "invented")

    def test_exact_budget_first_grid_and_incomplete_tail(self):
        for frequency in (360, 1000):
            self.assertEqual(eligible_windows(0, 50 * frequency, frequency, 0, OVERLAP_REF), 9)
            self.assertEqual(eligible_windows(10 * frequency, 50 * frequency, frequency, 0, OVERLAP_REF), 7)
            self.assertEqual(eligible_windows(13 * frequency, 49 * frequency, frequency, 0, OVERLAP_REF), 5)
            self.assertEqual(eligible_windows(13 * frequency, 49 * frequency, frequency, 0, TEMPORAL_POLICY_REF), 2)
            self.assertEqual(eligible_windows(0, 9999, 1000, 0, OVERLAP_REF), 0)

    def test_legacy_guard_rejects_shift_and_new_guard_accepts_original_grid(self):
        for adc, frequency in ((False, 360), (True, 1000)):
            window = cadence_window(adc, 5 * frequency)
            validate_window(window)
            with self.assertRaises(ValueError):
                legacy_guard(window)
            self.assertEqual(window["start_tick"], 5 * frequency)

    def test_common_native_and_adc_tensors_are_byte_identical(self):
        for adc, frequency in ((False, 360), (True, 1000)):
            for seconds in (0, 10, 20):
                window = cadence_window(adc, seconds * frequency)
                before = deepcopy(window)
                expected = numerical_prepare(window)
                actual = prepare_window(window)
                self.assertEqual(actual.tensor_sha256, expected.tensor_sha256)
                self.assertEqual(actual.tensor.tobytes(), expected.tensor.tobytes())
                self.assertEqual(window, before)

    def test_shifted_native_reuses_exact_numerical_core_and_original_ticks(self):
        from rhythm.own_preparation import _finish
        window = cadence_window(start=1800)
        expected = _finish(np.asarray(window["X"], dtype=np.float64), {})
        result = prepare_window(window)
        self.assertEqual(result.tensor_sha256, expected.tensor_sha256)
        self.assertEqual(result.metadata["start_tick"], 1800)
        self.assertEqual(result.metadata["end_tick"], 5400)
        self.assertEqual(result.metadata["grid_origin_tick"], 0)
        self.assertEqual(result.metadata["raw_sample_count"], 3600)

    def test_shifted_adc_reuses_original_interpolation_and_window_support(self):
        window = cadence_window(True, 5000)
        result = prepare_window(window)
        projection = deepcopy(window)
        projection["timebase"]["grid_origin_tick"] = 5000
        expected = numerical_prepare(projection)
        self.assertEqual(result.tensor_sha256, expected.tensor_sha256)
        self.assertEqual(result.metadata["grid_origin_tick"], 0)
        self.assertEqual(result.metadata["ticks_per_second"], 1000)
        self.assertFalse(result.metadata["successor_amplitude_used"])

    def test_observed_adc_antecedent_and_successor_amplitude_rules_are_preserved(self):
        window = cadence_window(True, 15000)
        samples = window["samples"]
        samples["time_ticks"] = [tick + 2 for tick in samples["time_ticks"]]
        window["own_preparation_context"] = {"profile": "own_nafib_observed_context/1.0.0", "antecedent": {
            "source_id": window["source_ref"], "signal_epoch_id": window["signal_epoch_id"],
            "clock_id": window["clock_id"], "channel_ref": window["channel_ref"],
            "time_tick": 14997, "source_index": samples["source_indices"][0] - 1, "value": 501}}
        result = prepare_window(window)
        self.assertTrue(result.metadata["left_context_used"])
        samples["values"].append(1e10)
        samples["time_ticks"].append(window["end_tick"] + 2)
        samples["source_indices"].append(samples["source_indices"][-1] + 1)
        window["X"] = samples["values"].copy()
        self.assertEqual(prepare_window(window).tensor_sha256, result.tensor_sha256)
        window["own_preparation_context"]["antecedent"]["source_index"] -= 1
        with self.assertRaises(ValueError):
            prepare_window(window)

    def test_manipulated_policy_or_partial_context_is_rejected(self):
        changes = [lambda w: w["window_policy"].update(stride_ticks=360),
            lambda w: w["window_policy"].update(duration_ticks=1800),
            lambda w: w["window_policy"].update(context_after_ticks=1),
            lambda w: w.update(decision_time=w["end_tick"] - 1),
            lambda w: w["timebase"].update(grid_origin_tick=1),
            lambda w: w["samples"]["time_ticks"].__setitem__(4, 99),
            lambda w: w.update(expected="AFIB"), lambda w: w.update(annotations={})]
        for change in changes:
            window = cadence_window(start=1800)
            change(window)
            rehash(window)
            with self.subTest(change=change), self.assertRaises((ValueError, PermissionError)):
                prepare_window(window)

    def test_adc_gap_missing_antecedent_and_noncausal_frontier_remain_unavailable(self):
        for change in (lambda w: w["samples"]["time_ticks"].__setitem__(10, w["samples"]["time_ticks"][10] + 20),
                       lambda w: w["samples"]["time_ticks"].__setitem__(0, w["start_tick"] + 1),
                       lambda w: w.update(decision_time=w["end_tick"] - 1)):
            window = cadence_window(True, 5000)
            change(window)
            with self.assertRaises(ValueError):
                prepare_window(window)

    def test_reference_origin_and_reserved_records_do_not_relax(self):
        window = cadence_window(start=1800)
        window["identity"]["record_id"] = "101"
        with self.assertRaises(PermissionError):
            prepare_window(window)
        window = cadence_window(start=1801)
        with self.assertRaises(ValueError):
            prepare_window(window)

    def test_historical_ten_second_contract_is_unchanged(self):
        for adc in (False, True):
            window = cadence_window(adc, stride=10)
            self.assertEqual(prepare_window(window).metadata, numerical_prepare(window).metadata)
            window["window_policy"]["stride_ticks"] //= 2
            rehash(window)
            with self.assertRaises(ValueError):
                prepare_window(window)


class CadenceSessionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="e4b-temporal-artificial-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.identity = {"model_id": "model", "model_version": "v3", "service_revision": "3",
            "manifest_sha256": "a" * 64, "ensemble_sha256": "b" * 64, "decision_policy_sha256": "c" * 64}
        self.sessions = Sessions(self.root, self.identity)

    def test_prospective_budget_uses_exact_complete_grid(self):
        scope = cadence_scope(cadence_window(), seconds=25)
        self.assertEqual(scope["max_windows"], 4)
        validate_scope(scope)
        state = self.sessions.create("a" * 32, scope)
        self.assertEqual(state["scope"], scope)
        self.assertEqual(state["operations"], 0)
        for update in ({"max_windows": 5}, {"grid_origin_tick": 1}, {"temporal_policy_ref": "other"}):
            with self.assertRaises((ValueError, PermissionError)):
                validate_scope({**scope, **update})

    def test_historical_scope_keeps_ceil_budget_and_journal_bytes(self):
        scope = cadence_scope(cadence_window(stride=10), seconds=25)
        del scope["temporal_policy_ref"], scope["grid_origin_tick"]
        scope["max_windows"] = 3
        legacy_scope(scope)
        old = LegacySessions(self.root, self.identity)
        old.create("b" * 32, scope)
        path = old._path("b" * 32) / "journal.sqlite3"
        before = path.read_bytes()
        self.assertEqual(self.sessions.state("b" * 32)["scope"], scope)
        self.sessions.create("c" * 32, cadence_scope(cadence_window()))
        self.assertEqual(path.read_bytes(), before)

    def test_policy_origin_binding_is_one_per_session(self):
        scope = cadence_scope(cadence_window())
        self.sessions.create("a" * 32, scope)
        window = cadence_window(start=1800)
        self.sessions.validate_window_scope("a" * 32, window)
        for change in (lambda w: w.update(temporal_policy_ref=TEMPORAL_POLICY_REF),
                       lambda w: w["timebase"].update(grid_origin_tick=10)):
            wrong = deepcopy(window)
            change(wrong)
            with self.assertRaises(PermissionError):
                self.sessions.validate_window_scope("a" * 32, wrong)

    def test_missing_contract_half_and_unknown_scope_fields_are_rejected(self):
        scope = cadence_scope(cadence_window())
        for key in ("temporal_policy_ref", "grid_origin_tick"):
            bad = dict(scope)
            del bad[key]
            with self.assertRaises(PermissionError):
                validate_scope(bad)
        with self.assertRaises(PermissionError):
            validate_scope({**scope, "stride_seconds": 5})


if __name__ == "__main__":
    unittest.main()
