"""#126: barreras, persistencia y recuperación con fixtures CPU aislados.

Toda reserva de esta suite pertenece a TemporaryDirectory. No abre señales,
anotaciones, checkpoints ni el ledger científicos del repositorio. No ejecuta
la campaña CUDA ni consume ningún intento técnico real.
"""
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import tst_zerveas_smoke as smoke
from attempt_ledger import AttemptLedger
from test_attempt_ledger import fixture_history, prereg


class TemporaryCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="issue126_fixture_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)


class PersistenceTests(TemporaryCase):
    def test_strict_json_duplicate_nonfinite_and_utf8_rejected(self):
        path = self.root / "fixture.json"
        for content in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":Infinity}', b'\xff'):
            with self.subTest(content=content):
                path.write_bytes(content)
                with self.assertRaises((ValueError, UnicodeDecodeError)):
                    smoke.read_json(path)

    def test_json_write_is_atomic_create_only_and_explicit_replacement(self):
        path = self.root / "result.json"
        smoke.write_json(path, {"status": "fixture", "count": 1})
        before = path.read_bytes()
        with self.assertRaises(FileExistsError):
            smoke.write_json(path, {"count": 2})
        self.assertEqual(before, path.read_bytes())
        smoke.write_json(path, {"count": 3}, replace=True)
        self.assertEqual(smoke.read_json(path), {"count": 3})
        self.assertEqual(list(self.root.iterdir()), [path])

    def test_write_rejects_nonfinite_without_creating_file(self):
        path = self.root / "result.json"
        with self.assertRaises(ValueError):
            smoke.write_json(path, {"loss": float("nan")})
        self.assertFalse(path.exists())

    def test_interrupted_atomic_write_keeps_previous_complete_result(self):
        path = self.root / "result.json"
        smoke.write_json(path, {"checkpoint": "previous"})
        before = path.read_bytes()
        with patch.object(smoke.os, "replace", side_effect=OSError("fixture disk failure")):
            with self.assertRaises(OSError):
                smoke.write_json(path, {"checkpoint": "replacement"}, replace=True)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(list(self.root.iterdir()), [path])


class DeterminismTests(unittest.TestCase):
    def test_cpu_seed_is_repeatable_and_never_calls_cuda(self):
        previous = torch.random.get_rng_state()
        deterministic = torch.are_deterministic_algorithms_enabled()
        warn_only = torch.is_deterministic_algorithms_warn_only_enabled()
        numpy_state = np.random.get_state()
        python_state = random.getstate()
        precision = torch.get_float32_matmul_precision()
        threads = torch.get_num_threads()
        cudnn = (torch.backends.cudnn.deterministic, torch.backends.cudnn.benchmark,
                 torch.backends.cudnn.allow_tf32)
        matmul_tf32 = torch.backends.cuda.matmul.allow_tf32
        self.addCleanup(torch.random.set_rng_state, previous)
        self.addCleanup(np.random.set_state, numpy_state)
        self.addCleanup(random.setstate, python_state)
        self.addCleanup(torch.set_num_threads, threads)
        self.addCleanup(torch.set_float32_matmul_precision, precision)
        self.addCleanup(setattr, torch.backends.cuda.matmul, "allow_tf32", matmul_tf32)
        for name, value in zip(("deterministic", "benchmark", "allow_tf32"), cudnn):
            self.addCleanup(setattr, torch.backends.cudnn, name, value)
        self.addCleanup(torch.use_deterministic_algorithms, deterministic, warn_only=warn_only)
        with ExitStack() as stack:
            for name in ("manual_seed", "manual_seed_all", "is_available", "init", "_lazy_init"):
                stack.enter_context(patch.object(torch.cuda, name, side_effect=AssertionError("CUDA in CPU fixture")))
            smoke.configure_determinism(cuda=False)
            first = torch.rand(7)
            first_numpy = np.random.random(7)
            smoke.configure_determinism(cuda=False)
            second = torch.rand(7)
            second_numpy = np.random.random(7)
        self.assertTrue(torch.equal(first, second))
        self.assertTrue(np.array_equal(first_numpy, second_numpy))

    def test_math_only_disables_all_other_sdpa_backends_and_mha_fastpath(self):
        before = self.flags()
        with smoke.math_only():
            self.assertEqual(self.flags(), (True, False, False, False, False))
        self.assertEqual(self.flags(), before)

    def test_math_only_restores_flags_after_exception(self):
        before = self.flags()
        with self.assertRaisesRegex(RuntimeError, "fixture"):
            with smoke.math_only():
                raise RuntimeError("fixture interruption")
        self.assertEqual(self.flags(), before)

    @staticmethod
    def flags():
        return (torch.backends.cuda.math_sdp_enabled(),
                torch.backends.cuda.flash_sdp_enabled(),
                torch.backends.cuda.mem_efficient_sdp_enabled(),
                torch.backends.cuda.cudnn_sdp_enabled(),
                torch.backends.mha.get_fastpath_enabled())


