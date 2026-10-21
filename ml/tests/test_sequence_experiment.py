"""#136: CPU, ventanas artificiales cortas y ledgers TMP; cero campaña real."""
from copy import deepcopy
from contextlib import ExitStack, contextmanager
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
from attempt_ledger import AttemptLedger
from evaluation_guards import digest_json, sha256_file
from fcn_experiment import Guard, write_bytes, write_json
from fcn_model import class_weights, configure_determinism, make_optimizer, OPTIMIZER_PARAMETERS
import sequence_experiment as experiment
import sequence_training as training
from sequence_models import build_model
from sequence_preregistration import proposed_config
from test_attempt_ledger import fixture_history, prereg
from test_sequence_preregistration import authorization, inputs


IMPL = {"sha256": "a" * 64, "files": {"fixture_implementation.py": "c" * 64}}
ROWS_SHA = "d" * 64
GPU_UUID = "GPU-12345678-1234-1234-1234-123456789abc"


def fixture_rows():
    return [{"window_id": "fixture_v" + str(i), "target_class": i % 2,
             "group_id": "fixture_subject_" + str(i % 2)} for i in range(4)]


def fixture_identity():
    return {"task_id": "rhythm_N_AFIB_v1", "split": "validation",
            "population": "fabricated_short_CPU", "protocol": "fixture_only"}


def fake_worker(directory, fail=False):
    """Top-level spawn fixture: no modelo, ECG, CUDA ni lector de repositorio."""
    if fail:
        raise RuntimeError("FIXTURE_INTENTIONAL_FAILURE")
    experiment.workflow.create_json(Path(directory) / "fixture_payload.json", {"fixture": True})
    return {"fixture_sha": sha256_file(Path(directory) / "fixture_payload.json")}


def fake_validator(directory, payload):
    if payload != {"fixture_sha": sha256_file(Path(directory) / "fixture_payload.json")}:
        raise ValueError("Fixture recuperado alterado")


class TrainingTests(unittest.TestCase):
    def setUp(self):
        configure_determinism(seed=42, threads=4, cuda=False)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.x = np.linspace(-2, 3, 4 * 16, dtype=np.float64).reshape(4, 16, 1)
        self.labels = np.asarray([0, 0, 0, 1])
        self.rows = fixture_rows()

    def model(self, family="BiLSTM"):
        config = proposed_config(family)
        return config, build_model(config, fixture=True, window_samples=16)

    def checkpoint(self, family="BiLSTM"):
        config, model = self.model(family)
        path = self.directory / "checkpoint.pt"
        write_bytes(path, training.checkpoint_bytes(model, config, IMPL, [1., 2.], 1,
                                                    ROWS_SHA, fixture=True), replace=True)
        return path, config, model

    def train(self, family="BiLSTM", **kwargs):
        config, model = self.model(family)
        return training.train_epochs(model, make_optimizer(model), self.x, self.labels,
            self.x, self.rows, config, IMPL, fixture_identity(), self.directory,
            device="cpu", guard=Guard(60, 10 * 1024**3), train_rows_sha256=ROWS_SHA,
            fixture=True, maximum_epochs=kwargs.pop("maximum_epochs", 1), **kwargs)

    def test_both_families_use_same_cpu_fixture_training_and_strict_reload(self):
        for family in ("BiLSTM", "TCN"):
            with self.subTest(family=family):
                result = self.train(family)
                config = proposed_config(family)
                restored, payload = training.load_checkpoint(self.directory / "checkpoint.pt",
                    config, IMPL, fixture=True, window_samples=16,
                    expected_epoch=result["best_epoch"], expected_weights=class_weights(self.labels),
                    train_rows_sha256=ROWS_SHA)
                self.assertEqual(payload["family"], family)
                self.assertEqual(payload["class_weights"], class_weights(self.labels).tolist())
                predicted, scores = training.infer_batches(restored, self.x, 2, "cpu", fixture=True)
                saved = experiment.read_json(self.directory / "selected_predictions.json")
                self.assertEqual(predicted, saved["predictions"])
                np.testing.assert_allclose(scores, saved["scores"], atol=1e-6, rtol=1e-5)
                self.assertEqual(result["epochs"], 1)
                self.assertEqual(result["stop_reason"], "max_epochs")

    def test_class_balance_uses_train_not_validation_distribution(self):
        result = self.train()
        self.assertEqual(result["class_weights"], [float(np.float32(4 / 6)), 2.0])
        self.assertNotEqual(result["class_weights"], class_weights([r["target_class"] for r in self.rows]).tolist())

    def test_checkpoint_first_maximum_on_tie(self):
        real = training.evaluate
        def tied(*args, **kwargs):
            result = real(*args, **kwargs)
            result["macro_f1"] = .5
            return result
        with patch.object(training, "evaluate", side_effect=tied):
            summary = self.train(maximum_epochs=3)
        self.assertEqual(summary["best_epoch"], 1)
        _, saved = training.load_checkpoint(self.directory / "checkpoint.pt", proposed_config("BiLSTM"),
                                             IMPL, fixture=True, window_samples=16)
        self.assertEqual(saved["epoch"], 1)

    def test_early_stopping_eight_non_improving_epochs_preserves_first(self):
        with patch.object(training, "evaluate", return_value={"macro_f1": .5, "confusion_matrix": [[2, 0, 0], [2, 0, 0]]}):
            summary = self.train(maximum_epochs=12)
        self.assertEqual((summary["best_epoch"], summary["epochs"], summary["stop_reason"]), (1, 9, "patience_8"))

    def test_checkpoint_model_and_curve_can_use_separate_tmp_destinations(self):
        models = self.directory / "models"
        result = self.train(checkpoint_directory=models)
        self.assertTrue((models / "checkpoint.pt").is_file())
        self.assertTrue((self.directory / "curve.json").is_file())
        self.assertFalse((self.directory / "checkpoint.pt").exists())
        self.assertEqual(result["best_epoch"], 1)

    def test_identity_input_is_not_centered_or_scaled(self):
        config, model = self.model()
        seen = []
        handle = model.register_forward_pre_hook(lambda _m, args: seen.append(args[0].detach().clone()))
        try:
            training.infer_batches(model, self.x, 4, "cpu", fixture=True)
        finally:
            handle.remove()
        self.assertTrue(torch.equal(seen[0], torch.from_numpy(self.x.astype(np.float32))))
        self.assertNotAlmostEqual(float(seen[0].mean()), 0)

    def test_adam_helper_matches_explicit_preregistered_defaults(self):
        config, model = self.model()
        optimizer = make_optimizer(model)
        self.assertEqual(optimizer.defaults, OPTIMIZER_PARAMETERS)
        self.assertEqual(optimizer.defaults["lr"], config["training"]["learning_rate"])

    def test_unknown_fixture_device_or_production_epoch_override_rejected_before_forward(self):
        config, model = self.model()
        with self.assertRaises(PermissionError):
            training.infer_batches(model, self.x, 4, "cuda:0", fixture=True)
        with self.assertRaises(ValueError):
            training.train_epochs(model, make_optimizer(model), self.x, self.labels,
                self.x, self.rows, config, IMPL, fixture_identity(), self.directory,
                device="cpu", guard=Guard(), train_rows_sha256=ROWS_SHA,
                maximum_epochs=1)

    def test_misaligned_labels_or_metadata_and_nonfinite_windows_rejected(self):
        config, model = self.model()
        for labels, rows, x in ((self.labels[:3], self.rows, self.x),
                                (self.labels, self.rows[:3], self.x),
                                (self.labels, self.rows, np.full_like(self.x, np.nan))):
            with self.subTest(labels=len(labels), rows=len(rows)), self.assertRaises(ValueError):
                training.train_epochs(model, make_optimizer(model), x, labels, self.x, rows,
                    config, IMPL, fixture_identity(), self.directory, device="cpu", guard=Guard(),
                    train_rows_sha256=ROWS_SHA, fixture=True, maximum_epochs=1)

    def test_checkpoint_families_hashes_population_epoch_and_weights_bound(self):
        path, config, _ = self.checkpoint()
        changes = ({"implementation": {"sha256": "f" * 64, "files": IMPL["files"]}},
                   {"config": proposed_config("TCN")}, {"expected_epoch": 2},
                   {"expected_weights": [1., 3.]}, {"train_rows_sha256": "e" * 64})
        for change in changes:
            args = {"config": config, "implementation": IMPL, "fixture": True, "window_samples": 16}
            args.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                training.load_checkpoint(path, **args)

    def test_checkpoint_rejects_dtype_corruption_even_when_torch_would_cast(self):
        path, config, _ = self.checkpoint()
        payload = torch.load(path, weights_only=True, map_location="cpu")
        key = next(iter(payload["state_dict"]))
        payload["state_dict"][key] = payload["state_dict"][key].to(torch.float64)
        torch.save(payload, path)
        with self.assertRaisesRegex(ValueError, "dtype"):
            training.load_checkpoint(path, config, IMPL, fixture=True, window_samples=16)

    def test_checkpoint_rejects_nonfinite_state_and_extra_keys(self):
        for mode in ("nan", "extra"):
            path, config, _ = self.checkpoint()
            payload = torch.load(path, weights_only=True, map_location="cpu")
            if mode == "nan":
                next(iter(payload["state_dict"].values())).fill_(float("nan"))
            else:
                payload["unreviewed"] = True
            torch.save(payload, path)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                training.load_checkpoint(path, config, IMPL, fixture=True, window_samples=16)

    def test_unreadable_or_symlink_checkpoint_stops_without_training(self):
        path = self.directory / "broken.pt"
        path.write_bytes(b"not-a-state-dict")
        with self.assertRaises(ValueError):
            training.load_checkpoint(path, proposed_config("BiLSTM"), IMPL, fixture=True, window_samples=16)
        link = self.directory / "link.pt"
        link.symlink_to(path)
        with self.assertRaises(PermissionError):
            training.load_checkpoint(link, proposed_config("BiLSTM"), IMPL, fixture=True, window_samples=16)


class RunnerGatesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        visibility = patch.dict(experiment.os.environ, {"CUDA_VISIBLE_DEVICES": "0"})
        visibility.start()
        self.addCleanup(visibility.stop)
        self.root = Path(self.temp.name)
        self.config = proposed_config("BiLSTM")
        self.auth = authorization(self.config)
        self.auth_path = experiment.CAMPAIGN + "/authorizations/fixture_smoke.json"
        path = self.root / self.auth_path
        path.parent.mkdir(parents=True)
        write_json(path, self.auth)

    def boundaries(self, **overrides):
        defaults = {"load_config": self.config, "implementation_identity": IMPL,
                    "ignored": None, "load_metadata": AssertionError("metadata forbidden"),
                    "load_evaluation_contract": AssertionError("contract forbidden"),
                    "parent_environment": AssertionError("resources forbidden"),
                    "ledger_for": AssertionError("ledger reader forbidden")}
        defaults.update(overrides)
        stack = ExitStack()
        self.addCleanup(stack.close)
        mocks = {}
        for name, value in defaults.items():
            mocks[name] = stack.enter_context(patch.object(experiment, name,
                **({"side_effect": value} if isinstance(value, BaseException) else {"return_value": value})))
        return mocks

    def test_no_go_rejects_before_contract_metadata_resources_and_ledger(self):
        mocks = self.boundaries()
        self.auth["approved"] = False
        (self.root / self.auth_path).write_text(json.dumps(self.auth))
        with self.assertRaises(PermissionError):
            experiment.execute(self.root, "bilstm", "smoke", self.auth_path, "b" * 64)
        for name in ("load_metadata", "load_evaluation_contract", "parent_environment", "ledger_for"):
            mocks[name].assert_not_called()

    def test_wrong_config_code_family_and_kind_go_cannot_reach_data(self):
        mocks = self.boundaries()
        for key, value in (("config_hash", "c" * 64), ("implementation_hash", "c" * 64),
                           ("family", "TCN"), ("kind", "screening")):
            auth = dict(self.auth, **{key: value})
            (self.root / self.auth_path).write_text(json.dumps(auth))
            with self.subTest(key=key), self.assertRaises(PermissionError):
                experiment.execute(self.root, "bilstm", "smoke", self.auth_path, "b" * 64)
        mocks["load_metadata"].assert_not_called()

    def test_cli_snapshot_must_equal_authorization_before_any_metadata(self):
        mocks = self.boundaries()
        with self.assertRaisesRegex(PermissionError, "Snapshot CLI"):
            experiment.execute(self.root, "bilstm", "smoke", self.auth_path, "c" * 64)
        mocks["load_metadata"].assert_not_called()
        mocks["load_evaluation_contract"].assert_not_called()

    def test_changed_live_ledger_stops_before_contract_loader_forward_or_reservation(self):
        mocks = self.boundaries()
        ledger = self.root / experiment.LEDGER
        ledger.parent.mkdir(parents=True)
        ledger.write_text('{"fixture":"changed"}')
        with patch.object(experiment.workflow, "run_attempt", side_effect=AssertionError("reserve forbidden")) as reserve:
            with self.assertRaisesRegex(RuntimeError, "LEDGER_CHANGED_BEFORE_DATA"):
                experiment.execute(self.root, "bilstm", "smoke", self.auth_path, "b" * 64)
        reserve.assert_not_called()
        mocks["load_metadata"].assert_not_called()
        mocks["load_evaluation_contract"].assert_not_called()

    def test_contract_disagreement_stops_before_resources_and_reserve(self):
        ledger = self.root / experiment.LEDGER
        ledger.parent.mkdir(parents=True)
        ledger.write_text('{"fixture":true}')
        self.auth["ledger_sha256"] = sha256_file(ledger)
        (self.root / self.auth_path).write_text(json.dumps(self.auth))
        mocks = self.boundaries(load_evaluation_contract={"future_ledger_path": experiment.LEDGER},
                                load_metadata=({"different_contract": True}, {}))
        with self.assertRaisesRegex(ValueError, "Contrato distinto"):
            experiment.execute(self.root, "bilstm", "smoke", self.auth_path, self.auth["ledger_sha256"])
        mocks["parent_environment"].assert_not_called()

    def prepared_fixture(self):
        ledger = self.root / experiment.LEDGER
        ledger.parent.mkdir(parents=True)
        ledger.write_text('{"fixture":true}')
        self.auth["ledger_sha256"] = sha256_file(ledger)
        (self.root / self.auth_path).write_text(json.dumps(self.auth))
        contract, rows, _, env = inputs()
        contract["future_ledger_path"] = experiment.LEDGER
        register = Mock()
        register.read.return_value = {"events": []}
        mocks = self.boundaries(load_evaluation_contract=contract, load_metadata=(contract, rows),
                                parent_environment=(env, {"fixture": True}), ledger_for=register)
        return contract, rows, env, register, mocks

    def test_authorized_fixture_seals_exact_identity_and_routes_through_spawn_workflow_without_science(self):
        _contract, _rows, _env, _ledger, mocks = self.prepared_fixture()
        seen = {}
        def fixture_boundary(ledger, campaign, directory, attempt, registration, worker, args, validator,
                             *, limits, expected_ledger_sha, prerequisite):
            seen.update(campaign=campaign, attempt=attempt, prereg=registration, worker=worker, args=args)
            prerequisite()
            self.assertEqual(expected_ledger_sha, self.auth["ledger_sha256"])
            return {"state": "NOT_EXECUTED_FIXTURE"}
        with patch.object(experiment.workflow, "run_attempt", side_effect=fixture_boundary):
            result = experiment.execute(self.root, "bilstm", "smoke", self.auth_path, self.auth["ledger_sha256"])
        self.assertEqual(result["state"], "NOT_EXECUTED_FIXTURE")
        self.assertEqual(seen["campaign"], self.root / experiment.GLOBAL_CAMPAIGN)
        self.assertIs(seen["worker"], experiment.worker)
        self.assertEqual(seen["prereg"]["configuration_sha256"], self.config["config_hash"])
        output = experiment.scopes(self.root, self.config, "smoke")
        seal = experiment.read_json(output["reports"] / "attempt_seal.json")
        self.assertEqual(seal["authorization"], self.auth)
        self.assertEqual(seal["implementation"], IMPL)
        mocks["load_metadata"].assert_called_once()

    def test_orphan_scientific_artifact_cannot_be_overwritten_under_new_reservation(self):
        self.prepared_fixture()
        output = experiment.scopes(self.root, self.config, "smoke")
        output["models"].mkdir(parents=True)
        artifact = output["models"] / "smoke_train.pt"
        artifact.write_bytes(b"fixture orphan preserved")
        before = sha256_file(artifact)
        with patch.object(experiment.workflow, "run_attempt", side_effect=AssertionError("no reserve")):
            with self.assertRaisesRegex(RuntimeError, "ARTIFACT_WITHOUT_RESERVATION"):
                experiment.execute(self.root, "bilstm", "smoke", self.auth_path, self.auth["ledger_sha256"])
        self.assertEqual(sha256_file(artifact), before)

    def test_recovery_acquires_shared_campaign_lock_and_never_invokes_execution(self):
        contract, rows, env, register, _ = self.prepared_fixture()
        output = experiment.scopes(self.root, self.config, "smoke")
        seal = {"fixture": "no production result"}
        entered = []
        @contextmanager
        def locked(directory):
            entered.append(directory)
            yield
        with patch.object(experiment, "_validated_seal", return_value=(seal, "e" * 64)):
            with patch.object(experiment.workflow, "campaign_lock", side_effect=locked):
                with patch.object(experiment.workflow, "reconcile", return_value={"state": "COMPLETED"}) as recovery:
                    with patch.object(experiment.workflow, "run_attempt", side_effect=AssertionError("no execution")):
                        result = experiment.execute(self.root, "bilstm", "smoke", self.auth_path,
                            self.auth["ledger_sha256"], recover=True)
        self.assertEqual(entered, [output["campaign"]])
        self.assertEqual(result, {"state": "COMPLETED"})
        recovery.assert_called_once()

    def test_authorization_path_cannot_escape_campaign_or_use_symlink(self):
        with patch.object(experiment, "ignored", return_value=None):
            for relative in ("../../private.json", "ml/data/test/authorization.json", "other.json"):
                with self.subTest(path=relative), self.assertRaises(PermissionError):
                    experiment.read_authorization(self.root, relative, self.config, IMPL, "smoke")
            link = self.root / experiment.CAMPAIGN / "authorizations/link.json"
            link.symlink_to(self.root / self.auth_path)
            with self.assertRaises(PermissionError):
                experiment.read_authorization(self.root, link.relative_to(self.root).as_posix(), self.config, IMPL, "smoke")

    def test_family_scopes_share_single_campaign_gpu_lock_and_no_arbitrary_paths(self):
        with patch.object(experiment, "ignored", return_value=None):
            a = experiment.scopes(self.root, self.config, "smoke")
            b = experiment.scopes(self.root, proposed_config("TCN"), "smoke")
            self.assertEqual(a["campaign"], b["campaign"])
            self.assertNotEqual(a["reports"], b["reports"])
            bad = deepcopy(self.config)
            bad["paths"]["reports"] = "../test"
            with self.assertRaises(PermissionError):
                experiment.scopes(self.root, bad, "smoke")

    def test_scope_and_authorization_reuse_ignored_helper_with_absolute_paths(self):
        # La implementación histórica exige Paths absolutos; solo se simula
        # git check-ignore, nunca el helper que queremos acreditar.
        with patch("fcn_experiment.subprocess.run", return_value=Mock(returncode=0)):
            output = experiment.scopes(self.root, self.config, "smoke")
            auth, _ = experiment.read_authorization(self.root, self.auth_path,
                                                     self.config, IMPL, "smoke")
        self.assertEqual(auth, self.auth)
        self.assertTrue(output["reports"].is_absolute())

    def test_describe_reads_public_code_only_no_data_ledger_or_cuda(self):
        mocks = self.boundaries()
        result = experiment.describe(self.root, "bilstm")
        self.assertEqual(result["scientific_attempts_executed"], 0)
        self.assertFalse(result["authorization_created"])
        mocks["load_metadata"].assert_not_called()
        mocks["parent_environment"].assert_not_called()
        mocks["ledger_for"].assert_not_called()

    def test_cli_default_is_description_and_incomplete_execution_never_calls_execute(self):
        with patch.object(experiment, "describe", return_value={"fixture": True}) as describe:
            with patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(experiment.main(["--family", "bilstm"]), 0)
            describe.assert_called_once()
        with patch.object(experiment, "execute", side_effect=AssertionError("forbidden")) as execute:
            with patch("sys.stderr", new_callable=io.StringIO), self.assertRaises(SystemExit):
                experiment.main(["--family", "bilstm", "--execute"])
            execute.assert_not_called()

    def test_parent_inventory_has_no_torch_cuda_call_and_declares_limit(self):
        queries = [Mock(returncode=0, stdout="0, FIXTURE_GPU, 123.45, 6144, 5120, " + GPU_UUID + "\n", stderr=""),
                   Mock(returncode=0, stdout="", stderr="")]
        with patch.object(experiment.workflow, "resource_preflight", return_value={}):
            with patch.object(experiment.subprocess, "run", side_effect=queries):
                with patch.object(experiment, "collect_environment", return_value={"fixture": "env"}):
                    env, diag = experiment.parent_environment(self.config)
        self.assertEqual(env, {"fixture": "env"})
        self.assertFalse(diag["torch_cuda_operation_verified"])
        self.assertEqual(diag["gpu_free_total_bytes"][0], 5120 * 1024**2)

    def test_parent_gpu_resource_failures_and_unknown_users_fail_closed(self):
        cases = ((Mock(returncode=1, stdout="", stderr="NVML failed"), None),
                 (Mock(returncode=0, stdout="0, GPU, 1.2, 6144, 1024, " + GPU_UUID + "\n", stderr=""), None),
                 (Mock(returncode=0, stdout="0, GPU, 1.2, 6144, 5120, " + GPU_UUID + "\n", stderr=""),
                  Mock(returncode=1, stdout="", stderr="Permission denied")),
                 (Mock(returncode=0, stdout="0, GPU, 1.2, 6144, 5120, " + GPU_UUID + "\n", stderr=""),
                  Mock(returncode=0, stdout=GPU_UUID + ", 999999", stderr="")))
        for nvml, users in cases:
            with self.subTest(nvml=nvml.stdout, users=users):
                with patch.object(experiment.workflow, "resource_preflight", return_value={}):
                    with patch.object(experiment.subprocess, "run", side_effect=[nvml] + ([users] if users else [])):
                        with self.assertRaises(RuntimeError):
                            experiment.parent_environment(self.config)

    def test_worker_resource_recheck_never_falls_back_to_cpu(self):
        environment = {"libraries": {}, "gpu_model": "fixture", "gpu_count": 1,
                       "cuda_runtime_version": "fixture", "determinism": {}}
        for ram, vram in ((3 * 1024**3, 6 * 1024**3), (6 * 1024**3, 3 * 1024**3)):
            with ExitStack() as stack:
                stack.enter_context(patch.object(experiment, "parent_environment", return_value=(environment, {"gpu_uuid": GPU_UUID})))
                stack.enter_context(patch.object(experiment, "configure_determinism", return_value={}))
                stack.enter_context(patch.object(experiment.torch.cuda, "get_device_name", return_value="fixture"))
                stack.enter_context(patch.object(experiment.torch.cuda, "get_device_properties", return_value=SimpleNamespace(uuid=GPU_UUID)))
                stack.enter_context(patch.object(experiment.torch.cuda, "device_count", return_value=1))
                stack.enter_context(patch.object(experiment.torch.cuda, "mem_get_info", return_value=(vram, 6 * 1024**3)))
                stack.enter_context(patch.object(experiment.psutil, "virtual_memory", return_value=SimpleNamespace(available=ram)))
                stack.enter_context(patch.object(experiment, "_compute_users", return_value=[]))
                with self.assertRaisesRegex(RuntimeError, "WORKER_RAM_OR_VRAM"):
                    experiment._worker_environment(self.config)

    def test_display_context_is_not_a_foreign_compute_campaign(self):
        def inventory(arguments, **_kwargs):
            query = next((a for a in arguments if a.startswith("--query-")), "")
            if query.startswith("--query-gpu="):
                fields = "0, FIXTURE_GPU, 123.45, 6144, 5120"
                if "uuid" in query:
                    fields += ", " + GPU_UUID
                return Mock(returncode=0, stdout=fields + "\n", stderr="")
            if query.startswith("--query-compute-apps="):
                return Mock(returncode=0, stdout="", stderr="")
            if arguments[0] == "fuser":
                return Mock(returncode=0, stdout="999999", stderr="/dev/nvidia0: Xorg (graphics only)")
            raise AssertionError("Unexpected query")
        with patch.object(experiment.workflow, "resource_preflight", return_value={}):
            with patch.object(experiment.subprocess, "run", side_effect=inventory):
                with patch.object(experiment, "collect_environment", return_value={"fixture": "env"}):
                    env, diag = experiment.parent_environment(self.config)
        self.assertEqual(env, {"fixture": "env"})
        self.assertFalse(diag["torch_cuda_operation_verified"])

    def test_worker_does_not_reintroduce_historical_fuser_check(self):
        env = {"libraries": {"fixture": "1"}, "gpu_model": "FIXTURE_GPU", "gpu_count": 1,
               "cuda_runtime_version": "fixture", "determinism": {}}
        diag = {"gpu_uuid": GPU_UUID, "ram_available_bytes": 6 * 1024**3,
                "gpu_free_total_bytes": [5 * 1024**3, 6 * 1024**3]}
        with ExitStack() as stack:
            stack.enter_context(patch.object(experiment, "runtime_environment", create=True,
                                             side_effect=AssertionError("LEGACY_FUSER_FORBIDDEN")))
            stack.enter_context(patch.object(experiment, "parent_environment", return_value=(env, diag)))
            stack.enter_context(patch.object(experiment, "configure_determinism", return_value={
                "seed": 42, "threads": 4, "interop_threads": 1, "fixture": True}))
            stack.enter_context(patch.object(experiment.torch.cuda, "get_device_name", return_value="FIXTURE_GPU"))
            stack.enter_context(patch.object(experiment.torch.cuda, "get_device_properties", return_value=SimpleNamespace(uuid=GPU_UUID)))
            stack.enter_context(patch.object(experiment.torch.cuda, "device_count", return_value=1))
            stack.enter_context(patch.object(experiment.torch.cuda, "mem_get_info", return_value=(5 * 1024**3, 6 * 1024**3)))
            stack.enter_context(patch.object(experiment.psutil, "virtual_memory", return_value=SimpleNamespace(available=6 * 1024**3)))
            stack.enter_context(patch.object(experiment, "collect_environment", return_value={"fixture": "cuda env"}))
            stack.enter_context(patch.object(experiment, "_compute_users", return_value=[]))
            actual, evidence = experiment._worker_environment(self.config)
        self.assertEqual(actual, {"fixture": "cuda env"})
        self.assertEqual(evidence["boundary"], "WORKER_TORCH_CUDA_AND_RESOURCE_RECHECK")
        self.assertTrue(evidence["torch_cuda_runtime_api_verified"])
        self.assertFalse(evidence["torch_cuda_operation_verified"])

    def test_compute_inventory_only_allows_own_pid_and_ignores_other_gpu(self):
        other = "GPU-87654321-1234-1234-1234-123456789abc"
        for stdout, allowed, expected in (("", None, []),
                (GPU_UUID + ", 42\n", 42, [42]), (other + ", 99\n", None, [])):
            with self.subTest(stdout=stdout, allowed=allowed):
                with patch.object(experiment.subprocess, "run", return_value=Mock(returncode=0, stdout=stdout, stderr="")):
                    self.assertEqual(experiment._compute_users(GPU_UUID, allowed_pid=allowed), expected)

    def test_compute_inventory_rejects_errors_malformed_duplicate_unknown_pid_and_foreign_compute(self):
        invalid = (Mock(returncode=1, stdout="", stderr="unavailable"),
                   Mock(returncode=0, stdout="N/A", stderr=""),
                   Mock(returncode=0, stdout="", stderr="Warning: denied"),
                   Mock(returncode=0, stdout=GPU_UUID + ", not-a-pid", stderr=""),
                   Mock(returncode=0, stdout=GPU_UUID + ", 0", stderr=""),
                   Mock(returncode=0, stdout=GPU_UUID + ", 99\n" + GPU_UUID + ", 99\n", stderr=""),
                   Mock(returncode=0, stdout=GPU_UUID + ", 99\n", stderr=""))
        for result in invalid:
            with self.subTest(stdout=result.stdout, stderr=result.stderr):
                with patch.object(experiment.subprocess, "run", return_value=result):
                    with self.assertRaises(RuntimeError):
                        experiment._compute_users(GPU_UUID)

    def test_known_cuda_visible_device_mismatch_stops_before_reservation(self):
        response = Mock(returncode=0, stdout="0, GPU, 1.2, 6144, 5120, " + GPU_UUID + "\n", stderr="")
        with patch.object(experiment.workflow, "resource_preflight", return_value={}):
            with patch.object(experiment.subprocess, "run", return_value=response):
                with patch.dict(experiment.os.environ, {"CUDA_VISIBLE_DEVICES": "1"}):
                    with self.assertRaisesRegex(RuntimeError, "VISIBLE_DEVICES_MAPPING"):
                        experiment.parent_environment(self.config)

    def test_family_cost_provenance_adaptation_preserves_all_values_ids_and_observations(self):
        from test_fcn_costs import FCNCostTests
        fixture = FCNCostTests()
        fixture.setUp()
        try:
            record, observations = fixture.run_measurement(execution_context={
                "method_id": "BiLSTM", "backend": "pytorch", "device_type": "cpu",
                "uses_g1": False, "uses_g2": False, "uses_host_device_transfer": False,
                "parameter_count_policy": "COUNTED"})
            before, old_observations = deepcopy(record), deepcopy(observations)
            self.assertIn("FCN", json.dumps(record))
            adapted = experiment.family_cost_provenance(record, "BiLSTM")
            self.assertNotIn("FCN", json.dumps(adapted))
            def without_provenance(value):
                if isinstance(value, dict):
                    return {k: without_provenance(v) for k, v in value.items() if k not in ("source", "reason")}
                if isinstance(value, list):
                    return [without_provenance(v) for v in value]
                return value
            self.assertEqual(without_provenance(adapted), without_provenance(before))
            self.assertEqual(record, before)
            self.assertEqual(observations, old_observations)
            self.assertTrue(experiment.validate_cost_record(adapted, fixture.policy))
        finally:
            fixture.doCleanups()

    def test_unknown_fcn_provenance_is_not_silently_relabelled(self):
        record = {"timing": {"source": "unknown_FCN_procedure", "value": 1.25}}
        with self.assertRaisesRegex(ValueError, "desconocida"):
            experiment.family_cost_provenance(record, "TCN")
        self.assertEqual(record["timing"]["source"], "unknown_FCN_procedure")


