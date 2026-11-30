"""Artificial report fixtures; no archived ECG score or trained model is read."""
import copy
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from ml.scripts.e5b_report import SOURCE_FILES, generate, render_html, _safe_paths, _validate_summary
from ml.src.rhythm.e5b_math import metrics


def fixture():
    truth = ["N", "N", "AFIB", "AFIB"]
    result = metrics(truth, ["N", "AFIB", "N", "AFIB"])
    participants = {"artificial_n": metrics(truth[:2], ["N", "AFIB"]),
                    "artificial_a": metrics(truth[2:], ["N", "AFIB"])}
    methods = []
    for level in ("A", "B", "C_flat", "C_hier"):
        for method in ("uniform", "macro_f1", "joint"):
            methods.append({"id": level + "/" + method, "level": level, "method": method,
                            "metrics": copy.deepcopy(result), "per_participant": copy.deepcopy(participants),
                            "complementarity": {"baseline_error_corrected": 1, "new_candidate_error": 1},
                            "folds": [{"id": fold, "metrics": copy.deepcopy(result), "weights": [.4, .6],
                                       "block_order": ["artificial_a", "artificial_b"]} for fold in ("P", "Q")],
                            "eligible": False})
    return {"baseline": {"metrics": result, "per_participant": participants}, "methods": methods,
            "individuals": [{"id": "artificial_a", "kind": "native", "metrics": copy.deepcopy(result),
                             "per_participant": copy.deepcopy(participants)}],
            "eligible": [], "limitations": ["Artificial regression only"],
            "cost": {"calibration_seconds": .1, "weight_evaluation_seconds": .2,
                     "base_inference": "not_measured"}}


class ReportTests(unittest.TestCase):
    def test_import_has_no_plotting_or_scientific_fit_side_effect(self):
        script = "import sys; import ml.scripts.e5b_report; assert 'matplotlib.pyplot' not in sys.modules; assert 'sklearn.linear_model' not in sys.modules"
        process = subprocess.run([sys.executable, "-B", "-c", script], capture_output=True, text=True, check=False)
        self.assertEqual(process.returncode, 0, process.stderr)

    def test_html_population_and_all_methods_come_from_fixture(self):
        html = render_html(fixture(), [], {"summary.json": "../summary.json"})
        self.assertIn("<strong>4</strong> soportes", html)
        self.assertIn("<strong>2</strong> participantes", html)
        self.assertIn("C · Jerárquico", html)
        self.assertIn("50,00 %", html)
        self.assertNotIn("1.154", html)

    def test_missing_or_inconsistent_population_is_rejected(self):
        for mutation in (lambda x: x["baseline"]["metrics"].pop("n"),
                         lambda x: x["methods"][0]["metrics"].update(n=9),
                         lambda x: x["methods"][0]["per_participant"].pop("artificial_n"),
                         lambda x: x["methods"][0]["metrics"].update(FN=99),
                         lambda x: x["individuals"][0]["metrics"].update(n=99)):
            sample = fixture(); mutation(sample)
            with self.assertRaises(ValueError):
                _validate_summary(sample)

    def test_unknown_or_duplicate_method_rejected(self):
        for mutation in (lambda x: x["methods"][0].update(method="adaptive"),
                         lambda x: x["methods"].append(copy.deepcopy(x["methods"][0]))):
            sample = fixture(); mutation(sample)
            with self.assertRaises(ValueError):
                _validate_summary(sample)

    def test_input_text_is_escaped_and_states_remain_honest(self):
        sample = fixture(); sample["limitations"].append("<script>alert('bad')</script>")
        html = render_html(sample, [], {})
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Atribución a la señal no calculada", html)
        self.assertIn("Carlos pendiente", html)
        self.assertIn("Se conserva V3", html)
        self.assertIn("no son inferencia en directo", html)

    def test_positive_offline_eligibility_does_not_claim_operational_readiness(self):
        sample = fixture(); sample["eligible"] = ["B/joint"]
        html = render_html(sample, [], {})
        self.assertIn("B/joint", html)
        self.assertIn("no acredita un artefacto final ni su integración operativa", html)

    def test_existing_or_escaped_destination_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = root / "private/e5b-comite-expertos/run"
            run.mkdir(parents=True)
            for name in SOURCE_FILES:
                (run / name).write_text("{}")
            existing = root / "artifacts/tfg/e5b_comite_expertos/existing"
            existing.mkdir(parents=True)
            for destination in (existing, root / "private/other"):
                with self.assertRaises(ValueError):
                    _safe_paths(run, destination, root)

    def test_full_generation_preserves_sources_and_creates_only_real_figures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); run = root / "private/e5b-comite-expertos/run"
            run.mkdir(parents=True)
            for name in SOURCE_FILES:
                (run / name).write_text(json.dumps(fixture() if name == "summary.json" else {"artificial": True}), encoding="utf-8")
            original = {name: (run / name).read_bytes() for name in SOURCE_FILES}
            output = root / "artifacts/tfg/e5b_comite_expertos/derived"
            receipt = generate(run, output, root)
            self.assertEqual(len(receipt["figures"]), 11)
            self.assertEqual(receipt["new_base_inferences"], 0)
            self.assertEqual(receipt["new_calibrations"], 0)
            self.assertTrue(receipt["originals_unchanged"])
            for name in SOURCE_FILES:
                self.assertEqual((run / name).read_bytes(), original[name])

            class Links(HTMLParser):
                paths = []
                def handle_starttag(self, tag, attrs):
                    for key, value in attrs:
                        if key in ("href", "src") and not value.startswith("#"):
                            self.paths.append(value)
            parser = Links(); parser.feed((output / "informe_e5b.html").read_text())
            self.assertTrue(parser.paths)
            for link in parser.paths:
                self.assertTrue((output / link).is_file(), link)
            for figure in receipt["figures"]:
                self.assertTrue((output / (figure["stem"] + ".svg")).is_file())
                self.assertTrue((output / (figure["stem"] + ".png")).is_file())
            with self.assertRaises(ValueError):
                generate(run, output, root)


if __name__ == "__main__":
    unittest.main()
