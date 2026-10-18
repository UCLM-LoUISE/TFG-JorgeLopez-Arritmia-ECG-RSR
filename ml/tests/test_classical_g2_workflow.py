"""#127: supervisor, reservas y recuperación con procesos/artefactos ficticios."""
from contextlib import nullcontext
import multiprocessing
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import classical_g2_workflow as workflow
from test_attempt_ledger import fixture_history, prereg, ledger as ledger_module


LIMITS = {"maximum_wall_seconds": 7200, "maximum_process_rss_bytes": 10 * 1024 ** 3,
          "minimum_available_ram_bytes": 1}


def fixture_worker(directory):
    path = Path(directory) / "fixture_payload.json"
    workflow.create_json(path, {"fixture_value": 42})
    return {"fixture_sha256": workflow.sha256_file(path)}


def fixture_validator(directory, payload):
    path = Path(directory) / "fixture_payload.json"
    if (not isinstance(payload, dict) or payload.get("fixture_sha256") != workflow.sha256_file(path)
            or workflow.read_json(path) != {"fixture_value": 42}):
        raise ValueError("Fixture payload/hash inválido")


def held_lock(directory, entered, release):
    with workflow.campaign_lock(directory):
        entered.set()
        release.wait(10)


def fixture_spawn_worker(directory, action, arguments):
    """Target importable: solo JSON fabricado, sin estimadores ni datos reales."""
    from run_issue127_safe_tests import install_guards
    protected_bootstrap = bool(getattr(sys, "_issue127_spawn_protection_active", False))
    # En la reproducción RED también proteger la E/S de este worker. Esto no
    # sustituye la guarda temprana de bootstrap que la aserción exige.
    with nullcontext() if protected_bootstrap else install_guards(lazy=True):
        payload = {"fixture_value": 42,
                   "start_method": multiprocessing.get_start_method(),
                   "process_id": os.getpid(),
                   "arguments": arguments,
                   "protected_bootstrap": protected_bootstrap}
        path = Path(directory) / "fixture_spawn_payload.json"
        workflow.create_json(path, payload)
        if action == "fail":
            raise RuntimeError("fabricated spawned worker failure")
        if action == "wait":
            time.sleep(30)
        if action not in ("complete", "wait"):
            raise ValueError("Unknown fabricated action")
        return {"fixture_sha256": workflow.sha256_file(path)}


def fixture_spawn_validator(directory, payload):
    path = Path(directory) / "fixture_spawn_payload.json"
    if (not isinstance(payload, dict)
            or payload.get("fixture_sha256") != workflow.sha256_file(path)):
        raise ValueError("Fabricated spawn payload/hash mismatch")
    value = workflow.read_json(path)
    if (value.get("fixture_value") != 42 or value.get("start_method") != "spawn"
            or value.get("protected_bootstrap") is not True
            or type(value.get("process_id")) is not int or value["process_id"] <= 0):
        raise ValueError("Unprotected/non-spawn fabricated result")