class InputAndIdentityTests(TemporaryCase):
    def test_fabricated_input_is_cpu_only_deterministic_and_has_no_metadata_in_x(self):
        with patch.object(torch.cuda, "_lazy_init", side_effect=AssertionError("CUDA not permitted")):
            first, target = smoke.read_smoke_input()
            second, second_target = smoke.read_smoke_input()
        self.assertEqual(first.shape, (1, 3600, 1))
        self.assertEqual(first.dtype, torch.float32)
        self.assertEqual(first.device.type, "cpu")
        self.assertTrue(torch.isfinite(first).all())
        self.assertTrue(torch.equal(first, second))
        self.assertTrue(torch.equal(first.flatten(), (torch.arange(3600) % 31 - 15) / 16))
        self.assertTrue(torch.equal(target, second_target))
        self.assertEqual(target.shape, (1,))
        self.assertEqual(target.dtype, torch.long)
        self.assertIs(smoke.FIXTURE["clinical_signal"], False)
        self.assertEqual(smoke.FIXTURE["physical_unit"], "not_physically_calibrated")

    def test_real_sources_and_every_partition_are_rejected_before_io(self):
        calls = [("train", None), ("validation", None), ("test", None),
                 ("ADC", None), ("fabricated", "train"), ("fabricated", "validation"),
                 ("fabricated", "test"), ("../test.npy", None)]
        with ExitStack() as stack:
            spies = [stack.enter_context(patch.object(Path, name, side_effect=AssertionError("pre-read denial")))
                     for name in ("open", "read_bytes", "read_text")]
            spies.append(stack.enter_context(patch.object(np, "load", side_effect=AssertionError("no arrays"))))
            for source, split in calls:
                with self.subTest(source=source, split=split), self.assertRaises(PermissionError):
                    smoke.read_smoke_input(source=source, split=split)
            for spy in spies:
                spy.assert_not_called()

    def test_external_profile_rejects_adc_wrong_lead_rate_and_missing_origin(self):
        accepted = deepcopy(smoke.SIGNAL_IDENTITY)
        self.assertEqual(smoke.validate_signal_identity(accepted), accepted)
        changes = [{"unit": "ADC_count"}, {"channel": "A0"}, {"fs_hz": 200},
                   {"length": 3599}, {"dataset_id": "own_capture"}, {"dataset_version": "unknown"}]
        with patch.object(Path, "open", side_effect=AssertionError("descriptor must fail before reader")) as opened:
            for changed in changes:
                with self.subTest(changed=changed), self.assertRaises(PermissionError):
                    smoke.validate_signal_identity({**accepted, **changed})
            with self.assertRaises(PermissionError):
                smoke.validate_signal_identity({})
            opened.assert_not_called()

    def test_config_requires_self_hash_and_exact_approved_topology(self):
        repository = Path(__file__).resolve().parents[2]
        source = repository / smoke.CONFIG
        config = smoke.read_json(source)
        target = self.root / smoke.CONFIG
        smoke.write_json(target, config)
        with patch.object(torch.cuda, "is_available", side_effect=AssertionError("config does not probe CUDA")):
            self.assertEqual(smoke.load_config(self.root), config)
        config["batch"] = 2
        smoke.write_json(target, config, replace=True)
        with self.assertRaises(ValueError):
            smoke.load_config(self.root)
        config["config_hash"] = smoke.digest_json({k: v for k, v in config.items() if k != "config_hash"})
        smoke.write_json(target, config, replace=True)
        with self.assertRaises(ValueError):
            smoke.load_config(self.root)

    def test_sealed_implementation_hashes_reject_any_source_change(self):
        for number, name in enumerate(smoke.IMPLEMENTATION):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"fixture source {number}\n")
        sealed = {"implementation": smoke.implementation(self.root)}
        smoke.check_implementation(self.root, sealed)
        for name in smoke.IMPLEMENTATION:
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b"altered\n")
            with self.subTest(name=name), self.assertRaises(ValueError):
                smoke.check_implementation(self.root, sealed)
            path.write_bytes(original)
        smoke.check_implementation(self.root, sealed)


