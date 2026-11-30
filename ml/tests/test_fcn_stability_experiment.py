"""#139 runner contracts with fabricated metadata, files and predictors only.

Run exclusively through run_issue139_safe_tests.py. Integrated cases use short
CPU FCN fixtures, new temporary checkpoints and a temporary real ledger only.
No real scientific input, historical checkpoint, GPU probe or operative GO.
"""
import ast
from contextlib import ExitStack
from copy import deepcopy
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
import fcn_stability_experiment as experiment
import finalist_preregistration as policy
from cost_protocol import make_cost_policy
from evaluation_guards import digest_json, sha256_file
from fcn_costs import artifact_inventory, measure_inference_costs
from operational_evaluation import metrics_from_confusion
from test_finalist_preregistration import implementation, authorization


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, allow_nan=False), encoding="utf-8")


class FakeLedger:
    def __init__(self, path, events=()):
        self.path, self.events = path, list(events)

    def read(self):
        return {"events": deepcopy(self.events)}

    def reserve(self, attempt, preregistration):
        self.events.append({"attempt_id": attempt, "state": "RESERVED", "preregistration": preregistration})
        return self.events[-1]

    def transition(self, attempt, state, **kwargs):
        self.events.append({"attempt_id": attempt, "state": state, **kwargs})
        return self.events[-1]


