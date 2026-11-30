"""Fixtures sin señal ECG, estimadores, QRS ni archivos científicos reales."""
from copy import deepcopy
import hashlib
import json
import multiprocessing
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "rhythm"))
import attempt_ledger as ledger


HASH = "a" * 64


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def fixture_history(root):
    specs = []
    for kind, relative in ledger.SOURCE_PATHS.items():
        candidates = ["rf_g2_5s", "rf_g2_10s"] if kind == "phase_b_duration" else ["dummy_most_frequent_10s"]
        value = {"status": "complete", "maximum_fits": len(candidates),
                 "fit_attempts_started": len(candidates), "scientific_fits_completed": len(candidates),
                 "attempts": [{"candidate_id": x, "status": "scientific_fit_completed"} for x in candidates]}
        if kind == "phase_b_duration":
            value["freeze_identity_sha256"] = HASH
        else:
            value.update(scientific_budget_category="screening", preflight_sha256=HASH, execution_id="fixture")
        path = Path(root) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        content = json.dumps(value).encode()
        path.write_bytes(content)
        specs.append({"path": relative, "sha256": hashlib.sha256(content).hexdigest(), "kind": kind})
    return ledger.load_historical_consumption(root, specs), specs


def prereg(category="screening", family="FCN_1D", config="base", **overrides):
    result = {"category": category, "family": family, "configuration_id": config,
              "representation": "fixture_no_ecg", "seed": 42,
              "protocol_ref": "fixture_protocol", "split_sha256": ledger.SPLIT_SHA256,
              "recipe_ref": "fixture_recipe", "configuration_sha256": HASH,
              "population_sha256": HASH, "code_sha256": HASH,
              "environment": {"python_version": "3.12.3", "platform": "fixture_linux",
                              "libraries": {"fixture_library": "1.0.0"},
                              "dependencies_sha256": canonical_digest({"fixture_library": "1.0.0"})},
              "resources": {"cpu_threads": 1, "compute_backend": "cpu",
                            "maximum_wall_seconds": 60, "maximum_process_rss_bytes": 1024 ** 3}}
    result.update(overrides)
    if category in {"finalist_seed_repetitions", "subject_controls", "ideal_rr_control", "postfreeze_refit"}:
        result.setdefault("parameters", {"fixture_parameter": 1})
        result.setdefault("rr_source", "automatic_qrs" if "G1" in result["representation"] else "not_applicable")
        finalist = {key: deepcopy(result[key]) for key in (
            "family", "configuration_id", "representation", "protocol_ref", "split_sha256",
            "recipe_ref", "parameters", "population_sha256", "rr_source")}
        result.setdefault("finalist_configuration", finalist)
        result.setdefault("finalist_configuration_sha256", canonical_digest(result["finalist_configuration"]))
        if category == "ideal_rr_control":
            result["rr_source"] = overrides.get("rr_source", "reference_annotations")
    return result


def concurrent_reserve(path, history, attempt_id, family, queue):
    try:
        ledger.AttemptLedger(path, history).reserve(attempt_id, prereg(family=family))
        queue.put("PASS")
    except ValueError:
        queue.put("REJECTED")


class AttemptLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.history, self.sources = fixture_history(self.root)
        self.path = self.root / "new_attempts.json"
        self.register = ledger.AttemptLedger(self.path, self.history)

    def fresh(self, name):
        return ledger.AttemptLedger(self.root / f"{name}.json", self.history)

    def test_initial_snapshot_is_three_non_fungible_without_writes(self):
        budget = self.register.budget()
        self.assertEqual(budget["prefreeze_scientific"], {"maximum": 36, "used": 3, "remaining": 33})
        self.assertEqual(budget["categories"]["duration_preparation_stride"]["used"], 2)
        self.assertEqual(budget["categories"]["screening"]["used"], 1)
        self.assertTrue(budget["non_fungible"])
        self.assertFalse(self.path.exists())
        self.assertFalse(self.path.with_name(self.path.name + ".lock").exists())

    def test_historical_adapter_hash_missing_source_and_invalid_count(self):
        with self.assertRaises(ValueError):
            ledger.load_historical_consumption(self.root, self.sources[:1])
        changed = deepcopy(self.sources)
        changed[0]["sha256"] = "b" * 64
        with self.assertRaises(ValueError):
            ledger.load_historical_consumption(self.root, changed)
        path = self.root / self.sources[0]["path"]
        value = json.loads(path.read_text())
        value["fit_attempts_started"] += 1
        content = json.dumps(value).encode()
        path.write_bytes(content)
        changed = deepcopy(self.sources)
        changed[0]["sha256"] = hashlib.sha256(content).hexdigest()
        with self.assertRaises(ValueError):
            ledger.load_historical_consumption(self.root, changed)

    def test_adapter_rejects_fake_test_before_read(self):
        altered = deepcopy(self.sources)
        altered[0]["path"] = "ml/data/raw/fake_test/fixture.atr"
        with patch.object(Path, "read_bytes", side_effect=AssertionError("reader must not run")):
            with self.assertRaises(ValueError):
                ledger.load_historical_consumption(self.root, altered)

    def test_adapter_keeps_sources_bytes_and_attempts(self):
        before = {s["path"]: (self.root / s["path"]).read_bytes() for s in self.sources}
        snapshot = ledger.load_historical_consumption(self.root, self.sources)
        self.assertEqual(len(snapshot["attempts"]), 3)
        self.assertTrue(all(a["evidence_source"] in snapshot["sources"] for a in snapshot["attempts"]))
        self.assertEqual(before, {s["path"]: (self.root / s["path"]).read_bytes() for s in self.sources})

    def test_draft_does_not_consume_and_exact_reservation_is_immutable(self):
        p = prereg()
        self.register.save_draft("d", p)
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 0)
        with self.assertRaises(ValueError):
            self.register.reserve("d", {**p, "configuration_id": "changed"})
        self.register.reserve("d", p)
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 1)
        for operation in (self.register.save_draft, self.register.reserve):
            with self.assertRaises(ValueError):
                operation("d", p)

    def test_incomplete_draft_cannot_run_or_reserve(self):
        self.register.save_draft("template", {"state": "PREREG_TEMPLATE_READY"})
        with self.assertRaises(ValueError):
            self.register.transition("template", "STARTED")
        with self.assertRaises(ValueError):
            self.register.reserve("template", {"state": "PREREG_TEMPLATE_READY"})
        self.register.transition("template", "BLOCKED", reason="parameters pending")
        self.assertEqual(self.register.budget()["prefreeze_scientific"]["used"], 3)

    def test_audit_h1_placeholders_cannot_reserve(self):
        cases = [prereg(environment={"python_version": None}),
                 prereg(resources={"maximum_fit_wall_seconds": None}),
                 prereg(environment={"python_version": "3.12.3", "platform": "fixture",
                                     "libraries": {"fixture": "NOT_MEASURED"}, "dependencies_sha256": HASH})]
        for number, value in enumerate(cases):
            current = self.fresh(f"missing{number}")
            with self.subTest(number=number), self.assertRaises(ValueError):
                current.reserve(f"missing{number}", value)
            self.assertEqual(current.budget()["new_reserved_attempts"], 0)

    def test_audit_h2_same_finalist_cannot_change_representation_between_seeds(self):
        first = prereg("finalist_seed_repetitions", "RF", "same_finalist", seed=43,
                       finalist_ref=HASH, representation="G2")
        second = prereg("finalist_seed_repetitions", "RF", "same_finalist", seed=44,
                        finalist_ref=HASH, representation="G1_G2", configuration_sha256="b" * 64)
        self.register.reserve("seed43", first)
        with self.assertRaises(ValueError):
            self.register.reserve("seed44", second)

    def test_audit_h3_pending_prefreeze_prevents_freeze_entry(self):
        self.register.reserve("earlier", prereg())
        with self.assertRaises(ValueError):
            self.register.reserve("refit", prereg("postfreeze_refit", "RF", finalist_ref=HASH, freeze_ref=HASH))
        self.assertEqual(self.register.budget()["categories"]["postfreeze_refit"]["used"], 0)

    def test_environment_libraries_hash_versions_and_resources_are_concrete(self):
        for field, changed in (
            ("environment", {**prereg()["environment"], "dependencies_sha256": HASH}),
            ("environment", {**prereg()["environment"], "libraries": {"fixture": None}}),
            ("environment", {**prereg()["environment"], "python_version": "pending"}),
            ("resources", {**prereg()["resources"], "maximum_wall_seconds": 0}),
            ("resources", {**prereg()["resources"], "maximum_wall_seconds": True}),
            ("resources", {**prereg()["resources"], "cpu_threads": True}),
            ("resources", {**prereg()["resources"], "maximum_process_rss_bytes": -1}),
            ("resources", {**prereg()["resources"], "compute_backend": "cuda"}),
        ):
            with self.subTest(field=field, changed=changed), self.assertRaises(ValueError):
                self.register.reserve("incomplete", prereg(**{field: changed}))
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 0)

    def test_placeholder_draft_is_retained_but_cannot_be_reserved(self):
        draft = prereg(environment={"python_version": None}, resources={"maximum_wall_seconds": None})
        self.register.save_draft("placeholder", draft)
        with self.assertRaises(ValueError):
            self.register.reserve("placeholder", draft)
        self.register.transition("placeholder", "BLOCKED", reason="operator must record environment/resources")
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 0)

    def test_finalist_seeds_allow_distinct_run_hashes_with_fixed_configuration(self):
        first = prereg("finalist_seed_repetitions", "RF", seed=43, finalist_ref=HASH)
        second = prereg("finalist_seed_repetitions", "RF", seed=44, finalist_ref=HASH,
                        configuration_sha256="b" * 64)
        self.register.reserve("seed43", first)
        self.register.reserve("seed44", second)
        self.assertEqual(self.register.budget()["categories"]["finalist_seed_repetitions"]["used"], 2)
        self.assertEqual(first["finalist_configuration_sha256"], second["finalist_configuration_sha256"])

    def test_finalist_snapshot_hash_parameters_recipe_and_selection_are_anchored(self):
        first = prereg("finalist_seed_repetitions", "RF", seed=43, finalist_ref=HASH)
        self.register.reserve("first", first)
        for change in ({"parameters": {"fixture_parameter": 2}},
                       {"recipe_ref": "different_recipe"}, {"finalist_ref": "b" * 64},
                       {"finalist_configuration_sha256": "b" * 64}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.register.reserve("second", prereg("finalist_seed_repetitions", "RF", seed=44,
                                                      finalist_ref=HASH, **change) if "finalist_ref" not in change else
                                      prereg("finalist_seed_repetitions", "RF", seed=44, **change))
        altered = prereg("finalist_seed_repetitions", "RF", seed=44, finalist_ref=HASH,
                         finalist_configuration=first["finalist_configuration"],
                         population_sha256="b" * 64)
        with self.assertRaises(ValueError):
            self.register.reserve("different_population", altered)

    def test_subject_fold_and_refit_change_population_not_finalist_configuration(self):
        first = prereg("finalist_seed_repetitions", "RF", seed=43, finalist_ref=HASH)
        self.register.reserve("selected_seed", first)
        self.register.transition("selected_seed", "FAILED", reason="fixture ended, selection remains anchored")
        for number, fold in enumerate(("201_202", "203")):
            p = prereg("subject_controls", "RF", subject_fold_id=fold, finalist_ref=HASH,
                       finalist_configuration=first["finalist_configuration"],
                       population_sha256=str(number + 1) * 64, configuration_sha256=str(number + 2) * 64,
                       execution_budget={"unit": "epochs", "value": 5, "source_ref": HASH})
            self.register.reserve(f"fold{number}", p)
            self.register.transition(f"fold{number}", "CENSORED", reason="fixture administrative closure")
        refit = prereg("postfreeze_refit", "RF", finalist_ref=HASH, freeze_ref=HASH,
                       finalist_configuration=first["finalist_configuration"], population_sha256="b" * 64,
                       configuration_sha256="c" * 64)
        self.register.reserve("refit", refit)
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 4)

    def test_ideal_rr_changes_source_but_not_formulas_recipe_or_parameters(self):
        first = prereg("finalist_seed_repetitions", "RF", seed=43, finalist_ref=HASH,
                       representation="G1_G2")
        self.register.reserve("automatic", first)
        ideal = prereg("ideal_rr_control", "RF", finalist_ref=HASH, representation="G1_G2",
                       finalist_configuration=first["finalist_configuration"], population_sha256="b" * 64,
                       configuration_sha256="c" * 64)
        self.register.reserve("ideal", ideal)
        wrong = prereg("finalist_seed_repetitions", "RF", seed=44, finalist_ref=HASH,
                       representation="G1_G2", finalist_configuration=first["finalist_configuration"],
                       rr_source="reference_annotations")
        with self.assertRaises(ValueError):
            self.register.reserve("ideal_disguised_as_seed", wrong)

    def test_finalist_configuration_and_parameters_are_required_not_opaque_hash_only(self):
        complete = prereg("finalist_seed_repetitions", "RF", seed=43, finalist_ref=HASH)
        for field in ("parameters", "finalist_configuration", "finalist_configuration_sha256"):
            value = deepcopy(complete)
            del value[field]
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.register.reserve("opaque", value)

    def test_explicit_null_hyperparameter_is_a_fixed_value_not_missing_environment(self):
        # None puede significar legítimamente una opción desactivada/ilimitada;
        # los schemas específicos posteriores validan la semántica del método.
        parameters = {"max_depth": None, "n_estimators": 200}
        for seed in (43, 44):
            self.register.reserve(str(seed), prereg("finalist_seed_repetitions", "RF", seed=seed,
                                                   finalist_ref=HASH, parameters=parameters))
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 2)
        with self.assertRaises(ValueError):
            self.register.reserve("changed_depth", prereg("subject_controls", "RF", finalist_ref=HASH,
                subject_fold_id="203", parameters={"max_depth": 2, "n_estimators": 200}))

    def test_placeholder_parameters_and_type_changes_are_not_finalist_configuration(self):
        for parameters in ({"fixture_parameter": "PENDING"}, {"fixture_parameter": "NOT_MEASURED"}):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.register.reserve("placeholder", prereg("finalist_seed_repetitions", "RF", seed=43,
                                                           finalist_ref=HASH, parameters=parameters))
        first = prereg("finalist_seed_repetitions", "RF", seed=43, finalist_ref=HASH,
                       parameters={"fixture_parameter": 1})
        self.register.reserve("first", first)
        second = prereg("finalist_seed_repetitions", "RF", seed=44, finalist_ref=HASH,
                        finalist_configuration=first["finalist_configuration"],
                        parameters={"fixture_parameter": True})
        with self.assertRaises(ValueError):
            self.register.reserve("bool_is_not_int_parameter", second)

    def test_subject_execution_budget_cannot_be_tuned_between_folds(self):
        first = prereg("subject_controls", "FCN_1D", finalist_ref=HASH, subject_fold_id="201_202",
                       execution_budget={"unit": "epochs", "value": 5, "source_ref": HASH})
        self.register.reserve("fold1", first)
        with self.assertRaisesRegex(ValueError, "fijo entre folds"):
            self.register.reserve("fold2", prereg("subject_controls", "FCN_1D", finalist_ref=HASH,
                subject_fold_id="203", execution_budget={"unit": "epochs", "value": 6, "source_ref": HASH}))

    def test_finalist_fixed_execution_budget_only_for_controls_or_refit(self):
        for category, seed in (("finalist_seed_repetitions", 43), ("ideal_rr_control", 42)):
            with self.subTest(category=category), self.assertRaises(ValueError):
                self.register.reserve("wrong_budget", prereg(category, "RF", seed=seed, finalist_ref=HASH,
                    execution_budget={"unit": "epochs", "value": 5, "source_ref": HASH}))
        with self.assertRaises(ValueError):
            self.register.reserve("unfixed", prereg("subject_controls", "RF", subject_fold_id="203",
                finalist_ref=HASH, execution_budget={"unit": "epochs", "value": None, "source_ref": HASH}))

    def test_freeze_entry_requires_closure_of_screening_smoke_and_qrs(self):
        for category, family, extra in (("screening", "FCN_1D", {}),
                                        ("technical_smoke", "RF", {"smoke_kind": "initial"}),
                                        ("qrs_configuration", "XQRS", {"seed": None})):
            for state in ("RESERVED", "STARTED"):
                current = self.fresh(category + state)
                current.reserve("pending", prereg(category, family, **extra))
                if state == "STARTED":
                    current.transition("pending", "STARTED")
                with self.subTest(category=category, state=state), self.assertRaises(ValueError):
                    current.reserve("refit", prereg("postfreeze_refit", "RF", finalist_ref=HASH, freeze_ref=HASH))
                current.transition("pending", "INTERRUPTED", reason="fixture closed before freeze")
                current.reserve("refit", prereg("postfreeze_refit", "RF", finalist_ref=HASH, freeze_ref=HASH))
                self.assertEqual(current.budget()["new_reserved_attempts"], 2)

    def test_postfreeze_rejects_prefreeze_start_but_allows_administrative_closure(self):
        # Estado artificial de una política anterior: no se importa ni reescribe
        # un ledger científico. La defensa de STARTED es independiente del gate.
        attempts = {
            "earlier": {"state": "RESERVED", "consumed": True, "preregistration": prereg()},
            "refit": {"state": "RESERVED", "consumed": True,
                      "preregistration": prereg("postfreeze_refit", "RF", finalist_ref=HASH, freeze_ref=HASH)},
        }
        with self.assertRaisesRegex(ValueError, "post-freeze irreversible"):
            ledger._validate_event({"attempt_id": "earlier", "state": "STARTED"}, attempts, self.history)
        for terminal in ("FAILED", "INTERRUPTED", "CENSORED"):
            copy = deepcopy(attempts)
            ledger._validate_event({"attempt_id": "earlier", "state": terminal,
                                    "reason": "fixture administrative closure"}, copy, self.history)
            self.assertEqual(copy["earlier"]["state"], terminal)
            self.assertTrue(copy["earlier"]["consumed"])

    def test_states_require_start_reason_and_terminal_is_final(self):
        self.register.reserve("run", prereg())
        with self.assertRaises(ValueError):
            self.register.transition("run", "COMPLETED")
        with self.assertRaises(ValueError):
            self.register.transition("run", "FAILED")
        self.register.transition("run", "STARTED")
        self.register.transition("run", "COMPLETED", result={"fixture": "completed"})
        for state in ("STARTED", "FAILED", "COMPLETED"):
            with self.assertRaises(ValueError):
                self.register.transition("run", state, reason="cannot reopen")

    def test_all_failure_states_preserve_consumption_across_restart(self):
        for state in sorted(ledger.FAILURES):
            current = self.fresh(state)
            current.reserve("fixture", prereg())
            current.transition("fixture", state, reason="fabricated interruption")
            restarted = ledger.AttemptLedger(current.path, self.history)
            self.assertEqual(restarted.budget()["categories"]["screening"]["used"], 2)
            with self.assertRaises(ValueError):
                restarted.reserve("retry", prereg())

    def test_reserved_without_started_still_consumes(self):
        self.register.reserve("interrupted_after_reservation", prereg())
        restarted = ledger.AttemptLedger(self.path, self.history)
        self.assertEqual(restarted.budget()["new_reserved_attempts"], 1)
        with self.assertRaises(ValueError):
            restarted.reserve("different_id", prereg())

    def test_screening_once_per_family_and_dummy_historical(self):
        with self.assertRaises(ValueError):
            self.register.reserve("dummy_again", prereg(family="Dummy"))
        for family in ledger.FAMILIES:
            if family != "Dummy":
                self.register.reserve(family, prereg(family=family))
        self.assertEqual(self.register.budget()["categories"]["screening"]["remaining"], 0)
        with self.assertRaises(ValueError):
            self.register.reserve("extra", prereg(family="RF", config="extra"))

    def test_refinement_requires_promotion_two_per_family_three_families(self):
        with self.assertRaises(ValueError):
            self.register.reserve("missing", prereg("refinement"))
        with self.assertRaises(ValueError):
            self.register.reserve("andreotti", prereg("refinement", "Andreotti_ResNet", promotion_ref=HASH))
        for family in ("RF", "FCN_1D", "TCN"):
            for number in range(2):
                self.register.reserve(f"{family}{number}", prereg("refinement", family, str(number), promotion_ref=HASH))
        self.assertEqual(self.register.budget()["categories"]["refinement"]["remaining"], 0)
        with self.assertRaises(ValueError):
            self.register.reserve("third_rf", prereg("refinement", "RF", "third", promotion_ref=HASH))
        partial = self.fresh("families")
        for family in ("RF", "FCN_1D", "TCN"):
            partial.reserve(family, prereg("refinement", family, promotion_ref=HASH))
        with self.assertRaises(ValueError):
            partial.reserve("fourth", prereg("refinement", "SVM_RBF", promotion_ref=HASH))

    def test_finalist_seeds_unique_two_configurations(self):
        for family in ("RF", "FCN_1D"):
            for seed in (43, 44):
                self.register.reserve(f"{family}{seed}", prereg("finalist_seed_repetitions", family, seed=seed, finalist_ref=HASH))
        with self.assertRaises(ValueError):
            self.register.reserve("third", prereg("finalist_seed_repetitions", "TCN", seed=43, finalist_ref=HASH))
        with self.assertRaises(ValueError):
            self.register.reserve("repeated_seed", prereg("finalist_seed_repetitions", "RF", seed=43, finalist_ref=HASH))

    def test_subject_controls_fixed_folds_five_per_finalist(self):
        for family in ("RF", "FCN_1D"):
            for fold in ("201_202", "203", "210", "217", "222"):
                self.register.reserve(f"{family}{fold}", prereg("subject_controls", family, subject_fold_id=fold, finalist_ref=HASH))
        self.assertEqual(self.register.budget()["categories"]["subject_controls"]["remaining"], 0)
        with self.assertRaises(ValueError):
            self.register.reserve("extra", prereg("subject_controls", "RF", subject_fold_id="203", finalist_ref=HASH))
        with self.assertRaises(ValueError):
            self.fresh("bad_fold").reserve("x", prereg("subject_controls", "RF", subject_fold_id="new", finalist_ref=HASH))

    def test_ideal_rr_and_postfreeze_are_separate_and_require_gates(self):
        with self.assertRaises(ValueError):
            self.register.reserve("rr_neural", prereg("ideal_rr_control", "FCN_1D", finalist_ref=HASH))
        self.register.reserve("rr", prereg("ideal_rr_control", "RF", finalist_ref=HASH))
        with self.assertRaises(ValueError):
            self.register.reserve("rr2", prereg("ideal_rr_control", "SVM_RBF", finalist_ref=HASH))
        with self.assertRaises(ValueError):
            self.register.reserve("unfrozen", prereg("postfreeze_refit", "RF", finalist_ref=HASH))
        self.register.transition("rr", "STARTED")
        self.register.transition("rr", "COMPLETED", result={"fixture": "no experiment"})
        for family in ("RF", "FCN_1D"):
            self.register.reserve(family, prereg("postfreeze_refit", family, finalist_ref=HASH, freeze_ref=HASH))
        with self.assertRaises(ValueError):
            self.register.reserve("third_refit", prereg("postfreeze_refit", "TCN", finalist_ref=HASH, freeze_ref=HASH))
        self.assertEqual(self.register.budget()["prefreeze_scientific"]["used"], 4)

    def test_duration_subcaps_historical_duration_cannot_repeat(self):
        with self.assertRaises(ValueError):
            self.register.reserve("repeat_duration", prereg("duration_preparation_stride", "RF", variant_kind="duration"))
        for i in range(3):
            self.register.reserve(f"prep{i}", prereg("duration_preparation_stride", "RF", str(i), variant_kind="preparation"))
        with self.assertRaises(ValueError):
            self.register.reserve("prep3", prereg("duration_preparation_stride", "RF", variant_kind="preparation"))
        self.register.reserve("stride", prereg("duration_preparation_stride", "RF", variant_kind="stride"))
        self.assertEqual(self.register.budget()["categories"]["duration_preparation_stride"]["remaining"], 0)

    def test_postfreeze_phase_never_resets_after_failure_or_restart(self):
        self.register.reserve("first_refit", prereg("postfreeze_refit", "RF", finalist_ref=HASH, freeze_ref=HASH))
        self.register.transition("first_refit", "FAILED", reason="fixture failure does not reopen science")
        restarted = ledger.AttemptLedger(self.path, self.history)
        for i, p in enumerate((prereg(), prereg("technical_smoke", "FCN_1D", smoke_kind="initial"),
                               prereg("qrs_configuration", "XQRS", seed=None))):
            with self.assertRaisesRegex(ValueError, "post-freeze irreversible"):
                restarted.reserve(f"new_prefreeze{i}", p)
        restarted.reserve("remaining_refit", prereg("postfreeze_refit", "FCN_1D", finalist_ref=HASH, freeze_ref=HASH))
        self.assertEqual(restarted.budget()["categories"]["postfreeze_refit"]["used"], 2)
        self.assertEqual(restarted.budget()["prefreeze_scientific"]["used"], 3)

    def test_prefreeze_drafts_can_be_closed_after_freeze_without_consumption(self):
        self.register.save_draft("earlier", prereg())
        self.register.reserve("refit", prereg("postfreeze_refit", "RF", finalist_ref=HASH, freeze_ref=HASH))
        with self.assertRaises(ValueError):
            self.register.reserve("earlier", prereg())
        self.register.transition("earlier", "BLOCKED", reason="freeze does not authorize this draft")
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 1)

    def test_qrs_two_configs_and_no_scientific_fit(self):
        for i in range(2):
            self.register.reserve(f"qrs{i}", prereg("qrs_configuration", "XQRS", str(i), seed=None))
        with self.assertRaises(ValueError):
            self.register.reserve("qrs3", prereg("qrs_configuration", "XQRS", seed=None))
        self.assertEqual(self.register.budget()["prefreeze_scientific"]["used"], 3)

    def test_smoke_nine_initial_two_global_retries(self):
        for family in ledger.FAMILIES:
            self.register.reserve(family, prereg("technical_smoke", family, smoke_kind="initial"))
        with self.assertRaises(ValueError):
            self.register.reserve("another_initial", prereg("technical_smoke", "RF", smoke_kind="initial"))
        self.register.transition("RF", "FAILED", reason="fixture technical failure")
        self.register.reserve("retry1", prereg("technical_smoke", "RF", smoke_kind="retry", retry_of="RF"))
        self.register.transition("retry1", "CENSORED", reason="fixture resource bound")
        self.register.reserve("retry2", prereg("technical_smoke", "RF", smoke_kind="retry", retry_of="retry1"))
        self.register.transition("retry2", "FAILED", reason="fixture")
        with self.assertRaises(ValueError):
            self.register.reserve("retry3", prereg("technical_smoke", "RF", smoke_kind="retry", retry_of="retry2"))
        self.assertEqual(self.register.budget()["categories"]["technical_smoke"]["used"], 11)

    def test_smoke_retry_needs_failed_same_family_and_population(self):
        self.register.reserve("f", prereg("technical_smoke", "FCN_1D", smoke_kind="initial"))
        with self.assertRaises(ValueError):
            self.register.reserve("before_failure", prereg("technical_smoke", "FCN_1D", smoke_kind="retry", retry_of="f"))
        self.register.transition("f", "FAILED", reason="fixture")
        with self.assertRaises(ValueError):
            self.register.reserve("wrong_family", prereg("technical_smoke", "TCN", smoke_kind="retry", retry_of="f"))

    def test_blocked_draft_is_not_a_consumed_smoke_for_retry(self):
        self.register.save_draft("unexecuted", prereg("technical_smoke", "FCN_1D", smoke_kind="initial"))
        self.register.transition("unexecuted", "BLOCKED", reason="parameters not accepted")
        with self.assertRaisesRegex(ValueError, "fallido identificado"):
            self.register.reserve("fake_retry", prereg("technical_smoke", "FCN_1D", smoke_kind="retry", retry_of="unexecuted"))
        self.assertEqual(self.register.budget()["categories"]["technical_smoke"]["used"], 0)

    def test_rehashed_alien_split_cannot_reserve(self):
        with self.assertRaisesRegex(ValueError, "Split distinto"):
            self.register.reserve("other_split", prereg(split_sha256="b" * 64))
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 0)

    def test_incomplete_nonfinite_bad_seed_or_inactive_family_rejected(self):
        examples = [prereg(family="PatchTST"), prereg(seed=43), prereg(seed=True),
                    prereg(configuration_sha256="bad"), prereg(environment={}), prereg(resources={"memory": float("nan")})]
        p = prereg()
        del p["recipe_ref"]
        examples.append(p)
        for i, value in enumerate(examples):
            with self.assertRaises((ValueError, TypeError)):
                self.register.reserve(str(i), value)
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 0)

    def test_hash_chain_prefix_and_tamper_rejected(self):
        self.register.reserve("fixture", prereg())
        first = self.register.read()["events"][0]
        self.register.transition("fixture", "STARTED")
        value = self.register.read()
        self.assertEqual(value["events"][0], first)
        value["events"][0]["preregistration"]["configuration_id"] = "tampered"
        self.path.write_text(json.dumps(value))
        with self.assertRaises(ValueError):
            self.register.read()

    def test_changed_or_omitted_history_cannot_reset_existing_ledger(self):
        self.register.reserve("fixture", prereg())
        changed = deepcopy(self.history)
        changed["sources"][0]["sha256"] = "b" * 64
        # Even if caller edits linked snapshot coherently, existing ledger anchors it.
        for attempt in changed["attempts"]:
            if attempt["evidence_source"]["kind"] == changed["sources"][0]["kind"]:
                attempt["evidence_source"] = changed["sources"][0]
        with self.assertRaises(ValueError):
            ledger.AttemptLedger(self.path, changed)
        omitted = deepcopy(self.history)
        omitted["attempts"].pop()
        with self.assertRaises(ValueError):
            ledger.AttemptLedger(self.path, omitted)

    def test_failed_replace_keeps_old_bytes_and_no_temp_files(self):
        self.register.reserve("fixture", prereg())
        before = self.path.read_bytes()
        with patch.object(ledger.os, "replace", side_effect=OSError("fixture interrupted write")):
            with self.assertRaises(OSError):
                self.register.transition("fixture", "STARTED")
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.root.glob("new_attempts.json.*.tmp")), [])
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 1)

    def test_concurrent_duplicate_has_one_winner_no_lost_update(self):
        context = multiprocessing.get_context("fork")
        queue = context.Queue()
        processes = [context.Process(target=concurrent_reserve, args=(self.path, self.history, "same", "FCN_1D", queue)) for _ in range(2)]
        for process in processes:
            process.start()
        for process in processes:
            process.join(10)
            self.assertEqual(process.exitcode, 0)
        self.assertEqual(sorted(queue.get(timeout=2) for _ in processes), ["PASS", "REJECTED"])
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 1)

    def test_concurrent_distinct_reservations_both_survive(self):
        context = multiprocessing.get_context("fork")
        queue = context.Queue()
        processes = [context.Process(target=concurrent_reserve, args=(self.path, self.history, family, family, queue)) for family in ("RF", "FCN_1D")]
        for process in processes:
            process.start()
        for process in processes:
            process.join(10)
            self.assertEqual(process.exitcode, 0)
        self.assertEqual([queue.get(timeout=2) for _ in processes], ["PASS", "PASS"])
        self.assertEqual(self.register.budget()["new_reserved_attempts"], 2)

    def test_templates_are_not_preregistered_or_reserved(self):
        for method in ("XQRS_G1", "RF_G1G2", "FCN_1D", "TST_Zerveas", "SVM_RBF", "LightGBM"):
            template = ledger.method_preregistration_template(method)
            self.assertEqual(template["state"], "PREREG_TEMPLATE_READY")
            self.assertFalse(template["method_preregistered"])
            self.assertFalse(template["scientific_attempt_reserved"])
            self.assertTrue(all(v is None for v in template["specific_fields"].values()))
            self.assertEqual(set(template["required_common_environment_fields"]), ledger.ENVIRONMENT_FIELDS)
            self.assertEqual(set(template["required_common_resource_fields"]), ledger.RESOURCE_FIELDS)
            self.assertTrue(all(v is None for v in template["future_finalist_registration"]["finalist_configuration"].values()))


if __name__ == "__main__":
    unittest.main()
