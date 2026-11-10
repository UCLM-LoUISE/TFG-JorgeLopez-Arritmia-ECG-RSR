"""Synthetic signals/models only; no trained checkpoint or reserved test reads."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

from rhythm.e5c_committee import EXPERTS, combine_votes
from rhythm import e5c_worker as worker


def window(values=None):
    values = [float(i % 17) / 200 for i in range(3600)] if values is None else values
    source = "mitbih_original/1.0.0/100"
    return {"contract_version": "ecg_signal_inference/1.0.0", "execution_id": "execution", "window_id": "window",
        "source_ref": source, "signal_epoch_id": source + "/epoch/0", "clock_id": source + "/clock/source-index",
        "channel_ref": "MLII", "start_tick": 0, "end_tick": 3600, "decision_time": 3600,
        "window_policy_ref": "window-policy", "temporal_policy_ref": "temporal-policy",
        "window_policy": {"duration_ticks": 3600, "stride_ticks": 3600},
        "identity": {"source_type": "annotated_reference", "source_id": source,
                     "record_id": "100", "group_id": "mitdb_subject_100"}, "split": "train",
        "channel": {"channel_id": "MLII", "name": "MLII", "unit": "mV", "index": 0},
        "timebase": {"clock_id": source + "/clock/source-index", "ticks_per_second": 360,
                     "grid_origin_tick": 0, "uniform_period_ticks": 1},
        "availability": "ready", "technical_quality": {"status": "pass"}, "continuity_events": [],
        "samples": {"values": list(values), "source_indices": list(range(3600)), "time_ticks": list(range(3600))},
        "X": list(values), "raw_sample_count": 3600, "prepared_sample_count": 3600,
        "preparation_ref": None, "representation_ref": None}


class FakeModel(torch.nn.Module):
    def __init__(self, action=None):
        super().__init__()
        self.register_buffer("synthetic_state", torch.tensor([0.0]))
        self.action, self.calls = action, 0
        self.eval()

    def forward(self, tensor):
        self.calls += 1
        if self.action:
            self.action(tensor)
        return torch.tensor([[1.0, 2.0]], dtype=torch.float32)


class FakeBudget:
    protocol_sha256 = "synthetic-budget"

    def __init__(self):
        self.events = []

    def reserve(self, op, metadata, hashes):
        self.events.append(("reserve", len(hashes)))

    def invoking_member(self, op, checksum):
        self.events.append(("invoke", checksum))

    def finish(self, op, status):
        self.events.append(("finish", status))


def artificial_resident(root):
    resident = worker.CommitteeResident.__new__(worker.CommitteeResident)
    resident.root = root
    resident.np, resident.torch = np, torch
    resident.budget, resident.seen = FakeBudget(), set()
    keys = ("C1_42", "C1_43", "C1_44", "C2_42", "FCN_42", "TCN")
    resident.checkpoints = [{"id": key, "path": key, "sha256": hashlib.sha256(key.encode()).hexdigest()} for key in keys]
    resident.models = {key: FakeModel() for key in keys}
    resident.original_states = {key: {k: v.clone() for k, v in model.state_dict().items()} for key, model in resident.models.items()}
    resident.policy = {"weights": dict(zip(EXPERTS, (.4, .3, .2, .1))), "experts": []}
    for name in EXPERTS:
        members = resident.checkpoints[:3] if name == "V3" else [r for r in resident.checkpoints if r["id"] == name]
        resident.policy["experts"].append({"id": name, "family": name.split("_")[0], "checkpoints": members,
            "preparation": "synthetic-preparation", "weight": resident.policy["weights"][name]})
    resident.check_authority = lambda: None
    arrays = {key: np.ones((1, 3600, 1), dtype=np.float32) for key in ("own", "FCN_42", "TCN")}
    metadata = {key: {"version": "synthetic", "sha256": "a" * 64, "tensor_sha256": "b" * 64} for key in arrays}
    resident.prepare = lambda raw, request: (arrays, metadata)
    return resident


class WorkerInputTests(unittest.TestCase):
    def test_native_logits_not_rounded_softmax(self):
        self.assertEqual(worker.native_prediction([0.0, 1e-10], [.5, .5]), "AFIB")
        self.assertEqual(worker.native_prediction([1.0, 1.0], [.5, .5]), "N")

    def test_valid_physical_contract(self):
        self.assertEqual(worker.validate_window(window())["end_tick"], 3600)

    def test_reference_rejected_at_every_depth(self):
        for key in ("annotations", "expected", "reference", "truth", "target_class"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "reference_is_not_input"):
                request = window()
                request["identity"][key] = "AFIB"
                worker.validate_window(request)

    def test_original_samples_projection_required(self):
        request = window()
        request["X"][0] += .1
        with self.assertRaisesRegex(ValueError, "raw_projection"):
            worker.validate_window(request)

    def test_other_cadence_rejected(self):
        request = window()
        request["window_policy"]["stride_ticks"] = 1800
        with self.assertRaisesRegex(ValueError, "temporal_policy"):
            worker.validate_window(request)

    def test_short_context_rejected(self):
        request = window()
        request["start_tick"] = 1800
        with self.assertRaises(ValueError):
            worker.validate_window(request)

    def test_source_tick_mismatch_rejected(self):
        request = window()
        request["samples"]["time_ticks"][8] += 1
        with self.assertRaisesRegex(ValueError, "original_ticks"):
            worker.validate_window(request)

    def test_reserved_identity_rejected_before_reader(self):
        request = window()
        request["identity"]["record_id"] = "101"
        with self.assertRaises(PermissionError):
            worker.validate_window(request)

    def test_filtered_input_rejected(self):
        request = window()
        request["preparation_ref"] = "display-filter"
        with self.assertRaisesRegex(ValueError, "raw_signal"):
            worker.validate_window(request)

    def test_cannot_load_another_policy(self):
        with self.assertRaisesRegex(ValueError, "unapproved_policy"):
            worker.CommitteeResident(Path("/tmp"), "other.json", "0" * 64)


class WorkerFileTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / "ok.txt").write_text("frozen")

    def test_byte_hash_validation(self):
        data = worker.read_pinned(self.root, "ok.txt", hashlib.sha256(b"frozen").hexdigest())
        self.assertEqual(data, b"frozen")
        with self.assertRaisesRegex(ValueError, "artifact_hash"):
            worker.read_pinned(self.root, "ok.txt", "0" * 64)

    def test_traversal_rejected(self):
        with self.assertRaises(ValueError):
            worker.read_pinned(self.root, "../ok.txt")

    def test_parent_symlink_rejected(self):
        (self.root / "linked").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(OSError):
            worker.read_pinned(self.root, "linked/ok.txt")

    def test_fifo_rejected_without_blocking(self):
        os.mkfifo(self.root / "fifo")
        with self.assertRaisesRegex(ValueError, "artifact_type"):
            worker.read_pinned(self.root, "fifo")

    def test_receipt_exclusive_and_hash_matches(self):
        receipt = worker.save_receipt(self.root, "session", "operation", {"synthetic": True})
        raw = (self.root / receipt["receipt_ref"]).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), receipt["sha256"])
        with self.assertRaises(FileExistsError):
            worker.save_receipt(self.root, "session", "operation", {"synthetic": False})

    def test_receipt_symlink_parent_rejected(self):
        (self.root / "private").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(OSError):
            worker.save_receipt(self.root, "session", "operation", {})

    def test_foreign_stop_path_rejected(self):
        resident = artificial_resident(self.root)
        with self.assertRaisesRegex(ValueError, "stop_path"):
            resident.check_stop("session", "foreign/STOP")


class WorkerExecutionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.resident = artificial_resident(self.root)
        self.read_patch = patch.object(worker, "read_pinned", return_value=b"")
        self.source_patch = patch.object(worker, "read_native_support", return_value=(np.ones(3600), {"synthetic": True}))
        self.read_patch.start()
        self.source_patch.start()
        self.addCleanup(self.read_patch.stop)
        self.addCleanup(self.source_patch.stop)

    def execute(self):
        return self.resident.predict(window(), "session", "request")

    def test_six_real_calls_in_artificial_models_and_durable_receipt(self):
        result = self.execute()
        self.assertEqual(sum(model.calls for model in self.resident.models.values()), 6)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(result["execution_receipt"]["checkpoint_forwards"], 6)
        self.assertEqual(self.resident.budget.events[0], ("reserve", 6))
        self.assertEqual(self.resident.budget.events[-1], ("finish", "COMPLETED"))
        self.assertEqual(len([e for e in self.resident.budget.events if e[0] == "invoke"]), 6)
        self.assertTrue((self.root / result["execution_receipt"]["receipt_ref"]).is_file())
        self.assertEqual(len(result["experts"]), 4)
        self.assertEqual(len(result["experts"][0]["members"]), 3)

    def test_partial_failure_is_not_a_smaller_ensemble(self):
        self.resident.models["TCN"].action = lambda _: (_ for _ in ()).throw(RuntimeError("synthetic failure"))
        result = self.execute()
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertIsNone(result["result"]["predicted_class"])
        self.assertEqual(result["opinions"]["unavailable"], 1)
        self.assertEqual(result["experts"][-1]["weight"], .1)
        self.assertIsNone(result["experts"][-1]["native_score"])
        self.assertAlmostEqual(result["result"]["afib_mass"], .9)
        self.assertEqual(result["execution_receipt"]["checkpoint_forwards"], 6)

    def test_model_failure_still_consumes_attempt(self):
        self.resident.models["C1_42"].action = lambda _: (_ for _ in ()).throw(RuntimeError("first failure"))
        result = self.execute()
        self.assertEqual(result["execution_receipt"]["checkpoint_forwards"], 1)
        self.assertEqual(result["execution_receipt"]["checkpoint_calls_reserved"], 6)
        self.assertEqual(self.resident.budget.events[-1], ("finish", "FAILED"))

    def test_stop_before_admission_invokes_zero_models(self):
        stop = self.root / worker.STOP_DIRECTORY / "session" / "STOP"
        stop.parent.mkdir(parents=True)
        stop.touch()
        with self.assertRaises(InterruptedError):
            self.execute()
        self.assertEqual(sum(model.calls for model in self.resident.models.values()), 0)
        self.assertEqual(self.resident.budget.events, [])

    def test_stop_between_members_cancels_without_finishing(self):
        def stop(_):
            path = self.root / worker.STOP_DIRECTORY / "session" / "STOP"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.resident.models["C1_42"].action = stop
        result = self.execute()
        self.assertEqual(result["execution_receipt"]["checkpoint_forwards"], 1)
        self.assertEqual(result["execution_receipt"]["status"], "CANCELLED")
        self.assertEqual(result["opinions"]["unavailable"], 4)

    def test_stop_after_last_forward_invalidates_all_published_opinions(self):
        def stop(_):
            path = self.root / worker.STOP_DIRECTORY / "session" / "STOP"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.resident.models["TCN"].action = stop
        result = self.execute()
        self.assertEqual(result["execution_receipt"]["checkpoint_forwards"], 6)
        self.assertEqual(result["opinions"]["unavailable"], 4)
        self.assertIsNone(result["result"]["predicted_class"])

    def test_duplicated_request_cannot_invoke_again(self):
        self.execute()
        with self.assertRaisesRegex(ValueError, "duplicate_request"):
            self.execute()
        self.assertEqual(sum(model.calls for model in self.resident.models.values()), 6)

    def test_restart_cannot_repeat_persistently_reserved_request(self):
        self.execute()
        restarted = artificial_resident(self.root)
        # No verification ledger: runtime reservation alone still prevents reuse.
        restarted.budget = None
        with self.assertRaises(FileExistsError):
            restarted.predict(window(), "session", "request")
        self.assertEqual(sum(model.calls for model in restarted.models.values()), 0)

    def test_input_tensor_mutation_rejected(self):
        self.resident.models["C1_42"].action = lambda x: x.add_(1)
        result = self.execute()
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["execution_receipt"]["checkpoint_forwards"], 1)

    def test_changed_weights_rejected_before_invocation(self):
        self.resident.models["C1_42"].synthetic_state.add_(1)
        result = self.execute()
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["execution_receipt"]["checkpoint_forwards"], 0)


class LoadWithoutForwardTests(unittest.TestCase):
    def test_loading_six_synthetic_models_does_not_run_them(self):
        from contextlib import ExitStack
        from rhythm.own_preparation import preparation_hash
        with tempfile.TemporaryDirectory() as directory:
            template = artificial_resident(Path(directory))
            normalizer = {"method": "train_global_zscore_v1", "mu": 0.0, "sigma": 1.0, "n": 3600,
                "window_count": 1, "window_samples": 3600, "ddof": 0, "epsilon": 1e-8,
                "dtype_accumulation": "float64", "dtype_output": "float32"}
            config = {"family": "TCN", "config_hash": "synthetic", "architecture": {"blocks": 10}}
            policy = {**template.policy, "schema": "e5c_committee_policy/1", "policy_id": worker.POLICY_ID,
                "expert_order": list(EXPERTS), "fit_participants": list(worker.P), "v3_threshold": worker.V3_THRESHOLD,
                "calibration": None, "normalizer_path": "normalizer.json", "tcn_config_path": "tcn.json",
                "model_metadata_hashes": {"normalizer.json": "synthetic", "tcn.json": "synthetic"}}
            def read(_root, relative, *_args):
                if relative == worker.POLICY_PATH:
                    return json.dumps(policy).encode()
                if relative == "normalizer.json":
                    return json.dumps(normalizer).encode()
                if relative == "tcn.json":
                    return json.dumps(config).encode()
                return relative.encode()
            def synthetic_checkpoint(blob, **_kwargs):
                key = blob.getvalue().decode()
                result = {"state_dict": {"synthetic_state": torch.tensor([0.0])}}
                if key.startswith(("C1_", "C2_")):
                    family, seed = key.split("_")
                    result.update(schema="own_nafib_checkpoint/1.0.0", configuration=family, seed=int(seed),
                                  preparation_sha256=preparation_hash())
                elif key == "FCN_42":
                    result.update(normalizer=normalizer, epoch=14)
                else:
                    result.update(family="TCN", fixture=False, architecture=config["architecture"],
                                  config_hash="synthetic", window_samples=3600)
                return result
            created = []
            def model(*_args, **_kwargs):
                created.append(FakeModel())
                return created[-1]
            with ExitStack() as stack:
                stack.enter_context(patch.object(worker, "read_pinned", side_effect=read))
                stack.enter_context(patch("torch.load", side_effect=synthetic_checkpoint))
                stack.enter_context(patch("rhythm.own_model.OwnRhythmNet", side_effect=model))
                stack.enter_context(patch("rhythm.fcn_model.FCN", side_effect=model))
                stack.enter_context(patch("rhythm.sequence_models.build_model", side_effect=model))
                stack.enter_context(patch("rhythm.e5c_budget.from_environment", return_value=None))
                resident = worker.CommitteeResident(directory)
            self.assertEqual(len(resident.models), 6)
            self.assertEqual(len(created), 6)
            self.assertEqual(sum(m.calls for m in created), 0)


class PhysicalVerificationTests(unittest.TestCase):
    def setUp(self):
        import wfdb
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        raw = self.root / "raw"
        raw.mkdir()
        signal = np.column_stack([1024 + np.arange(7200) % 17, 1024 + np.arange(7200) % 13])
        wfdb.wrsamp("100", fs=360, units=["mV", "mV"], sig_name=["MLII", "V5"], d_signal=signal,
            fmt=["212", "212"], adc_gain=[200, 200], baseline=[1024, 1024], write_dir=str(raw))
        record = {"record_id": "100", "group_id": "mitdb_subject_100", "split": "train", "fs_hz": 360,
                  "samples_per_channel": 7200, "channels": [dict(index=i, name=name, unit="mV", gain=200, baseline=1024)
                      for i, name in enumerate(("MLII", "V5"))],
                  "source_sha256": {ext: hashlib.sha256((raw / f"100.{ext}").read_bytes()).hexdigest() for ext in ("hea", "dat")}}
        ctx = {"catalogHash": "synthetic-catalog", "catalog": {"raw_relative_path": "raw", "records": [record]}}
        grant = {"records": [{"record_id": "100", "split": "train", "channels": [0, 1],
                             "start_tick": 0, "end_tick": 7200, "amplitudes": True, "annotations": False}]}
        self.authority = patch("rhythm.mitbih_library.read_authority", return_value=(ctx, grant, "synthetic-grant"))
        self.authority.start()
        self.addCleanup(self.authority.stop)

    def test_verified_raw_matches_without_annotation_file(self):
        values, receipt = worker.read_native_support(self.root, window())
        self.assertEqual(len(values), 3600)
        self.assertFalse(receipt["annotations_read"])
        self.assertFalse((self.root / "raw/100.atr").exists())

    def test_changed_raw_hash_rejected(self):
        with (self.root / "raw/100.dat").open("ab") as f:
            f.write(b"changed")
        with self.assertRaisesRegex(ValueError, "artifact_hash"):
            worker.read_native_support(self.root, window())

    def test_input_amplitudes_must_match_file(self):
        request = window()
        request["X"][0] = request["samples"]["values"][0] = 0.25
        with self.assertRaisesRegex(ValueError, "physical_amplitudes_mismatch"):
            worker.read_native_support(self.root, request)


if __name__ == "__main__":
    unittest.main()
