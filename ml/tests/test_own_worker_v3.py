"""Three initialized artificial networks only; no trained weights or raw datasets."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rhythm.own_model import OwnRhythmNet
from rhythm.own_preparation import prepare_window, preparation_hash
from rhythm.own_worker import sha
from rhythm.own_worker_v3 import (OwnResidentV3, MODEL_ID, VERSION, SERVICE_REVISION, SELECTED,
    SCIENTIFIC_PROTOCOL, V1_PROTOCOL, V1_PREREGISTRATION, PREREGISTRATION, ANALYSIS,
    SCIENTIFIC_FILES, REQUIRED_IMPLEMENTATION, EPOCHS, SEEDS, POLICY, STOP, validate_manifest,
    decide_members, scientific_metadata)
from rhythm.own_sessions_v3 import DIRECTORY, now_ms
from rhythm.own_export_v3 import export
from test_own_worker_v2 import valid_window

ROOT = Path(__file__).resolve().parents[2]


def put(root, relative, value):
    target = root / relative; target.parent.mkdir(parents=True, exist_ok=True)
    content = value if isinstance(value, bytes) else json.dumps(value, allow_nan=False).encode()
    target.write_bytes(content)
    return sha(content)


def fixture_root(root):
    implementation = {}
    for relative in REQUIRED_IMPLEMENTATION:
        implementation[relative] = put(root, relative, (ROOT / relative).read_bytes())
    old_config_hash = put(root, V1_PROTOCOL, (ROOT / V1_PROTOCOL).read_bytes())
    original = json.loads((ROOT / V1_PREREGISTRATION).read_text())
    put(root, V1_PREREGISTRATION, original)
    config = json.loads((ROOT / SCIENTIFIC_PROTOCOL).read_text())
    for member, seed, epoch in zip(config["members"], SEEDS, EPOCHS):
        torch.manual_seed(seed)
        target = root / member["checkpoint_path"]; target.parent.mkdir(parents=True, exist_ok=True)
        torch.save({"schema":"own_nafib_checkpoint/1.0.0", "campaign_id":"own-nafib-20261030-v1",
            "configuration":"C1", "seed":seed, "epoch":epoch,
            "config_sha256":old_config_hash, "implementation":{key:implementation[key] for key in SCIENTIFIC_FILES},
            "preparation_sha256":preparation_hash(), "state_dict":OwnRhythmNet("C1").state_dict()}, target)
        member["checkpoint_sha256"] = sha(target.read_bytes())
        metadata = json.loads((ROOT / member["selection_metadata"]).read_text())
        metadata["checkpoint_sha256"] = member["checkpoint_sha256"]
        member["selection_metadata_sha256"] = put(root, member["selection_metadata"], metadata)
    config_hash = put(root, SCIENTIFIC_PROTOCOL, config)
    prereg_hash = put(root, PREREGISTRATION, {"artificial_fixture":True})
    summary = json.loads((ROOT / ANALYSIS / "summary.json").read_text())
    summary["preregistration_sha256"] = prereg_hash
    summary_hash = put(root, ANALYSIS + "/summary.json", summary)
    artifacts_hash = put(root, ANALYSIS + "/artifacts.json", {"preregistration_sha256":prereg_hash,
        "artifacts":{"summary.json":summary_hash},
        "inputs":{"config":{"path":SCIENTIFIC_PROTOCOL,"sha256":config_hash}}})
    put(root, ANALYSIS + "/COMPLETED.json", {"status":"COMPLETED","preregistration_sha256":prereg_hash,
                                            "artifacts_sha256":artifacts_hash})
    info = export(root)
    return json.loads((root / SELECTED).read_text()), info["manifest_sha256"]


def scope_for(window, duration=20):
    frequency = window["timebase"]["ticks_per_second"]
    scope = {key:window[key] for key in ("source_ref","signal_epoch_id","clock_id","channel_ref","execution_id")}
    scope.update(source_type=window["identity"]["source_type"], start_tick=window["start_tick"],
        end_tick=window["start_tick"]+duration*frequency, ticks_per_second=frequency,
        max_windows=duration//10, expires_at_unix_ms=now_ms()+60000, purpose="verification")
    if scope["source_type"] == "annotated_reference":
        scope["record_id"] = window["identity"]["record_id"]
    return scope


class WorkerV3Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="own-v3-artificial-"); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest, self.hash = fixture_root(self.root)

    def resident(self):
        return OwnResidentV3(self.root, SELECTED, self.hash)

    def start(self, resident, window):
        sid = uuid.uuid4().hex
        state = resident.start_session(sid, scope_for(window))
        self.assertEqual(state["member_forwards"], 0)
        return sid

    def run_window(self, resident, window, sid=None):
        return resident.predict(window, sid or self.start(resident, window), uuid.uuid4().hex)

    def test_loading_has_zero_forwards_and_metadata_export_is_exclusive(self):
        with patch.object(OwnRhythmNet, "forward", side_effect=AssertionError("load must not forward")):
            resident = self.resident()
        self.assertEqual(len(resident.models), 3)
        self.assertEqual(resident.active_sessions, set())
        before = (self.root / SELECTED).read_bytes()
        with self.assertRaises(FileExistsError):
            export(self.root)
        self.assertEqual((self.root / SELECTED).read_bytes(), before)
        self.assertIsNone(self.manifest["scientific_origin"]["selected_policy"])

    def test_both_sources_prepare_once_identical_tensor_frozen_states_exact_formula(self):
        resident = self.resident()
        for adc in (False, True):
            window = valid_window(adc); before = deepcopy(window)
            expected = prepare_window(window)
            observed = []
            hooks = [model.register_forward_pre_hook(lambda model, args: observed.append(args[0])) for model in resident.models]
            try:
                with patch.object(resident, "prepare", wraps=resident.prepare) as prepare:
                    result = self.run_window(resident, window)
                    self.assertEqual(prepare.call_count, 1)
            finally:
                for hook in hooks: hook.remove()
            self.assertEqual(result["status"], "COMPLETED", result)
            self.assertEqual(len(observed), 3)
            self.assertTrue(all(tensor is observed[0] for tensor in observed))
            self.assertTrue(torch.equal(observed[0], torch.from_numpy(expected.tensor.copy()[None])))
            self.assertEqual(result["tensor_sha256"], expected.tensor_sha256)
            self.assertEqual(result["member_forwards"], 3)
            self.assertEqual(result["decision_certificate"], decide_members(result["members"], resident.policy)["decision_certificate"])
            self.assertTrue(all(member["tensor_sha256"] == expected.tensor_sha256 for member in result["members"]))
            self.assertEqual(result["preparation"]["raw_preserved"], True)
            self.assertNotIn("logits", result)
            self.assertEqual(window, before)

    def test_missing_changed_weights_policy_and_promotion_rejected(self):
        original = (self.root / POLICY).read_bytes()
        (self.root / POLICY).write_bytes(original+b" ")
        with self.assertRaisesRegex(ValueError,"policy_artifact"):
            self.resident()
        (self.root / POLICY).write_bytes(original)
        path = self.root / self.manifest["members"][1]["checkpoint_path"]
        path.unlink()
        with self.assertRaises((ValueError,FileNotFoundError)):
            self.resident()
        changed = {**self.manifest,"scientific_freeze":"APPROVED"}
        changed_hash = put(self.root, SELECTED, changed)
        with self.assertRaisesRegex(ValueError,"manifest_identity"):
            validate_manifest(self.root, SELECTED, changed_hash)

    def test_failed_member_consumes_and_no_fallback_or_restart_resume(self):
        resident = self.resident(); window = valid_window(); sid = self.start(resident,window)
        with patch.object(resident.models[1], "forward", side_effect=RuntimeError("artificial_failure")), \
             patch.object(resident.models[2], "forward", side_effect=AssertionError("must not run")):
            result = self.run_window(resident,window,sid)
        self.assertEqual(result["status"],"UNAVAILABLE")
        self.assertEqual(result["member_forwards"],2)
        self.assertEqual(result["session"]["member_forwards"],2)
        self.assertEqual(result["session"]["running_operations"],0)
        self.assertNotIn("predicted_class",result); self.assertNotIn("ensemble_score",result)
        restarted = self.resident()
        self.assertEqual(restarted.sessions.state(sid)["member_forwards"],2)
        result = self.run_window(restarted,window,sid)
        self.assertEqual(result["member_forwards"],0)
        self.assertIn("not_started",result["reason"])
        fresh = self.run_window(restarted,window)
        self.assertEqual(fresh["status"],"COMPLETED")
        self.assertEqual(restarted.sessions.state(sid)["member_forwards"],2)

    def test_stop_during_first_member_blocks_second_and_prediction(self):
        resident = self.resident(); window=valid_window(); sid=self.start(resident,window)
        original = resident.models[0].forward
        def forward_then_stop(tensor):
            output = original(tensor)
            (self.root / DIRECTORY / sid / "STOP").write_text("fixture stop")
            return output
        with patch.object(resident.models[0],"forward",side_effect=forward_then_stop), \
             patch.object(resident.models[1],"forward",side_effect=AssertionError("must not run")):
            result=self.run_window(resident,window,sid)
        self.assertEqual(result["status"],"UNAVAILABLE")
        self.assertEqual(result["member_forwards"],1)
        self.assertIn("stopped",result["reason"])
        self.assertNotIn("scores",result)

    def test_quality_rejection_retains_reason_and_identity_without_forward(self):
        resident=self.resident(); window=valid_window(True)
        window["samples"]["values"]=[500.0]*len(window["X"]); window["X"]=window["samples"]["values"].copy()
        with patch.object(resident.models[0],"forward",side_effect=AssertionError("must not run")):
            result=self.run_window(resident,window)
        self.assertEqual(result["status"],"UNAVAILABLE")
        self.assertEqual(result["member_forwards"],0)
        self.assertIn("constant",result["reason"])
        self.assertEqual(result["preparation_sha256"],preparation_hash())
        self.assertNotIn("predicted_class",result)

    def test_reserved_reference_clock_and_session_source_rejected_without_forward(self):
        resident=self.resident(); original=valid_window(); sid=self.start(resident,original)
        for mutate in (lambda w:w["identity"].update(record_id="101"),lambda w:w.update(expected="N"),
                       lambda w:w.update(annotations={}),lambda w:w["timebase"].update(grid_origin_tick=1),
                       lambda w:w.update(execution_id="another")):
            window=deepcopy(original); mutate(window)
            with patch.object(resident.models[0],"forward",side_effect=AssertionError("must not run")):
                result=self.run_window(resident,window,sid)
            self.assertEqual(result["status"],"UNAVAILABLE")
            self.assertEqual(result["member_forwards"],0)
        self.assertEqual(resident.sessions.state(sid)["member_forwards"],0)

    def test_nonfinite_member_is_not_normal_and_consumed_once(self):
        resident=self.resident(); window=valid_window()
        with patch.object(resident.models[0],"forward",return_value=torch.tensor([[float('nan'),0.0]])):
            result=self.run_window(resident,window)
        self.assertEqual(result["member_forwards"],1)
        self.assertEqual(result["status"],"UNAVAILABLE")
        self.assertNotIn("predicted_class",result)

    def test_concurrency_and_duplicate_support_cannot_start_extra_forwards(self):
        resident=self.resident(); window=valid_window(); sid=self.start(resident,window)
        with resident.sessions.execution_lock():
            result=self.run_window(resident,window,sid)
        self.assertEqual(result["reason"],"own_v3_worker_busy")
        self.assertEqual(result["member_forwards"],0)
        first=self.run_window(resident,window,sid)
        self.assertEqual(first["status"],"COMPLETED")
        renamed=deepcopy(window); renamed["window_id"]="other-display-id"
        result=self.run_window(resident,renamed,sid)
        self.assertEqual(result["member_forwards"],0)
        self.assertEqual(resident.sessions.state(sid)["member_forwards"],3)

    def test_model_state_change_and_stop_during_load_fail_closed(self):
        resident=self.resident(); window=valid_window()
        with torch.no_grad():
            next(resident.models[0].parameters()).add_(1)
        result=self.run_window(resident,window)
        self.assertEqual(result["member_forwards"],0)
        self.assertEqual(result["reason"],"own_v3_model_state_changed")
        original=torch.load
        def load_and_stop(*args,**kwargs):
            data=original(*args,**kwargs); (self.root/STOP).write_text("fixture stop"); return data
        with patch("torch.load",side_effect=load_and_stop), self.assertRaises(PermissionError):
            self.resident()


if __name__ == "__main__":
    unittest.main()
