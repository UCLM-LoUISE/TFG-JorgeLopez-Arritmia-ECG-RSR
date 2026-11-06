"""E4-C1 analysis fixtures: no pretrained weights, real signals or forwards."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.e4c1_analysis import (analyze, merge_results, metrics, markdown_report,
                                percentile, timing_summary, read_results,
                                FIGURE_CONTEXT, FIGURE_LIMIT)


def fixture():
    jobs, results = [], []
    for index, reference in enumerate(("N", "AFIB", None)):
        for length in (5, 7, 10):
            label = reference if index < 2 else ("AFIB" if length == 5 else None)
            row = {"instant_id": f"instant{index}", "length_seconds": length,
                   "job_id": f"job{index}_{length}", "record_id": "203", "group_id": "mitdb_subject_203",
                   "end_tick": (20+5*index)*360, "start_tick": (20+5*index-length)*360,
                   "ticks_per_second": 360, "split": "validation", "common_reference": reference,
                   "reference": {"label": label, "disposition": "pure_binary" if label else "mixed",
                                 "annotation_labels": [label] if label else ["N", "AFIB"]}}
            jobs.append(row)
            results.append({**row, "status": "COMPLETED", "predicted_class": label or "AFIB",
                            "ensemble_score": .1 if label == "N" else .8,
                            "member_scores": [.1, .1, .1] if label == "N" else [.8, .8, .8],
                            "tensor_sha256": "a"*64, "preparation_seconds": .01,
                            "inference_seconds": .04, "total_seconds": .05})
    return {"jobs": jobs}, results


class E4C1AnalysisTests(unittest.TestCase):
    def test_common_cohort_fixed_annotation_only(self):
        manifest, results = fixture()
        summary = analyze(manifest, results)
        for length in (5, 7, 10):
            self.assertEqual(summary["cohorts"]["paired_common"][str(length)]["reference_support"], {"N": 1, "AFIB": 1})
        self.assertEqual(summary["cohorts"]["pure_per_length"]["5"]["n"], 3)
        self.assertEqual(summary["cohorts"]["pure_per_length"]["10"]["n"], 2)
        self.assertEqual(summary["excluded_binary_n_by_length"], {"5": 0, "7": 1, "10": 1})

    def test_missing_job_stays_in_operational_denominator(self):
        manifest, results = fixture()
        summary = analyze(manifest, results[:-1])
        self.assertEqual(summary["planned_jobs"], 9)
        self.assertEqual(len(summary["failures"]), 1)
        self.assertEqual(summary["failures"][0]["reason"], "missing_result")
        # Omit a pure AFIB result instead; cohort membership must still not move.
        summary = analyze(manifest, results[:3]+results[4:])
        row = summary["cohorts"]["paired_common"]["5"]
        self.assertEqual(row["n"], 2)
        self.assertEqual(row["coverage"], .5)
        self.assertEqual(row["matrix"], [[1, 0, 0], [0, 0, 1]])
        self.assertEqual(row["operational"]["sensitivity_afib"], 0)
        self.assertEqual(row["operational"]["macro_f1"], .5)

    def test_failure_is_not_normal_prediction(self):
        manifest, results = fixture()
        results[3].update(status="UNAVAILABLE", predicted_class=None, reason="time_gap")
        summary = analyze(manifest, results)
        self.assertEqual(summary["failures"][0]["reason"], "time_gap")
        self.assertIsNone(summary["failures"][0]["available_prediction"])
        self.assertEqual(summary["cohorts"]["paired_common"]["5"]["reference_support"]["AFIB"], 1)

    def test_failure_with_fabricated_n_rejected(self):
        manifest, results = fixture()
        results[3].update(status="UNAVAILABLE", predicted_class="N")
        with self.assertRaisesRegex(ValueError, "never be converted to N"):
            analyze(manifest, results)

    def test_zero_support_ratios_null_fixed_label_f1_zero(self):
        summary = metrics([])
        self.assertIsNone(summary["coverage"])
        self.assertIsNone(summary["operational"]["sensitivity_afib"])
        self.assertIsNone(summary["operational"]["precision_afib"])
        self.assertEqual(summary["operational"]["macro_f1"], 0)
        self.assertEqual(summary["operational"]["missing_reference_class"], ["N", "AFIB"])
        json.dumps(summary, allow_nan=False)

    def test_matrix_rows_reference_columns_prediction_row_percent(self):
        rows = [{"reference": {"disposition": "pure_binary", "label": label}, "available_prediction": prediction}
                for label, prediction in (("N", "N"), ("N", "AFIB"), ("N", None), ("AFIB", "N"), ("AFIB", "AFIB"))]
        summary = metrics(rows)
        self.assertEqual(summary["matrix"], [[1, 1, 1], [1, 1, 0]])
        self.assertAlmostEqual(sum(summary["row_percent"][0]), 100)
        self.assertEqual(summary["row_percent"][1], [50, 50, 0])
        self.assertEqual(summary["operational"]["specificity"], 1/3)
        self.assertEqual(summary["conditional_on_response"]["specificity"], .5)
        self.assertEqual(summary["operational"]["precision_afib"], .5)

    def test_nonbinary_is_never_silently_n(self):
        for disposition in ("mixed", "nonbinary", "uncovered"):
            with self.subTest(disposition=disposition), self.assertRaisesRegex(ValueError, "non-pure"):
                metrics([{"reference": {"disposition": disposition, "label": "NOD"}, "available_prediction": "N"}])

    def test_duplicate_or_unknown_results_rejected(self):
        manifest, results = fixture()
        with self.assertRaisesRegex(ValueError, "duplicate result"):
            analyze(manifest, results+[results[0]])
        invalid = deepcopy(results[0]); invalid["instant_id"] = "unplanned"
        with self.assertRaisesRegex(ValueError, "outside frozen manifest"):
            analyze(manifest, results+[invalid])

    def test_reference_output_cannot_change_manifest_cohort(self):
        manifest, results = fixture()
        results[0]["reference"] = {"disposition": "pure_binary", "label": "AFIB"}
        with self.assertRaisesRegex(ValueError, "identity mismatch: reference"):
            analyze(manifest, results)

    def test_support_identity_mismatch_rejected(self):
        for key in ("record_id", "group_id", "start_tick", "end_tick", "job_id"):
            manifest, results = fixture()
            results[0][key] = "changed"
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "identity mismatch"):
                analyze(manifest, results)

    def test_full_source_hash_identity_cannot_be_overwritten(self):
        manifest, results = fixture()
        manifest["jobs"][0]["source_files"] = {"record.dat": "a"*64}
        results[0]["source_files"] = {"record.dat": "b"*64}
        with self.assertRaisesRegex(ValueError, "identity mismatch: source_files"):
            analyze(manifest, results)

    def test_incomplete_pair_manifest_rejected(self):
        manifest, results = fixture()
        manifest["jobs"] = manifest["jobs"][:-1]
        with self.assertRaisesRegex(ValueError, "missing planned length"):
            analyze(manifest, results[:-1])

    def test_common_end_is_required(self):
        manifest, results = fixture()
        manifest["jobs"][0]["end_tick"] += 1
        with self.assertRaisesRegex(ValueError, "share participant, record and end"):
            analyze(manifest, [])

    def test_common_membership_cannot_be_claimed_for_mixed(self):
        manifest, results = fixture()
        manifest["jobs"][6]["common_reference"] = "AFIB"
        with self.assertRaisesRegex(ValueError, "annotation-only"):
            analyze(manifest, [])

    def test_test_partition_rejected(self):
        manifest, results = fixture()
        manifest["jobs"][0]["split"] = "test"
        with self.assertRaisesRegex(ValueError, "authorized validation"):
            analyze(manifest, [])

    def test_201_202_group_must_remain_one_participant(self):
        manifest, _ = fixture()
        for row in manifest["jobs"]:
            row["record_id"] = "201"
        with self.assertRaisesRegex(ValueError, "201/202"):
            analyze(manifest, [])
        for row in manifest["jobs"]:
            row["group_id"] = "mitdb_subject_201_202"
        self.assertEqual(analyze(manifest, [])["planned_instants"], 3)

    def test_errors_and_discordances_preserved(self):
        manifest, results = fixture()
        results[3]["predicted_class"] = "N"
        summary = analyze(manifest, results)
        self.assertEqual(len(summary["discordant"]), 1)
        self.assertEqual(len(summary["errors"]), 1)
        self.assertEqual(summary["errors"][0]["member_scores"], [.8, .8, .8])
        self.assertEqual(summary["discordant"][0]["pure_error_lengths"], [5])

    def test_times_are_measured_only_and_missing_counted(self):
        summary = timing_summary([{"inference_seconds": 1}, {"inference_seconds": 3}, {}])
        row = summary["inference_seconds"]
        self.assertEqual(row["measured_n"], 2)
        self.assertEqual(row["missing_n"], 1)
        self.assertEqual(row["median"], 2)
        self.assertAlmostEqual(row["p95"], 2.9)
        self.assertEqual(row["sum"], 4)
        self.assertIsNone(percentile([], .95))

    def test_invalid_timing_cannot_pass_as_measurement(self):
        for value in (-1, float("inf"), True, "1"):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "duration"):
                timing_summary([{"total_seconds": value}])

    def test_markdown_contains_denominators_and_limits(self):
        manifest, results = fixture()
        report = markdown_report(analyze(manifest, results))
        for text in (FIGURE_CONTEXT, FIGURE_LIMIT, "Condicionado a respuesta", "indisponibles", "No hay entrenamiento", "2 (1 / 1)"):
            self.assertIn(text, report)

    def test_jsonl_and_json_readers(self):
        _, results = fixture()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.jsonl"
            path.write_text("\n".join(json.dumps(row) for row in results))
            self.assertEqual(read_results(path), results)
            path.write_text(json.dumps(results))
            self.assertEqual(read_results(path), results)


if __name__ == "__main__":
    unittest.main()
