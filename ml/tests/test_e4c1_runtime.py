"""Independent E4-C1 runner fixtures: no real ECG or trained checkpoints.

Temporary checkpoint files contain freshly initialized random C1 parameters.
They test strict checkpoint loading/accounting boundaries, not model efficacy.
"""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm import e4c1_runtime as runtime
from rhythm.e4c1_pilot import file_sha256
from rhythm.own_model import OwnRhythmNet
from rhythm.own_temporal_v3 import validate_window, prepare_window


def synthetic_job(native=True, shifted=False, length=10, route="original"):
    frequency, origin = (360, 0) if native else (1000, 100000)
    end = origin + (25 if shifted else 20) * frequency
    source = "mitbih_original/1.0.0/108" if native else "fixture-only-adc"
    start = end - length * frequency
    job = {"job_id": f"fixture:{native}:{shifted}:{length}:{route}",
           "instant_id": f"fixture:{native}:{shifted}", "job_kind": "parity",
           "route": route, "source_kind": "mitbih" if native else "adc",
           "record_id": "108" if native else "fixture-no-person",
           "group_id": "mitdb_subject_108" if native else "fixture-group",
           "split": "validation" if native else "device_unlabelled",
           "channel": 0, "channel_name": "MLII" if native else "A0",
           "unit": "mV" if native else "ADC_count", "ticks_per_second": frequency,
           "grid_origin_tick": origin, "source_ref": source,
           "signal_epoch_id": source + "/epoch/0", "clock_id": source + "/clock/source-index",
           "source_sha256": {"dat": "a" * 64} if native else {"csv": "b" * 64},
           "raw_sha256": "a" * 64 if native else "b" * 64,
           "start_tick": start, "end_tick": end,
           "source_range_start_tick": origin, "source_range_end_tick": origin + 60 * frequency,
           "length_seconds": length,
           # Deliberate target fields: predictor_input must strip these.
           "reference": {"label": "AFIB"}, "annotations": [{"label": "N"}]}
    ticks = np.arange(start, end) if native else np.arange(start + 2, end, 5)
    values = (np.sin(ticks * .017) + .2 * np.cos(ticks * .031)) if native else (
        500 + 40 * np.sin(ticks * .005) + 3 * np.cos(ticks * .017))
    indices = ticks if native else np.arange(1000, 1000 + len(ticks))
    antecedent = None if native else {
        "source_ref": source, "signal_epoch_id": job["signal_epoch_id"],
        "clock_id": job["clock_id"], "channel_ref": "A0",
        "tick": int(ticks[0] - 5), "index": int(indices[0] - 1), "value": 501}
    return job, {"values": values.tolist(), "time_ticks": ticks.tolist(),
                 "source_indices": indices.tolist(), "left_context": antecedent}


class RuntimeEnvelopeTests(unittest.TestCase):
    def test_original_envelopes_accept_native_adc_and_aligned_shifted_grids(self):
        for native in (True, False):
            for shifted in (False, True):
                with self.subTest(native=native, shifted=shifted):
                    job, raw = synthetic_job(native, shifted)
                    clean = runtime.predictor_input(job)
                    envelope = runtime.original_envelope(clean, raw)
                    validate_window(envelope)
                    self.assertNotIn("annotations", envelope)
                    self.assertNotIn("expected", envelope)
                    self.assertEqual(envelope["start_tick"], job["start_tick"])
                    self.assertEqual(envelope["end_tick"], envelope["decision_time"])
                    self.assertEqual(envelope["samples"]["values"], raw["values"])
                    self.assertEqual(envelope["window_policy"]["stride_ticks"],
                                     (5 if shifted else 10) * job["ticks_per_second"])

    def test_prepare_job_original_and_experimental_ten_seconds_are_exact(self):
        for native in (True, False):
            for shifted in (False, True):
                with self.subTest(native=native, shifted=shifted):
                    job, raw = synthetic_job(native, shifted)
                    before = deepcopy((job, raw))
                    original = runtime.prepare_job(job, raw)
                    experimental = runtime.prepare_job({**job, "route": "experimental"}, raw)
                    self.assertEqual(original.tensor.tobytes(), experimental.tensor.tobytes())
                    self.assertEqual(original.tensor_sha256, experimental.tensor_sha256)
                    self.assertNotEqual(original.metadata["preparation_sha256"],
                                        experimental.metadata["preparation_sha256"])
                    self.assertEqual((job, raw), before)
                    self.assertEqual(original.tensor_sha256,
                        prepare_window(runtime.original_envelope(runtime.predictor_input(job), raw)).tensor_sha256)

    def test_experimental_job_prepares_true_short_supports_on_same_end(self):
        for native in (True, False):
            ends = []
            for length in (5, 7, 10):
                job, raw = synthetic_job(native, True, length, "experimental")
                result = runtime.prepare_job(job, raw)
                self.assertEqual(result.tensor.shape, (length * 360, 1))
                self.assertEqual(result.metadata["start_tick"], job["start_tick"])
                self.assertEqual(result.metadata["raw_sample_count"], len(raw["values"]))
                ends.append(result.metadata["end_tick"])
            self.assertEqual(len(set(ends)), 1)

    def test_original_route_rejects_short_context_and_unclosed_support(self):
        for native in (True, False):
            job, raw = synthetic_job(native, length=5)
            with self.assertRaisesRegex(ValueError, "original_route_only_10s"):
                runtime.prepare_job(job, raw)
            job, raw = synthetic_job(native)
            envelope = runtime.original_envelope(runtime.predictor_input(job), raw)
            envelope["decision_time"] -= 1
            with self.assertRaises(ValueError):
                prepare_window(envelope)


class RuntimeSealTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="e4c1-runtime-seal-fixture-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.directory = self.root / "private/e4c1-longitudes/fixture-pilot"
        self.directory.mkdir(parents=True)
        self.conditions = {"fixture": True, "device": "cpu", "threads": 4}
        files = {"code": "fixture/runtime.py", "protected": "fixture/historical.py",
                 "signal": "fixture/synthetic-signal.csv", "config": "fixture/protocol-config.json"}
        for kind, relative in files.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("artificial-" + kind)
        (self.directory / "preflight.json").write_text('{"all_pass":true,"trained_forwards":0}\n')
        self.protocol = {"preflight_sha256": file_sha256(self.directory / "preflight.json"),
            "conditions": self.conditions,
            "code_sha256": {files["code"]: file_sha256(self.root / files["code"])},
            "protected_sha256": {files["protected"]: file_sha256(self.root / files["protected"])},
            "files_sha256": {files[k]: file_sha256(self.root / files[k]) for k in ("signal", "config")}}
        (self.directory / "protocol.json").write_text(json.dumps(self.protocol))
        self.digest = file_sha256(self.directory / "protocol.json")
        (self.directory / "freeze-receipt.json").write_text(json.dumps({"protocol_sha256": self.digest}))

    def test_intact_seal_checks_exact_bytes_and_conditions(self):
        with patch.object(runtime, "conditions", return_value=self.conditions):
            protocol, digest = runtime.verify_seal(self.root, self.directory)
        self.assertEqual(protocol, self.protocol)
        self.assertEqual(digest, self.digest)

    def test_changed_experimental_protected_signal_or_config_bytes_stop(self):
        for section in ("code_sha256", "protected_sha256", "files_sha256"):
            for relative in self.protocol[section]:
                path = self.root / relative
                original = path.read_bytes()
                path.write_bytes(original + b"changed")
                with self.subTest(path=relative), patch.object(runtime, "conditions", return_value=self.conditions):
                    with self.assertRaisesRegex(ValueError, "e4c1_seal_changed"):
                        runtime.verify_seal(self.root, self.directory)
                path.write_bytes(original)

    def test_changed_protocol_preflight_or_hardware_stops(self):
        for name, message in (("protocol.json", "e4c1_protocol_changed"),
                              ("preflight.json", "e4c1_preflight_changed")):
            path = self.directory / name
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with patch.object(runtime, "conditions", return_value=self.conditions):
                with self.assertRaisesRegex(ValueError, message):
                    runtime.verify_seal(self.root, self.directory)
            path.write_bytes(original)
        with patch.object(runtime, "conditions", return_value={**self.conditions, "threads": 8}):
            with self.assertRaisesRegex(ValueError, "e4c1_conditions_changed"):
                runtime.verify_seal(self.root, self.directory)

    def test_freeze_requires_successful_zero_trained_forward_preflight_before_inventory(self):
        for index, preflight in enumerate((None, {"all_pass": False, "trained_forwards": 0},
                                          {"all_pass": True, "trained_forwards": 1})):
            directory = self.root / f"private/e4c1-longitudes/no-preflight-{index}"
            directory.mkdir()
            if preflight is not None:
                (directory / "preflight.json").write_text(json.dumps(preflight))
            with patch.object(runtime, "audit_sources") as inventory, patch.object(
                    runtime.subprocess, "check_output", side_effect=[runtime.BASE + "\n",
                        "experiment/contextos-multiescala-e4c\n"]):
                with self.assertRaises((FileNotFoundError, ValueError)):
                    runtime.freeze(self.root, directory)
                inventory.assert_not_called()
            self.assertFalse((directory / "protocol.json").exists())


class RuntimeRandomCheckpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_threads = torch.get_num_threads()
        cls.original_deterministic = torch.are_deterministic_algorithms_enabled()
        torch.set_num_threads(4)

    @classmethod
    def tearDownClass(cls):
        torch.set_num_threads(cls.original_threads)
        torch.use_deterministic_algorithms(cls.original_deterministic)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="e4c1-random-checkpoint-fixture-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.manifest = {"preparation": {"sha256": "a" * 64},
                         "checkpoint_origin": {"campaign_id": "ARTIFICIAL_ONLY_NO_TRAINING",
                             "config_sha256": "b" * 64, "implementation": {"fixture": "c" * 64}}}
        path = self.root / runtime.SELECTED
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(self.manifest))
        self.protocol = {"members": [], "conditions": {"rss_limit_bytes": 10**12}}
        for seed in (42, 43, 44):
            torch.manual_seed(seed + 9000)
            state = OwnRhythmNet("C1").state_dict()
            checkpoint = {"schema": "own_nafib_checkpoint/1.0.0", "configuration": "C1", "seed": seed,
                          "epoch": 0, "state_dict": state,
                          "preparation_sha256": self.manifest["preparation"]["sha256"],
                          **self.manifest["checkpoint_origin"]}
            path = self.root / f"fixture-only/random-c1-{seed}.pt"
            path.parent.mkdir(exist_ok=True)
            torch.save(checkpoint, path)
            self.protocol["members"].append({"configuration": "C1", "seed": seed, "epoch": 0,
                "checkpoint_path": str(path.relative_to(self.root)), "checkpoint_sha256": file_sha256(path)})

    def test_random_checkpoint_loads_strictly_and_both_routes_preserve_bn_and_input(self):
        members = runtime.FrozenMembers(self.root, self.protocol)
        before_files = {m["checkpoint_path"]: file_sha256(self.root / m["checkpoint_path"])
                        for m in self.protocol["members"]}
        job, raw = synthetic_job(True, True)
        prepared = runtime.prepare_job({**job, "route": "experimental"}, raw)
        before_tensor = prepared.tensor.copy()
        for index in range(3):
            original = members.predict("original", index, prepared)
            experimental = members.predict("experimental", index, prepared)
            self.assertEqual(original["logits"], experimental["logits"])
            self.assertEqual(original["scores"], experimental["scores"])
            self.assertTrue(experimental["state_and_batchnorm_unchanged"])
            for length in (5, 7):
                short_job, short_raw = synthetic_job(True, True, length, "experimental")
                result = members.predict("experimental", index, runtime.prepare_job(short_job, short_raw))
                self.assertEqual(len(result["scores"]), 2)
                self.assertTrue(result["state_and_batchnorm_unchanged"])
        self.assertTrue(np.array_equal(prepared.tensor, before_tensor))
        self.assertEqual(before_files, {m["checkpoint_path"]: file_sha256(self.root / m["checkpoint_path"])
                                      for m in self.protocol["members"]})

    def test_checkpoint_hash_metadata_and_missing_state_keys_fail_before_prediction(self):
        first = self.protocol["members"][0]
        path = self.root / first["checkpoint_path"]
        original = path.read_bytes()
        path.write_bytes(original + b"changed")
        with self.assertRaisesRegex(ValueError, "checkpoint_changed"):
            runtime.FrozenMembers(self.root, self.protocol)
        path.write_bytes(original)
        checkpoint = torch.load(path, weights_only=True)
        checkpoint["seed"] = 999
        torch.save(checkpoint, path)
        first["checkpoint_sha256"] = file_sha256(path)
        with self.assertRaisesRegex(ValueError, "checkpoint_metadata"):
            runtime.FrozenMembers(self.root, self.protocol)
        checkpoint["seed"] = 42
        del checkpoint["state_dict"]["classifier.bias"]
        torch.save(checkpoint, path)
        first["checkpoint_sha256"] = file_sha256(path)
        with self.assertRaises(RuntimeError):
            runtime.FrozenMembers(self.root, self.protocol)

    def test_changed_parameter_is_rejected_before_random_forward(self):
        members = runtime.FrozenMembers(self.root, self.protocol)
        with torch.no_grad():
            members.models["experimental"][0].classifier.bias[0] += 1
        job, raw = synthetic_job(True, route="experimental")
        model = members.models["experimental"][0]
        with patch.object(model, "forward", wraps=model.forward) as forward:
            with self.assertRaisesRegex(ValueError, "e4c1_model_state_changed"):
                members.predict("experimental", 0, runtime.prepare_job(job, raw))
            forward.assert_not_called()