class PersistedEvidenceReviewTests(unittest.TestCase):
    def cost_fixture(self):
        from test_fcn_costs import FCNCostTests
        fixture = FCNCostTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        return fixture

    @staticmethod
    def context():
        return {"method_id": "BiLSTM", "backend": "pytorch", "device_type": "cpu",
                "uses_g1": False, "uses_g2": False, "uses_host_device_transfer": False,
                "parameter_count_policy": "COUNTED"}

    def test_failed_cost_observation_retains_failure_without_provenance_exception(self):
        fixture = self.cost_fixture()

        def broken(window):
            result = fixture.predict(window)
            if len(fixture.calls) == 13:
                raise RuntimeError("fixture failure after two measurements")
            return result

        record, observations = fixture.run_measurement(broken, execution_context=self.context())
        before, raw_observations = deepcopy(record), deepcopy(observations)
        adapted = experiment.family_cost_provenance(record, "BiLSTM")
        self.assertEqual(adapted["status"], "PARTIALLY_MEASURED")
        self.assertEqual(adapted["prediction_outcomes"]["counts"], {
            "PREDICTION_AVAILABLE": 2, "FAILURE": 1, "UNAVAILABLE": 0, "NOT_MEASURED": 97})
        self.assertEqual(adapted["prediction_outcomes"]["rows"][2]["reason"],
                         "RuntimeError during BiLSTM cost observation")
        self.assertEqual(record, before)
        self.assertEqual(observations, raw_observations)
        self.assertEqual(len(fixture.calls), 13)
        self.assertTrue(experiment.validate_cost_record(adapted, fixture.policy))

    def persisted_screening(self):
        fixture = self.cost_fixture()
        record, _ = fixture.run_measurement(execution_context=self.context())
        rows = [{**row, "target_class": index % 2} for index, row in enumerate(fixture.rows)]
        identity = fixture_identity()
        predictions, scores = [1] * len(rows), [1.0] * len(rows)
        metrics = training.evaluate(rows, predictions, scores, identity, "BiLSTM")
        output = {"reports": fixture.root / "reports", "models": fixture.root / "models"}
        for path in output.values():
            path.mkdir()
        for name in experiment._FIT_FILES:
            experiment._artifact_path(output, name).write_bytes(b"fixture artifact only")
        write_json(output["reports"] / "selected_predictions.json", {
            "ids": [row["window_id"] for row in rows], "predictions": predictions,
            "scores": scores, "metrics": metrics}, replace=True)
        write_json(output["reports"] / "reload_predictions.json", {
            "ids": [row["window_id"] for row in rows], "predictions": predictions,
            "scores": scores, "classes_exact": True,
            "tolerance": {"atol": experiment.RELOAD_ATOL, "rtol": experiment.RELOAD_RTOL}}, replace=True)
        write_json(output["reports"] / "summary.json", {
            "metrics": metrics, "historical_comparison": "NOT_PERFORMED_BY_RUNNER"}, replace=True)
        write_json(output["reports"] / "costs.json",
                   experiment.family_cost_provenance(record, "BiLSTM"), replace=True)
        seal = {"kind": "screening", "family": "BiLSTM", "attempt_id": "fixture_screening"}
        payload = {"schema": experiment.PAYLOAD_SCHEMA, "kind": "screening",
                   "family": "BiLSTM", "attempt_id": "fixture_screening", "seal_sha256": "a" * 64}
        contract = {"evaluation_identity": identity, "cost_policy": fixture.policy}
        return fixture, output, seal, payload, contract, rows

    @staticmethod
    def bind_artifacts(output, payload):
        return {**payload, "artifacts": {
            name: sha256_file(experiment._artifact_path(output, name))
            for name in experiment._FIT_FILES}}

    def test_persisted_screening_validates_without_loading_models_or_predicting(self):
        fixture, output, seal, payload, contract, rows = self.persisted_screening()
        with patch.object(experiment, "load_metadata", return_value=(contract, {"validation": rows})), \
                patch.object(experiment, "build_model", side_effect=AssertionError("no forward")):
            experiment.validate_result(fixture.root, output, seal, "a" * 64,
                                       self.bind_artifacts(output, payload))

    def test_reloaded_scores_cannot_broadcast_or_use_boolean_or_nested_values(self):
        fixture, output, seal, payload, contract, rows = self.persisted_screening()
        path = output["reports"] / "reload_predictions.json"
        original = experiment.read_json(path)
        for invalid in ([1.0], [True] * len(rows), [[1.0]] * len(rows)):
            write_json(path, {**original, "scores": invalid}, replace=True)
            with self.subTest(shape=str(type(invalid[0]))), \
                    patch.object(experiment, "load_metadata", return_value=(contract, {"validation": rows})), \
                    self.assertRaises(ValueError):
                experiment.validate_result(fixture.root, output, seal, "a" * 64,
                                           self.bind_artifacts(output, payload))

    def test_reload_keeps_existing_nonzero_score_tolerance(self):
        fixture, output, seal, payload, contract, rows = self.persisted_screening()
        path = output["reports"] / "reload_predictions.json"
        original = experiment.read_json(path)
        write_json(path, {**original, "scores": [1.0 - experiment.RELOAD_ATOL / 2] * len(rows)},
                   replace=True)
        with patch.object(experiment, "load_metadata", return_value=(contract, {"validation": rows})):
            experiment.validate_result(fixture.root, output, seal, "a" * 64,
                                       self.bind_artifacts(output, payload))


class SpawnRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        history, _ = fixture_history(self.root)
        self.ledger = AttemptLedger(self.root / "fixture_attempts.json", history)
        # Historia TMP consumida explícitamente para materializar un ledger.
        self.ledger.reserve("fixture_previous", prereg(family="FCN_1D", config="fixture_previous"))
        self.ledger.transition("fixture_previous", "FAILED", reason="fixture historical only")
        self.directory = self.root / "fixture_attempt"
        self.directory.mkdir()
        self.campaign = self.root / "fixture_campaign"
        self.limits = {"minimum_available_ram_bytes": 1,
                       "maximum_wall_seconds": 30, "maximum_process_rss_bytes": 10 * 1024**3}
        self.registration = prereg(family="BiLSTM", resources={"compute_backend": "cpu", "cpu_threads": 4,
                                  "maximum_wall_seconds": 30, "maximum_process_rss_bytes": 10 * 1024**3})

    def run_fixture(self, *, fail=False):
        return experiment.workflow.run_attempt(self.ledger, self.campaign, self.directory,
            "fixture_sequence_attempt", self.registration, fake_worker, (fail,), fake_validator,
            limits=self.limits, expected_ledger_sha=sha256_file(self.ledger.path))

    def test_real_spawn_cpu_json_fixture_and_recovery_never_reruns_worker(self):
        result = self.run_fixture()
        self.assertEqual(result["state"], "COMPLETED")
        original = sha256_file(self.ledger.path)
        with patch.object(experiment.workflow.multiprocessing, "get_context", side_effect=AssertionError("no respawn")):
            recovered = experiment.workflow.reconcile(self.ledger, self.directory,
                "fixture_sequence_attempt", fake_validator)
        self.assertEqual(recovered, result)
        self.assertEqual(sha256_file(self.ledger.path), original)
        self.assertEqual(len([e for e in self.ledger.read()["events"]
                             if e["attempt_id"] == "fixture_sequence_attempt" and e["state"] == "RESERVED"]), 1)

    def test_spawn_failure_consumes_reservation_and_retains_failure_without_retry(self):
        result = self.run_fixture(fail=True)
        self.assertEqual(result["state"], "FAILED")
        before = sha256_file(self.ledger.path)
        recovered = experiment.workflow.reconcile(self.ledger, self.directory,
            "fixture_sequence_attempt", fake_validator)
        self.assertEqual(recovered, result)
        self.assertEqual(sha256_file(self.ledger.path), before)

    def test_recovery_tampered_artifact_does_not_train_or_relabel_completed(self):
        self.assertEqual(self.run_fixture()["state"], "COMPLETED")
        (self.directory / "fixture_payload.json").write_text('{"fixture":false}')
        with patch.object(experiment.workflow.multiprocessing, "get_context", side_effect=AssertionError("no respawn")):
            with self.assertRaisesRegex(ValueError, "INVALID_RECOVERY"):
                experiment.workflow.reconcile(self.ledger, self.directory,
                    "fixture_sequence_attempt", fake_validator)
        event = experiment.workflow.attempt_state(self.ledger, "fixture_sequence_attempt")
        self.assertEqual(event["state"], "COMPLETED")
        self.assertTrue(list(self.directory.glob("recovery_invalid_*.json")))

    def test_resource_rejection_prevents_new_reservation(self):
        before = sha256_file(self.ledger.path)
        with patch.object(experiment.workflow, "resource_preflight", side_effect=RuntimeError("FIXTURE_RAM_GATE")):
            with self.assertRaisesRegex(RuntimeError, "RAM_GATE"):
                self.run_fixture()
        self.assertEqual(sha256_file(self.ledger.path), before)
        self.assertFalse((self.directory / "worker_started.json").exists())