class LedgerCase(TemporaryCase):
    """Historia completa inventada y cero escrituras fuera del directorio temporal."""
    def setUp(self):
        super().setUp()
        history, sources = fixture_history(self.root)
        self.path = self.root / "ml/reports/rhythm_v1/sprint09/attempts.json"
        self.ledger = AttemptLedger(self.path, history)
        self.contract = {"historical_ledger_sources": sources,
                         "future_ledger_path": self.path.relative_to(self.root).as_posix()}
        for attempt_id, registration in (
            ("fixture_fcn_smoke", prereg("technical_smoke", "FCN_1D", smoke_kind="initial")),
            ("fixture_fcn_fit", prereg("screening", "FCN_1D")),
            ("fixture_qrs", prereg("qrs_configuration", "XQRS", seed=None)),
        ):
            self.ledger.reserve(attempt_id, registration)
            self.ledger.transition(attempt_id, "STARTED")
            self.ledger.transition(attempt_id, "COMPLETED", result={"fixture_only": True})
        self.attempt_id = "issue126_tst_smoke_01"
        self.directory = self.root / "fixture_smoke"
        self.directory.mkdir()
        self.config = smoke.read_json(Path(__file__).resolve().parents[2] / smoke.CONFIG)
        self.implementation = {name: "a" * 64 for name in smoke.IMPLEMENTATION}

    def reserve_tst(self, *, started=True):
        libraries = {"torch": "fixture", "numpy": "fixture", "psutil": "fixture"}
        self.ledger.reserve(self.attempt_id, prereg(
            "technical_smoke", "TST_Zerveas", "tst_zerveas_supervised_v1", smoke_kind="initial",
            configuration_sha256=self.config["config_hash"], fixture=deepcopy(smoke.FIXTURE),
            recipe_ref=smoke.PREPARATION_REF, population_sha256=smoke.digest_json(smoke.FIXTURE),
            representation="raw_sequence_3600x1", parameters=self.config["architecture"],
            code_sha256=smoke.digest_json(self.implementation),
            protocol_ref="rhythm_evaluation_preregistration_v1/1.0.0/" + self.config["contract_sha256"],
            environment={"python_version": "3.12.3", "platform": "fabricated CPU test metadata",
                         "libraries": libraries, "dependencies_sha256": smoke.digest_json(libraries)}))
        if started:
            self.ledger.transition(self.attempt_id, "STARTED")

    def state(self):
        return [event["state"] for event in self.ledger.read()["events"]
                if event["attempt_id"] == self.attempt_id][-1]

    def result(self, **changes):
        """Telemetría inventada. El checkpoint se mockea solo en pruebas de transición."""
        from tst_zerveas_model import TSTZerveas
        seal = self.directory / "preregistration.json"
        entry = [event["preregistration"] for event in self.ledger.read()["events"]
                 if event["attempt_id"] == self.attempt_id and event["state"] == "RESERVED"][0]
        smoke.write_json(seal, {"scope": "FABRICATED_SUPERVISOR_TEST", "config": self.config,
                               "entry": entry, "implementation": self.implementation,
                               "resources_observed": {"gpu": "fixture GPU"}})
        checkpoint = self.directory / "checkpoint.pt"
        checkpoint.write_bytes(b"fixture bytes, not a PyTorch model")
        saved_rng = torch.random.get_rng_state()
        try:
            topology = TSTZerveas().topology()
        finally:
            torch.random.set_rng_state(saved_rng)
        policy = {"math": True, "flash": False, "mem_efficient": False, "cudnn": False, "mha_fastpath": False}
        occupancy = {"method": "host_fuser_nvidia0_ctl_uvm", "other_nvidia_pids": [],
                     "returncode": 1, "checked_utc": "2026-10-16T00:00:00+00:00"}
        gib, mib = 1024**3, 1024**2
        result = {
            "attempt_id": self.attempt_id, "status": "SMOKE_PASS",
            "preregistration_sha256": hashlib.sha256(seal.read_bytes()).hexdigest(),
            "effective_minibatches": 1,
            "technical_only": True, "configuration_sha256": self.config["config_hash"],
            "science_fit": "NOT_PERFORMED", "train_minibatch": "NOT_EXECUTED_NOT_REQUESTED",
            "input": {"shape": [1, 3600, 1], "dtype": "torch.float32", "fixture": deepcopy(smoke.FIXTURE)},
            "target": {"shape": [1], "dtype": "torch.int64", "values": [0],
                       "source": "fabricated_technical_loss_only"},
            "logits_shape": [1, 2], "logits_dtype": "torch.float32", "topology": topology,
            "sdpa_effective": policy, "environment": deepcopy(entry["environment"]),
            "resources_initial": {"sdpa_effective": deepcopy(policy),
                "determinism_effective": {"algorithms": True, "warn_only": False,
                    "cublas_workspace_config": ":4096:8", "cudnn_deterministic": True,
                    "cudnn_benchmark": False, "matmul_tf32": False, "cudnn_tf32": False,
                    "matmul_precision": "highest", "autocast_cuda": False, "threads": 4},
                "gpu": "fixture GPU", "cuda_runtime": "fixture runtime", "capability": [8, 6],
                "driver": "fixture driver", "nvml_output": "fixture output", "nvml_returncode": 0,
                "occupancy": deepcopy(occupancy), "free_total_bytes": [5 * gib, 6 * gib],
                "ram_total_bytes": 16 * gib, "ram_available_bytes": 8 * gib, "preflight_seconds": 0.02},
            "occupancy_final": deepcopy(occupancy), "rss_initial_bytes": 100 * mib,
            "rss_peak_bytes": 200 * mib,
            "rss_method": "Linux getrusage RUSAGE_SELF high_water, includes process initialization",
            "cuda_memory": {"allocated_bytes": 100 * mib, "reserved_bytes": 200 * mib,
                            "max_allocated_bytes": 300 * mib, "max_reserved_bytes": 400 * mib,
                            "free_total_final_bytes": [5 * gib, 6 * gib]},
            "timings_seconds": {name: 0.01 for name in (
                "construction", "transfer", "forward", "loss", "backward", "optimizer_step",
                "save", "fixed_eval", "reload_construction", "reload", "reload_fixed_eval")},
            "wall_seconds": 1.0, "started_utc": "2026-10-16T00:00:00+00:00",
            "finished_utc": "2026-10-16T00:00:01+00:00", "technical_loss_not_predictive_metric": 0.7,
            "reload_max_abs_diff": 0.0, "reload_tolerance": 1e-6,
            "checks": {key: True for key in (
                "logits_finite", "loss_finite", "gradients_finite", "parameters_finite",
                "buffers_finite", "optimizer_finite", "backward", "optimizer_step",
                "reload_states_equal", "reload_classes_equal", "reload_max_abs_diff_ok")},
            "checkpoint": {"path": "checkpoint.pt", "bytes": checkpoint.stat().st_size,
                           "sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest()},
        }
        result.update(changes)
        smoke.write_json(self.directory / "result.json", result)
        return result

    def assert_only_one_tst_reservation(self):
        reservations = [event for event in self.ledger.read()["events"]
                        if event["state"] == "RESERVED"
                        and event["preregistration"]["family"] == "TST_Zerveas"]
        self.assertEqual(len(reservations), 1)
        self.assertEqual(self.ledger.budget()["prefreeze_scientific"]["used"], 4)
        self.assertEqual(self.ledger.budget()["categories"]["technical_smoke"]["used"], 2)


class LedgerGateTests(LedgerCase):
    def test_existing_ledger_read_and_initial_budget_keep_every_byte(self):
        before = self.path.read_bytes()
        loaded = smoke.ledger_for(self.root, self.contract)
        smoke.assert_budget(loaded)
        self.assertEqual(before, self.path.read_bytes())

    def test_missing_ledger_cannot_reset_historical_consumption(self):
        self.path.unlink()
        with self.assertRaises(FileNotFoundError):
            smoke.ledger_for(self.root, self.contract)
        self.assertFalse(self.path.exists())

    def test_initial_gate_rejects_previous_tst_even_when_failed(self):
        self.reserve_tst()
        self.ledger.transition(self.attempt_id, "FAILED", reason="fixture OOM")
        with self.assertRaises(ValueError):
            smoke.assert_budget(self.ledger)
        self.assert_only_one_tst_reservation()

    def test_initial_gate_rejects_unfinished_other_attempt(self):
        self.ledger.reserve("fixture_pending", prereg("screening", "SVM_RBF"))
        with self.assertRaises(ValueError):
            smoke.assert_budget(self.ledger)


class SealTests(TemporaryCase):
    def test_mutated_seal_cannot_turn_smoke_into_fit_or_another_attempt(self):
        config = smoke.read_json(Path(__file__).resolve().parents[2] / smoke.CONFIG)
        contract = {"config_hash": "a" * 64}
        implementations = {name: "b" * 64 for name in smoke.IMPLEMENTATION}
        entry = prereg("technical_smoke", "TST_Zerveas", "tst_zerveas_supervised_v1", smoke_kind="initial")
        entry.update(representation="raw_sequence_3600x1",
                     protocol_ref="rhythm_evaluation_preregistration_v1/1.0.0/" + contract["config_hash"],
                     recipe_ref=smoke.PREPARATION_REF, configuration_sha256=config["config_hash"],
                     population_sha256=smoke.digest_json(smoke.FIXTURE),
                     code_sha256=smoke.digest_json(implementations),
                     parameters=config["architecture"], fixture=deepcopy(smoke.FIXTURE),
                     resources={"compute_backend": "cuda", "cpu_threads": 4, "maximum_wall_seconds": 900,
                                "maximum_process_rss_bytes": 10 * 1024**3, "gpu_device": "fixture GPU"})
        sealed = {"implementation": implementations, "config": config, "entry": entry,
                  "contract_sha256": contract["config_hash"], "resources_observed": {"gpu": "fixture GPU"},
                  "requirements_sha256": "c" * 64}
        with ExitStack() as stack:
            stack.enter_context(patch.object(smoke, "check_implementation"))
            stack.enter_context(patch.object(smoke, "load_config", return_value=config))
            stack.enter_context(patch.object(smoke, "load_evaluation_contract", return_value=contract))
            stack.enter_context(patch.object(smoke, "sha", return_value="c" * 64))
            reservation = stack.enter_context(patch.object(AttemptLedger, "reserve",
                                                          side_effect=AssertionError("seal cannot reserve")))
            self.assertEqual(smoke.validate_seal(self.root, sealed), (config, contract))
            mutations = {"category": "screening", "family": "FCN_1D", "smoke_kind": "retry", "seed": 43,
                         "configuration_id": "new_topology", "configuration_sha256": "f" * 64,
                         "population_sha256": "d" * 64, "code_sha256": "e" * 64}
            for field, value in mutations.items():
                altered = deepcopy(sealed)
                altered["entry"][field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    smoke.validate_seal(self.root, altered)
            altered = deepcopy(sealed)
            altered["entry"]["resources"]["maximum_wall_seconds"] = 901
            with self.assertRaises(ValueError):
                smoke.validate_seal(self.root, altered)
            reservation.assert_not_called()


class RecoveryTests(LedgerCase):
    def test_active_worker_prevents_reconciliation_or_new_attempt(self):
        import psutil
        self.reserve_tst()
        self.result()
        marker = self.directory / "worker_started.json"
        smoke.write_json(marker, {"pid": os.getpid(), "create_time": psutil.Process().create_time()})
        before = self.path.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "activo"):
            smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.state(), "STARTED")
        self.assert_only_one_tst_reservation()

    def test_completed_result_recovery_is_idempotent_and_does_not_reserve(self):
        self.reserve_tst()
        self.result()
        with patch.object(smoke, "validate_checkpoint", return_value={"fixture_only": True}):
            smoke.reconcile(self.ledger, self.attempt_id, self.directory)
            self.assertEqual(self.state(), "COMPLETED")
            before = self.path.read_bytes()
            smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.path.read_bytes(), before)
        self.assert_only_one_tst_reservation()

    def test_reserved_without_execution_recovers_as_interrupted(self):
        self.reserve_tst(started=False)
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "INTERRUPTED")
        self.assert_only_one_tst_reservation()

    def test_started_without_persisted_result_recovers_as_interrupted(self):
        self.reserve_tst()
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "INTERRUPTED")
        self.assert_only_one_tst_reservation()

    def test_reserved_cannot_fabricate_started_from_success_file(self):
        self.reserve_tst(started=False)
        self.result()
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertNotEqual(self.state(), "COMPLETED")
        states = [event["state"] for event in self.ledger.read()["events"]
                  if event["attempt_id"] == self.attempt_id]
        self.assertNotIn("STARTED", states)
        self.assert_only_one_tst_reservation()

    def test_recorded_nonfinite_failure_remains_consumed(self):
        self.reserve_tst()
        self.result(status="NONFINITE", reason="fixture nonfinite gradients")
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")
        self.assert_only_one_tst_reservation()

    def test_tampered_checkpoint_never_passes(self):
        self.reserve_tst()
        self.result()
        (self.directory / "checkpoint.pt").write_bytes(b"changed fixture bytes")
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")

    def test_stale_attempt_identity_cannot_close_current_smoke(self):
        self.reserve_tst()
        self.result(attempt_id="another_fixture_attempt")
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")

    def test_preregistration_changed_after_result_never_passes(self):
        self.reserve_tst()
        self.result()
        (self.directory / "preregistration.json").write_text('{"changed":true}\n')
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")

    def test_nonfinite_json_cannot_be_completed(self):
        self.reserve_tst()
        self.result()
        (self.directory / "result.json").write_text('{"status":"SMOKE_PASS","loss":NaN}')
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")

    def test_failed_reload_check_prevents_success(self):
        self.reserve_tst()
        result = self.result()
        result["checks"]["reload_states_equal"] = False
        smoke.write_json(self.directory / "result.json", result, replace=True)
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")

    def test_extra_minibatch_is_not_silently_accepted(self):
        self.reserve_tst()
        self.result(effective_minibatches=2)
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")


