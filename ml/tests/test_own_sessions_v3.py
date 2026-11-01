"""Lightweight artificial lifecycle and exact-decision tests; no Torch imports."""
from copy import deepcopy
import json
import math
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.own_sessions_v3 import Sessions, SessionError, DIRECTORY, now_ms, validate_scope
from rhythm.own_worker_v3 import TAU, make_policy, validate_policy, decide_members, decide_score


def scope_fixture():
    return {"source_type": "capture_replay", "source_ref": "fixture", "signal_epoch_id": "epoch",
        "clock_id": "clock", "channel_ref": "A0", "execution_id": "execution",
        "start_tick": 0, "end_tick": 20000, "ticks_per_second": 1000, "max_windows": 2,
        "expires_at_unix_ms": now_ms() + 60000, "purpose": "verification"}


def window_fixture():
    scope = scope_fixture()
    binding = {key: scope[key] for key in ("source_ref", "signal_epoch_id", "clock_id", "channel_ref", "execution_id")}
    binding.update(start_tick=0, end_tick=10000, window_id="w1", window_policy_ref="policy", temporal_policy_ref="temporal")
    window = {**binding, "identity": {"source_type": "capture_replay"}, "timebase": {"ticks_per_second": 1000}}
    return window, binding


class DecisionV3Tests(unittest.TestCase):
    def setUp(self):
        self.policy = make_policy("a" * 64, "b" * 64)

    def members(self, value):
        return [{"seed": seed, "logits": [0.0, 0.0], "scores": [1-value, value]} for seed in (42,43,44)]

    def test_exact_mean_strict_comparison_and_tie(self):
        for value, expected in ((math.nextafter(TAU, -math.inf), "N"), (TAU, "N"),
                                (math.nextafter(TAU, math.inf), "AFIB")):
            self.assertEqual(decide_score(value, self.policy)["predicted_class"], expected)
            result = decide_members(self.members(value), self.policy)
            actual_mean = math.fsum([value,value,value])/3.0
            self.assertEqual(result["ensemble_score"], actual_mean)
            self.assertEqual(result["predicted_class"], "AFIB" if actual_mean > TAU else "N")
            self.assertNotIn("logits", result)
        # Binary64 fsum([tau]*3)/3 rounds to tau+1ULP, not tau. Equality
        # belongs to the decision function; do not fabricate an aggregate.
        self.assertEqual(math.fsum([TAU]*3)/3.0, math.nextafter(TAU, math.inf))
        values = [1.0, 2**-53, 2**-53]
        members = self.members(0.0)
        for member, value in zip(members, values):
            member["scores"] = [1-value, value]
        self.assertEqual(decide_members(members, self.policy)["ensemble_score"], math.fsum(values)/3.0)
        self.assertNotEqual(math.fsum(values)/3.0, ((values[0]+values[1])+values[2])/3.0)

    def test_missing_duplicate_permuted_nonfinite_and_out_of_range_rejected(self):
        candidates = [self.members(.5)[:2], list(reversed(self.members(.5)))]
        for bad in (float("nan"), float("inf"), -0.01, 1.01, True):
            members = self.members(.5); members[1]["scores"][1] = bad; candidates.append(members)
        members = self.members(.5); members[1]["seed"] = 42; candidates.append(members)
        for members in candidates:
            with self.assertRaises(ValueError):
                decide_members(members, self.policy)

    def test_policy_exact_identity_and_threshold_immutable(self):
        self.assertEqual(validate_policy(self.policy, "a"*64, "b"*64), self.policy)
        for key, value in (("tau", .2153), ("comparison", ">="), ("tie", "AFIB"),
                            ("member_seeds", [44,43,42]), ("service_revision", "v2")):
            changed = {**self.policy, key: value}
            with self.assertRaises(ValueError):
                validate_policy(changed, "a"*64, "b"*64)


