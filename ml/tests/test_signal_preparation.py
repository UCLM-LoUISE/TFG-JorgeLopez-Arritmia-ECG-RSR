"""Preparación identidad #104: pruebas sintéticas, sin ECG ni modelos reales."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))
sys.path.insert(0, str(ROOT / "ml/src/data"))
from rhythm.signal_preparation import load_profiles, prepare_fragment, profile_ref, select_view
import build_rhythm_development as development


def synthetic_fragment(samples=3600, *, record_id="201", start=0, adc=False):
    """Fragmento contractual con valores inventados y reloj de fuente preservado."""
    indices = np.arange(start, start + samples, dtype=np.int64)
    values = np.sin(indices / 19.0) + indices / 360000.0
    clock = f"synthetic/{record_id}/epoch_0"
    if adc:
        values = (500 + indices % 17).astype(np.int64)
        # Marcas observadas: ningún i/200 ni ajuste para uniformizar.
        ticks = start * 5 + np.cumsum(np.resize(np.array([5, 7, 4]), samples))
    else:
        ticks = indices.copy()
    return {
        "contract_version": "ecg_signal_inference/1.0.0",
        "fragment_id": f"synthetic-fragment/{record_id}/{start}",
        "identity": {
            "source_type": "capture_replay" if adc else "annotated_reference",
            "source_id": f"synthetic/source/{record_id}",
            "capture_id": f"synthetic/capture/{record_id}" if adc else None,
            "device_session_id": "synthetic/session_001" if adc else None,
            "record_id": None if adc else record_id,
            "subject_id": None,
            "group_id": None if adc else (
                "mitdb_subject_201_202" if record_id in ("201", "202")
                else f"mitdb_subject_{record_id}"),
            "device_id": "synthetic/device" if adc else None,
            "firmware_build_id": None,
        },
        "signal_epoch_id": clock,
        "channel": {
            "channel_id": "A0" if adc else "MLII",
            "name": "A0" if adc else "MLII",
            "lead": "unknown" if adc else "MLII",
            "unit": "ADC_count" if adc else "mV",
            "calibration_ref": None if adc else "synthetic/header-gain-baseline",
        },
        "nominal_sampling_rate_hz": 200 if adc else 360,
        "timebase": {
            "clock_id": clock,
            "ticks_per_second": 1000 if adc else 360,
            "timestamp_origin": "source_observed" if adc else "uniform_source_reconstructed",
            "resolution_ticks": 1,
            "grid_origin_tick": 0,
            "uniform_period_ticks": None if adc else 1,
        },
        "samples": {"values": values, "source_indices": indices, "time_ticks": ticks},
        "representation": "raw",
        "raw_ref": f"synthetic/original/{record_id}",
        "processing_ref": None,
        "continuity": {
            "policy_ref": "device_observed_200_v1" if adc else "reference_uniform_v1",
            "status": "continuous",
            "events": [],
        },
        "provenance": {
            "adapter_ref": "synthetic/adapter-v1",
            "origin_ref": "synthetic/fixture",
            "dataset_id": None if adc else "mitbih_original",
            "dataset_version": None if adc else "1.0.0",
            "artifact_hashes": {},
            "identity_mapping": {},
        },
    }


def fragment_slice(fragment, start, end):
    """Solo corta lotes: no renumera índices, marcas ni origen de la época."""
    result = copy.deepcopy(fragment)
    result["fragment_id"] += f"/{start}-{end}"
    result["samples"] = {key: values[start:end] for key, values in fragment["samples"].items()}
    return result


def record_for_window(fragment, gaps=()):
    """Metadata sintética del constructor existente, anotación ajena al preparador."""
    count = len(fragment["samples"]["values"])
    return {
        "record_id": fragment["identity"]["record_id"],
        "group_id": fragment["identity"]["group_id"],
        "split": "validation",
        "fs_hz": 360,
        "samples_per_channel": count,
        "channel": {"name": "MLII", "units": "mV", "index": 1,
                    "adc_gain": 200.0, "baseline": 1024},
        "episodes": [{"start_sample": 0, "end_sample": count, "label": "(N"}],
        "sample_indices": fragment["samples"]["source_indices"],
        "sample_times_s": fragment["samples"]["time_ticks"] / 360,
        "gaps": list(gaps),
    }


class SignalPreparationTest(unittest.TestCase):
    """Identidad, separación de perfiles y aptitud por soporte, nunca por batch."""

    @classmethod
    def setUpClass(cls):
        cls.config = load_profiles()
        cls.mitbih = cls.config["profiles"]["mitbih_predictor"]
        cls.adc = cls.config["profiles"]["device_adc"]
        cls.visual = cls.config["visual_profile"]
        cls.build_config = json.loads(development.CONFIG.read_text(encoding="utf-8"))

    def test_same_config_has_same_reference_and_explicit_hash(self):
        second = load_profiles()["profiles"]["mitbih_predictor"]
        reference = profile_ref(self.mitbih)
        self.assertEqual(reference, profile_ref(second))
        self.assertEqual(reference, f"{self.mitbih['processing_id']}/{self.mitbih['version']}"
                         f"/sha256:{self.mitbih['config_hash']}")
        self.assertEqual(len(self.mitbih["config_hash"]), 64)

    def test_json_key_order_does_not_change_reference(self):
        def reversed_keys(value):
            if isinstance(value, dict):
                return {key: reversed_keys(value[key]) for key in reversed(list(value))}
            if isinstance(value, list):
                return [reversed_keys(item) for item in value]
            return value
        self.assertEqual(profile_ref(self.mitbih), profile_ref(reversed_keys(self.mitbih)))

    def test_modified_hash_is_rejected(self):
        changed = copy.deepcopy(self.mitbih)
        changed["config_hash"] = "0" * 64
        with self.assertRaises(ValueError):
            profile_ref(changed)
        with self.assertRaises(ValueError):
            prepare_fragment(synthetic_fragment(), changed)

    def test_mitbih_identity_preserves_arrays_and_physical_metadata(self):
        fragment = synthetic_fragment()
        before = copy.deepcopy(fragment)
        result = prepare_fragment(fragment, self.mitbih)
        self.assertIs(result.signal, fragment)
        self.assertEqual(result.preparation_ref, profile_ref(self.mitbih))
        self.assertEqual(result.model_preprocessing_ref, profile_ref(self.mitbih))
        self.assertEqual(result.signal["representation"], "raw")
        self.assertIsNone(result.signal["processing_ref"])
        for key in ("values", "source_indices", "time_ticks"):
            self.assertIs(result.signal["samples"][key], fragment["samples"][key])
            np.testing.assert_array_equal(fragment["samples"][key], before["samples"][key])
        for key in ("identity", "channel", "timebase", "continuity", "provenance", "raw_ref"):
            self.assertEqual(fragment[key], before[key])
        self.assertEqual(len(result.signal["samples"]["values"]), 3600)
        self.assertEqual(result.signal["channel"]["unit"], "mV")
        self.assertEqual(result.signal["nominal_sampling_rate_hz"], 360)

    def test_reference_is_unfiltered_stateless_and_has_no_learned_parameters(self):
        for key in ("filter", "resampling", "normalization", "fit_artifact_ref"):
            self.assertIsNone(self.mitbih[key])
        self.assertEqual(self.mitbih["operations"], [])
        self.assertFalse(self.mitbih["stateful"])
        for key in ("warmup_samples", "past_context_samples", "future_context_samples"):
            self.assertEqual(self.mitbih[key], 0)
        self.assertTrue(self.mitbih["raw_preserved"])
        changed = copy.deepcopy(self.mitbih)
        changed["filter"] = "undeclared_filter"
        with self.assertRaises(ValueError):
            prepare_fragment(synthetic_fragment(), changed)

    def test_channel_units_frequency_and_calibration_are_not_guessed(self):
        for location, key, value in (
            ("channel", "name", "V1"), ("channel", "lead", "unknown"),
            ("channel", "unit", "ADC_count"), ("channel", "calibration_ref", None),
            ("timebase", "ticks_per_second", 1000),
            ("timebase", "uniform_period_ticks", None),
            ("timebase", "timestamp_origin", "source_observed"),
            ("timebase", "grid_origin_tick", 1),
            ("provenance", "dataset_id", "other_dataset"),
            ("provenance", "dataset_version", "other_version"),
        ):
            fragment = synthetic_fragment()
            fragment[location][key] = value
            with self.subTest(location=location, key=key), self.assertRaises(ValueError):
                prepare_fragment(fragment, self.mitbih)
        fragment = synthetic_fragment()
        fragment["nominal_sampling_rate_hz"] = 200
        with self.assertRaises(ValueError):
            prepare_fragment(fragment, self.mitbih)

    def test_incompatible_contract_or_processed_input_is_rejected(self):
        for key, value in (("contract_version", "ecg_signal_inference/999"),
                           ("representation", "processed"), ("processing_ref", "other/recipe")):
            fragment = synthetic_fragment()
            fragment[key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                prepare_fragment(fragment, self.mitbih)

    def test_inconsistent_array_lengths_are_rejected_without_repair(self):
        for key in ("source_indices", "time_ticks"):
            fragment = synthetic_fragment()
            fragment["samples"][key] = fragment["samples"][key][:-1]
            with self.subTest(field=key), self.assertRaises(ValueError):
                prepare_fragment(fragment, self.mitbih)
            self.assertEqual(len(fragment["samples"][key]), 3599)

    def test_complete_vs_fragmented_preserves_every_sample_and_tick(self):
        fragment = synthetic_fragment(3600)
        complete = prepare_fragment(fragment, self.mitbih)
        for batch in (1, 10, 32, 1799, 3600):
            chunks = [prepare_fragment(fragment_slice(fragment, start, min(start + batch, 3600)),
                                       self.mitbih).signal["samples"]
                      for start in range(0, 3600, batch)]
            with self.subTest(batch=batch):
                for key in ("values", "source_indices", "time_ticks"):
                    np.testing.assert_array_equal(np.concatenate([part[key] for part in chunks]),
                                                  complete.signal["samples"][key])

    def test_one_sample_fragment_is_not_mistaken_for_constant_window(self):
        fragment = synthetic_fragment(1)
        self.assertIs(prepare_fragment(fragment, self.mitbih).signal, fragment)

    def test_records_201_202_keep_their_clocks_and_never_share_state(self):
        first, second = synthetic_fragment(record_id="201"), synthetic_fragment(record_id="202")
        before = first["samples"]["values"].copy()
        prepare_fragment(first, self.mitbih)
        result = prepare_fragment(second, self.mitbih)
        repeated = prepare_fragment(first, self.mitbih)
        self.assertEqual(first["identity"]["group_id"], second["identity"]["group_id"])
        self.assertNotEqual(first["timebase"]["clock_id"], second["timebase"]["clock_id"])
        self.assertNotEqual(first["identity"]["source_id"], second["identity"]["source_id"])
        self.assertIs(result.signal, second)
        self.assertIs(repeated.signal, first)
        np.testing.assert_array_equal(first["samples"]["values"], before)
        self.assertEqual(len(result.signal["samples"]["values"]), 3600)

    def test_absent_or_nonfinite_values_survive_without_imputation(self):
        fragment = synthetic_fragment()
        fragment["samples"]["values"][:3] = [np.nan, np.inf, -np.inf]
        result = prepare_fragment(fragment, self.mitbih)
        self.assertTrue(np.isnan(result.signal["samples"]["values"][0]))
        self.assertTrue(np.isposinf(result.signal["samples"]["values"][1]))
        self.assertTrue(np.isneginf(result.signal["samples"]["values"][2]))
        self.assertIs(result.signal["samples"]["values"], fragment["samples"]["values"])

    def test_gap_metadata_and_source_indices_are_preserved(self):
        fragment = synthetic_fragment(3600)
        fragment["samples"]["source_indices"][1800:] += 2
        fragment["samples"]["time_ticks"][1800:] += 2
        event = {"event_id": "synthetic/gap", "kind": "index_gap", "left_tick": 1799,
                 "right_tick": 1802, "missing_source_samples": 2,
                 "left_sample_ref": "synthetic/1799", "right_sample_ref": "synthetic/1802",
                 "rule_ref": "reference_uniform_v1", "evidence": {}}
        fragment["continuity"].update(status="discontinuous", events=[event])
        result = prepare_fragment(fragment, self.mitbih)
        self.assertEqual(result.signal["continuity"]["events"], [event])
        self.assertEqual(result.signal["samples"]["source_indices"][1800], 1802)
        self.assertEqual(len(result.signal["samples"]["values"]), 3600)

    def test_identity_keeps_existing_window_validity_and_exclusions(self):
        for bad_index in (None, 7, 1807):
            fragment = synthetic_fragment(3600)
            if bad_index is not None:
                fragment["samples"]["values"][bad_index] = np.nan
            record = record_for_window(fragment)
            raw = fragment["samples"]["values"]
            expected = development.make_windows(record, raw, 5, self.build_config)
            prepared = prepare_fragment(fragment, self.mitbih)
            actual = development.make_windows(record, prepared.signal["samples"]["values"],
                                               5, self.build_config)
            with self.subTest(index=bad_index):
                self.assertEqual(actual, expected)
                self.assertEqual([window["eligible"] for window in actual],
                                 [bad_index is None or bad_index >= 1800,
                                  bad_index is None or bad_index < 1800])

    def test_invalid_times_remain_traceable_and_only_affect_their_window(self):
        fragment = synthetic_fragment(3600)
        fragment["samples"]["time_ticks"][10] = 9
        prepared = prepare_fragment(fragment, self.mitbih)
        self.assertEqual(prepared.signal["samples"]["time_ticks"][10], 9)
        rows = development.make_windows(record_for_window(fragment),
                                         prepared.signal["samples"]["values"], 5, self.build_config)
        self.assertEqual([row["eligible"] for row in rows], [False, True])
        self.assertEqual(rows[0]["reason_code"], "invalid_data")
        self.assertIn("incoherent_time", rows[0]["technical_quality"]["flags"])

    def test_gap_invalidates_only_intersected_support_without_reset_state(self):
        for gap, expected in (({"left_sample": 1799, "right_sample": 1801}, [False, False, True]),
                              ({"left_sample": 2000, "right_sample": 2005}, [True, False, True]),
                              ({"left_sample": 1799, "right_sample": 1800}, [False, True, True])):
            fragment = synthetic_fragment(5400)
            prepared = prepare_fragment(fragment, self.mitbih)
            rows = development.make_windows(record_for_window(fragment, [gap]),
                                             prepared.signal["samples"]["values"], 5, self.build_config)
            with self.subTest(gap=gap):
                self.assertEqual([row["eligible"] for row in rows], expected)
                self.assertEqual([row["start_sample"] for row in rows], [0, 1800, 3600])
                self.assertEqual(len(prepared.signal["samples"]["values"]), 5400)

    def test_incomplete_tail_is_not_extended_or_joined(self):
        fragment = synthetic_fragment(1817)
        prepared = prepare_fragment(fragment, self.mitbih)
        rows = development.make_windows(record_for_window(fragment),
                                         prepared.signal["samples"]["values"], 5, self.build_config)
        self.assertEqual(len(prepared.signal["samples"]["values"]), 1817)
        self.assertEqual([row["eligible"] for row in rows], [True, False])
        self.assertEqual(rows[-1]["reason_code"], "insufficient_data")
        self.assertEqual(rows[-1]["observed_end_sample"], 1817)

    def test_values_after_window_do_not_change_prepared_prefix(self):
        first = synthetic_fragment(3600)
        second = copy.deepcopy(first)
        second["samples"]["values"][1800:] = np.nan
        outputs = [prepare_fragment(fragment, self.mitbih) for fragment in (first, second)]
        np.testing.assert_array_equal(outputs[0].signal["samples"]["values"][:1800],
                                      outputs[1].signal["samples"]["values"][:1800])
        self.assertEqual(outputs[0].model_preprocessing_ref, outputs[1].model_preprocessing_ref)
        rows = [development.make_windows(record_for_window(fragment),
                                          output.signal["samples"]["values"], 5, self.build_config)
                for fragment, output in zip((first, second), outputs)]
        self.assertEqual(rows[0][0], rows[1][0])
        self.assertTrue(rows[1][0]["eligible"])
        self.assertFalse(rows[1][1]["eligible"])

    def test_adc_preserves_integer_counts_and_observed_irregular_clock(self):
        fragment = synthetic_fragment(33, adc=True)
        before = copy.deepcopy(fragment)
        result = prepare_fragment(fragment, self.adc)
        self.assertIs(result.signal, fragment)
        self.assertIsNone(result.model_preprocessing_ref)
        self.assertEqual(result.preparation_ref, profile_ref(self.adc))
        self.assertEqual(result.signal["channel"]["unit"], "ADC_count")
        self.assertEqual(result.signal["channel"]["name"], "A0")
        self.assertEqual(result.signal["channel"]["lead"], "unknown")
        self.assertIsNone(result.signal["channel"]["calibration_ref"])
        self.assertTrue(np.issubdtype(result.signal["samples"]["values"].dtype, np.integer))
        for key in ("values", "source_indices", "time_ticks"):
            np.testing.assert_array_equal(result.signal["samples"][key], before["samples"][key])
        self.assertEqual(set(np.diff(result.signal["samples"]["time_ticks"])), {4, 5, 7})

    def test_nominal_adc_frequency_may_be_unknown_without_creating_samples(self):
        fragment = synthetic_fragment(17, adc=True)
        fragment["nominal_sampling_rate_hz"] = None
        self.assertIs(prepare_fragment(fragment, self.adc).signal, fragment)
        self.assertIsNone(fragment["timebase"]["uniform_period_ticks"])

    def test_adc_policy_for_nominal_200_does_not_accept_nominal_250(self):
        fragment = synthetic_fragment(17, adc=True)
        fragment["nominal_sampling_rate_hz"] = 250
        with self.assertRaises(ValueError):
            prepare_fragment(fragment, self.adc)
        self.assertEqual(fragment["nominal_sampling_rate_hz"], 250)
        self.assertEqual(fragment["continuity"]["policy_ref"], "device_observed_200_v1")

    def test_nullable_calibration_reference_must_still_be_present(self):
        for adc, profile in ((False, self.mitbih), (True, self.adc)):
            fragment = synthetic_fragment(17, adc=adc)
            del fragment["channel"]["calibration_ref"]
            with self.subTest(adc=adc), self.assertRaises(ValueError):
                prepare_fragment(fragment, profile)

    def test_adc_cannot_enter_mitbih_predictor_and_reverse_is_rejected(self):
        for fragment, profile in ((synthetic_fragment(adc=True), self.mitbih),
                                  (synthetic_fragment(), self.adc)):
            with self.subTest(profile=profile["processing_id"]), self.assertRaises(ValueError):
                prepare_fragment(fragment, profile)

    def test_adc_cannot_claim_millivolts_or_confirmed_lead(self):
        for key, value in (("unit", "mV"), ("lead", "MLII"),
                           ("calibration_ref", "unvalidated/calibration")):
            fragment = synthetic_fragment(adc=True)
            fragment["channel"][key] = value
            with self.subTest(field=key), self.assertRaises(ValueError):
                prepare_fragment(fragment, self.adc)

    def test_view_changes_never_change_predictor_recipe_or_raw_signal(self):
        fragment = synthetic_fragment()
        prepared = prepare_fragment(fragment, self.mitbih)
        reference = prepared.model_preprocessing_ref
        raw = select_view(prepared, "raw", self.visual)
        processed = select_view(prepared, "processed", self.visual)
        raw_again = select_view(prepared, "raw", self.visual)
        self.assertTrue(raw.available)
        self.assertEqual(raw.representation, "raw")
        self.assertIs(raw.signal, fragment)
        self.assertIsNone(raw.viewer_processing_ref)
        self.assertFalse(processed.available)
        self.assertIsNone(processed.signal)
        self.assertIsNone(processed.representation)
        self.assertEqual(processed.viewer_mode, "processed")
        for selected in (raw, processed, raw_again):
            self.assertEqual(selected.model_preprocessing_ref, reference)
        self.assertEqual(prepared.model_preprocessing_ref, reference)
        self.assertIs(raw_again.signal, fragment)

    def test_unimplemented_visual_recipe_never_provides_adc_predictor(self):
        prepared = prepare_fragment(synthetic_fragment(adc=True), self.adc)
        processed = select_view(prepared, "processed", self.visual)
        self.assertFalse(processed.available)
        self.assertIsNone(processed.signal)
        self.assertIsNone(processed.model_preprocessing_ref)
        self.assertEqual(self.visual["status"], "investigation_pending")
        self.assertFalse(self.visual["implemented"])


if __name__ == "__main__":
    unittest.main()