class GlobalCampaignReviewTests(unittest.TestCase):
    """R2: exclusión cooperativa entre campañas distintas, solo ficheros TMP."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        with patch.object(experiment, "ignored", return_value=None):
            self.scopes = experiment.scopes(self.root, proposed_config("BiLSTM"), "smoke")
        self.common_gate = (self.root / experiment.LEDGER).parent
        self.counter = self.root / "fixture_callbacks.txt"

    def callback(self):
        previous = int(self.counter.read_text()) if self.counter.exists() else 0
        self.counter.write_text(str(previous + 1))

    def test_global_gate_is_canonical_ledger_parent_not_issue_directory(self):
        self.assertEqual(self.scopes["campaign"], self.common_gate)
        self.assertNotEqual(self.scopes["campaign"], self.root / experiment.CAMPAIGN)

    def test_distinct_local_campaign_directories_do_not_exclude_each_other(self):
        # Control que reproduce el defecto: dos locks locales quedan retenidos
        # simultáneamente. No representan runners futuros ya implementados.
        first = self.root / "fixture_issue136_artifacts"
        second = self.root / "fixture_other_family_artifacts"
        with experiment.workflow.campaign_lock(first):
            with experiment.workflow.campaign_lock(second):
                self.callback()
                self.callback()
        self.assertEqual(self.counter.read_text(), "2")

    def test_shared_gate_blocks_other_callback_then_allows_after_release(self):
        with experiment.workflow.campaign_lock(self.scopes["campaign"]):
            self.callback()
            with self.assertRaises(BlockingIOError):
                # Un segundo llamador cooperante propone otro directorio de
                # resultados, pero debe usar el mismo gate canónico.
                with experiment.workflow.campaign_lock(self.common_gate):
                    self.callback()
            self.assertEqual(self.counter.read_text(), "1")
        with experiment.workflow.campaign_lock(self.common_gate):
            self.callback()
        self.assertEqual(self.counter.read_text(), "2")
        self.assertFalse((self.root / experiment.LEDGER).exists())

    def test_other_reserved_or_started_attempt_blocks_without_reservation(self):
        for state in ("RESERVED", "STARTED"):
            for attempt in ("fixture_tst", "fixture_andreotti"):
                with self.subTest(state=state, attempt=attempt):
                    events = [
                        {"attempt_id": "fixture_completed_family", "state": "STARTED"},
                        {"attempt_id": "fixture_completed_family", "state": "COMPLETED"},
                        {"attempt_id": attempt, "state": state},
                    ]
                    source = deepcopy(events)
                    ledger = SimpleNamespace(read=lambda: {"events": deepcopy(events)})
                    with self.assertRaisesRegex(RuntimeError, "BLOCKED_OTHER_ACTIVE_ATTEMPT"):
                        experiment.ensure_no_active_attempts(ledger, "fixture_bilstm")
                    self.assertEqual(events, source)

    def test_own_active_draft_and_terminal_latest_states_are_not_foreign_active(self):
        cases = (
            [],
            [{"attempt_id": "fixture_bilstm", "state": "STARTED"}],
            [{"attempt_id": "fixture_draft", "state": "DRAFT"}],
            [{"attempt_id": "fixture_other", "state": "RESERVED"},
             {"attempt_id": "fixture_other", "state": "STARTED"},
             {"attempt_id": "fixture_other", "state": "COMPLETED"}],
            [{"attempt_id": "fixture_other", "state": "RESERVED"},
             {"attempt_id": "fixture_other", "state": "FAILED"}],
        )
        for events in cases:
            with self.subTest(events=events):
                source = deepcopy(events)
                ledger = SimpleNamespace(read=lambda: {"events": deepcopy(events)})
                experiment.ensure_no_active_attempts(ledger, "fixture_bilstm")
                self.assertEqual(events, source)
        self.assertFalse((self.root / experiment.LEDGER).exists())


class DeterminismContractHotfixTests(unittest.TestCase):
    """Contrato #120 con política observada fabricada; ninguna consulta CUDA."""

    @staticmethod
    def observed():
        return {"seed": 42, "threads": 4, "interop_threads": 1,
                "deterministic_algorithms": True, "cudnn_benchmark": False,
                "cudnn_deterministic": True, "tf32": False,
                "precision": "float32", "amp": False, "cuda": True,
                "cublas_workspace_config": ":4096:8"}

    @staticmethod
    def environment(determinism):
        return {"hardware_id": "hotfix_fixture_not_real_hardware",
                "cpu_model": "hotfix_fixture_cpu", "logical_cpus": 4,
                "ram_bytes": 16 * 1024**3, "gpu_model": "HOTFIX_FIXTURE_GPU",
                "gpu_count": 1, "cuda_available": True,
                "cuda_runtime_version": "fixture_runtime", "cuda_driver_version": "fixture_driver",
                "python_version": "fixture_python", "libraries": {"fixture_library": "1"},
                "threads": 4, "training_batch_size": 16, "seed": 42,
                "determinism": deepcopy(determinism)}

    @staticmethod
    def context():
        return {"method_id": "BiLSTM", "backend": "pytorch", "device_type": "cuda",
                "uses_g1": False, "uses_g2": False, "uses_host_device_transfer": True,
                "parameter_count_policy": "COUNTED"}

    @staticmethod
    def rows_and_policy():
        import cost_protocol as costs
        rows = [{"window_id": "hotfix_fabricated_" + str(i), "split": "validation",
                 "group_id": "hotfix_fixture_group_" + str(i % 3)} for i in range(100)]
        return rows, costs.make_cost_policy(rows, "a" * 64)

    def test_exact_count_conversion_preserves_source_flags_and_other_policy_values(self):
        observed = self.observed()
        original = deepcopy(observed)
        converted = experiment.cost_determinism_metadata(observed)
        self.assertEqual(observed, original)
        self.assertIsNot(converted, observed)
        self.assertEqual(set(converted), set(original))
        for key, expected in (("seed", "42"), ("threads", "4"), ("interop_threads", "1")):
            self.assertEqual(converted[key], expected)
            self.assertIs(type(converted[key]), str)
            self.assertIs(type(observed[key]), int)
        for key in set(original) - {"seed", "threads", "interop_threads"}:
            self.assertEqual(converted[key], original[key])
            self.assertIs(type(converted[key]), type(original[key]))

    def test_missing_or_changed_counts_and_non_exact_integer_types_are_rejected(self):
        for key, expected in (("seed", 42), ("threads", 4), ("interop_threads", 1)):
            for wrong in (None, True, False, float(expected), str(expected), expected + 1, np.int64(expected)):
                observed = self.observed()
                observed[key] = wrong
                original = deepcopy(observed)
                with self.subTest(key=key, wrong=repr(wrong)), self.assertRaises(ValueError):
                    experiment.cost_determinism_metadata(observed)
                self.assertEqual(observed, original)
            observed = self.observed()
            del observed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                experiment.cost_determinism_metadata(observed)

    def test_invalid_policy_names_values_or_non_dictionary_input_are_rejected(self):
        for key, value in (("", True), ("   ", True), (42, True),
                           ("extra", None), ("extra", ""), ("extra", "   "),
                           ("extra", "NOT_MEASURED"), ("extra", "NOT_APPLICABLE"),
                           ("extra", 0), ("extra", 1), ("extra", 1.5),
                           ("extra", []), ("extra", {})):
            observed = self.observed()
            observed[key] = value
            original = deepcopy(observed)
            with self.subTest(key=key, value=repr(value)), self.assertRaises(ValueError):
                experiment.cost_determinism_metadata(observed)
            self.assertEqual(observed, original)
        for value in (None, [], "fixture", True):
            with self.subTest(input=repr(value)), self.assertRaises(ValueError):
                experiment.cost_determinism_metadata(value)

    def test_frozen_cost_validator_rejects_raw_counts_and_accepts_adapted_metadata(self):
        import cost_protocol as costs
        _rows, policy = self.rows_and_policy()
        observed = self.observed()
        with self.assertRaisesRegex(ValueError, "Determinismo"):
            costs.make_cost_record(policy, environment=self.environment(observed),
                                   execution_context=self.context())
        environment = self.environment(experiment.cost_determinism_metadata(observed))
        record = costs.make_cost_record(policy, environment=environment,
                                       execution_context=self.context())
        self.assertTrue(costs.validate_cost_record(record, policy))
        self.assertIs(type(record["environment"]["seed"]), int)
        self.assertIs(type(record["environment"]["threads"]), int)
        self.assertEqual(record["environment"]["seed"], 42)
        self.assertEqual(record["environment"]["threads"], 4)
        self.assertIs(record["environment"]["determinism"]["cuda"], True)

    def test_worker_adapts_real_policy_shape_before_cost_collection_with_all_hardware_mocked(self):
        import cost_protocol as costs
        observed = self.observed()
        original = deepcopy(observed)
        parent = self.environment({"fixture_parent_inventory": True})
        diagnostics = {"gpu_uuid": GPU_UUID, "gpu_free_total_bytes": [5 * 1024**3, 6 * 1024**3],
                       "ram_available_bytes": 6 * 1024**3}

        def collect(**kwargs):
            environment = self.environment(kwargs["determinism"])
            environment.update({key: kwargs[key] for key in ("seed", "threads", "training_batch_size")})
            return environment

        with ExitStack() as stack:
            parent_call = stack.enter_context(patch.object(experiment, "parent_environment", return_value=(parent, diagnostics)))
            determinism_call = stack.enter_context(patch.object(experiment, "configure_determinism", return_value=observed))
            stack.enter_context(patch.object(experiment.torch.cuda, "get_device_properties", return_value=SimpleNamespace(uuid=GPU_UUID)))
            stack.enter_context(patch.object(experiment.torch.cuda, "get_device_name", return_value="HOTFIX_FIXTURE_GPU"))
            stack.enter_context(patch.object(experiment.torch.cuda, "device_count", return_value=1))
            stack.enter_context(patch.object(experiment.torch.cuda, "mem_get_info", return_value=(5 * 1024**3, 6 * 1024**3)))
            stack.enter_context(patch.object(experiment.psutil, "virtual_memory", return_value=SimpleNamespace(available=6 * 1024**3)))
            stack.enter_context(patch.object(experiment, "_compute_users", return_value=[]))
            collector = stack.enter_context(patch.object(experiment, "collect_environment", side_effect=collect))
            environment, evidence = experiment._worker_environment(proposed_config("BiLSTM"))
        _rows, policy = self.rows_and_policy()
        # Antes del hotfix, este contrato falla igual que la campaña al recibir
        # los tres int anidados, aunque la frontera CUDA haya pasado.
        record = costs.make_cost_record(policy, environment=environment,
                                       execution_context=self.context())
        self.assertTrue(costs.validate_cost_record(record, policy))
        self.assertEqual(collector.call_args.kwargs["determinism"]["seed"], "42")
        self.assertIs(type(collector.call_args.kwargs["seed"]), int)
        self.assertIs(type(collector.call_args.kwargs["threads"]), int)
        self.assertEqual(observed, original)
        determinism_call.assert_called_once_with(seed=42, threads=4, cuda=True)
        parent_call.assert_called_once()
        self.assertFalse(evidence["torch_cuda_operation_verified"])

    def test_real_cost_collector_completes_ten_plus_hundred_fabricated_calls_without_models(self):
        import fcn_costs
        import cost_protocol as costs
        from test_fcn_costs import FakeClock
        rows, policy = self.rows_and_policy()
        observed = self.observed()
        environment = self.environment(experiment.cost_determinism_metadata(observed))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "fixture_placeholder.bin").write_bytes(b"fabricated bytes; not a trained model")
            predictor = Mock(return_value=(1, .8, {"preparation_wall_seconds": .2,
                                                   "transfer_wall_seconds": 0.,
                                                   "model_wall_seconds": .1}))
            synchronize = Mock()
            record, observations = fcn_costs.measure_inference_costs(
                policy=policy, validation_rows=rows, windows=[[float(i), float(i + 1)] for i in range(100)],
                predict_one=predictor, environment=environment, root=root,
                artifact_paths=[{"path": "fixture_placeholder.bin", "format": "fabricated", "role": "model"}],
                fit_wall_seconds=12., peak_rss_bytes=1234,
                peak_cuda_allocated_bytes=2345, peak_cuda_reserved_bytes=3456,
                parameter_counts={"total": 20, "trainable": 18}, clock=FakeClock(),
                synchronize=synchronize, execution_context=self.context())
        self.assertEqual(predictor.call_count, 110)
        self.assertEqual(len(observations["warmups"]), 10)
        self.assertEqual(len(observations["measurements"]), 100)
        self.assertEqual([row["window_id"] for row in observations["measurements"]], policy["selected_window_ids"])
        self.assertEqual(record["status"], "MEASURED")
        self.assertTrue(costs.validate_cost_record(record, policy))
        self.assertEqual(record["environment"]["determinism"]["interop_threads"], "1")
        self.assertIs(type(record["environment"]["seed"]), int)
        self.assertIs(type(record["environment"]["threads"]), int)
        self.assertGreater(synchronize.call_count, 0)


