"""Artificial CPU inputs only; no original ECG or trained checkpoint is opened."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))
from rhythm import web_fcn_inputs as inputs
from rhythm.fcn_model import FCN, normalize_windows
from rhythm.web_fcn_worker import BINDING


def write(root, relative, value):
    data = json.dumps(value, sort_keys=True).encode()
    target = root / relative
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    target.write_bytes(data)
    target.chmod(0o600)
    return hashlib.sha256(data).hexdigest()


class InputTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="issue142-inputs-artificial-")
        self.root = Path(self.temporary.name)
        self.directory = "private/issue142/artificial-equivalence-v1"
        with patch.object(FCN, "forward", side_effect=AssertionError("NO_FORWARD")):
            self.delivery = inputs.manufacture(self.root, self.directory)
        self.manifest = self.delivery["manifest"]
        self.manifest_path = f"{self.directory}/manifest.json"
        self.grant_path = f"{self.directory}/authorization.json"
        self.config_path = f"{self.directory}/config.json"
        now = datetime.now(timezone.utc)
        windows = [{**{k: row[k] for k in BINDING if k != "window_id"},
                    "window_id": f"artificial-input/{row['record_id']}/{row['start_tick']}"}
                   for row in self.delivery["windows"]]
        self.grant = {"schema": "issue142_bounded_inference/1.0.0", "approved": True,
                      "operation": "bounded_fcn_equivalence", "author": "ARTIFICIAL TEST",
                      "authorization_id": "manufactured-input-test", "manifest_sha256": write(self.root, self.manifest_path, self.manifest),
                      "model_id": self.manifest["model_id"], "model_version": self.manifest["model_version"],
                      "max_forwards": 8, "routes": ["offline", "web"], "tolerances": {"atol": 0, "rtol": 0},
                      "windows": windows, "created_at": now.isoformat(), "expires_at": (now + timedelta(hours=1)).isoformat()}
        self.config = {"schema": "issue142_fcn_executor_config/1.0.0", "manifest_path": self.manifest_path,
                       "manifest_sha256": self.grant["manifest_sha256"], "authorization_path": self.grant_path,
                       "authorization_sha256": write(self.root, self.grant_path, self.grant),
                       "state_dir": f"{self.directory}/state"}
        write(self.root, self.config_path, self.config)

    def tearDown(self):
        self.temporary.cleanup()

    def update(self):
        self.config["manifest_sha256"] = write(self.root, self.manifest_path, self.manifest)
        self.grant["manifest_sha256"] = self.config["manifest_sha256"]
        self.config["authorization_sha256"] = write(self.root, self.grant_path, self.grant)
        write(self.root, self.config_path, self.config)

    def offline(self):
        return inputs.offline(self.root, self.config_path, fixture_only=True)

    def test_manufacture_has_zero_weights_no_training_no_forward(self):
        weights = torch.load(self.root / self.manifest["paths"]["checkpoint"], weights_only=True, map_location="cpu")
        for name, value in weights["state_dict"].items():
            self.assertTrue(torch.all(value == (1 if name.endswith("running_var") else 0)))
        self.assertEqual(self.delivery["provenance"]["training"], "NOT_PERFORMED")
        self.assertEqual(self.delivery["provenance"]["model_forwards"], 0)
        self.assertEqual(weights["normalizer"], inputs.normalizer())

    def test_sources_use_authentic_adapter_separate_namespace_and_context(self):
        self.assertEqual([row["record_id"] for row in self.delivery["sources"]], ["100", "203"])
        for entry in self.delivery["sources"]:
            payload = entry["payload"]
            self.assertTrue(payload["manifest"]["artificial"])
            self.assertFalse(payload["manifest"]["clinical_data"])
            self.assertIn(inputs.NAMESPACE, payload["descriptor"]["identity"]["source_id"])
            self.assertEqual(payload["descriptor"]["provenance"]["adapter_ref"], inputs.replay.ADAPTER_REF)
            self.assertEqual(payload["visible_scope"]["end_tick"], 7200)
            self.assertEqual(payload["auxiliary_scope"], {"start_tick": 7200, "end_tick": 7201, "purpose": "causal_boundary"})
            self.assertEqual(sum(len(f["signal"]["samples"]["values"]) for f in payload["fragments"]), 7201)
            self.assertFalse(payload["fragments"][-1]["reader_state"]["end_of_source"])
            self.assertNotIn("annotations", payload["fragments"][0]["signal"])

    def test_offline_independent_adapter_reads_match_web_transport_inputs(self):
        # Neither browser payload corruption nor omission affects offline reads.
        self.delivery["sources"][0]["payload"]["fragments"][0]["signal"]["samples"]["values"][0] = 999
        with patch.object(FCN, "__init__", side_effect=AssertionError("NO_MODEL")), \
             patch("torch.load", side_effect=AssertionError("NO_DESERIALIZATION")), \
             patch.object(inputs.bridge, "collect", side_effect=AssertionError("NO_WEB_COLLECT")), \
             patch.object(inputs.replay.MitBihReplayAdapter, "__init__", side_effect=AssertionError("NO_REAL_ADAPTER")):
            result = self.offline()
        self.assertEqual(len(result["windows"]), 4)
        for index, row in enumerate(result["windows"]):
            original = self.delivery["windows"][index]
            for key in ("X", "time_ticks", "source_indices", "x_sha256", "tensor_sha256", "shape", "profile"):
                self.assertEqual(row[key], original[key])
            self.assertEqual(row["window_id"], self.grant["windows"][index]["window_id"])
            self.assertEqual(row["normalizer_sha256"], self.manifest["hashes"]["transform"])
            self.assertEqual(len(row["X"]), 3600)
        self.assertEqual(result["provenance"]["model_forwards"], 0)
        self.assertFalse((self.root / self.config["state_dir"]).exists())

    def test_offline_does_not_import_torch_or_fcn_model(self):
        # A fresh process demonstrates import boundaries rather than relying on
        # this test process's already imported torch for manufactured artifacts.
        code = """import sys; from rhythm.web_fcn_inputs import offline; offline(sys.argv[1], sys.argv[2], fixture_only=True); assert 'torch' not in sys.modules; assert 'rhythm.fcn_model' not in sys.modules; print('PASS')"""
        import os
        env = {**os.environ, "PYTHONPATH": str(ROOT / "ml/src"), "PYTHONDONTWRITEBYTECODE": "1"}
        run = subprocess.run([sys.executable, "-B", "-c", code, str(self.root), self.config_path], env=env, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout.strip(), "PASS")

    def test_denial_precedes_adapter_read_or_model_loading(self):
        for mutation in (lambda: self.grant.update(approved=False), lambda: self.grant.update(revoked=True),
                         lambda: self.grant.update(expires_at="2000-01-01T00:00:00Z")):
            saved = dict(self.grant)
            mutation(); self.update()
            with patch.object(inputs, "fixture_adapter", side_effect=AssertionError("NO_READ")), \
                 patch("torch.load", side_effect=AssertionError("NO_MODEL")):
                with self.assertRaises(PermissionError): self.offline()
            self.grant = saved; self.update()

    def test_mismatched_binding_rejected_without_forward(self):
        for field, wrong in (("x_sha256", "0" * 64), ("tensor_sha256", "0" * 64),
                             ("clock_id", "other-clock"), ("source_ref", "other-source")):
            saved = self.grant["windows"][0][field]
            self.grant["windows"][0][field] = wrong; self.update()
            with self.assertRaisesRegex(PermissionError, "preregistered_input"):
                self.offline()
            self.grant["windows"][0][field] = saved; self.update()

    def test_modified_bundle_is_rejected(self):
        signal = self.root / self.manifest["fixture_bundle"]["root"] / inputs.replay.SIGNAL_BASE / "signals/100.npy"
        signal.write_bytes(b"tampered synthetic fixture")
        with self.assertRaises(ValueError): self.offline()

    def test_fixture_namespace_and_real_scope_cannot_be_relabelled(self):
        self.manifest["fixture_bundle"]["namespace"] = "mitbih_original/1.0.0"
        self.update()
        with self.assertRaisesRegex(PermissionError, "fixture_bundle_scope"): self.offline()
        with patch.object(inputs.replay.MitBihReplayAdapter, "__init__", side_effect=AssertionError("NO_REAL_READ")):
            with self.assertRaises(PermissionError):
                inputs.offline(self.root, self.config_path, fixture_only=False)

    def test_manufacture_exclusive_and_scoped(self):
        original = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.rglob("*") if p.is_file()}
        with self.assertRaises(FileExistsError): inputs.manufacture(self.root, self.directory)
        for name in ("private/other", "private/issue142/artificial-equivalence-v1/../../escape", "/tmp/outside"):
            with self.assertRaises(PermissionError): inputs.manufacture(self.root, name)
        self.assertEqual(original, {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in original})

    def test_normalizer_matches_original_arithmetic_without_fitting(self):
        values = self.delivery["windows"][0]["X"]
        for mu, sigma in ((0, 1), (0.137, 0.027), (-12.5, 1e-9)):
            transform = {**inputs.normalizer(), "mu": mu, "sigma": sigma}
            prepared = inputs.prepare_tensor(values, transform)
            expected = normalize_windows(np.asarray(values, dtype="<f8").reshape(1, 3600, 1), transform)
            self.assertEqual(prepared.tobytes(), expected.tobytes())
            self.assertEqual(prepared.dtype, np.float32)
        for changed in ({"sigma": 0}, {"window_count": 2}, {"mu": float("nan")}, {"extra": True}):
            with self.assertRaises(ValueError): inputs.prepare_tensor(values, {**inputs.normalizer(), **changed})

    def test_manufacture_never_queries_cuda(self):
        with tempfile.TemporaryDirectory(prefix="issue142-inputs-cpu-") as other:
            with patch("torch.cuda.is_available", side_effect=AssertionError("NO_CUDA")), \
                 patch("torch.cuda.init", side_effect=AssertionError("NO_CUDA")), \
                 patch.object(FCN, "forward", side_effect=AssertionError("NO_FORWARD")):
                result = inputs.manufacture(Path(other), self.directory)
            self.assertEqual(result["provenance"]["model_forwards"], 0)

    def test_request_surface_rejects_paths_and_implicit_fixture(self):
        for request in ({"mode": "offline", "config_path": self.config_path},
                        {"mode": "offline", "config_path": self.config_path, "fixture_only": "true"},
                        {"mode": "manufacture", "directory": self.directory, "record_id": "other"}):
            with self.assertRaises(PermissionError): inputs.dispatch(request, root=self.root)


if __name__ == "__main__":
    unittest.main()
