"""Fase B #103: tests sintéticos y fit simulado; ningún RF real ni RAW real."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))
import compare_duration as comparison


def resign(config):
    config["config_hash"] = comparison.digest_json({k: v for k, v in config.items() if k != "config_hash"})
    return config


def synthetic_population(config):
    """Solo metadata ficticia con los tamaños congelados y relojes independientes."""
    historical = json.loads((ROOT / "ml/data/manifests/rhythm_development_build_v1.json").read_text())
    manifest = {"records": copy.deepcopy(historical["records"]), "population": copy.deepcopy(historical["population"]),
                "coverage_summary": {"common_validation": {}}}
    assignment = {"selection": {"channel": "MLII", "fs_hz": 360, "labels": ["(N", "(AFIB"], "units": "mV"},
                  "assignment": {"seed": "42"}, "partitions": {**copy.deepcopy(historical["population"]),
                      "test": {"records": ["101"], "groups": ["mitdb_subject_101"]}}}
    records = {r["record_id"]: r for r in manifest["records"]}
    main = []
    def append(rid, split, duration, target, count):
        for i in range(count):
            start, end = i * duration * 360, (i + 1) * duration * 360
            main.append({"record_id": rid, "group_id": records[rid]["group_id"], "split": split,
                         "duration_s": duration, "start_sample": start, "end_sample": end,
                         "observed_end_sample": end, "clock_id": f"mitbih_original/1.0.0/{rid}/epoch_0",
                         "fs_hz": 360, "channel_name": "MLII", "units": "mV", "start_s": start / 360, "end_s": end / 360,
                         "source_ref": {"dataset_id": "mitbih_original", "version": "1.0.0", "record_id": rid},
                         "eligible": True, "complete": True, "technical_quality": {"status": "pass", "flags": []},
                         "exclusion_flags": [], "preparation_ref": None, "pure_label": "(N" if target == 0 else "(AFIB",
                         "target_class": target, "reference_purity": 1.0, "purpose": "benchmark_native",
                         "window_id": f"synthetic-{rid}-{duration}-{target}-{i}"})
    for duration, total in ((5, 8042), (10, 3883)):
        remaining = total
        for rid in assignment["partitions"]["train"]["records"]:
            if rid == "210":
                continue
            count = min(remaining, 650000 // (360 * duration))
            append(rid, "train", duration, 0, count)
            remaining -= count
        for rid, count in (("201", 230 if duration == 5 else 111),
                           ("210", 346 if duration == 5 else 169),
                           ("222", 8 if duration == 5 else 2)):
            append(rid, "train", duration, 1, count)
    for rid, five, ten in (("108", 360, 179), ("116", 360, 179), ("118", 360, 179),
                           ("209", 322, 161), ("212", 360, 179), ("233", 317, 142),
                           ("203", 274, 126), ("217", 29, 9)):
        target = int(rid in ("203", "217"))
        append(rid, "validation", 5, target, five)
        append(rid, "validation", 10, target, ten)
    lookup = {(w["record_id"], w["duration_s"], w["target_class"], w["end_sample"]): w for w in main}
    pairs = []
    for ten in main:
        if ten["split"] != "validation" or ten["duration_s"] != 10:
            continue
        five = lookup[ten["record_id"], 5, ten["target_class"], ten["end_sample"]]
        pairs.append({"record_id": ten["record_id"], "group_id": ten["group_id"], "split": "validation",
                      "end_sample": ten["end_sample"], "decision_time_s": ten["end_sample"] / 360,
                      "target_class": ten["target_class"], "start_sample_5s": five["start_sample"],
                      "start_sample_10s": ten["start_sample"], "window_id_5s": five["window_id"], "window_id_10s": ten["window_id"]})
    pairs.sort(key=lambda p: (p["record_id"], p["end_sample"]))
    groups = sorted({p["group_id"] for p in pairs})
    manifest["coverage_summary"]["common_validation"]["by_group_class"] = {
        g: {str(c): sum(p["group_id"] == g and p["target_class"] == c for p in pairs) for c in (0, 1)} for g in groups}
    selected = []
    for i in range(100):
        for g in groups:
            group = [p for p in pairs if p["group_id"] == g]
            if i < len(group) and len(selected) < 100:
                selected.append(group[i]["window_id_10s"])
    config["cost_policy"]["pair_ids"] = selected
    config["cost_policy"]["pair_ids_sha256"] = comparison.digest_json(selected)
    return main, pairs, manifest, assignment, config


class FakeEstimator:
    """Contrato mínimo de inferencia/serialización; no instancia ni ajusta un RF."""
    fit_calls = []

    def __init__(self, **parameters):
        self.parameters = parameters

    def fit(self, features, labels):
        type(self).fit_calls.append((features.shape, len(labels), self.parameters))
        return self

    def predict(self, features):
        return np.zeros(len(features), dtype=np.int64)


class DurationComparisonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((ROOT / "ml/configs/rhythm_v1/comparacion_duracion_v1.json").read_text())
        cls.population = synthetic_population(copy.deepcopy(cls.config))

    def setUp(self):
        # Cualquier uso accidental de sklearn.fit convierte la prueba en fallo.
        self.fit_patch = patch.object(comparison.RandomForestClassifier, "fit", side_effect=AssertionError("RF real prohibido en tests"))
        self.fit_patch.start()
        self.addCleanup(self.fit_patch.stop)

    def test_predeclared_config_and_exact_two_rf_configurations(self):
        comparison.validate_config(self.config)
        self.assertEqual(self.config["rf_protocol_ref"]["configurations"], comparison.CONFIGURATIONS)
        self.assertEqual(self.config["rf_protocol_ref"]["parameters"], comparison.RF_PARAMETERS)

    def test_rf_tuning_seed_extra_duration_and_test_are_rejected(self):
        for mutation in (lambda c: c["rf_protocol_ref"]["parameters"].update(random_state=43),
                         lambda c: c["rf_protocol_ref"]["parameters"].update(max_depth=4),
                         lambda c: c["rf_protocol_ref"]["configurations"].append({"candidate_id": "rf_g2_30s", "duration_s": 30}),
                         lambda c: c.update(analysis_splits=["train", "validation", "test"]),
                         lambda c: c.update(overlap=True),
                         lambda c: c.update(positive_class=0)):
            config = copy.deepcopy(self.config)
            mutation(config)
            with self.assertRaises(ValueError):
                comparison.validate_config(resign(config))

    def test_silent_change_without_hash_update_is_rejected(self):
        config = copy.deepcopy(self.config)
        config["experiment_id"] = "modified"
        with self.assertRaises(ValueError):
            comparison.validate_config(config)

    def test_population_native_support_common_pairs_and_independent_clocks(self):
        main, pairs, manifest, assignment, config = self.population
        result = comparison.validate_population(main, pairs, manifest, assignment, config)
        self.assertEqual([r["total"] for r in result["native"]], [8626, 2382, 4165, 1154])
        self.assertEqual(result["common_validation"]["by_class"], {"0": 1019, "1": 135})
        self.assertAlmostEqual(result["common_validation"]["afib_dominant_share_pct"], 93.33333333333333)
        self.assertEqual(result["afib_gate"][2]["eligible_by_group"]["mitdb_subject_222"], 2)

    def test_test_id_fails_before_any_signal_reader(self):
        main, pairs, manifest, assignment, config = self.population
        bad = [dict(main[0], record_id="101"), *main[1:]]
        with patch.object(np, "load", side_effect=AssertionError("No signal reader")) as reader:
            with self.assertRaises(ValueError):
                comparison.validate_population(bad, pairs, manifest, assignment, config)
            reader.assert_not_called()

    def test_quality_or_purity_or_30s_cannot_enter_native_training(self):
        main, pairs, manifest, assignment, config = self.population
        for field, value in (("eligible", False), ("reference_purity", 0.999), ("duration_s", 30), ("preparation_ref", "retroactive")):
            bad = [dict(main[0], **{field: value}), *main[1:]]
            with self.subTest(field=field), self.assertRaises(ValueError):
                comparison.validate_population(bad, pairs, manifest, assignment, config)

    def test_common_population_changes_order_label_and_last_five_view_rejected(self):
        main, pairs, manifest, assignment, config = self.population
        variants = [list(reversed(pairs)), pairs[:-1], [dict(pairs[0], target_class=1), *pairs[1:]],
                    [dict(pairs[0], start_sample_5s=0), *pairs[1:]]]
        for bad in variants:
            with self.assertRaises(ValueError):
                comparison.validate_population(main, bad, manifest, assignment, config)

    def test_latency_subset_inclusion_does_not_depend_on_predictions(self):
        main, pairs, manifest, assignment, config = self.population
        wrong = copy.deepcopy(config)
        wrong["cost_policy"]["pair_ids"] = list(reversed(wrong["cost_policy"]["pair_ids"]))
        wrong["cost_policy"]["pair_ids_sha256"] = comparison.digest_json(wrong["cost_policy"]["pair_ids"])
        with self.assertRaises(ValueError):
            comparison.validate_population(main, pairs, manifest, assignment, wrong)

    def test_path_traversal_absolute_and_symlinks_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "safe.json").write_text("{}")
            (root / "linked.json").symlink_to(root / "safe.json")
            for path in ("../safe.json", "/tmp/safe.json", "linked.json", "a\\b"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    comparison.checked_path(root, path)

    def test_data_guard_blocks_raw_real_foreign_processed_and_A_writes(self):
        script = '''
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import compare_duration as c
root=Path(sys.argv[2]); bundle=root/'ml/data/processed/A'; features=root/'ml/data/processed/B'
for directory in [bundle, features, root/'ml/data/raw', root/'ml/data/real', root/'ml/data/processed/foreign']:
    directory.mkdir(parents=True)
for path in [bundle/'authorized.json', root/'ml/data/raw/100.dat', root/'ml/data/real/source.csv', root/'ml/data/processed/foreign/x.npy']:
    path.write_text('synthetic')
(bundle/'linked.json').symlink_to(bundle/'authorized.json')
c.install_data_guard(root,bundle,{'authorized.json','linked.json'},features)
assert (bundle/'authorized.json').read_text()=='synthetic'
for path,mode in [(root/'ml/data/raw/100.dat','r'),(root/'ml/data/real/source.csv','r'),(root/'ml/data/processed/foreign/x.npy','r'),(bundle/'authorized.json','w'),(bundle/'linked.json','r')]:
    try: path.open(mode)
    except PermissionError: pass
    else: raise AssertionError('Apertura no bloqueada')
(features/'synthetic.npy').write_text('output allowed')
'''
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-B", "-c", script, str(ROOT / "ml/src/rhythm"), directory], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_fragment_preserves_source_clock_and_nonfinite_fails_before_G2(self):
        window = self.population[0][0]
        values = np.linspace(-1, 1, window["end_sample"] - window["start_sample"])
        fragment = comparison.fragment_for_window(window, values)
        self.assertIs(fragment["samples"]["values"], values)
        self.assertEqual(fragment["samples"]["source_indices"][0], window["start_sample"])
        self.assertEqual(fragment["samples"]["time_ticks"][-1], window["end_sample"] - 1)
        values[0] = np.nan
        with self.assertRaises(ValueError):
            comparison.fragment_for_window(window, values)

    def test_real_preparation_and_G2_are_called_in_fixed_order_without_labels(self):
        from signal_preparation import load_profiles
        from g2_features import load_schema, extract_g2
        profile = load_profiles()["profiles"]["mitbih_predictor"]
        schema = load_schema()
        window = self.population[0][0]
        values = np.linspace(-1, 1, 1800)
        fragment = comparison.fragment_for_window(window, values)
        before = values.copy()
        actual = comparison.prepared_features(fragment, profile, schema)
        np.testing.assert_array_equal(actual, extract_g2(values, schema))
        np.testing.assert_array_equal(values, before)
        self.assertNotIn("target_class", fragment)

    def test_metrics_positive_AFIB_confusion_specificity_and_absent_group_class(self):
        pairs = [{"group_id": "N"}, {"group_id": "N"}, {"group_id": "AFIB"}, {"group_id": "AFIB"}]
        result = comparison.calculate_metrics([0, 0, 1, 1], [0, 1, 1, 1], pairs)
        self.assertEqual(result["confusion_matrix"], [[1, 1], [0, 2]])
        self.assertEqual(result["confusion_matrix_normalized_true"], [[0.5, 0.5], [0.0, 1.0]])
        self.assertEqual(result["specificity_N"], result["recall_N"])
        self.assertEqual(result["sensitivity_AFIB"], 1.0)
        self.assertIsNone(result["by_group"]["N"]["recall_AFIB"])
        self.assertIsNone(result["by_group"]["AFIB"]["specificity_N"])
        self.assertIsNone(result["by_group"]["AFIB"]["balanced_accuracy"])

    def test_global_monoclass_cannot_select_duration(self):
        with self.assertRaises(ValueError):
            comparison.calculate_metrics([0, 0], [0, 1], [{"group_id": "N"}] * 2)

    def candidates(self, macro=(0.8, 0.8), ba=(0.8, 0.8), latency=(2.0, 2.0), size=(100, 100)):
        return [{**candidate, "metrics": {"macro_f1": macro[i], "balanced_accuracy": ba[i]},
                 "costs": {"median_full_latency": latency[i], "serialized_model_size": size[i]}}
                for i, candidate in enumerate(comparison.CONFIGURATIONS)]

    def test_selection_macro_above_tolerance_dominates_all_costs(self):
        decision = comparison.select_duration(self.candidates(macro=(0.8, 0.806), ba=(0.99, 0.5), latency=(1, 999)), self.config["selection_rule"])
        self.assertEqual((decision["duration_s"], decision["criterion"]), (10, "macro_f1"))

    def test_selection_tolerance_inclusive_then_BA_then_latency_size_ID(self):
        rule = self.config["selection_rule"]
        maximum = 0.8
        decision = comparison.select_duration(self.candidates(macro=(maximum - 0.005, maximum), ba=(0.8, 0.806)), rule)
        self.assertEqual(decision["criterion"], "balanced_accuracy")
        decision = comparison.select_duration(self.candidates(ba=(maximum - 0.005, maximum), latency=(1, 2)), rule)
        self.assertEqual((decision["duration_s"], decision["criterion"]), (5, "median_full_latency"))
        self.assertEqual(comparison.select_duration(self.candidates(size=(100, 90)), rule)["criterion"], "serialized_model_size")
        self.assertEqual(comparison.select_duration(self.candidates(), rule)["candidate_id"], "rf_g2_10s")

    def test_selection_rejects_nonfinite_duplicate_or_mismatched_candidate(self):
        variants = [self.candidates(macro=(np.nan, 0.8)), self.candidates(latency=(1, np.inf))]
        variants.append([self.candidates()[0], self.candidates()[0]])
        variants.append([dict(self.candidates()[0], duration_s=10), self.candidates()[1]])
        for candidates in variants:
            with self.assertRaises(ValueError):
                comparison.select_duration(candidates, self.config["selection_rule"])

    def test_ledger_two_mock_fits_third_and_repeat_are_blocked_durably(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fit_ledger.json"
            ledger = comparison.FitLedger(path, "freeze")
            model = Mock()
            def fit(features, labels):
                snapshot = json.loads(path.read_text())
                self.assertEqual(snapshot["attempts"][-1]["status"], "fit_started")
            model.fit.side_effect = fit
            for candidate in comparison.CONFIGURATIONS:
                ledger.fit(model, candidate, np.zeros((4, 6)), [0, 0, 1, 1])
            self.assertEqual(model.fit.call_count, 2)
            self.assertEqual(ledger.data["scientific_fits_completed"], 2)
            self.assertIn("training_wall_seconds", ledger.data["attempts"][0])
            with self.assertRaises(RuntimeError):
                ledger.fit(model, comparison.CONFIGURATIONS[0], [], [])
            with self.assertRaises(RuntimeError):
                comparison.FitLedger(path, "freeze")
            self.assertEqual(model.fit.call_count, 2)

    def test_failed_mock_attempt_is_not_a_scientific_fit_and_no_auto_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = comparison.FitLedger(Path(directory) / "fit_ledger.json", "freeze")
            model = Mock()
            model.fit.side_effect = ValueError("synthetic technical failure")
            with self.assertRaises(ValueError):
                ledger.fit(model, comparison.CONFIGURATIONS[0], [], [])
            self.assertEqual(ledger.data["fit_attempts_started"], 1)
            self.assertEqual(ledger.data["scientific_fits_completed"], 0)
            self.assertEqual(ledger.data["attempts"][0]["status"], "technical_failure")
            with self.assertRaises(RuntimeError):
                comparison.FitLedger(ledger.path, "freeze")

    def test_timeout_mock_attempt_uses_frozen_guard_and_records_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            ledger = comparison.FitLedger(Path(directory) / "fit_ledger.json", "freeze")
            model = Mock()
            model.fit.side_effect = TimeoutError("synthetic deadline")
            with patch.object(comparison, "fit_wall_guard", wraps=comparison.fit_wall_guard) as guard:
                with self.assertRaises(TimeoutError):
                    ledger.fit(model, comparison.CONFIGURATIONS[0], [], [], maximum_seconds=7200)
                guard.assert_called_once_with(7200)
            self.assertEqual(ledger.data["attempts"][0]["exception_type"], "TimeoutError")

    def test_json_hash_and_persistence_ignore_mapping_order(self):
        self.assertEqual(comparison.digest_json({"b": 2, "a": 1}), comparison.digest_json({"a": 1, "b": 2}))
        with tempfile.TemporaryDirectory() as directory:
            first, second = Path(directory) / "first.json", Path(directory) / "second.json"
            comparison.write_json(first, {"b": 2, "a": 1})
            comparison.write_json(second, {"a": 1, "b": 2})
            self.assertEqual(first.read_bytes(), second.read_bytes())
            self.assertFalse(first.with_name(first.name + ".tmp").exists())

    def test_full_latency_batch_one_same_100_pairs_and_complete_deployment_size(self):
        main, pairs, manifest, assignment, config = self.population
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            overhead = {"g2.json": b"g" * 10, "preparation.json": b"p" * 15,
                        "g2.py": b"g" * 20, "preparation.py": b"p" * 25}
            for name, content in overhead.items():
                (root / name).write_bytes(content)
            model_path = root / "model.joblib"
            model_path.write_bytes(b"model")
            config = copy.deepcopy(config)
            config["g2_config_ref"]["path"] = "g2.json"
            config["preparation_config_ref"]["path"] = "preparation.json"
            values = np.linspace(-1, 1, 650000)
            state = {"root": root, "config": config, "pairs": pairs, "lookup": {w["window_id"]: w for w in main},
                     "signals": {p["record_id"]: values for p in pairs}, "schema": {"implementation": {"path": "g2.py"}},
                     "profile": {"implementation": {"path": "preparation.py"}}}
            for duration in (5, 10):
                model = Mock()
                model.predict.return_value = [0]
                calls = [0]
                def extraction(fragment, profile, schema):
                    self.assertEqual(len(fragment["samples"]["values"]), duration * 360)
                    if calls[0] >= 10:
                        self.assertEqual(clock.call_count % 2, 1)
                    calls[0] += 1
                    return np.zeros(6)
                with patch.object(comparison.time, "perf_counter", side_effect=[v for _ in range(100) for v in (0.0, 0.001)]) as clock, \
                        patch.object(comparison, "prepared_features", side_effect=extraction) as extractor:
                    costs, rows = comparison.measure_cost(model, duration, state, model_path)
                self.assertEqual(model.predict.call_count, 110)
                self.assertEqual(extractor.call_count, 110)
                self.assertEqual([r["pair_window_id_10s"] for r in rows], config["cost_policy"]["pair_ids"])
                self.assertEqual(costs["median_full_latency"], 1.0)
                self.assertEqual(costs["serialized_model_size"], 75)
                self.assertTrue(all(call.args[0].shape == (1, 6) for call in model.predict.call_args_list))

    def test_execute_persists_two_mock_models_metrics_hashes_and_rejects_repeat(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = copy.deepcopy(self.config)
            for name in ("implementation.py", "g2.json", "g2.py", "preparation.py"):
                (root / name).write_text("synthetic identified artifact")
            reference = lambda name: {"path": name, "sha256": comparison.sha256_file(root / name)}
            config["implementation"] = reference("implementation.py")
            config["g2_config_ref"] = reference("g2.json")
            config["protected_sources"] = {}
            resign(config)
            config_path = root / "config.json"
            comparison.write_json(config_path, config)
            paths = {"report_dir": root / "reports", "models_dir": root / "models", "features_dir": root / "features",
                     "versioned_manifest": root / "manifest.json"}
            for key in ("report_dir", "models_dir", "features_dir"):
                paths[key].mkdir()
            frozen = {"stable_identity_sha256": "synthetic_freeze", "stable": {"config_file_sha256": comparison.sha256_file(config_path),
                       "environment": {"mocked_fit_only": True}, "population": {"common_validation": {"pairs": 4}}}}
            comparison.write_json(paths["report_dir"] / "frozen_preflight.json", frozen)
            pairs = [{"record_id": "108" if i < 2 else "203", "group_id": "N" if i < 2 else "AFIB",
                      "end_sample": 3600 * (i + 1), "target_class": int(i >= 2),
                      "window_id_5s": f"five{i}", "window_id_10s": f"ten{i}"} for i in range(4)]
            matrices = {str(d): {"train": {"X": np.zeros((n, 6)), "y": np.asarray([0, 1] * (n // 2))},
                                "common_validation": {"X": np.zeros((4, 6)), "y": np.asarray([0, 0, 1, 1])}}
                        for d, n in ((5, 8), (10, 4))}
            state = {"root": root, "config_path": config_path, "config": config, "paths": paths, "freeze": frozen,
                     "profile": {"implementation": reference("preparation.py")}, "schema": {"implementation": reference("g2.py")},
                     "pairs": pairs, "matrices": matrices, "feature_refs": {}, "opened": []}
            def costs(model, duration, state, path):
                return ({"median_full_latency": 1.0, "serialized_model_size": path.stat().st_size},
                        [{"duration_s": duration, "latency_ms": 1.0}])
            FakeEstimator.fit_calls = []
            with patch.object(comparison, "measure_cost", side_effect=costs):
                report = comparison.execute(state, estimator_factory=FakeEstimator)
                with self.assertRaises(RuntimeError):
                    comparison.execute(state, estimator_factory=FakeEstimator)
            self.assertEqual([call[0] for call in FakeEstimator.fit_calls], [(8, 6), (4, 6)])
            self.assertEqual(report["budget"]["duration_fits_consumed"], 2)
            self.assertTrue(report["durations"]["5"]["model_reload_predictions_equal"])
            self.assertEqual((paths["report_dir"] / "comparison_result.json").read_bytes(), paths["versioned_manifest"].read_bytes())
            self.assertEqual(report["scientific_identity_sha256"], comparison.digest_json({k: v for k, v in report.items() if k != "scientific_identity_sha256"}))
            for relative, expected in report["artifacts"].items():
                self.assertEqual(comparison.sha256_file(root / relative), expected)
            self.assertEqual(report["safeguards"]["raw_files_opened"], [])


if __name__ == "__main__":
    unittest.main()