class HardeningMalformedResultTests(LedgerCase):
    """H1: JSON válido no equivale a objeto de evidencia válido."""
    def assert_failed_with_preserved_evidence(self, value):
        self.reserve_tst()
        path = self.directory / "result.json"
        smoke.write_json(path, value)
        before = path.read_bytes()
        expected_hash = hashlib.sha256(before).hexdigest()
        with patch.object(AttemptLedger, "reserve", side_effect=AssertionError("recovery cannot reserve")):
            smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")
        self.assertEqual(path.read_bytes(), before)
        event = self.ledger.read()["events"][-1]
        self.assertTrue(event["reason"].strip())
        self.assertEqual(event["result"]["result_sha256"], expected_hash)
        self.assert_only_one_tst_reservation()

    def test_h1_list_root_closes_failed_with_hash_and_reason(self):
        self.assert_failed_with_preserved_evidence([])

    def test_h1_null_root_closes_failed_with_hash_and_reason(self):
        self.assert_failed_with_preserved_evidence(None)

    def test_h1_number_root_closes_failed_with_hash_and_reason(self):
        self.assert_failed_with_preserved_evidence(123)

    def test_h1_string_root_closes_failed_with_hash_and_reason(self):
        self.assert_failed_with_preserved_evidence("example")

    def test_h1_nested_checks_list_is_controlled_failure(self):
        self.assert_failed_with_preserved_evidence({
            "attempt_id": self.attempt_id, "status": "SMOKE_PASS", "checks": [],
            "preregistration_sha256": "a" * 64, "effective_minibatches": 1})

    def test_h1_invalid_worker_marker_blocks_recovery_without_guessing_process_state(self):
        self.reserve_tst()
        smoke.write_json(self.directory / "worker_started.json", [])
        before = self.path.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "Worker indeterminado"):
            smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "STARTED")
        self.assertEqual(self.path.read_bytes(), before)
        self.assert_only_one_tst_reservation()

    def test_h1_completed_event_with_non_object_result_fails_validation_without_rewriting_history(self):
        self.reserve_tst()
        self.result()
        self.ledger.transition(self.attempt_id, "COMPLETED", result=[])
        before = self.path.read_bytes()
        with patch.object(smoke, "validate_checkpoint", return_value={"fixture_only": True}):
            with self.assertRaises(ValueError):
                smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.path.read_bytes(), before)
        self.assert_only_one_tst_reservation()

    def test_h1_verify_non_object_result_fails_closed_without_mutating_ledger(self):
        self.directory = self.root / smoke.REPORTS
        self.directory.mkdir(parents=True)
        smoke.write_json(self.directory / "ledger_before.json", self.ledger.read())
        self.reserve_tst()
        path = self.directory / "result.json"
        smoke.write_json(path, [])
        self.ledger.transition(self.attempt_id, "FAILED", reason="fabricated malformed result",
                               result={"result_sha256": smoke.sha(path)})
        entry = [event["preregistration"] for event in self.ledger.read()["events"]
                 if event["attempt_id"] == self.attempt_id and event["state"] == "RESERVED"][0]
        smoke.write_json(self.directory / "preregistration.json", {
            "entry": entry, "ledger_before_sha256": smoke.sha(self.directory / "ledger_before.json")})
        before = self.path.read_bytes()
        with patch.object(smoke, "validate_seal", return_value=({}, self.contract)), \
                patch.object(smoke, "ledger_for", return_value=self.ledger):
            with self.assertRaises(ValueError):
                smoke.verify(self.root)
        self.assertEqual(self.path.read_bytes(), before)

    def test_h2_boolean_flags_and_arbitrary_text_do_not_prove_smoke(self):
        self.reserve_tst()
        value = self.result()
        for name in ("cuda_memory", "timings_seconds", "rss_peak_bytes", "topology"):
            value.pop(name, None)
        smoke.write_json(self.directory / "result.json", value, replace=True)
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")
        self.assert_only_one_tst_reservation()


