"""Artificial E4 runtime regressions; no trained checkpoints or real signals."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm import e4_runtime as e4
from rhythm.own_preparation import prepare_mitbih, preparation_hash
from rhythm.own_worker_v3 import make_policy, decide_score, TAU

ROOT = Path(__file__).resolve().parents[2]


def selection(record="108", start=0, end=10800):
    return {"record_id": record, "group_id": "mitdb_subject_201_202" if record in ("201", "202") else "mitdb_subject_" + record,
        "split": "validation" if record in ("108", "116", "118", "203", "209", "212", "217", "233") else "train",
        "channel": 0, "ticks_per_second": 360, "start_tick": start, "end_tick": end}


def row(start=0, record="108"):
    item = selection(record)
    source = "mitbih_original/1.0.0/" + record
    return {**item, "start_tick": start, "end_tick": start + 3600, "source_ref": source,
            "signal_epoch_id": source + "/epoch/0", "clock_id": source + "/clock/source-index"}


def signal():
    ticks = np.arange(3600, dtype=np.float64)
    return np.sin(ticks / 37) + .2 * np.cos(ticks / 2.1)


def put(root, name, value):
    target = root / name
    target.parent.mkdir(parents=True, exist_ok=True)
    data = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True).encode()
    target.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


class ArtificialMember(torch.nn.Module):
    """A two-logit constant fixture, not a trained C1 network."""
    def __init__(self, value):
        super().__init__()
        self.bias = torch.nn.Parameter(torch.tensor([0.0, value], dtype=torch.float32), requires_grad=False)
        self.eval()

    def forward(self, tensor):
        return self.bias[None, :] + tensor.mean() * 0


class NativePreparationTests(unittest.TestCase):
    def test_common_windows_exact_production_parity_original_time_and_unchanged_raw(self):
        values = signal()
        before = values.copy()
        for start in (0, 3600, 7200):
            request = row(start)
            actual = e4.prepare_native(request, values, np.arange(start, start + 3600), start + 3600, [selection()])
            expected = prepare_mitbih(values, window_start_tick=start)
            np.testing.assert_array_equal(actual.tensor, expected.tensor)
            self.assertEqual(actual.tensor_sha256, expected.tensor_sha256)
            self.assertEqual(actual.metadata["start_tick"], start)
            self.assertEqual(actual.metadata["production_tensor_parity"], "EXACT")
        np.testing.assert_array_equal(before, values)

    def test_shifted_native_allowed_only_in_explicit_adapter_without_rebasing(self):
        for start in (360, 720, 1080):
            actual = e4.prepare_native(row(start), signal(), np.arange(start, start + 3600), start + 3600, [selection()])
            self.assertEqual(actual.metadata["start_tick"], start)
            self.assertEqual(actual.metadata["production_tensor_parity"], "NOT_COMMON_WINDOW")
            with self.assertRaisesRegex(e4.E4Error, "production_temporal_guard"):
                e4.prepare_native(row(start), signal(), np.arange(start, start + 3600), start + 3600, [selection()], production_preparation=True)
            with self.assertRaises(ValueError):
                prepare_mitbih(signal(), window_start_tick=start)

    def test_closed_complete_original_grid_only_and_no_future_input(self):
        request = row(360)
        indices = np.arange(360, 3960)
        full = np.concatenate((signal(), np.zeros(100)))
        before = e4.prepare_native(request, full[:3600], indices, 3960, [selection()])
        full[3600:] = 1e20
        after = e4.prepare_native(request, full[:3600], indices, 3960, [selection()])
        self.assertEqual(before.tensor_sha256, after.tensor_sha256)
        for values, idx, frontier in ((full, indices, 3960), (full[:3599], indices, 3960),
                (full[:3600], indices[:-1], 3960), (full[:3600], indices + 1, 3960),
                (full[:3600], indices, 3959), (full[:3600], indices, 10801)):
            with self.subTest(frontier=frontier, count=len(values)):
                with self.assertRaises(ValueError):
                    e4.prepare_native(request, values, idx, frontier, [selection()])
        for change in ({"start_tick": 1, "end_tick": 3601}, {"end_tick": 3959}, {"channel": 1},
                {"ticks_per_second": 1000}, {"signal_epoch_id": "reset"}, {"clock_id": "different"},
                {"source_ref": "another"}, {"split": "test"}, {"group_id": "another"}, {"expected": "AFIB"}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    e4.prepare_native({**request, **change}, signal(), indices, 3960, [selection()])

    def test_scope_group_and_nonfinite_are_not_normal(self):
        for record in ("101", "102", "104", "221"):
            with self.assertRaisesRegex(e4.E4Error, "reserved_or_excluded"):
                e4.validate_selection([selection(record)])
        e4.validate_selection([selection("201"), selection("202")])
        for change in ({"group_id": "separate_202"}, {"split": "validation"}, {"channel": 1}):
            with self.assertRaises(ValueError):
                e4.validate_selection([{**selection("202"), **change}])
        for values in (np.zeros(3600), np.full(3600, float("nan")), np.full(3600, float("inf"))):
            with self.assertRaises(ValueError):
                e4.prepare_native(row(), values, np.arange(3600), 3600, [selection()])


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="e4-ledger-artificial-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.limits = {"operations": 3, "member_forwards": 9, "repeats": 1}
        self.ledger = e4.Ledger(self.root, "a" * 64, self.limits)

    def complete(self, key="window"):
        operation, _ = self.ledger.begin(key, {"tensor": "fixture"}, False)
        for seed in (42, 43, 44):
            self.ledger.reserve_member(operation, seed)
            self.ledger.finish_member(operation, seed, "COMPLETED", {})
        self.ledger.finish(operation, "COMPLETED", result={"fixture": True})
        return operation

    def test_durable_order_partial_failure_and_reopen_no_reset(self):
        operation, _ = self.ledger.begin("window", {}, False)
        with self.assertRaisesRegex(e4.E4Error, "member_order"):
            self.ledger.reserve_member(operation, 43)
        self.ledger.reserve_member(operation, 42)
        self.ledger.finish_member(operation, 42, "FAILED", {})
        with self.assertRaisesRegex(e4.E4Error, "member_order"):
            self.ledger.reserve_member(operation, 43)
        self.ledger.finish(operation, "FAILED", "fixture")
        other = e4.Ledger(self.root, "a" * 64, self.limits)
        self.assertEqual(other.stats()["member_invocations_reserved"], 1)
        self.assertEqual(other.stats()["operations_by_status"], {"FAILED": 1})
        with self.assertRaisesRegex(e4.E4Error, "ledger_freeze_changed"):
            e4.Ledger(self.root, "b" * 64, self.limits)

    def test_interrupted_member_is_retained_not_restarted_or_published(self):
        operation, _ = self.ledger.begin("window", {}, False)
        self.ledger.reserve_member(operation, 42)
        other = e4.Ledger(self.root, "a" * 64, self.limits)
        self.assertEqual(other.stats()["members_by_seed_and_status"]["42"], {"RESERVED": 1})
        with self.assertRaisesRegex(e4.E4Error, "interrupted"):
            other.begin("other", {}, False)
        with self.assertRaisesRegex(e4.E4Error, "incomplete_ensemble"):
            other.finish(operation, "COMPLETED", result={})

    def test_duplicate_is_not_a_new_forward_repeat_requires_exact_support_and_budget(self):
        self.complete()
        with self.assertRaisesRegex(e4.E4Error, "duplicate_support"):
            self.ledger.begin("window", {"tensor": "fixture"}, False)
        for key, fingerprint in (("unknown", {"tensor": "fixture"}), ("window", {"tensor": "changed"})):
            with self.assertRaisesRegex(e4.E4Error, "repeat_not_identical"):
                self.ledger.begin(key, fingerprint, True)
        operation, baseline = self.ledger.begin("window", {"tensor": "fixture"}, True)
        self.assertEqual(baseline, {"fixture": True})
        self.ledger.finish(operation, "FAILED", "fixture")
        with self.assertRaisesRegex(e4.E4Error, "repeat_budget"):
            self.ledger.begin("window", {"tensor": "fixture"}, True)
        self.assertEqual(self.ledger.stats()["operations_reserved"], 2)
        self.assertEqual(self.ledger.stats()["member_invocations_reserved"], 3)

    def test_budget_concurrency_stop_and_symlink_fail_closed(self):
        self.complete("one"); self.complete("two"); self.complete("three")
        with self.assertRaisesRegex(e4.E4Error, "budget_exhausted"):
            self.ledger.begin("four", {}, False)
        with self.ledger.execution_lock():
            with self.assertRaisesRegex(e4.E4Error, "worker_busy"):
                with self.ledger.execution_lock():
                    self.fail("parallel execution")
        (self.ledger.directory / "STOP").write_text("artificial")
        with self.assertRaisesRegex(e4.E4Error, "stopped"):
            self.ledger.begin("four", {}, False)
        with self.assertRaisesRegex(e4.E4Error, "stopped"):
            self.ledger.reserve_member("missing", 42)
        path = self.ledger.filename
        preserved = path.with_suffix(".preserved")
        path.rename(preserved); path.symlink_to(preserved)
        with self.assertRaisesRegex(e4.E4Error, "symlink"):
            self.ledger.stats()


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="e4-runtime-artificial-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.authorization = {"schema": "e4_cadence_authorization/1.0.0", "authorized": True,
            "purpose": "e4_cadence_study", "prompt_sha256": "a" * 64, "test_access": False, "training": False,
            "source": "user_request_2026-11-04", "model_id": e4.MODEL_ID,
            "selection": [selection()], "production_policy_changes": False,
            "limits": {"operations": 12, "member_forwards": 36, "repeats": 3}}
        auth_hash = put(self.root, e4.DIRECTORY + "/authorization.json", self.authorization)
        code_hash = put(self.root, "ml/src/rhythm/e4_runtime.py", (ROOT / "ml/src/rhythm/e4_runtime.py").read_bytes())
        self.freeze = {"schema": "e4_cadence_freeze/1.0.0", "files": {"ml/src/rhythm/e4_runtime.py": code_hash},
            "prompt_sha256": "a" * 64,
            "model_manifest_sha256": "b" * 64, "authority_sha256": "c" * 64,
            "experiment_authorization_sha256": auth_hash, "selection": [selection()],
            "max_operations": 12, "max_member_forwards": 36, "max_repeats": 3, "score_atol": 1e-7, "score_rtol": 1e-6}
        put(self.root, e4.DIRECTORY + "/freeze.json", self.freeze)
        self.manifest = {"ensemble_sha256": "d" * 64,
            "preparation": {"version": "own_nafib_grid360_lowpass40_window_zscore/1.0.0", "sha256": preparation_hash()},
            "members": [{"configuration": "C1", "seed": seed, "epoch": epoch, "checkpoint_sha256": str(i + 1) * 64}
                        for i, (seed, epoch) in enumerate(zip((42, 43, 44), (6, 5, 13)))]}
        self.policy = make_policy(self.manifest["ensemble_sha256"], preparation_hash())
        self.grant = {"records": [{**selection(), "amplitudes": True, "channels": [0]}]}
        self.calls = 0
        def load(manifest, blobs):
            models = [ArtificialMember(float(i)) for i in range(3)]
            return torch, models, [{key: value.clone() for key, value in model.state_dict().items()} for model in models]
        for name, replacement in (("validate_manifest", lambda *args, **kwargs: (deepcopy(self.manifest), deepcopy(self.policy), [])),
                                  ("check_stop", lambda *args: None),
                                  ("read_authority", lambda *args: ({}, deepcopy(self.grant), "c" * 64)),
                                  ("_load_models", load)):
            patcher = patch.object(e4, name, replacement)
            patcher.start(); self.addCleanup(patcher.stop)

    def runtime(self):
        runtime = e4.E4Runtime(self.root, e4.DIRECTORY + "/freeze.json")
        self.addCleanup(runtime.close)
        return runtime

    def infer(self, runtime, start=0, **kwargs):
        return runtime.infer(row(start), signal(), np.arange(start, start + 3600), start + 3600, **kwargs)

    def test_artificial_resident_full_ensemble_parity_repeat_and_measured_stages(self):
        runtime = self.runtime()
        self.assertEqual(runtime.stats()["member_invocations_reserved"], 0)
        first = self.infer(runtime)
        self.assertEqual(first["status"], "COMPLETED", first)
        self.assertEqual(first["member_forwards"], 3)
        repeat = self.infer(runtime, repeat=True, production_preparation=True)
        self.assertEqual(repeat["status"], "COMPLETED", repeat)
        self.assertEqual(repeat["repeat_parity"], "PASS")
        self.assertEqual(first["ensemble_score"], repeat["ensemble_score"])
        self.assertFalse(first["production_session_response"])
        self.assertEqual(first["preparation"]["start_tick"], 0)
        self.assertEqual(len(first["timing"]["member_inference_seconds"]), 3)
        self.assertGreaterEqual(first["timing"]["total_seconds"], first["timing"]["resident_inference_seconds"])
        trace = first["timing"]["trace"]
        self.assertLessEqual(trace["preparation_finished_ns"], trace["member_42_started_ns"])
        self.assertLessEqual(trace["member_44_finished_ns"], trace["accepted_ns"])
        self.assertEqual(runtime.stats()["member_invocations_reserved"], 6)
        rejected = self.infer(runtime)
        self.assertEqual(rejected["reason"], "e4_duplicate_support_requires_cache")
        self.assertEqual(rejected["member_forwards"], 0)
        self.assertEqual(runtime.stats()["member_invocations_reserved"], 6)

    def test_failed_second_member_consumes_two_and_never_emits_partial_vote(self):
        runtime = self.runtime()
        with patch.object(runtime.models[1], "forward", side_effect=RuntimeError("artificial_failure")), \
             patch.object(runtime.models[2], "forward", side_effect=AssertionError("must not run")):
            result = self.infer(runtime)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["member_forwards"], 2)
        self.assertEqual(len(result["timing"]["member_inference_seconds"]), 2)
        self.assertNotIn("predicted_class", result)
        self.assertEqual(runtime.stats()["members_by_seed_and_status"]["43"], {"FAILED": 1})
        self.assertEqual(runtime.stats()["operations_by_status"], {"FAILED": 1})

    def test_stop_after_member_suppresses_following_members_and_late_publication(self):
        for index in (0, 2):
            with self.subTest(stop_after=index):
                runtime = self.runtime()
                original = runtime.models[index].forward
                def stop_after(tensor):
                    output = original(tensor)
                    (runtime.ledger.directory / "STOP").write_text("artificial STOP")
                    return output
                with patch.object(runtime.models[index], "forward", side_effect=stop_after):
                    result = self.infer(runtime, start=index * 3600)
                self.assertEqual(result["status"], "UNAVAILABLE")
                self.assertEqual(result["member_forwards"], index + 1)
                self.assertNotIn("predicted_class", result)
                self.assertIn("stopped", result["reason"])
                (runtime.ledger.directory / "STOP").unlink()
                runtime.close()

    def test_mutated_state_input_policy_authority_and_scope_rejected(self):
        runtime = self.runtime()
        with torch.no_grad():
            runtime.models[0].bias.add_(1)
        changed = self.infer(runtime)
        self.assertEqual(changed["reason"], "e4_model_state_changed")
        self.assertEqual(changed["member_forwards"], 0)
        self.assertNotIn("predicted_class", changed)
        self.grant["records"][0]["amplitudes"] = False
        changed = self.infer(runtime, start=3600)
        self.assertEqual(changed["reason"], "e4_source_not_authorized")
        self.assertEqual(changed["member_forwards"], 0)
        self.grant["records"][0]["amplitudes"] = True
        self.policy["tau"] = .5
        changed = self.infer(runtime, start=3600)
        self.assertEqual(changed["reason"], "e4_model_authority_changed")

    def test_input_mutation_and_nonfinite_output_fail_after_reserved_member(self):
        runtime = self.runtime()
        original = runtime.models[0].forward
        def mutate_input(tensor):
            output = original(tensor)
            tensor[0, 0, 0] += 1
            return output
        with patch.object(runtime.models[0], "forward", side_effect=mutate_input):
            result = self.infer(runtime)
        self.assertEqual(result["reason"], "e4_input_tensor_changed")
        self.assertEqual(result["member_forwards"], 1)
        with patch.object(runtime.models[0], "forward", return_value=torch.tensor([[float("nan"), 0.0]])):
            result = self.infer(runtime, start=3600)
        self.assertEqual(result["reason"], "e4_member_output_invalid")
        self.assertEqual(result["member_forwards"], 1)
        self.assertNotIn("predicted_class", result)

    def test_repeat_score_discrepancy_kept_as_failed_no_selection_or_overwrite(self):
        runtime = self.runtime()
        first = self.infer(runtime)
        with patch.object(runtime.models[0], "forward", return_value=torch.tensor([[0.0, -10.0]])):
            repeated = self.infer(runtime, repeat=True)
        self.assertEqual(repeated["status"], "UNAVAILABLE")
        self.assertEqual(repeated["reason"], "e4_repeat_parity_failed")
        self.assertNotIn("score", repeated)
        self.assertEqual(repeated["member_forwards"], 3)
        self.assertEqual(runtime.stats()["operations_by_status"], {"COMPLETED": 1, "FAILED": 1})
        with sqlite3.connect(runtime.ledger.filename) as db:
            baseline = json.loads(db.execute("SELECT result FROM operations WHERE repeat=0").fetchone()[0])
        self.assertEqual(baseline["ensemble_score"], first["ensemble_score"])

    def test_stop_after_journal_completion_suppresses_late_return_preserves_evidence(self):
        runtime = self.runtime()
        original = runtime.ledger.finish
        def finish_then_stop(*args, **kwargs):
            original(*args, **kwargs)
            (runtime.ledger.directory / "STOP").write_text("artificial late STOP")
        with patch.object(runtime.ledger, "finish", side_effect=finish_then_stop):
            result = self.infer(runtime)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["reason"], "e4_stopped")
        self.assertNotIn("predicted_class", result)
        self.assertEqual(runtime.stats()["operations_by_status"], {"COMPLETED": 1})
        with sqlite3.connect(runtime.ledger.filename) as db:
            event = json.loads(db.execute("SELECT details FROM events WHERE kind='unavailable'").fetchone()[0])
        self.assertTrue(event["post_completion_suppressed"])

    def test_frozen_implementation_change_blocks_and_close_cannot_forward(self):
        runtime = self.runtime()
        with (self.root / "ml/src/rhythm/e4_runtime.py").open("a") as stream:
            stream.write("\n# artificial mutation\n")
        result = self.infer(runtime)
        self.assertEqual(result["reason"], "e4_frozen_file_changed")
        self.assertEqual(result["member_forwards"], 0)
        runtime.close()
        result = self.infer(runtime)
        self.assertEqual(result["reason"], "e4_runtime_closed")
        self.assertEqual(result["member_forwards"], 0)

    def test_exact_threshold_tie_and_class_order_reused_without_argmax(self):
        self.assertEqual(decide_score(TAU, self.policy)["predicted_class"], "N")
        self.assertEqual(decide_score(math.nextafter(TAU, math.inf), self.policy)["predicted_class"], "AFIB")
        self.assertEqual(self.policy["class_order"], ["N", "AFIB"])
        self.assertLess(TAU, .5)

    def test_authorization_scope_model_and_prompt_are_bound_before_model_load(self):
        for change in ({"selection": [selection(end=7200)]}, {"model_id": "other_model"},
                {"prompt_sha256": "f" * 64}, {"production_policy_changes": True},
                {"source": "invented_permission"}):
            with self.subTest(change=change):
                authorization = {**self.authorization, **change}
                auth_hash = put(self.root, e4.DIRECTORY + "/authorization.json", authorization)
                freeze = {**self.freeze, "experiment_authorization_sha256": auth_hash}
                put(self.root, e4.DIRECTORY + "/freeze.json", freeze)
                with patch.object(e4, "_load_models", side_effect=AssertionError("unauthorized load")):
                    with self.assertRaisesRegex(e4.E4Error, "experiment_not_authorized"):
                        e4.E4Runtime(self.root, e4.DIRECTORY + "/freeze.json")
                self.assertFalse((self.root / e4.DIRECTORY / "ledger.sqlite3").exists())


if __name__ == "__main__":
    unittest.main()
