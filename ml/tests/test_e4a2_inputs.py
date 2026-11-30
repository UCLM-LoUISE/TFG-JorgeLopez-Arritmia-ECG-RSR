"""Artificial archival input audits: no checkpoints, RAW or inference imports."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm import e4a2_inputs as inputs


class ArchivedInputsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="e4a2-inputs-artificial-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "private/e4-cadencia-afib"
        self.source.mkdir(parents=True)
        inherited = {}
        for name in inputs.INHERITED:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# artificial inherited file\n")
            inherited[name] = inputs.file_sha256(path)
        source = "mitbih_original/1.0.0/108"
        self.selected = {"record_id": "108", "group_id": "mitdb_subject_108", "split": "validation",
                         "channel": 0, "start_tick": 0, "end_tick": 3960, "ticks_per_second": 360,
                         "source_ref": source, "signal_epoch_id": source + "/epoch/0",
                         "clock_id": source + "/clock/source-index",
                         "raw_sha256": "a" * 64, "source_sha256": {"hea": "b" * 64, "dat": "a" * 64, "atr": "c" * 64}}
        self.model = {"model_id": "artificial-ensemble", "ensemble_sha256": "d" * 64,
                      "preparation": {"sha256": "e" * 64}, "members": [
                          {"seed": seed, "configuration": "C1", "epoch": 1, "checkpoint_sha256": str(index) * 64}
                          for index, seed in enumerate((42, 43, 44), 1)]}
        self.policy = {"sha256": "f" * 64, "tau": 0.3}
        frozen = {"selection": [self.selected], "sources": {"selection": [self.selected], "annotations": {"108": []}},
                  "model": self.model, "decision_policy": self.policy, "model_manifest_sha256": "9" * 64,
                  "authority_sha256": "8" * 64, "planned_unique": 2, "planned_repeats": 1}
        self.put("freeze.json", frozen)
        self.freeze_hash = inputs.file_sha256(self.source / "freeze.json")
        self.rows = [self.row(0, "one"), self.row(360, "two", unavailable=True)]
        self.put_lines("predictions.jsonl", self.rows)
        self.put_lines("repeats.jsonl", [{**self.rows[0], "repeat": True, "operation_id": "repetition"}])
        self.put("evaluation.json", {"artificial": True})
        self.put("continuation-freeze.json", {"original_freeze_sha256": self.freeze_hash,
                 "files": {name: inherited[name] for name in inputs.INHERITED if "continuacion" in name or "recovery" in name or "reanudar" in name}})
        self.put("run-completed.json", {"freeze_sha256": self.freeze_hash,
                 "continuation_sha256": inputs.file_sha256(self.source / "continuation-freeze.json"),
                 "predictions_sha256": inputs.file_sha256(self.source / "predictions.jsonl"),
                 "repeats_sha256": inputs.file_sha256(self.source / "repeats.jsonl"),
                 "counts": {"COMPLETED": 1, "UNAVAILABLE": 1}, "ledger": {
                     "operations_reserved": 3, "member_invocations_reserved": 6,
                     "operations_by_status": {"COMPLETED": 2, "FAILED": 1}}})
        self.put("closure-verification.json", {"freeze_sha256": self.freeze_hash,
                 "status": "PASS_WITH_RETAINED_FAILURES", "interrupted_campaign_reconciled": True,
                 "unique_windows": 2, "operations": 3, "member_forwards": 6, "repeats": 1})
        self.put("final-review.json", {"new_public_files": inherited})
        self.put("figures-presentation-manifest.json", {"artificial_presentation_only": True})
        with sqlite3.connect(self.source / "ledger.sqlite3") as db:
            db.executescript("""
                CREATE TABLE operations (operation_id TEXT, repeat INTEGER, status TEXT);
                CREATE TABLE members (operation_id TEXT, seed INTEGER, status TEXT);
                CREATE TABLE events (ordinal INTEGER, monotonic_ns INTEGER, kind TEXT);
                CREATE TABLE campaign (freeze_sha256 TEXT, limits TEXT);
            """)
            db.executemany("INSERT INTO operations VALUES (?,?,?)", [("one", 0, "COMPLETED"), ("two", 0, "FAILED"), ("repetition", 1, "COMPLETED")])
            db.executemany("INSERT INTO members VALUES (?,?,?)", [(operation, seed, "COMPLETED") for operation in ("one", "repetition") for seed in (42, 43, 44)])
            db.execute("INSERT INTO events VALUES (1,123,'runtime_closed')")
            db.execute("INSERT INTO campaign VALUES (?,?)", (self.freeze_hash, "{}"))
        db.close()
        anchors = {name: inputs.file_sha256(self.source / name) for name in inputs.ORIGINAL_HASHES}
        self.anchor_patch = patch.object(inputs, "ORIGINAL_HASHES", anchors)
        self.anchor_patch.start()
        self.addCleanup(self.anchor_patch.stop)

    def put(self, name, value):
        (self.source / name).write_text(json.dumps(value))

    def put_lines(self, name, rows):
        (self.source / name).write_text("".join(json.dumps(row) + "\n" for row in rows))

    def row(self, start, operation, unavailable=False):
        native = {key: self.selected[key] for key in inputs.ROW_KEYS}
        native.update(start_tick=start, end_tick=start + 3600)
        tensor = hashlib.sha256(operation.encode()).hexdigest()
        members = [] if unavailable else [{**member, "tensor_sha256": tensor, "scores": [.8, .2], "logits": [1., 0.]} for member in self.model["members"]]
        value = {**native, "operation_id": operation, "repeat": False, "production_session_response": False,
                 "status": "UNAVAILABLE" if unavailable else "COMPLETED", "freeze_sha256": self.freeze_hash,
                 "model_id": self.model["model_id"], "ensemble_sha256": self.model["ensemble_sha256"],
                 "manifest_sha256": "9" * 64, "preparation_sha256": "e" * 64, "decision_policy_sha256": "f" * 64,
                 "required_frontier_tick": start + 3600, "observed_frontier_tick": start + 3600,
                 "support_key": hashlib.sha256(inputs.canonical(native).encode()).hexdigest(),
                 "fingerprint": {"row": native, "required_frontier_tick": start + 3600,
                                 "tensor_sha256": tensor, "preparation_sha256": "e" * 64, "ensemble_sha256": "d" * 64},
                 "tensor_sha256": tensor, "preparation": {"start_tick": start, "end_tick": start + 3600,
                     "tensor_sha256": tensor, "preparation_sha256": "e" * 64, "output_shape": [3600, 1], "output_dtype": "float32"},
                 "source_provenance": {key: self.selected[key] for key in ("source_sha256", "raw_sha256")},
                 "members": members, "member_forwards": len(members),
                 "timing": {"measurement": "offline_local_measured", "total_seconds": .2}}
        if not unavailable:
            value.update(score=.20000000000000004, ensemble_score=.20000000000000004, predicted_class="N")
        return value

    def test_intact_archive_no_repeats_and_read_only_diary(self):
        diary = self.source / "ledger.sqlite3"
        before = inputs.file_sha256(diary), inputs._signature(diary)
        audit = inputs.audit_inputs(self.source, self.root)
        rows = inputs.load_predictions_checked(self.source, audit)
        self.assertEqual(len(rows), 2)
        self.assertEqual(audit["accounting"]["ledger"]["repeats"], 1)
        self.assertEqual(audit["accounting"]["output_status"], {"COMPLETED": 1, "UNAVAILABLE": 1})
        self.assertNotIn("predicted_class", rows[1])
        self.assertEqual(before, (inputs.file_sha256(diary), inputs._signature(diary)))

    def test_changed_or_deleted_historical_response_fails_hash_before_interpretation(self):
        audit = inputs.audit_inputs(self.source, self.root)
        self.put_lines("predictions.jsonl", self.rows[:1])
        with self.assertRaisesRegex(inputs.InputIntegrityError, "anchor_mismatch"):
            inputs.audit_inputs(self.source, self.root)
        with self.assertRaisesRegex(inputs.InputIntegrityError, "hash_changed"):
            inputs.load_predictions_checked(self.source, audit)

    def test_duplicate_support_rejected_even_in_reanchored_artificial_fixture(self):
        audit = inputs.audit_inputs(self.source, self.root)
        self.put_lines("predictions.jsonl", self.rows + [self.rows[0]])
        audit["hashes"]["predictions.jsonl"] = inputs.file_sha256(self.source / "predictions.jsonl")
        with self.assertRaisesRegex(inputs.InputIntegrityError, "duplicate_prediction_support"):
            inputs.load_predictions_checked(self.source, audit)

    def test_missing_support_rejected_in_historical_archive_not_replaced(self):
        audit = inputs.audit_inputs(self.source, self.root)
        self.put_lines("predictions.jsonl", self.rows[:1])
        audit["hashes"]["predictions.jsonl"] = inputs.file_sha256(self.source / "predictions.jsonl")
        with self.assertRaisesRegex(inputs.InputIntegrityError, "dense_support_missing"):
            inputs.load_predictions_checked(self.source, audit)

    def test_explicit_frontier_required_no_default_or_future(self):
        audit = inputs.audit_inputs(self.source, self.root)
        for name in ("observed_frontier_tick", "required_frontier_tick"):
            for value in (None, 3599, 3601):
                row = deepcopy(self.rows[0])
                if value is None:
                    row.pop(name)
                else:
                    row[name] = value
                with self.assertRaisesRegex(inputs.InputIntegrityError, "frontier"):
                    inputs._validate_row(row, audit)

    def test_source_model_and_member_identity_changes_rejected(self):
        audit = inputs.audit_inputs(self.source, self.root)
        for change in ({"record_id": "101"}, {"split": "test"}, {"channel": 1},
                       {"group_id": "different"}, {"clock_id": "rebased"}, {"preparation_sha256": "0" * 64}):
            with self.assertRaises(inputs.InputIntegrityError):
                inputs._validate_row({**self.rows[0], **change}, audit)
        row = deepcopy(self.rows[0])
        row["members"][0]["checkpoint_sha256"] = "0" * 64
        with self.assertRaisesRegex(inputs.InputIntegrityError, "member_identity"):
            inputs._validate_row(row, audit)

    def test_unavailable_is_never_normal_and_score_decision_is_recomputed(self):
        audit = inputs.audit_inputs(self.source, self.root)
        with self.assertRaisesRegex(inputs.InputIntegrityError, "unavailable_fabricated"):
            inputs._validate_row({**self.rows[1], "predicted_class": "N"}, audit)
        with self.assertRaisesRegex(inputs.InputIntegrityError, "decision_changed"):
            inputs._validate_row({**self.rows[0], "predicted_class": "AFIB"}, audit)

    def test_modified_inherited_file_or_running_diary_rejected(self):
        original = self.root / inputs.INHERITED[0]
        original.write_text("changed")
        with self.assertRaisesRegex(inputs.InputIntegrityError, "inherited_file_changed"):
            inputs.audit_inputs(self.source, self.root)
        original.write_text("# artificial inherited file\n")
        with sqlite3.connect(self.source / "ledger.sqlite3") as db:
            db.execute("UPDATE operations SET status='RUNNING' WHERE operation_id='two'")
        db.close()
        with self.assertRaisesRegex(inputs.InputIntegrityError, "ledger_not_closed"):
            inputs.audit_inputs(self.source, self.root)

    def test_sidecar_symlink_and_external_inherited_baseline_fail_closed(self):
        expected = json.loads((self.source / "final-review.json").read_text())["new_public_files"]
        expected[inputs.INHERITED[0]] = "0" * 64
        with self.assertRaisesRegex(inputs.InputIntegrityError, "inherited_baseline_changed"):
            inputs.audit_inputs(self.source, self.root, expected)
        sidecar = self.source / "ledger.sqlite3-wal"
        sidecar.write_bytes(b"artificial pending WAL")
        with self.assertRaisesRegex(inputs.InputIntegrityError, "sidecar_present"):
            inputs.audit_inputs(self.source, self.root)
        sidecar.unlink()
        presentation = self.source / "figures-presentation-manifest.json"
        presentation.unlink()
        presentation.symlink_to(self.source / "freeze.json")
        with self.assertRaisesRegex(inputs.InputIntegrityError, "input_symlink"):
            inputs.audit_inputs(self.source, self.root)

    def test_allowlisted_files_only_and_no_model_imports(self):
        original = Path.open
        allowed = {(self.source / name).resolve() for name in inputs.ARTIFACTS}
        allowed.update((self.root / name).resolve() for name in inputs.INHERITED)
        def guarded(path, *args, **kwargs):
            self.assertIn(path.resolve(), allowed)
            self.assertNotIn(".pt", path.suffixes)
            return original(path, *args, **kwargs)
        with patch.object(Path, "open", guarded):
            inputs.audit_inputs(self.source, self.root)
        self.assertNotIn("rhythm.e4_runtime", sys.modules)
        self.assertNotIn("rhythm.own_model", sys.modules)


if __name__ == "__main__":
    unittest.main()