class AdministrativeExecutionTests(LedgerCase):
    """H3: execute se invoca solo con probe, worker y supervisor simulados."""
    def execute_fixture(self):
        self.directory = self.root / smoke.REPORTS
        self.directory.mkdir(parents=True)
        entry = prereg("technical_smoke", "TST_Zerveas", "tst_zerveas_supervised_v1", smoke_kind="initial")
        observed = {"environment": entry["environment"], "details": {"gpu": "fixture GPU"}}
        sealed = {"entry": entry, "ledger_before_sha256": smoke.sha(self.path),
                  "resources_observed": {"gpu": "fixture GPU"}}
        smoke.write_json(self.directory / "preregistration.json", sealed)
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(smoke, "validate_seal", return_value=({}, self.contract)))
        stack.enter_context(patch.object(smoke, "ledger_for", return_value=self.ledger))
        probe = stack.enter_context(patch.object(smoke.subprocess, "run", return_value=SimpleNamespace(
            returncode=0, stdout=json.dumps(observed), stderr="")))
        child = stack.enter_context(patch.object(smoke.subprocess, "Popen", return_value=SimpleNamespace(pid=-1)))
        def close_fixture_attempt(process, ledger, attempt_id, directory):
            ledger.transition(attempt_id, "FAILED", reason="fabricated administrative worker, no execution")
            return "FAILED"
        stack.enter_context(patch.object(smoke, "supervise", side_effect=close_fixture_attempt))
        return entry, observed, probe, child

    def test_h3_second_administrative_call_reaches_unique_reservation(self):
        self.execute_fixture()
        with patch.object(self.ledger, "reserve", side_effect=OSError("fixture before reservation")) as blocked:
            with self.assertRaisesRegex(OSError, "before reservation"):
                smoke.execute(self.root)
            self.assertEqual(blocked.call_count, 1)
        self.assertNotIn(self.attempt_id, smoke.states(self.ledger))
        previous = {path.name: path.read_bytes() for path in self.directory.glob("resource_recheck*.json")}
        self.assertTrue(previous)
        smoke.execute(self.root)
        self.assert_only_one_tst_reservation()
        self.assertEqual(self.state(), "FAILED")
        for name, payload in previous.items():
            self.assertEqual((self.directory / name).read_bytes(), payload)
        self.assertGreater(len(list(self.directory.glob("resource_recheck*.json"))), len(previous))

    def test_h3_reserved_started_and_terminal_all_prevent_another_probe(self):
        _entry, _observed, probe, child = self.execute_fixture()
        self.reserve_tst(started=False)
        for state in ("RESERVED", "STARTED", "FAILED"):
            if state != "RESERVED":
                self.ledger.transition(self.attempt_id, state, reason="fixture terminal" if state == "FAILED" else None)
            with self.subTest(state=state), self.assertRaises(ValueError):
                smoke.execute(self.root)
        probe.assert_not_called()
        child.assert_not_called()
        self.assert_only_one_tst_reservation()

    def test_h3_legacy_recheck_is_preserved_and_indexed_by_hash(self):
        _entry, observed, _probe, _child = self.execute_fixture()
        legacy = self.directory / "resource_recheck.json"
        smoke.write_json(legacy, observed)
        previous = legacy.read_bytes()
        smoke.execute(self.root)
        self.assertEqual(legacy.read_bytes(), previous)
        records = list(self.directory.glob("resource_recheck_*.json"))
        self.assertEqual(len(records), 1)
        record = smoke.read_json(records[0])
        self.assertEqual(record["sequence"], 1)
        self.assertEqual(record["observed"], observed)
        self.assertEqual(record["previous"][legacy.name], hashlib.sha256(previous).hexdigest())
        self.assert_only_one_tst_reservation()

    def test_h3_existing_worker_marker_blocks_probe_without_reserving(self):
        _entry, _observed, probe, child = self.execute_fixture()
        smoke.write_json(self.directory / "worker_started.json", {"fixture": "old worker"})
        with self.assertRaises(FileExistsError):
            smoke.execute(self.root)
        probe.assert_not_called()
        child.assert_not_called()
        self.assertNotIn(self.attempt_id, smoke.states(self.ledger))


