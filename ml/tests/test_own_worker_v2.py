"""v2 serving contract using initialized artificial weights, never real data."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rhythm.own_budget_v2 import DurableBudget, BudgetError
from rhythm.own_decision_v2 import create_policy, serialize_policy, policy_file_sha256, decide
from rhythm.own_preparation import prepare_window
from rhythm.own_worker_v2 import (OwnResidentV2, validate_manifest, validate_window,
    CAMPAIGN, MODEL_ID, VERSION, SERVICE_REVISION, PROTOCOL, SELECTED,
    STOP, BUDGET_DIRECTORY, PREREGISTRATION, REQUIRED_IMPLEMENTATION)
from test_own_worker import fixture_root as fixture_v1_root, window_fixture
from test_own_decision_v2 import policy_window, rehash

ROOT = Path(__file__).resolve().parents[2]
digest = lambda value: hashlib.sha256(value).hexdigest()


def fixture_root(root):
    original, _ = fixture_v1_root(root)
    implementation = {}
    for relative in REQUIRED_IMPLEMENTATION:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        content = (ROOT / relative).read_bytes()
        target.write_bytes(content)
        implementation[relative] = digest(content)
    protocol = json.loads((ROOT / PROTOCOL).read_text())
    protocol["baseline"].update(checkpoint_epoch=1, checkpoint_sha256=original["checkpoint_sha256"])
    protocol["budget"].update(max_evaluation_forwards=6,
                              evaluation_stages={"validation_service": 2, "archived_device": 2, "browser": 2})
    protocol_bytes = json.dumps(protocol).encode()
    (root / PROTOCOL).write_bytes(protocol_bytes)
    policy = create_policy(-0.125, policy_id="artificial-policy/v2", checkpoint_sha256=original["checkpoint_sha256"],
                           preparation_sha256=original["preparation"]["sha256"],
                           population={"partition": "artificial", "rows_sha256": "c" * 64},
                           service_revision=SERVICE_REVISION)
    policy_path = "ml/models/rhythm_v1/own_nafib_20261030_v2/decision_policy.json"
    (root / policy_path).parent.mkdir(parents=True)
    (root / policy_path).write_bytes(serialize_policy(policy))
    prereg = json.dumps({"campaign_id": CAMPAIGN, "artificial_fixture": True}).encode()
    (root / PREREGISTRATION).parent.mkdir(parents=True)
    (root / PREREGISTRATION).write_bytes(prereg)
    manifest = {**original, "schema": "own_nafib_selected/2.0.0", "campaign_id": CAMPAIGN,
                "model_id": MODEL_ID, "model_version": VERSION, "service_revision": SERVICE_REVISION,
                "implementation": implementation, "protocol_path": PROTOCOL,
                "protocol_sha256": digest(protocol_bytes), "preregistration_sha256": digest(prereg),
                "preregistration_path": PREREGISTRATION,
                "decision_policy": {"path": policy_path, "id": policy["policy_id"],
                                    "sha256": policy["sha256"], "artifact_sha256": policy_file_sha256(policy)},
                "checkpoint_origin": {"campaign_id": "own-nafib-20261030-v1", "configuration": "C1", "seed": 42,
                    "epoch": 1, "config_sha256": original["protocol_sha256"],
                    "implementation": {name: implementation[name] for name in
                                       ("ml/src/rhythm/own_model.py", "ml/src/rhythm/own_preparation.py")}}}
    data = json.dumps(manifest).encode()
    (root / SELECTED).write_bytes(data)
    budget = DurableBudget(root / BUDGET_DIRECTORY,
        {"campaign_id": CAMPAIGN, "preregistration_sha256": digest(prereg), "purpose": "evaluation"},
        protocol["budget"]["evaluation_stages"], protocol["budget"]["max_evaluation_forwards"])
    budget.initialize()
    return manifest, digest(data), budget


def valid_window(adc=False, start=0):
    window = window_fixture(adc, start)
    template = policy_window(start=start, native=not adc)
    window["window_policy"] = template["window_policy"]
    window["window_policy"].update(clock_id=window["clock_id"], signal_epoch_id=window["signal_epoch_id"])
    window["temporal_policy_ref"] = template["temporal_policy_ref"]
    window["technical_quality"]["policy_ref"] = window["window_policy"]["quality_policy_ref"]
    rehash(window)
    return window


class WorkerV2Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="own-worker-v2-artificial-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest, self.manifest_hash, self.budget = fixture_root(self.root)

    def resident(self, stage="validation_service"):
        return OwnResidentV2(self.root, SELECTED, self.manifest_hash, stage)

    def test_both_sources_share_immutable_preparation_and_single_python_decision(self):
        resident = self.resident()
        for adc in (False, True):
            window = valid_window(adc)
            before = deepcopy(window)
            expected = prepare_window(window)
            with torch.inference_mode():
                logits = resident.model(torch.from_numpy(expected.tensor.copy()[None])).tolist()[0]
            result = resident.predict(window)
            self.assertEqual(result["status"], "COMPLETED")
            self.assertEqual(result["tensor_sha256"], expected.tensor_sha256)
            self.assertEqual(result["logits"], logits)
            self.assertEqual(result["predicted_class"], decide(logits, resident.policy)["predicted_class"])
            self.assertEqual(result["decision_certificate"], decide(logits, resident.policy)["decision_certificate"])
            self.assertEqual(result["decision_policy_sha256"], self.manifest["decision_policy"]["sha256"])
            self.assertEqual(result["budget_stage"], "archived_device" if adc else "validation_service")
            self.assertEqual(result["preparation"]["raw_preserved"], True)
            self.assertEqual(window, before)
        state = self.budget.state()
        self.assertEqual(state["consumed_total"], 2)
        self.assertEqual(state["consumed_by_stage"], {"validation_service": 1, "archived_device": 1, "browser": 0})

    def test_manifest_mutation_origin_and_scientific_promotion_rejected_before_load(self):
        for key, value in (("campaign_id", "issue142-real-c142-fcn42-epoch14-v1"),
                           ("scientific_freeze", "APPROVED"), ("clinical_validated", True),
                           ("seed", 43), ("checkpoint_path", "ml/models/other/checkpoint.pt"),
                           ("service_revision", "other/v2"), ("preregistration_sha256", "bad")):
            changed = {**self.manifest, key: value}
            data = json.dumps(changed).encode()
            (self.root / SELECTED).write_bytes(data)
            with self.subTest(key=key), self.assertRaises((ValueError, PermissionError)):
                validate_manifest(self.root, SELECTED, digest(data))

    def test_policy_bytes_tamper_rejected(self):
        path = self.root / self.manifest["decision_policy"]["path"]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "policy_artifact_changed"):
            self.resident()

    def test_checkpoint_metadata_origin_mismatch_rejected(self):
        changed = deepcopy(self.manifest)
        changed["checkpoint_origin"]["implementation"]["extra"] = "a" * 64
        data = json.dumps(changed).encode()
        (self.root / SELECTED).write_bytes(data)
        with self.assertRaisesRegex(ValueError, "checkpoint_metadata"):
            OwnResidentV2(self.root, SELECTED, digest(data))

    def test_reserved_identity_reference_annotations_and_clock_mismatch_rejected(self):
        for mutate in (lambda w: w["identity"].update(record_id="101"),
                       lambda w: w.update(expected="N"), lambda w: w.update(annotations={}),
                       lambda w: w["timebase"].update(grid_origin_tick=100)):
            window = valid_window()
            mutate(window)
            with self.assertRaises((ValueError, PermissionError)):
                validate_window(window)
        self.assertEqual(self.budget.state()["consumed_total"], 0)

    def test_unavailable_preparation_consumes_no_forward_and_never_becomes_normal(self):
        resident = self.resident()
        window = valid_window(True)
        window["samples"]["values"] = [0] * len(window["X"])
        window["X"] = window["samples"]["values"].copy()
        with patch.object(resident.model, "forward", side_effect=AssertionError("must not forward")):
            result = resident.predict(window)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertFalse(result["forward_executed"])
        self.assertNotIn("predicted_class", result)
        self.assertEqual(self.budget.state()["consumed_total"], 0)

    def test_failed_forward_consumed_once_and_restart_does_not_reset(self):
        resident = self.resident()
        with patch.object(resident.model, "forward", side_effect=RuntimeError("artificial_failure")):
            with self.assertRaisesRegex(RuntimeError, "artificial_failure"):
                resident.predict(valid_window())
        state = self.budget.state()
        self.assertEqual(state["consumed_total"], 1)
        self.assertEqual(next(iter(state["reservations"].values()))["status"], "FAILED")
        restarted = self.resident()
        restarted.predict(valid_window())
        with self.assertRaises(BudgetError):
            restarted.predict(valid_window())
        self.assertEqual(self.budget.state()["consumed_total"], 2)

    def test_global_running_reservation_prevents_concurrent_forward(self):
        resident = self.resident()
        self.budget.reserve("browser", "another-operation")
        with patch.object(resident.model, "forward", side_effect=AssertionError("must not forward")):
            with self.assertRaises(BudgetError):
                resident.predict(valid_window())
        self.assertEqual(self.budget.state()["consumed_total"], 1)

    def test_budget_must_exist_and_worker_cannot_create_it(self):
        missing = self.root / "different-budget"
        with patch("rhythm.own_worker_v2.BUDGET_DIRECTORY", str(missing.relative_to(self.root))):
            with self.assertRaises((FileNotFoundError, BudgetError)):
                self.resident()
        self.assertFalse(missing.exists())

    def test_stage_control_is_trusted_and_baseline_stage_forbidden(self):
        with self.assertRaises(PermissionError):
            self.resident("baseline_cpu")
        browser = self.resident("browser")
        result = browser.predict(valid_window(True))
        self.assertEqual(result["budget_stage"], "browser")
        adc = self.resident("archived_device")
        with self.assertRaises(PermissionError):
            adc.predict(valid_window())

    def test_stop_before_load_and_after_loading_blocks_ack_or_prediction(self):
        resident = self.resident()
        stop = self.root / STOP
        stop.parent.mkdir(parents=True)
        stop.write_text("artificial stop")
        with self.assertRaises(PermissionError):
            resident.predict(valid_window())
        with self.assertRaises(PermissionError):
            self.resident()
        self.assertEqual(self.budget.state()["consumed_total"], 0)

    def test_stop_during_weight_load_is_revalidated_before_resident_available(self):
        original = torch.load
        def load_then_stop(*args, **kwargs):
            checkpoint = original(*args, **kwargs)
            stop = self.root / STOP
            stop.parent.mkdir(parents=True)
            stop.write_text("artificial stop during load")
            return checkpoint
        with patch("torch.load", side_effect=load_then_stop):
            with self.assertRaises(PermissionError):
                self.resident()
        self.assertEqual(self.budget.state()["consumed_total"], 0)

    def test_stop_during_forward_consumes_without_returning_prediction(self):
        resident = self.resident()
        original = resident.model.forward
        def forward_then_stop(tensor):
            logits = original(tensor)
            stop = self.root / STOP
            stop.parent.mkdir(parents=True)
            stop.write_text("artificial stop during forward")
            return logits
        with patch.object(resident.model, "forward", side_effect=forward_then_stop):
            with self.assertRaises(PermissionError):
                resident.predict(valid_window())
        state = self.budget.state()
        self.assertEqual(state["consumed_total"], 1)
        self.assertEqual(next(iter(state["reservations"].values()))["status"], "STOPPED")

    def test_nonfinite_outputs_and_mutated_model_state_are_not_available(self):
        resident = self.resident()
        with patch.object(resident.model, "forward", return_value=torch.tensor([[float("nan"), 0.0]])):
            with self.assertRaisesRegex(ValueError, "output_invalid"):
                resident.predict(valid_window())
        with torch.no_grad():
            next(resident.model.parameters()).add_(1)
        with self.assertRaisesRegex(ValueError, "model_state_changed"):
            resident.predict(valid_window())
        self.assertEqual([item["status"] for item in self.budget.state()["reservations"].values()], ["FAILED", "FAILED"])


if __name__ == "__main__":
    unittest.main()
