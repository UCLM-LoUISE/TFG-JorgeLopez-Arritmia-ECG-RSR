"""Artificial independent-auditor regressions; no trained model is executed."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import inspect
import json
import math
from pathlib import Path
import tempfile
import unittest

from ml.scripts import e5b_audit as audit


def example_campaign():
    people = sorted(audit.PARTICIPANTS)
    supports = [{"id": record + ":0", "participant": record, "record_id": record,
                 "truth": "AFIB" if record in ("203", "217") else "N",
                 "source_ref": f"mitbih_original/1.0.0/{record}/MLII", "clock_id": f"mitbih_original/1.0.0/{record}/source-index",
                 "start_tick": 0, "end_tick": 3600, "fs": 360, "channel": "MLII", "unit": "mV",
                 "split": "validation", "dataset": "mitbih_original", "version": "1.0.0"}
                for record in people]
    leaves = [f"{family}_{seed}" for family in ("C1", "C2", "FCN") for seed in (42, 43, 44)]
    leaves += ["TCN", "TST", "SVM", "LGBM"]
    experts = {name: {"id": name, "family": name.split("_")[0], "preparation": "artificial",
                      "checkpoint_hashes": [hashlib.sha256(name.encode()).hexdigest()],
                      "score_kind": "margin" if name == "SVM" else "afib_score"}
               for name in leaves}
    experts["V3"] = {"id": "V3", "family": "C1", "preparation": "artificial",
                      "checkpoint_hashes": [experts[f"C1_{seed}"]["checkpoint_hashes"][0] for seed in (42, 43, 44)],
                      "score_kind": "afib_score"}
    raw = {name: {row["id"]: (.9 if row["truth"] == "AFIB" else .1) for row in supports} for name in experts}
    raw["SVM"] = {row["id"]: (2. if row["truth"] == "AFIB" else -2.) for row in supports}
    native = {name: {row["id"]: row["truth"] for row in supports} for name in experts}
    sets = {"A": {"blocks": {"V3": ["V3"], "C2": ["C2_42"]}},
            "B": {"blocks": {name: [name] for name in ("V3", "C2_42", "FCN_42", "TCN", "TST", "SVM", "LGBM")}},
            "C_flat": {"blocks": {name: [name] for name in leaves}},
            "C_hier": {"blocks": {family: [name for name in leaves if name.split("_")[0] == family]
                                     for family in ("C1", "C2", "FCN", "TCN", "TST", "SVM", "LGBM")}}}
    repetitions = []
    for name, fit, evaluation in (("P_to_Q", audit.BLOCK_P, audit.BLOCK_Q),
                                  ("Q_to_P", audit.BLOCK_Q, audit.BLOCK_P)):
        for excluded in [None] + sorted(fit):
            fitting = fit - {excluded} if excluded else fit
            repetitions.append({"id": name + ("_without_" + excluded if excluded else ""),
                                "fit_participants": sorted(fitting), "evaluation_participants": sorted(evaluation),
                                "status": "not_estimable" if excluded in ("203", "217") else "ready",
                                "sensitivity": excluded is not None})
    manifest = {"schema": "e5b_protocol/1", "experts": experts, "sets": sets, "repetitions": repetitions}
    cohort = {"supports": supports, "native_scores": raw, "native_predictions": native}
    calibrators, ledger = {}, []
    for rep in repetitions:
        if rep["status"] != "ready":
            continue
        rows = [row for row in supports if row["participant"] in rep["fit_participants"]]
        for expert in experts:
            cid = rep["id"] + "/" + expert
            calibration = {"id": cid, "expert": expert, "status": "completed",
                           "fit_participants": rep["fit_participants"], "fit_support_ids": [row["id"] for row in rows],
                           "kind": experts[expert]["score_kind"], "coef": 1., "intercept": 0.,
                           "classes": ["N", "AFIB"], "n_iter": 1, "negative_slope": False,
                           "parameters": dict(audit.CALIBRATOR_PARAMETERS),
                           "clip": None if expert == "SVM" else 1e-6, "n": len(rows),
                           "class_counts": {label: sum(row["truth"] == label for row in rows) for label in ("N", "AFIB")}}
            calibrators[cid] = calibration
            ledger.append({"id": cid, "kind": "calibrator", "status": "completed", "cost": 1,
                           "input_hash": "a" * 64, "result_hash": audit.canonical_hash(calibration), "result": calibration})
    rep = repetitions[0]
    ids = [row["id"] for row in supports if row["participant"] in rep["evaluation_participants"]]
    def expected_metrics(labels):
        normal, afib = labels.count("N"), labels.count("AFIB")
        return {"matrix": [[normal, 0, 0], [0, afib, 0]], "macro_f1": 1. if normal and afib else None,
                "coverage": 1., "FP": 0, "FN": 0}
    truth = [native["V3"][sid] for sid in ids]
    results = []
    for method in ("uniform", "proportional", "joint"):
        results.append({"id": "A/" + method, "rep_id": rep["id"], "level": "A", "method": method,
                        "fit_participants": rep["fit_participants"], "evaluation_participants": rep["evaluation_participants"],
                        "ids": ids, "blocks": sets["A"]["blocks"], "weights": [1., 0.] if method == "joint" else [.5, .5],
                        "calibrator_ids": {expert: rep["id"] + "/" + expert for expert in ("V3", "C2_42")},
                        "reported_scores": [raw["V3"][sid] for sid in ids], "decisions": truth,
                        "metrics": expected_metrics(truth),
                        "per_participant": {sid.split(":")[0]: expected_metrics([native["V3"][sid]]) for sid in ids},
                        "complementarity": {"both_correct": len(ids), "baseline_error_corrected": 0,
                                             "new_candidate_error": 0, "both_wrong": 0, "disagreement": 0,
                                             "baseline_unavailable": 0, "candidate_unavailable": 0, "both_unavailable": 0},
                        "status": "completed"})
    return manifest, cohort, calibrators, results, ledger


class IndependentArithmetic(unittest.TestCase):
    def test_auditor_has_no_runner_or_math_dependency(self):
        source = inspect.getsource(audit)
        self.assertNotIn("import e5b_math", source)
        self.assertNotIn("from ml.src.rhythm", source)
        self.assertNotIn("import sklearn", source)

    def test_sigmoid_score_identity_and_clipping(self):
        self.assertAlmostEqual(audit.calibrated_score(.8, "afib_score", 1., 0.), .8)
        self.assertAlmostEqual(audit.calibrated_score(0., "afib_score", 1., 0.), 1e-6)
        self.assertAlmostEqual(audit.calibrated_score(1., "afib_score", 1., 0.), 1 - 1e-6)

    def test_margin_has_no_logit_and_negative_slope_is_reconstructed(self):
        self.assertAlmostEqual(audit.calibrated_score(-2., "margin", -1., 0.), 1 / (1 + math.exp(-2)))

    def test_invalid_scores_and_kinds_rejected(self):
        for value, kind in ((float("nan"), "margin"), (float("inf"), "margin"), (-.1, "afib_score"),
                            (1.1, "afib_score"), (.8, "label_only"), (True, "margin")):
            with self.subTest(value=value, kind=kind), self.assertRaises(audit.AuditError):
                audit.calibrated_score(value, kind, 1., 0.)

    def test_sigmoid_stability_at_large_margins(self):
        self.assertEqual(audit.calibrated_score(1000., "margin", 1., 0.), 1.)
        self.assertEqual(audit.calibrated_score(-1000., "margin", 1., 0.), 0.)

    def test_strict_half_threshold_and_zero_weight(self):
        self.assertEqual(audit.aggregate([.5, .9], [1., 0.]), (.5, "N"))
        self.assertEqual(audit.aggregate([math.nextafter(.5, 1.), .9], [1., 0.])[1], "AFIB")

    def test_zero_weight_missing_expert_is_still_unavailable(self):
        self.assertEqual(audit.aggregate([.9, None], [1., 0.]), (None, None))

    def test_bad_weights_are_not_renormalized(self):
        for weights in ((.2, .2), (1.1, -.1), (float("nan"), 1.), (True, 0.)):
            with self.subTest(weights=weights), self.assertRaises(audit.AuditError):
                audit.aggregate([.2, .9], weights)

    def test_v3_preserves_historical_threshold(self):
        score = audit.V3_THRESHOLD
        result = audit.original_v3([math.nextafter(score, 0.), score, score])
        self.assertLessEqual(result[0], score)
        self.assertEqual(result[1], "N")
        self.assertEqual(audit.original_v3([.3] * 3)[1], "AFIB")
        self.assertEqual(audit.aggregate([.3] * 3, [1 / 3] * 3)[1], "N")

    def test_metrics_keep_unavailable_as_class_error(self):
        result = audit.reconstruct_metrics(["N", "N", "AFIB", "AFIB"], ["N", "AFIB", None, "AFIB"])
        self.assertEqual(result["matrix"], [[1, 1, 0], [0, 1, 1]])
        self.assertEqual(result["coverage"], .75)
        self.assertEqual(result["f1_N"], 2 / 3)
        self.assertEqual(result["f1_AFIB"], .5)
        self.assertEqual(result["macro_f1_exact"], [7, 12])
        self.assertEqual(result["FN"], 0)
        self.assertEqual(result["sensitivity_AFIB"], .5)

    def test_monoclass_macro_and_empty_metrics_are_not_invented(self):
        self.assertIsNone(audit.reconstruct_metrics(["N"], ["N"])["macro_f1"])
        self.assertIsNone(audit.reconstruct_metrics([], [])["coverage"])

    def test_brier_denominator_excludes_unavailable_but_coverage_does_not(self):
        result = audit.reconstruct_metrics(["N", "AFIB"], ["N", None], [.25, None])
        self.assertEqual(result["brier"], .0625)
        self.assertEqual(result["brier_n"], 1)
        self.assertEqual(result["coverage"], .5)

    def test_complementarity_includes_regressions_and_missing(self):
        result = audit.reconstruct_complementarity(["N"] * 5, ["AFIB", "N", "AFIB", "N", "N"],
                                                   ["N", "AFIB", "AFIB", "N", None])
        self.assertEqual(result["baseline_error_corrected"], 1)
        self.assertEqual(result["new_candidate_error"], 1)
        self.assertEqual(result["both_wrong"], 1)
        self.assertEqual(result["both_correct"], 1)
        self.assertEqual(result["candidate_unavailable"], 1)

    def test_proportional_weights_use_same_fit_population(self):
        self.assertEqual(audit.proportional_weights(["N", "AFIB"], [[.1, .9], [.9, .1]]), [1., 0.])
        self.assertIsNone(audit.proportional_weights(["N"], [[.1], [.9]]))

    def test_finite_grid_has_prespecified_sizes(self):
        for level, count, size in (("A", 2, 11), ("B", 7, 65), ("C_flat", 13, 119), ("C_hier", 7, 65)):
            with self.subTest(level=level):
                self.assertEqual(len(audit.finite_grid(level, count, [1 / count] * count)), size)

    def test_failed_proportional_does_not_become_uniform(self):
        grid = audit.finite_grid("B", 7, None)
        self.assertIsNone(dict(grid)["proportional"])
        self.assertEqual(sum(weights is None for _, weights in grid), 1 + 3 * 7 + 7)

    def test_rank_uses_exact_rational_and_lexicographic_tie(self):
        matrix = [[4, 1, 0], [2, 3, 0]]
        first = audit.exact_rank(matrix, [1., 0.])
        second = audit.exact_rank(matrix, [0., 1.])
        self.assertIsInstance(first[0], Fraction)
        self.assertGreater(first, second)

    def test_numeric_tolerance_never_weakens_decision_equality(self):
        audit.compare(.5, .5 + 1e-11, tolerance=audit.SCORE_TOLERANCE)
        with self.assertRaises(audit.AuditError):
            audit.compare("N", "AFIB")
        with self.assertRaises(audit.AuditError):
            audit.compare(.5, float("nan"))


class CampaignTampering(unittest.TestCase):
    def setUp(self):
        self.data = example_campaign()

    def run_audit(self):
        return audit.audit_campaign(*self.data, strict_population=False)

    def test_complete_artificial_reconstruction(self):
        result = self.run_audit()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["calibrators"]["completed"], 112)
        self.assertEqual(result["evaluations"], 3)
        self.assertEqual(result["unique_checkpoints"], 13)

    def test_small_fixture_cannot_pass_as_real_1154_cohort(self):
        manifest, cohort = self.data[:2]
        manifest.update(cohort_hash=audit.canonical_hash(cohort), budgets={"calibrator": 112, "proportional": 32, "candidate": 2080},
                        calibration=dict(audit.CALIBRATOR_PARAMETERS), tolerances={"scores": 1e-10, "metrics": 1e-12},
                        base_inferences=0, rules={"cutoff": .5, "operator": ">", "tie": "N"})
        with self.assertRaisesRegex(audit.AuditError, "frozen_population"):
            audit.audit_campaign(*self.data)

    def test_record_reserved_cannot_hide_under_validation(self):
        self.data[1]["supports"][0]["record_id"] = "101"
        with self.assertRaisesRegex(audit.AuditError, "unauthorized_participant"):
            self.run_audit()

    def test_channel_duration_clock_and_split_are_verified(self):
        for field, value in (("channel", "V5"), ("end_tick", 1800), ("clock_id", ""), ("split", "test")):
            self.data = example_campaign()
            self.data[1]["supports"][0][field] = value
            with self.subTest(field=field), self.assertRaises(audit.AuditError):
                self.run_audit()

    def test_duplicate_checkpoint_not_additional_vote(self):
        experts = self.data[0]["experts"]
        experts["C2_42"]["checkpoint_hashes"] = experts["C1_42"]["checkpoint_hashes"][:]
        with self.assertRaisesRegex(audit.AuditError, "duplicate_checkpoint"):
            self.run_audit()

    def test_native_population_cannot_be_shortened_for_one_expert(self):
        self.data[1]["native_scores"]["TCN"].pop("108:0")
        with self.assertRaisesRegex(audit.AuditError, "population_mismatch"):
            self.run_audit()

    def test_v3_native_decision_cannot_use_half_cutoff(self):
        cohort = self.data[1]
        for expert in ("C1_42", "C1_43", "C1_44", "V3"):
            cohort["native_scores"][expert]["108:0"] = .3
        with self.assertRaisesRegex(audit.AuditError, "v3.historical_decision"):
            self.run_audit()

    def test_calibrator_fit_and_evaluation_subjects_cannot_overlap(self):
        self.data[0]["repetitions"][0]["fit_participants"].append("116")
        with self.assertRaisesRegex(audit.AuditError, "participant_leakage"):
            self.run_audit()

    def test_calibrator_fit_support_identity_is_exact(self):
        self.data[2]["P_to_Q/V3"]["fit_support_ids"].append("116:0")
        with self.assertRaisesRegex(audit.AuditError, "calibrator_fit_supports"):
            self.run_audit()

    def test_calibrator_hyperparameters_and_orientation_are_verified(self):
        self.data[2]["P_to_Q/V3"]["parameters"]["C"] = 2.
        with self.assertRaisesRegex(audit.AuditError, "calibrator.parameters"):
            self.run_audit()
        self.data = example_campaign()
        self.data[2]["P_to_Q/V3"]["negative_slope"] = True
        with self.assertRaisesRegex(audit.AuditError, "negative_slope"):
            self.run_audit()

    def test_tampered_score_or_prediction_is_detected(self):
        self.data[3][0]["reported_scores"][0] += .01
        with self.assertRaisesRegex(audit.AuditError, "evaluation.scores"):
            self.run_audit()
        self.data = example_campaign()
        self.data[3][0]["decisions"] = self.data[3][0]["decisions"][:]
        self.data[3][0]["decisions"][0] = "AFIB"
        with self.assertRaisesRegex(audit.AuditError, "evaluation.decisions"):
            self.run_audit()

    def test_tampered_metrics_and_complementarity_are_detected(self):
        self.data[3][0]["metrics"]["macro_f1"] = .99
        with self.assertRaisesRegex(audit.AuditError, "evaluation.metrics"):
            self.run_audit()
        self.data = example_campaign()
        self.data[3][0]["complementarity"]["baseline_error_corrected"] = 1
        with self.assertRaisesRegex(audit.AuditError, "complementarity"):
            self.run_audit()

    def test_missing_per_participant_metric_is_rejected(self):
        self.data[3][0]["per_participant"].pop("217")
        with self.assertRaisesRegex(audit.AuditError, "participant_metrics_missing"):
            self.run_audit()

    def test_wrong_joint_weight_is_rejected_even_with_same_predictions(self):
        self.data[3][2]["weights"] = [0., 1.]
        with self.assertRaisesRegex(audit.AuditError, "joint_selected_on_fit"):
            self.run_audit()

    def test_hierarchy_cannot_double_count_a_checkpoint(self):
        self.data[0]["sets"]["C_hier"]["blocks"]["C1"].append("C1_42")
        with self.assertRaisesRegex(audit.AuditError, "set_members"):
            self.run_audit()

    def test_explicit_weight_order_survives_sorted_json_keys(self):
        manifest, cohort, _, evaluations, _ = self.data
        for spec in manifest["sets"].values():
            spec["block_order"] = list(spec["blocks"])
        cohort["native_scores"]["C2_42"]["116:0"] = .3
        for row in evaluations:
            row["block_order"] = ["V3", "C2"]
            if row["method"] != "joint":
                row["reported_scores"] = list(row["reported_scores"])
                row["reported_scores"][row["ids"].index("116:0")] = .2
        self.data = json.loads(json.dumps(self.data, sort_keys=True))
        self.assertEqual(self.run_audit()["status"], "passed")

    def test_candidate_archive_reconstructs_all_a_grid_rows(self):
        manifest, cohort, calibrators, evaluations, _ = self.data
        manifest = dict(manifest, repetitions=[manifest["repetitions"][0]], sets={"A": manifest["sets"]["A"]})
        rows = [{"id": str(step), "formula": f"({10-step}/10,{step}/10)",
                 "weights": [float(Fraction(10-step, 10)), float(Fraction(step, 10))],
                 "status": "valid", "duplicate_of": None,
                 "metrics": {"matrix": [[3, 0, 0], [0, 1, 0]], "macro_f1": 1., "coverage": 1., "FP": 0, "FN": 0}}
                for step in range(11)]
        candidates = {"P_to_Q": {"A": rows}}
        support_map = {row["id"]: row for row in cohort["supports"]}
        result = audit.audit_candidates(manifest, cohort, support_map, calibrators, evaluations, candidates)
        self.assertEqual(result["evaluated"], 11)
        rows[3]["metrics"]["macro_f1"] = .9
        with self.assertRaisesRegex(audit.AuditError, "candidate.3.macro_f1"):
            audit.audit_candidates(manifest, cohort, support_map, calibrators, evaluations, candidates)

    def test_candidate_off_grid_vector_is_rejected(self):
        manifest, cohort, calibrators, evaluations, _ = self.data
        manifest = dict(manifest, repetitions=[manifest["repetitions"][0]], sets={"A": manifest["sets"]["A"]})
        rows = [{"id": str(step), "formula": "artificial", "weights": [.45, .55], "status": "valid"}
                for step in range(11)]
        with self.assertRaisesRegex(audit.AuditError, "candidate_not_in_frozen_grid"):
            audit.audit_candidates(manifest, cohort, {row["id"]: row for row in cohort["supports"]},
                                   calibrators, evaluations, {"P_to_Q": {"A": rows}})


class DurableEvidence(unittest.TestCase):
    def test_repeated_jobs_and_unfinished_reservations_are_rejected(self):
        job = {"id": "fit1", "kind": "calibrator", "status": "reserved", "cost": 1, "input_hash": "a" * 64}
        with self.assertRaisesRegex(audit.AuditError, "incomplete_reserved"):
            audit.audit_ledger([job])
        with self.assertRaisesRegex(audit.AuditError, "duplicate_ledger"):
            audit.audit_ledger([job, job])

    def test_completed_receipt_result_hash_is_checked(self):
        job = {"id": "fit1", "kind": "calibrator", "status": "completed", "cost": 1,
               "input_hash": "a" * 64, "result": {"coef": 1.}, "result_hash": "b" * 64}
        with self.assertRaisesRegex(audit.AuditError, "result_hash"):
            audit.audit_ledger([job])

    def test_failed_jobs_still_consume_budget(self):
        jobs = [{"id": str(i), "kind": "calibrator", "status": "failed", "cost": 1,
                 "input_hash": "a" * 64, "error": "artificial failure"} for i in range(113)]
        with self.assertRaisesRegex(audit.AuditError, "budget_exceeded"):
            audit.audit_ledger(jobs)

    def test_trained_inference_jobs_not_allowed_in_archive_campaign(self):
        with self.assertRaisesRegex(audit.AuditError, "unauthorized_job_kind"):
            audit.audit_ledger([{"id": "base", "kind": "base_inference"}])

    def test_source_hash_and_path_boundaries(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "artificial.json"
            path.write_text("{}")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(audit.verify_source_hashes({"artificial.json": digest}, root), 1)
            with self.assertRaisesRegex(audit.AuditError, "hash_mismatch"):
                audit.verify_source_hashes({"artificial.json": "a" * 64}, root)
            with self.assertRaisesRegex(audit.AuditError, "outside_repository"):
                audit.verify_source_hashes({"../outside.json": digest}, root)

    def test_durable_input_hash_detects_changed_fit_population(self):
        inputs = {"ids": ["synthetic:1"], "labels": ["N"]}
        job = {"id": "fit1", "kind": "calibrator", "status": "failed", "cost": 1,
               "input_hash": audit.canonical_hash(inputs), "error": "missing class", "metadata": {"inputs": inputs}}
        audit.audit_ledger([job])
        job["metadata"]["inputs"]["ids"] = ["synthetic:2"]
        with self.assertRaisesRegex(audit.AuditError, "ledger_input_hash"):
            audit.audit_ledger([job])


if __name__ == "__main__":
    unittest.main()
