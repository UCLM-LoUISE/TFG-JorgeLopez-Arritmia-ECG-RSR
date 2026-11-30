"""Artificial SQLite contention checks; never load models or campaign files."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm import e4_runtime as e4
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import e4_reanudar as recovery


@contextmanager
def bounded_connections(connected=None):
    """Exercise the isolated namespace adapter without changing sqlite3 itself."""
    with patch.object(e4, "sqlite3", e4.sqlite3):
        recovery.configure_sqlite_wait(e4)
        if connected is not None:
            original = e4.sqlite3.connect
            def connect(*args, **kwargs):
                connection = original(*args, **kwargs)
                connected.set()
                return connection
            e4.sqlite3 = SimpleNamespace(connect=connect, Row=sqlite3.Row)
        yield


class RecoveryContentionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="e4-recovery-artificial-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.limits = {"operations": 3, "member_forwards": 9, "repeats": 1}
        self.ledger = e4.Ledger(self.root, "a" * 64, self.limits)

    @contextmanager
    def reader(self):
        connection = sqlite3.connect(f"file:{self.ledger.filename}?mode=ro", uri=True,
                                    isolation_level=None, check_same_thread=False)
        connection.execute("BEGIN")
        connection.execute("SELECT * FROM campaign").fetchall()
        try:
            yield connection
        finally:
            if connection.in_transaction:
                connection.rollback()
            connection.close()

    def test_reader_blocks_commit_and_original_zero_timeout_rolls_back_begin(self):
        with self.reader():
            with self.assertRaisesRegex(sqlite3.OperationalError, "locked") as error:
                self.ledger.begin("uncommitted", {}, False)
        self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
        self.assertEqual(self.ledger.stats()["operations_reserved"], 0)

    def test_failed_third_reservation_retains_two_members_without_third_forward(self):
        operation, _ = self.ledger.begin("partial", {}, False)
        for seed in (42, 43):
            self.ledger.reserve_member(operation, seed)
            self.ledger.finish_member(operation, seed, "COMPLETED", {"artificial": True})
        with self.reader():
            with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                self.ledger.reserve_member(operation, 44)
        self.ledger.finish(operation, "FAILED", "artificial_busy")
        counts = self.ledger.stats()
        self.assertEqual(counts["member_invocations_reserved"], 2)
        self.assertEqual(counts["members_by_seed_and_status"], {
            "42": {"COMPLETED": 1}, "43": {"COMPLETED": 1}, "44": {}})
        self.assertEqual(counts["operations_by_status"], {"FAILED": 1})

    def test_failed_first_reservation_and_cleanup_leave_durable_zero_member_orphan(self):
        operation, _ = self.ledger.begin("orphan", {}, False)
        with self.reader():
            for action in (lambda: self.ledger.reserve_member(operation, 42),
                           lambda: self.ledger.finish(operation, "FAILED", "artificial_busy"),
                           lambda: self.ledger.event("artificial_failure", {"operation": operation})):
                with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                    action()
        reopened = e4.Ledger(self.root, "a" * 64, self.limits)
        self.assertEqual(reopened.stats()["member_invocations_reserved"], 0)
        self.assertEqual(reopened.stats()["operations_by_status"], {"RUNNING": 1})
        with self.assertRaisesRegex(e4.E4Error, "interrupted_or_running"):
            reopened.begin("next", {}, False)

    def test_audited_failed_terminal_preserves_identity_counts_and_duplicate_guard(self):
        operation, _ = self.ledger.begin("orphan", {}, False)
        before = self.ledger.stats()
        self.ledger.finish(operation, "FAILED", "artificial_recovery_zero_members")
        self.ledger.event("artificial_recovery", {"operation": operation,
                         "amendment_sha256": "b" * 64, "prior_status": "RUNNING"})
        with bounded_connections():
            reopened = e4.Ledger(self.root, "a" * 64, self.limits)
            after = reopened.stats()
            self.assertEqual(after["operations_reserved"], before["operations_reserved"])
            self.assertEqual(after["member_invocations_reserved"], before["member_invocations_reserved"])
            self.assertEqual(after["operations_by_status"], {"FAILED": 1})
            self.assertEqual(after["events"], before["events"] + 1)
            with self.assertRaisesRegex(e4.E4Error, "duplicate_support"):
                reopened.begin("orphan", {}, False)
            with self.assertRaisesRegex(e4.E4Error, "ledger_freeze_changed"):
                e4.Ledger(self.root, "c" * 64, self.limits)

    def test_bounded_wait_commits_after_reader_releases_without_duplicate_attempt(self):
        connected = threading.Event()
        errors = []
        with self.reader() as reader:
            def release():
                try:
                    if not connected.wait(2):
                        raise RuntimeError("artificial writer did not connect")
                    time.sleep(0.08)
                    reader.rollback()
                except BaseException as error:
                    errors.append(error)
            worker = threading.Thread(target=release, daemon=True)
            worker.start()
            started = time.monotonic()
            with bounded_connections(connected=connected):
                operation, _ = self.ledger.begin("waited", {}, False)
            elapsed = time.monotonic() - started
            worker.join(timeout=2)
            self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [])
        self.assertGreaterEqual(elapsed, 0.05)
        self.assertLess(elapsed, 5)
        self.ledger.finish(operation, "FAILED", "artificial_no_forward")
        self.assertEqual(self.ledger.stats()["operations_reserved"], 1)

    def test_bounded_adapter_is_module_local_and_timeout_remains_finite(self):
        original = sqlite3.connect
        with bounded_connections():
            self.assertIs(sqlite3.connect, original)
            with self.ledger._connection() as connection:
                self.assertEqual(connection.execute("PRAGMA busy_timeout").fetchone()[0], 5000)
                self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
                self.assertEqual(connection.execute("PRAGMA synchronous").fetchone()[0], 2)
        with self.ledger._connection() as connection:
            self.assertEqual(connection.execute("PRAGMA busy_timeout").fetchone()[0], 0)

    def test_wait_adapter_preserves_stop_budget_and_lock_guards(self):
        with bounded_connections():
            for index in range(3):
                operation, _ = self.ledger.begin(f"window_{index}", {}, False)
                self.ledger.finish(operation, "FAILED", "artificial_no_forward")
            with self.assertRaisesRegex(e4.E4Error, "budget_exhausted"):
                self.ledger.begin("fourth", {}, False)
            with self.ledger.execution_lock():
                with self.assertRaisesRegex(e4.E4Error, "worker_busy"):
                    with self.ledger.execution_lock():
                        self.fail("second worker entered")
            (self.ledger.directory / "STOP").write_text("artificial stop")
            with self.assertRaisesRegex(e4.E4Error, "stopped"):
                self.ledger.begin("stopped", {}, False)

    def test_seen_outputs_keeps_unavailable_and_rejects_duplicate_support(self):
        output = self.root / "artificial-predictions.jsonl"
        rows = [{"record_id": "108", "start_tick": 0, "end_tick": 3600,
                 "status": "UNAVAILABLE", "reason": "artificial_busy"},
                {"record_id": "108", "start_tick": 360, "end_tick": 3960,
                 "status": "COMPLETED", "predicted_class": "N"}]
        output.write_text("".join(json.dumps(row) + "\n" for row in rows))
        actual = recovery.seen_outputs(output)
        self.assertEqual(len(actual), 2)
        self.assertEqual(actual[("108", 0, 3600)]["status"], "UNAVAILABLE")
        output.write_text(output.read_text() + json.dumps(rows[0]) + "\n")
        with self.assertRaisesRegex(RuntimeError, "Duplicate attempted support"):
            recovery.seen_outputs(output)

    def test_wrapper_reconciles_only_documented_zero_member_orphan_with_audit(self):
        operation, _ = self.ledger.begin("orphan", {}, False)
        evidence = {("108", 0, 3600): {"operation_id": operation,
                    "status": "UNAVAILABLE", "member_forwards": 0}}
        preserved = self.root / "artificial-preserved"
        preserved.mkdir()
        (preserved / "ledger.sqlite3").write_bytes(self.ledger.filename.read_bytes())
        before = self.ledger.stats()
        with patch.object(recovery, "ORPHAN", operation), patch.object(recovery, "PRESERVED", preserved):
            recovery.reconcile_orphan(self.ledger, evidence, "b" * 64)
        after = self.ledger.stats()
        self.assertEqual(after["operations_reserved"], before["operations_reserved"])
        self.assertEqual(after["member_invocations_reserved"], 0)
        self.assertEqual(after["operations_by_status"], {"FAILED": 1})
        with self.ledger._connection() as connection:
            event = connection.execute("SELECT kind,details FROM events").fetchone()
            self.assertEqual(event["kind"], "explicit_continuation_before_orphan_resolution")
            self.assertEqual(json.loads(event["details"])["amendment_sha256"], "b" * 64)
        with self.assertRaisesRegex(e4.E4Error, "duplicate_support"):
            self.ledger.begin("orphan", {}, False)

    def test_wrapper_rejects_orphan_with_member_reservation_without_erasing_it(self):
        operation, _ = self.ledger.begin("reserved", {}, False)
        self.ledger.reserve_member(operation, 42)
        evidence = {"fixture": {"operation_id": operation, "status": "UNAVAILABLE", "member_forwards": 0}}
        with patch.object(recovery, "ORPHAN", operation):
            with self.assertRaisesRegex(RuntimeError, "member reservations"):
                recovery.reconcile_orphan(self.ledger, evidence, "b" * 64)
        self.assertEqual(self.ledger.stats()["operations_by_status"], {"RUNNING": 1})
        self.assertEqual(self.ledger.stats()["member_invocations_reserved"], 1)

    def test_wrapper_rejects_changed_orphan_evidence(self):
        operation, _ = self.ledger.begin("orphan", {}, False)
        for change in ({"status": "COMPLETED"}, {"member_forwards": 1}):
            evidence = {"fixture": {"operation_id": operation, "status": "UNAVAILABLE",
                                    "member_forwards": 0, **change}}
            with patch.object(recovery, "ORPHAN", operation):
                with self.assertRaisesRegex(RuntimeError, "zero-forward failure"):
                    recovery.reconcile_orphan(self.ledger, evidence, "b" * 64)
        self.assertEqual(self.ledger.stats()["operations_by_status"], {"RUNNING": 1})

    def test_amendment_pins_its_own_bytes_implementation_and_preservation_inventory(self):
        freeze = self.root / "artificial-freeze.json"
        freeze.write_text('{"artificial":true}\n')
        implementation = self.root / "artificial-adapter.py"
        implementation.write_text("# artificial adapter\n")
        preserved = self.root / "artificial-preserved"
        preserved.mkdir()
        inventory = preserved / "preservation.json"
        inventory.write_text("{}\n")
        amendment = self.root / "artificial-amendment.json"
        value = {"original_freeze_sha256": recovery.study.sha(freeze),
                 "preservation_sha256": recovery.study.sha(inventory),
                 "files": {implementation.name: recovery.study.sha(implementation)}}
        amendment.write_text(json.dumps(value))
        expected = recovery.study.sha(amendment)
        with patch.object(recovery, "ROOT", self.root), patch.object(recovery, "FREEZE", freeze), \
                patch.object(recovery, "AMENDMENT", amendment), patch.object(recovery, "PRESERVED", preserved):
            self.assertEqual(recovery.check_amendment(expected), value)
            implementation.write_text("# changed adapter\n")
            with self.assertRaisesRegex(RuntimeError, "implementation changed"):
                recovery.check_amendment(expected)
            value["files"][implementation.name] = recovery.study.sha(implementation)
            amendment.write_text(json.dumps(value))
            with self.assertRaisesRegex(RuntimeError, "freeze itself changed"):
                recovery.check_amendment(expected)
            changed_expected = recovery.study.sha(amendment)
            inventory.write_text('{"changed":true}\n')
            with self.assertRaisesRegex(RuntimeError, "inventory changed"):
                recovery.check_amendment(changed_expected)


if __name__ == "__main__":
    unittest.main()
