"""Artificial, coherent callbacks only; never original signals or trained nets."""
from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rhythm import e4c1_pilot as pilot
from rhythm import e4c1_recovery as recovery
from rhythm import e4c1_runtime as historical


def fixture_job(offset=0):
    end = 7200 + offset * 1800
    return {"job_id": "artificial:" + str(offset), "instant_id": "artificial-end:" + str(end),
        "job_kind": "pilot_mitbih", "route": "experimental", "source_kind": "mitbih",
        "record_id": "108", "group_id": "artificial-subject", "split": "validation",
        "channel": 0, "channel_name": "MLII", "unit": "mV", "ticks_per_second": 360,
        "grid_origin_tick": 0, "source_ref": "fixture-no-source-file",
        "signal_epoch_id": "fixture-epoch", "clock_id": "fixture-clock",
        "source_sha256": {"dat": "a" * 64}, "raw_sha256": "a" * 64,
        "start_tick": end - 1800, "end_tick": end, "length_seconds": 5,
        "source_range_start_tick": 0, "source_range_end_tick": 72000,
        "reference": {"label": "N", "disposition": "pure_binary"}}


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="e4c1-recovery-artificial-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.job = fixture_job()
        self.protocol = {"schema": "fixture-only-no-real-campaign", "jobs": [self.job],
            "code_sha256": {"artificial.py": "c" * 64}, "conditions": {"fixture": True},
            "members": [{"seed": seed, "epoch": 0, "configuration": "C1",
                "checkpoint_path": "fixture-no-weights/seed" + str(seed),
                "checkpoint_sha256": str(index) * 64} for index, seed in enumerate((42, 43, 44), 1)],
            "preparation_sha256": {"5": "e" * 64, "7": "f" * 64, "10": "a" * 64},
            "decision_policy": {"tau": recovery.TAU, "tau_hex": recovery.TAU.hex(),
                "sha256": "d" * 64, "preparation_sha256": "b" * 64,
                "member_seeds": [42, 43, 44], "comparison": ">", "tie": "N"},
            "budget": {"ensemble_limit": 3, "member_limit": 9}}
        self.protocol_path = self.root / "protocol.json"
        self.receipt_path = self.root / "freeze-receipt.json"
        self.ledger_path = self.root / "ledger.sqlite3"
        self.results_path = self.root / "results.jsonl"
        self._seal()
        self.calls = []
        self.ledger = pilot.PilotLedger(self.ledger_path, self.digest, ensemble_limit=3, member_limit=9)
        self.addCleanup(lambda: self.ledger.close() if self.ledger.connection else None)

    def _seal(self):
        self.protocol_path.write_text(json.dumps(self.protocol))
        self.digest = pilot.file_sha256(self.protocol_path)
        self.receipt_path.write_text(json.dumps({"protocol_sha256": self.digest}))

    def _prepared(self, job):
        metadata = {"output_shape": [1800, 1], "preparation_sha256": "e" * 64,
                    "start_tick": job["start_tick"], "end_tick": job["end_tick"],
                    "tensor_sha256": "b" * 64, "artificial": True}
        return SimpleNamespace(tensor_sha256="b" * 64, metadata=metadata)

    def _predictor(self, index, prepared):
        self.calls.append(index)
        afib = (.15, .2, .25)[index]
        return {**self.protocol["members"][index], "scores": [1 - afib, afib],
                "logits": [math.log(1 - afib), math.log(afib)], "forward_seconds": .001}

    def execute(self, job=None):
        job = self.job if job is None else job
        return pilot.execute_prepared(self.ledger, job, self._prepared(job),
            recovery._expected_runtime(self.protocol, job), self._predictor, tau=recovery.TAU)

    def publish(self, rows):
        self.results_path.write_text("".join(pilot.canonical(row) + "\n" for row in rows))

    def recover(self, name="recovered", *, results=True, **changes):
        arguments = {"protocol_path": self.protocol_path, "freeze_receipt_path": self.receipt_path,
            "ledger_path": self.ledger_path, "results_path": self.results_path if results else None,
            "output_directory": self.root / name, "expected_protocol_sha256": self.digest,
            "expected_ledger_sha256": pilot.file_sha256(self.ledger_path)}
        arguments.update(changes)
        return recovery.recover_existing(**arguments)

    def exported(self, name="recovered"):
        return [json.loads(line) for line in (self.root / name / "results.jsonl").read_text().splitlines()]

    def test_original_bug_reproduced_at_commit_before_jsonl_then_repaired(self):
        original = self.execute()
        self.assertFalse(self.results_path.exists())  # SQLite commit survived; JSONL did not.
        before = self.ledger.summary()
        self.assertEqual(self.calls, [0, 1, 2])
        with patch.object(self, "_predictor", side_effect=AssertionError("must never repeat")):
            recovered_old = self.execute()
        self.assertTrue(recovered_old["reused"])
        self.assertEqual(self.calls, [0, 1, 2])
        self.publish([recovered_old])  # Historical run publishes this changed provenance bit.
        with self.assertRaisesRegex(ValueError, "e4c1_cached_result_changed"):
            historical.validate_cached_rows([recovered_old], [self.job], self.ledger, self.digest)
        after_old = self.ledger.summary()
        self.assertEqual(after_old["ensembles_reserved"], before["ensembles_reserved"])
        self.assertEqual(after_old["members_reserved"], before["members_reserved"])
        self.assertEqual(after_old["reused"], before["reused"] + 1)
        digest_before = pilot.file_sha256(self.ledger_path)
        receipt = self.recover()
        fixed = self.exported()[0]
        self.assertFalse(fixed["reused"])
        self.assertTrue(all(fixed[key] == value for key, value in original.items()))
        self.assertEqual(receipt["normalized_legacy_provenance_job_ids"], [self.job["job_id"]])
        historical.validate_cached_rows([fixed], [self.job], self.ledger, self.digest)
        self.assertEqual(pilot.file_sha256(self.ledger_path), digest_before)
        self.assertEqual(self.calls, [0, 1, 2])

    def test_unpublished_result_export_marks_lost_times_absent_and_keeps_durable_times(self):
        original = self.execute()
        receipt = self.recover(results=False)
        fixed = self.exported()[0]
        self.assertTrue(all(fixed[key] == value for key, value in original.items()))
        self.assertEqual([fixed[key] for key in recovery.OUTER_TIMES], [None, None, None])
        self.assertIsNone(fixed["measured_rss_peak_bytes"])
        self.assertEqual(receipt["rows"][0]["missing_non_durable_timings"], list(recovery.OUTER_TIMES))
        self.assertEqual(fixed["inference_seconds"], .003)
        self.assertGreaterEqual(receipt["recovery_wall_seconds"], 0)
        self.assertFalse(receipt["recovery_timing_is_inference_timing"])

    def test_repeated_recovery_is_idempotent_without_reservations_callbacks_or_db_events(self):
        self.execute()
        before = self.ledger.summary()
        ledger_hash = pilot.file_sha256(self.ledger_path)
        self.recover("first", results=False)
        first = self.root / "first/results.jsonl"
        receipt = self.recover("second", results_path=first)
        second = self.root / "second/results.jsonl"
        self.assertEqual(first.read_bytes(), second.read_bytes())
        for rows in (self.exported("first"), self.exported("second")):
            historical.validate_cached_rows(rows, [self.job], self.ledger, self.digest)
            self.assertFalse(rows[0]["reused"])
        self.assertEqual(receipt["new_ensemble_reservations"], 0)
        self.assertEqual(receipt["new_member_reservations"], 0)
        self.assertEqual(receipt["member_callbacks"], 0)
        self.assertEqual(self.ledger.summary(), before)
        self.assertEqual(pilot.file_sha256(self.ledger_path), ledger_hash)
        self.assertEqual(self.calls, [0, 1, 2])

    def test_partial_jsonl_tail_is_recovered_in_frozen_job_order(self):
        # Add a second predeclared job, then build a new artificial campaign.
        self.ledger.close()
        self.ledger_path.unlink()
        self.protocol["jobs"].append(fixture_job(1))
        self._seal()
        self.ledger = pilot.PilotLedger(self.ledger_path, self.digest, ensemble_limit=3, member_limit=9)
        second = self.execute(self.protocol["jobs"][1])
        first = self.execute()
        first.update(read_seconds=.01, preparation_seconds=.02, total_seconds=.05)
        self.publish([first])
        receipt = self.recover()
        self.assertEqual([row["job_id"] for row in self.exported()], [self.job["job_id"], second["job_id"]])
        self.assertEqual(self.exported()[0]["total_seconds"], .05)
        self.assertIsNone(self.exported()[1]["total_seconds"])
        self.assertEqual(receipt["recovered_unpublished_job_ids"], [second["job_id"]])

    def test_missing_unattempted_work_is_reported_never_executed(self):
        receipt = self.recover(results=False)
        self.assertEqual(self.exported(), [])
        self.assertEqual(receipt["missing_unattempted_job_ids"], [self.job["job_id"]])
        self.assertEqual(self.ledger.summary()["ensembles_reserved"], 0)

    def test_all_durable_result_fields_still_compared(self):
        original = self.execute()
        mutations = {"ensemble_score": .99, "predicted_class": "AFIB", "tensor_sha256": "0" * 64,
            "start_tick": original["start_tick"] + 1, "identity_sha256": "0" * 64,
            "preparation": {}, "member_scores": [.99] * 3, "members": [],
            "protocol_sha256": "0" * 64, "operation_wall_seconds": original["operation_wall_seconds"] + 1,
            "source_sha256": {"dat": "0" * 64}, "operation_id": 999}
        for index, (field, value) in enumerate(mutations.items()):
            with self.subTest(field=field):
                self.publish([{**original, field: value}])
                with self.assertRaises(ValueError):
                    self.recover("rejected-" + str(index))
                self.assertFalse((self.root / ("rejected-" + str(index))).exists())

    def test_member_scores_logits_checkpoint_and_seed_cannot_be_changed(self):
        original = self.execute()
        for index, (field, value) in enumerate((("scores", [.01, .99]), ("logits", [0., 99.]),
                ("checkpoint_sha256", "0" * 64), ("seed", 44), ("tensor_sha256", "0" * 64))):
            changed = deepcopy(original)
            changed["members"][0][field] = value
            self.publish([changed])
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.recover("rejected-member-" + str(index))

    def test_legacy_reused_flag_does_not_hide_other_tampering(self):
        original = self.execute()
        self.publish([{**original, "reused": True, "ensemble_score": .99}])
        with self.assertRaisesRegex(ValueError, "cached_result_changed"):
            self.recover()

    def test_extra_fields_require_valid_certificate_identity_and_timing(self):
        original = self.execute()
        mutations = ({"mystery_score": .99}, {"decision_certificate": {"tau": .01}},
                     {"preparation_identity": "0" * 64}, {"trained_context_seconds": 5},
                     {"transfer_outside_training_length": False}, {"read_seconds": -1},
                     {"measured_rss_peak_bytes": -1})
        for index, change in enumerate(mutations):
            self.publish([{**original, **change}])
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.recover("invalid-extra-" + str(index))

    def test_valid_existing_publication_fields_and_certificate_are_preserved(self):
        original = self.execute()
        published = {**original, "decision_certificate": recovery._certificate(original, self.protocol["decision_policy"]),
            "read_seconds": .01, "preparation_seconds": .02, "total_seconds": .06,
            "measured_rss_peak_bytes": 1024, "preparation_identity": "e" * 64,
            "trained_context_seconds": 10, "transfer_outside_training_length": True}
        self.publish([published])
        self.recover()
        self.assertEqual(self.exported(), [published])

    def test_reserved_operation_is_not_completed_or_retried(self):
        identity = pilot.operation_identity(self.digest, self.job, self._prepared(self.job),
                                           recovery._expected_runtime(self.protocol, self.job))
        self.ledger.reserve(identity)
        before = self.ledger.summary()
        with self.assertRaisesRegex(ValueError, "noncompleted_operation:RESERVED"):
            self.recover(results=False)
        self.assertEqual(self.ledger.summary(), before)
        self.assertEqual(self.calls, [])

    def test_failed_operation_is_not_converted_to_completed_or_retried(self):
        def fail(index, prepared):
            raise RuntimeError("artificial-only failure")
        failed = pilot.execute_prepared(self.ledger, self.job, self._prepared(self.job),
            recovery._expected_runtime(self.protocol, self.job), fail, tau=recovery.TAU)
        self.assertEqual(failed["status"], "UNAVAILABLE")
        before = self.ledger.summary()
        with self.assertRaisesRegex(ValueError, "noncompleted_operation:FAILED"):
            self.recover(results=False)
        self.assertEqual(self.ledger.summary(), before)

    def test_protocol_hash_freeze_receipt_and_campaign_must_agree(self):
        self.execute()
        with self.assertRaisesRegex(ValueError, "protocol_hash_changed"):
            self.recover(results=False, expected_protocol_sha256="0" * 64)
        self.receipt_path.write_text(json.dumps({"protocol_sha256": "0" * 64}))
        with self.assertRaisesRegex(ValueError, "protocol_receipt_changed"):
            self.recover(results=False)
        self.receipt_path.write_text(json.dumps({"protocol_sha256": self.digest}))
        self.ledger.connection.execute("UPDATE campaign SET protocol_sha256=?", ("0" * 64,))
        with self.assertRaisesRegex(ValueError, "campaign_changed"):
            self.recover(results=False)

    def test_fixed_tau_and_strict_tie_policy_cannot_change(self):
        self.protocol["decision_policy"]["tau"] = .2
        self._seal()
        with self.assertRaisesRegex(ValueError, "policy_changed"):
            self.recover(results=False)

    def test_duplicate_frozen_job_ids_rejected(self):
        self.protocol["jobs"].append(deepcopy(self.job))
        self._seal()
        with self.assertRaisesRegex(ValueError, "duplicate_frozen_job"):
            self.recover(results=False)

    def test_duplicate_jsonl_ids_rejected(self):
        row = self.execute()
        self.publish([row, row])
        with self.assertRaisesRegex(ValueError, "duplicate_result"):
            self.recover()

    def test_jsonl_ahead_of_sqlite_is_rejected(self):
        row = {**self.job, "status": "COMPLETED", "operation_id": 999}
        self.publish([row])
        with self.assertRaisesRegex(ValueError, "result_not_durable"):
            self.recover()

    def test_duplicate_operations_rejected_even_if_durable_rows_exist(self):
        self.execute()
        self.ledger.connection.execute("INSERT INTO operations(identity_key,identity_json,status,result_json,started_utc) "
            "SELECT identity_key,identity_json,status,result_json,started_utc FROM operations LIMIT 1")
        with self.assertRaisesRegex(ValueError, "duplicate_operation_identity"):
            self.recover(results=False)

    def test_budget_limit_cannot_be_exceeded(self):
        self.execute()
        self.ledger.connection.execute("UPDATE campaign SET ensemble_limit=0")
        with self.assertRaisesRegex(ValueError, "campaign_changed"):
            self.recover(results=False)
        self.protocol["budget"]["ensemble_limit"] = 301
        self._seal()
        with self.assertRaisesRegex(ValueError, "budget_invalid"):
            self.recover(results=False)

    def test_exact_exhausted_budget_still_allows_readonly_recovery(self):
        self.ledger.close()
        self.ledger_path.unlink()
        self.protocol["budget"] = {"ensemble_limit": 1, "member_limit": 3}
        self._seal()
        self.ledger = pilot.PilotLedger(self.ledger_path, self.digest, ensemble_limit=1, member_limit=3)
        self.execute()
        receipt = self.recover(results=False)
        self.assertEqual(receipt["completed_exported"], 1)
        self.assertEqual(receipt["source_ledger_counts"]["members"], 3)
        self.assertEqual(self.calls, [0, 1, 2])

    def test_actual_operation_count_above_budget_rejected(self):
        self.execute()
        for _ in range(3):
            self.ledger.connection.execute("INSERT INTO operations(identity_key,identity_json,status,result_json,started_utc) "
                "SELECT identity_key,identity_json,status,result_json,started_utc FROM operations LIMIT 1")
        with self.assertRaisesRegex(ValueError, "budget_exceeded"):
            self.recover(results=False)

    def test_json_boolean_numeric_aliases_do_not_pass_scientific_comparison(self):
        original = self.execute()
        self.publish([{**original, "channel": False}])
        with self.assertRaisesRegex(ValueError, "cached_result_changed"):
            self.recover()

    def test_changed_closed_ledger_digest_is_rejected_before_export(self):
        self.execute()
        with self.assertRaisesRegex(ValueError, "ledger_hash_changed"):
            self.recover(results=False, expected_ledger_sha256="0" * 64)

    def test_incoherent_durable_member_state_is_rejected(self):
        self.execute()
        self.ledger.connection.execute("UPDATE members SET status='RESERVED' WHERE member_index=1")
        with self.assertRaisesRegex(ValueError, "member_states"):
            self.recover(results=False)

    def test_tampered_durable_scientific_values_fail_even_with_current_file_digest(self):
        result = self.execute()
        result["predicted_class"] = "AFIB"
        self.ledger.connection.execute("UPDATE operations SET result_json=?", (pilot.canonical(result),))
        with self.assertRaisesRegex(ValueError, "decision_changed"):
            self.recover(results=False)

    def test_no_overwrite_of_existing_output_and_no_source_file_changes(self):
        self.execute()
        before = {path.name: path.read_bytes() for path in
                  (self.protocol_path, self.receipt_path, self.ledger_path)}
        self.recover(results=False)
        with self.assertRaisesRegex(ValueError, "new_output_required"):
            self.recover(results=False)
        self.assertEqual(before, {path.name: path.read_bytes() for path in
                                 (self.protocol_path, self.receipt_path, self.ledger_path)})

    def test_live_ledger_journal_is_rejected(self):
        self.execute()
        Path(str(self.ledger_path) + "-journal").write_bytes(b"artificial-live-marker")
        with self.assertRaisesRegex(ValueError, "ledger_not_closed"):
            self.recover(results=False)

    def test_duplicate_json_keys_and_nonfinite_values_rejected(self):
        for text in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":Infinity}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                recovery.strict_json(text)


if __name__ == "__main__":
    unittest.main()