class CLIExitStatusHotfixTests(unittest.TestCase):
    """La ruta CLI recibe resultados simulados; nunca llama al runner real."""

    @staticmethod
    def arguments(action):
        return ["--family", "bilstm", "--kind", "screening", "--authorization",
                "fixture_unused_authorization.json", "--ledger-sha256", "a" * 64, action]

    def test_completed_and_failed_terminal_states_map_to_exit_status_without_changing_json(self):
        for action in ("--execute", "--recover"):
            for state in ("COMPLETED", "FAILED", "INTERRUPTED", "CENSORED", "BLOCKED"):
                payload = {"state": state, "reason": "fixture_preserved_reason", "attempt_id": "fixture_only"}
                original = deepcopy(payload)
                with self.subTest(action=action, state=state):
                    with patch.object(experiment, "execute", return_value=payload) as mocked:
                        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
                            status = experiment.main(self.arguments(action))
                    self.assertEqual(status, 0 if state == "COMPLETED" else 1)
                    self.assertEqual(json.loads(stdout.getvalue()), original)
                    self.assertEqual(payload, original)
                    mocked.assert_called_once()
                    self.assertEqual(mocked.call_args.kwargs["recover"], action == "--recover")

    def test_absent_unknown_or_nonterminal_state_is_not_success(self):
        for payload in ({}, {"state": "UNKNOWN"}, {"state": "STARTED"}):
            with self.subTest(payload=payload):
                with patch.object(experiment, "execute", return_value=payload):
                    with patch("sys.stdout", new_callable=io.StringIO) as stdout:
                        status = experiment.main(self.arguments("--execute"))
                self.assertEqual(status, 1)
                self.assertEqual(json.loads(stdout.getvalue()), payload)

    def test_default_and_explicit_describe_remain_zero_without_execution(self):
        payload = {"state": "ENGINEERING_ONLY_PENDING_ATTEMPT_SPECIFIC_GO", "authorization_created": False}
        for extra in ([], ["--describe"]):
            with self.subTest(arguments=extra):
                with patch.object(experiment, "describe", return_value=payload) as description:
                    with patch.object(experiment, "execute", side_effect=AssertionError("execution forbidden")) as execution:
                        with patch("sys.stdout", new_callable=io.StringIO) as stdout:
                            status = experiment.main(["--family", "bilstm"] + extra)
                self.assertEqual(status, 0)
                self.assertEqual(json.loads(stdout.getvalue()), payload)
                description.assert_called_once()
                execution.assert_not_called()

    def test_incomplete_campaign_arguments_preserve_argparse_exit_two(self):
        for action in ("--execute", "--recover"):
            with self.subTest(action=action):
                with patch.object(experiment, "execute", side_effect=AssertionError("execution forbidden")) as execution:
                    with patch.object(experiment, "describe", side_effect=AssertionError("description forbidden")) as description:
                        with patch("sys.stderr", new_callable=io.StringIO):
                            with self.assertRaises(SystemExit) as error:
                                experiment.main(["--family", "bilstm", action])
                self.assertEqual(error.exception.code, 2)
                execution.assert_not_called()
                description.assert_not_called()

    def test_execution_exception_is_not_converted_to_success(self):
        with patch.object(experiment, "execute", side_effect=ValueError("fixture_runtime_error")):
            with patch("sys.stdout", new_callable=io.StringIO) as stdout:
                with self.assertRaisesRegex(ValueError, "fixture_runtime_error"):
                    experiment.main(self.arguments("--execute"))
        self.assertEqual(stdout.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