class PassEvidenceTests(LedgerCase):
    def test_h2_complete_fabricated_telemetry_reaches_only_checkpoint_validator(self):
        self.reserve_tst()
        value = self.result()
        with patch.object(smoke, "validate_checkpoint", return_value={"fixture_only": True}) as checkpoint:
            self.assertTrue(smoke.validate_pass_evidence(value, self.directory, self.attempt_id))
        checkpoint.assert_called_once_with(self.directory / "checkpoint.pt", self.config["config_hash"])

    def test_h2_absent_or_contradictory_telemetry_never_passes(self):
        self.reserve_tst()
        original = self.result()
        changes = [
            (("cuda_memory",), None), (("timings_seconds",), {}), (("rss_peak_bytes",), "NOT_MEASURED"),
            (("topology",), {}), (("timings_seconds", "forward"), -0.1),
            (("timings_seconds", "backward"), float("nan")), (("wall_seconds",), 0.001),
            (("rss_peak_bytes",), original["rss_initial_bytes"] - 1),
            (("cuda_memory", "max_allocated_bytes"), 20 * 1024**3),
            (("cuda_memory", "reserved_bytes"), 1),
            (("cuda_memory", "free_total_final_bytes"), [7 * 1024**3, 6 * 1024**3]),
            (("resources_initial", "ram_available_bytes"), 1),
            (("resources_initial", "determinism_effective", "warn_only"), True),
            (("sdpa_effective", "flash"), True), (("input", "shape"), [1, 3599, 1]),
            (("input", "dtype"), "torch.float64"), (("target", "values"), [1]),
            (("technical_only",), False), (("effective_minibatches",), True),
            (("reload_max_abs_diff",), 1e-5), (("reload_tolerance",), 1.0),
            (("checkpoint", "sha256"), "0" * 64), (("configuration_sha256",), "f" * 64),
            (("topology", "parameters", "total"), 758273), (("checks", "optimizer_step"), False),
        ]
        with patch.object(smoke, "validate_checkpoint", return_value={"fixture_only": True}):
            for fields, value in changes:
                altered = deepcopy(original)
                container = altered
                for field in fields[:-1]:
                    container = container[field]
                container[fields[-1]] = value
                with self.subTest(fields=fields, value=value), self.assertRaises(ValueError):
                    smoke.validate_pass_evidence(altered, self.directory, self.attempt_id)
            altered = deepcopy(original)
            altered["resources_initial"].update(ram_total_bytes=4 * 1024**3,
                                                ram_available_bytes=4 * 1024**3)
            altered.update(rss_initial_bytes=1024**3, rss_peak_bytes=9 * 1024**3)
            with self.subTest(physical_rss="RSS exceeds machine RAM"), self.assertRaises(ValueError):
                smoke.validate_pass_evidence(altered, self.directory, self.attempt_id)

    def test_h2_arbitrary_checkpoint_text_fails_even_with_complete_telemetry(self):
        self.reserve_tst()
        value = self.result()
        self.assertFalse(smoke._pass_result(value, self.directory, self.attempt_id))
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.state(), "FAILED")
        self.assert_only_one_tst_reservation()


