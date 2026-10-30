"""Artificial metadata only: no checkpoint, signal or model execution."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.own_decision_v2 import create_policy, operational_metrics, sweep_thresholds
from rhythm.own_export_v2 import _exclusive, validate_baseline_proof, validate_selection


class ExportV2Tests(unittest.TestCase):
    def fixture(self):
        expected, rows, reservations = [], [], {}
        checkpoint, baseline_hash, prereg = "a" * 64, "b" * 64, "c" * 64
        for index in range(1154):
            target = int(index >= 1019)
            wid = f"artificial/{index}"
            expected.append({"window_id": wid, "record_id": "fixture", "group_id": "fixture",
                             "start_sample": 3600 * index, "end_sample": 3600 * (index + 1), "target_class": target})
            rows.append({"window_id": wid, "record_id": "fixture", "group_id": "fixture",
                         "start_tick": 3600 * index, "end_tick": 3600 * (index + 1), "target_class": target,
                         "availability": "available", "logits": [0.0, 2.0 if target else -2.0],
                         "scores": [0.1, 0.9] if target else [0.9, 0.1], "predicted_class": target,
                         "tensor_sha256": "d" * 64})
            reservations[f"baseline_cpu/seed42/{index}"] = {
                "status": "COMPLETED", "stage": "baseline_cpu",
                "metadata": {"seed": 42, "window_id": wid, "checkpoint_sha256": checkpoint},
                "details": {"tensor_sha256": "d" * 64}}
        metrics = operational_metrics([row["target_class"] for row in rows], [row["predicted_class"] for row in rows])
        report = {"schema": "own_nafib_v2_baseline_cpu/1.0.0", "seed": 42, "checkpoint_sha256": checkpoint,
                  "actual_forwards": 1154, "all_tensors_equal_training": True,
                  "allclose_failures": [], "class_disagreements": [], "device": "cpu", "precision": "float32",
                  "batch": 1, "threads": 4, "new_fits": 0, "test_executed": False,
                  "exact_original_worker": True, "rows": rows, "metrics": metrics, "gpu_metrics": metrics}
        sweep = sweep_thresholds([row["target_class"] for row in rows], [row["logits"] for row in rows])
        delta = sweep["selected"]["delta"]
        ids_hash = hashlib.sha256(json.dumps([row["window_id"] for row in rows], separators=(",", ":")).encode()).hexdigest()
        policy = create_policy(delta, policy_id="artificial-v2", checkpoint_sha256=checkpoint,
            preparation_sha256="e" * 64, service_revision="own-nafib-service/2.0.0",
            population={"partition": "validation", "windows": 1154, "afib": 135,
                        "ordered_window_ids_sha256": ids_hash, "baseline_cpu_sha256": baseline_hash,
                        "selection_seed": 42, "independent_evaluation": False})
        summary = {"schema": "own_nafib_decision_selection/2.0.0", "representative_seed": 42,
                   "goals_met": True, "selected_policy": policy, "selected_delta": delta,
                   "preregistration_sha256": prereg, "baseline_sha256": baseline_hash,
                   "representative_metrics": sweep["selected"]["metrics"],
                   "forwards": 0, "new_fits": 0, "test_executed": False}
        analysis = {"representative_seed": 42, "goals_met": True, "selected_delta": delta, "sweep": sweep,
                    "by_seed": {"42": {"selected_policy": {"metrics": sweep["selected"]["metrics"]}}},
                    "forwards": 0, "new_fits": 0, "test_executed": False}
        return expected, report, {"reservations": reservations}, summary, analysis, sweep, {
            "preparation": {"sha256": "e" * 64}}, prereg, baseline_hash

    def test_complete_artificial_metadata_supports_only_registered_seed42_policy(self):
        expected, report, state, summary, analysis, sweep, config, prereg, digest = self.fixture()
        validate_baseline_proof(report, expected, state, 42, "a" * 64)
        result = validate_selection(summary, analysis, sweep, report, config, prereg, digest)
        self.assertEqual(result, summary["selected_policy"])
        for key, value in (("goals_met", False), ("selected_policy", None), ("representative_seed", 43),
                           ("baseline_sha256", "f" * 64), ("new_fits", 1)):
            bad = {**summary, key: value}
            with self.assertRaises(ValueError):
                validate_selection(bad, analysis, sweep, report, config, prereg, digest)

    def test_missing_counter_proof_row_mismatch_or_equivalence_failure_blocks_export(self):
        expected, report, state, *_ = self.fixture()
        with self.assertRaises(ValueError):
            validate_baseline_proof(report, expected, {"reservations": {}}, 42, "a" * 64)
        for key, value in (("actual_forwards", 1), ("all_tensors_equal_training", False),
                           ("class_disagreements", ["artificial"]), ("allclose_failures", ["artificial"])):
            with self.assertRaises(ValueError):
                validate_baseline_proof({**report, key: value}, expected, state, 42, "a" * 64)
        bad = copy.deepcopy(state)
        bad["reservations"]["baseline_cpu/seed42/0"]["status"] = "RUNNING"
        with self.assertRaises(ValueError):
            validate_baseline_proof(report, expected, bad, 42, "a" * 64)

    def test_exclusive_artifact_cannot_replace_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "selected.json"
            _exclusive(path, b'{"fixture":1}\n')
            with self.assertRaises(FileExistsError):
                _exclusive(path, b'{"fixture":2}\n')
            self.assertEqual(path.read_bytes(), b'{"fixture":1}\n')
            self.assertEqual(list(Path(directory).glob(".export-*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
