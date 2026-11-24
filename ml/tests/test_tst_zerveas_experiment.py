"""#137 orchestration fixtures: fabricated data, temporary ledger, no ECG/CUDA."""
from contextlib import ExitStack
from copy import deepcopy
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import tst_zerveas_experiment as experiment
from cost_protocol import ENVIRONMENT_FIELDS, make_cost_policy, validate_cost_record
from attempt_ledger import AttemptLedger
from evaluation_guards import digest_json, sha256_file
from fcn_experiment import write_json
from test_attempt_ledger import fixture_history, prereg
from tst_zerveas_preregistration import (CONTRACT_HASH, PREPARATION_REF, SOURCE_VERSIONS,
                                         SPLIT_SHA, proposed_config)


IMPL = {"files": {"fabricated_implementation.py": "c" * 64}}
IMPL["sha256"] = digest_json(IMPL["files"])


def fabricated_gate():
    evidence = {"scope": "FABRICATED_CPU_POLICY_FIXTURE_ONLY"}
    return {"compatible": True, "status": "GATE_PENDING_POLICY_DECISION",
            "evidence": evidence, "evidence_sha256": digest_json(evidence)}


def fabricated_authorization(config, gate, *, ledger_sha="b" * 64):
    """A test-only mapping; never persisted outside the isolated fixture TMP."""
    common = {"issue": 137, "approved": True, "approved_by": "FABRICATED_CPU_TEST_OPERATOR",
              "config_hash": config["config_hash"], "implementation_hash": IMPL["sha256"]}
    return {**common, "schema": "rhythm_tst_screening_authorization/1.0.0",
            "family": "TST_Zerveas", "kind": "screening", "decision": "GO",
            "attempt_id": config["attempt_ids"]["screening"], "ledger_sha256": ledger_sha,
            "development_access": True, "cost_measurements_approved": True,
            "recipe_approval": {**common, "schema": "rhythm_tst_recipe_acceptance/1.0.0",
                                "decision": "APPROVE_RECIPE"},
            "gate_approval": {**common, "schema": "rhythm_tst_gate_acceptance/1.0.0",
                              "decision": "ACCEPT_HISTORICAL_GATE",
                              "evidence_sha256": gate["evidence_sha256"]}}


def fake_worker(directory, failure=None):
    """Real protected spawn, but only fabricated JSON and no model imports."""
    if not getattr(sys, "_issue127_spawn_protection_active", False):
        raise RuntimeError("UNPROTECTED_FIXTURE_WORKER")
    path = Path(directory) / "fabricated_payload.json"
    experiment.workflow.create_json(path, {"fabricated": True, "issue": 137})
    if failure == "interrupt":
        raise KeyboardInterrupt("FABRICATED_INTERRUPT")
    if failure:
        raise RuntimeError("FABRICATED_FAILURE_AFTER_PERSISTENCE")
    return {"sha256": sha256_file(path)}


def fake_validator(directory, payload):
    if payload != {"sha256": sha256_file(Path(directory) / "fabricated_payload.json")}:
        raise ValueError("Fabricated worker payload has changed")


class FailClosedExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = proposed_config()
        self.gate = fabricated_gate()
        self.relative = experiment.CAMPAIGN + "/authorizations/fabricated_cpu_only.json"
        self.path = self.root / self.relative
        self.path.parent.mkdir(parents=True)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(experiment, "load_config", return_value=self.config))
        self.stack.enter_context(patch.object(experiment, "implementation_identity", return_value=IMPL))
        self.stack.enter_context(patch.object(experiment, "ignored", return_value=None))
        self.metadata = self.stack.enter_context(patch.object(
            experiment, "load_metadata", side_effect=AssertionError("NO_REAL_METADATA")))
        self.gate_probe = self.stack.enter_context(patch.object(
            experiment, "gate_evidence", side_effect=AssertionError("NO_PRIVATE_GATE_PROBE")))
        self.resources = self.stack.enter_context(patch.object(
            experiment, "parent_environment", side_effect=AssertionError("NO_GPU_RESOURCE_PROBE")))
        self.ledger = self.stack.enter_context(patch.object(
            experiment, "ledger_for", side_effect=AssertionError("NO_REAL_LEDGER")))
        self.run = self.stack.enter_context(patch.object(
            experiment.workflow, "run_attempt", side_effect=AssertionError("NO_RESERVATION")))

    def execute(self, relative=None):
        return experiment.execute(self.root, self.relative if relative is None else relative, "b" * 64)

    def no_execution(self):
        self.metadata.assert_not_called()
        self.resources.assert_not_called()
        self.ledger.assert_not_called()
        self.run.assert_not_called()

    def test_absent_authorization_stops_before_private_gate_metadata_and_resources(self):
        with self.assertRaises(FileNotFoundError):
            self.execute()
        self.gate_probe.assert_not_called()
        self.no_execution()

    def test_foreign_authorization_path_is_rejected_before_any_open(self):
        with patch.object(experiment, "read_json", side_effect=AssertionError("NO_FILE_OPEN")):
            for relative in ("ml/data/raw/test.json", "outside.json", "/tmp/foreign.json"):
                with self.subTest(path=relative), self.assertRaises(PermissionError):
                    self.execute(relative)
        self.gate_probe.assert_not_called()
        self.no_execution()

    def test_draft_go_is_rejected_before_private_gate_or_metadata(self):
        auth = fabricated_authorization(self.config, self.gate)
        for change in ({"approved": False}, {"decision": "PENDING"}):
            write_json(self.path, {**auth, **change}, replace=self.path.exists())
            with self.subTest(change=change), self.assertRaises(PermissionError):
                self.execute()
        self.gate_probe.assert_not_called()
        self.no_execution()

    def test_missing_recipe_acceptance_blocks_before_historical_gate_reads(self):
        auth = fabricated_authorization(self.config, self.gate)
        auth["recipe_approval"] = None
        write_json(self.path, auth)
        with self.assertRaises(PermissionError):
            self.execute()
        self.gate_probe.assert_not_called()
        self.no_execution()

    def test_pending_gate_is_not_accepted_by_the_runner(self):
        auth = fabricated_authorization(self.config, self.gate)
        auth["gate_approval"] = None
        write_json(self.path, auth)
        self.gate_probe.side_effect = None
        self.gate_probe.return_value = self.gate
        with self.assertRaises(PermissionError):
            self.execute()
        self.gate_probe.assert_not_called()
        self.no_execution()

    def test_changed_gate_evidence_cannot_reuse_the_fixture_acceptance(self):
        auth = fabricated_authorization(self.config, self.gate)
        write_json(self.path, auth)
        self.gate_probe.side_effect = None
        altered = fabricated_gate()
        altered["evidence"] = {"scope": "FABRICATED_CHANGED_GATE"}
        altered["evidence_sha256"] = digest_json(altered["evidence"])
        self.gate_probe.return_value = altered
        with self.assertRaises(PermissionError):
            self.execute()
        self.no_execution()

    def test_static_description_is_explicitly_not_an_authorization(self):
        result = experiment.describe(self.root)
        self.assertEqual(result["state"], "STATIC_DESCRIPTION_NOT_AUTHORIZATION_OR_ATTEMPT_COUNT")
        self.assertEqual(result["phase_b"], "BLOCKED_BEFORE_RESERVATION")
        self.assertEqual(result["science_fit"], "NOT_PERFORMED")
        self.gate_probe.assert_not_called()
        self.no_execution()

    def test_cli_cannot_execute_without_all_external_arguments(self):
        with patch.object(experiment, "execute", side_effect=AssertionError("NO_EXECUTION")) as invoke:
            for args in (("--execute",), ("--execute", "--authorization", "fixture.json"),
                         ("--execute", "--ledger-sha256", "b" * 64), ("--smoke",), ("--recover",)):
                with self.subTest(args=args), self.assertRaises(SystemExit) as raised:
                    experiment.main(list(args))
                self.assertEqual(raised.exception.code, 2)
            invoke.assert_not_called()


