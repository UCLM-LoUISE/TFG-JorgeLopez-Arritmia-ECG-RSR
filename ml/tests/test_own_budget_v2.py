"""Artificial filesystem/process fixtures; no model, signal or weight imports."""
import json
import multiprocessing
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.own_budget_v2 import BudgetError, BudgetStopped, DurableBudget


IDENTITY = {"campaign_id": "own-nafib-20261030-v2", "preregistration_sha256": "a" * 64,
            "purpose": "evaluation"}
CAPS = {"validation_service": 2, "archived_device": 1}


def _competing_reservation(directory, ready, results, key):
    budget = DurableBudget(directory, IDENTITY, CAPS, 3)
    ready.wait(timeout=5)
    try:
        results.put((key, budget.reserve("validation_service", key)))
    except BudgetError:
        results.put((key, "blocked"))


class DurableBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "budget"
        self.budget = DurableBudget(self.directory, IDENTITY, CAPS, 3)
        self.budget.initialize()

    def test_consumed_before_fake_execution_and_failure_never_refunds(self):
        key = self.budget.reserve("validation_service", "window1", {"artificial": True})
        restart = DurableBudget(self.directory, IDENTITY, CAPS, 3)
        # This stands at the forward boundary; reservation already survived reopening.
        state = restart.state()
        self.assertEqual(state["consumed_total"], 1)
        self.assertEqual(state["reservations"][key]["status"], "RUNNING")
        restart.finish(key, "FAILED", {"artificial_failure": "before fake forward"})
        self.assertEqual(restart.state()["consumed_total"], 1)
        with self.assertRaises(BudgetError):
            restart.reserve("validation_service", key)
        restart.reserve("validation_service", "window2")
        restart.finish("window2", "COMPLETED")
        with self.assertRaisesRegex(BudgetError, "exhausted"):
            restart.reserve("validation_service", "window3")
        restart.reserve("archived_device", "archived1")
        restart.finish("archived1", "FAILED")
        self.assertEqual(restart.state()["consumed_total"], 3)

    def test_restart_with_running_blocks_all_stages_and_terminal_history_is_immutable(self):
        self.budget.reserve("validation_service", "crashed")
        restart = DurableBudget(self.directory, IDENTITY, CAPS, 3)
        with self.assertRaisesRegex(BudgetError, "RUNNING"):
            restart.reserve("archived_device", "other")
        restart.finish("crashed", "STOPPED")
        with self.assertRaises(BudgetError):
            restart.finish("crashed", "COMPLETED")
        with self.assertRaises(BudgetError):
            restart.finish("unknown", "FAILED")

    def test_initialize_cannot_reset_even_when_state_is_deleted(self):
        self.budget.reserve("validation_service", "used")
        with self.assertRaises(FileExistsError):
            self.budget.initialize()
        (self.directory / "state.json").unlink()
        with self.assertRaises(FileExistsError):
            self.budget.initialize()
        with self.assertRaises(FileNotFoundError):
            self.budget.state()

    def test_configuration_identity_limits_and_historical_campaigns_rejected(self):
        for identity in ({**IDENTITY, "campaign_id": "issue142-real-c142-fcn42-epoch14-v1"},
                         {**IDENTITY, "campaign_id": "own-nafib-20261030-v1"},
                         {**IDENTITY, "preregistration_sha256": "bad"},
                         {**IDENTITY, "purpose": "other"}):
            with self.assertRaises(ValueError):
                DurableBudget(self.directory, identity, CAPS, 3)
        for caps, maximum, ids in ((CAPS, 2, None), ({"x": True}, 2, None),
                                   ({"x": 0}, 2, None), ({"x": 1}, 1, ["a", "b"]),
                                   ({"x": 2}, 2, ["a", "a"])):
            with self.assertRaises(ValueError):
                DurableBudget(self.directory, IDENTITY, caps, maximum, ids)
        changed = DurableBudget(self.directory, {**IDENTITY, "preregistration_sha256": "b" * 64}, CAPS, 3)
        with self.assertRaises(BudgetError):
            changed.state()
        changed_caps = DurableBudget(self.directory, IDENTITY, {"validation_service": 3}, 3)
        with self.assertRaises(BudgetError):
            changed_caps.state()

    def test_fit_allowlist_and_six_attempt_ceiling(self):
        fit_identity = {**IDENTITY, "purpose": "fits"}
        with self.assertRaises(ValueError):
            DurableBudget(self.directory / "fits", fit_identity, {"fits": 1}, 1)
        with self.assertRaises(ValueError):
            DurableBudget(self.directory / "fits", fit_identity, {"fits": 7}, 7, [str(i) for i in range(7)])
        fits = DurableBudget(self.directory / "fits", fit_identity, {"fits": 2}, 2, ["R1_42", "R1_43"])
        fits.initialize()
        with self.assertRaises(BudgetError):
            fits.reserve("fits", "R1_44")
        with self.assertRaises(BudgetError):
            fits.reserve("unknown", "R1_42")
        fits.reserve("fits", "R1_42")
        fits.finish("R1_42", "FAILED")
        self.assertEqual(fits.state()["consumed_total"], 1)

    def test_stop_before_reservation_and_after_ack_suppresses_success(self):
        self.budget.reserve("validation_service", "inflight")
        (self.directory / "STOP").touch()
        completed = self.budget.finish("inflight", "COMPLETED", {"fake_output": True})
        self.assertEqual(completed["status"], "STOPPED")
        self.assertEqual(completed["details"]["requested_status"], "COMPLETED")
        with self.assertRaises(BudgetStopped):
            self.budget.reserve("archived_device", "later")
        self.assertEqual(self.budget.state()["consumed_total"], 1)
        new = self.directory / "stopped-before-init"
        new.mkdir()
        (new / "STOP").touch()
        with self.assertRaises(BudgetStopped):
            DurableBudget(new, IDENTITY, CAPS, 3).initialize()

    def test_stop_race_immediately_after_persistence_keeps_consumption(self):
        original = self.budget._write
        def persist_then_stop(*args, **kwargs):
            original(*args, **kwargs)
            (self.directory / "STOP").touch()
        with patch.object(self.budget, "_write", side_effect=persist_then_stop):
            with self.assertRaises(BudgetStopped):
                self.budget.reserve("validation_service", "stopped-race")
        state = self.budget.state()
        self.assertEqual(state["consumed_total"], 1)
        self.assertEqual(state["reservations"]["stopped-race"]["status"], "STOPPED")

    def test_symlinks_and_hardlinks_are_rejected(self):
        outside = Path(self.temporary.name) / "outside.json"
        outside.write_text("{}"); (self.directory / "STOP").symlink_to(outside)
        with self.assertRaises(BudgetError):
            self.budget.reserve("validation_service", "bad-stop")
        (self.directory / "STOP").unlink()
        (self.directory / "state.json").unlink()
        (self.directory / "state.json").symlink_to(outside)
        with self.assertRaises(BudgetError):
            self.budget.state()
        linked = Path(self.temporary.name) / "linked-directory"
        linked.symlink_to(self.directory, target_is_directory=True)
        with self.assertRaises(BudgetError):
            DurableBudget(linked / "child", IDENTITY, CAPS, 3).initialize()
        with self.assertRaises(ValueError):
            DurableBudget(self.directory / ".." / "parent", IDENTITY, CAPS, 3)
        (self.directory / "state.json").unlink()
        (self.directory / "state.json").hardlink_to(outside)
        with self.assertRaises(BudgetError):
            self.budget.state()

    def test_corrupt_counters_duplicate_json_and_nonfinite_metadata_fail_closed(self):
        original = (self.directory / "state.json").read_text()
        obj = json.loads(original); obj["consumed_total"] = 1
        (self.directory / "state.json").write_text(json.dumps(obj))
        with self.assertRaises(BudgetError):
            self.budget.state()
        (self.directory / "state.json").write_text('{"schema":"a","schema":"b"}')
        with self.assertRaises(BudgetError):
            self.budget.state()
        (self.directory / "state.json").write_text(original)
        with self.assertRaises(ValueError):
            self.budget.reserve("validation_service", "nan", {"x": float("nan")})
        self.assertEqual(self.budget.state()["consumed_total"], 0)

    def test_atomic_replace_failure_keeps_prior_state_and_no_temporary_file(self):
        before = (self.directory / "state.json").read_bytes()
        with patch("rhythm.own_budget_v2.os.replace", side_effect=OSError("fixture disk failure")):
            with self.assertRaises(OSError):
                self.budget.reserve("validation_service", "not-committed")
        self.assertEqual((self.directory / "state.json").read_bytes(), before)
        self.assertFalse(list(self.directory.glob(".budget-*.tmp")))
        self.assertEqual(self.budget.state()["consumed_total"], 0)

    def test_crash_after_replace_remains_consumed_and_requires_explicit_failure_close(self):
        original = self.budget._write
        def persist_then_crash(*args, **kwargs):
            original(*args, **kwargs)
            raise OSError("fixture process failed after commit")
        with patch.object(self.budget, "_write", side_effect=persist_then_crash):
            with self.assertRaises(OSError):
                self.budget.reserve("validation_service", "committed")
        restart = DurableBudget(self.directory, IDENTITY, CAPS, 3)
        self.assertEqual(restart.state()["consumed_total"], 1)
        with self.assertRaises(BudgetError):
            restart.reserve("validation_service", "second")
        restart.finish("committed", "FAILED")
        self.assertEqual(restart.state()["consumed_total"], 1)

    def test_competing_processes_only_one_running_and_one_consumption(self):
        context = multiprocessing.get_context("fork")
        ready, results = context.Event(), context.Queue()
        processes = [context.Process(target=_competing_reservation,
                                    args=(str(self.directory), ready, results, key)) for key in ("a", "b")]
        for process in processes:
            process.start()
        ready.set()
        outcomes = [results.get(timeout=5) for _ in processes]
        for process in processes:
            process.join(timeout=5)
            if process.is_alive():
                process.terminate(); process.join()
                self.fail("budget process did not terminate")
            self.assertEqual(process.exitcode, 0)
        results.close(); results.join_thread()
        self.assertEqual(sum(value == "blocked" for _, value in outcomes), 1)
        self.assertEqual(self.budget.state()["consumed_total"], 1)


if __name__ == "__main__":
    unittest.main()
