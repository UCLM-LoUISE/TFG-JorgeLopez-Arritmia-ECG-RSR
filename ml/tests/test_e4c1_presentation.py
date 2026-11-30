"""Artificial saved summaries only: no ECG, checkpoints, or model imports."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.e4c1_presentation import (CONTEXT, FOOTNOTE, LIMIT, STEM, TITLE,
                                    main, matrix_content, render_matrix)


def fixture():
    cohorts = {}
    for length, matrix in ((5, [[1, 1, 1], [0, 2, 1]]),
                           (7, [[2, 1, 0], [1, 1, 1]]),
                           (10, [[3, 0, 0], [1, 2, 0]])):
        cohorts[str(length)] = {"n": 6, "class_order": ["N", "AFIB"],
                                "prediction_order": ["N", "AFIB", "unavailable"],
                                "matrix": matrix, "reference_support": {"N": 3, "AFIB": 3},
                                "row_percent": [[100*count/3 for count in row] for row in matrix]}
    return {"schema": "e4c1_length_analysis/1.0.0", "figure_context": CONTEXT, "figure_limit": LIMIT,
            "cohorts": {"paired_common": cohorts},
            "rows": [{"instant_id": instant, "length_seconds": length, "start_tick": 40-length,
                      "end_tick": 40, "reference": {"label": reference, "disposition": "pure_binary"}}
                     for instant, reference in (("z_last_lexically", "AFIB"), ("a_first_lexically", "N"))
                     for length in (5, 7, 10)],
            "discordant": [{"instant_id": value} for value in ("z", "a", "q", "b", "c")], "paired": []}


class E4C1PresentationTests(unittest.TestCase):
    def test_counts_percentages_labels_titles_and_order_preserved(self):
        summary = fixture()
        before = deepcopy(summary)
        content = matrix_content(summary)
        self.assertEqual(summary, before)
        self.assertEqual([panel["length_seconds"] for panel in content["panels"]], [5, 7, 10])
        for panel in content["panels"]:
            source = summary["cohorts"]["paired_common"][str(panel["length_seconds"])]
            self.assertEqual(panel["matrix"], source["matrix"])
            self.assertEqual(panel["row_percent"], source["row_percent"])
            self.assertEqual(panel["reference_support"], source["reference_support"])
            self.assertEqual(panel["reference_labels"], ["N\nn=3", "AFIB\nn=3"])
        self.assertEqual(content["panels"][0]["cell_text"][0], ["1\n33.3 %"]*3)
        self.assertEqual([content[key] for key in ("title", "context", "limitation", "footnote")],
                         [TITLE, CONTEXT, LIMIT, FOOTNOTE])
        self.assertEqual(content["footnote_y"], .075)

    def test_support_references_and_example_order_never_sorted(self):
        summary = fixture()
        content = matrix_content(summary)
        self.assertEqual(content["source_support_order"], summary["rows"])
        self.assertEqual(content["example_order"], ["z", "a", "q", "b"])
        changed = deepcopy(summary)
        changed["rows"][0]["start_tick"] -= 1
        self.assertNotEqual(matrix_content(changed)["source_rows_sha256"], content["source_rows_sha256"])
        changed = deepcopy(summary)
        changed["discordant"].reverse()
        self.assertNotEqual(matrix_content(changed)["examples_sha256"], content["examples_sha256"])

    def test_reference_and_prediction_order_rejected_when_changed(self):
        for key in ("class_order", "prediction_order"):
            summary = fixture()
            summary["cohorts"]["paired_common"]["5"][key].reverse()
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "order changed"):
                matrix_content(summary)

    def test_count_and_percentage_tampering_rejected(self):
        for key in ("matrix", "row_percent"):
            summary = fixture()
            summary["cohorts"]["paired_common"]["5"][key][0][0] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                matrix_content(summary)

    def test_zero_support_keeps_undefined_percentage(self):
        summary = fixture()
        for row in summary["cohorts"]["paired_common"].values():
            row.update(n=3, reference_support={"N": 3, "AFIB": 0})
            row["matrix"][1] = [0, 0, 0]
            row["row_percent"][1] = [None, None, None]
        content = matrix_content(summary)
        self.assertEqual(content["panels"][0]["cell_text"][1], ["0\n—"]*3)

    def test_invalid_shape_negative_or_boolean_counts_rejected(self):
        for value in (-1, True, 1.5):
            summary = fixture()
            summary["cohorts"]["paired_common"]["5"]["matrix"][0][0] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "counts"):
                matrix_content(summary)
        summary = fixture()
        summary["cohorts"]["paired_common"]["5"]["matrix"].pop()
        with self.assertRaisesRegex(ValueError, "2 by 3"):
            matrix_content(summary)

    def test_caption_limitation_or_cohort_change_rejected(self):
        summary = fixture()
        summary["figure_limit"] = "changed"
        with self.assertRaisesRegex(ValueError, "limitation changed"):
            matrix_content(summary)
        summary = fixture()
        row = summary["cohorts"]["paired_common"]["5"]
        row.update(n=7, reference_support={"N": 4, "AFIB": 3})
        row["matrix"][0] = [2, 1, 1]
        row["row_percent"][0] = [50, 25, 25]
        with self.assertRaisesRegex(ValueError, "cohort composition differs"):
            matrix_content(summary)

    def test_render_preserves_svg_text_and_records_input_bytes(self):
        summary = fixture()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source = directory / "summary.json"
            source.write_text(json.dumps(summary), encoding="utf-8")
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            output = directory / "derived"
            main(["--summary", str(source), "--output", str(output), "--expected-summary-sha256", digest])
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), digest)
            receipt = json.loads((output / "presentation-receipt.json").read_text())
            self.assertEqual(receipt["source_summary_sha256"], digest)
            self.assertEqual(receipt["new_trained_forwards"], 0)
            self.assertEqual(json.loads((output / "presentation-content.json").read_text()), matrix_content(summary))
            root = ET.parse(output / f"{STEM}.svg").getroot()
            texts = ["".join(node.itertext()) for node in root.iter() if node.tag.endswith("}text")]
            for text in (TITLE, CONTEXT, LIMIT, FOOTNOTE, "Entrada 5 s · n=6", "33.3 %", "Referencia anotada"):
                self.assertIn(text, texts)
            self.assertEqual((output / f"{STEM}.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
            for name, expected in receipt["outputs_sha256"].items():
                self.assertEqual(hashlib.sha256((output / name).read_bytes()).hexdigest(), expected)

    def test_existing_destination_rejected_without_touching_sentinel(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            sentinel = destination / "existing.svg"
            sentinel.write_bytes(b"original bytes")
            with self.assertRaises(FileExistsError):
                render_matrix(fixture(), destination)
            self.assertEqual(sentinel.read_bytes(), b"original bytes")
            self.assertEqual(list(destination.iterdir()), [sentinel])

    def test_input_hash_mismatch_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            source, output = directory / "summary.json", directory / "derived"
            source.write_text(json.dumps(fixture()), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                main(["--summary", str(source), "--output", str(output), "--expected-summary-sha256", "0"*64])
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