class FakeProcess:
    def __init__(self, *, alive=True, exitcode=0, start_effect=None, stubborn=False):
        self.pid = 123456789
        self._alive, self.exitcode = alive, exitcode
        self.start_effect, self.stubborn = start_effect, stubborn
        self.terminated = self.killed = self.started = False

    def start(self):
        self.started = True
        if self.start_effect:
            self.start_effect()

    def is_alive(self):
        return self._alive

    def terminate(self):
        self.terminated = True
        if not self.stubborn:
            self._alive = False

    def kill(self):
        self.killed = True
        self._alive = False

    def join(self, timeout=None):
        pass


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="issue127_fake_workflow_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.history, _ = fixture_history(self.root)
        self.ledger = ledger_module.AttemptLedger(self.root / "attempts.json", self.history)
        # Solo infraestructura ficticia: persistir un ledger inicial vacío.
        self.ledger._write(self.ledger.read())
        self.initial_sha = workflow.sha256_file(self.ledger.path)
        self.campaign = self.root / "campaign"
        self.directory = self.campaign / "fixture_attempt"
        self.directory.mkdir(parents=True)
        self.attempt = "fixture_svm_screening"
        self.spec = prereg(family="SVM_RBF", representation="G2", resources={
            "cpu_threads": 4, "compute_backend": "cpu", "maximum_wall_seconds": 7200,
            "maximum_process_rss_bytes": 10 * 1024 ** 3})

    def complete_factory(self, **kwargs):
        directory = Path(kwargs["args"][0])
        def produce():
            workflow.create_json(directory / "worker_started.json", {"pid": 123456789, "create_time": 0.0})
            payload = fixture_worker(directory)
            workflow.create_json(directory / "worker_result.json", {"status": "COMPLETED", "payload": payload})
        return FakeProcess(alive=False, start_effect=produce)

    def execute(self, factory=None, **overrides):
        params = {"limits": LIMITS, "expected_ledger_sha": self.initial_sha,
                  "process_factory": self.complete_factory if factory is None else factory}
        params.update(overrides)
        return workflow.run_attempt(self.ledger, self.campaign, self.directory, self.attempt,
                                    self.spec, fixture_worker, (), fixture_validator, **params)

    def events(self):
        return [e for e in self.ledger.read()["events"] if e["attempt_id"] == self.attempt]

    def spawn_execute(self, action="complete", *, limits=None):
        # No process_factory: se ejercita exactamente la elección spawn productiva.
        arguments = {"fabricated_ids": ["fixture-a", "fixture-b"], "seed": 42}
        return workflow.run_attempt(
            self.ledger, self.campaign, self.directory, self.attempt, self.spec,
            fixture_spawn_worker, (action, arguments), fixture_spawn_validator,
            limits=LIMITS if limits is None else limits, expected_ledger_sha=self.initial_sha)

    def assert_spawn_started(self):
        marker = workflow.read_json(self.directory / "worker_started.json")
        payload = workflow.read_json(self.directory / "fixture_spawn_payload.json")
        self.assertEqual(payload["start_method"], "spawn")
        self.assertIs(payload["protected_bootstrap"], True)
        self.assertEqual(marker["pid"], payload["process_id"])
        self.assertNotEqual(marker["pid"], os.getpid())
        self.assertEqual(payload["arguments"], {"fabricated_ids": ["fixture-a", "fixture-b"], "seed": 42})
        return marker

    def test_production_spawn_completes_and_recovers_without_reexecution(self):
        result = self.spawn_execute()
        self.assertEqual(result["state"], "COMPLETED")
        self.assert_spawn_started()
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED", "COMPLETED"])
        before = {p.name: p.read_bytes() for p in self.directory.iterdir() if p.is_file()}
        ledger_before = self.ledger.path.read_bytes()
        with patch.object(workflow.multiprocessing, "get_context", side_effect=AssertionError("no relaunch")):
            recovered = self.spawn_execute()
        self.assertEqual(recovered, result)
        self.assertEqual(self.ledger.path.read_bytes(), ledger_before)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.directory.iterdir() if p.is_file()})
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_production_spawn_worker_failure_consumes_one_attempt(self):
        result = self.spawn_execute("fail")
        self.assertEqual(result["state"], "FAILED")
        self.assert_spawn_started()
        worker_result = workflow.read_json(self.directory / "worker_result.json")
        self.assertEqual(worker_result["status"], "FAILED")
        self.assertIn("fabricated spawned worker failure", worker_result["reason"])
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED", "FAILED"])
        before = self.ledger.path.read_bytes()
        with patch.object(workflow.multiprocessing, "get_context", side_effect=AssertionError("no retry")):
            self.assertEqual(self.spawn_execute("fail"), result)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_production_spawn_timeout_is_censored_and_not_retried(self):
        limits = {**LIMITS, "maximum_wall_seconds": 2.0}
        self.spec["resources"]["maximum_wall_seconds"] = limits["maximum_wall_seconds"]
        result = self.spawn_execute("wait", limits=limits)
        self.assertEqual(result["state"], "CENSORED")
        self.assertEqual(result["reason"], "WALL_LIMIT")
        marker = self.assert_spawn_started()
        with self.assertRaises(workflow.psutil.NoSuchProcess):
            workflow.psutil.Process(marker["pid"])
        self.assertFalse((self.directory / "worker_result.json").exists())
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED", "CENSORED"])
        before = self.ledger.path.read_bytes()
        with patch.object(workflow.multiprocessing, "get_context", side_effect=AssertionError("no retry")):
            self.assertEqual(self.spawn_execute("wait", limits=limits), result)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_production_spawn_supervisor_interruption_terminates_worker(self):
        def interrupt_after_worker_starts(process, limits):
            deadline = time.monotonic() + 5
            while not (self.directory / "fixture_spawn_payload.json").is_file():
                if not process.is_alive() or time.monotonic() > deadline:
                    self.fail("Fabricated spawn worker did not start")
                time.sleep(0.01)
            self.assertTrue(process.is_alive())
            raise KeyboardInterrupt("fabricated supervisor interruption")

        with patch.object(workflow, "supervise", side_effect=interrupt_after_worker_starts):
            with self.assertRaisesRegex(KeyboardInterrupt, "fabricated supervisor interruption"):
                self.spawn_execute("wait")
        marker = self.assert_spawn_started()
        with self.assertRaises(workflow.psutil.NoSuchProcess):
            workflow.psutil.Process(marker["pid"])
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED", "INTERRUPTED"])
        before = self.ledger.path.read_bytes()
        with patch.object(workflow.multiprocessing, "get_context", side_effect=AssertionError("no retry")):
            recovered = self.spawn_execute("wait")
        self.assertEqual(recovered["state"], "INTERRUPTED")
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_production_spawn_final_persistence_interruption_recovers_without_relaunch(self):
        transition = self.ledger.transition

        def fail_final(attempt, state, **kwargs):
            if state == "COMPLETED":
                raise OSError("fabricated final ledger interruption")
            return transition(attempt, state, **kwargs)

        with patch.object(self.ledger, "transition", side_effect=fail_final):
            with self.assertRaisesRegex(OSError, "fabricated final ledger interruption"):
                self.spawn_execute()
        self.assert_spawn_started()
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED"])
        before = {p.name: p.read_bytes() for p in self.directory.iterdir() if p.is_file()}
        with patch.object(workflow.multiprocessing, "get_context", side_effect=AssertionError("no relaunch")):
            recovered = self.spawn_execute()
        self.assertEqual(recovered["state"], "COMPLETED")
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED", "COMPLETED"])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.directory.iterdir() if p.is_file()})
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_real_cpu_process_end_to_end_without_estimator(self):
        result = self.execute(multiprocessing.get_context("fork").Process)
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED", "COMPLETED"])
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)
        self.assertGreater(workflow.read_json(self.directory / "worker_started.json")["pid"], 0)
        fixture_validator(self.directory, workflow.read_json(self.directory / "worker_result.json")["payload"])
        self.assertTrue((self.directory / "supervisor.json").is_file())

    def test_double_call_recovers_result_without_reserving_or_starting(self):
        first = self.execute()
        before = self.ledger.path.read_bytes()
        factory = Mock(side_effect=AssertionError("process relaunched"))
        second = self.execute(factory)
        self.assertEqual(second, first)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        factory.assert_not_called()

    def test_same_family_smoke_cannot_be_reserved_again_with_another_id(self):
        self.spec.update(category="technical_smoke", smoke_kind="initial")
        self.execute()
        self.attempt = "fixture_svm_second_smoke"
        self.directory = self.campaign / self.attempt
        self.directory.mkdir()
        with self.assertRaisesRegex(ValueError, "Smoke inicial"):
            self.execute(expected_ledger_sha=workflow.sha256_file(self.ledger.path))
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)
        self.assertEqual(self.ledger.budget()["categories"]["technical_smoke"]["used"], 1)

    def test_smoke_and_screening_use_distinct_nonfungible_categories(self):
        self.spec.update(category="technical_smoke", smoke_kind="initial")
        self.execute()
        self.attempt = "fixture_svm_screening_after_smoke"
        self.directory = self.campaign / self.attempt
        self.directory.mkdir()
        self.spec["category"] = "screening"
        self.spec.pop("smoke_kind")
        self.execute(expected_ledger_sha=workflow.sha256_file(self.ledger.path))
        budget = self.ledger.budget()
        self.assertEqual(budget["new_reserved_attempts"], 2)
        self.assertEqual(budget["categories"]["technical_smoke"]["used"], 1)
        self.assertEqual(budget["categories"]["screening"]["used"], 2)

    def test_concurrent_campaign_lock_rejects_second_caller(self):
        ctx = multiprocessing.get_context("fork")
        entered, release = ctx.Event(), ctx.Event()
        process = ctx.Process(target=held_lock, args=(self.campaign, entered, release))
        process.start()
        try:
            self.assertTrue(entered.wait(5))
            with self.assertRaises(BlockingIOError):
                self.execute()
            self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 0)
        finally:
            release.set()
            process.join(5)
            if process.is_alive():
                process.terminate()
                process.join(5)

    def test_ram_preflight_failure_does_not_consume(self):
        with patch.object(workflow.psutil, "virtual_memory", return_value=SimpleNamespace(available=0)):
            with self.assertRaisesRegex(RuntimeError, "BLOCKED_RAM"):
                self.execute()
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 0)
        self.assertEqual(workflow.sha256_file(self.ledger.path), self.initial_sha)

    def test_changed_ledger_snapshot_blocks_before_reservation(self):
        with self.assertRaisesRegex(RuntimeError, "snapshot"):
            self.execute(expected_ledger_sha="0" * 64)
        self.assertEqual(self.events(), [])

    def test_prerequisite_rechecked_under_lock_before_reservation(self):
        prerequisite = Mock(side_effect=ValueError('fabricated prerequisite corruption'))
        with self.assertRaisesRegex(ValueError, 'prerequisite'):
            self.execute(prerequisite=prerequisite)
        prerequisite.assert_called_once_with()
        self.assertEqual(self.events(), [])
        self.assertEqual(workflow.sha256_file(self.ledger.path), self.initial_sha)
        self.assertFalse((self.directory / 'resource_precheck.json').exists())

    def test_post_reservation_start_failure_is_consumed(self):
        def broken_factory(**kwargs):
            raise OSError("fabricated start failure")
        with self.assertRaisesRegex(OSError, "fabricated"):
            self.execute(broken_factory)
        self.assertEqual([e["state"] for e in self.events()], ["RESERVED", "STARTED", "FAILED"])
        self.assertEqual(self.ledger.budget()["categories"]["screening"]["used"], 2)
        self.assertEqual(self.ledger.budget()["categories"]["technical_smoke"]["used"], 0)

    def test_keyboard_interrupt_is_terminal_and_consumed(self):
        with patch.object(workflow, "supervise", side_effect=KeyboardInterrupt("fixture interrupt")):
            with self.assertRaises(KeyboardInterrupt):
                self.execute()
        self.assertEqual(self.events()[-1]["state"], "INTERRUPTED")
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_start_interrupt_after_process_begins_terminates_active_child(self):
        def interrupt():
            raise KeyboardInterrupt("started then interrupted")
        process = FakeProcess(alive=True, start_effect=interrupt, stubborn=True)
        with self.assertRaises(KeyboardInterrupt):
            self.execute(lambda **kwargs: process)
        self.assertTrue(process.started)
        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)
        self.assertFalse(process.is_alive())
        self.assertEqual(self.events()[-1]["state"], "INTERRUPTED")
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_nonconforming_payload_never_becomes_completed(self):
        with patch.object(workflow, "_result", side_effect=ValueError("reload fixture mismatch")):
            with self.assertRaisesRegex(ValueError, "reload"):
                self.execute()
        self.assertEqual(self.events()[-1]["state"], "FAILED")
        self.assertFalse((self.directory / "result.json").exists())

    def test_censored_supervisor_preserves_consumption_without_completed(self):
        with patch.object(workflow, "supervise", return_value={
                "state": "CENSORED", "reason": "RSS_LIMIT", "wall_seconds": 0.1,
                "sampled_peak_rss_bytes": 10 * 1024 ** 3 + 1, "rss_sampling_seconds": 0.05}):
            result = self.execute()
        self.assertEqual(result["state"], "CENSORED")
        self.assertEqual(self.events()[-1]["state"], "CENSORED")
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_completed_without_final_evidence_cannot_be_recovered_as_pass(self):
        self.execute()
        (self.directory / "result.json").unlink()
        with self.assertRaises((ValueError, RuntimeError)):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)

    def test_final_persisted_then_ledger_interrupted_recovers_without_execution(self):
        transition = self.ledger.transition
        def fail_final(attempt, state, **kwargs):
            if state == "COMPLETED":
                raise OSError("fabricated ledger persistence failure")
            return transition(attempt, state, **kwargs)
        with patch.object(self.ledger, "transition", side_effect=fail_final):
            with self.assertRaisesRegex(OSError, "persistence"):
                self.execute()
        self.assertEqual(self.events()[-1]["state"], "STARTED")
        self.assertTrue((self.directory / "result.json").exists())
        with patch.object(workflow, "run_attempt", side_effect=AssertionError("rerun")):
            recovered = workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(recovered["state"], "COMPLETED")
        self.assertEqual(len(self.events()), 3)
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_missing_worker_identity_is_blocked_without_guessing(self):
        self.ledger.reserve(self.attempt, self.spec)
        self.ledger.transition(self.attempt, "STARTED")
        before = self.ledger.path.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_UNKNOWN_WORKER"):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(before, self.ledger.path.read_bytes())

    def test_live_worker_cannot_be_reconciled(self):
        self.ledger.reserve(self.attempt, self.spec)
        self.ledger.transition(self.attempt, "STARTED")
        proc = workflow.psutil.Process(os.getpid())
        workflow.create_json(self.directory / "worker_started.json", {"pid": os.getpid(), "create_time": proc.create_time()})
        with self.assertRaisesRegex(RuntimeError, "STILL_ACTIVE"):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.events()[-1]["state"], "STARTED")

    def test_orphan_worker_result_without_supervisor_is_interrupted(self):
        self.ledger.reserve(self.attempt, self.spec)
        self.ledger.transition(self.attempt, "STARTED")
        workflow.create_json(self.directory / "worker_started.json", {"pid": 123456789, "create_time": 0.0})
        workflow.create_json(self.directory / "worker_result.json", {"status": "COMPLETED", "payload": fixture_worker(self.directory)})
        with patch.object(workflow.psutil, "Process", side_effect=workflow.psutil.NoSuchProcess(123456789)):
            result = workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(result["state"], "INTERRUPTED")
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_corrupt_worker_bytes_are_rejected_even_with_valid_payload(self):
        self.execute()
        path = self.directory / "worker_result.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)

    def test_corrupt_supervisor_bytes_are_rejected(self):
        self.execute()
        path = self.directory / "supervisor.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)

    def test_corrupt_final_identity_or_content_is_rejected(self):
        self.execute()
        path = self.directory / "result.json"
        result = workflow.read_json(path)
        result["attempt_id"] = "other_attempt"
        path.write_text(workflow.json.dumps(result), encoding="utf-8")
        with self.assertRaises(ValueError):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)

    def test_atomic_failure_before_reservation_is_not_consumed(self):
        with patch.object(workflow.os, "link", side_effect=OSError("atomic publish failure")):
            with self.assertRaisesRegex(OSError, "atomic"):
                self.execute()
        self.assertEqual(self.events(), [])
        self.assertEqual(list(self.directory.glob(".pending-*")), [])

    def test_atomic_result_failure_after_reservation_remains_failed(self):
        original = workflow.os.link
        def fail_result(source, destination, **kwargs):
            if Path(destination).name == "result.json":
                raise OSError("atomic result failure")
            return original(source, destination, **kwargs)
        with patch.object(workflow.os, "link", side_effect=fail_result):
            with self.assertRaisesRegex(OSError, "atomic result"):
                self.execute()
        self.assertEqual(self.events()[-1]["state"], "FAILED")
        self.assertFalse((self.directory / "result.json").exists())
        self.assertEqual(self.ledger.budget()["new_reserved_attempts"], 1)

    def test_create_only_never_overwrites_prior_evidence(self):
        path = self.directory / "prior.json"
        workflow.create_json(path, {"first": True})
        original = path.read_bytes()
        with self.assertRaises(FileExistsError):
            workflow.create_json(path, {"replacement": True})
        self.assertEqual(path.read_bytes(), original)

    def test_h6_reserve_error_before_persistence_allows_administrative_resume(self):
        with patch.object(self.ledger, 'reserve', side_effect=OSError('fabricated pre-reserve failure')):
            with self.assertRaisesRegex(OSError, 'pre-reserve'):
                self.execute()
        path = self.directory / 'resource_precheck.json'
        original = path.read_bytes()
        original_sha = workflow.sha256_file(path)
        self.assertEqual(self.events(), [])
        self.assertEqual(workflow.sha256_file(self.ledger.path), self.initial_sha)
        result = self.execute()
        self.assertEqual(result['state'], 'COMPLETED')
        self.assertEqual(path.read_bytes(), original)
        later = workflow.read_json(self.directory / 'resource_precheck_000002.json')
        self.assertEqual(later['previous_sha256'], original_sha)
        self.assertEqual(later['sequence'], 2)
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 1)

    def test_h6_reserve_error_after_persistence_never_reserves_or_starts_again(self):
        reserve = self.ledger.reserve
        def persisted_then_error(*args, **kwargs):
            reserve(*args, **kwargs)
            raise OSError('fabricated after reserve persistence')
        with patch.object(self.ledger, 'reserve', side_effect=persisted_then_error):
            with self.assertRaisesRegex(OSError, 'after reserve'):
                self.execute()
        original = (self.directory / 'resource_precheck.json').read_bytes()
        before = self.ledger.path.read_bytes()
        factory = Mock(side_effect=AssertionError('must not start'))
        with self.assertRaisesRegex(RuntimeError, 'BLOCKED_UNKNOWN_WORKER'):
            self.execute(factory)
        factory.assert_not_called()
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual((self.directory / 'resource_precheck.json').read_bytes(), original)
        self.assertFalse((self.directory / 'resource_precheck_000002.json').exists())
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 1)

    def test_h6_orphan_execution_markers_block_without_reserving(self):
        parent = self.directory
        for name in ('worker_started.json', 'worker_result.json', 'supervisor.json', 'result.json'):
            with self.subTest(marker=name):
                self.directory = parent / name.removesuffix('.json')
                self.directory.mkdir()
                path = self.directory / name
                workflow.create_json(path, {'fixture':True})
                original = path.read_bytes()
                with self.assertRaisesRegex(RuntimeError, 'BLOCKED_EXECUTION_EVIDENCE'):
                    self.execute()
                self.assertEqual(path.read_bytes(), original)
                self.assertFalse((self.directory / 'resource_precheck.json').exists())
        self.assertEqual(self.events(), [])
        self.assertEqual(workflow.sha256_file(self.ledger.path), self.initial_sha)

    def test_h6_dangling_worker_marker_blocks_without_reserving(self):
        (self.directory / 'worker_started.json').symlink_to(self.directory / 'missing.fixture')
        with self.assertRaisesRegex(RuntimeError, 'BLOCKED_EXECUTION_EVIDENCE'):
            self.execute()
        self.assertEqual(self.events(), [])

    def test_h6_broken_precheck_chain_blocks_without_overwriting(self):
        resources = {'available_ram_bytes':1, 'limits':LIMITS}
        workflow.create_json(self.directory / 'resource_precheck.json', resources)
        other = self.directory / 'resource_precheck_000002.json'
        workflow.create_json(other, dict(resources, attempt_id=self.attempt, sequence=2, previous_sha256='0' * 64))
        before = {p.name:p.read_bytes() for p in self.directory.glob('resource_precheck*.json')}
        with self.assertRaisesRegex(ValueError, 'enlace SHA'):
            self.execute()
        self.assertEqual(before, {p.name:p.read_bytes() for p in self.directory.glob('resource_precheck*.json')})
        self.assertEqual(self.events(), [])

    def test_h6_precheck_sequence_gap_blocks_without_reserving(self):
        resources = {'available_ram_bytes':1, 'limits':LIMITS}
        path = self.directory / 'resource_precheck.json'
        workflow.create_json(path, resources)
        workflow.create_json(self.directory / 'resource_precheck_000003.json',
                             dict(resources, attempt_id=self.attempt, sequence=3, previous_sha256=workflow.sha256_file(path)))
        with self.assertRaisesRegex(ValueError, 'Secuencia'):
            self.execute()
        self.assertEqual(self.events(), [])

    def test_h6_legacy_precheck_is_preserved_and_chained(self):
        path = self.directory / 'resource_precheck.json'
        workflow.create_json(path, {'available_ram_bytes':1, 'limits':LIMITS})
        original, expected = path.read_bytes(), workflow.sha256_file(path)
        self.assertEqual(self.execute()['state'], 'COMPLETED')
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(workflow.read_json(self.directory / 'resource_precheck_000002.json')['previous_sha256'], expected)

    def _h7_invalid_root(self, value):
        self.ledger.reserve(self.attempt, self.spec)
        self.ledger.transition(self.attempt, 'STARTED')
        path = self.directory / 'result.json'
        workflow.create_json(path, value)
        original, before = path.read_bytes(), self.ledger.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'BLOCKED_INVALID_RECOVERY_EVIDENCE'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        observations = list(self.directory.glob('recovery_invalid_*.json'))
        self.assertEqual(len(observations), 1)
        observation = workflow.read_json(observations[0])
        self.assertEqual(observation['evidence']['result.json'], workflow.sha256_file(path))
        persisted = observations[0].read_bytes()
        with self.assertRaisesRegex(ValueError, 'BLOCKED_INVALID_RECOVERY_EVIDENCE'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(observations[0].read_bytes(), persisted)
        self.assertEqual(len(list(self.directory.glob('recovery_invalid_*.json'))), 1)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_h7_list_result_root_is_controlled_and_preserved(self):
        self._h7_invalid_root([])

    def test_h7_null_result_root_is_controlled_and_preserved(self):
        self._h7_invalid_root(None)

    def test_h7_integer_result_root_is_controlled_and_preserved(self):
        self._h7_invalid_root(7)

    def test_h7_string_result_root_is_controlled_and_preserved(self):
        self._h7_invalid_root('fabricated')

    def _h7_started_invalid(self, marker):
        self.ledger.reserve(self.attempt, self.spec)
        self.ledger.transition(self.attempt, 'STARTED')
        workflow.create_json(self.directory / 'worker_started.json', marker)
        workflow.create_json(self.directory / 'result.json', [])
        return self.ledger.path.read_bytes(), (self.directory / 'result.json').read_bytes()

    def test_h7_invalid_result_with_live_worker_blocks_without_state_change(self):
        proc = workflow.psutil.Process(os.getpid())
        before, original = self._h7_started_invalid({'pid':os.getpid(), 'create_time':proc.create_time()})
        with self.assertRaisesRegex(ValueError, 'BLOCKED_INVALID_RECOVERY_EVIDENCE'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual((self.directory / 'result.json').read_bytes(), original)

    def test_h7_invalid_worker_identity_blocks_without_guessing(self):
        before, original = self._h7_started_invalid([])
        with self.assertRaisesRegex(ValueError, 'BLOCKED_INVALID_RECOVERY_EVIDENCE'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual((self.directory / 'result.json').read_bytes(), original)

    def test_h7_proven_dead_worker_records_failure_and_original_sha(self):
        _, original = self._h7_started_invalid({'pid':123456789, 'create_time':0.0})
        with patch.object(workflow.psutil, 'Process', side_effect=workflow.psutil.NoSuchProcess(123456789)):
            with self.assertRaisesRegex(ValueError, 'FAILED_INVALID_RECOVERY_EVIDENCE'):
                workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        event = self.events()[-1]
        self.assertEqual(event['state'], 'FAILED')
        evidence = self.directory / event['result']['invalid_evidence_file']
        self.assertEqual(workflow.sha256_file(evidence), event['result']['invalid_evidence_sha256'])
        self.assertEqual((self.directory / 'result.json').read_bytes(), original)
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 1)
        before = self.ledger.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'BLOCKED_INVALID_RECOVERY_EVIDENCE'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def _h7_altered_completed(self, name, value):
        path = self.directory / name
        path.write_text(workflow.json.dumps(value), encoding='utf-8')
        final = self.directory / 'result.json'
        result = workflow.read_json(final)
        key = 'supervisor_sha256' if name == 'supervisor.json' else 'worker_result_sha256'
        result[key] = workflow.sha256_file(path)
        if name == 'supervisor.json' and isinstance(value, dict):
            result['supervisor'] = value
        final.write_text(workflow.json.dumps(result), encoding='utf-8')
        return path.read_bytes(), final.read_bytes(), self.ledger.path.read_bytes()

    def test_h7_supervisor_nonobject_root_is_rejected_without_attribute_error(self):
        self.execute()
        original, final, before = self._h7_altered_completed('supervisor.json', [])
        with self.assertRaisesRegex(ValueError, 'Supervisor no confirma'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual((self.directory / 'supervisor.json').read_bytes(), original)
        self.assertEqual((self.directory / 'result.json').read_bytes(), final)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_h7_worker_nonobject_root_is_rejected_without_attribute_error(self):
        self.execute()
        original, final, before = self._h7_altered_completed('worker_result.json', None)
        with self.assertRaisesRegex(ValueError, 'Resultado worker inválido'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual((self.directory / 'worker_result.json').read_bytes(), original)
        self.assertEqual((self.directory / 'result.json').read_bytes(), final)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_h7_worker_nonobject_payload_rejected_before_validator(self):
        self.execute()
        self._h7_altered_completed('worker_result.json', {'status':'COMPLETED', 'payload':[]})
        validator = Mock(side_effect=AssertionError('must not reach validator'))
        with self.assertRaisesRegex(ValueError, 'Payload worker'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, validator)
        validator.assert_not_called()

    def test_h7_nested_result_supervisor_type_is_controlled(self):
        self.execute()
        path = self.directory / 'result.json'
        result = workflow.read_json(path)
        result['supervisor'] = []
        path.write_text(workflow.json.dumps(result), encoding='utf-8')
        before = self.ledger.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Supervisor anidado'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_h7_nested_event_result_type_is_controlled(self):
        self.execute()
        event = dict(self.events()[-1], result=[])
        before = self.ledger.path.read_bytes()
        with patch.object(workflow, 'attempt_state', return_value=event):
            with self.assertRaisesRegex(ValueError, 'Resultado terminal no coincide'):
                workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_h7_nested_numeric_telemetry_is_rejected(self):
        self.execute()
        telemetry = workflow.read_json(self.directory / 'supervisor.json')
        telemetry['wall_seconds'] = []
        self._h7_altered_completed('supervisor.json', telemetry)
        with self.assertRaisesRegex(ValueError, 'Telemetría numérica'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)

    def test_h7_oversized_numeric_telemetry_has_controlled_rejection(self):
        self.execute()
        telemetry = workflow.read_json(self.directory / 'supervisor.json')
        telemetry['wall_seconds'] = 10 ** 1000
        self._h7_altered_completed('supervisor.json', telemetry)
        before = self.ledger.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'BLOCKED_INVALID_RECOVERY_EVIDENCE'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_h7_oversized_worker_clock_is_ambiguous_without_state_change(self):
        before, original = self._h7_started_invalid({'pid':123456789, 'create_time':10 ** 1000})
        with self.assertRaisesRegex(ValueError, 'BLOCKED_INVALID_RECOVERY_EVIDENCE'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual((self.directory / 'result.json').read_bytes(), original)

    def test_h7_over_limit_completed_evidence_cannot_be_recovered(self):
        self.execute()
        telemetry = workflow.read_json(self.directory / 'supervisor.json')
        telemetry['wall_seconds'] = 7200.1
        self._h7_altered_completed('supervisor.json', telemetry)
        before = self.ledger.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'excede límites reservados'):
            workflow.reconcile(self.ledger, self.directory, self.attempt, fixture_validator)
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_h8_censored_dead_worker_keeps_reservation_consumed(self):
        supervise = workflow.supervise
        def final_wall(process, limits):
            return supervise(process, limits, clock=Mock(side_effect=[0.0, 7200.1]))
        with patch.object(workflow, 'supervise', side_effect=final_wall):
            result = self.execute()
        self.assertEqual(result['state'], 'CENSORED')
        self.assertEqual(result['reason'], 'WALL_LIMIT')
        self.assertEqual(self.events()[-1]['state'], 'CENSORED')
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 1)


class ResourceSupervisorTests(unittest.TestCase):
    def test_h8_dead_worker_over_wall_limit_is_censored(self):
        result = workflow.supervise(FakeProcess(alive=False, exitcode=0), LIMITS,
                                    clock=Mock(side_effect=[0.0, 7200.1]), memory=lambda: 1)
        self.assertEqual(result['state'], 'CENSORED')
        self.assertEqual(result['reason'], 'WALL_LIMIT')
        self.assertEqual(result['wall_seconds'], 7200.1)

    def test_h8_exact_wall_limit_remains_completed(self):
        result = workflow.supervise(FakeProcess(alive=False), LIMITS,
                                    clock=Mock(side_effect=[0.0, 7200.0]))
        self.assertEqual(result['state'], 'COMPLETED')
        self.assertEqual(result['wall_seconds'], 7200.0)

    def test_h8_nonzero_exit_over_limit_is_censored(self):
        result = workflow.supervise(FakeProcess(alive=False, exitcode=7), LIMITS,
                                    clock=Mock(side_effect=[0.0, 7200.1]))
        self.assertEqual(result['state'], 'CENSORED')
        self.assertEqual(result['reason'], 'WALL_LIMIT')

    def test_h8_observed_rss_cause_survives_slow_shutdown(self):
        result = workflow.supervise(FakeProcess(), LIMITS, clock=Mock(side_effect=[0.0, 0.1, 7200.1]),
                                    memory=lambda: 10 * 1024 ** 3 + 1, sleep=lambda _:None)
        self.assertEqual(result['state'], 'CENSORED')
        self.assertEqual(result['reason'], 'RSS_LIMIT')
        self.assertEqual(result['rss_samples'], 1)

    def test_h8_no_rss_sample_is_unmeasured_without_invented_zero(self):
        memory = Mock(side_effect=AssertionError('dead process must not be sampled'))
        result = workflow.supervise(FakeProcess(alive=False), LIMITS,
                                    clock=Mock(side_effect=[0.0, 1.0]), memory=memory)
        self.assertIsNone(result['sampled_peak_rss_bytes'])
        self.assertEqual(result['rss_samples'], 0)
        self.assertEqual(result['rss_observation_status'], 'NOT_MEASURED')
        memory.assert_not_called()

    def test_wall_limit_actively_terminates_process(self):
        process = FakeProcess()
        clock = Mock(side_effect=[0.0, 7200.1, 7200.2])
        result = workflow.supervise(process, LIMITS, clock=clock, memory=lambda: 1, sleep=lambda _: None)
        self.assertEqual(result["state"], "CENSORED")
        self.assertEqual(result["reason"], "WALL_LIMIT")
        self.assertTrue(process.terminated)

    def test_rss_limit_terminates_then_kills_stubborn_worker(self):
        process = FakeProcess(stubborn=True)
        result = workflow.supervise(process, LIMITS, clock=Mock(side_effect=[0.0, 0.1, 0.2]),
                                    memory=lambda: 10 * 1024 ** 3 + 1, sleep=lambda _: None)
        self.assertEqual(result["state"], "CENSORED")
        self.assertEqual(result["reason"], "RSS_LIMIT")
        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)

    def test_supervisor_interrupt_kills_active_process(self):
        process = FakeProcess(stubborn=True)
        with self.assertRaises(KeyboardInterrupt):
            workflow.supervise(process, LIMITS, clock=lambda: 0.0, memory=lambda: 1,
                               sleep=Mock(side_effect=KeyboardInterrupt()))
        self.assertTrue(process.terminated)
        self.assertTrue(process.killed)

    def test_nonzero_exit_cannot_report_completed(self):
        result = workflow.supervise(FakeProcess(alive=False, exitcode=7), LIMITS,
                                    clock=Mock(side_effect=[0.0, 1.0]), memory=lambda: 1)
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual(result["reason"], "WORKER_EXIT_7")

    def test_nonfinite_or_invalid_limits_rejected(self):
        for value in (0, -1, True, float("nan"), float("inf")):
            limits = {**LIMITS, "maximum_wall_seconds": value}
            with self.subTest(value=value), self.assertRaises(ValueError):
                workflow.resource_preflight(limits, available=10**12)

    def test_invalid_rss_terminates_worker_instead_of_false_pass(self):
        process = FakeProcess()
        with self.assertRaises(ValueError):
            workflow.supervise(process, LIMITS, clock=lambda: 0.0, memory=lambda: -1)
        self.assertTrue(process.terminated)


if __name__ == "__main__":
    unittest.main()