class CheckpointValidationTests(TemporaryCase):
    """Checkpoints sintéticos CPU completos, sin forward, backward ni optimizer.step."""
    def setUp(self):
        super().setUp()
        from tst_zerveas_model import TSTZerveas
        state = torch.random.get_rng_state()
        try:
            model = TSTZerveas()
        finally:
            torch.random.set_rng_state(state)
        self.model_state = model.state_dict()
        for name, tensor in self.model_state.items():
            if name.endswith("num_batches_tracked"):
                tensor.fill_(1)
        optimizer = torch.optim.AdamW(model.parameters(), lr=.001, betas=(.9, .999), eps=1e-8,
                                      weight_decay=0, foreach=False, fused=False).state_dict()
        for identifier, parameter in zip(optimizer["param_groups"][0]["params"], model.parameters()):
            optimizer["state"][identifier] = {"step": torch.tensor(1., dtype=torch.float32),
                "exp_avg": torch.zeros_like(parameter, device="cpu"),
                "exp_avg_sq": torch.zeros_like(parameter, device="cpu")}
        self.config_hash = "a" * 64
        self.payload = {"model": self.model_state, "optimizer": optimizer,
                        "configuration_sha256": self.config_hash, "technical_only": True}
        self.path = self.root / "fixture_checkpoint.pt"

    def test_h2_real_safe_cpu_checkpoint_load_does_not_forward_or_touch_cuda(self):
        from tst_zerveas_model import TSTZerveas
        torch.save(self.payload, self.path)
        original_load, before = torch.load, torch.random.get_rng_state()
        with patch.object(torch, "load", wraps=original_load) as load, \
                patch.object(TSTZerveas, "forward", side_effect=AssertionError("no model execution")), \
                patch.object(torch.cuda, "_lazy_init", side_effect=AssertionError("no CUDA")):
            value = smoke.validate_checkpoint(self.path, self.config_hash)
        self.assertEqual(value["checkpoint_validation"], "PASS")
        load.assert_called_once_with(self.path, weights_only=True, map_location="cpu")
        self.assertTrue(torch.equal(torch.random.get_rng_state(), before))

    def test_h2_text_and_non_allowlisted_pickle_fail_safe_cpu_load(self):
        self.path.write_bytes(b"arbitrary text cannot demonstrate a smoke")
        with self.assertRaises(ValueError):
            smoke.validate_checkpoint(self.path, self.config_hash)
        altered = deepcopy(self.payload)
        altered["untrusted_object"] = SimpleNamespace(not_tensor=True)
        torch.save(altered, self.path)
        with self.assertRaises(ValueError):
            smoke.validate_checkpoint(self.path, self.config_hash)

    def test_h2_checkpoint_tensor_state_and_identity_defects_rejected(self):
        modifications = [
            lambda value: value.update(configuration_sha256="b" * 64),
            lambda value: value.update(technical_only=False),
            lambda value: value["model"].pop("projection.weight"),
            lambda value: value["model"].update({"projection.weight": torch.zeros(64, 2)}),
            lambda value: value["model"]["projection.weight"].fill_(float("nan")),
            lambda value: value["model"]["encoder.0.norm_attention.running_var"].fill_(-1),
            lambda value: value["model"]["encoder.0.norm_attention.num_batches_tracked"].fill_(0),
            lambda value: value["optimizer"].update(state={}),
            lambda value: value["optimizer"]["state"][0]["step"].fill_(2),
            lambda value: value["optimizer"]["state"][0]["exp_avg_sq"].fill_(-1),
            lambda value: value["optimizer"]["param_groups"][0].update(lr=2.),
        ]
        for index, modify in enumerate(modifications):
            changed = deepcopy(self.payload)
            modify(changed)
            torch.save(changed, self.path)
            with self.subTest(defect=index), self.assertRaises(ValueError):
                smoke.validate_checkpoint(self.path, self.config_hash)


