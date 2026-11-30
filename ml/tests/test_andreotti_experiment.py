"""#138: adversarial orchestration fixtures; no ECG, CUDA or scientific fit."""
from contextlib import ExitStack
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import andreotti_experiment as experiment
from andreotti_preregistration import FAMILY, proposed_config
from attempt_ledger import AttemptLedger
from evaluation_guards import digest_json, sha256_file
from fcn_experiment import write_json
from test_attempt_ledger import fixture_history, prereg


IMPL = {"files": {"fixture_implementation.py": "c" * 64}}
IMPL["sha256"] = digest_json(IMPL["files"])


def authorization(config, kind="smoke", ledger_sha="b" * 64):
    return {"schema": "rhythm_andreotti_authorization/1.0.0", "issue": 138,
        "approved": True, "approved_by": "ARTIFICIAL_TEST_OPERATOR", "family": FAMILY,
        "kind": kind, "attempt_id": config["attempt_ids"][kind],
        "config_hash": config["config_hash"], "implementation_hash": IMPL["sha256"],
        "ledger_sha256": ledger_sha, "development_access": True,
        "cost_measurements_approved": kind == "screening"}


def identity():
    return {"task_id": "rhythm_N_AFIB_v1", "split": "validation",
        "population": "ARTIFICIAL_ONLY", "protocol": "fixture_only"}


def fake_worker(directory, fail=False):
    """Actual spawn, fabricated JSON only; verifies the inherited guard bootstrap."""
    if not getattr(sys, "_issue127_spawn_protection_active", False):
        raise RuntimeError("UNPROTECTED_FIXTURE_WORKER")
    path = Path(directory) / "fixture_payload.json"
    experiment.workflow.create_json(path, {"fabricated": True, "value": 138})
    if fail:
        raise RuntimeError("FABRICATED_LATE_FAILURE")
    return {"sha256": sha256_file(path)}


def fake_support_worker(directory, ledger_path, attempt):
    """Pure fabricated preparation after a real temporary reservation; no model."""
    if not getattr(sys, "_issue127_spawn_protection_active", False):
        raise RuntimeError("UNPROTECTED_FIXTURE_WORKER")
    events = [event for event in experiment.workflow.read_json(ledger_path)["events"]
              if event["attempt_id"] == attempt]
    observed_states = [event["state"] for event in events]
    if observed_states != ["RESERVED", "STARTED"]:
        raise RuntimeError("FABRICATED_PREPARATION_REQUIRES_STARTED")
    rows, raw, baseline_support = {}, {}, {}
    for split, groups in (("train", 3), ("validation", 2)):
        count = 1 + 2 * groups
        rows[split] = [{"window_id": f"fabricated_support_{split}_{index}",
                       "group_id": (f"fabricated_support_{split}_N" if index == 0 else
                                    f"fabricated_support_{split}_AFIB_{(index - 1) // 2}"),
                       "target_class": 0 if index == 0 else 1, "split": split}
                      for index in range(count)]
        baseline_support[split] = experiment.training.validate_effective_support(
            rows[split], np.ones(count, dtype=bool), split)
        # Fabricated sine vectors, deliberately unrelated to any ECG source.
        wave = np.sin(np.arange(3600, dtype=np.float64) / 17.)
        raw[split] = np.tile(wave[None, :, None], (count, 1, 1))
    raw["train"][-2:] = 0.0  # Remove both windows of one artificial AFIB subject.
    try:
        experiment.training.prepare_development(raw["train"], rows["train"],
            raw["validation"], rows["validation"])
    except experiment.training.PreparationError as error:
        path = Path(directory) / "preparation.json"
        experiment.workflow.create_json(path, error.manifest)
        experiment.workflow.create_json(Path(directory) / "preparation_failure.json", {
            "state": "BLOCKED_BEFORE_FIT", "reason": str(error),
            "fabricated_inputs_only": True, "observed_ledger_states": observed_states,
            "baseline_support": baseline_support, "preparation_sha256": sha256_file(path)})
        raise
    raise AssertionError("FABRICATED_SUPPORT_LOSS_MUST_BLOCK")


def fake_validator(directory, payload):
    if payload != {"sha256": sha256_file(Path(directory) / "fixture_payload.json")}:
        raise ValueError("Fabricated payload changed")


class GatesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = proposed_config()
        self.auth = authorization(self.config)
        self.relative = experiment.CAMPAIGN + "/authorizations/fabricated.json"
        self.auth_path = self.root / self.relative
        self.auth_path.parent.mkdir(parents=True)
        write_json(self.auth_path, self.auth)

    def boundaries(self, **overrides):
        values = {"load_config": self.config, "implementation_identity": IMPL,
            "ignored": None, "load_metadata": AssertionError("metadata forbidden"),
            "load_evaluation_contract": AssertionError("contract forbidden"),
            "parent_environment": AssertionError("resources forbidden"),
            "ledger_for": AssertionError("ledger forbidden")}
        values.update(overrides)
        stack = ExitStack()
        self.addCleanup(stack.close)
        return {name: stack.enter_context(patch.object(experiment, name,
            **({"side_effect": value} if isinstance(value, BaseException)
               else {"return_value": value}))) for name, value in values.items()}

    def prepare(self, kind="smoke"):
        path = self.root / experiment.LEDGER
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"artificial":true}')
        self.auth = authorization(self.config, kind, sha256_file(path))
        write_json(self.auth_path, self.auth, replace=True)
        contract = {"future_ledger_path": experiment.LEDGER}
        register = Mock()
        register.read.return_value = {"events": []}
        mocks = self.boundaries(load_metadata=(contract, {}), ledger_for=register,
            parent_environment=({"fabricated": True}, {"fixture": True, "gpu_uuid": "GPU-FIXTURE-A"}))
        registration = prereg(family=FAMILY, population_sha256="c" * 64)
        register_patch = patch.object(experiment, "build_preregistration", return_value=registration)
        register_patch.start()
        self.addCleanup(register_patch.stop)
        return register, registration, mocks

    def execute(self, kind="smoke"):
        return experiment.execute(self.root, kind, self.relative, self.auth["ledger_sha256"])

    def test_absent_go_never_reads_metadata_or_ledger(self):
        mocks = self.boundaries()
        self.auth_path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.execute()
        mocks["load_metadata"].assert_not_called()
        mocks["ledger_for"].assert_not_called()

    def test_foreign_authorizations_rejected_before_data(self):
        mocks = self.boundaries()
        for key, value in (("approved", False), ("family", "TCN"),
                           ("config_hash", "c" * 64), ("implementation_hash", "c" * 64),
                           ("development_access", False), ("cost_measurements_approved", True),
                           ("attempt_id", "issue138_other_smoke")):
            write_json(self.auth_path, {**self.auth, key: value}, replace=True)
            with self.subTest(key=key), self.assertRaises(PermissionError):
                self.execute()
        mocks["load_metadata"].assert_not_called()
        mocks["parent_environment"].assert_not_called()

    def test_mismatched_cli_or_live_ledger_rejects_before_metadata(self):
        mocks = self.boundaries()
        with self.assertRaises(PermissionError):
            experiment.execute(self.root, "smoke", self.relative, "c" * 64)
        path = self.root / experiment.LEDGER
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")
        with self.assertRaisesRegex(RuntimeError, "LEDGER_CHANGED_BEFORE_DATA"):
            self.execute()
        mocks["load_metadata"].assert_not_called()

    def test_noncanonical_ledger_stops_before_resources(self):
        register, registration, mocks = self.prepare()
        mocks["load_metadata"].return_value = ({"future_ledger_path": "other.json"}, {})
        with self.assertRaises(PermissionError):
            self.execute()
        mocks["parent_environment"].assert_not_called()

    def test_duplicate_failed_attempt_is_not_recovered_or_retrained(self):
        self.prepare()
        with patch.object(experiment.workflow, "attempt_state", return_value={"state": "FAILED"}), \
                patch.object(experiment.workflow, "run_attempt") as run:
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                self.execute()
        run.assert_not_called()

    def test_orphan_checkpoint_is_preserved_without_reservation(self):
        self.prepare()
        output = experiment.scopes(self.root, self.config, "smoke")
        output["models"].mkdir(parents=True)
        checkpoint = output["models"] / "smoke_train.pt"
        checkpoint.write_bytes(b"ARTIFICIAL_PRESERVE_ME")
        before = sha256_file(checkpoint)
        with patch.object(experiment.workflow, "run_attempt") as run:
            with self.assertRaisesRegex(RuntimeError, "Existing scientific destination"):
                self.execute()
        self.assertEqual(sha256_file(checkpoint), before)
        run.assert_not_called()

    def test_screening_requires_matching_completed_smoke_and_population(self):
        self.prepare("screening")
        with patch.object(experiment, "matching_smoke", side_effect=RuntimeError("SMOKE_REQUIRED")), \
                patch.object(experiment.workflow, "run_attempt") as run:
            with self.assertRaisesRegex(RuntimeError, "SMOKE_REQUIRED"):
                self.execute("screening")
        run.assert_not_called()
        with patch.object(experiment, "matching_smoke", return_value={
                "preregistration": {"population_sha256": "d" * 64}}):
            with self.assertRaisesRegex(RuntimeError, "population differs"):
                self.execute("screening")

    def test_shared_mutex_and_authorities_rechecked_before_reservation(self):
        register, registration, mocks = self.prepare()
        seen = {}

        def fake_boundary(ledger, campaign, directory, attempt, preregistration,
                          worker, args, validator, *, limits, expected_ledger_sha, prerequisite):
            seen.update(campaign=campaign, attempt=attempt, worker=worker)
            prerequisite()
            self.assertEqual(expected_ledger_sha, self.auth["ledger_sha256"])
            self.assertEqual(preregistration, registration)
            return {"state": "NOT_EXECUTED_FIXTURE"}

        with patch.object(experiment.workflow, "run_attempt", side_effect=fake_boundary):
            self.assertEqual(self.execute()["state"], "NOT_EXECUTED_FIXTURE")
        self.assertEqual(seen["campaign"], self.root / experiment.GLOBAL_CAMPAIGN)
        self.assertIs(seen["worker"], experiment.worker)
        self.assertEqual(mocks["parent_environment"].call_count, 2)
        self.assertEqual(mocks["implementation_identity"].call_count, 2)

    def test_racing_authorization_change_blocks_before_reserve(self):
        self.prepare()

        def fake_boundary(*args, prerequisite, **kwargs):
            write_json(self.auth_path, {**self.auth, "approved": False}, replace=True)
            prerequisite()
            self.fail("Invalidated authorization reached reserve")

        with patch.object(experiment.workflow, "run_attempt", side_effect=fake_boundary):
            with self.assertRaises(PermissionError):
                self.execute()

    def test_active_foreign_campaign_rejected_by_pre_reservation_gate(self):
        register, _, _ = self.prepare()
        register.read.return_value = {"events": [{"attempt_id": "foreign137",
            "state": "RESERVED"}]}

        def fake_boundary(*args, prerequisite, **kwargs):
            prerequisite()
            self.fail("Foreign active campaign reached reserve")

        with patch.object(experiment.workflow, "run_attempt", side_effect=fake_boundary):
            with self.assertRaisesRegex(RuntimeError, "OTHER_ACTIVE_ATTEMPT"):
                self.execute()

    def test_gpu_uuid_change_between_preflight_and_reserve_stops(self):
        _, _, mocks = self.prepare()
        mocks["parent_environment"].side_effect = [
            ({"fabricated": True}, {"gpu_uuid": "GPU-FIXTURE-A"}),
            ({"fabricated": True}, {"gpu_uuid": "GPU-FIXTURE-B"})]

        def fake_boundary(*args, prerequisite, **kwargs):
            prerequisite()
            self.fail("Changed GPU reached reservation")

        with patch.object(experiment.workflow, "run_attempt", side_effect=fake_boundary):
            with self.assertRaises((ValueError, RuntimeError)):
                self.execute()

    def test_unreserved_preflight_can_continue_without_rewriting_its_seal(self):
        register, _, mocks = self.prepare()
        environment = {"fabricated": True}
        mocks["parent_environment"].side_effect = [
            (environment, {"gpu_uuid": "GPU-FIXTURE-A", "ram_available_bytes": 5 * 1024**3}),
            (environment, {"gpu_uuid": "GPU-FIXTURE-B", "ram_available_bytes": 5 * 1024**3}),
            (environment, {"gpu_uuid": "GPU-FIXTURE-A", "ram_available_bytes": 6 * 1024**3}),
            (environment, {"gpu_uuid": "GPU-FIXTURE-A", "ram_available_bytes": 7 * 1024**3}),
        ]

        def boundary(ledger, campaign, directory, attempt, preregistration,
                     worker, args, validator, *, prerequisite, **kwargs):
            with experiment.workflow.campaign_lock(campaign):
                prerequisite()
            return {"state": "PREFLIGHT_ONLY_NO_RESERVATION"}

        ledger_before = (self.root / experiment.LEDGER).read_bytes()
        with patch.object(experiment.workflow, "run_attempt", side_effect=boundary):
            with self.assertRaisesRegex(RuntimeError, "GPU UUID/environment changed"):
                self.execute()
            output = experiment.scopes(self.root, self.config, "smoke")
            seal = output["reports"] / "attempt_seal.json"
            before = seal.read_bytes()
            self.assertEqual(register.read()["events"], [])
            self.assertEqual(self.execute()["state"], "PREFLIGHT_ONLY_NO_RESERVATION")
        self.assertEqual(seal.read_bytes(), before)
        self.assertEqual((self.root / experiment.LEDGER).read_bytes(), ledger_before)
        register.reserve.assert_not_called()
        self.assertEqual(list(output["models"].iterdir()), [])

    def test_concurrent_own_reservation_stops_before_historical_recovery(self):
        register, _, _ = self.prepare()
        event = {"attempt_id": self.config["attempt_ids"]["smoke"], "state": "RESERVED"}
        register.read.side_effect = [{"events": []}, {"events": [event]}]
        with patch.object(experiment.workflow, "reconcile",
                          side_effect=AssertionError("RECOVERY_NOT_AUTHORIZED")) as reconcile:
            with self.assertRaisesRegex(RuntimeError, "already exists"):
                self.execute()
        reconcile.assert_not_called()
        register.reserve.assert_not_called()
        register.transition.assert_not_called()

    def _leave_unreserved_preflight(self):
        register, _, mocks = self.prepare()

        def stop(ledger, campaign, *args, prerequisite, **kwargs):
            with experiment.workflow.campaign_lock(campaign):
                prerequisite()
            raise RuntimeError("ARTIFICIAL_TRANSIENT_BEFORE_RESERVATION")

        with patch.object(experiment.workflow, "run_attempt", side_effect=stop):
            with self.assertRaisesRegex(RuntimeError, "ARTIFICIAL_TRANSIENT"):
                self.execute()
        return register, mocks, experiment.scopes(self.root, self.config, "smoke")

    def test_preflight_continuation_requires_identical_stable_authorities(self):
        register, _, output = self._leave_unreserved_preflight()
        path = output["reports"] / "attempt_seal.json"
        original = path.read_bytes()
        sealed = experiment.read_json(path)
        changes = {"config": {**sealed["config"], "config_hash": "d" * 64},
            "implementation": {**IMPL, "sha256": "d" * 64},
            "authorization_sha256": "d" * 64,
            "authorization": {**self.auth, "approved_by": "ANOTHER_FIXTURE_OPERATOR"},
            "preregistration": {**sealed["preregistration"], "population_sha256": "d" * 64},
            "parent_environment": {"fabricated": "DIFFERENT"},
            "parent_diagnostics": {"gpu_uuid": "GPU-FIXTURE-B"}}
        for key, value in changes.items():
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, "identity changed"):
                experiment._prepare_preflight(output, {**sealed, key: value})
            self.assertEqual(path.read_bytes(), original)
        # Even equivalent JSON is a different authorization file identity.
        self.auth_path.write_bytes(self.auth_path.read_bytes() + b"\n")
        with patch.object(experiment.workflow, "run_attempt") as run:
            with self.assertRaisesRegex(RuntimeError, "identity changed"):
                self.execute()
        run.assert_not_called()
        self.assertEqual(path.read_bytes(), original)
        register.reserve.assert_not_called()

    def test_partial_alias_or_unrecognized_preflight_content_is_never_reused(self):
        register, _, output = self._leave_unreserved_preflight()
        seal_bytes = (output["reports"] / "attempt_seal.json").read_bytes()
        sealed = experiment.read_json(output["reports"] / "attempt_seal.json")
        for variant in ("model", "foreign", "pending", "subdirectory", "alias", "missing_seal", "missing_models"):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as tmp:
                local = {part: Path(tmp) / part for part in ("reports", "models")}
                for directory in local.values(): directory.mkdir()
                (local["reports"] / "attempt_seal.json").write_bytes(seal_bytes)
                if variant == "model": (local["models"] / "checkpoint.pt").write_bytes(b"ARTIFICIAL_KEEP")
                if variant == "foreign": (local["reports"] / "foreign.json").write_text("{}")
                if variant == "pending": (local["reports"] / ".pending-fixture").write_text("partial")
                if variant == "subdirectory": (local["reports"] / "foreign").mkdir()
                if variant == "alias":
                    target = Path(tmp) / "fake_source.json"; target.write_text("{}")
                    (local["reports"] / "resource_precheck.json").symlink_to(target)
                if variant == "missing_seal": (local["reports"] / "attempt_seal.json").unlink()
                if variant == "missing_models": local["models"].rmdir()
                before = {p.relative_to(tmp).as_posix(): p.read_bytes()
                          for p in Path(tmp).rglob("*") if p.is_file() and not p.is_symlink()}
                with self.assertRaisesRegex(RuntimeError, "Existing scientific destination"):
                    experiment._prepare_preflight(local, sealed)
                self.assertEqual(before, {p.relative_to(tmp).as_posix(): p.read_bytes()
                    for p in Path(tmp).rglob("*") if p.is_file() and not p.is_symlink()})
        register.reserve.assert_not_called()

    def test_preflight_inventory_is_rechecked_under_common_mutex(self):
        register, _, output = self._leave_unreserved_preflight()

        def add_foreign(ledger, campaign, *args, prerequisite, **kwargs):
            with experiment.workflow.campaign_lock(campaign):
                (output["reports"] / "foreign_after_inspection.json").write_text("{}")
                prerequisite()
            self.fail("Foreign evidence reached reservation")

        with patch.object(experiment.workflow, "run_attempt", side_effect=add_foreign):
            with self.assertRaisesRegex(RuntimeError, "unrecognized evidence"):
                self.execute()
        self.assertTrue((output["reports"] / "foreign_after_inspection.json").is_file())
        register.reserve.assert_not_called()

    def test_historical_resource_prechecks_are_preserved_and_validated_before_reservation(self):
        register, _, output = self._leave_unreserved_preflight()
        resources = {"available_ram_bytes": 5 * 1024**3, "limits": self.config["resources"]}
        attempt = self.config["attempt_ids"]["smoke"]
        with experiment.workflow.campaign_lock(output["campaign"]):
            experiment.workflow._resource_observation(output["reports"], attempt, resources)
            experiment.workflow._resource_observation(output["reports"], attempt, resources)
        preserved = {p.name: p.read_bytes() for p in output["reports"].iterdir()}

        def observe(ledger, campaign, directory, *args, prerequisite, **kwargs):
            with experiment.workflow.campaign_lock(campaign):
                prerequisite()
                experiment.workflow._resource_observation(directory, attempt, resources)
            return {"state": "PREFLIGHT_ONLY_NO_RESERVATION"}

        with patch.object(experiment.workflow, "run_attempt", side_effect=observe):
            self.assertEqual(self.execute()["state"], "PREFLIGHT_ONLY_NO_RESERVATION")
        for name, value in preserved.items():
            self.assertEqual((output["reports"] / name).read_bytes(), value)
        invalid = output["reports"] / "resource_precheck_000003.json"
        value = experiment.read_json(invalid); value["previous_sha256"] = "d" * 64
        write_json(invalid, value, replace=True)
        before = {p.name: p.read_bytes() for p in output["reports"].iterdir()}
        with patch.object(experiment.workflow, "run_attempt", side_effect=observe):
            with self.assertRaisesRegex(ValueError, "precheck incoherente"):
                self.execute()
        self.assertEqual(before, {p.name: p.read_bytes() for p in output["reports"].iterdir()})
        register.reserve.assert_not_called()

    def test_consumed_ids_and_entry_guard_never_enable_another_reservation(self):
        register, _, _ = self.prepare()
        for state in ("DRAFT", "RESERVED", "STARTED", "FAILED", "COMPLETED", "CENSORED", "INTERRUPTED"):
            register.read.return_value = {"events": [{"attempt_id": self.config["attempt_ids"]["smoke"], "state": state}]}
            with self.subTest(state=state), patch.object(experiment.workflow, "run_attempt") as run:
                with self.assertRaisesRegex(RuntimeError, "already exists"):
                    self.execute()
                run.assert_not_called()
        register.read.return_value = {"events": []}
        guard = experiment._UnreservedAttempt(register, "fixture_only")
        with self.assertRaises(RuntimeError): guard.transition("fixture_only", "STARTED")
        with self.assertRaises(RuntimeError): guard.reserve("other", {})
        register.reserve.side_effect = RuntimeError("ARTIFICIAL_RESERVE_FAILURE")
        with self.assertRaisesRegex(RuntimeError, "ARTIFICIAL_RESERVE_FAILURE"):
            guard.reserve("fixture_only", {})
        with self.assertRaisesRegex(RuntimeError, "Only one reservation"):
            guard.reserve("fixture_only", {})
        register.read.return_value = {"events": [{"attempt_id": "fixture_only", "state": "RESERVED"}]}
        with self.assertRaisesRegex(RuntimeError, "already exists"): guard.read()
        register.read.return_value = {"events": []}; register.reserve.side_effect = None
        guard = experiment._UnreservedAttempt(register, "fixture_only")
        guard.reserve("fixture_only", {})
        register.read.return_value = {"events": [{"attempt_id": "fixture_only", "state": "STARTED"}]}
        self.assertEqual(guard.read()["events"][0]["state"], "STARTED")
        guard.transition("fixture_only", "COMPLETED", result={"artificial": True})
        register.transition.assert_called_once_with("fixture_only", "COMPLETED", result={"artificial": True})
        with self.assertRaises(RuntimeError): guard.reserve("fixture_only", {})

    def test_worker_gpu_uuid_must_equal_sealed_parent_before_amplitudes(self):
        register, registration, mocks = self.prepare()
        output = experiment.scopes(self.root, self.config, "smoke")
        environment = {"gpu_model": "SAME_NAME_TWO_DEVICES", "libraries": {"fixture": "1"}}
        seal = {"schema": experiment.SEAL_SCHEMA, "family": FAMILY, "kind": "smoke",
            "attempt_id": self.config["attempt_ids"]["smoke"], "config": self.config,
            "implementation": IMPL, "authorization": self.auth,
            "authorization_sha256": sha256_file(self.auth_path), "preregistration": registration,
            "parent_environment": environment, "parent_diagnostics": {"gpu_uuid": "GPU-FIXTURE-A"}}
        output["reports"].mkdir(parents=True)
        path = output["reports"] / "attempt_seal.json"
        write_json(path, seal)
        register.read.return_value = {"events": [
            {"attempt_id": seal["attempt_id"], "state": "RESERVED", "preregistration": registration},
            {"attempt_id": seal["attempt_id"], "state": "STARTED"}]}
        with patch.object(experiment, "_worker_environment", return_value=(environment, {"gpu_uuid": "GPU-FIXTURE-B"})), \
                patch.object(experiment, "smoke", side_effect=AssertionError("AMPLITUDES_FORBIDDEN")) as smoke:
            with self.assertRaises((ValueError, RuntimeError)):
                experiment.worker(output["reports"], self.root, "smoke", self.relative, sha256_file(path))
        smoke.assert_not_called()

    def test_completed_smoke_must_bind_exact_recipe_and_runtime(self):
        register, _, _ = self.prepare()
        output = experiment.scopes(self.root, self.config, "smoke")
        output["reports"].mkdir(parents=True)
        seal = {"schema": experiment.SEAL_SCHEMA, "family": FAMILY, "kind": "smoke",
            "attempt_id": self.config["attempt_ids"]["smoke"], "config": self.config,
            "implementation": IMPL, "authorization": self.auth}
        path = output["reports"] / "attempt_seal.json"
        register.read.return_value = {"events": [{"attempt_id": seal["attempt_id"],
            "state": "COMPLETED"}]}
        with patch.object(experiment, "load_evaluation_contract", return_value={}), \
                patch.object(experiment.workflow, "reconcile", return_value={"state": "COMPLETED"}) as reconcile:
            write_json(path, seal)
            self.assertEqual(experiment.matching_smoke(self.root, self.config, IMPL), seal)
            self.assertEqual(reconcile.call_count, 1)
            for change in ({"implementation": {**IMPL, "sha256": "d" * 64}},
                           {"config": {**self.config, "config_hash": "d" * 64}}):
                write_json(path, {**seal, **change}, replace=True)
                with self.assertRaisesRegex(RuntimeError, "SMOKE_IDENTITY"):
                    experiment.matching_smoke(self.root, self.config, IMPL)
            self.assertEqual(reconcile.call_count, 1)

    def test_failed_smoke_cannot_authorize_screening_or_trigger_recovery(self):
        register, _, _ = self.prepare()
        output = experiment.scopes(self.root, self.config, "smoke")
        output["reports"].mkdir(parents=True)
        seal = {"schema": experiment.SEAL_SCHEMA, "family": FAMILY, "kind": "smoke",
            "attempt_id": self.config["attempt_ids"]["smoke"], "config": self.config,
            "implementation": IMPL, "authorization": self.auth}
        write_json(output["reports"] / "attempt_seal.json", seal)
        register.read.return_value = {"events": [{"attempt_id": seal["attempt_id"], "state": "FAILED"}]}
        with patch.object(experiment, "load_evaluation_contract", return_value={}), \
                patch.object(experiment.workflow, "reconcile") as reconcile:
            with self.assertRaisesRegex(RuntimeError, "SMOKE_NOT_COMPLETED"):
                experiment.matching_smoke(self.root, self.config, IMPL)
        reconcile.assert_not_called()

    def test_authorization_and_artifact_paths_reject_escape_and_alias(self):
        self.boundaries()
        for path in ("../authorization.json", "ml/data/test/authorization.json",
                     experiment.CAMPAIGN + "/authorizations/../other.json"):
            with self.subTest(path=path), self.assertRaises(PermissionError):
                experiment.read_authorization(self.root, path, self.config, IMPL, "smoke")
        output = experiment.scopes(self.root, self.config, "smoke")
        for name in ("reports/../bad", "other/checkpoint.pt", "models/nested/model.pt"):
            with self.assertRaises((PermissionError, ValueError)):
                experiment.artifact(output, name)

    def test_static_description_does_not_claim_attempt_count_or_permission(self):
        mocks = self.boundaries()
        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
            self.assertEqual(experiment.main(["--describe"]), 0)
        result = json.loads(stdout.getvalue())
        self.assertEqual(result["state"], "STATIC_DESCRIPTION_NOT_AUTHORIZATION_OR_ATTEMPT_COUNT")
        self.assertNotIn("scientific_attempts_executed", result)
        mocks["load_metadata"].assert_not_called()
        mocks["ledger_for"].assert_not_called()

    def test_cli_failed_result_returns_nonzero(self):
        for state, expected in (("COMPLETED", 0), ("FAILED", 1), ("CENSORED", 1)):
            with patch.object(experiment, "execute", return_value={"state": state}), \
                    patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(experiment.main(["--execute", "--kind", "smoke",
                    "--authorization", "fixture", "--ledger-sha256", "b" * 64]), expected)