class SessionsV3Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="own-v3-session-artificial-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.identity = {"model_id": "model", "model_version": "v3", "service_revision": "3",
                         "manifest_sha256": "a"*64, "ensemble_sha256": "b"*64, "decision_policy_sha256": "c"*64}
        self.sessions = Sessions(self.root, self.identity)
        self.sid, self.request, self.op = "a"*32, "b"*32, "c"*32
        self.scope = scope_fixture()
        self.sessions.create(self.sid, self.scope)

    def begin(self):
        window, binding = window_fixture()
        self.sessions.begin(self.sid, self.request, self.op, window, binding)

    def test_reserve_durable_before_call_failed_consumed_and_restart_does_not_reset(self):
        self.begin(); self.sessions.reserve_member(self.sid, self.op, 42, {"test":True})
        other = Sessions(self.root, self.identity)
        self.assertEqual(other.state(self.sid)["member_forwards"], 1)
        with self.assertRaises(SessionError):
            other.create(self.sid, self.scope)
        with self.assertRaises(SessionError):
            other.reserve_member(self.sid, self.op, 42, {})
        self.sessions.finish_member(self.sid, self.op, 42, "FAILED", {"reason":"fixture"})
        self.sessions.finish(self.sid, self.op, "FAILED", "fixture")
        self.assertEqual(other.state(self.sid)["member_forwards"], 1)
        self.sessions.create("d"*32, self.scope)
        self.assertEqual(other.state(self.sid)["member_forwards"], 1)
        self.assertEqual(other.state("d"*32)["member_forwards"], 0)

    def test_no_partial_success_or_retry_and_exact_member_order(self):
        self.begin()
        with self.assertRaises(SessionError):
            self.sessions.reserve_member(self.sid, self.op, 43, {})
        for seed in (42,43,44):
            self.sessions.reserve_member(self.sid, self.op, seed, {})
            with self.assertRaises(SessionError):
                self.sessions.finish(self.sid, self.op, "COMPLETED")
            self.sessions.finish_member(self.sid, self.op, seed, "COMPLETED", {})
        self.sessions.finish(self.sid, self.op, "COMPLETED")
        window,binding = window_fixture(); binding["window_id"]="renamed"
        with self.assertRaises(SessionError):
            self.sessions.begin(self.sid, "d"*32, "e"*32, window, binding)
        self.assertEqual(self.sessions.state(self.sid)["member_forwards"], 3)

    def test_stop_between_members_preserves_attempt_and_blocks_next(self):
        self.begin(); self.sessions.reserve_member(self.sid, self.op, 42, {})
        self.sessions.finish_member(self.sid, self.op, 42, "COMPLETED", {})
        self.sessions.stop(self.sid)
        with self.assertRaises(SessionError):
            self.sessions.reserve_member(self.sid, self.op, 43, {})
        self.sessions.finish(self.sid, self.op, "CANCELLED", "stopped")
        self.assertEqual(self.sessions.state(self.sid)["member_forwards"], 1)

    def test_expiry_and_wrong_source_or_runtime_identity_fail_closed(self):
        with patch("rhythm.own_sessions_v3.now_ms", return_value=self.scope["expires_at_unix_ms"]):
            with self.assertRaises(SessionError):
                self.sessions.check(self.sid)
        window, binding = window_fixture(); window["clock_id"]="wrong"
        with self.assertRaises(SessionError):
            self.sessions.begin(self.sid, self.request, self.op, window, binding)
        changed = Sessions(self.root, {**self.identity, "manifest_sha256":"d"*64})
        with self.assertRaises(SessionError):
            changed.state(self.sid)

    def test_lock_blocks_parallel_worker_and_symlink_cannot_redirect(self):
        with self.sessions.execution_lock():
            with self.assertRaises(SessionError):
                with Sessions(self.root, self.identity).execution_lock():
                    self.fail("parallel execution acquired")
        path = self.root / DIRECTORY / self.sid / "journal.sqlite3"
        original = path.with_suffix(".preserved"); path.rename(original); path.symlink_to(original)
        with self.assertRaises(SessionError):
            self.sessions.state(self.sid)

    def test_scope_has_bounded_duration_and_reserved_records_rejected(self):
        for updates in ({"max_windows":3}, {"end_tick":86401000}, {"source_type":"live","end_tick":1801000},
                        {"expires_at_unix_ms":0}, {"purpose":"training"}):
            with self.assertRaises(SessionError):
                validate_scope({**self.scope, **updates})
        with self.assertRaises(SessionError):
            validate_scope({**self.scope,"source_type":"annotated_reference","record_id":"101",
                            "source_ref":"mitbih_original/1.0.0/101"})


if __name__ == "__main__":
    unittest.main()
