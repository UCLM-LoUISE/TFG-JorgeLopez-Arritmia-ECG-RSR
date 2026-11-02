"""Artificial metadata-only fixtures; no clinical signal, model or forward."""
from copy import deepcopy
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.own_error_diagnosis_v3 import (audit_rows, descriptive_frontier,
                                         error_runs, reference_context, safe_path, validate_tensor_bytes)
from rhythm.own_decision_v2 import operational_metrics


def fixture():
    expected, predicted = [], []
    for i, label in enumerate([0, 0, 1, 1]):
        expected.append({"window_id": f"artificial-{i}", "record_id": "108", "group_id": "fixture",
            "start_sample": i * 3600, "end_sample": (i + 1) * 3600, "split": "validation",
            "target_class": label, "eligible": True, "duration_s": 10,
            "target_purity": {"(AFIB" if label else "(N": 1}, "reference_purity": 1,
            "technical_quality": {"status": "pass"}})
        margin = [-1.0, 1.0, -1.0, 1.0][i]
        predicted.append({"window_id": f"artificial-{i}", "record_id": "108", "group_id": "fixture",
            "start_tick": i * 3600, "end_tick": (i + 1) * 3600, "target_class": label,
            "availability": "available", "logits": [0.0, margin], "scores": [0.5, 0.5],
            "predicted_class": int(margin > 0), "tensor_sha256": "a" * 64})
    return expected, predicted


class DiagnosisTests(unittest.TestCase):
    def test_exact_rows_preserve_inputs_and_unavailable_denominator(self):
        expected, predicted = fixture()
        original = deepcopy((expected, predicted))
        rows = audit_rows(expected, predicted, -2)
        self.assertEqual([r["v2_outcome"] for r in rows], ["FP", "FP", "TP", "TP"])
        self.assertEqual((expected, predicted), original)
        predicted[0].update(availability="unavailable", reason="artificial_failure", logits=None,
                            scores=None, predicted_class=None)
        rows = audit_rows(expected, predicted, -2)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["v2_outcome"], "unavailable")
        self.assertIsNone(rows[0]["v2_class_index"])

    def test_wrong_record_reference_order_and_duplicate_support_rejected(self):
        expected, predicted = fixture()
        for change in (lambda e, p: e[0].update(record_id="test-forbidden"),
                       lambda e, p: p.reverse(), lambda e, p: p[0].update(target_class=1),
                       lambda e, p: e[1].update(window_id=e[0]["window_id"])):
            e, p = deepcopy(expected), deepcopy(predicted)
            change(e, p)
            with self.assertRaises(ValueError):
                audit_rows(e, p, 0)
        expected[1].update(start_sample=0, end_sample=3600)
        predicted[1].update(start_tick=0, end_tick=3600)
        with self.assertRaisesRegex(ValueError, "duplicate_support"):
            audit_rows(expected, predicted, 0)

    def test_actual_cached_bytes_must_match_baseline_and_preparation(self):
        payload = b"artificial tensor bytes, not physiological samples"
        digest = hashlib.sha256(payload).hexdigest()
        row = {"window_id": "fixture", "tensor_sha256": digest}
        cached = {**row, "status": "ready", "reason": None,
                  "preparation": {"tensor_sha256": digest, "preparation_sha256": "b" * 64}}
        validate_tensor_bytes(payload, row, cached, "b" * 64)
        for data, prep in ((payload + b"changed", "b" * 64), (payload, "c" * 64)):
            with self.assertRaisesRegex(ValueError, "original_tensor_identity_changed"):
                validate_tensor_bytes(data, row, cached, prep)

    def test_reference_boundaries_are_not_invented_transitions(self):
        context = reference_context(0, 3600, [{"start_sample": 0, "end_sample": 7200, "label": "(N"}], 7200)
        self.assertIsNone(context["nearest_change_distance_s"])
        self.assertEqual(context["record_start_distance_s"], 0)
        episodes = [{"start_sample": 0, "end_sample": 3600, "label": "(N"},
                    {"start_sample": 3600, "end_sample": 7200, "label": "(AFIB"}]
        context = reference_context(0, 3600, episodes, 7200)
        self.assertEqual(context["nearest_change_distance_s"], 0)
        self.assertEqual(context["within_window_change_count"], 0)
        self.assertEqual(context["intersections"][0]["label"], "(N")
        with self.assertRaises(ValueError):
            reference_context(0, 3600, [{"start_sample": 1, "end_sample": 7200, "label": "(N"}], 7200)

    def test_runs_stop_at_gaps_records_and_correct_windows(self):
        rows = [{"record_id": r, "start_tick": a, "end_tick": a + 3600,
                 "window_id": str(i), "v2_outcome": outcome} for i, (r, a, outcome) in enumerate([
                     ("108", 0, "FP"), ("108", 3600, "FP"), ("108", 10800, "FP"),
                     ("108", 14400, "TN"), ("108", 18000, "FP"), ("233", 21600, "FP")])]
        self.assertEqual([r["windows"] for r in error_runs(rows)], [2, 1, 1, 1])

    def test_frontier_uses_existing_rows_and_exact_count_constraints(self):
        labels = [0] * 100 + [1] * 20
        rows = []
        for delta, fp, tp in [(0, 0, 5), (-1, 1, 12), (-2, 2, 16), (-3, 5, 18), (-4, 10, 20)]:
            predictions = [1] * fp + [0] * (100 - fp) + [1] * tp + [0] * (20 - tp)
            rows.append({"delta": delta, "metrics": operational_metrics(labels, predictions)})
        original = deepcopy(rows)
        result = descriptive_frontier(rows, 100, 20)
        self.assertEqual([r["selected_descriptive_row"]["metrics"]["tp"] for r in result["constraints"][:3]], [18, 16, 12])
        self.assertEqual([r["selected_descriptive_row"]["metrics"]["fp"] for r in result["constraints"][3:]], [2, 5, 5])
        self.assertEqual(rows, original)
        self.assertFalse(result["policy_replaced"])
        self.assertFalse(result["new_cut_search"])

    def test_safe_paths_reject_alias_escape_and_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "original").write_text("fixture")
            (root / "link").symlink_to(root / "original")
            self.assertEqual(safe_path(root, "original"), root / "original")
            for name in ("link", "../elsewhere", "missing"):
                with self.assertRaises(ValueError):
                    safe_path(root, name)


if __name__ == "__main__":
    unittest.main()