class PersistedResultTests(unittest.TestCase):
    def persisted(self):
        from test_fcn_costs import FCNCostTests
        fixture = FCNCostTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        context = {"method_id": FAMILY, "backend": "pytorch", "device_type": "cuda",
            "uses_g1": False, "uses_g2": False, "uses_host_device_transfer": True,
            "parameter_count_policy": "COUNTED"}
        # Fabricated environment and synchronization callback, never a CUDA API.
        environment = {**fixture.env, "cuda_available": True, "gpu_model": "FABRICATED_GPU",
            "gpu_count": 1, "cuda_runtime_version": "fixture", "cuda_driver_version": "fixture"}
        record, observations = fixture.run_measurement(execution_context=context,
            environment=environment, synchronize=lambda: None,
            peak_cuda_allocated_bytes=1234, peak_cuda_reserved_bytes=2345)
        record = experiment.cost_provenance(record)
        rows = [{**row, "target_class": i % 2} for i, row in enumerate(fixture.rows)]
        predictions, scores, reasons = [1] * 100, [.8] * 100, [None] * 100
        metrics = experiment.training.evaluate(rows, predictions, scores, identity(), reasons=reasons)
        output = {"reports": fixture.root / "reports", "models": fixture.root / "models"}
        for path in output.values():
            path.mkdir()
        for name in experiment.FIT_FILES:
            experiment.artifact(output, name).write_bytes(b"FABRICATED_ARTIFACT")
        config = proposed_config()
        train_rows = [{"window_id": f"artificial_train_{i}", "group_id": f"train_{i // 4}",
                       "target_class": i % 2, "split": "train"} for i in range(12)]
        self.train_rows = train_rows
        preparation = {"schema": experiment.training.PREPARATION_SCHEMA, "family": FAMILY,
            "fixture": False, "method": "window_zscore_float64_ddof0_to_float32",
            "training_policy": "record_exclusions_fit_valid_effective_train_only",
            "validation_policy": "all_original_ids_unavailable_with_reason", "partitions": {},
            "effective_train_class_weights": [1., 1.]}
        for split, part in (("train", train_rows), ("validation", rows)):
            mask = np.ones(len(part), dtype=np.bool_)
            preparation["partitions"][split] = {"original_rows_sha256": digest_json(part),
                "original_windows": len(part), "original_window_ids": [r["window_id"] for r in part],
                "effective_rows_sha256": digest_json(part), "effective_windows": len(part),
                "effective_by_class": {str(label): sum(r["target_class"] == label for r in part)
                                       for label in (0, 1)},
                "effective_support": experiment.training.validate_effective_support(part, mask, split),
                "valid_mask": mask.tolist(), "reasons": [None] * len(part), "excluded": []}
        self.replace(output, "preparation.json", preparation)
        prep_sha = sha256_file(output["reports"] / "preparation.json")
        saved = {"ids": [r["window_id"] for r in rows], "predictions": predictions,
            "scores": scores, "reasons": reasons, "metrics": metrics, "preparation_sha256": prep_sha}
        self.replace(output, "selected_predictions.json", saved)
        self.replace(output, "reload_predictions.json", {k: saved[k]
            for k in ("ids", "predictions", "scores", "reasons")})
        curve = [{"epoch": i, "train_weighted_loss": 1., "validation_macro_f1": metrics["macro_f1"],
                  "validation_confusion": metrics["confusion_matrix"], "improved": i == 1,
                  "patience_counter": i - 1} for i in range(1, 10)]
        self.replace(output, "curve.json", curve)
        fit_summary = {"best_epoch": 1, "best_macro_f1": metrics["macro_f1"], "epochs": 9,
            "stop_reason": "patience_8", "phase_times": {"training_seconds": 8.,
            "validation_seconds": 2., "selection_seconds": 1.}, "class_weights": [1., 1.],
            "fit_wall_seconds": 12., "preparation_seconds_before_fit": .25,
            "train_rows_sha256": digest_json(train_rows), "effective_train_rows_sha256": digest_json(train_rows),
            "preparation_sha256": prep_sha, "effective_train_windows": len(train_rows),
            "original_train_windows": len(train_rows)}
        telemetry = {**fit_summary, "schema": experiment.training.FIT_SCHEMA,
            "state": "FIT_FINISHED_NOT_CAMPAIGN_COMPLETED", "fixture": False, "family": FAMILY,
            "config_hash": config["config_hash"], "implementation_hash": IMPL["sha256"],
            "boundary": "epoch_loop_including_training_validation_selection_before_reload_and_costs",
            "peak_rss_bytes": 1234, "peak_cuda_allocated_bytes": 1234, "peak_cuda_reserved_bytes": 2345,
            "cost_status": "NOT_MEASURED", "checkpoint_sha256": sha256_file(output["models"] / "checkpoint.pt"),
            "selected_predictions_sha256": sha256_file(output["reports"] / "selected_predictions.json"),
            "curve_sha256": sha256_file(output["reports"] / "curve.json")}
        self.replace(output, "fit_telemetry.json", telemetry)
        summary = {**fit_summary, "metrics": metrics, "loading_data_seconds": .5,
            "fit_telemetry_sha256": sha256_file(output["reports"] / "fit_telemetry.json"),
            "historical_comparison": "NOT_PERFORMED_BY_RUNNER", "test_access": "NONE"}
        self.replace(output, "prebenchmark_summary.json", {**summary, "cost_status": "NOT_MEASURED"})
        self.replace(output, "summary.json", {**summary, "cost_status": "MEASURED", "scientific_issue_closed": False})
        write_json(output["models"] / "executed_config.json", config, replace=True)
        self.replace(output, "costs.json", record)
        self.replace(output, "cost_observations.json", observations)
        seal = {"kind": "screening", "family": FAMILY, "attempt_id": "fabricated_screening",
                "config": config, "implementation": IMPL}
        payload = {"schema": experiment.PAYLOAD_SCHEMA, "family": FAMILY, "kind": "screening",
            "attempt_id": "fabricated_screening", "seal_sha256": "a" * 64}
        contract = {"evaluation_identity": identity(), "cost_policy": fixture.policy}
        return fixture, output, seal, payload, contract, rows

    @staticmethod
    def replace(output, name, value):
        write_json(output["reports"] / name, value, replace=True)

    @staticmethod
    def bound(output, payload):
        return {**payload, "artifacts": {name: sha256_file(experiment.artifact(output, name))
            for name in experiment.FIT_FILES}}

    def check(self, values):
        fixture, output, seal, payload, contract, rows = values
        with patch.object(experiment, "load_metadata", return_value=(contract, {"validation": rows, "train": self.train_rows})), \
                patch.object(experiment, "build_model", side_effect=AssertionError("NO_MODEL_LOAD")):
            experiment.validate_result(fixture.root, output, seal, "a" * 64, self.bound(output, payload))

    def test_cost_helper_record_and_separate_observations_roundtrip(self):
        """Regression: costs have no `observations` member; observations are a second artifact."""
        values = self.persisted()
        self.assertNotIn("observations", experiment.read_json(values[1]["reports"] / "costs.json"))
        self.check(values)

    def test_observation_mutation_is_rejected_even_with_recomputed_manifest_hash(self):
        values = self.persisted()
        output = values[1]
        observations = experiment.read_json(output["reports"] / "cost_observations.json")
        observations["measurements"][0]["elapsed_seconds"] += .125
        self.replace(output, "cost_observations.json", observations)
        with self.assertRaises(ValueError):
            self.check(values)

    def test_cost_fit_wall_cannot_disagree_with_early_persisted_measurement(self):
        values = self.persisted()
        output = values[1]
        record = experiment.read_json(output["reports"] / "costs.json")
        record["timings"]["fit_wall_seconds"]["value"] = 13.
        self.replace(output, "costs.json", record)
        with self.assertRaises(ValueError):
            self.check(values)

    def rebind_early(self, output, change):
        early = experiment.read_json(output["reports"] / "fit_telemetry.json")
        early.update(change)
        self.replace(output, "fit_telemetry.json", early)
        for name in ("prebenchmark_summary.json", "summary.json"):
            value = experiment.read_json(output["reports"] / name)
            value["fit_telemetry_sha256"] = sha256_file(output["reports"] / "fit_telemetry.json")
            self.replace(output, name, value)

    def test_foreign_or_fixture_fit_telemetry_cannot_be_claimed_completed(self):
        for change in ({"family": "TCN"}, {"config_hash": "d" * 64},
                       {"implementation_hash": "d" * 64}, {"fixture": True}):
            values = self.persisted()
            self.rebind_early(values[1], change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.check(values)

    def test_forged_preparation_masks_or_class_weights_rejected(self):
        for modification in ("mask", "weights", "support"):
            values = self.persisted()
            output = values[1]
            prep = experiment.read_json(output["reports"] / "preparation.json")
            if modification == "mask":
                prep["partitions"]["train"]["valid_mask"][0] = False
            elif modification == "weights":
                prep["effective_train_class_weights"] = [3., 1.]
            else:
                prep["partitions"]["train"]["effective_support"]["support_gate"] = "RELAXED_ARTIFICIAL_FIXTURE"
            self.replace(output, "preparation.json", prep)
            prep_sha = sha256_file(output["reports"] / "preparation.json")
            saved = experiment.read_json(output["reports"] / "selected_predictions.json")
            saved["preparation_sha256"] = prep_sha
            self.replace(output, "selected_predictions.json", saved)
            for name in ("prebenchmark_summary.json", "summary.json"):
                value = experiment.read_json(output["reports"] / name)
                value["preparation_sha256"] = prep_sha
                self.replace(output, name, value)
            self.rebind_early(output, {"preparation_sha256": prep_sha,
                "selected_predictions_sha256": sha256_file(output["reports"] / "selected_predictions.json")})
            with self.subTest(modification=modification), self.assertRaises(ValueError):
                self.check(values)

    def test_curve_cannot_move_best_epoch_after_tie_with_consistent_file_hash(self):
        values = self.persisted()
        output = values[1]
        curve = experiment.read_json(output["reports"] / "curve.json")
        curve[1]["improved"] = True
        self.replace(output, "curve.json", curve)
        self.rebind_early(output, {"curve_sha256": sha256_file(output["reports"] / "curve.json")})
        with self.assertRaises(ValueError):
            self.check(values)

    def test_validation_prediction_tampering_rejected_with_new_artifact_hash(self):
        values = self.persisted()
        output = values[1]
        saved = experiment.read_json(output["reports"] / "selected_predictions.json")
        saved["predictions"][0] = 0
        self.replace(output, "selected_predictions.json", saved)
        with self.assertRaises(ValueError):
            self.check(values)

    def test_checkpoint_bytes_are_hashed_not_deserialized(self):
        values = self.persisted()
        fixture, output, seal, payload, contract, rows = values
        bound = self.bound(output, payload)
        experiment.artifact(output, "models/checkpoint.pt").write_bytes(b"CORRUPTED_FIXTURE")
        with patch.object(experiment, "load_metadata", side_effect=AssertionError("HASH_FIRST")):
            with self.assertRaisesRegex(ValueError, "Artifact hash"):
                experiment.validate_result(fixture.root, output, seal, "a" * 64, bound)

    def test_foreign_manifest_identity_rejected_before_metadata(self):
        values = self.persisted()
        fixture, output, seal, payload, contract, rows = values
        bound = self.bound(output, {**payload, "seal_sha256": "b" * 64})
        with patch.object(experiment, "load_metadata", side_effect=AssertionError("IDENTITY_FIRST")):
            with self.assertRaises(ValueError):
                experiment.validate_result(fixture.root, output, seal, "a" * 64, bound)

    def test_smoke_requires_both_cases_steps_and_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = {k: Path(tmp) / k for k in ("reports", "models")}
            for p in output.values(): p.mkdir()
            for name in experiment.SMOKE_FILES:
                experiment.artifact(output, name).write_bytes(b"ARTIFICIAL_CHECKPOINT")
            seal = {"kind": "smoke", "attempt_id": "fabricated_smoke"}
            payload = {"schema": experiment.PAYLOAD_SCHEMA, "family": FAMILY,
                "kind": "smoke", "attempt_id": seal["attempt_id"], "seal_sha256": "a" * 64}
            smoke = {"status": "PASS", "family": FAMILY,
                "cases": ["artificial", "fixed_train_minibatch"], "optimizer_steps": 2,
                "reload_classes_exact": True}
            for change in ({}, {"optimizer_steps": 1}, {"cases": ["artificial"]},
                           {"reload_classes_exact": False}):
                write_json(output["reports"] / "smoke.json", {**smoke, **change}, replace=True)
                current = {**payload, "artifacts": {name: sha256_file(experiment.artifact(output, name))
                    for name in experiment.SMOKE_FILES}}
                if not change:
                    experiment.validate_result(Path(tmp), output, seal, "a" * 64, current)
                else:
                    with self.assertRaises(ValueError):
                        experiment.validate_result(Path(tmp), output, seal, "a" * 64, current)


class SharedSpawnTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        history, _ = fixture_history(self.root)
        self.ledger = AttemptLedger(self.root / "fabricated_attempts.json", history)
        self.ledger.reserve("fabricated_bilstm_previous", prereg(family="BiLSTM"))
        self.ledger.transition("fabricated_bilstm_previous", "FAILED", reason="FABRICATED_OLD_FAILURE")
        self.old_events = deepcopy(self.ledger.read()["events"])
        self.directory = self.root / "fabricated_attempt"
        self.directory.mkdir()
        self.campaign = self.root / experiment.GLOBAL_CAMPAIGN
        self.registration = prereg(family=FAMILY, resources={"compute_backend": "cpu",
            "cpu_threads": 4, "maximum_wall_seconds": 30, "maximum_process_rss_bytes": 10 * 1024**3})
        self.limits = {"minimum_available_ram_bytes": 1, "maximum_wall_seconds": 30,
            "maximum_process_rss_bytes": 10 * 1024**3}

    def run_fixture(self, fail=False):
        return experiment.workflow.run_attempt(self.ledger, self.campaign, self.directory,
            "fabricated_andreotti", self.registration, fake_worker, (fail,), fake_validator,
            limits=self.limits, expected_ledger_sha=sha256_file(self.ledger.path))

    def test_guarded_spawn_preserves_old_failure_and_never_reexecutes(self):
        result = self.run_fixture()
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(self.ledger.read()["events"][:2], self.old_events)
        before = sha256_file(self.ledger.path)
        with patch.object(experiment.workflow.multiprocessing, "get_context",
                          side_effect=AssertionError("NO_SECOND_PROCESS")):
            replay = self.run_fixture()
        self.assertEqual(replay, result)
        self.assertEqual(before, sha256_file(self.ledger.path))

    def test_spawn_failure_keeps_consumption_and_evidence(self):
        result = self.run_fixture(True)
        self.assertEqual(result["state"], "FAILED")
        events = self.ledger.read()["events"]
        self.assertEqual(events[:2], self.old_events)
        self.assertEqual(sum(e["state"] == "RESERVED" and e["attempt_id"] == "fabricated_andreotti"
                             for e in events), 1)
        self.assertTrue((self.directory / "fixture_payload.json").is_file())

    def test_support_loss_after_reservation_fails_without_refunding_temporary_budget(self):
        attempt = "fabricated_andreotti_support_failure"
        before = self.ledger.budget()
        validator = Mock(side_effect=AssertionError("FAILED_PREPARATION_HAS_NO_MODEL_RESULT"))
        result = experiment.workflow.run_attempt(experiment._UnreservedAttempt(self.ledger, attempt),
            self.campaign, self.directory, attempt, self.registration, fake_support_worker,
            (str(self.ledger.path), attempt), validator, limits=self.limits,
            expected_ledger_sha=sha256_file(self.ledger.path))
        self.assertEqual(result["state"], "FAILED")
        validator.assert_not_called()
        events = self.ledger.read()["events"]
        self.assertEqual(events[:2], self.old_events)
        self.assertEqual([event["state"] for event in events if event["attempt_id"] == attempt],
                         ["RESERVED", "STARTED", "FAILED"])
        after = self.ledger.budget()
        for category, original in before["categories"].items():
            self.assertEqual(after["categories"][category]["used"],
                             original["used"] + (category == "screening"))
        self.assertEqual(after["prefreeze_scientific"]["used"], before["prefreeze_scientific"]["used"] + 1)
        failure = experiment.workflow.read_json(self.directory / "preparation_failure.json")
        self.assertEqual(failure["observed_ledger_states"], ["RESERVED", "STARTED"])
        self.assertEqual(failure["state"], "BLOCKED_BEFORE_FIT")
        self.assertIn("BLOCKED_EFFECTIVE_SUPPORT_TRAIN", failure["reason"])
        self.assertTrue(failure["fabricated_inputs_only"])
        self.assertEqual(failure["preparation_sha256"], sha256_file(self.directory / "preparation.json"))
        for split in ("train", "validation"):
            self.assertEqual(failure["baseline_support"][split]["support_gate"], "PASS")
        prepared = experiment.workflow.read_json(self.directory / "preparation.json")
        train = prepared["partitions"]["train"]
        self.assertEqual(train["valid_mask"], [True] * 5 + [False] * 2)
        self.assertEqual(train["reasons"], [None] * 5 + ["sigma_zero"] * 2)
        self.assertEqual(train["effective_support"]["support_gate"], "BLOCKED")
        self.assertEqual(prepared["partitions"]["validation"]["effective_support"]["support_gate"], "PASS")
        self.assertIsNone(prepared["effective_train_class_weights"])
        self.assertFalse((self.directory / "checkpoint.pt").exists())
        self.assertFalse((self.directory / "fit_telemetry.json").exists())

    def test_held_global_campaign_lock_prevents_reservation(self):
        before = sha256_file(self.ledger.path)
        with experiment.workflow.campaign_lock(self.campaign):
            with self.assertRaises((BlockingIOError, RuntimeError)):
                self.run_fixture()
        self.assertEqual(before, sha256_file(self.ledger.path))

    def test_resource_failure_leaves_temporary_ledger_unchanged(self):
        before = sha256_file(self.ledger.path)
        with patch.object(experiment.workflow, "resource_preflight", side_effect=RuntimeError("RAM_FIXTURE")):
            with self.assertRaisesRegex(RuntimeError, "RAM_FIXTURE"):
                self.run_fixture()
        self.assertEqual(before, sha256_file(self.ledger.path))


class LateFailureTests(unittest.TestCase):
    def test_tolerated_reload_drift_preserves_selected_scientific_metrics(self):
        """A tolerated reload difference must not invalidate the canonical fit report."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = {part: root / part for part in ("reports", "models")}
            for directory in output.values(): directory.mkdir()
            rows = {split: [{"window_id": f"artificial_{split}_{i}", "target_class": i,
                            "group_id": f"{split}_{i}"} for i in range(2)]
                    for split in ("train", "validation")}
            predictions, scores, reasons = [0, 1], [.1, .9], [None, None]
            reload_scores = [.10000001, .90000001]
            metrics = experiment.training.evaluate(rows["validation"], predictions,
                scores, identity(), reasons=reasons)
            saved = {"ids": [r["window_id"] for r in rows["validation"]],
                "predictions": predictions, "scores": scores, "reasons": reasons,
                "metrics": metrics}
            summary = {"best_epoch": 1, "epochs": 1, "fit_wall_seconds": 12.5,
                "class_weights": [1., 1.], "effective_train_rows_sha256": "d" * 64,
                "preparation_sha256": "e" * 64}

            class FabricatedCarrier:
                def to(self, device): return self
                def eval(self): return self
                def state_dict(self): return {}

            def fake_fit(*args, **kwargs):
                write_json(output["reports"] / "fit_telemetry.json", {
                    "fit_wall_seconds": 12.5, "origin": "FABRICATED_CLOCK"})
                write_json(output["reports"] / "selected_predictions.json", saved)
                return summary

            with ExitStack() as stack:
                stack.enter_context(patch.object(experiment, "load_amplitudes",
                    return_value=np.arange(8, dtype=np.float64).reshape(2, 4, 1)))
                stack.enter_context(patch.object(experiment, "configure_determinism", return_value={}))
                stack.enter_context(patch.object(experiment.torch.cuda, "reset_peak_memory_stats", return_value=None))
                stack.enter_context(patch.object(experiment, "build_model", return_value=FabricatedCarrier()))
                stack.enter_context(patch.object(experiment, "make_optimizer", return_value=object()))
                fit = stack.enter_context(patch.object(experiment.training, "train_epochs", side_effect=fake_fit))
                stack.enter_context(patch.object(experiment.training, "load_checkpoint", return_value=(FabricatedCarrier(), {})))
                stack.enter_context(patch.object(experiment.training, "infer_batches",
                    return_value=(predictions, reload_scores, reasons)))
                evaluate = stack.enter_context(patch.object(experiment.training, "evaluate",
                    wraps=experiment.training.evaluate))
                bench = stack.enter_context(patch.object(experiment, "benchmark",
                    return_value={"status": "MEASURED"}))
                experiment.screening(root, proposed_config(), IMPL,
                    {"evaluation_identity": identity()}, rows, output, Mock(),
                    {"fabricated": True}, {"fabricated": True})
            fit.assert_called_once()
            bench.assert_called_once()
            for filename in ("prebenchmark_summary.json", "summary.json"):
                self.assertEqual(experiment.read_json(output["reports"] / filename)["metrics"], metrics)
            reloaded = experiment.read_json(output["reports"] / "reload_predictions.json")
            self.assertEqual(reloaded["scores"], reload_scores)
            self.assertGreater(reloaded["maximum_score_absolute_difference"], 0.)
            self.assertEqual(experiment.read_json(output["reports"] / "selected_predictions.json"), saved)
            self.assertTrue(any(call.args[2] == reload_scores for call in evaluate.call_args_list))
            self.assertTrue(any(call.args[2] == scores for call in evaluate.call_args_list))

    def test_fit_and_selected_results_survive_a_late_benchmark_exception(self):
        """No train/forward: doubles emulate already-persisted artificial fit evidence."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = {part: root / part for part in ("reports", "models")}
            for directory in output.values(): directory.mkdir()
            rows = {split: [{"window_id": f"artificial_{split}_{i}", "target_class": i,
                            "group_id": f"{split}_{i}"} for i in range(2)]
                    for split in ("train", "validation")}
            config = proposed_config()
            raw = np.arange(8, dtype=np.float64).reshape(2, 4, 1)
            predictions, scores, reasons = [0, 1], [.1, .9], [None, None]
            metrics = experiment.training.evaluate(rows["validation"], predictions,
                scores, identity(), reasons=reasons)
            preparation = {"artificial": True}
            summary = {"best_epoch": 1, "epochs": 1, "fit_wall_seconds": 12.5,
                "class_weights": [1., 1.], "effective_train_rows_sha256": "d" * 64,
                "preparation_sha256": digest_json(preparation), "metrics": metrics}

            class FabricatedCarrier:
                def to(self, device): return self
                def eval(self): return self
                def state_dict(self): return {}

            def fake_fit(*args, **kwargs):
                write_json(output["reports"] / "fit_telemetry.json", {
                    "fit_wall_seconds": 12.5, "origin": "FABRICATED_CLOCK"})
                write_json(output["reports"] / "preparation.json", preparation)
                write_json(output["reports"] / "curve.json", [{"epoch": 1, "fabricated": True}])
                write_json(output["reports"] / "selected_predictions.json", {
                    "ids": [r["window_id"] for r in rows["validation"]],
                    "predictions": predictions, "scores": scores, "reasons": reasons,
                    "metrics": metrics})
                (output["models"] / "checkpoint.pt").write_bytes(b"FABRICATED_CHECKPOINT")
                return summary

            def late_failure(*args, **kwargs):
                early = experiment.read_json(output["reports"] / "fit_telemetry.json")
                self.assertEqual(early["fit_wall_seconds"], 12.5)
                pre = experiment.read_json(output["reports"] / "prebenchmark_summary.json")
                self.assertEqual(pre["fit_wall_seconds"], 12.5)
                self.assertEqual(pre["cost_status"], "NOT_MEASURED")
                self.assertEqual(pre["fit_telemetry_sha256"],
                    sha256_file(output["reports"] / "fit_telemetry.json"))
                raise RuntimeError("FABRICATED_BENCHMARK_FAILURE")

            with ExitStack() as stack:
                stack.enter_context(patch.object(experiment, "load_amplitudes", return_value=raw))
                stack.enter_context(patch.object(experiment, "configure_determinism", return_value={}))
                stack.enter_context(patch.object(experiment.torch.cuda, "reset_peak_memory_stats", return_value=None))
                stack.enter_context(patch.object(experiment, "build_model", return_value=FabricatedCarrier()))
                stack.enter_context(patch.object(experiment, "make_optimizer", return_value=object()))
                fit = stack.enter_context(patch.object(experiment.training, "train_epochs", side_effect=fake_fit))
                stack.enter_context(patch.object(experiment.training, "load_checkpoint", return_value=(FabricatedCarrier(), {})))
                stack.enter_context(patch.object(experiment.training, "infer_batches", return_value=(predictions, scores, reasons)))
                bench = stack.enter_context(patch.object(experiment, "benchmark", side_effect=late_failure))
                with self.assertRaisesRegex(RuntimeError, "FABRICATED_BENCHMARK_FAILURE"):
                    experiment.screening(root, config, IMPL, {"evaluation_identity": identity()}, rows,
                        output, Mock(), {"fabricated": True}, {"fabricated": True})
            fit.assert_called_once()
            bench.assert_called_once()
            self.assertEqual(experiment.read_json(output["reports"] / "fit_telemetry.json")["fit_wall_seconds"], 12.5)
            self.assertTrue((output["reports"] / "selected_predictions.json").is_file())
            self.assertTrue((output["reports"] / "reload_predictions.json").is_file())
            self.assertTrue((output["models"] / "checkpoint.pt").is_file())
            self.assertFalse((output["reports"] / "summary.json").exists())
            self.assertFalse((output["reports"] / "costs.json").exists())


if __name__ == "__main__":
    unittest.main()