class RunnerGates(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config, self.impl = policy.proposed_config(), implementation()
        self.attempt = self.config["attempt_ids"]["seed_repetitions"]["43"]
        self.entry = {"attempt_id": self.attempt, "kind": "seed", "seed": 43,
            "population_sha256": self.config["base_population_sha256"]}
        self.auth = authorization(self.config, self.impl, self.entry)
        self.relative = experiment.CAMPAIGN + "/authorizations/fabricated.json"

    def test_static_description_has_no_scientific_import_or_metadata_ledger_probe(self):
        tree = ast.parse(Path(experiment.__file__).read_text())
        imports = [name.name for node in tree.body if isinstance(node, ast.Import) for name in node.names]
        self.assertFalse(set(imports) & {"torch", "numpy", "fcn_experiment", "fcn_model"})
        with ExitStack() as stack:
            stack.enter_context(patch.object(policy, "load_config", return_value=self.config))
            stack.enter_context(patch.object(policy, "implementation_identity", return_value=self.impl))
            for function in ("load_metadata", "ledger_for", "parent_environment", "worker_environment", "read_authorization"):
                stack.enter_context(patch.object(experiment, function, side_effect=AssertionError("NO_SCIENCE")))
            result = experiment.describe(self.root)
        self.assertEqual(result["freeze"], "FREEZE_BLOCKED_PENDING_122_SCOPE_DECISION")
        self.assertEqual(result["candidate_scope"], "PROVISIONAL")
        self.assertEqual(result["ledger"], "NOT_READ_BY_DESCRIPTION")

    def test_invalid_cli_has_no_fallback_execute(self):
        with patch.object(experiment, "execute", side_effect=AssertionError("NO_EXECUTE")) as execute:
            for args in (("--execute",), ("--describe", "--attempt-id", self.attempt), ("--smoke",), ("--resume",)):
                with self.subTest(args=args), self.assertRaises(SystemExit):
                    experiment.main(args)
            execute.assert_not_called()

    def test_missing_go_stops_before_git_ledger_metadata_or_resources(self):
        with ExitStack() as stack:
            stack.enter_context(patch.object(policy, "load_config", return_value=self.config))
            stack.enter_context(patch.object(policy, "implementation_identity", return_value=self.impl))
            for function in ("commit_identity", "validate_live_ledger", "load_metadata", "ledger_for", "parent_environment"):
                stack.enter_context(patch.object(experiment, function, side_effect=AssertionError("GATE_ORDER")))
            with self.assertRaises(PermissionError):
                experiment.execute(self.root, "not_an_authorization.json", "c" * 64, self.attempt)

    def test_scope_technical_acceptance_or_revoked_go_cannot_reach_data(self):
        mutations = (("approved", False), ("decision", "PENDING_USER_GO"),
            ("scope_approval", {**self.auth["scope_approval"], "decision": "ACCEPT_ENGINEERING_ONLY"}),
            ("cost_window_ids_sha256", "f" * 64), ("ledger_sha256", "f" * 64))
        for key, value in mutations:
            auth = deepcopy(self.auth)
            auth[key] = value
            write(self.root / self.relative, auth)
            with self.subTest(field=key), patch.object(experiment, "ignored"), \
                    self.assertRaises((PermissionError, ValueError)):
                experiment.read_authorization(self.root, self.relative, self.config, self.impl,
                                               self.attempt, ledger_sha="c" * 64)

    def test_exact_in_memory_fixture_scope_binds_hash_and_ledger(self):
        write(self.root / self.relative, self.auth)
        with patch.object(experiment, "ignored"):
            auth, checksum = experiment.read_authorization(self.root, self.relative,
                self.config, self.impl, self.attempt, ledger_sha="c" * 64)
        self.assertEqual(auth, self.auth)
        self.assertEqual(checksum, sha256_file(self.root / self.relative))

    def test_strict_json_and_artifact_aliases(self):
        path = self.root / "fixture.json"
        for text in ('{"x":1,"x":2}', '{"x":NaN}'):
            path.write_text(text)
            with self.assertRaises(ValueError):
                experiment.read_json(path)
        output = {"reports": self.root, "models": self.root}
        for name in ("reports/../outside", "models/a/b", "other/a"):
            with self.subTest(name=name), self.assertRaises(PermissionError):
                experiment.artifact(output, name)

    def test_wrapper_prevents_consumed_id_and_second_reservation(self):
        ledger = FakeLedger(self.root / "ledger.json")
        once = experiment._UnreservedAttempt(ledger, self.attempt)
        once.reserve(self.attempt, {"fixture": True})
        once.transition(self.attempt, "STARTED")
        self.assertEqual([e["state"] for e in ledger.events], ["RESERVED", "STARTED"])
        with self.assertRaises(RuntimeError):
            once.reserve(self.attempt, {})
        with self.assertRaises(RuntimeError):
            experiment._UnreservedAttempt(ledger, self.attempt).read()
        with self.assertRaises(RuntimeError):
            once.transition("different_id", "COMPLETED")

    def test_no_active_global_attempt_not_just_this_family(self):
        for state in ("RESERVED", "STARTED"):
            ledger = FakeLedger(self.root / "ledger.json", [{"attempt_id": "issue137_other", "state": state}])
            with self.subTest(state=state), self.assertRaisesRegex(RuntimeError, "OTHER_ACTIVE"):
                experiment.no_active_attempts(ledger)
        experiment.no_active_attempts(FakeLedger(self.root / "ledger.json", [
            {"attempt_id": "issue138_other", "state": "STARTED"},
            {"attempt_id": "issue138_other", "state": "INTERRUPTED"}]))

    def test_global_mutex_destination_is_shared(self):
        with patch.object(experiment, "ignored"):
            paths = experiment.scopes(self.root, self.config, self.attempt)
        self.assertEqual(paths["campaign"], self.root / "ml/reports/rhythm_v1/sprint09")
        self.assertEqual(self.config["resources"]["maximum_wall_seconds"], 7200)
        self.assertEqual(self.config["resources"]["maximum_process_rss_bytes"], 10 * 1024**3)
        self.assertEqual(self.config["resources"]["cpu_threads"], 4)

    def test_control_budget_cannot_be_derived_from_incomplete_seeds(self):
        entry = {"kind": "subject"}
        with patch.object(experiment, "seed_evidence", side_effect=RuntimeError("MISSING_COMPLETE_SEED")):
            with self.assertRaisesRegex(RuntimeError, "MISSING_COMPLETE_SEED"):
                experiment._epoch_budget(self.root, self.config, self.impl, {}, entry, None)
        with patch.object(experiment, "seed_evidence", side_effect=AssertionError("SEED_READ_NOT_NEEDED")):
            self.assertIsNone(experiment._epoch_budget(self.root, self.config, self.impl, {}, self.entry, None))

    def test_fold_selection_preserves_original_partition_metadata(self):
        rows = {"train": [{"window_id": "a", "split": "train"}],
                "validation": [{"window_id": "b", "split": "validation"}]}
        arrays = {"train": np.zeros((1, 2, 1)), "validation": np.ones((1, 2, 1))}
        selected = experiment._select_arrays(arrays, rows, [rows["validation"][0], rows["train"][0]])
        self.assertEqual(selected[:, 0, 0].tolist(), [1., 0.])
        with self.assertRaises(PermissionError):
            experiment._select_arrays(arrays, rows, [{"window_id": "b", "split": "train"}])

    def test_composed_execute_passes_global_lock_limits_and_rechecks_before_one_reservation(self):
        import classical_g2_workflow as workflow
        entry = {**self.entry, "train_rows": [], "evaluation_rows": []}
        plan = {"sha256": "d" * 64, "base_population_sha256": entry["population_sha256"]}
        ledger = FakeLedger(self.root / "fabricated_ledger.json")
        outputs = {"reports": self.root / "reports", "models": self.root / "models",
                   "campaign": self.root / "shared_fixture_mutex"}
        prereg = {"fabricated": "no scientific reservation"}
        env, diagnostics = {"fixture": "never probes GPU"}, {"gpu_uuid": "FAKE_GPU"}
        calls = []
        def supervised(register, campaign, directory, attempt, registration, target, args, validator, **kwargs):
            self.assertEqual((campaign, directory, attempt), (outputs["campaign"], outputs["reports"], self.attempt))
            self.assertIs(target, experiment.worker)
            self.assertEqual(args[:3], (str(self.root), self.relative, self.attempt))
            self.assertEqual(kwargs["limits"], self.config["resources"])
            self.assertEqual(kwargs["expected_ledger_sha"], "c" * 64)
            kwargs["prerequisite"]()
            register.reserve(attempt, registration)  # In-memory FakeLedger only.
            register.transition(attempt, "STARTED")
            calls.append("mock_supervisor_only")
            return {"state": "ENGINEERING_FIXTURE_NO_WORKER_EXECUTED"}
        with ExitStack() as stack:
            for name, value in (("load_config", self.config), ("implementation_identity", self.impl),
                                ("build_plan", plan), ("entry_for", entry), ("build_preregistration", prereg)):
                stack.enter_context(patch.object(policy, name, return_value=value))
            stack.enter_context(patch.object(policy, "validate_authorization"))
            for name, value in (("read_authorization", (self.auth, "e" * 64)),
                    ("commit_identity", "1" * 40), ("load_metadata", ({"future_ledger_path": experiment.LEDGER}, {})),
                    ("ledger_for", ledger), ("scopes", outputs), ("parent_environment", (env, diagnostics))):
                stack.enter_context(patch.object(experiment, name, return_value=value))
            check = stack.enter_context(patch.object(experiment, "validate_live_ledger"))
            stack.enter_context(patch.object(experiment, "validate_cost_environment"))
            stack.enter_context(patch.object(workflow, "run_attempt", side_effect=supervised))
            result = experiment.execute(self.root, self.relative, "c" * 64, self.attempt)
            self.assertEqual(policy.build_preregistration.call_args.kwargs["scope_approval"], self.auth["scope_approval"])
        self.assertEqual(result["state"], "ENGINEERING_FIXTURE_NO_WORKER_EXECUTED")
        self.assertEqual(calls, ["mock_supervisor_only"])
        self.assertEqual(check.call_count, 2)
        self.assertEqual([event["state"] for event in ledger.events], ["RESERVED", "STARTED"])


class EvaluationIdentityTests(unittest.TestCase):
    """Byte-source provenance and population binding, using metadata only."""

    def setUp(self):
        base = "ml/data/processed/rhythm_v1/development_build_v1/"
        self.rows = [
            {"window_id": "fabricated_train_window", "target_class": 0,
             "group_id": "fabricated_train_group", "split": "train"},
            {"window_id": "fabricated_validation_window", "target_class": 1,
             "group_id": "fabricated_validation_group", "split": "validation"},
        ]
        self.contract = {
            "evaluation_identity": {"task_id": "FABRICATED_METADATA_ONLY", "split": "validation",
                "reference_sha256": "b" * 64},
            "development_index_refs": {
                "main_index.jsonl": {"path": base + "main_index.jsonl", "sha256": "a" * 64},
                "common_validation.jsonl": {
                    "path": base + "common_validation.jsonl", "sha256": "b" * 64},
            },
        }
        self.seed = {"attempt_id": "fabricated_seed", "kind": "seed",
            "evaluation_rows": deepcopy(self.rows[1:])}
        self.entry = {"attempt_id": "fabricated_subject", "kind": "subject",
            "held_afib_group": "fabricated_validation_group", "evaluation_rows": deepcopy(self.rows)}
        self.plan = {"schema": "rhythm_finalist_plan/1.0.0",
            "seed_repetitions": [deepcopy(self.seed)], "subject_controls": [deepcopy(self.entry)]}
        self.plan["sha256"] = digest_json(self.plan)

    def test_seed_preserves_original_validation_identity_without_aliasing(self):
        before = deepcopy(self.contract)
        actual = experiment.evaluation_identity(self.contract, self.plan, self.seed)
        self.assertEqual(actual, before["evaluation_identity"])
        actual["reference_sha256"] = "c" * 64
        self.assertEqual(self.contract, before)

    def test_control_identifies_main_index_both_sources_and_exact_mixed_subset(self):
        before = deepcopy(self.contract)
        actual = experiment.evaluation_identity(self.contract, self.plan, self.entry)
        self.assertEqual(actual["split"], "development_subject_control")
        self.assertEqual(actual["reference_source"], "main_index.jsonl")
        self.assertEqual(actual["reference_sha256"], "a" * 64)
        self.assertEqual(actual["reference_sources"], before["development_index_refs"])
        self.assertEqual(actual["plan_sha256"], self.plan["sha256"])
        self.assertEqual(actual["subject_fold_id"], self.entry["held_afib_group"])
        self.assertEqual(actual["population_ids_sha256"],
                         digest_json([row["window_id"] for row in self.rows]))
        self.assertEqual(actual["reference_rows_sha256"], digest_json([
            {key: row[key] for key in ("window_id", "target_class", "group_id")} for row in self.rows]))
        actual["reference_sources"]["main_index.jsonl"]["path"] = "changed"
        self.assertEqual(self.contract, before)

    def test_changed_plan_entry_ids_order_labels_groups_or_original_split_are_rejected(self):
        for field, value in (("window_id", "other"), ("target_class", 1),
                             ("group_id", "other"), ("split", "test")):
            changed = deepcopy(self.entry)
            changed["evaluation_rows"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                experiment.evaluation_identity(self.contract, self.plan, changed)
        changed = deepcopy(self.entry)
        changed["evaluation_rows"].reverse()
        with self.assertRaises(ValueError):
            experiment.evaluation_identity(self.contract, self.plan, changed)
        changed_plan = deepcopy(self.plan)
        changed_plan["sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            experiment.evaluation_identity(self.contract, changed_plan, self.entry)

    def test_unknown_evaluation_kind_is_rejected(self):
        for value in (None, {}, {**self.entry, "kind": "test"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                experiment.evaluation_identity(self.contract, self.plan, value)

    def test_missing_or_incoherent_byte_sources_are_rejected(self):
        cases = []
        missing = deepcopy(self.contract)
        del missing["development_index_refs"]["common_validation.jsonl"]
        cases.append(missing)
        for name, field, value in (
                ("main_index.jsonl", "path", "../other.jsonl"),
                ("main_index.jsonl", "sha256", "NOT_A_HASH"),
                ("common_validation.jsonl", "sha256", "c" * 64)):
            changed = deepcopy(self.contract)
            changed["development_index_refs"][name][field] = value
            cases.append(changed)
        for contract in cases:
            with self.subTest(contract=contract), self.assertRaises(ValueError):
                experiment.evaluation_identity(contract, self.plan, self.entry)

    def test_operational_consumer_rejects_manipulated_source_fold_or_plan_identity(self):
        from operational_evaluation import evaluate_windows
        identity = experiment.evaluation_identity(self.contract, self.plan, self.entry)
        ids = [row["window_id"] for row in self.rows]
        args = {"authorized_ids": ids, "window_ids": ids, "predicted_ids": ids,
            "y_true": [0, 1], "group_ids": [row["group_id"] for row in self.rows],
            "y_pred": [0, 1], "expected_identity": identity}
        result = evaluate_windows(identity=identity, **args)
        self.assertEqual(result["identity"], identity)
        self.assertEqual(result["identity_sha256"], digest_json(identity))
        for field, value in (("reference_sha256", "b" * 64),
                ("reference_source", "common_validation.jsonl"),
                ("reference_sources", {}), ("plan_sha256", "f" * 64),
                ("subject_fold_id", "other")):
            changed = {**identity, field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                evaluate_windows(identity=changed, **args)

    def test_operational_consumer_rejects_changed_ids_labels_or_groups(self):
        identity = experiment.evaluation_identity(self.contract, self.plan, self.entry)
        saved = {"ids": [row["window_id"] for row in self.rows],
            "predictions": [0, 1], "scores": [.1, .9], "reasons": [None, None]}
        experiment._evaluate(self.rows, saved, identity)
        for field, value in (("window_id", "other"), ("target_class", 1), ("group_id", "other")):
            changed = deepcopy(self.rows)
            changed[0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                experiment._evaluate(changed, saved, identity)


class CostContracts(unittest.TestCase):
    def fixture(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        output = {"models": root / "models"}
        output["models"].mkdir()
        for name in ("checkpoint.pt", "transform.json", "executed_config.json"):
            (output["models"] / name).write_bytes(b"FABRICATED_NOT_A_MODEL")
        (root / "fixture.py").write_text("# artificial source")
        impl = {"files": {"fixture.py": sha256_file(root / "fixture.py")}}
        rows = [{"window_id": f"fabricated_cost_{i}", "group_id": f"g{i % 3}", "split": "validation"}
                for i in range(100)]
        cost_policy = make_cost_policy(rows, "a" * 64)
        environment = {"hardware_id": "FABRICATED_HOST", "cpu_model": "FAKE_CPU", "logical_cpus": 4,
            "ram_bytes": 10000, "gpu_model": "FAKE_GPU_NEVER_QUERIED", "gpu_count": 1,
            "cuda_available": True, "cuda_runtime_version": "fake", "cuda_driver_version": "fake",
            "python_version": "fake", "libraries": {"fixture": "1"}, "threads": 4,
            "training_batch_size": 16, "seed": 43, "determinism": {"cuda": True, "seed": "43", "threads": "4"}}
        return root, output, impl, rows, cost_policy, environment

    def artificial_costs(self):
        root, output, impl, rows, cost_policy, environment = self.fixture()
        calls, tick = [], iter(i / 100 for i in range(1000))
        def predictor(window):
            calls.append(window)
            return 1, .8, {"preparation_wall_seconds": .002,
                "transfer_wall_seconds": .001, "model_wall_seconds": .004}
        synchronize = Mock()
        costs, observations = measure_inference_costs(policy=cost_policy, validation_rows=rows,
            windows=[[float(i), float(i + 1)] for i in range(100)], predict_one=predictor,
            environment=environment, artifact_paths=experiment.benchmark_artifacts(root, impl, output), root=root,
            fit_wall_seconds=12.5, peak_rss_bytes=1234, peak_cuda_allocated_bytes=2048,
            peak_cuda_reserved_bytes=4096, parameter_counts={"total": 281290, "trainable": 281290},
            clock=lambda: next(tick), synchronize=synchronize, execution_context=deepcopy(experiment.COST_CONTEXT))
        return costs, observations, cost_policy, calls, synchronize

    def test_actual_inventory_helper_accepts_transform_representation_role(self):
        root, output, impl, _, _, _ = self.fixture()
        inventory = artifact_inventory(root, experiment.benchmark_artifacts(root, impl, output))
        item = next(row for row in inventory if row["path"].endswith("transform.json"))
        self.assertEqual(item["role"], "representation")
        self.assertEqual(len(inventory), 4)

    def test_actual_cost_builder_uses_100_fixed_ids_10_warmups_without_gpu(self):
        costs, observations, cost_policy, calls, synchronize = self.artificial_costs()
        experiment.validate_cost_evidence(costs, observations, cost_policy, 12.5)
        self.assertEqual(len(calls), 110)
        self.assertEqual(synchronize.call_count, 220)
        self.assertEqual([r["window_id"] for r in observations["measurements"]], cost_policy["selected_window_ids"])
        self.assertEqual(len(observations["warmups"]), 10)
        self.assertEqual(costs["status"], "MEASURED")  # Fabricated clock contract only.

    def test_tampered_observation_or_fit_time_is_rejected(self):
        costs, observations, cost_policy, _, _ = self.artificial_costs()
        bad = deepcopy(observations)
        bad["measurements"][0]["elapsed_seconds"] += .1
        with self.assertRaises(ValueError):
            experiment.validate_cost_evidence(costs, bad, cost_policy, 12.5)
        with self.assertRaises(ValueError):
            experiment.validate_cost_evidence(costs, observations, cost_policy, 12.6)

    def test_preregistration_platform_removed_and_cost_metadata_rejected_before_fit(self):
        _, _, _, _, cost_policy, environment = self.fixture()
        source = {**deepcopy(environment), "platform": "FABRICATED_PLATFORM"}
        experiment.validate_cost_environment(source, {"cost_policy": cost_policy})
        self.assertEqual(experiment.cost_environment(source), environment)
        self.assertIn("platform", source)
        bad = {**source, "determinism": {"seed": 43}}
        with self.assertRaises(ValueError):
            experiment.validate_cost_environment(bad, {"cost_policy": cost_policy})

    def test_observed_seed_determinism_is_preserved_without_numeric_contract_defect(self):
        observed = {"seed": 44, "threads": 4, "interop_threads": 1, "cuda": True,
            "tf32": False, "precision": "float32", "cublas_workspace_config": ":4096:8"}
        original = deepcopy(observed)
        converted = experiment.cost_determinism_metadata(observed, 44)
        self.assertEqual(converted["seed"], "44")
        self.assertEqual(converted["interop_threads"], "1")
        self.assertIs(converted["tf32"], False)
        self.assertEqual(observed, original)
        for altered in ({**observed, "seed": 42}, {**observed, "threads": True}, {**observed, "unexpected": None}):
            with self.assertRaises(ValueError):
                experiment.cost_determinism_metadata(altered, 44)


class ReloadContracts(unittest.TestCase):
    def pair(self, after=.5000055):
        selected = {"predictions": [1], "scores": [.5], "reasons": [None]}
        reload = {"predictions": [1], "scores": [after], "reasons": [None], "classes_exact": True,
            "maximum_score_absolute_difference": abs(.5 - after), "tolerance": {"atol": 1e-6, "rtol": 1e-5}}
        return selected, reload

    def test_numpy_additive_tolerance_boundary_accepted(self):
        selected, reload = self.pair()
        self.assertTrue(np.allclose(selected["scores"], reload["scores"], atol=1e-6, rtol=1e-5))
        experiment.validate_reload_evidence(selected, reload)

    def test_outside_numpy_tolerance_classes_or_claimed_difference_rejected(self):
        for mutation in ({"scores": [.500007], "maximum_score_absolute_difference": .000007},
                         {"predictions": [0]}, {"maximum_score_absolute_difference": 0.}):
            selected, reload = self.pair()
            reload.update(mutation)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                experiment.validate_reload_evidence(selected, reload)


class FitEvidence(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.output = {key: self.root / key for key in ("reports", "models")}
        for directory in self.output.values():
            directory.mkdir()
        self.config, self.impl, self.plan = {"config_hash": "a" * 64}, {"sha256": "b" * 64}, {"sha256": "c" * 64}
        self.rows = [{"window_id": "fabricated_train_n", "target_class": 0, "group_id": "train_n"},
                     {"window_id": "fabricated_train_a", "target_class": 1, "group_id": "train_a"}]
        self.entry = {"attempt_id": "fabricated_seed_43", "kind": "seed", "seed": 43, "train_rows": self.rows}
        self.metrics = metrics_from_confusion([[1, 0, 0], [0, 1, 0]])
        self.curve = [{"epoch": epoch, "validation_confusion": [[1, 0, 0], [0, 1, 0]],
            "validation_macro_f1": 1., "improved": epoch == 1, "patience_counter": epoch - 1}
            for epoch in range(1, 10)]
        self.normalizer = {"mu": 0., "sigma": 1., "fixture_only": "never loaded as a model"}
        write(self.output["models"] / "transform.json", self.normalizer)
        (self.output["models"] / "checkpoint.pt").write_bytes(b"FABRICATED_NOT_A_MODEL")
        self.preparation = {"train_rows_sha256": digest_json(self.rows), "train_windows": 2,
            "fixture": False, "external_preparation": "identity", "normalizer_sha256": digest_json(self.normalizer),
            "train_class_counts": {"0": 1, "1": 1}}
        write(self.output["reports"] / "preparation.json", self.preparation)
        self.early = {"status": "COMPLETED", "fixture": False, "kind": "seed", "seed": 43,
            "config_hash": self.config["config_hash"], "implementation_hash": self.impl["sha256"],
            "train_rows_sha256": digest_json(self.rows), "effective_train_windows": 2,
            "cost_status": "NOT_MEASURED", "reload_status": "NOT_VERIFIED", "resume_permitted": False,
            "preparation_sha256": sha256_file(self.output["reports"] / "preparation.json"),
            "checkpoint_sha256": sha256_file(self.output["models"] / "checkpoint.pt"),
            "epochs": 9, "best_epoch": 1, "best_macro_f1": 1., "stop_reason": "patience_8",
            "fit_wall_seconds": 12.5}
        self.budget = None
        self.persist()

    def persist(self):
        write(self.output["reports"] / "fit_telemetry.json", self.early)
        self.pre = {"attempt_id": self.entry["attempt_id"], "kind": self.entry["kind"], "seed": self.entry["seed"],
            "metrics": self.metrics, "fit_wall_seconds": self.early["fit_wall_seconds"],
            "fit_telemetry_sha256": sha256_file(self.output["reports"] / "fit_telemetry.json"),
            "epoch_budget": self.budget, "freeze_approved": False, "test_access": "NONE",
            "reload_status": "VERIFIED", "cost_status": "NOT_MEASURED"}
        self.summary = {**deepcopy(self.pre), "cost_status": "MEASURED"}
        write(self.output["models"] / "executed_config.json", {"candidate": self.config, "entry": self.entry,
              "epoch_budget": self.budget, "implementation_hash": self.impl["sha256"]})

    def validate(self):
        experiment.validate_fit_evidence(self.config, self.impl, self.plan, self.entry,
            self.budget, self.output, self.preparation, self.curve, self.early, self.pre, self.summary, self.metrics)

    def subject(self):
        self.entry.update(kind="subject", seed=42, attempt_id="fabricated_subject")
        self.budget = {"value": 3}
        self.curve = [{"epoch": n, "checkpoint_policy": "final_fixed_epoch_no_heldout_selection"} for n in (1, 2, 3)]
        self.early.update(kind="subject", seed=42, epochs=3, best_epoch=3, best_macro_f1=None,
                           fixed_epochs=3, stop_reason="fixed_epochs")
        self.persist()

    def test_seed_first_maximum_patience_and_prebenchmark_snapshot_validate(self):
        self.validate()

    def test_control_only_fixed_epochs_and_final_checkpoint_validate(self):
        self.subject()
        self.validate()

    def test_seed_wrong_tie_checkpoint_or_incomplete_stopping_rejected(self):
        self.early["best_epoch"] = 2
        self.persist()
        with self.assertRaises(ValueError):
            self.validate()
        self.early["best_epoch"] = 1
        self.curve.pop()
        self.early["epochs"] = 8
        self.persist()
        with self.assertRaises(ValueError):
            self.validate()

    def test_control_heldout_metric_and_unapproved_budget_rejected(self):
        self.subject()
        self.curve[0]["validation_macro_f1"] = .8
        with self.assertRaises(ValueError):
            self.validate()
        self.curve[0].pop("validation_macro_f1")
        self.early["fixed_epochs"] = 4
        with self.assertRaises(ValueError):
            self.validate()

    def test_changed_checkpoint_or_other_fold_transform_rejected_without_loading(self):
        (self.output["models"] / "checkpoint.pt").write_bytes(b"ALTERED_NOT_A_MODEL")
        with self.assertRaises(ValueError):
            self.validate()
        (self.output["models"] / "checkpoint.pt").write_bytes(b"FABRICATED_NOT_A_MODEL")
        write(self.output["models"] / "transform.json", {"mu": 100.})
        with self.assertRaises(ValueError):
            self.validate()

    def test_cost_claim_cannot_rewrite_early_snapshot_or_approve_freeze(self):
        self.pre["cost_status"] = "MEASURED"
        with self.assertRaises(ValueError):
            self.validate()
        self.pre["cost_status"] = "NOT_MEASURED"
        self.summary["freeze_approved"] = True
        with self.assertRaises(ValueError):
            self.validate()


class IntegratedEvidence(unittest.TestCase):
    """Real producers/validators/ledger; explicit substitutes only at boundaries.

    The fixed development population is projected to eight fictional rows by
    the metadata/plan boundary. Git, GPU resources, signal loading, device peak
    reset, timing predictor/clock and OS child launching are simulated. These
    substitutes never change the protected harness or productive defaults.
    """

    def setUp(self):
        import torch
        import fcn_stability_training as training
        import classical_g2_workflow as workflow
        from attempt_ledger import AttemptLedger
        from test_attempt_ledger import fixture_history
        from test_finalist_preregistration import seed_evidence

        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.workflow, self.training = workflow, training
        self.config = policy.proposed_config()
        source = self.root / "fixture.py"
        source.write_text("# ISSUE139 ARTIFICIAL CPU EVIDENCE ONLY\n")
        files = {"fixture.py": sha256_file(source)}
        self.impl = {"files": files, "sha256": digest_json(files)}
        self.rows = {split: [{"window_id": f"fictional_{split}_{i}",
            "target_class": i % 2, "group_id": ("mitdb_subject_201_202" if split == "validation"
                                                else "fabricated_training_group"),
            "split": split} for i in range(4)] for split in ("train", "validation")}
        self.arrays = {split: np.tile(np.linspace(-1., 1., 8, dtype=np.float32)[None, :, None],
                                      (4, 1, 1)) for split in self.rows}
        self.seed = {"attempt_id": self.config["attempt_ids"]["seed_repetitions"]["43"],
            "kind": "seed", "category": "finalist_seed_repetitions", "seed": 43,
            "train_rows": self.rows["train"], "evaluation_rows": self.rows["validation"],
            "population_sha256": self.config["base_population_sha256"]}
        self.subject = {**deepcopy(self.seed), "attempt_id": self.config["attempt_ids"]["subject_controls"]["201_202"],
            "kind": "subject", "category": "subject_controls", "seed": 42,
            "held_afib_group": "mitdb_subject_201_202",
            "evaluation_groups": ["mitdb_subject_201_202"],
            "population_sha256": policy.population_sha256(self.rows["train"], self.rows["validation"])}
        self.plan = {"schema": "rhythm_finalist_plan/1.0.0", "config_hash": self.config["config_hash"],
            "base_population_sha256": self.config["base_population_sha256"],
            "seed_repetitions": [self.seed], "subject_controls": [self.subject]}
        self.plan["sha256"] = digest_json(self.plan)
        self.seed_proofs = seed_evidence(self.config, self.impl)
        for seed in ("43", "44"):
            self.seed_proofs[seed]["best_epoch"] = 1
        self.budget = policy.derive_epoch_budget(self.seed_proofs, self.config, self.impl)
        self.cost_rows = [{"window_id": f"fictional_cost_{i}", "group_id": "fictional_cost_group",
                           "split": "validation"} for i in range(100)]
        cost_policy = make_cost_policy(self.cost_rows, "a" * 64)
        refs = {name: {"path": "ml/data/processed/rhythm_v1/development_build_v1/" + name, "sha256": digit * 64}
                for name, digit in (("main_index.jsonl", "b"), ("common_validation.jsonl", "c"))}
        identity = {"scope": "ISSUE139_FABRICATED_CPU_ONLY", "split": "validation",
            "reference_sha256": refs["common_validation.jsonl"]["sha256"],
            "population_ids_sha256": digest_json([r["window_id"] for r in self.rows["validation"]]),
            "reference_rows_sha256": digest_json([{k: r[k] for k in ("window_id", "target_class", "group_id")}
                                                  for r in self.rows["validation"]])}
        self.contract = {"future_ledger_path": experiment.LEDGER, "evaluation_identity": identity,
                         "development_index_refs": refs, "cost_policy": cost_policy}
        self.env = {"hardware_id": "ARTIFICIAL_HOST", "cpu_model": "ARTIFICIAL_CPU", "logical_cpus": 4,
            "ram_bytes": 16 * 1024**3, "gpu_model": "ARTIFICIAL_GPU_NEVER_QUERIED", "gpu_count": 1,
            "cuda_available": True, "cuda_runtime_version": "fixture", "cuda_driver_version": "fixture",
            "python_version": "3.12.3", "libraries": {"fixture": "1"}, "threads": 4,
            "training_batch_size": 16, "seed": 43,
            "determinism": {"cuda": True, "seed": "43", "threads": "4"}, "platform": "FIXTURE_ONLY"}
        self.diagnostics = {"gpu_uuid": "FICTIONAL_GPU_UUID"}
        history, _ = fixture_history(self.root)
        self.ledger = AttemptLedger(self.root / experiment.LEDGER, history)
        self.ledger.path.parent.mkdir(parents=True, exist_ok=True)
        write(self.ledger.path, self.ledger.read())  # Empty temporary ledger, no reservation.
        self.ledger_sha = sha256_file(self.ledger.path)
        self.relative = experiment.CAMPAIGN + "/authorizations/fabricated.json"
        self.real_validate = experiment.validate_result
        self.validation_calls, self.starts, self.train_calls = 0, 0, []
        self.late_failure = False
        self.tamper = None
        for module, name, value in ((policy, "load_config", self.config),
                (policy, "implementation_identity", self.impl), (policy, "build_plan", self.plan),
                (experiment, "commit_identity", "1" * 40),
                (experiment, "load_metadata", (self.contract, self.rows)),
                (experiment, "ledger_for", self.ledger),
                (experiment, "parent_environment", (self.env, self.diagnostics)),
                (experiment, "worker_environment", (self.env, self.diagnostics)),
                (experiment, "seed_evidence", self.seed_proofs)):
            self.stack.enter_context(patch.object(module, name, return_value=value))
        self.stack.enter_context(patch.object(experiment, "ignored"))  # No Git invocation in TMP.
        self.stack.enter_context(patch.object(experiment, "_reset_cuda_peak_memory_stats"))
        self.stack.enter_context(patch.object(workflow, "resource_preflight", return_value={
            "available_ram_bytes": 16 * 1024**3, "limits": self.config["resources"]}))
        import fcn_data
        self.stack.enter_context(patch.object(fcn_data, "load_amplitudes",
            side_effect=lambda root, contract, rows, split: self.arrays[split].copy()))
        for name in ("train_seed", "train_control", "finalize"):
            real = getattr(training, name)
            def on_cpu(*args, _real=real, _name=name, **kwargs):
                if _name != "finalize":
                    self.train_calls.append(_name)
                return _real(*args, **{**kwargs, "device": "cpu", "fixture": True})
            self.stack.enter_context(patch.object(training, name, side_effect=on_cpu))
        self.stack.enter_context(patch.object(experiment, "benchmark", side_effect=self.artificial_costs))
        self.stack.enter_context(patch.object(experiment, "validate_result", side_effect=self.validate_cpu))
        # run_attempt + supervise remain real. Only the OS child wrapper is replaced.
        self.stack.enter_context(patch.object(workflow.multiprocessing, "get_context",
            return_value=SimpleNamespace(Process=self.inline_process)))
        self.assertFalse(torch.cuda.is_initialized())

    def inline_process(self, *, target, args):
        self.assertIs(target, self.workflow._child)
        directory, worker, arguments, _parent = args
        self.assertIs(worker, experiment.worker)
        case = self
        class InlineProcess:
            exitcode = None
            def start(process):
                case.starts += 1
                directory_path = Path(directory)
                case.workflow.create_json(directory_path / "worker_started.json", {
                    "pid": 1, "create_time": 0., "fixture": "NO_OS_PROCESS"})
                try:
                    payload = worker(directory_path, *arguments)
                    if case.tamper:
                        case.tamper(directory_path, payload)
                    case.workflow.create_json(directory_path / "worker_result.json", {
                        "status": "COMPLETED", "payload": payload})
                    process.exitcode = 0
                except BaseException as error:
                    case.workflow.create_json(directory_path / "worker_result.json", {
                        "status": "FAILED", "reason": type(error).__name__ + ": " + str(error)})
                    process.exitcode = 1
            def is_alive(process):
                return False
            def join(process, timeout=None):
                return None
        return InlineProcess()

    def artificial_costs(self, root, config, impl, contract, rows, output, model,
                         normalizer, validation, fit_summary, environment, guard):
        if self.late_failure:
            raise RuntimeError("ARTIFICIAL_LATE_COST_FAILURE")
        calls, tick = [], iter(i / 100 for i in range(1000))
        def predictor(window):
            calls.append(window)
            return 1, .8, {"preparation_wall_seconds": .002,
                "transfer_wall_seconds": .001, "model_wall_seconds": .004}
        costs, observations = measure_inference_costs(policy=contract["cost_policy"],
            validation_rows=self.cost_rows, windows=[[float(i), float(i + 1)] for i in range(100)],
            predict_one=predictor, environment=experiment.cost_environment(environment),
            artifact_paths=experiment.benchmark_artifacts(root, impl, output), root=root,
            fit_wall_seconds=fit_summary["fit_wall_seconds"], peak_rss_bytes=1234,
            peak_cuda_allocated_bytes=2048, peak_cuda_reserved_bytes=4096,
            parameter_counts={"total": sum(p.numel() for p in model.parameters()),
                "trainable": sum(p.numel() for p in model.parameters() if p.requires_grad)},
            clock=lambda: next(tick), synchronize=lambda: None,
            execution_context=deepcopy(experiment.COST_CONTEXT))
        self.assertEqual(len(calls), 110)
        experiment.validate_cost_evidence(costs, observations, contract["cost_policy"], fit_summary["fit_wall_seconds"])
        experiment.write_json(output["reports"] / "costs.json", costs)
        experiment.write_json(output["reports"] / "cost_observations.json", observations)
        return costs

    def validate_cpu(self, root, output, seal, seal_sha, payload):
        self.validation_calls += 1
        return self.real_validate(root, output, seal, seal_sha, payload, fixture=True)

    def run_entry(self, *, subject=False):
        self.entry = self.subject if subject else self.seed
        self.attempt = self.entry["attempt_id"]
        self.output = experiment.scopes(self.root, self.config, self.attempt)
        self.auth = authorization(self.config, self.impl, self.entry, self.budget if subject else None)
        self.auth["ledger_sha256"] = self.ledger_sha
        write(self.root / self.relative, self.auth)
        return experiment.execute(self.root, self.relative, self.ledger_sha, self.attempt)

    def payload_and_seal(self):
        reports = self.output["reports"]
        return (experiment.read_json(reports / "worker_result.json")["payload"],
                experiment.read_json(reports / "attempt_seal.json"), sha256_file(reports / "attempt_seal.json"))

    def test_seed_real_producers_validate_and_terminalize_one_temporary_reservation(self):
        result = self.run_entry()
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual([e["state"] for e in self.ledger.read()["events"]], ["RESERVED", "STARTED", "COMPLETED"])
        self.assertEqual(self.starts, 1)
        self.assertEqual(self.train_calls, ["train_seed"])
        self.assertEqual(self.validation_calls, 1)
        payload, seal, seal_sha = self.payload_and_seal()
        self.assertEqual(set(payload["artifacts"]), experiment.FIT_FILES)
        self.assertEqual(len(payload["artifacts"]), 14)
        early = experiment.read_json(self.output["reports"] / "fit_telemetry.json")
        self.assertIs(early["fixture"], True)
        self.assertEqual((early["epochs"], early["best_epoch"], early["stop_reason"]), (9, 1, "patience_8"))
        self.assertEqual(experiment.read_json(self.output["reports"] / "summary.json")["freeze_approved"], False)
        self.assertEqual(self.ledger.budget()["categories"]["finalist_seed_repetitions"]["used"], 1)
        # Productive callers retain fixture=False and reject these labelled CPU fits.
        with self.assertRaisesRegex(ValueError, "telemetry"):
            self.real_validate(self.root, self.output, seal, seal_sha, payload)
        with self.assertRaises(RuntimeError):
            experiment.execute(self.root, self.relative, self.ledger_sha, self.attempt)
        self.assertEqual(len(self.ledger.read()["events"]), 3)
        self.assertEqual(self.starts, 1)

    def test_subject_real_producers_fixed_budget_and_terminal_state(self):
        result = self.run_entry(subject=True)
        self.assertEqual(result["state"], "COMPLETED")
        self.assertEqual(self.train_calls, ["train_control"])
        self.assertEqual(self.validation_calls, 1)
        early = experiment.read_json(self.output["reports"] / "fit_telemetry.json")
        self.assertEqual((early["epochs"], early["best_epoch"], early["fixed_epochs"]), (1, 1, 1))
        curve = experiment.read_json(self.output["reports"] / "curve.json")
        self.assertFalse(any(k.startswith("validation_") for row in curve for k in row))
        payload, seal, seal_sha = self.payload_and_seal()
        self.real_validate(self.root, self.output, seal, seal_sha, payload, fixture=True)
        self.assertEqual(self.ledger.budget()["categories"]["subject_controls"]["used"], 1)

    def test_sealed_artifact_tampering_fails_before_completion_and_cannot_rereserve(self):
        def alter(directory, payload):
            with (directory / "curve.json").open("a") as stream:
                stream.write(" ")  # Valid JSON; byte seal alone must catch it.
        self.tamper = alter
        with self.assertRaisesRegex(ValueError, "Artifact hash mismatch"):
            self.run_entry()
        self.assertEqual([e["state"] for e in self.ledger.read()["events"]], ["RESERVED", "STARTED", "FAILED"])
        self.assertFalse((self.output["reports"] / "result.json").exists())
        self.assertTrue((self.output["reports"] / "fit_telemetry.json").is_file())
        with self.assertRaises(RuntimeError):
            experiment.execute(self.root, self.relative, self.ledger_sha, self.attempt)
        self.assertEqual(self.starts, 1)
        self.assertEqual(len(self.ledger.read()["events"]), 3)

    def test_resealed_metrics_id_checkpoint_and_freeze_mismatches_are_rejected(self):
        self.assertEqual(self.run_entry()["state"], "COMPLETED")
        payload, seal, seal_sha = self.payload_and_seal()
        for name, mutate in (
            ("reports/selected_predictions.json", lambda x: x["metrics"].update(macro_f1=.987654)),
            ("reports/selected_predictions.json", lambda x: x["ids"].__setitem__(0, "WRONG_ID")),
            ("reports/summary.json", lambda x: x.update(freeze_approved=True)),
        ):
            path = experiment.artifact(self.output, name)
            original = path.read_bytes()
            value = json.loads(original)
            mutate(value)
            write(path, value)
            changed = deepcopy(payload)
            changed["artifacts"][name] = sha256_file(path)
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.real_validate(self.root, self.output, seal, seal_sha, changed, fixture=True)
            path.write_bytes(original)
        name = "models/checkpoint.pt"
        path = experiment.artifact(self.output, name)
        path.write_bytes(b"ARTIFICIAL_CHANGED_CHECKPOINT_DO_NOT_LOAD")
        changed = deepcopy(payload)
        changed["artifacts"][name] = sha256_file(path)
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.real_validate(self.root, self.output, seal, seal_sha, changed, fixture=True)

    def test_late_cost_failure_preserves_fit_and_real_failed_terminal(self):
        self.late_failure = True
        result = self.run_entry(subject=True)
        self.assertEqual(result["state"], "FAILED")
        self.assertEqual([e["state"] for e in self.ledger.read()["events"]], ["RESERVED", "STARTED", "FAILED"])
        reports = self.output["reports"]
        early = experiment.read_json(reports / "fit_telemetry.json")
        self.assertEqual(early["status"], "COMPLETED")
        self.assertGreater(early["fit_wall_seconds"], 0.)
        self.assertEqual(experiment.read_json(reports / "prebenchmark_summary.json")["cost_status"], "NOT_MEASURED")
        self.assertFalse((reports / "costs.json").exists())
        self.assertFalse((reports / "summary.json").exists())
        self.assertEqual(experiment.read_json(reports / "worker_result.json")["status"], "FAILED")
        self.assertIn("ARTIFICIAL_LATE_COST_FAILURE", (reports / "stderr.log").read_text())
        self.assertTrue((self.output["models"] / "checkpoint.pt").is_file())
        self.assertEqual(self.validation_calls, 0)
        self.assertEqual(self.train_calls, ["train_control"])
        with self.assertRaises(RuntimeError):
            experiment.execute(self.root, self.relative, self.ledger_sha, self.attempt)
        self.assertEqual(self.starts, 1)


if __name__ == "__main__":
    unittest.main()
