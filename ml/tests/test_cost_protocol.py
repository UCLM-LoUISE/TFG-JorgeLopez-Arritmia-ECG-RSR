"""#120: costes con metadata inventada y reloj falso; cero benchmarks reales."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))
from rhythm import cost_protocol as cost


def fixture_population():
    return [{"window_id": f"fixture-{i}", "group_id": group, "split": "validation"}
            for i, group in enumerate(("gB", "gA", "gB", "gA", "gA", "gC"))]


def resign(policy):
    content = {k: v for k, v in policy.items() if k != "policy_sha256"}
    policy["policy_sha256"] = hashlib.sha256(json.dumps(
        content, ensure_ascii=False, sort_keys=True, allow_nan=False,
        separators=(",", ":")).encode()).hexdigest()
    return policy


class CostProtocolTest(unittest.TestCase):
    def setUp(self):
        self.population = fixture_population()
        self.policy = cost.make_cost_policy(self.population, "a" * 64)

    def test_deterministic_round_robin_retains_original_group_order(self):
        self.assertEqual(self.policy["selected_window_ids"],
                         ["fixture-1", "fixture-0", "fixture-5", "fixture-3", "fixture-2", "fixture-4"])
        self.assertEqual(self.policy["warmups"], 10)
        self.assertEqual(self.policy["batch_size"], 1)
        self.assertEqual(self.policy["warmup_window_ids"], self.policy["selected_window_ids"]
                         + self.policy["selected_window_ids"][:4])
        self.assertTrue(cost.validate_cost_policy(self.policy, self.population))
        self.assertEqual(cost.make_cost_policy(self.population, "a" * 64), self.policy)

    def test_selection_does_not_use_predictions_labels_or_accuracy(self):
        changed = [dict(row, target_class=i % 2, prediction=1, correct=False)
                   for i, row in enumerate(self.population)]
        self.assertEqual(cost.make_cost_policy(changed, "a" * 64), self.policy)

    def test_cap_100_and_small_population(self):
        rows = [{"window_id": f"w{i}", "group_id": str(i % 7), "split": "train"} for i in range(150)]
        policy = cost.make_cost_policy(rows, "b" * 64)
        self.assertEqual(policy["sample_size"], 100)
        self.assertEqual(policy["warmup_window_ids"], policy["selected_window_ids"][:10])
        self.assertEqual(self.policy["sample_size"], 6)
        for maximum in (0, 101, True, 3.5):
            with self.subTest(maximum=maximum), self.assertRaises(ValueError):
                cost.make_cost_policy(rows, "b" * 64, maximum_windows=maximum)

    def test_empty_duplicate_missing_and_reserved_population_rejected(self):
        for rows in ([], self.population + [self.population[0]],
                     [dict(self.population[0], group_id=None)],
                     [dict(self.population[0], split="test")],
                     [dict(self.population[0], split="train"), self.population[1]]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                cost.make_cost_policy(rows, "a" * 64)
        with self.assertRaises(ValueError):
            cost.make_cost_policy(self.population, "unknown")

    def test_change_in_full_population_order_rejected(self):
        with self.assertRaisesRegex(ValueError, "diverge"):
            cost.validate_cost_policy(self.policy, list(reversed(self.population)))

    def test_policy_tampering_or_rehashed_recipe_change_rejected(self):
        bad = deepcopy(self.policy)
        bad["batch_size"] = 5
        with self.assertRaises(ValueError):
            cost.validate_cost_policy(bad)
        for field, value in (("warmups", 0), ("batch_size", 2), ("clock", "time.time"),
                             ("population_split", "test"), ("stage_totals_additive", True)):
            bad = deepcopy(self.policy)
            bad[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                cost.validate_cost_policy(resign(bad))

    def test_historical_103_ids_reused_not_regenerated(self):
        # Solo config versionada, sin señales, etiquetas o predicciones históricas.
        historical = json.loads((ROOT / "ml/configs/rhythm_v1/comparacion_duracion_v1.json").read_text())["cost_policy"]
        rows = [{"window_id_10s": identifier, "group_id": "fixture-group", "split": "validation"}
                for identifier in historical["pair_ids"]]
        policy = cost.make_cost_policy(rows, "a" * 64, historical_policy=historical)
        self.assertEqual(policy["selected_window_ids"], historical["pair_ids"])
        self.assertEqual(policy["selected_window_ids_sha256"], historical["pair_ids_sha256"])
        self.assertTrue(policy["historical_policy_reused"])
        changed = deepcopy(historical)
        changed["pair_ids"] = list(reversed(changed["pair_ids"]))
        with self.assertRaisesRegex(ValueError, "histórica"):
            cost.make_cost_policy(rows, "a" * 64, historical_policy=changed)

    def test_template_contains_every_stage_resource_environment_and_missing_status(self):
        record = cost.make_cost_record(self.policy)
        self.assertTrue(cost.validate_cost_record(record, self.policy))
        self.assertEqual(set(record["timings"]), set(cost.TIME_FIELDS))
        self.assertEqual(set(record["resources"]), set(cost.RESOURCE_FIELDS))
        self.assertEqual(set(record["environment"]), set(cost.ENVIRONMENT_FIELDS))
        for item in [*record["timings"].values(), *record["resources"].values()]:
            self.assertEqual(item["status"], "NOT_MEASURED")
            self.assertIsNone(item["value"])
            self.assertIsNone(item["source"])
        self.assertEqual(record["latency_batch1"]["samples_seconds"], [])
        self.assertEqual(record["artifact_manifest_status"], "NOT_MEASURED")
        self.assertEqual(record["artifacts"], [])
        self.assertEqual(record["artifact_entry_template"]["format"], "NOT_MEASURED")

    def test_measured_zero_is_explicit_and_not_invented_missing(self):
        value = cost.measurement(0.0, unit="seconds", source="fixture_clock")
        self.assertEqual(value["status"], "MEASURED")
        self.assertEqual(value["value"], 0.0)
        record = cost.make_cost_record(self.policy)
        record["timings"]["fit_wall_seconds"] = value
        with self.assertRaisesRegex(ValueError, "plantilla"):
            cost.validate_cost_record(record, self.policy)
        record["status"] = "PARTIALLY_MEASURED"
        self.assertTrue(cost.validate_cost_record(record, self.policy))

    def test_invalid_nonfinite_negative_boolean_units_and_source_rejected(self):
        for value in (float("nan"), float("inf"), -1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                cost.measurement(value, unit="seconds", source="fixture")
        with self.assertRaises(ValueError):
            cost.measurement(4, unit="seconds")
        with self.assertRaises(ValueError):
            cost.measurement(4.5, unit="bytes", source="fixture")
        record = cost.make_cost_record(self.policy)
        record["timings"]["fit_wall_seconds"]["unit"] = "ms"
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)
        record = cost.make_cost_record(self.policy)
        record["resources"]["cuda_peak_reserved_bytes"]["value"] = 0
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)

    def test_fake_monotonic_clock_no_actual_measurement(self):
        readings = iter([100.0, 100.125])
        fake_clock = lambda: next(readings)
        self.assertEqual(cost.elapsed_seconds(fake_clock(), fake_clock()), .125)
        for start, end in ((5, 4), (float("nan"), 1), (0, float("inf")), (True, 1)):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                cost.elapsed_seconds(start, end)

    def measured_fixture(self):
        record = cost.make_cost_record(self.policy)
        record["status"] = "PARTIALLY_MEASURED"
        latency = record["latency_batch1"]
        latency["status"] = "MEASURED"
        latency["warmups_completed"] = cost.measurement(10, unit="count", source="fixture_counter")
        latency["samples_seconds"] = [0.001 * i for i in range(6)]
        latency["median_seconds"] = cost.measurement(.0025, unit="seconds", source="fixture_rows")
        latency["p95_seconds"] = cost.measurement(.00475, unit="seconds", source="fixture_rows")
        return record

    def legacy_complete_fixture(self):
        """Costes ficticios que el validador original consideraba completos."""
        record = self.measured_fixture()
        record["status"] = "MEASURED"
        for field in ("fit_wall_seconds", "preparation_wall_seconds",
                      "model_wall_seconds", "full_inference_wall_seconds"):
            record["timings"][field] = cost.measurement(.01, unit="seconds", source="fixture_clock")
        for field, value in (("process_peak_RSS_bytes", 1000),
                             ("model_only_size_bytes", 100),
                             ("deployment_artifacts_size_bytes", 100)):
            record["resources"][field] = cost.measurement(value, unit="bytes", source="fixture_counter")
        record["artifact_manifest_status"] = "MEASURED"
        record["artifacts"] = [{
            "path": "models/fixture.joblib", "sha256": "b" * 64,
            "format": "joblib", "role": "model",
            "size_bytes": cost.measurement(100, unit="bytes", source="fixture_inventory"),
        }]
        outcomes = record["prediction_outcomes"]
        outcomes["status"] = "RECORDED"
        for row in outcomes["rows"]:
            row["prediction_status"] = "PREDICTION_AVAILABLE"
        outcomes["counts"] = {"PREDICTION_AVAILABLE": 6, "UNAVAILABLE": 0,
                              "FAILURE": 0, "NOT_MEASURED": 0}
        return record

    def fixture_environment(self):
        return {"hardware_id": "fixture-host", "cpu_model": "fixture CPU",
                "logical_cpus": 4, "ram_bytes": 8000, "gpu_model": "fixture GPU",
                "gpu_count": 1, "cuda_available": True, "cuda_runtime_version": "fixture-12",
                "cuda_driver_version": "fixture-driver", "python_version": "fixture-3",
                "libraries": {"fixture_library": "1.0"}, "threads": 2,
                "training_batch_size": 4, "seed": 42,
                "determinism": {"policy_ref": "fixture-policy"}}

    def test_h5_measured_rejects_placeholder_environment(self):
        with self.assertRaises(ValueError):
            cost.validate_cost_record(self.legacy_complete_fixture(), self.policy)

    def test_h5_measured_rejects_missing_parameter_applicability(self):
        record = self.legacy_complete_fixture()
        record["environment"] = self.fixture_environment()
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)

    def test_h5_cuda_used_rejects_missing_cuda_memory(self):
        record = self.legacy_complete_fixture()
        record["environment"] = self.fixture_environment()
        record["parameters"] = {
            "trainable": cost.measurement(8, unit="count", source="fixture_topology"),
            "total": cost.measurement(10, unit="count", source="fixture_topology"),
        }
        record["execution_context"] = {"method_id": "fixture_network", "backend": "fixture_backend",
                                       "device_type": "cuda", "uses_g1": False, "uses_g2": False,
                                       "uses_host_device_transfer": True,
                                       "parameter_count_policy": "COUNTED"}
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)

    def test_h5b_alias_paths_cannot_double_artifact_size(self):
        record = self.legacy_complete_fixture()
        record["status"] = "PARTIALLY_MEASURED"
        alias = deepcopy(record["artifacts"][0])
        alias["path"] = "models/./fixture.joblib"
        record["artifacts"].append(alias)
        for field in ("model_only_size_bytes", "deployment_artifacts_size_bytes"):
            record["resources"][field]["value"] = 200
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)

    def complete_cpu_fixture(self):
        """Fixture completo de CPU sobre un host que también ofrece CUDA."""
        record = self.legacy_complete_fixture()
        record["environment"] = self.fixture_environment()
        record["environment"]["training_batch_size"] = cost.not_applicable(
            "fixture classical estimator does not use minibatches")
        record["execution_context"] = {
            "method_id": "fixture_classical", "backend": "fixture_cpu_backend",
            "device_type": "cpu", "uses_g1": False, "uses_g2": True,
            "uses_host_device_transfer": False, "parameter_count_policy": "NOT_APPLICABLE",
        }
        for key in ("g1_extraction_wall_seconds", "transfer_wall_seconds"):
            record["timings"][key] = cost.not_applicable("fixture stage not used", unit="seconds")
        record["timings"]["g2_extraction_wall_seconds"] = cost.measurement(
            .005, unit="seconds", source="fixture_extraction_clock")
        for key in ("cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes"):
            record["resources"][key] = cost.not_applicable("fixture execution uses CPU", unit="bytes")
        for key in ("trainable", "total"):
            record["parameters"][key] = cost.not_applicable(
                "fixture nonparametric estimator has no comparable neural parameter count", unit="count")
        return record

    def complete_cuda_fixture(self):
        record = self.complete_cpu_fixture()
        record["environment"]["training_batch_size"] = 4
        record["execution_context"].update(
            method_id="fixture_network", backend="fixture_cuda_backend", device_type="cuda",
            uses_g2=False, uses_host_device_transfer=True, parameter_count_policy="COUNTED")
        record["timings"]["g2_extraction_wall_seconds"] = cost.not_applicable(
            "fixture consumes prepared input without G2", unit="seconds")
        record["timings"]["transfer_wall_seconds"] = cost.measurement(
            .001, unit="seconds", source="fixture_synchronized_transfer")
        for key in ("cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes"):
            record["resources"][key] = cost.measurement(2048, unit="bytes", source="fixture_CUDA_peak")
        record["parameters"] = {
            "trainable": cost.measurement(8, unit="count", source="fixture_topology"),
            "total": cost.measurement(10, unit="count", source="fixture_topology"),
        }
        return record

    def test_complete_cpu_cost_cuda_available_does_not_imply_cuda_used(self):
        record = self.complete_cpu_fixture()
        self.assertTrue(record["environment"]["cuda_available"])
        self.assertEqual(record["execution_context"]["device_type"], "cpu")
        self.assertTrue(cost.validate_cost_record(record, self.policy))
        restored = json.loads(json.dumps(record, allow_nan=False))
        self.assertTrue(cost.validate_cost_record(restored, self.policy))
        for key in ("cuda_peak_allocated_bytes", "cuda_peak_reserved_bytes"):
            self.assertIsNone(record["resources"][key]["value"])
            self.assertEqual(record["resources"][key]["status"], "NOT_APPLICABLE")

    def test_complete_cpu_host_without_gpu_uses_explicit_metadata_reason(self):
        record = self.complete_cpu_fixture()
        record["environment"].update(cuda_available=False, gpu_count=0)
        for key in ("gpu_model", "cuda_runtime_version", "cuda_driver_version"):
            record["environment"][key] = cost.not_applicable("fixture host has no CUDA device")
        self.assertTrue(cost.validate_cost_record(record, self.policy))

    def test_complete_cuda_cost_requires_memory_parameters_and_transfer(self):
        self.assertTrue(cost.validate_cost_record(self.complete_cuda_fixture(), self.policy))
        for section, key, unit in (("resources", "cuda_peak_allocated_bytes", "bytes"),
                                   ("resources", "cuda_peak_reserved_bytes", "bytes"),
                                   ("parameters", "trainable", "count"),
                                   ("parameters", "total", "count"),
                                   ("timings", "transfer_wall_seconds", "seconds")):
            record = self.complete_cuda_fixture()
            record[section][key] = cost.measurement(unit=unit)
            with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)
            record["status"] = "PARTIALLY_MEASURED"
            self.assertTrue(cost.validate_cost_record(record, self.policy))

    def test_measured_requires_all_common_environment_fields_and_context(self):
        for key in cost.ENVIRONMENT_FIELDS:
            record = self.complete_cpu_fixture()
            record["environment"][key] = "NOT_MEASURED"
            with self.subTest(environment=key), self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)
        for key in cost.EXECUTION_CONTEXT_FIELDS:
            record = self.complete_cpu_fixture()
            record["execution_context"][key] = "NOT_MEASURED"
            with self.subTest(context=key), self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)

    def test_measured_nested_environment_placeholders_are_not_complete_metadata(self):
        for key, value in (("libraries", {"fixture_library": "NOT_MEASURED"}),
                           ("libraries", {"fixture_library": " "}),
                           ("determinism", {"policy_ref": "NOT_MEASURED"}),
                           ("determinism", {"policy_ref": " "}),
                           ("hardware_id", " ")):
            record = self.complete_cpu_fixture()
            record["environment"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)

    def test_applicable_stage_missing_is_partial_not_measured_or_not_applicable(self):
        record = self.complete_cpu_fixture()
        record["timings"]["g2_extraction_wall_seconds"] = cost.measurement(unit="seconds")
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)
        record["status"] = "PARTIALLY_MEASURED"
        self.assertTrue(cost.validate_cost_record(record, self.policy))
        record["timings"]["g2_extraction_wall_seconds"] = cost.not_applicable(
            "fixture pretends to skip applicable extraction", unit="seconds")
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)

    def test_not_applicable_requires_reason_and_cannot_hide_common_metadata(self):
        for reason in (None, "", " ", 5):
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                cost.not_applicable(reason, unit="bytes")
        record = self.complete_cpu_fixture()
        record["environment"]["cpu_model"] = cost.not_applicable("fixture excuse")
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)
        record = self.complete_cpu_fixture()
        record["resources"]["cuda_peak_reserved_bytes"]["reason"] = ""
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)

    def test_device_and_parameter_policy_cannot_be_inconsistent(self):
        for mutate in (
                lambda r: r["environment"].update(cuda_available=False),
                lambda r: r["environment"].update(gpu_count=0),
                lambda r: r["environment"].update(gpu_model=cost.not_applicable("fixture GPU absent")),
                lambda r: r["execution_context"].update(parameter_count_policy="NOT_APPLICABLE"),
                lambda r: r["execution_context"].update(uses_g2=True),
                lambda r: r["execution_context"].update(device_type="invented_device")):
            record = self.complete_cuda_fixture()
            mutate(record)
            with self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)

    def test_canonical_artifact_paths_no_files_opened_and_hash_deduplication_forbidden(self):
        for alias in ("models/./fixture.joblib", "./models/fixture.joblib",
                      "models//fixture.joblib", "models/fixture.joblib/", "."):
            record = self.complete_cpu_fixture()
            record["artifacts"][0]["path"] = alias
            with self.subTest(path=alias), patch("builtins.open", side_effect=AssertionError("no file IO")), \
                    self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)
        record = self.complete_cpu_fixture()
        duplicate_content = deepcopy(record["artifacts"][0])
        duplicate_content["path"] = "models/distinct_fixture.joblib"
        record["artifacts"].append(duplicate_content)
        for key in ("model_only_size_bytes", "deployment_artifacts_size_bytes"):
            record["resources"][key]["value"] = 200
        with patch("builtins.open", side_effect=AssertionError("no file IO")):
            self.assertTrue(cost.validate_cost_record(record, self.policy))

    def test_supplied_latency_rows_quantiles_and_warmups_validated_without_predictor(self):
        self.assertTrue(cost.validate_cost_record(self.measured_fixture(), self.policy))
        for mutate in (lambda r: r["latency_batch1"]["window_ids"].reverse(),
                       lambda r: r["latency_batch1"]["samples_seconds"].pop(),
                       lambda r: r["latency_batch1"]["warmups_completed"].update(value=9),
                       lambda r: r["latency_batch1"]["median_seconds"].update(value=.003)):
            record = self.measured_fixture()
            mutate(record)
            with self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)

    def test_record_serialization_identity_and_environment_copy(self):
        env = {"cpu_model": "fixture CPU", "threads": 4, "seed": 42,
               "libraries": {"fixture_library": "1.0.0"}}
        record = cost.make_cost_record(self.policy, environment=env)
        env["libraries"]["fixture_library"] = "changed"
        self.assertEqual(record["environment"]["libraries"]["fixture_library"], "1.0.0")
        restored = json.loads(json.dumps(record, allow_nan=False))
        self.assertTrue(cost.validate_cost_record(restored, self.policy))
        restored["population_identity"] = "b" * 64
        with self.assertRaises(ValueError):
            cost.validate_cost_record(restored, self.policy)

    def test_missing_stage_resource_or_environment_fails(self):
        for key, field in (("timings", "g1_extraction_wall_seconds"),
                           ("resources", "process_peak_RSS_bytes"),
                           ("environment", "cuda_runtime_version")):
            record = cost.make_cost_record(self.policy)
            record[key].pop(field)
            with self.subTest(key=key), self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)
        with self.assertRaises(ValueError):
            cost.make_cost_record(self.policy, environment={"unknown": 42})

    def test_artifact_formats_sizes_provenance_and_deduplicated_total(self):
        record = cost.make_cost_record(self.policy)
        record["status"] = "PARTIALLY_MEASURED"
        record["artifact_manifest_status"] = "MEASURED"
        record["artifacts"] = [
            {"path": "models/fixture_model.joblib", "sha256": "b" * 64, "format": "joblib", "role": "model",
             "size_bytes": cost.measurement(100, unit="bytes", source="fixture_stat")},
            {"path": "configs/fixture_recipe.json", "sha256": "c" * 64, "format": "json", "role": "recipe",
             "size_bytes": cost.measurement(20, unit="bytes", source="fixture_stat")},
        ]
        record["resources"]["model_only_size_bytes"] = cost.measurement(100, unit="bytes", source="fixture_inventory")
        record["resources"]["deployment_artifacts_size_bytes"] = cost.measurement(120, unit="bytes", source="fixture_inventory")
        self.assertTrue(cost.validate_cost_record(record, self.policy))
        for mutate in (
                lambda r: r["artifacts"].append(deepcopy(r["artifacts"][0])),
                lambda r: r["artifacts"][0].update(path="/tmp/fixture-model.joblib"),
                lambda r: r["artifacts"][0].update(path="../model.joblib"),
                lambda r: r["artifacts"][0].pop("format"),
                lambda r: r["artifacts"][0]["size_bytes"].update(source=None),
                lambda r: r["resources"]["deployment_artifacts_size_bytes"].update(value=121)):
            bad = deepcopy(record)
            mutate(bad)
            with self.assertRaises(ValueError):
                cost.validate_cost_record(bad, self.policy)

    def test_parameter_counts_and_determinism_are_explicit_and_not_fabricated(self):
        record = cost.make_cost_record(self.policy)
        self.assertEqual(record["environment"]["determinism"], "NOT_MEASURED")
        self.assertEqual(record["parameters"]["trainable"]["status"], "NOT_MEASURED")
        self.assertEqual(record["parameters"]["total"]["status"], "NOT_MEASURED")
        record["status"] = "PARTIALLY_MEASURED"
        record["parameters"] = {
            "trainable": cost.measurement(8, unit="count", source="fixture_topology"),
            "total": cost.measurement(10, unit="count", source="fixture_topology"),
        }
        record["environment"]["determinism"] = {"deterministic_algorithms": True,
                                                  "cudnn_benchmark": False,
                                                  "policy_ref": "fixture_policy"}
        self.assertTrue(cost.validate_cost_record(record, self.policy))
        record["parameters"]["trainable"]["value"] = 11
        with self.assertRaisesRegex(ValueError, "superar"):
            cost.validate_cost_record(record, self.policy)
        record["parameters"].pop("total")
        with self.assertRaises(ValueError):
            cost.validate_cost_record(record, self.policy)
        with self.assertRaises(ValueError):
            cost.make_cost_record(self.policy, environment={"determinism": None})

    def test_window_cost_outcomes_retain_unavailability_and_failure_independent_of_timing(self):
        record = self.measured_fixture()
        outcomes = record["prediction_outcomes"]
        self.assertTrue(outcomes["timing_success_does_not_imply_prediction_available"])
        self.assertEqual(outcomes["counts"]["NOT_MEASURED"], 6)
        outcomes["rows"][0].update(prediction_status="UNAVAILABLE", reason="fixture_missing_features")
        outcomes["rows"][1].update(prediction_status="FAILURE", reason="fixture_prediction_failure")
        outcomes["rows"][2].update(prediction_status="PREDICTION_AVAILABLE")
        outcomes["counts"] = {"PREDICTION_AVAILABLE": 1, "UNAVAILABLE": 1, "FAILURE": 1, "NOT_MEASURED": 3}
        outcomes["status"] = "PARTIALLY_RECORDED"
        self.assertTrue(cost.validate_cost_record(record, self.policy))
        self.assertEqual(record["latency_batch1"]["status"], "MEASURED")

    def test_cost_outcomes_missing_suppressed_ids_or_invalid_counts_are_rejected(self):
        for mutate in (
                lambda r: r.pop("prediction_outcomes"),
                lambda r: r["prediction_outcomes"]["rows"].pop(),
                lambda r: r["prediction_outcomes"]["rows"].reverse(),
                lambda r: r["prediction_outcomes"]["counts"].update(NOT_MEASURED=5),
                lambda r: r["prediction_outcomes"]["rows"][0].update(prediction_status="FAILURE"),
                lambda r: r["prediction_outcomes"].update(timing_success_does_not_imply_prediction_available=False),
                lambda r: r["environment"].pop("determinism")):
            record = cost.make_cost_record(self.policy)
            mutate(record)
            with self.assertRaises(ValueError):
                cost.validate_cost_record(record, self.policy)


if __name__ == "__main__":
    unittest.main()
