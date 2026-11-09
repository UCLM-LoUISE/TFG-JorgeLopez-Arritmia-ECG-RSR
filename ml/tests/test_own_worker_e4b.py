"""Artificial initialized members only; no trained weight or raw-signal reads."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rhythm.own_model import OwnRhythmNet
from rhythm.own_worker import sha
from rhythm.own_worker_v3 import OwnResidentV3, SELECTED
from rhythm.own_worker_e4b import OwnResidentE4B, RUNTIME_FILES, runtime_identity
from rhythm.own_sessions_v3 import DIRECTORY
from rhythm.own_temporal_v3 import CONTRACT_PATH
from test_own_worker_v3 import fixture_root, scope_for
from test_own_temporal_e4b import cadence_window, cadence_scope

ROOT = Path(__file__).resolve().parents[2]


def runtime_fixture(root):
    result = {}
    for relative in RUNTIME_FILES:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())
        result[relative] = sha(target.read_bytes())
    return result


class WorkerE4BTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="e4b-worker-artificial-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest, self.manifest_hash = fixture_root(self.root)
        self.implementation = runtime_fixture(self.root)

    def resident(self):
        return OwnResidentE4B(self.root, SELECTED, self.manifest_hash,
                              runtime_implementation=self.implementation)

    def start(self, resident, window, scope=None):
        sid = uuid.uuid4().hex
        resident.start_session(sid, scope or cadence_scope(window))
        return sid

    def predict(self, resident, window, sid=None):
        return resident.predict(window, sid or self.start(resident, window), uuid.uuid4().hex)

    def test_load_and_start_do_not_forward_and_keep_model_package_unchanged(self):
        original = (self.root / SELECTED).read_bytes()
        with patch.object(OwnRhythmNet, "forward", side_effect=AssertionError("no forward on load or start")):
            resident = self.resident()
            self.start(resident, cadence_window())
        self.assertEqual((self.root / SELECTED).read_bytes(), original)
        self.assertEqual(resident.runtime_metadata()["temporal_contract_sha256"], self.implementation[CONTRACT_PATH])
        self.assertEqual(resident.manifest["ensemble_sha256"], self.manifest["ensemble_sha256"])
        self.assertEqual(resident.policy["tau"], 0.21533401574318606)

    def test_common_windows_keep_exact_tensor_member_scores_class_and_decision(self):
        legacy = OwnResidentV3(self.root, SELECTED, self.manifest_hash)
        resident = self.resident()
        for adc, frequency in ((False, 360), (True, 1000)):
            original = cadence_window(adc, 10 * frequency, stride=10)
            sid = uuid.uuid4().hex
            legacy.start_session(sid, scope_for(original))
            before = legacy.predict(original, sid, uuid.uuid4().hex)
            shifted_policy = cadence_window(adc, 10 * frequency)
            after = self.predict(resident, shifted_policy)
            self.assertEqual(before["status"], "COMPLETED", before)
            self.assertEqual(after["status"], "COMPLETED", after)
            for key in ("tensor_sha256", "members", "ensemble_score", "scores", "predicted_class", "decision_certificate",
                        "ensemble_sha256", "decision_policy_sha256", "preparation_sha256"):
                self.assertEqual(after[key], before[key], key)

    def test_shifted_window_uses_real_original_support_three_members_and_bound_policy(self):
        resident = self.resident()
        for adc, frequency in ((False, 360), (True, 1000)):
            window = cadence_window(adc, 5 * frequency)
            result = self.predict(resident, window)
            self.assertEqual(result["status"], "COMPLETED", result)
            self.assertEqual(result["member_forwards"], 3)
            self.assertEqual(result["binding"]["start_tick"], 5 * frequency)
            self.assertEqual(result["binding"]["end_tick"], 15 * frequency)
            self.assertEqual(result["session"]["scope"]["temporal_policy_ref"], window["temporal_policy_ref"])
            self.assertEqual(result["temporal_policy_ref"], window["temporal_policy_ref"])
            self.assertEqual(result["temporal_runtime_sha256"], runtime_identity(self.root, self.implementation))

    def test_session_policy_change_and_legacy_permission_reuse_fail_before_forward(self):
        resident = self.resident()
        historical = cadence_window(stride=10)
        sid = self.start(resident, historical)
        wrong = cadence_window(start=1800)
        with patch.object(resident.models[0], "forward", side_effect=AssertionError("must not forward")):
            result = self.predict(resident, wrong, sid)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["member_forwards"], 0)
        self.assertIn("temporal_mismatch", result["reason"])
        legacy_sid = uuid.uuid4().hex
        resident.start_session(legacy_sid, scope_for(historical))
        self.assertEqual(self.predict(resident, wrong, legacy_sid)["member_forwards"], 0)

    def test_runtime_integrity_rejects_missing_changed_or_extra_files_without_model_load(self):
        for implementation in ({}, {**self.implementation, "extra.py": "a" * 64},
                               {**self.implementation, CONTRACT_PATH: "0" * 64}):
            with patch("torch.load", side_effect=AssertionError("must reject before loading weights")), self.assertRaises(ValueError):
                OwnResidentE4B(self.root, SELECTED, self.manifest_hash, runtime_implementation=implementation)
        resident = self.resident()
        window = cadence_window()
        sid = self.start(resident, window)
        changed = self.root / "ml/src/rhythm/own_temporal_v3.py"
        changed.write_bytes(changed.read_bytes() + b"\n# fixture tamper\n")
        result = self.predict(resident, window, sid)
        self.assertEqual(result["member_forwards"], 0)
        self.assertIn("runtime_changed", result["reason"])

    def test_partial_member_failure_consumes_reservations_and_never_publishes_normal(self):
        resident = self.resident()
        window = cadence_window(start=1800)
        sid = self.start(resident, window)
        with patch.object(resident.models[1], "forward", side_effect=RuntimeError("artificial_member_failure")), \
             patch.object(resident.models[2], "forward", side_effect=AssertionError("must not forward")):
            result = self.predict(resident, window, sid)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["member_forwards"], 2)
        self.assertEqual(result["session"]["member_forwards"], 2)
        self.assertEqual(result["session"]["operations"], 1)
        self.assertNotIn("predicted_class", result)
        self.assertNotIn("ensemble_score", result)

    def test_stop_during_member_remains_accessible_and_suppresses_later_members(self):
        resident = self.resident()
        window = cadence_window(start=1800)
        sid = self.start(resident, window)
        original = resident.models[0].forward
        def stop_after_first(tensor):
            result = original(tensor)
            (self.root / DIRECTORY / sid / "STOP").write_text("fixture stop")
            return result
        with patch.object(resident.models[0], "forward", side_effect=stop_after_first), \
             patch.object(resident.models[1], "forward", side_effect=AssertionError("must not forward")):
            result = self.predict(resident, window, sid)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["member_forwards"], 1)
        self.assertNotIn("predicted_class", result)
        self.assertIn("stopped", result["reason"])

    def test_restart_keeps_counts_and_does_not_resume_previous_session(self):
        resident = self.resident()
        window = cadence_window(start=1800)
        sid = self.start(resident, window)
        first = self.predict(resident, window, sid)
        self.assertEqual(first["status"], "COMPLETED")
        restarted = self.resident()
        result = self.predict(restarted, window, sid)
        self.assertEqual(result["member_forwards"], 0)
        self.assertIn("not_started", result["reason"])
        self.assertEqual(restarted.sessions.state(sid)["member_forwards"], 3)

    def test_duplicate_support_with_new_display_id_never_runs_again(self):
        resident = self.resident()
        window = cadence_window(start=1800)
        sid = self.start(resident, window)
        self.assertEqual(self.predict(resident, window, sid)["status"], "COMPLETED")
        window = deepcopy(window)
        window["window_id"] = "another-display-window"
        result = self.predict(resident, window, sid)
        self.assertEqual(result["member_forwards"], 0)
        self.assertIn("duplicate", result["reason"])
        self.assertEqual(result["session"]["operations"], 1)


if __name__ == "__main__":
    unittest.main()