class SupervisorTests(LedgerCase):
    def child(self, command):
        process = subprocess.Popen([sys.executable, "-B", "-c", command],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        def cleanup():
            if process.poll() is None:
                process.kill()
            process.wait(timeout=5)
        self.addCleanup(cleanup)
        return process

    def supervise(self, process, **limits):
        return smoke.supervise(process, self.ledger, self.attempt_id, self.directory,
                               poll_seconds=0.01, **limits)

    def test_supervisor_accepts_valid_persisted_success_after_zero_exit(self):
        self.reserve_tst()
        self.result()
        process = self.child("pass")
        process.wait(timeout=5)
        with patch.object(smoke, "validate_checkpoint", return_value={"fixture_only": True}):
            self.supervise(process)
        self.assertEqual(self.state(), "COMPLETED")
        self.assert_only_one_tst_reservation()

    def test_h1_supervisor_non_object_result_closes_failed_without_new_reservation(self):
        self.reserve_tst()
        path = self.directory / "result.json"
        smoke.write_json(path, [])
        previous = path.read_bytes()
        process = SimpleNamespace(poll=lambda: 7, returncode=7)
        self.supervise(process)
        self.assertEqual(self.state(), "FAILED")
        self.assertEqual(path.read_bytes(), previous)
        event = self.ledger.read()["events"][-1]
        self.assertTrue(event["reason"])
        self.assertEqual(event["result"]["result_sha256"], hashlib.sha256(previous).hexdigest())
        self.assert_only_one_tst_reservation()

    def test_nonzero_exit_cannot_be_overridden_by_success_json(self):
        self.reserve_tst()
        self.result()
        process = self.child("raise SystemExit(7)")
        process.wait(timeout=5)
        self.supervise(process)
        self.assertIn(self.state(), {"FAILED", "INTERRUPTED"})
        self.assert_only_one_tst_reservation()

    def test_timeout_stops_child_and_preserves_consumed_attempt(self):
        self.reserve_tst()
        process = self.child("import time; time.sleep(30)")
        self.supervise(process, maximum_wall_seconds=0.03)
        self.assertIsNotNone(process.poll())
        self.assertIn(self.state(), {"CENSORED", "FAILED", "INTERRUPTED"})
        events = self.ledger.read()["events"]
        self.assertIn("timeout", json.dumps(events[-1]).lower())
        self.assert_only_one_tst_reservation()

    def test_rss_guard_stops_child_and_persists_reason(self):
        self.reserve_tst()
        process = self.child("import time; time.sleep(30)")
        self.supervise(process, maximum_rss_bytes=1)
        self.assertIsNotNone(process.poll())
        self.assertIn(self.state(), {"CENSORED", "FAILED", "INTERRUPTED"})
        self.assertIn("rss", json.dumps(self.ledger.read()["events"][-1]).lower())
        self.assert_only_one_tst_reservation()

    def test_timeout_with_malformed_partial_result_still_closes_consumed_attempt(self):
        self.reserve_tst()
        (self.directory / "result.json").write_text('{"status":')
        process = self.child("import time; time.sleep(30)")
        self.supervise(process, maximum_wall_seconds=0.03)
        self.assertIsNotNone(process.poll())
        self.assertIn(self.state(), {"CENSORED", "FAILED", "INTERRUPTED"})
        self.assert_only_one_tst_reservation()

    def test_operator_interruption_stops_child_and_is_recoverable_without_retry(self):
        self.reserve_tst()
        process = self.child("import time; time.sleep(30)")
        original_sleep, interrupted = smoke.time.sleep, False
        def interrupt_once(seconds):
            nonlocal interrupted
            if not interrupted:
                interrupted = True
                raise KeyboardInterrupt
            return original_sleep(seconds)
        with patch.object(smoke.time, "sleep", side_effect=interrupt_once):
            try:
                self.supervise(process)
            except KeyboardInterrupt:
                pass
        self.assertIsNotNone(process.poll())
        self.assertEqual(self.state(), "INTERRUPTED")
        before = self.path.read_bytes()
        smoke.reconcile(self.ledger, self.attempt_id, self.directory)
        self.assertEqual(self.path.read_bytes(), before)
        self.assert_only_one_tst_reservation()


class WorkerBarrierTests(LedgerCase):
    def test_worker_without_reserved_started_attempt_stops_before_cuda(self):
        report = self.root / smoke.REPORTS
        report.mkdir(parents=True)
        smoke.write_json(report / "preregistration.json", {"entry": {"fixture": True}})
        with ExitStack() as stack:
            stack.enter_context(patch.object(smoke, "validate_seal", return_value=({"fixture": True}, self.contract)))
            stack.enter_context(patch.object(smoke, "ledger_for", return_value=self.ledger))
            probe = stack.enter_context(patch.object(smoke, "runtime_environment",
                                                    side_effect=AssertionError("no CUDA preflight")))
            reservation = stack.enter_context(patch.object(AttemptLedger, "reserve",
                                                          side_effect=AssertionError("no reserve from worker")))
            with self.assertRaises(PermissionError):
                smoke.worker(self.root)
            probe.assert_not_called()
            reservation.assert_not_called()

    def test_worker_start_marker_prevents_second_execution_before_cuda(self):
        self.reserve_tst()
        entry = [event["preregistration"] for event in self.ledger.read()["events"]
                 if event["attempt_id"] == self.attempt_id and event["state"] == "RESERVED"][0]
        report = self.root / smoke.REPORTS
        report.mkdir(parents=True)
        smoke.write_json(report / "preregistration.json", {"entry": entry})
        marker = report / "worker_started.json"
        smoke.write_json(marker, {"fixture": "previous execution cannot be replaced"})
        before = marker.read_bytes()
        with ExitStack() as stack:
            stack.enter_context(patch.object(smoke, "validate_seal", return_value=({}, self.contract)))
            stack.enter_context(patch.object(smoke, "ledger_for", return_value=self.ledger))
            stack.enter_context(patch.dict(os.environ, {"ISSUE126_SUPERVISOR_PID": str(os.getppid())}))
            stack.enter_context(patch("ctypes.CDLL", return_value=SimpleNamespace(prctl=lambda *args: 0)))
            probe = stack.enter_context(patch.object(smoke, "runtime_environment",
                                                    side_effect=AssertionError("no repeat CUDA preflight")))
            with self.assertRaises(FileExistsError):
                smoke.worker(self.root)
            probe.assert_not_called()
        self.assertEqual(marker.read_bytes(), before)
        self.assert_only_one_tst_reservation()


class ImportSafetyTests(unittest.TestCase):
    def run_guarded(self, *, help_requested):
        source = Path(__file__).resolve().parents[1] / "src/rhythm"
        script = """
import importlib, os, runpy, sys
from unittest.mock import patch
import torch
def guard(event, args):
    if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
        name = os.fsdecode(args[0]).replace('\\\\', '/')
        if any(part in name for part in ('/ml/data/', '/ml/models/', '/ml/reports/')):
            raise AssertionError('protected data opened: ' + name)
sys.addaudithook(guard)
def forbidden(*args, **kwargs):
    raise AssertionError('CUDA must not be called on import/help')
for name in ('is_available', 'init', '_lazy_init', 'manual_seed_all', 'manual_seed',
             'mem_get_info', 'current_device', 'get_device_properties'):
    setattr(torch.cuda, name, forbidden)
sys.path.insert(0, sys.argv[1])
if sys.argv[2] == 'help':
    sys.argv = ['tst_zerveas_smoke.py', '--help']
    runpy.run_module('tst_zerveas_smoke', run_name='__main__')
else:
    importlib.import_module('tst_zerveas_smoke')
    print('IMPORT_SAFE')
"""
        return subprocess.run(
            [sys.executable, "-B", "-c", script, str(source), "help" if help_requested else "import"],
            text=True, capture_output=True, timeout=45,
            env={**os.environ, "CUDA_VISIBLE_DEVICES": "", "PYTHONDONTWRITEBYTECODE": "1"})

    def test_import_has_no_cuda_or_protected_data_access(self):
        result = self.run_guarded(help_requested=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("IMPORT_SAFE", result.stdout)

    def test_help_has_no_cuda_or_protected_data_access(self):
        result = self.run_guarded(help_requested=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("usage:", result.stdout.lower())


if __name__ == "__main__":
    unittest.main()
