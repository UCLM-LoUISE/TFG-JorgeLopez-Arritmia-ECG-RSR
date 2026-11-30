"""No-forward boundary and output preservation fixtures."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("e4a2_cli_fixture", ROOT / "scripts/e4a2_cadencias.py")
cli = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cli)


class BoundaryTests(unittest.TestCase):
    def test_preloaded_model_variant_is_rejected(self):
        with patch.dict(sys.modules, {"rhythm.own_model_variant": object()}):
            with self.assertRaisesRegex(RuntimeError, "clean interpreter"):
                cli.install_import_guard()

    def test_presentation_cannot_write_into_original_or_technical_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, output = root / "old", root / "new"
            figures, report = root / "figures", root / "report.md"
            cli.validate_presentation_paths(source, output, figures, report)
            for bad_figures, bad_report in ((source / "newfigs", report),
                    (figures, source / "newreport.md"), (output / "figures", report),
                    (figures, output / "report.md"),
                    (ROOT / "artifacts/tfg/latencia_afib_e4/newfigs", report)):
                with self.assertRaises(ValueError):
                    cli.validate_presentation_paths(source, output, bad_figures, bad_report)

    def test_plan_receipt_and_completed_analysis_are_bound(self):
        with tempfile.TemporaryDirectory() as folder:
            output, source = Path(folder), Path(folder) / "source"
            plan = {"context_seconds": 10, "strides_seconds": [10, 8, 7, 5, 2, 1],
                    "phase": 0, "new_model_operation_budget": 0, "new_checkpoint_load_budget": 0,
                    "queue_capacity": 8, "client_timeout_seconds": 8, "rpc_timeout_seconds": 30,
                    "parity_atol": 1e-9, "parity_rtol": 1e-12,
                    "source_dir": str(source), "output_dir": str(output),
                    "selection": ["fixture"], "annotations": {},
                    "sources": {"selection": ["fixture"], "annotations": {}}}
            cli.write_new(output / "plan.json", plan)
            digest = cli.sha(output / "plan.json")
            cli.write_new(output / "plan-receipt.json", {"plan_sha256": digest})
            self.assertEqual(cli.read_verified_plan(source, output), (plan, digest))
            cli.write_new(output / "evaluation.json", {"fixture": True})
            cli.write_new(output / "analysis-completed.json", {
                "plan_sha256": "another-plan", "evaluation_sha256": cli.sha(output / "evaluation.json")})
            with self.assertRaisesRegex(ValueError, "another plan"):
                cli.checked_completion(source, output)
            with (output / "plan.json").open("a") as stream:
                stream.write(" ")
            with self.assertRaisesRegex(ValueError, "receipt"):
                cli.read_verified_plan(source, output)

    def test_model_and_signal_imports_are_blocked_before_loading(self):
        program = """
import sys
sys.path.insert(0, 'scripts')
from e4a2_cadencias import install_import_guard
install_import_guard()
for name in ('torch', 'tensorflow', 'wfdb', 'rhythm.own_model', 'rhythm.own_preparation', 'rhythm.e4_runtime', 'rhythm.e4_sources'):
    try:
        __import__(name)
    except ImportError as error:
        assert 'E4-A2 forbids' in str(error), str(error)
    else:
        raise AssertionError(name)
from rhythm.e4a2_evaluation import planned_windows
assert not any(n == 'torch' or n.startswith('torch.') for n in sys.modules)
"""
        subprocess.run([sys.executable, "-B", "-c", program], cwd=ROOT, check=True)

    def test_output_cannot_overlap_source(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source"
            source.mkdir()
            for invalid in (source, source / "child", Path(folder)):
                with self.assertRaises(ValueError):
                    cli.validate_paths(source, invalid)
            cli.validate_paths(source, Path(folder) / "independent")

    def test_new_outputs_refuse_overwrite_and_nonfinite_values(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "result.json"
            cli.write_new(path, {"retained": True})
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                cli.write_new(path, {"retained": False})
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(ValueError):
                cli.write_new(Path(folder) / "nonfinite.json", {"delay": float("inf")})


if __name__ == "__main__":
    unittest.main()
