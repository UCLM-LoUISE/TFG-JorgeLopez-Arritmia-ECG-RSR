"""Pruebas sintéticas de construcción #103, sin abrir ECG ni anotaciones reales."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src/data"))
import build_rhythm_development as development


def synthetic_record(rid="100", split="validation", samples=7200,
                     episodes=None, group=None):
    """Preserva un reloj por registro y usa MLII en el segundo canal RAW."""
    return {
        "record_id": rid,
        "group_id": group or f"mitdb_subject_{rid}",
        "split": split,
        "fs_hz": 360,
        "samples_per_channel": samples,
        "channel": {
            "index": 1, "name": "MLII", "units": "mV",
            "adc_gain": 200.0, "baseline": 1024,
        },
        "episodes": episodes or [{
            "start_sample": 0, "end_sample": samples, "label": "(N",
        }],
    }


def synthetic_signal(samples):
    """Señal no constante incluso en subventanas, sin umbrales fisiológicos."""
    indices = np.arange(samples, dtype=np.float64)
    return np.sin(indices / 19.0) + indices / max(samples, 1) / 100


class RhythmDevelopmentBuildTest(unittest.TestCase):
    """Protege población, límites, pureza y validez técnica independientes."""

    @classmethod
    def setUpClass(cls):
        cls.config = json.loads(development.CONFIG.read_text(encoding="utf-8"))

    def windows(self, record=None, signal=None, duration=5):
        record = synthetic_record() if record is None else record
        signal = synthetic_signal(record["samples_per_channel"]) if signal is None else signal
        return development.make_windows(record, signal, duration, self.config)

    def test_unauthorized_ids_fail_before_metadata_hashes_and_wfdb(self):
        """Test, excluidos, desconocidos y rutas no alcanzan ningún lector."""
        assignment = {"records": {"train": ["100"], "validation": ["201", "202"],
                                  "test": ["205", "206"]}}
        for rid in ("205", "206", "107", "999", "../205"):
            with self.subTest(record=rid), \
                    patch.object(development, "read_development_record", side_effect=AssertionError("No metadata")) as metadata, \
                    patch.object(development, "sha256_file", side_effect=AssertionError("No hashes")) as hashes, \
                    patch.object(development.wfdb, "rdheader", side_effect=AssertionError("No cabecera")) as header, \
                    patch.object(development.wfdb, "rdann", side_effect=AssertionError("No anotaciones")) as annotations, \
                    patch.object(development.wfdb, "rdrecord", side_effect=AssertionError("No señal")) as signal:
                with self.assertRaises(ValueError):
                    development.read_signal(rid, assignment, Path("unused"), {}, {})
                for reader in (metadata, hashes, header, annotations, signal):
                    reader.assert_not_called()

    def test_native_grids_have_exact_lengths_and_origin_zero(self):
        for seconds, width in ((5, 1800), (10, 3600), (30, 10800)):
            record = synthetic_record(samples=2 * width)
            with self.subTest(duration=seconds):
                windows = self.windows(record, duration=seconds)
                self.assertEqual([(w["start_sample"], w["end_sample"]) for w in windows],
                                 [(0, width), (width, 2 * width)])
                self.assertTrue(all(w["eligible"] for w in windows))
                self.assertTrue(all(w["duration_s"] == seconds for w in windows))
                self.assertTrue(all(w["fs_hz"] == 360 for w in windows))

    def test_exact_end_is_complete_and_has_no_artificial_tail(self):
        windows = self.windows(synthetic_record(samples=3600), duration=10)
        self.assertEqual(len(windows), 1)
        self.assertEqual(windows[0]["observed_end_sample"], 3600)
        self.assertTrue(windows[0]["eligible"])
        self.assertEqual(windows[0]["exclusion_flags"], [])

    def test_incomplete_tail_preserves_nominal_and_observed_end(self):
        for seconds, width in ((5, 1800), (10, 3600), (30, 10800)):
            with self.subTest(duration=seconds):
                windows = self.windows(synthetic_record(samples=width + 17), duration=seconds)
                self.assertEqual(len(windows), 2)
                full, tail = windows
                self.assertTrue(full["eligible"])
                self.assertEqual((tail["start_sample"], tail["end_sample"], tail["observed_end_sample"]),
                                 (width, 2 * width, width + 17))
                self.assertFalse(tail["eligible"])
                self.assertIn("incomplete_window", tail["exclusion_flags"])
                self.assertEqual(tail["technical_quality"]["status"], "fail")

    def test_tiny_source_is_only_an_incomplete_event(self):
        window, = self.windows(synthetic_record(samples=17))
        self.assertEqual(window["start_sample"], 0)
        self.assertEqual(window["observed_end_sample"], 17)
        self.assertFalse(window["eligible"])
        self.assertIn("incomplete_window", window["exclusion_flags"])

    def test_unknown_prefix_is_preserved_without_normal_inference(self):
        record = synthetic_record(samples=3600, episodes=[
            {"start_sample": 0, "end_sample": 1800, "label": None},
            {"start_sample": 1800, "end_sample": 3600, "label": "(N"},
        ])
        unknown, normal = self.windows(record)
        self.assertIsNone(unknown["target_class"])
        self.assertFalse(unknown["eligible"])
        self.assertIn("unknown_rhythm", unknown["exclusion_flags"])
        self.assertEqual(unknown["technical_quality"]["status"], "pass")
        self.assertEqual(normal["target_class"], 0)
        self.assertTrue(normal["eligible"])

    def test_exact_rhythm_boundary_does_not_mix_adjacent_windows(self):
        record = synthetic_record(samples=3600, episodes=[
            {"start_sample": 0, "end_sample": 1800, "label": "(N"},
            {"start_sample": 1800, "end_sample": 3600, "label": "(AFIB"},
        ])
        windows = self.windows(record)
        self.assertEqual([w["target_class"] for w in windows], [0, 1])
        self.assertTrue(all(w["eligible"] for w in windows))

    def test_one_sample_transition_rejects_majority_label(self):
        for change in (1, 1799):
            record = synthetic_record(samples=1800, episodes=[
                {"start_sample": 0, "end_sample": change, "label": "(N"},
                {"start_sample": change, "end_sample": 1800, "label": "(AFIB"},
            ])
            with self.subTest(change=change):
                window, = self.windows(record)
                self.assertIsNone(window["target_class"])
                self.assertFalse(window["eligible"])
                self.assertIn("mixed_rhythm", window["exclusion_flags"])

    def test_other_rhythms_never_become_main_classes(self):
        for label in ("(B", "(T", "(VT", "(P", "(NEW"):
            record = synthetic_record(samples=1800, episodes=[
                {"start_sample": 0, "end_sample": 1800, "label": label},
            ])
            with self.subTest(label=label):
                window, = self.windows(record)
                self.assertIsNone(window["target_class"])
                self.assertFalse(window["eligible"])
                self.assertIn("other_rhythm", window["exclusion_flags"])
                self.assertEqual(window["technical_quality"]["status"], "pass")

    def test_misaligned_b_longer_than_five_seconds_can_have_no_pure_window(self):
        record = synthetic_record(samples=3600, episodes=[
            {"start_sample": 0, "end_sample": 1, "label": "(N"},
            {"start_sample": 1, "end_sample": 2146, "label": "(B"},
            {"start_sample": 2146, "end_sample": 3600, "label": "(N"},
        ])
        windows = self.windows(record)
        self.assertEqual([w["start_sample"] for w in windows], [0, 1800])
        self.assertTrue(all(not w["eligible"] for w in windows))
        self.assertTrue(all(w["target_class"] is None for w in windows))
        self.assertTrue(all("mixed_rhythm" in w["exclusion_flags"] for w in windows))

    def test_nan_and_inf_fail_only_affected_window(self):
        for value in (np.nan, np.inf, -np.inf):
            signal = synthetic_signal(3600)
            signal[1799] = value
            with self.subTest(value=value):
                first, second = self.windows(synthetic_record(samples=3600), signal)
                self.assertFalse(first["eligible"])
                self.assertIn("non_finite", first["exclusion_flags"])
                self.assertEqual(first["technical_quality"]["status"], "fail")
                self.assertTrue(second["eligible"])

    def test_exact_constant_fails_without_low_variance_threshold(self):
        record = synthetic_record(samples=1800)
        constant, = self.windows(record, np.full(1800, 0.125))
        self.assertFalse(constant["eligible"])
        self.assertIn("exact_constant", constant["exclusion_flags"])
        almost_constant = np.full(1800, 0.125)
        almost_constant[-1] = np.nextafter(0.125, 1.0)
        varied, = self.windows(record, almost_constant)
        self.assertTrue(varied["eligible"])

    def test_multiple_exclusions_are_retained_together(self):
        record = synthetic_record(samples=1800, episodes=[
            {"start_sample": 0, "end_sample": 1800, "label": None},
        ])
        signal = synthetic_signal(1800)
        signal[1] = np.nan
        window, = self.windows(record, signal)
        self.assertTrue({"unknown_rhythm", "non_finite"} <= set(window["exclusion_flags"]))
        self.assertIsNone(window["target_class"])
        self.assertFalse(window["eligible"])

    def test_channel_and_unit_fail_with_compatible_reason_code(self):
        for key, value, flag in (("name", "V1", "incompatible_channel"),
                                 ("units", "ADC_count", "incompatible_units")):
            record = synthetic_record(samples=1800)
            record["channel"][key] = value
            with self.subTest(field=key):
                window, = self.windows(record)
                self.assertFalse(window["eligible"])
                self.assertIn(flag, window["exclusion_flags"])
                self.assertEqual(window["reason_code"], "incompatible_input")

    def test_missing_mask_invalidates_without_imputation(self):
        record = synthetic_record(samples=3600)
        record["missing_mask"] = np.zeros(3600, dtype=bool)
        record["missing_mask"][7] = True
        first, second = self.windows(record)
        self.assertFalse(first["eligible"])
        self.assertIn("missing_data", first["exclusion_flags"])
        self.assertTrue(second["eligible"])

    def test_known_gap_affects_intersected_support_without_moving_grid(self):
        record = synthetic_record(samples=5400)
        record["gaps"] = [{"left_sample": 1799, "right_sample": 1801}]
        windows = self.windows(record)
        self.assertEqual([w["start_sample"] for w in windows], [0, 1800, 3600])
        self.assertEqual([w["eligible"] for w in windows], [False, False, True])
        self.assertTrue(all("gap" in w["exclusion_flags"] for w in windows[:2]))

    def test_gap_strictly_outside_support_does_not_reject_window(self):
        record = synthetic_record(samples=3600)
        record["gaps"] = [{"left_sample": 2000, "right_sample": 2005}]
        first, second = self.windows(record)
        self.assertTrue(first["eligible"])
        self.assertFalse(second["eligible"])
        self.assertIn("gap", second["exclusion_flags"])

    def test_open_gap_ending_at_start_is_outside_subsequent_support(self):
        record = synthetic_record(samples=3600)
        record["gaps"] = [{"left_sample": 1799, "right_sample": 1800}]
        first, second = self.windows(record)
        self.assertFalse(first["eligible"])
        self.assertTrue(second["eligible"])

    def test_malformed_gap_is_not_silently_ignored(self):
        for left, right in ((10, 10), (11, 10), (-1, 10), (10, 3600)):
            record = synthetic_record(samples=3600)
            record["gaps"] = [{"left_sample": left, "right_sample": right}]
            with self.subTest(gap=(left, right)), self.assertRaises(ValueError):
                self.windows(record)

    def test_incoherent_indices_or_times_and_incorrect_mask_fail(self):
        for field in ("sample_indices", "sample_times_s", "missing_mask"):
            record = synthetic_record(samples=3600)
            values = np.arange(3600) if field == "sample_indices" else np.arange(3600) / 360
            values[2000] += 1
            record[field] = values if field != "missing_mask" else np.zeros(3599, dtype=bool)
            with self.subTest(field=field):
                self.assertFalse(self.windows(record)[1]["eligible"])

    def test_b_coverage_is_evidence_and_never_main_eligibility(self):
        record = synthetic_record(samples=3600, episodes=[{
            "start_sample": 0, "end_sample": 3600, "label": "(B"}])
        windows = self.windows(record)
        summary = development.summarize_rows(windows, "(B")
        self.assertEqual(summary["potential_evidence_only"], 2)
        self.assertEqual(summary["eligible"], 0)
        self.assertEqual(summary["pure_quality_losses"], 0)
        self.assertEqual(summary["label_reference_duration_s"], 10)

    def test_afib_gate_keeps_zero_group_after_quality_loss(self):
        records, windows = [], []
        for split, ids in (("train", ("201", "210", "222")), ("validation", ("203", "217"))):
            for rid in ids:
                record = synthetic_record(rid, split, 7200, episodes=[{
                    "start_sample": 0, "end_sample": 7200, "label": "(AFIB"}])
                records.append(record)
                for seconds in (5, 10, 30):
                    signal = np.zeros(7200) if rid == "222" else synthetic_signal(7200)
                    windows.extend(self.windows(record, signal, seconds))
        result = development.coverage(windows, records)
        self.assertCountEqual(
            [(row["split"], row["duration_s"]) for row in result["afib_gate"]],
            [("train", 5), ("train", 10), ("validation", 5), ("validation", 10)],
        )
        for row in result["afib_gate"]:
            if row["split"] == "train":
                self.assertFalse(row["pass"])
                self.assertEqual(row["eligible_by_expected_group"]["mitdb_subject_222"], 0)
            else:
                self.assertTrue(row["pass"])

    def test_b_group_minimum_does_not_require_two_windows_per_group(self):
        records, windows = [], []
        for split, ids in (("train", ("100", "201")), ("validation", ("203", "204"))):
            for rid in ids:
                record = synthetic_record(rid, split, 1800, episodes=[{
                    "start_sample": 0, "end_sample": 1800, "label": "(B"}])
                records.append(record)
                windows.extend(self.windows(record))
        result = development.coverage(windows, records)
        evidence = result["b_evidence"]
        self.assertCountEqual([(row["split"], row["duration_s"]) for row in evidence],
                              [("train", 5), ("validation", 5)])
        expected_counts = {"train": {"mitdb_subject_100": 1, "mitdb_subject_201": 1},
                           "validation": {"mitdb_subject_203": 1, "mitdb_subject_204": 1}}
        for row in evidence:
            self.assertEqual(row["valid_by_annotated_group"], expected_counts[row["split"]])
            self.assertTrue(row["passes_necessary_group_condition"])
            self.assertFalse(row["accepted_main_class"])

    def test_authorized_signal_uses_selected_name_index_and_actual_wfdb_dac(self):
        assignment = {"records": {"train": ["100"], "validation": ["201"], "test": ["205"]}}
        record = synthetic_record("100", "train", 1800)
        record["source_sha256"] = {}
        digital = (1000 + np.arange(1800) % 100).astype(np.int16).reshape(-1, 1)
        digital[17, 0] = -2048
        wfdb_record = development.wfdb.Record(
            fs=360, sig_len=1800, sig_name=["MLII"], units=["mV"],
            adc_gain=[200.0], baseline=[1024], fmt=["212"], d_signal=digital)
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            (raw / "100.dat").write_bytes(b"synthetic")
            digest = development.sha256_file(raw / "100.dat")
            with patch.object(development, "read_development_record", return_value=record), \
                    patch.object(development.wfdb, "rdrecord", return_value=wfdb_record) as reader:
                metadata, values = development.read_signal("100", assignment, raw, {}, {"100.dat": digest})
            reader.assert_called_once_with(str(raw / "100"), physical=False, channels=[1], return_res=16)
        self.assertEqual(values[0], (1000 - 1024) / 200)
        self.assertTrue(np.isnan(values[17]))
        self.assertTrue(metadata["missing_mask"][17])

    def test_signal_hash_mismatch_fails_before_wfdb(self):
        assignment = {"records": {"train": ["100"], "validation": ["201"], "test": ["205"]}}
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            (raw / "100.dat").write_bytes(b"altered")
            with patch.object(development, "read_development_record", return_value=synthetic_record()), \
                    patch.object(development.wfdb, "rdrecord") as reader:
                with self.assertRaises(ValueError):
                    development.read_signal("100", assignment, raw, {}, {"100.dat": "0" * 64})
            reader.assert_not_called()

    def test_raw_audit_guard_rejects_test_symlink_and_writes(self):
        # El audit hook es permanente: se prueba en proceso aislado con RAW ficticio.
        with tempfile.TemporaryDirectory() as directory:
            raw = Path(directory)
            (raw / "100.dat").write_text("authorized synthetic")
            (raw / "205.dat").write_text("forbidden synthetic")
            (raw / "100.atr").symlink_to(raw / "205.dat")
            script = '''
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import build_rhythm_development as b
raw = Path(sys.argv[2])
opened = b.install_raw_guard(raw, ["100"])
assert (raw / "100.dat").read_text() == "authorized synthetic"
for target, mode in [("205.dat", "r"), ("100.atr", "r"), ("100.dat", "w")]:
    try:
        (raw / target).open(mode)
    except PermissionError:
        pass
    else:
        raise AssertionError("No se rechazó " + target + mode)
assert set(opened) == {"100.dat"}
'''
            result = subprocess.run([sys.executable, "-B", "-c", script, str(ROOT / "ml/src/data"), str(raw)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_secondary_windows_are_identified_without_promoting_duration(self):
        record = synthetic_record(samples=10800)
        window, = self.windows(record, duration=30)
        self.assertEqual(window["purpose"], "secondary_coverage")
        self.assertEqual(self.config["secondary_duration_s"], 30)

    def test_repeated_rhythm_notes_use_inherited_semiopen_parser(self):
        from audit_mitbih_original import rhythm_episodes
        episodes, counters = rhythm_episodes([1, 2, 1800], ["+", "+", "+"],
                                             ["(N\x00", "(N", "(AFIB"], 3600)
        self.assertEqual(episodes, [
            {"start_sample": 0, "end_sample": 1, "label": None},
            {"start_sample": 1, "end_sample": 1800, "label": "(N"},
            {"start_sample": 1800, "end_sample": 3600, "label": "(AFIB"}])
        self.assertEqual(counters["repeated_same_rhythm_events"], 1)
        self.assertEqual(counters["nul_padded_rhythm_notes"], 1)

    def test_group_coverage_is_order_independent_and_has_zero_rows(self):
        records = [synthetic_record("201", "train", 3600), synthetic_record("202", "train", 3600)]
        windows = [w for r in records for seconds in (5, 10, 30) for w in self.windows(r, duration=seconds)]
        expected = development.coverage(windows, records)
        self.assertEqual(expected, development.coverage(list(reversed(windows)), list(reversed(records))))
        self.assertTrue(any(r["label"] == "(AFIB" and r["pure"] == 0 for r in expected["by_group"]))

    def test_indices_and_times_preserve_original_uniform_clock(self):
        record = synthetic_record(samples=3600)
        record["sample_indices"] = np.arange(3600)
        record["sample_times_s"] = np.arange(3600) / 360
        self.assertTrue(all(w["eligible"] for w in self.windows(record)))
        self.assertEqual(record["sample_indices"].tolist(), list(range(3600)))

    def test_short_signal_never_gets_filled_to_expected_length(self):
        record = synthetic_record(samples=3600)
        windows = self.windows(record, synthetic_signal(3599))
        self.assertFalse(windows[-1]["eligible"])
        self.assertTrue({"missing_data", "length_mismatch"}.intersection(windows[-1]["exclusion_flags"]))

    def test_201_202_share_group_but_keep_independent_record_clocks(self):
        group = "mitdb_subject_201_202"
        first = synthetic_record("201", "train", 1800, group=group)
        second = synthetic_record("202", "train", 1800, group=group)
        windows = self.windows(first) + self.windows(second)
        self.assertEqual([w["group_id"] for w in windows], [group, group])
        self.assertEqual([w["record_id"] for w in windows], ["201", "202"])
        self.assertEqual([w["start_sample"] for w in windows], [0, 0])
        self.assertNotEqual(windows[0]["clock_id"], windows[1]["clock_id"])
        self.assertNotEqual(windows[0]["window_id"], windows[1]["window_id"])

    def test_record_tails_are_never_joined_into_complete_window(self):
        records = [synthetic_record("201", samples=900), synthetic_record("202", samples=900)]
        windows = [w for record in records for w in self.windows(record)]
        self.assertEqual(len(windows), 2)
        self.assertTrue(all(not w["eligible"] for w in windows))
        self.assertEqual([w["observed_end_sample"] for w in windows], [900, 900])

    def test_window_identity_does_not_depend_on_record_iteration_order(self):
        records = [synthetic_record("201", samples=3600), synthetic_record("202", samples=3600)]
        def build(sequence):
            return sorted([w for r in sequence for w in self.windows(r)], key=lambda w: w["window_id"])
        self.assertEqual(build(records), build(list(reversed(records))))

    def test_same_input_preserves_windows_and_does_not_mutate_config_or_episodes(self):
        record = synthetic_record(samples=3600)
        before_record, before_config = copy.deepcopy(record), copy.deepcopy(self.config)
        expected = self.windows(record)
        self.assertEqual(expected, self.windows(record))
        self.assertEqual(record, before_record)
        self.assertEqual(self.config, before_config)

    def test_common_population_uses_last_five_seconds_and_same_decisions(self):
        record = synthetic_record(samples=7200)
        pairs = development.common_pairs(self.windows(record, duration=5) + self.windows(record, duration=10))
        self.assertEqual([p["end_sample"] for p in pairs], [3600, 7200])
        self.assertEqual([p["start_sample_5s"] for p in pairs], [1800, 5400])
        self.assertEqual([p["start_sample_10s"] for p in pairs], [0, 3600])
        self.assertTrue(all(p["split"] == "validation" and p["target_class"] == 0 for p in pairs))

    def test_common_population_requires_pure_ten_second_block(self):
        record = synthetic_record(samples=3600, episodes=[
            {"start_sample": 0, "end_sample": 1800, "label": "(N"},
            {"start_sample": 1800, "end_sample": 3600, "label": "(AFIB"},
        ])
        self.assertTrue(self.windows(record, duration=5)[1]["eligible"])
        self.assertEqual(development.common_pairs(self.windows(record, duration=5) + self.windows(record, duration=10)), [])

    def test_common_population_requires_quality_in_both_windows(self):
        record = synthetic_record(samples=3600)
        for bad_index in (0, 2000):
            signal = synthetic_signal(3600)
            signal[bad_index] = np.nan
            with self.subTest(bad_index=bad_index):
                windows = self.windows(record, signal, 5) + self.windows(record, signal, 10)
                self.assertEqual(development.common_pairs(windows), [])
        windows = self.windows(record, duration=5) + self.windows(record, duration=10)
        matched_five = next(w for w in windows if w["duration_s"] == 5 and w["end_sample"] == 3600)
        matched_five["eligible"] = False
        self.assertEqual(development.common_pairs(windows), [])

    def test_common_population_excludes_training_and_foreign_rhythms(self):
        for split, label in (("train", "(N"), ("validation", "(B")):
            record = synthetic_record(split=split, samples=3600, episodes=[
                {"start_sample": 0, "end_sample": 3600, "label": label},
            ])
            with self.subTest(split=split, label=label):
                windows = self.windows(record, duration=5) + self.windows(record, duration=10)
                self.assertEqual(development.common_pairs(windows), [])

    def test_common_selection_is_independent_of_predictions_and_input_order(self):
        record = synthetic_record(samples=7200)
        windows = self.windows(record, duration=5) + self.windows(record, duration=10)
        expected = development.common_pairs(windows)
        for i, window in enumerate(windows):
            window["predicted_class"] = i % 2
            window["scores"] = [1.0, 0.0]
        self.assertEqual(expected, development.common_pairs(list(reversed(windows))))


if __name__ == "__main__":
    unittest.main()