class RuntimeParityGateTests(unittest.TestCase):
    def test_parity_requires_exact_tensor_class_and_predeclared_score_tolerance(self):
        row = {"instant_id": "artificial", "status": "COMPLETED", "tensor_sha256": "a" * 64,
               "predicted_class": "N", "members": [{"scores": [.7, .3], "logits": [1., .2]}] * 3}
        protocol = {"parity": {"scores_atol": 1e-7, "scores_rtol": 1e-6}}
        report = runtime.parity_pair(row, deepcopy(row), protocol)
        self.assertTrue(report["tensor_exact"] and report["scores_exact"] and report["logits_exact"])
        for key, value in (("tensor_sha256", "b" * 64), ("predicted_class", "AFIB"), ("status", "FAILED")):
            changed = {**row, key: value}
            with self.assertRaises(ValueError):
                runtime.parity_pair(row, changed, protocol)
        changed = deepcopy(row)
        changed["members"][0]["scores"] = [.6, .4]
        with self.assertRaisesRegex(runtime.ParityError, "e4c1_parity_failed") as raised:
            runtime.parity_pair(row, changed, protocol)
        self.assertFalse(raised.exception.parity_report["passed"])
        self.assertFalse(raised.exception.parity_report["scores_within_frozen_tolerance"])
        self.assertGreater(raised.exception.parity_report["max_member_score_abs_difference"], .09)


class RuntimeDurableResultTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="e4c1-runtime-durable-fixture-")
        self.addCleanup(self.temporary.cleanup)
        self.protocol_sha256 = "c" * 64
        self.ledger = runtime.PilotLedger(Path(self.temporary.name) / "fixture-ledger.sqlite3",
            self.protocol_sha256, ensemble_limit=3, member_limit=9)
        self.addCleanup(self.ledger.close)
        self.job, _ = synthetic_job(True, route="experimental")
        self.runtime_identity = {"preparation_sha256": "d" * 64}

    def failure_row(self):
        from rhythm.own_preparation import PreparationError
        return runtime.preparation_failure(self.ledger, self.job, self.runtime_identity,
                                           PreparationError("time_gap", "artificial only"))

    def test_preparation_failure_retains_support_and_ensemble_budget_without_members(self):
        result = self.failure_row()
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(result["start_tick"], self.job["start_tick"])
        self.assertEqual(result["end_tick"], self.job["end_tick"])
        self.assertIsNone(result["predicted_class"])
        self.assertIsNone(result["ensemble_score"])
        self.assertEqual(result["members"], [])
        summary = self.ledger.summary()
        self.assertEqual(summary["ensembles_reserved"], 1)
        self.assertEqual(summary["members_reserved"], 0)
        self.assertEqual(summary["ensemble_statuses"], {"FAILED": 1})
        with self.assertRaisesRegex(ValueError, "incomplete_attempt_requires_explicit_retry"):
            self.failure_row()
        self.assertEqual(self.ledger.summary(), summary)

    def test_cached_rows_must_match_manifest_and_durable_result(self):
        row = self.failure_row()
        result = runtime.validate_cached_rows([row], [self.job], self.ledger, self.protocol_sha256)
        self.assertEqual(result, {self.job["job_id"]: row})
        for mutation in ({"predicted_class": "N"}, {"protocol_sha256": "e" * 64},
                         {"start_tick": row["start_tick"] + 1}, {"job_id": "outside-manifest"}):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                runtime.validate_cached_rows([{**row, **mutation}], [self.job], self.ledger, self.protocol_sha256)
        with self.assertRaisesRegex(ValueError, "e4c1_duplicate_result"):
            runtime.validate_cached_rows([row, row], [self.job], self.ledger, self.protocol_sha256)

    def test_editable_jsonl_alone_or_unfinished_database_reservation_is_rejected(self):
        row = {**self.job, "protocol_sha256": self.protocol_sha256,
               "operation_id": 999, "status": "COMPLETED"}
        with self.assertRaisesRegex(ValueError, "e4c1_result_not_durable"):
            runtime.validate_cached_rows([row], [self.job], self.ledger, self.protocol_sha256)
        reservation = self.ledger.reserve({"protocol_sha256": self.protocol_sha256, "fixture": "interrupted"})
        row["operation_id"] = reservation["operation_id"]
        with self.assertRaisesRegex(ValueError, "e4c1_result_not_durable"):
            runtime.validate_cached_rows([row], [self.job], self.ledger, self.protocol_sha256)
        self.assertEqual(self.ledger.summary()["ensemble_statuses"], {"RESERVED": 1})


if __name__ == "__main__":
    unittest.main()