class WorkerAuthorizationTests(unittest.TestCase):
    """The real worker must reject invalid GO before every private boundary."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config, self.gate = proposed_config(), fabricated_gate()
        self.relative = experiment.CAMPAIGN + "/authorizations/fabricated_worker_only.json"
        self.path = self.root / self.relative
        self.path.parent.mkdir(parents=True)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(experiment, "load_config", return_value=self.config))
        self.stack.enter_context(patch.object(experiment, "implementation_identity", return_value=IMPL))
        self.stack.enter_context(patch.object(experiment, "ignored", return_value=None))
        self.boundaries = {}
        for name in ("gate_evidence", "load_metadata", "worker_environment", "parent_environment",
                     "load_amplitudes", "ledger_for", "_screening"):
            self.boundaries[name] = self.stack.enter_context(patch.object(
                experiment, name, side_effect=AssertionError("FORBIDDEN_WORKER_BOUNDARY_" + name)))

    def invoke(self):
        return experiment.worker(self.root / "unused_worker_destination", self.root, self.relative, "a" * 64)

    def no_private_access(self):
        for operation in self.boundaries.values():
            operation.assert_not_called()

    def test_missing_worker_go_rejected_before_historical_gate_and_data(self):
        with self.assertRaises(FileNotFoundError):
            self.invoke()
        self.no_private_access()

    def test_malformed_worker_go_rejected_before_historical_gate_and_data(self):
        self.path.write_text('{"approved":true,"decision":', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.invoke()
        self.no_private_access()

    def test_revoked_worker_go_rejected_before_historical_gate_and_data(self):
        auth = fabricated_authorization(self.config, self.gate)
        for change in ({"approved": False}, {"decision": "REVOKED"}):
            write_json(self.path, {**auth, **change}, replace=self.path.exists())
            with self.subTest(change=change), self.assertRaises(PermissionError):
                self.invoke()
        self.no_private_access()

    def test_worker_cannot_accept_foreign_recipe_or_runtime_identity_before_gate(self):
        auth = fabricated_authorization(self.config, self.gate)
        for change in ({"config_hash": "d" * 64}, {"implementation_hash": "e" * 64}):
            write_json(self.path, {**auth, **change}, replace=self.path.exists())
            with self.subTest(change=change), self.assertRaises(PermissionError):
                self.invoke()
        self.no_private_access()

    def test_missing_recipe_or_gate_acceptance_is_not_a_worker_permission(self):
        auth = fabricated_authorization(self.config, self.gate)
        for missing in ("recipe_approval", "gate_approval"):
            write_json(self.path, {**auth, missing: None}, replace=self.path.exists())
            with self.subTest(missing=missing), self.assertRaises(PermissionError):
                self.invoke()
        self.no_private_access()


class SingleReservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        history, _ = fixture_history(self.root)
        self.register = AttemptLedger(self.root / "fabricated_attempts.json", history)
        self.attempt = "fabricated_tst_screening"
        self.registration = prereg(family="TST_Zerveas")

    def test_transition_is_forbidden_without_this_calls_reservation(self):
        guarded = experiment._UnreservedAttempt(self.register, self.attempt)
        with self.assertRaises(RuntimeError):
            guarded.transition(self.attempt, "STARTED")
        self.assertEqual(self.register.read()["events"], [])

    def test_foreign_attempt_cannot_be_reserved(self):
        guarded = experiment._UnreservedAttempt(self.register, self.attempt)
        with self.assertRaises(RuntimeError):
            guarded.reserve("fabricated_other_attempt", self.registration)
        self.assertEqual(self.register.read()["events"], [])

    def test_existing_reserved_or_terminal_id_never_reenters(self):
        self.register.reserve(self.attempt, self.registration)
        for state in ("RESERVED", "FAILED"):
            if state == "FAILED":
                self.register.transition(self.attempt, state, reason="FABRICATED_PREVIOUS_FAILURE")
            before = sha256_file(self.register.path)
            guarded = experiment._UnreservedAttempt(self.register, self.attempt)
            with self.subTest(state=state), self.assertRaises(RuntimeError):
                guarded.read()
            self.assertEqual(before, sha256_file(self.register.path))

    def test_one_reservation_and_no_foreign_transition(self):
        guarded = experiment._UnreservedAttempt(self.register, self.attempt)
        guarded.reserve(self.attempt, self.registration)
        guarded.transition(self.attempt, "STARTED")
        with self.assertRaises(RuntimeError):
            guarded.reserve(self.attempt, self.registration)
        with self.assertRaises(RuntimeError):
            guarded.transition("fabricated_other_attempt", "FAILED")
        guarded.transition(self.attempt, "FAILED", reason="FABRICATED_FAILURE")
        events = self.register.read()["events"]
        self.assertEqual([event["state"] for event in events], ["RESERVED", "STARTED", "FAILED"])
        self.assertEqual(sum(event["state"] == "RESERVED" for event in events), 1)


class SharedSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        history, _ = fixture_history(self.root)
        self.register = AttemptLedger(self.root / "fabricated_attempts.json", history)
        self.register.reserve("fabricated_bilstm_previous", prereg(family="BiLSTM"))
        self.register.transition("fabricated_bilstm_previous", "FAILED", reason="FABRICATED_OLD_FAILURE")
        self.historical = deepcopy(self.register.read()["events"])
        self.directory = self.root / "fabricated_tst_attempt"
        self.directory.mkdir()
        self.campaign = self.root / experiment.GLOBAL_CAMPAIGN
        self.attempt = "fabricated_tst_screening"
        self.registration = prereg(family="TST_Zerveas", resources={
            "compute_backend": "cpu", "cpu_threads": 4,
            "maximum_wall_seconds": 30, "maximum_process_rss_bytes": 10 * 1024**3})
        self.limits = {"minimum_available_ram_bytes": 1, "maximum_wall_seconds": 30,
                       "maximum_process_rss_bytes": 10 * 1024**3}

    def run_fixture(self, failure=None):
        return experiment.workflow.run_attempt(
            experiment._UnreservedAttempt(self.register, self.attempt), self.campaign,
            self.directory, self.attempt, self.registration, fake_worker, (failure,), fake_validator,
            limits=self.limits, expected_ledger_sha=sha256_file(self.register.path))

    def test_success_preserves_historical_failure_and_refuses_second_execution(self):
        result = self.run_fixture()
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(self.register.read()["events"][:2], self.historical)
        before = sha256_file(self.register.path)
        with patch.object(experiment.workflow.multiprocessing, "get_context",
                          side_effect=AssertionError("SECOND_WORKER_FORBIDDEN")):
            with self.assertRaises(RuntimeError):
                self.run_fixture()
        self.assertEqual(before, sha256_file(self.register.path))

    def test_worker_failure_keeps_partial_evidence_and_consumed_temporary_budget(self):
        before = self.register.budget()
        result = self.run_fixture("error")
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual(self.register.read()["events"][:2], self.historical)
        states = [event["state"] for event in self.register.read()["events"]
                  if event["attempt_id"] == self.attempt]
        self.assertEqual(states, ["RESERVED", "STARTED", "FAILED"])
        after = self.register.budget()
        self.assertEqual(after["categories"]["screening"]["used"],
                         before["categories"]["screening"]["used"] + 1)
        self.assertEqual(after["prefreeze_scientific"]["used"],
                         before["prefreeze_scientific"]["used"] + 1)
        self.assertTrue((self.directory / "fabricated_payload.json").is_file())

    def test_worker_keyboard_interrupt_is_preserved_as_the_shared_failure_contract(self):
        # #120's child boundary persists every child exception as FAILED.
        # Do not relabel it as a supervisor interruption or retry its worker.
        result = self.run_fixture("interrupt")
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual(result["reason"], "WORKER_EXIT_1")
        worker_evidence = experiment.read_json(self.directory / "worker_result.json")
        self.assertEqual(worker_evidence["status"], "FAILED")
        self.assertIn("KeyboardInterrupt", worker_evidence["reason"])
        states = [event["state"] for event in self.register.read()["events"]
                  if event["attempt_id"] == self.attempt]
        self.assertEqual(states, ["RESERVED", "STARTED", "FAILED"])
        self.assertTrue((self.directory / "fabricated_payload.json").is_file())

    def test_supervisor_interrupt_stays_terminal_without_retry_or_refund(self):
        with patch.object(experiment.workflow, "supervise", side_effect=KeyboardInterrupt("FIXTURE_PARENT")):
            with self.assertRaises(KeyboardInterrupt):
                self.run_fixture()
        states = [event["state"] for event in self.register.read()["events"]
                  if event["attempt_id"] == self.attempt]
        self.assertEqual(states, ["RESERVED", "STARTED", "INTERRUPTED"])

    def test_global_mutex_blocks_before_any_reservation(self):
        before = sha256_file(self.register.path)
        with experiment.workflow.campaign_lock(self.campaign):
            with self.assertRaises((BlockingIOError, RuntimeError)):
                self.run_fixture()
        self.assertEqual(before, sha256_file(self.register.path))

    def test_failed_resource_preflight_never_reserves(self):
        before = sha256_file(self.register.path)
        with patch.object(experiment.workflow, "resource_preflight",
                          side_effect=RuntimeError("FABRICATED_RESOURCE_BLOCKED")):
            with self.assertRaisesRegex(RuntimeError, "FABRICATED_RESOURCE_BLOCKED"):
                self.run_fixture()
        self.assertEqual(before, sha256_file(self.register.path))


class CostAttributionTests(unittest.TestCase):
    def artificial_costs(self, *, validation_rows=None, environment_override=None):
        """Fake clock/predictor on numeric toys; CUDA metadata is fabricated."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "fabricated_model.bin").write_bytes(b"NOT_A_MODEL")
        write_json(root / "fabricated_recipe.json", {"artificial": True})
        rows = validation_rows if validation_rows is not None else [
            {"window_id": f"fabricated_cost_{index}", "group_id": f"toy_group_{index % 3}",
             "split": "validation"} for index in range(100)]
        policy = make_cost_policy(rows, "a" * 64)
        windows = [[float(index), float(index + 1)] for index in range(len(rows))]
        environment = {"hardware_id": "FABRICATED_CPU_FIXTURE", "cpu_model": "fake CPU",
            "logical_cpus": 4, "ram_bytes": 10000, "gpu_model": "FAKE_GPU_NEVER_QUERIED",
            "gpu_count": 1, "cuda_available": True, "cuda_runtime_version": "fake-runtime",
            "cuda_driver_version": "fake-driver", "python_version": "fake-python",
            "libraries": {"fixture": "1.0"}, "threads": 4, "training_batch_size": 1,
            "seed": 42, "determinism": experiment.cost_determinism_metadata({
                **proposed_config()["determinism"], "seed": 42, "threads": 4})}
        if environment_override is not None:
            environment = deepcopy(environment_override)
        invocations = []
        sync = Mock()
        tick = iter(index / 100 for index in range(1000))

        def fake_predictor(window):
            invocations.append(window)
            return 1, .8, {"preparation_wall_seconds": .002,
                             "transfer_wall_seconds": .001, "model_wall_seconds": .004}

        record, observations = experiment.measure_inference_costs(
            policy=policy, validation_rows=rows, windows=windows, predict_one=fake_predictor,
            environment=environment, root=root, fit_wall_seconds=12.5, peak_rss_bytes=1234,
            peak_cuda_allocated_bytes=2048, peak_cuda_reserved_bytes=4096,
            parameter_counts={"total": 758274, "trainable": 758274},
            artifact_paths=[{"path": "fabricated_model.bin", "role": "model", "format": "fixture"},
                            {"path": "fabricated_recipe.json", "role": "recipe", "format": "json"}],
            clock=lambda: next(tick), synchronize=sync,
            execution_context={"method_id": "TST_Zerveas", "backend": "pytorch",
                "device_type": "cuda", "uses_g1": False, "uses_g2": False,
                "uses_host_device_transfer": True, "parameter_count_policy": "COUNTED"})
        return experiment.cost_provenance(record), observations, policy, invocations, sync

    def test_cost_interfaces_rebuild_100_fixed_ids_10_warmups_and_separate_boundaries(self):
        costs, observations, policy, calls, synchronize = self.artificial_costs()
        experiment.validate_cost_evidence(costs, observations, policy, 12.5)
        self.assertEqual(costs["status"], "MEASURED")  # Fabricated clock contract, not real costs.
        self.assertEqual(len(calls), 110)
        self.assertEqual(synchronize.call_count, 220)
        self.assertEqual(len(observations["warmups"]), 10)
        self.assertEqual(len(observations["measurements"]), 100)
        self.assertEqual([row["window_id"] for row in observations["measurements"]],
                         policy["selected_window_ids"])
        self.assertEqual(costs["execution_context"]["method_id"], "TST_Zerveas")
        self.assertEqual(costs["timings"]["fit_wall_seconds"]["value"], 12.5)
        self.assertAlmostEqual(costs["timings"]["model_wall_seconds"]["value"], .4)
        self.assertAlmostEqual(costs["timings"]["transfer_wall_seconds"]["value"], .1)
        self.assertAlmostEqual(costs["timings"]["preparation_wall_seconds"]["value"], .2)
        self.assertAlmostEqual(costs["timings"]["full_inference_wall_seconds"]["value"], 1.)

    def test_cost_validation_rejects_foreign_family_or_tampered_observations(self):
        costs, observations, policy, _, _ = self.artificial_costs()
        foreign = deepcopy(costs)
        foreign["execution_context"]["method_id"] = "FCN_1D"
        with self.assertRaises(ValueError):
            experiment.validate_cost_evidence(foreign, observations, policy, 12.5)
        tampered = deepcopy(observations)
        tampered["measurements"][0]["elapsed_seconds"] *= 2
        with self.assertRaises(ValueError):
            experiment.validate_cost_evidence(costs, tampered, policy, 12.5)

    def test_preregistration_platform_does_not_leak_into_strict_cost_environment(self):
        costs, _, policy, _, _ = self.artificial_costs()
        preregistration_environment = {**deepcopy(costs["environment"]),
                                      "platform": "FABRICATED_PREREG_PLATFORM"}
        before = deepcopy(preregistration_environment)
        converted = experiment.cost_environment(preregistration_environment)
        self.assertEqual(set(converted), set(ENVIRONMENT_FIELDS))
        self.assertNotIn("platform", converted)
        self.assertEqual(converted["training_batch_size"], 1)
        checked = deepcopy(costs)
        checked["environment"] = converted
        self.assertTrue(validate_cost_record(checked, policy))
        converted["libraries"]["changed_fixture"] = "2"
        self.assertEqual(preregistration_environment, before)

    def test_benchmark_passes_strict_cost_metadata_without_calling_a_cuda_predictor(self):
        costs, observations, policy, _, _ = self.artificial_costs()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = {part: root / part for part in ("reports", "models")}
            for directory in output.values():
                directory.mkdir()
            environment = {**deepcopy(costs["environment"]), "platform": "FABRICATED_PLATFORM"}
            parameter = SimpleNamespace(numel=lambda: 758274, requires_grad=True)
            model = SimpleNamespace(parameters=lambda: [parameter])
            with ExitStack() as stack:
                measure = stack.enter_context(patch.object(experiment, "measure_inference_costs",
                    return_value=(deepcopy(costs), observations)))
                stack.enter_context(patch.object(experiment, "peak_rss", return_value=1234))
                stack.enter_context(patch.object(experiment.torch.cuda, "max_memory_allocated", return_value=2048))
                stack.enter_context(patch.object(experiment.torch.cuda, "max_memory_reserved", return_value=4096))
                result = experiment.benchmark(root, proposed_config(), IMPL,
                    {"cost_policy": policy}, {"validation": []}, output, model, [],
                    {"fit_wall_seconds": 12.5}, environment, Mock())
            self.assertEqual(result, costs)
            metadata = measure.call_args.kwargs["environment"]
            self.assertEqual(set(metadata), set(ENVIRONMENT_FIELDS))
            self.assertEqual(metadata["training_batch_size"], 1)
            self.assertNotIn("platform", metadata)
            self.assertTrue(callable(measure.call_args.kwargs["predict_one"]))

    def test_benchmark_retains_final_lifetime_peaks_without_repeating_observations(self):
        costs, observations, policy, original_calls, _ = self.artificial_costs()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = {part: root / part for part in ("reports", "models")}
            for directory in output.values():
                directory.mkdir()
            parameter = SimpleNamespace(numel=lambda: 758274, requires_grad=True)
            model = SimpleNamespace(parameters=lambda: [parameter])
            with ExitStack() as stack:
                measure = stack.enter_context(patch.object(experiment, "measure_inference_costs",
                    return_value=(deepcopy(costs), observations)))
                rss = stack.enter_context(patch.object(experiment, "peak_rss", side_effect=[1234, 2345]))
                allocated = stack.enter_context(patch.object(experiment.torch.cuda,
                    "max_memory_allocated", side_effect=[2048, 4096]))
                reserved = stack.enter_context(patch.object(experiment.torch.cuda,
                    "max_memory_reserved", side_effect=[4096, 8192]))
                result = experiment.benchmark(root, proposed_config(), IMPL,
                    {"cost_policy": policy}, {"validation": []}, output, model, [],
                    {"fit_wall_seconds": 12.5}, deepcopy(costs["environment"]), Mock())
            measure.assert_called_once()
            self.assertEqual(len(original_calls), 110)
            self.assertEqual(rss.call_count, 2)
            self.assertEqual(allocated.call_count, 2)
            self.assertEqual(reserved.call_count, 2)
            self.assertEqual(measure.call_args.kwargs["peak_rss_bytes"], 1234)
            self.assertEqual(result["resources"]["process_peak_RSS_bytes"]["value"], 2345)
            self.assertEqual(result["resources"]["cuda_peak_allocated_bytes"]["value"], 4096)
            self.assertEqual(result["resources"]["cuda_peak_reserved_bytes"]["value"], 8192)
            self.assertEqual(result["latency_batch1"], costs["latency_batch1"])
            self.assertEqual(experiment.read_json(output["reports"] / "cost_observations.json"), observations)
            experiment.validate_cost_evidence(result, observations, policy, 12.5)

    def test_cost_determinism_accepts_observed_flags_without_fcn_numeric_defect(self):
        observed = {**proposed_config()["determinism"], "seed": 42, "threads": 4}
        before = deepcopy(observed)
        adapted = experiment.cost_determinism_metadata(observed)
        self.assertEqual(observed, before)
        self.assertEqual(adapted["seed"], "42")
        self.assertEqual(adapted["threads"], "4")
        self.assertIs(adapted["amp"], False)
        self.assertEqual(adapted["sdpa"], "MATH_ONLY")

    def test_invalid_or_unexpected_numeric_determinism_is_rejected(self):
        for value in (None, [], {"seed": True}, {"seed": 43}, {"threads": 16},
                      {"unregistered_numeric_flag": 1}, {"sdpa": ""}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                experiment.cost_determinism_metadata(value)

    def test_inherited_cost_attribution_is_tst_and_keeps_measurements_immutable(self):
        original = {"fit": {"value": 12.5, "source": "reserved_FCN_fit_wall"},
                    "parameters": {"value": 758274, "source": "FCN_parameter_inventory"},
                    "artifacts": {"source": "explicit_FCN_artifact_inventory"},
                    "not_applicable": {"reason": "La FCN recibe solo amplitudes."}}
        before = deepcopy(original)
        result = experiment.cost_provenance(original)
        self.assertEqual(original, before)
        self.assertEqual(result["fit"]["value"], 12.5)
        self.assertEqual(result["parameters"]["value"], 758274)
        self.assertNotIn("FCN", str(result))
        self.assertIn("TST", str(result))

    def test_unknown_inherited_attribution_is_rejected_instead_of_relabelled_silently(self):
        with self.assertRaises(ValueError):
            experiment.cost_provenance({"source": "unreviewed_FCN_cost_claim"})


class ArtifactIdentityTests(unittest.TestCase):
    def test_artifact_traversal_and_cross_partition_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = {part: Path(tmp) / part for part in ("reports", "models")}
            for name in ("reports/../escape.json", "unknown/file.json", "models/nested/file.pt",
                         "reports/..", "models/."):
                with self.subTest(name=name), self.assertRaises(PermissionError):
                    experiment.artifact(output, name)

    def test_incomplete_manifest_cannot_open_private_metadata(self):
        seal = {"attempt_id": "fabricated_tst_screening"}
        payload = {"schema": experiment.PAYLOAD_SCHEMA, "family": "TST_Zerveas", "kind": "screening",
                   "attempt_id": seal["attempt_id"], "seal_sha256": "a" * 64, "artifacts": {}}
        with patch.object(experiment, "load_metadata", side_effect=AssertionError("HASHES_BEFORE_METADATA")) as read:
            with self.assertRaises(ValueError):
                experiment.validate_result(Path("/unused"), {}, seal, "a" * 64, payload)
            read.assert_not_called()

    def test_modified_checkpoint_is_detected_by_hash_without_deserializing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = {part: root / part for part in ("reports", "models")}
            for directory in output.values():
                directory.mkdir()
            hashes = {}
            for name in experiment.FIT_FILES:
                path = experiment.artifact(output, name)
                path.write_bytes(b"FABRICATED_CPU_ONLY_ARTIFACT")
                hashes[name] = sha256_file(path)
            (output["models"] / "checkpoint.pt").write_bytes(b"FABRICATED_CHANGED_CHECKPOINT")
            seal = {"attempt_id": "fabricated_tst_screening"}
            payload = {"schema": experiment.PAYLOAD_SCHEMA, "family": "TST_Zerveas", "kind": "screening",
                       "attempt_id": seal["attempt_id"], "seal_sha256": "a" * 64, "artifacts": hashes}
            with patch.object(experiment, "load_metadata", side_effect=AssertionError("HASHES_BEFORE_METADATA")) as read:
                with self.assertRaisesRegex(ValueError, "Artifact hash"):
                    experiment.validate_result(root, output, seal, "a" * 64, payload)
                read.assert_not_called()


class LateFailureTests(unittest.TestCase):
    """Only doubles for fitting/loading/inference; no TST model is constructed."""

    def fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        output = {part: root / part for part in ("reports", "models")}
        for directory in output.values():
            directory.mkdir()
        rows = {split: [{"window_id": f"fabricated_{split}_{i}", "target_class": i,
                        "group_id": f"fabricated_{split}_group_{i}"} for i in range(2)]
                for split in ("train", "validation")}
        identity = {"task_id": "rhythm_N_AFIB_v1", "split": "validation",
                    "population": "FABRICATED_CPU_ONLY", "protocol": "fixture_only"}
        predictions, scores, reasons = [0, 1], [.1, .9], [None, None]
        metrics = experiment.training.evaluate(rows["validation"], predictions, scores,
                                               identity, reasons=reasons)
        saved = {"ids": [row["window_id"] for row in rows["validation"]],
                 "predictions": predictions, "scores": scores, "reasons": reasons, "metrics": metrics}
        summary = {"best_epoch": 1, "epochs": 1, "fit_wall_seconds": 12.5,
                   "class_weights": [1., 1.], "effective_train_rows_sha256": "d" * 64,
                   "preparation_sha256": "e" * 64, "metrics": metrics}
        return root, output, rows, identity, saved, summary

    def patches(self, output, saved, summary, *, missing_telemetry=False, reload_scores=None):
        stack = ExitStack()
        self.addCleanup(stack.close)

        class FabricatedCarrier:
            def to(self, _device):
                return self

            def eval(self):
                return self

            def state_dict(self):
                return {}

        def fake_fit(*args, **kwargs):
            if not missing_telemetry:
                write_json(output["reports"] / "fit_telemetry.json", {
                    "fit_wall_seconds": summary["fit_wall_seconds"], "origin": "FABRICATED_CLOCK"})
            write_json(output["reports"] / "selected_predictions.json", saved)
            write_json(output["reports"] / "curve.json", [{"epoch": 1, "fabricated": True}])
            write_json(output["reports"] / "preparation.json", {"fabricated": True})
            (output["models"] / "checkpoint.pt").write_bytes(b"FABRICATED_CHECKPOINT_NEVER_LOADED")
            return summary

        stack.enter_context(patch.object(experiment, "load_amplitudes",
            return_value=np.arange(8, dtype=np.float32).reshape(2, 4, 1)))
        stack.enter_context(patch.object(experiment.torch.cuda, "reset_peak_memory_stats", return_value=None))
        construct = stack.enter_context(patch.object(experiment, "TSTZerveas", return_value=FabricatedCarrier()))
        stack.enter_context(patch.object(experiment.training, "make_optimizer", return_value=object()))
        fit = stack.enter_context(patch.object(experiment.training, "train_epochs", side_effect=fake_fit))
        stack.enter_context(patch.object(experiment.training, "load_checkpoint",
                                         return_value=(FabricatedCarrier(), {})))
        stack.enter_context(patch.object(experiment.training, "infer_batches", return_value=(
            saved["predictions"], saved["scores"] if reload_scores is None else reload_scores, saved["reasons"])))
        return stack, fit, construct

    def test_fit_times_curve_and_selected_predictions_survive_late_benchmark_failure(self):
        root, output, rows, identity, saved, summary = self.fixture()
        stack, fit, construct = self.patches(output, saved, summary)

        def late_failure(*args, **kwargs):
            telemetry = experiment.read_json(output["reports"] / "fit_telemetry.json")
            self.assertEqual(telemetry["fit_wall_seconds"], 12.5)
            early = experiment.read_json(output["reports"] / "prebenchmark_summary.json")
            self.assertEqual(early["fit_wall_seconds"], 12.5)
            self.assertEqual(early["cost_status"], "NOT_MEASURED")
            self.assertEqual(early["fit_telemetry_sha256"],
                             sha256_file(output["reports"] / "fit_telemetry.json"))
            raise RuntimeError("FABRICATED_LATE_BENCHMARK_FAILURE")

        benchmark = stack.enter_context(patch.object(experiment, "benchmark", side_effect=late_failure))
        with self.assertRaisesRegex(RuntimeError, "FABRICATED_LATE_BENCHMARK_FAILURE"):
            experiment._screening(root, proposed_config(), IMPL, {"evaluation_identity": identity}, rows,
                                  output, Mock(), {"fabricated": True}, {"fabricated": True})
        fit.assert_called_once()
        construct.assert_called_once()
        benchmark.assert_called_once()
        self.assertEqual(experiment.read_json(output["reports"] / "selected_predictions.json"), saved)
        for name in ("fit_telemetry.json", "curve.json", "reload_predictions.json"):
            self.assertTrue((output["reports"] / name).is_file())
        self.assertTrue((output["models"] / "checkpoint.pt").is_file())
        self.assertFalse((output["reports"] / "summary.json").exists())
        self.assertFalse((output["reports"] / "costs.json").exists())

    def test_tolerated_reload_drift_keeps_selected_scientific_scores_canonical(self):
        root, output, rows, identity, saved, summary = self.fixture()
        drifted = [.10000001, .90000001]
        stack, fit, _ = self.patches(output, saved, summary, reload_scores=drifted)
        benchmark = stack.enter_context(patch.object(experiment, "benchmark", return_value={"status": "MEASURED"}))
        experiment._screening(root, proposed_config(), IMPL, {"evaluation_identity": identity}, rows,
                              output, Mock(), {"fabricated": True}, {"fabricated": True})
        fit.assert_called_once()
        benchmark.assert_called_once()
        reload = experiment.read_json(output["reports"] / "reload_predictions.json")
        self.assertEqual(reload["scores"], drifted)
        self.assertGreater(reload["maximum_score_absolute_difference"], 0.)
        self.assertEqual(experiment.read_json(output["reports"] / "selected_predictions.json"), saved)
        for name in ("prebenchmark_summary.json", "summary.json"):
            self.assertEqual(experiment.read_json(output["reports"] / name)["metrics"], saved["metrics"])

    def test_missing_early_fit_telemetry_stops_before_any_benchmark(self):
        root, output, rows, identity, saved, summary = self.fixture()
        stack, fit, _ = self.patches(output, saved, summary, missing_telemetry=True)
        benchmark = stack.enter_context(patch.object(experiment, "benchmark",
            side_effect=AssertionError("BENCHMARK_WITHOUT_EARLY_TELEMETRY_FORBIDDEN")))
        with self.assertRaises(FileNotFoundError):
            experiment._screening(root, proposed_config(), IMPL, {"evaluation_identity": identity}, rows,
                                  output, Mock(), {"fabricated": True}, {"fabricated": True})
        fit.assert_called_once()
        benchmark.assert_not_called()
        self.assertTrue((output["reports"] / "selected_predictions.json").is_file())


class PersistedFitEvidenceTests(unittest.TestCase):
    """Fabricated production-format metadata, no amplitudes, model or fitting."""

    def metadata_fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        output = {part: root / part for part in ("reports", "models")}
        for directory in output.values():
            directory.mkdir()
        config = proposed_config()
        rows = {}
        for split, n_count, afib_counts, n_groups in (
                ("train", 3883, (94, 94, 94), 24),
                ("validation", 1019, (126, 9), 6)):
            rows[split] = [{"window_id": f"FABRICATED_{split}_N_{index}",
                            "group_id": f"FABRICATED_{split}_N_GROUP_{index % n_groups}",
                            "target_class": 0, "split": split} for index in range(n_count)]
            for group, count in enumerate(afib_counts):
                rows[split].extend({"window_id": f"FABRICATED_{split}_AFIB_{group}_{index}",
                                    "group_id": f"FABRICATED_{split}_AFIB_GROUP_{group}",
                                    "target_class": 1, "split": split} for index in range(count))
        # These are fabricated row descriptors with the frozen cardinalities;
        # no ECG arrays are allocated or read. False marks the schema being
        # checked, not an assertion that this unit fixture is a scientific run.
        preparation = {"schema": experiment.training.PREPARATION_SCHEMA, "family": "TST_Zerveas",
            "fixture": False, "method": "identity_float32_no_external_normalization",
            "training_policy": "record_exclusions_fit_valid_effective_train_only",
            "validation_policy": "all_original_ids_unavailable_with_reason", "partitions": {}}
        for split in ("train", "validation"):
            original = rows[split]
            mask = [True] * len(original)
            preparation["partitions"][split] = {
                "original_rows_sha256": digest_json(original), "original_windows": len(original),
                "original_window_ids": [row["window_id"] for row in original],
                "effective_rows_sha256": digest_json(original), "effective_windows": len(original),
                "effective_by_class": {str(label): sum(row["target_class"] == label for row in original)
                                       for label in (0, 1)},
                "valid_mask": mask, "reasons": [None] * len(original), "excluded": [],
                "effective_support": experiment.training.validate_effective_support(
                    original, np.asarray(mask, dtype=np.bool_), split)}
        weights = experiment.training.class_weights(np.asarray(
            [row["target_class"] for row in rows["train"]], dtype=np.int64)).tolist()
        preparation["effective_train_class_weights"] = weights
        write_json(output["reports"] / "preparation.json", preparation)
        prep_sha = sha256_file(output["reports"] / "preparation.json")
        predictions = [row["target_class"] for row in rows["validation"]]
        scores = [.1 if target == 0 else .9 for target in predictions]
        reasons = [None] * len(predictions)
        identity = {"task_id": "rhythm_N_AFIB_v1", "split": "validation",
                    "population": "FABRICATED_COUNTS_ONLY", "protocol": "unit_fixture_only",
                    "split_sha256": SPLIT_SHA, "preparation_ref": PREPARATION_REF}
        metrics = experiment.training.evaluate(rows["validation"], predictions, scores, identity, reasons=reasons)
        saved = {"ids": [row["window_id"] for row in rows["validation"]],
                 "predictions": predictions, "scores": scores, "reasons": reasons, "metrics": metrics}
        curve = [{"epoch": epoch, "train_weighted_loss": .1,
                  "validation_macro_f1": metrics["macro_f1"], "validation_confusion": metrics["confusion_matrix"],
                  "improved": epoch == 1, "patience_counter": epoch - 1} for epoch in range(1, 10)]
        write_json(output["reports"] / "curve.json", curve)
        phases = {"training_seconds": 5., "validation_seconds": 3., "selection_seconds": 1.}
        early = {"schema": experiment.training.FIT_SCHEMA, "family": "TST_Zerveas", "fixture": False,
            "config_hash": config["config_hash"], "implementation_hash": IMPL["sha256"],
            "train_rows_sha256": digest_json(rows["train"]),
            "effective_train_rows_sha256": digest_json(rows["train"]), "preparation_sha256": prep_sha,
            "status": "COMPLETED", "stage": "fit_finished_before_reload_and_costs",
            "cost_status": "NOT_MEASURED", "reload_status": "NOT_VERIFIED", "resume_permitted": False,
            "class_weights": weights, "fit_wall_seconds": 12.5, "phase_times": phases,
            "reason": "patience_8", "completed_epochs": 9, "current_epoch": 9,
            "best_epoch": 1, "best_macro_f1": metrics["macro_f1"]}
        write_json(output["reports"] / "fit_telemetry.json", early)
        common = {"best_epoch": 1, "best_macro_f1": metrics["macro_f1"], "epochs": 9,
            "stop_reason": "patience_8", "phase_times": phases, "class_weights": weights,
            "fit_wall_seconds": 12.5, "effective_train_rows_sha256": digest_json(rows["train"]),
            "preparation_sha256": prep_sha, "metrics": metrics,
            "fit_telemetry_sha256": sha256_file(output["reports"] / "fit_telemetry.json"),
            "test_access": "NONE", "historical_comparison": "NOT_PERFORMED_BY_RUNNER",
            "loading_data_seconds": .5}
        pre = {**common, "cost_status": "NOT_MEASURED"}
        summary = {**common, "cost_status": "MEASURED", "scientific_issue_closed": False}
        write_json(output["models"] / "executed_config.json", config)
        return output, {"config": config, "implementation": IMPL}, rows, saved, metrics, early, pre, summary, preparation

    def test_valid_nine_epoch_metadata_keeps_the_first_best_epoch(self):
        values = self.metadata_fixture()
        experiment.validate_fit_evidence(*values)
        self.assertEqual(values[5]["best_epoch"], 1)
        self.assertEqual(values[5]["completed_epochs"], 9)
        self.assertEqual(len(values[2]["train"]), 4165)
        self.assertEqual(len(values[2]["validation"]), 1154)

    def test_rehashed_curve_cannot_select_a_later_tied_checkpoint(self):
        values = self.metadata_fixture()
        output = values[0]
        curve = experiment.read_json(output["reports"] / "curve.json")
        curve[1]["improved"] = True
        write_json(output["reports"] / "curve.json", curve, replace=True)
        with self.assertRaisesRegex(ValueError, "first maximum or patience"):
            experiment.validate_fit_evidence(*values)

    def test_incomplete_or_extra_epochs_cannot_claim_protocol_completion(self):
        for count in (8, 10):
            values = self.metadata_fixture()
            output = values[0]
            curve = experiment.read_json(output["reports"] / "curve.json")
            if count == 8:
                curve = curve[:8]
            else:
                curve.append({**curve[-1], "epoch": 10, "patience_counter": 9})
            write_json(output["reports"] / "curve.json", curve, replace=True)
            with self.subTest(epochs=count), self.assertRaises(ValueError):
                experiment.validate_fit_evidence(*values)

    def test_preparation_cannot_relax_support_or_change_class_counts(self):
        for modification in ("support", "count", "mask"):
            values = self.metadata_fixture()
            part = values[-1]["partitions"]["train"]
            if modification == "support":
                part["effective_support"]["support_gate"] = "RELAXED_ARTIFICIAL_FIXTURE"
            elif modification == "count":
                part["effective_by_class"]["1"] -= 1
            else:
                part["valid_mask"][0] = 1
            with self.subTest(modification=modification), self.assertRaises(ValueError):
                experiment.validate_fit_evidence(*values)

    def test_validation_unavailable_and_train_only_weights_cannot_be_changed(self):
        for modification in ("availability", "weights"):
            values = self.metadata_fixture()
            if modification == "availability":
                values[3]["predictions"][0] = "unavailable"
                values[3]["reasons"][0] = "invalid_data"
            else:
                values[-1]["effective_train_class_weights"][0] *= 2
            with self.subTest(modification=modification), self.assertRaises(ValueError):
                experiment.validate_fit_evidence(*values)

    def test_fit_telemetry_identity_and_phase_times_are_bound_before_costs(self):
        for modification in ("identity", "phases", "reason"):
            values = self.metadata_fixture()
            early = values[5]
            if modification == "identity":
                early["implementation_hash"] = "f" * 64
            elif modification == "phases":
                early["phase_times"]["training_seconds"] = 100.
            else:
                early["reason"] = "manual_stop"
            with self.subTest(modification=modification), self.assertRaises(ValueError):
                experiment.validate_fit_evidence(*values)

    def test_final_summary_cannot_hide_unmeasured_costs_or_claim_issue_closure(self):
        for field, value in (("cost_status", "NOT_MEASURED"), ("scientific_issue_closed", True),
                             ("fit_wall_seconds", 99.)):
            values = self.metadata_fixture()
            values[7][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                experiment.validate_fit_evidence(*values)

    def test_executed_configuration_cannot_differ_from_the_approved_identity(self):
        values = self.metadata_fixture()
        altered = deepcopy(values[1]["config"])
        altered["training"]["batch_size"] = 16
        write_json(values[0]["models"] / "executed_config.json", altered, replace=True)
        with self.assertRaisesRegex(ValueError, "configuration"):
            experiment.validate_fit_evidence(*values)


class CompleteCompositionTests(unittest.TestCase):
    """Real execute/worker/validator/ledger/supervisor with fake scientific work.

    An immediate Process double runs the real shared child boundary under the
    installed fixture guards. OS parent-death setup is simulated, since no
    process is created. The scientific screener only emits invented metadata;
    it never calls a data reader, model, optimizer, CUDA or checkpoint loader.
    """

    def pipeline(self, *, revoke_before_worker=False, corrupt_manifest=False, ram_headroom_bytes=0):
        metadata = PersistedFitEvidenceTests(
            "test_valid_nine_epoch_metadata_keeps_the_first_best_epoch")
        self.addCleanup(metadata.doCleanups)
        values = metadata.metadata_fixture()
        source, seal, rows, saved, metrics, early, pre, summary, preparation = values
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        config, gate = seal["config"], fabricated_gate()
        history, history_sources = fixture_history(root)
        register = AttemptLedger(root / experiment.LEDGER, history)
        register.path.parent.mkdir(parents=True, exist_ok=True)
        write_json(register.path, register.read())
        initial_sha = sha256_file(register.path)
        initial_budget = register.budget()
        auth = fabricated_authorization(config, gate, ledger_sha=initial_sha)
        relative = experiment.CAMPAIGN + "/authorizations/fabricated_composition_only.json"
        authorization_path = root / relative
        authorization_path.parent.mkdir(parents=True)
        write_json(authorization_path, auth)
        environment = {"hardware_id": "FABRICATED_COMPOSITION_HOST", "cpu_model": "FAKE_CPU",
            "logical_cpus": 4, "ram_bytes": 10000, "gpu_model": "FAKE_GPU_NOT_QUERIED",
            "gpu_count": 1, "cuda_available": True,
            "cuda_driver_version": "FAKE_DRIVER_NOT_QUERIED", "threads": 4,
            "training_batch_size": 1, "seed": 42, "platform": "fabricated_linux",
            "determinism": deepcopy(config["determinism"]), **deepcopy(SOURCE_VERSIONS)}
        diagnostics = {"gpu_uuid": "GPU-FABRICATED-NOT-QUERIED"}
        cost_fixture = CostAttributionTests(
            "test_cost_interfaces_rebuild_100_fixed_ids_10_warmups_and_separate_boundaries")
        self.addCleanup(cost_fixture.doCleanups)
        costs, observations, policy, _, _ = cost_fixture.artificial_costs(
            validation_rows=rows["validation"],
            environment_override=experiment.cost_environment(environment))
        contract = {"config_hash": CONTRACT_HASH, "future_ledger_path": experiment.LEDGER,
            "historical_ledger_sources": history_sources, "evaluation_identity": metrics["identity"],
            "population": {split: {"window_ids_sha256": digest_json(
                [row["window_id"] for row in part])} for split, part in rows.items()},
            "cost_policy": policy}
        invocations = {"process_starts": 0, "scientific_doubles": 0}

        def persist_only(_root, _config, _impl, _contract, _rows, output, *_rest):
            invocations["scientific_doubles"] += 1
            for filename in ("preparation.json", "curve.json", "fit_telemetry.json"):
                (output["reports"] / filename).write_bytes((source["reports"] / filename).read_bytes())
            reports = {"selected_predictions.json": saved,
                "reload_predictions.json": {"ids": saved["ids"], "predictions": saved["predictions"],
                    "scores": saved["scores"], "reasons": saved["reasons"], "classes_exact": True,
                    "maximum_score_absolute_difference": 0.,
                    "tolerance": {"atol": experiment.training.RELOAD_ATOL,
                                  "rtol": experiment.training.RELOAD_RTOL}},
                "prebenchmark_summary.json": pre, "summary.json": summary,
                "costs.json": costs, "cost_observations.json": observations}
            for name, value in reports.items():
                write_json(output["reports"] / name, value)
            write_json(output["models"] / "executed_config.json", config)
            (output["models"] / "checkpoint.pt").write_bytes(b"FABRICATED_CHECKPOINT_NEVER_DESERIALIZED")

        class ImmediateProcess:
            def __init__(process, *, target, args):
                process.target, process.arguments = target, args
                process.pid, process.exitcode = os.getpid(), None

            def start(process):
                invocations["process_starts"] += 1
                if revoke_before_worker:
                    write_json(authorization_path, {**auth, "approved": False}, replace=True)
                # _child remains real; only its OS-specific parent setup is
                # replaced to avoid changing the current test process itself.
                with patch.object(experiment.workflow.ctypes, "CDLL", return_value=SimpleNamespace(prctl=lambda *_: 0)), \
                     patch.object(experiment.workflow.os, "getppid", return_value=process.arguments[-1]):
                    try:
                        process.target(*process.arguments)
                    except BaseException:
                        process.exitcode = 1
                    else:
                        process.exitcode = 0
                if corrupt_manifest and process.exitcode == 0:
                    reports = Path(process.arguments[0])
                    worker_result = experiment.read_json(reports / "worker_result.json")
                    worker_result["payload"]["artifacts"]["models/checkpoint.pt"] = "f" * 64
                    write_json(reports / "worker_result.json", worker_result, replace=True)

            def is_alive(process):
                return False

            def join(process, timeout=None):
                return None

            def terminate(process):
                process.exitcode = -15

            def kill(process):
                process.exitcode = -9

        stack = ExitStack()
        self.addCleanup(stack.close)
        # Supply only the host reading. The real reservation check still decides
        # whether the simulated machine meets the configured memory requirement.
        available_ram = config["resources"]["minimum_available_ram_bytes"] + ram_headroom_bytes
        stack.enter_context(patch.object(experiment.workflow.psutil, "virtual_memory",
            return_value=SimpleNamespace(available=available_ram)))
        for name, value in (("load_config", config), ("implementation_identity", IMPL),
                            ("gate_evidence", gate), ("load_evaluation_contract", contract),
                            ("load_metadata", (contract, rows)), ("parent_environment", (environment, diagnostics)),
                            ("worker_environment", (environment, diagnostics))):
            stack.enter_context(patch.object(experiment, name, return_value=value))
        stack.enter_context(patch.object(experiment, "ignored", return_value=None))
        stack.enter_context(patch.object(experiment, "_screening", side_effect=persist_only))
        amplitudes = stack.enter_context(patch.object(experiment, "load_amplitudes",
            side_effect=AssertionError("NO_AMPLITUDES_IN_COMPOSITION_FIXTURE")))
        stack.enter_context(patch.object(experiment.workflow.multiprocessing, "get_context",
            return_value=SimpleNamespace(Process=ImmediateProcess)))
        return root, config, register, initial_sha, initial_budget, relative, invocations, amplitudes

    def test_one_byte_below_ram_requirement_blocks_before_ledger_reservation(self):
        root, _, ledger, before_sha, before_budget, relative, calls, amplitudes = self.pipeline(ram_headroom_bytes=-1)
        with self.assertRaisesRegex(RuntimeError, "BLOCKED_RAM_BEFORE_RESERVATION"):
            experiment.execute(root, relative, before_sha)
        self.assertEqual(sha256_file(ledger.path), before_sha)
        self.assertEqual(ledger.budget(), before_budget)
        self.assertEqual(calls, {"process_starts": 0, "scientific_doubles": 0})
        amplitudes.assert_not_called()

    def test_execute_real_worker_and_real_validator_complete_one_temporary_attempt(self):
        root, config, ledger, before_sha, before_budget, relative, calls, amplitudes = self.pipeline()
        result = experiment.execute(root, relative, before_sha)
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(calls, {"process_starts": 1, "scientific_doubles": 1})
        amplitudes.assert_not_called()
        events = ledger.read()["events"]
        self.assertEqual([event["state"] for event in events], ["RESERVED", "STARTED", "COMPLETED"])
        self.assertEqual(ledger.budget()["categories"]["screening"]["used"],
                         before_budget["categories"]["screening"]["used"] + 1)
        output = experiment.scopes(root, config)
        payload = experiment.read_json(output["reports"] / "worker_result.json")["payload"]
        self.assertEqual(set(payload["artifacts"]), experiment.FIT_FILES)
        for name, sha in payload["artifacts"].items():
            self.assertEqual(sha256_file(experiment.artifact(output, name)), sha)
        self.assertEqual(events[-1]["result"]["result_sha256"], sha256_file(output["reports"] / "result.json"))
        consumed = sha256_file(ledger.path)
        with self.assertRaises(RuntimeError):
            experiment.execute(root, relative, before_sha)
        self.assertEqual(sha256_file(ledger.path), consumed)
        self.assertEqual(calls["process_starts"], 1)

    def test_revocation_after_started_is_caught_by_real_worker_before_scientific_work(self):
        root, _, ledger, before_sha, _, relative, calls, amplitudes = self.pipeline(revoke_before_worker=True)
        result = experiment.execute(root, relative, before_sha)
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual(calls, {"process_starts": 1, "scientific_doubles": 0})
        amplitudes.assert_not_called()
        self.assertEqual([event["state"] for event in ledger.read()["events"]],
                         ["RESERVED", "STARTED", "FAILED"])

    def test_real_validator_rejects_tampered_inventory_without_retry_or_refund(self):
        root, config, ledger, before_sha, before_budget, relative, calls, amplitudes = self.pipeline(corrupt_manifest=True)
        with self.assertRaisesRegex(ValueError, "Artifact hash"):
            experiment.execute(root, relative, before_sha)
        self.assertEqual(calls, {"process_starts": 1, "scientific_doubles": 1})
        amplitudes.assert_not_called()
        self.assertEqual([event["state"] for event in ledger.read()["events"]],
                         ["RESERVED", "STARTED", "FAILED"])
        self.assertEqual(ledger.budget()["categories"]["screening"]["used"],
                         before_budget["categories"]["screening"]["used"] + 1)
        output = experiment.scopes(root, config)
        self.assertTrue((output["reports"] / "selected_predictions.json").is_file())


class FixtureGuardPolicyTests(unittest.TestCase):
    """Exercise audit decisions without actually opening a forbidden path."""

    def protection(self):
        from run_issue137_safe_tests import FixtureProtection
        return FixtureProtection()

    def test_real_ledger_models_amplitudes_and_private_reports_are_denied(self):
        guard = self.protection()
        root = Path(__file__).resolve().parents[2]
        paths = ("ml/reports/rhythm_v1/sprint09/attempts.json",
                 "ml/reports/rhythm_v1/issue126_tst_resource_smoke_v1/result.json",
                 "ml/models/fabricated_checkpoint.pt", "ml/data/raw/fabricated_ecg.dat",
                 "ml/data/processed/fabricated_test/amplitudes.npy")
        for relative in paths:
            with self.subTest(path=relative), self.assertRaises(PermissionError):
                guard("open", (str(root / relative), "r", os.O_RDONLY))

    def test_repo_write_and_external_scientific_inputs_are_denied_before_io(self):
        guard = self.protection()
        root = Path(__file__).resolve().parents[2]
        with self.assertRaises(PermissionError):
            guard("open", (str(root / "ml/tests/forbidden_write.py"), "w", os.O_CREAT | os.O_WRONLY))
        with self.assertRaises(PermissionError):
            guard("open", ("/tmp/fabricated_outside_scientific.csv", "r", os.O_RDONLY))
        with self.assertRaises(PermissionError):
            guard("os.mkdir", ("/tmp/fabricated_outside_mutation", 0o700, -1))

    def test_network_and_dns_are_denied_without_contacting_a_host(self):
        guard = self.protection()
        with self.assertRaises(PermissionError):
            guard("socket.connect", (object(), ("192.0.2.1", 443)))
        with self.assertRaises(PermissionError):
            guard("socket.sendto", (object(), ("192.0.2.1", 443)))
        with self.assertRaises(PermissionError):
            guard("socket.getaddrinfo", ("fixture.invalid", 443, 0, 0, 0))
        self.assertEqual(guard.network_attempts, ["socket.connect", "socket.sendto", "socket.getaddrinfo"])

    def test_external_hardlink_cannot_alias_real_evidence_into_the_fixture_tmp(self):
        guard = self.protection()
        source = Path(__file__).resolve().parents[2] / "ml/reports/private_evidence.json"
        destination = guard.fixture_root / "hardlink_alias.json"
        with self.assertRaises(PermissionError):
            guard("os.link", (str(source), str(destination), -1, -1))

    def test_own_symlink_can_be_unlinked_without_allowing_mutations_of_its_target(self):
        guard = self.protection()
        with tempfile.TemporaryDirectory() as tmp:
            alias = Path(tmp) / "fabricated_external_alias"
            alias.symlink_to("/tmp/issue137_external_target_never_opened")
            descriptor = os.open(tmp, os.O_RDONLY)
            try:
                guard("os.remove", (alias.name, descriptor))
            finally:
                os.close(descriptor)
            guard("os.remove", (str(alias), -1))
            with self.assertRaises(PermissionError):
                guard("os.chmod", (str(alias), 0o600, -1))
            with self.assertRaises(PermissionError):
                guard("open", (str(alias), "w", os.O_CREAT | os.O_WRONLY))
            with self.assertRaises(PermissionError):
                guard("os.rename", (str(alias), str(Path(tmp) / "moved_alias"), -1, -1))
            alias.unlink()
            self.assertFalse(alias.is_symlink())

    def test_private_temporary_fixture_paths_are_allowed(self):
        guard = self.protection()
        path = guard.fixture_root / "fabricated_only.json"
        guard("open", (str(path), "w", os.O_CREAT | os.O_WRONLY))
        guard("open", (str(path.with_suffix(".pt")), "r", os.O_RDONLY))
        self.assertEqual(guard.denied, [])


if __name__ == "__main__":
    unittest.main()
