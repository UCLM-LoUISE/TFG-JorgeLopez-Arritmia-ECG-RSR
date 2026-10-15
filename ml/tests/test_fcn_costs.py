"""Costes #123 con ventanas inventadas y reloj falso, sin PyTorch ni GPU."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import cost_protocol as cost
import fcn_costs as fcn


class FakeClock:
    def __init__(self):
        self.calls = 0
        self.now = 0.0

    def __call__(self):
        self.calls += 1
        if self.calls % 2 == 0:
            # Diez warmups de 0.25 s, luego observaciones de 1,2,... segundos.
            self.now += .25 if self.calls <= 20 else (self.calls - 20) // 2
        return self.now


class FCNCostTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.rows = [{"window_id": f"fictitious-{i}", "group_id": f"group-{i % 3}",
                      "split": "validation"} for i in range(100)]
        self.windows = [[float(i), float(i + 1)] for i in range(100)]
        self.policy = cost.make_cost_policy(self.rows, "a" * 64)
        self.model = self.root / "fixture_model.bin"
        self.model.write_bytes(b"not a real model")
        self.recipe = self.root / "fixture_recipe.json"
        self.recipe.write_text("{}", encoding="utf-8")
        self.env = {"hardware_id": "fixture-only", "cpu_model": "fixture-cpu",
                    "logical_cpus": 2, "ram_bytes": 10_000_000,
                    "gpu_model": cost.not_applicable("CPU fixture"), "gpu_count": 0,
                    "cuda_available": False, "cuda_runtime_version": cost.not_applicable("CPU fixture"),
                    "cuda_driver_version": cost.not_applicable("CPU fixture"),
                    "python_version": "fixture", "libraries": {"fixture": "1"},
                    "threads": 1, "training_batch_size": 4, "seed": 42,
                    "determinism": {"fixture": True}}
        self.kwargs = dict(policy=self.policy, validation_rows=self.rows,
            windows=self.windows, environment=self.env, root=self.root,
            artifact_paths=[{"path": "fixture_model.bin", "format": "fixture", "role": "model"},
                            {"path": "fixture_recipe.json", "format": "json", "role": "recipe"}],
            fit_wall_seconds=12.0, peak_rss_bytes=1234,
            peak_cuda_allocated_bytes=None, peak_cuda_reserved_bytes=None,
            parameter_counts={"total": 20, "trainable": 18}, clock=FakeClock())
        self.calls = []

    def predict(self, window):
        self.calls.append(list(window))
        return 1, .8, {"preparation_wall_seconds": .2,
                        "transfer_wall_seconds": 0., "model_wall_seconds": .1}

    def run_measurement(self, predict=None, **changes):
        return fcn.measure_inference_costs(predict_one=predict or self.predict,
                                          **{**self.kwargs, **changes})

    def test_measured_contract_exact_110_calls_and_original_window_selection(self):
        record, observations = self.run_measurement()
        self.assertEqual(record["status"], "MEASURED")
        self.assertTrue(cost.validate_cost_record(record, self.policy))
        self.assertEqual(len(self.calls), 110)
        ids = self.policy["warmup_window_ids"] + self.policy["selected_window_ids"]
        expected = [self.windows[next(i for i, row in enumerate(self.rows) if row["window_id"] == wid)] for wid in ids]
        self.assertEqual(self.calls, expected)
        self.assertEqual([r["window_id"] for r in observations["measurements"]], self.policy["selected_window_ids"])
        self.assertEqual(record["prediction_outcomes"]["counts"]["PREDICTION_AVAILABLE"], 100)
        self.assertEqual(record["resources"]["deployment_artifacts_size_bytes"]["value"],
                         len(b"not a real model") + 2)

    def test_linear_quantiles_exclude_warmups_and_total_not_stage_sum(self):
        record, observations = self.run_measurement()
        latency = record["latency_batch1"]
        self.assertEqual(latency["samples_seconds"], list(range(1, 101)))
        self.assertEqual(latency["median_seconds"]["value"], 50.5)
        self.assertAlmostEqual(latency["p95_seconds"]["value"], 95.05)
        self.assertEqual(record["timings"]["full_inference_wall_seconds"]["value"], 5050)
        self.assertAlmostEqual(record["timings"]["preparation_wall_seconds"]["value"], 20.)
        self.assertEqual(record["timings"]["g1_extraction_wall_seconds"]["status"], "NOT_APPLICABLE")
        self.assertEqual(record["timings"]["g2_extraction_wall_seconds"]["status"], "NOT_APPLICABLE")
        self.assertEqual(record["timings"]["transfer_wall_seconds"]["status"], "NOT_APPLICABLE")
        self.assertEqual(observations["warmups"][0]["elapsed_seconds"], .25)

    def test_warmup_failure_retained_stops_without_measurement_or_retry(self):
        def broken(window):
            self.calls.append(window)
            raise RuntimeError("fixture failure")
        record, observations = self.run_measurement(broken)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(record["status"], "PARTIALLY_MEASURED")
        self.assertEqual(observations["warmups"][0]["prediction_status"], "FAILURE")
        self.assertEqual(record["prediction_outcomes"]["counts"]["NOT_MEASURED"], 100)
        self.assertEqual(record["latency_batch1"]["status"], "NOT_MEASURED")

    def test_measurement_failure_retains_prefix_failure_and_unmeasured_remainder(self):
        def broken(window):
            result = self.predict(window)
            if len(self.calls) == 13:
                raise RuntimeError("fixture third measured call fails")
            return result
        record, observations = self.run_measurement(broken)
        self.assertEqual(len(self.calls), 13)
        self.assertEqual(record["status"], "PARTIALLY_MEASURED")
        self.assertEqual(record["prediction_outcomes"]["counts"], {
            "PREDICTION_AVAILABLE": 2, "FAILURE": 1, "UNAVAILABLE": 0, "NOT_MEASURED": 97})
        self.assertEqual(observations["measurements"][2]["elapsed_seconds"], 3.)
        self.assertIsNone(observations["measurements"][3]["elapsed_seconds"])
        self.assertTrue(cost.validate_cost_record(record, self.policy))

    def test_unavailable_retains_denominator_and_never_claims_complete(self):
        def unavailable(window):
            pred, score, stages = self.predict(window)
            return ("unavailable", None, stages) if len(self.calls) == 11 else (pred, score, stages)
        record, observations = self.run_measurement(unavailable)
        self.assertEqual(len(self.calls), 110)
        self.assertEqual(record["status"], "PARTIALLY_MEASURED")
        self.assertEqual(record["prediction_outcomes"]["counts"]["UNAVAILABLE"], 1)
        self.assertEqual(record["latency_batch1"]["status"], "MEASURED")
        self.assertEqual(observations["measurements"][0]["reason"], "predictor_declared_unavailable")

    def test_cuda_requires_explicit_synchronization_before_any_callback(self):
        env = deepcopy(self.env)
        env.update(cuda_available=True, gpu_model="fixture", gpu_count=1,
                   cuda_runtime_version="fixture", cuda_driver_version="fixture")
        with self.assertRaisesRegex(ValueError, "sincronización"):
            self.run_measurement(environment=env)
        self.assertFalse(self.calls)

    def test_cpu_synchronization_hook_wraps_every_call_without_gpu(self):
        events = []
        def predictor(window):
            events.append("predict")
            return self.predict(window)
        record, _ = self.run_measurement(predictor, synchronize=lambda: events.append("sync"))
        self.assertEqual(events, ["sync", "predict", "sync"] * 110)
        self.assertEqual(record["status"], "MEASURED")

    def test_invalid_population_artifact_parameters_rejected_before_prediction(self):
        cases = [dict(validation_rows=list(reversed(self.rows))),
                 dict(windows=self.windows[:-1]),
                 dict(parameter_counts={"total": 20, "trainable": 18, "extra": 1}),
                 dict(fit_wall_seconds=-1),
                 dict(artifact_paths=[{"path": "fixture_model.bin", "format": "fixture", "role": "model"}] * 2)]
        for change in cases:
            with self.subTest(change=tuple(change)), self.assertRaises((ValueError, PermissionError)):
                self.run_measurement(**change)
        self.assertFalse(self.calls)

    def test_callback_additional_stage_or_invalid_score_recorded_as_failure(self):
        for wrong in (lambda s: {**s, "extra": 0.}, lambda s: {**s, "model_wall_seconds": float("nan")}):
            self.calls.clear()
            def bad(window):
                pred, score, stages = self.predict(window)
                return pred, score, wrong(stages)
            record, observations = self.run_measurement(bad, clock=FakeClock())
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(record["status"], "PARTIALLY_MEASURED")
            self.assertEqual(observations["warmups"][0]["prediction_status"], "FAILURE")

    def test_pure_builder_reconstructs_record_and_rejects_reordered_observations(self):
        record, observations = self.run_measurement()
        kwargs = dict(policy=self.policy, observations=observations["measurements"],
            warmup_observations=observations["warmups"], environment=self.env,
            artifacts=record["artifacts"], fit_wall_seconds=12., peak_rss_bytes=1234,
            peak_cuda_allocated_bytes=None, peak_cuda_reserved_bytes=None,
            parameter_counts={"total": 20, "trainable": 18})
        self.assertEqual(fcn.build_cost_record(**kwargs), record)
        with self.assertRaisesRegex(ValueError, "IDs"):
            fcn.build_cost_record(**{**kwargs, "observations": list(reversed(observations["measurements"]))})
        with self.assertRaisesRegex(ValueError, "calentamientos"):
            fcn.build_cost_record(**{**kwargs, "warmup_observations": observations["warmups"][:-1]})

    def test_missing_resource_remains_partial_not_invented_zero(self):
        record, _ = self.run_measurement(peak_rss_bytes=None)
        self.assertEqual(record["status"], "PARTIALLY_MEASURED")
        self.assertEqual(record["resources"]["process_peak_RSS_bytes"]["status"], "NOT_MEASURED")
        self.assertIsNone(record["resources"]["process_peak_RSS_bytes"]["value"])

    def test_artifact_alias_and_traversal_rejected_before_open(self):
        for path in ("./fixture_model.bin", "../fixture_model.bin", "/tmp/fixture_model.bin"):
            with self.subTest(path=path), patch.object(Path, "open", side_effect=AssertionError("must not open")):
                with self.assertRaises((ValueError, PermissionError)):
                    fcn.artifact_inventory(self.root, [{"path": path, "role": "model", "format": "fixture"}])

    def test_environment_uses_proc_for_open_and_proprietary_driver_without_gpu_calls(self):
        for version_line in ("NVRM version: NVIDIA UNIX x86_64 Kernel Module  580.1.2  fixture",
                             "NVRM version: NVIDIA UNIX Open Kernel Module for x86_64  580.1.2  fixture"):
            def fixture_read(path, **kwargs):
                return {"/proc/cpuinfo": "model name : Fixture CPU\n",
                        "/proc/meminfo": "MemTotal: 8000 kB\n",
                        "/proc/driver/nvidia/version": version_line}[str(path)]
            with self.subTest(driver=version_line), patch.object(Path, "read_text", fixture_read), patch.object(fcn.os, "cpu_count", return_value=4):
                env = fcn.collect_environment(libraries={"fixture": "1.0"}, threads=1,
                    training_batch_size=4, seed=42, determinism={"fixture": True},
                    device_type="cuda", gpu_model="Fixture GPU", gpu_count=1,
                    cuda_runtime_version="fixture-runtime")
            self.assertEqual(env["cpu_model"], "Fixture CPU")
            self.assertEqual(env["ram_bytes"], 8000 * 1024)
            self.assertEqual(env["cuda_driver_version"], "580.1.2")
            self.assertTrue(env["hardware_id"].startswith("hardware_sha256:"))
            self.assertTrue(cost.validate_cost_record(cost.make_cost_record(
                self.policy, environment=env, execution_context=fcn._context(env, None)), self.policy))


if __name__ == "__main__":
    unittest.main()
