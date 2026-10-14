"""#121: regresiones de salidas, máscaras, soporte y reporte, solo fixtures."""
from contextlib import ExitStack
from collections import Counter
from copy import deepcopy
import json
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np
import wfdb.processing

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src/rhythm"))
from qrs_rr import reporting
from qrs_rr.reporting import validate_automatic_output, validate_mask_rows, AFIB_GROUPS, gate_implementation_contract
from qrs_rr.detector import detect_window, extract_g1, G1_FEATURE_NAMES
from qrs_rr.evaluation import evaluate_qrs, evaluate_rr
from evaluation_guards import digest_json
registration = reporting


def fixture_output(identifier="fixture-a", peaks=(0, 360, 1080, 2160)):
    """Salida completa ficticia; usa solo el extractor G1 puro existente."""
    peaks = list(peaks)
    return {"window_id": identifier, "status": "ok", "peaks": peaks,
            **extract_g1(peaks), "error": None, "warnings": [],
            "learning": {"requested": True, "observed": "succeeded",
                         "learned_init_params": True, "fallback_used": False,
                         "defaults_used": False}}


class AutomaticOutputTest(unittest.TestCase):
    def setUp(self):
        self.guards = ExitStack()
        self.addCleanup(self.guards.close)
        for target in ("builtins.open", "io.open", "os.open", "numpy.load", "socket.socket",
                       "qrs_rr.detector._default_detector_factory"):
            self.guards.enter_context(patch(
                target, side_effect=AssertionError("Fixture C1: E/S o detector real prohibido")))

    def test_complete_valid_output_matches_g1_and_is_idempotent_independent_copy(self):
        output = fixture_output()
        output["warnings"] = [{"category": "RuntimeWarning", "message": "fixture"}]
        before = deepcopy(output)
        checked = validate_automatic_output(output, expected_window_id="fixture-a")
        self.assertEqual(checked, output)
        self.assertIsNot(checked, output)
        self.assertEqual(validate_automatic_output(checked), checked)
        for name in ("peaks", "rr_seconds", "features", "feature_names", "learning", "warnings"):
            self.assertIsNot(checked[name], output[name])
        checked["peaks"][0] = 1
        checked["warnings"][0]["message"] = "changed"
        checked["learning"]["requested"] = False
        self.assertEqual(output, before)

    def test_no_detections_and_one_to_three_peaks_keep_rr_and_insufficient_reason(self):
        for peaks in ([], [0], [0, 360], [0, 360, 1080]):
            with self.subTest(peaks=peaks):
                output = fixture_output(peaks=peaks)
                checked = validate_automatic_output(output)
                self.assertEqual(checked["status"], "ok")
                self.assertFalse(checked["available"])
                self.assertEqual(checked["reason"], "insufficient_rr")
                self.assertEqual(checked["peaks"], peaks)
                self.assertEqual(checked["rr_seconds"], extract_g1(peaks)["rr_seconds"])
                self.assertIsNone(checked["features"])

    def test_fake_detector_success_exception_and_invalid_output_preserve_real_api_schema(self):
        for mode in ("ok", "detector_error", "invalid_output"):
            class FakeDetector:
                def __init__(self, **kwargs):
                    pass

                def detect(self, **kwargs):
                    if mode == "detector_error":
                        raise RuntimeError("Fallo artificial")
                    self.learned_init_params = False
                    self.qrs_inds = ([0, 360, 1080, 2160] if mode == "ok" else [0.0, 360.0])

            with self.subTest(mode=mode):
                output = {"window_id": "fixture-a", **detect_window(
                    np.zeros(3600, dtype=np.float64), detector_factory=FakeDetector)}
                checked = validate_automatic_output(output)
                self.assertEqual(checked, output)
                self.assertEqual(checked["status"], mode)
                self.assertEqual(checked["available"], mode == "ok")
                if mode == "detector_error":
                    self.assertEqual(checked["reason"], "detector_exception")
                    self.assertEqual(checked["error"]["message"], "Fallo artificial")
                    self.assertEqual(checked["learning"]["observed"], "not_observable")
                elif mode == "invalid_output":
                    self.assertEqual(checked["reason"], "invalid_peaks:not_integer")

    def test_auditor_contradictory_error_available_is_rejected_with_and_without_metadata(self):
        bad = fixture_output()
        bad.update(status="detector_error", peaks=None, rr_seconds=None, features=None,
                   available=True, reason=None, error={"type": "FixtureError", "message": "fabricated"})
        with self.assertRaisesRegex(ValueError, "fallo del detector"):
            validate_automatic_output(bad)
        del bad["learning"]
        del bad["warnings"]
        with self.assertRaises(ValueError):
            validate_automatic_output(bad)

    def test_complete_output_rejects_every_missing_field_and_foreign_fields(self):
        original = fixture_output()
        for key in original:
            bad = deepcopy(original)
            del bad[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                validate_automatic_output(bad)
        for key in ("reference_peaks", "target_class", "group_id", "arbitrary"):
            bad = dict(original, **{key: []})
            with self.subTest(extra=key), self.assertRaises(ValueError):
                validate_automatic_output(bad)

    def test_available_output_requires_peaks_rr_and_seven_finite_features(self):
        for field in ("peaks", "rr_seconds", "features"):
            for replacement in (None, []):
                bad = fixture_output()
                bad[field] = replacement
                with self.subTest(field=field, replacement=replacement), self.assertRaises(ValueError):
                    validate_automatic_output(bad)
        for features in ([1.0] * 6, [1.0] * 8, [math.nan] * 7, [math.inf] * 7):
            bad = fixture_output()
            bad["features"] = features
            with self.subTest(features=features), self.assertRaises(ValueError):
                validate_automatic_output(bad)

    def test_schema_feature_names_count_and_order_cannot_change(self):
        original = fixture_output()
        for names in (original["feature_names"][:6], original["feature_names"] + ["mad"],
                      list(reversed(original["feature_names"])), tuple(original["feature_names"]),
                      ["rr_mean_s"] * 7):
            bad = deepcopy(original)
            bad["feature_names"] = names
            with self.subTest(names=names), self.assertRaises(ValueError):
                validate_automatic_output(bad)

    def test_peak_integer_order_domain_and_mixed_bool_coercions_are_rejected(self):
        for peaks in ([False, 360, 1080, 2160], [np.bool_(False), 360, 1080, 2160],
                      [0.0, 360, 1080, 2160], ["0", 360, 1080, 2160],
                      [np.int64(0), 360, 1080, 2160], [0, 360, 360, 2160],
                      [0, 1080, 360, 2160], [-1, 360, 1080, 2160],
                      [0, 360, 1080, 3600], [[0, 360, 1080, 2160]],
                      (0, 360, 1080, 2160), np.array([0, 360, 1080, 2160])):
            bad = fixture_output()
            bad["peaks"] = peaks
            with self.subTest(peaks=repr(peaks)), self.assertRaises(ValueError):
                validate_automatic_output(bad)

    def test_rr_and_features_reject_boolean_strings_numpy_scalars_and_nonfinite(self):
        for field in ("rr_seconds", "features"):
            for value in (True, np.bool_(True), "1", np.float64(1), math.nan, math.inf,
                          -math.inf, 10**400, 1 + 0j):
                bad = fixture_output()
                bad[field][0] = value
                with self.subTest(field=field, value=repr(value)), self.assertRaises(ValueError):
                    validate_automatic_output(bad)
            bad = fixture_output()
            bad[field] = tuple(bad[field])
            with self.subTest(field=field, container="tuple"), self.assertRaises(ValueError):
                validate_automatic_output(bad)

    def test_rr_and_features_must_equal_recomputed_values_without_hidden_tolerance(self):
        for field in ("rr_seconds", "features"):
            bad = fixture_output()
            bad[field][0] = math.nextafter(bad[field][0], math.inf)
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_automatic_output(bad)
        bad = fixture_output()
        bad["peaks"][-1] += 1
        with self.assertRaises(ValueError):
            validate_automatic_output(bad)

    def test_status_error_reason_and_availability_contradictions_are_rejected(self):
        changes = (
            {"status": "unknown"}, {"status": True}, {"available": 1}, {"available": "true"},
            {"error": {"type": "FixtureError", "message": "fabricated"}},
            {"available": True, "reason": "insufficient_rr"},
            {"available": False, "reason": None}, {"available": False, "reason": " "},
            {"available": False, "reason": "insufficient_rr"},
        )
        for change in changes:
            bad = fixture_output()
            bad.update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_automatic_output(bad)
        bad = fixture_output(peaks=[0, 360])
        bad["reason"] = "detector_exception"
        with self.assertRaises(ValueError):
            validate_automatic_output(bad)

    def test_legitimate_error_null_payload_preserved_and_invalid_reason_rejected(self):
        bad = fixture_output()
        bad.update(status="detector_error", available=False, reason="detector_exception",
                   peaks=None, rr_seconds=None, features=None,
                   error={"type": "RuntimeError", "message": ""})
        self.assertEqual(validate_automatic_output(bad), bad)
        for change in ({"error": None}, {"reason": "insufficient_rr"}, {"peaks": []},
                       {"rr_seconds": []}, {"features": [0.0] * 7},
                       {"error": {"type": True, "message": "fixture"}},
                       {"error": {"type": "RuntimeError", "message": 1}}):
            output = dict(bad, **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_automatic_output(output)

    def test_invalid_detector_output_requires_matching_error_and_reason(self):
        original = fixture_output()
        original.update(status="invalid_output", available=False, reason="invalid_peaks:boolean",
                        peaks=None, rr_seconds=None, features=None,
                        error={"type": "InvalidDetectorOutput", "message": "boolean"})
        self.assertEqual(validate_automatic_output(original), original)
        for change in ({"reason": "invalid_peaks:not_integer"},
                       {"error": {"type": "RuntimeError", "message": "boolean"}},
                       {"error": {"type": "InvalidDetectorOutput", "message": "invented"}}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_automatic_output(dict(original, **change))

    def test_window_id_must_be_nonempty_and_match_expected_id(self):
        for identifier in ("", " ", " a", "a ", None, 1, True):
            bad = fixture_output()
            bad["window_id"] = identifier
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                validate_automatic_output(bad)
        with self.assertRaises(ValueError):
            validate_automatic_output(fixture_output(), expected_window_id="fixture-b")

    def test_learning_metadata_matches_observed_state_including_disabled_learning(self):
        for requested in (True, False):
            for learned in (True, False, None):
                output = fixture_output()
                observed = ("disabled" if not requested else "succeeded" if learned is True
                            else "failed" if learned is False else "not_observable")
                output["learning"] = {
                    "requested": requested, "learned_init_params": learned, "observed": observed,
                    "fallback_used": False if not requested else (not learned if learned is not None else None),
                    "defaults_used": None if learned is None else not learned,
                }
                with self.subTest(requested=requested, learned=learned):
                    self.assertEqual(validate_automatic_output(output), output)

    def test_learning_and_warning_coercions_or_contradictions_are_rejected(self):
        for field, value in (("requested", 1), ("learned_init_params", 1),
                             ("observed", "failed"), ("fallback_used", 0), ("defaults_used", 0)):
            output = fixture_output()
            output["learning"][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                validate_automatic_output(output)
        for warnings in (None, {}, ["warning"], [{"category": "Warning"}],
                         [{"category": True, "message": "fixture"}],
                         [{"category": "Warning", "message": 1}],
                         [{"category": "Warning", "message": "fixture", "extra": 0}]):
            output = fixture_output()
            output["warnings"] = warnings
            with self.subTest(warnings=warnings), self.assertRaises(ValueError):
                validate_automatic_output(output)


class DerivedMaskTest(unittest.TestCase):
    def test_derived_mask_needs_no_detector_features_and_returns_independent_copy(self):
        rows = [{"window_id": "a", "available": True, "reason": None},
                {"window_id": "b", "available": False, "reason": "insufficient_rr"}]
        checked = validate_mask_rows(["a", "b"], rows)
        self.assertEqual(checked, rows)
        self.assertEqual(validate_mask_rows(["a", "b"], checked), checked)
        self.assertIsNot(checked[0], rows[0])
        checked[0]["available"] = False
        self.assertTrue(rows[0]["available"])
        with self.assertRaises(ValueError):
            validate_automatic_output(rows[0])

    def test_mask_alignment_duplicate_ids_missing_rows_and_bad_structures_rejected(self):
        rows = [{"window_id": "a", "available": True, "reason": None},
                {"window_id": "b", "available": False, "reason": "detector_exception"}]
        for ids, values in ((["a", "a"], rows), (["b", "a"], rows), (["a"], rows),
                            (["a", "b"], rows[:1]), ("a", rows), (["a", "b"], {}),
                            (["a", "b"], [None, rows[1]]), ([" a", "b"], rows),
                            (None, rows), (["a", "b"], None)):
            with self.subTest(ids=ids, rows=values), self.assertRaises(ValueError):
                validate_mask_rows(ids, values)

    def test_mask_boolean_and_reason_contradictions_are_rejected(self):
        for changes in ({"available": 1}, {"available": "true"}, {"reason": "failure"},
                        {"available": False}, {"available": False, "reason": ""},
                        {"available": False, "reason": True}, {"peaks": []}):
            row = {"window_id": "a", "available": True, "reason": None, **changes}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_mask_rows(["a"], [row])

    def test_empty_mask_is_valid_without_artificial_data_or_detector_calls(self):
        self.assertEqual(validate_mask_rows([], []), [])


def fixture_mask(identifier, *, available=True):
    return {"window_id": identifier, "available": available,
            "reason": None if available else "insufficient_rr"}


class ProposedGateTest(unittest.TestCase):
    def test_small_afib_group_loss_vetoes_support_despite_global_coverage(self):
        groups = {"train": ["201_202", "210", "222"], "validation": ["203", "217"]}
        populations, masks = {}, {}
        for split, subjects in groups.items():
            rows = [{"window_id": f"{split}_{g}_{c}_{i}", "split": split,
                     "group_id": "mitdb_subject_" + g, "target_class": c}
                    for g in subjects for c in (0, 1) for i in range(2)]
            populations[split] = rows
            masks[split] = [fixture_mask(r["window_id"]) for r in rows]
        first = registration.availability_support_report(populations, masks)
        self.assertEqual(first["train"]["support_state"], "PASS")
        for row in masks["train"]:
            if row["window_id"] == "train_222_1_0":
                row.update(available=False, reason="insufficient_rr")
        second = registration.availability_support_report(populations, masks)
        self.assertEqual(second["train"]["required_afib_available"]["mitdb_subject_222"], 1)
        self.assertEqual(second["train"]["support_state"], "FAIL")

    def test_relative_rr_error_gate_adds_requirement_beyond_peak_matching(self):
        from qrs_rr.evaluation import evaluate_qrs, evaluate_rr
        reference = [100, 280, 460, 640, 820]
        detected = [100, 300, 440, 660, 800]
        qrs = evaluate_qrs(reference, detected)
        self.assertEqual((qrs["FP"], qrs["FN"]), (0, 0))
        rr = evaluate_rr(reference, detected, qrs["matches"])
        gate = registration.quality_stratum_report([qrs], [rr])
        self.assertEqual(gate["state"], "FAIL")
        states = {row["id"]: row["state"] for row in gate["criteria"]}
        self.assertEqual(states["events_per_delta_budget"], "PASS")
        self.assertEqual(states["mean_relative_rr_error"], "FAIL")

    def test_perfect_fixture_passes_but_empty_rr_is_not_evaluable(self):
        from qrs_rr.evaluation import evaluate_qrs, evaluate_rr
        peaks = [100, 460, 820, 1180]
        qrs = evaluate_qrs(peaks, peaks)
        rr = evaluate_rr(peaks, peaks, qrs["matches"])
        self.assertEqual(registration.quality_stratum_report([qrs], [rr])["state"], "PASS")
        empty = evaluate_qrs([], [])
        self.assertEqual(registration.quality_stratum_report([empty], [evaluate_rr([], [], [])])["state"], "NOT_EVALUABLE")
        self.assertEqual(registration.quality_stratum_report([None], [None])["state"], "NOT_EVALUABLE")


HASH = "a" * 64


PEAKS = [100, 280, 460, 640, 820]


def automatic(identifier, peaks=None, *, fallback=False, failed=False):
    learned = not fallback if fallback is not None else None
    learning = {"requested": True,
                "observed": "not_observable" if learned is None else "succeeded" if learned else "failed",
                "learned_init_params": learned, "fallback_used": fallback,
                "defaults_used": None if learned is None else not learned}
    if failed:
        return {"window_id": identifier, "status": "detector_error", "peaks": None,
                "rr_seconds": None, "features": None, "feature_names": list(G1_FEATURE_NAMES),
                "available": False, "reason": "detector_exception",
                "error": {"type": "FixtureError", "message": "invented failure"},
                "learning": learning, "warnings": []}
    peaks = PEAKS if peaks is None else peaks
    return dict(extract_g1(peaks), window_id=identifier, status="ok", peaks=list(peaks),
                error=None, learning=learning, warnings=[])


def seal_population(proposal, populations):
    proposal["population"], proposal["original_support_by_group_class"] = {}, {}
    for split, rows in populations.items():
        proposal["population"][split] = {
            "windows": len(rows), "window_ids_sha256": digest_json([r["window_id"] for r in rows]),
            "by_class": dict(Counter(str(r["target_class"]) for r in rows)),
            "groups": len({r["group_id"] for r in rows})}
        counts = Counter((r["group_id"], r["target_class"]) for r in rows)
        proposal["original_support_by_group_class"][split] = [
            {"group_id": g, "class": c, "windows": n} for (g, c), n in sorted(counts.items())]
    return proposal


def fixture():
    proposal = {"config_hash": "b" * 64, "scientific_plan_sha256": HASH,
                "gate": {"quality_strata": gate_implementation_contract()["quality_strata"]}}
    populations, outputs, evaluations = {}, {}, {}
    for split in reporting.SPLITS:
        populations[split], outputs[split] = [], []
        for group in AFIB_GROUPS[split]:
            for label in (0, 1):
                for index in range(2):
                    identifier = f"fixture_{split}_{group}_{label}_{index}"
                    row = {"window_id": identifier, "split": split, "group_id": group,
                           "target_class": label, "record_id": "invented_" + group,
                           "start_sample": (label * 2 + index) * 3600,
                           "end_sample": (label * 2 + index + 1) * 3600}
                    populations[split].append(row)
                    outputs[split].append(automatic(identifier))
                    evaluations[identifier] = evaluation(row)
    seal_population(proposal, populations)
    return proposal, populations, outputs, evaluations


def evaluation(row, reference=None, detected=None):
    reference = PEAKS if reference is None else reference
    detected = PEAKS if detected is None else detected
    identity = {k: row[k] for k in ("window_id", "record_id", "start_sample", "end_sample")}
    identity["configuration_sha256"] = HASH
    qrs = evaluate_qrs(reference, detected, window_identity=identity)
    rr = evaluate_rr(reference, detected, qrs["matches"], window_identity=identity)
    return {"qrs": qrs, "rr": rr, "reason": None}


class CampaignReportingTests(unittest.TestCase):
    def test_all_original_strata_are_evaluated_and_pass_never_enables_global_g1(self):
        args = fixture()
        before = deepcopy(args)
        with patch.object(reporting, "quality_stratum_report", wraps=reporting.quality_stratum_report) as gate:
            report = reporting.build_campaign_report(*args)
        self.assertEqual(args, before)
        self.assertEqual(report["gate"], {"state": "PASS", "quality_state": "PASS",
                         "availability_state": "PASS", "support_state": "PASS", "g1_global_enabled": False})
        self.assertEqual(report["mode"], "software_fixtures_only")
        self.assertEqual({name: len(rows) for name, rows in report["quality"].items()},
                         {"split": 2, "split_rhythm_class": 4, "split_group": 5,
                          "split_group_rhythm_class": 10})
        self.assertEqual(gate.call_count, 21)
        for name, cells in report["quality"].items():
            covered = [identifier for cell in cells for identifier in cell["window_ids"]]
            self.assertEqual(set(covered), set(args[3]), name)
            self.assertEqual(len(covered), len(args[3]), name)
            for cell in cells:
                self.assertEqual(cell["report"]["state"], "PASS")
        payload = {k: v for k, v in report.items() if k != "report_sha256"}
        self.assertEqual(report["report_sha256"], digest_json(payload))
        self.assertEqual(report, reporting.build_campaign_report(*args))
        json.dumps(report, allow_nan=False)

    def test_successful_but_insufficient_g1_still_has_qrs_quality(self):
        proposal, populations, outputs, evaluations = fixture()
        row = populations["train"][0]
        outputs["train"][0] = automatic(row["window_id"], PEAKS[:3])
        evaluations[row["window_id"]] = evaluation(row, PEAKS[:3], PEAKS[:3])
        report = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        self.assertEqual(report["gate"]["quality_state"], "PASS")
        self.assertEqual(report["gate"]["availability_state"], "FAIL")
        self.assertEqual(report["gate"]["state"], "FAIL")
        self.assertFalse(report["windows"][0]["available"])
        self.assertEqual(report["windows"][0]["qrs"]["TP"], 3)

    def test_detector_error_remains_null_and_all_original_strata_remain_present(self):
        proposal, populations, outputs, evaluations = fixture()
        identifier = populations["train"][0]["window_id"]
        outputs["train"][0] = automatic(identifier, failed=True, fallback=None)
        evaluations[identifier] = {"qrs": None, "rr": None, "reason": "automatic_detector_error"}
        report = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        self.assertEqual(report["gate"]["state"], "NOT_EVALUABLE")
        self.assertEqual(report["gate"]["quality_state"], "NOT_EVALUABLE")
        row = report["windows"][0]
        self.assertIsNone(row["qrs"])
        self.assertIsNone(row["rr"])
        self.assertEqual(row["reference_reason"], "automatic_detector_error")
        self.assertEqual(row["expected_identity"]["window_id"], identifier)
        overall = report["qrs_aggregate"]["overall"]
        self.assertEqual(overall["failed_window_count"], 1)
        self.assertEqual(overall["no_detections_window_count"], 0)
        self.assertEqual(overall["FN"], 0)
        self.assertEqual(overall["fallback_unknown_window_count"], 1)
        for cells in report["quality"].values():
            cell = next(c for c in cells if identifier in c["window_ids"])
            self.assertEqual(cell["report"]["state"], "NOT_EVALUABLE")

    def test_reference_failure_preserves_automatic_mask_and_is_not_evaluable(self):
        proposal, populations, outputs, evaluations = fixture()
        identifier = populations["validation"][0]["window_id"]
        baseline = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        evaluations[identifier] = {"qrs": None, "rr": None, "reason": "unknown_reference_symbol:fixture"}
        failed = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        self.assertEqual(failed["masks"], baseline["masks"])
        self.assertEqual(failed["automatic_outputs_sha256"], baseline["automatic_outputs_sha256"])
        self.assertEqual(failed["gate"]["state"], "NOT_EVALUABLE")

    def test_empty_success_is_no_detection_but_is_not_evaluable_when_required_rr_na(self):
        proposal, populations, outputs, evaluations = fixture()
        row = populations["train"][0]
        outputs["train"][0] = automatic(row["window_id"], [])
        evaluations[row["window_id"]] = evaluation(row, [], [])
        report = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        self.assertEqual(report["qrs_aggregate"]["overall"]["no_detections_window_count"], 1)
        self.assertEqual(report["qrs_aggregate"]["overall"]["failed_window_count"], 0)
        cell = next(c for c in report["quality"]["split_group_rhythm_class"]
                    if row["window_id"] in c["window_ids"])
        # Otra ventana válida puede aportar los denominadores del estrato.
        self.assertEqual(cell["report"]["state"], "PASS")
        # Al vaciar también la otra ventana original de la celda, el NA veta.
        other = populations["train"][1]
        outputs["train"][1] = automatic(other["window_id"], [])
        evaluations[other["window_id"]] = evaluation(other, [], [])
        report = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        self.assertEqual(report["gate"]["quality_state"], "NOT_EVALUABLE")
        self.assertEqual(report["gate"]["state"], "NOT_EVALUABLE")

    def test_fallback_counts_are_observations_and_do_not_replace_quality(self):
        proposal, populations, outputs, evaluations = fixture()
        outputs["train"][0] = automatic(populations["train"][0]["window_id"], fallback=True)
        outputs["validation"][0] = automatic(populations["validation"][0]["window_id"], fallback=None)
        report = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        self.assertEqual(report["gate"]["state"], "PASS")
        self.assertEqual(report["qrs_aggregate"]["overall"]["fallback_window_count"], 1)
        self.assertEqual(report["qrs_aggregate"]["overall"]["fallback_unknown_window_count"], 1)
        self.assertTrue(any(r["fallback_window_count"] == 1 for r in report["qrs_aggregate"]["by_group"]))

    def test_small_original_cell_vetoes_quality_even_with_good_split_aggregate(self):
        proposal, populations, outputs, evaluations = fixture()
        # Añadir ventanas de otro grupo conserva un estrato pequeño original.
        base = populations["train"][-1]
        for index in range(40):
            row = dict(base, window_id=f"fixture_extra_{index}", target_class=0,
                       start_sample=(index + 10) * 3600, end_sample=(index + 11) * 3600)
            populations["train"].append(row)
            outputs["train"].append(automatic(row["window_id"]))
        # Volver a construir el mapping en el orden train seguido de validation.
        evaluations = {r["window_id"]: evaluation(r) for rows in populations.values() for r in rows}
        seal_population(proposal, populations)
        row = populations["train"][0]
        shifted = [100, 300, 440, 660, 800]
        outputs["train"][0] = automatic(row["window_id"], shifted)
        evaluations[row["window_id"]] = evaluation(row, PEAKS, shifted)
        report = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        split = next(c for c in report["quality"]["split"] if c["stratum"]["split"] == "train")
        self.assertEqual(split["report"]["state"], "PASS")
        tiny = next(c for c in report["quality"]["split_group_rhythm_class"]
                    if row["window_id"] in c["window_ids"])
        self.assertEqual(tiny["report"]["state"], "FAIL")
        self.assertEqual(report["gate"]["state"], "FAIL")

    def test_original_afib_support_veto_survives_passing_availability_and_quality(self):
        proposal, populations, outputs, _ = fixture()
        base = populations["train"][2]
        for index in range(100):
            row = dict(base, window_id=f"fixture_afib_extra_{index}",
                       start_sample=(index + 10) * 3600, end_sample=(index + 11) * 3600)
            populations["train"].append(row)
            outputs["train"].append(automatic(row["window_id"]))
        evaluations = {r["window_id"]: evaluation(r) for rows in populations.values() for r in rows}
        seal_population(proposal, populations)
        index = next(i for i, r in enumerate(populations["train"])
                     if r["group_id"] == "mitdb_subject_222" and r["target_class"] == 1)
        row = populations["train"][index]
        outputs["train"][index] = automatic(row["window_id"], PEAKS[:3])
        evaluations[row["window_id"]] = evaluation(row, PEAKS[:3], PEAKS[:3])
        report = reporting.build_campaign_report(proposal, populations, outputs, evaluations)
        self.assertEqual(report["gate"]["quality_state"], "PASS")
        self.assertEqual(report["gate"]["availability_state"], "PASS")
        self.assertEqual(report["gate"]["support_state"], "FAIL")
        self.assertEqual(report["gate"]["state"], "FAIL")
        support = report["availability_support"]["train"]
        self.assertEqual(support["required_afib_available"]["mitdb_subject_222"], 1)
        self.assertEqual(next(c for c in support["by_group_class"]
                             if c["group_id"] == "mitdb_subject_222" and c["target_class"] == 1),
                         {"group_id": "mitdb_subject_222", "target_class": 1, "original": 2, "available": 1})

    def test_population_omission_duplicate_reorder_or_changed_stratum_is_rejected(self):
        def mutate_omitted(args):
            args[1]["train"].pop()

        def mutate_duplicate(args):
            args[1]["train"][1] = deepcopy(args[1]["train"][0])

        def mutate_reorder(args):
            args[1]["train"].reverse()

        def mutate_stratum(args):
            args[1]["train"][0]["group_id"] = "invented_other_group"

        def mutate_split(args):
            args[1]["test"] = args[1].pop("validation")

        for mutate in (mutate_omitted, mutate_duplicate, mutate_reorder, mutate_stratum, mutate_split):
            args = fixture()
            mutate(args)
            with self.subTest(mutate=mutate.__name__), self.assertRaises(ValueError):
                reporting.build_campaign_report(*args)

    def test_outputs_and_evaluations_require_exact_complete_population_order(self):
        for source in ("outputs", "references"):
            for variation in ("missing", "extra", "order"):
                proposal, populations, outputs, evaluations = fixture()
                if source == "outputs":
                    if variation == "missing":
                        outputs["train"].pop()
                    elif variation == "extra":
                        outputs["train"].append(automatic("invented_extra"))
                    else:
                        outputs["train"].reverse()
                elif variation == "missing":
                    evaluations.pop(next(iter(evaluations)))
                elif variation == "extra":
                    evaluations["invented_extra"] = {"qrs": None, "rr": None, "reason": "extra"}
                else:
                    evaluations = dict(reversed(list(evaluations.items())))
                with self.subTest(source=source, variation=variation), self.assertRaises(ValueError):
                    reporting.build_campaign_report(proposal, populations, outputs, evaluations)

    def test_mixed_configuration_wrong_window_or_changed_detected_peaks_rejected(self):
        for key in ("configuration_sha256", "window_id", "record_id", "start_sample", "peaks"):
            proposal, populations, outputs, evaluations = fixture()
            row = populations["train"][0]
            identity = {k: row[k] for k in ("window_id", "record_id", "start_sample", "end_sample")}
            identity["configuration_sha256"] = HASH
            reference, detected = PEAKS, PEAKS
            if key == "peaks":
                detected = [p + 1 for p in PEAKS]
            elif key == "start_sample":
                identity["start_sample"] += 3600
                identity["end_sample"] += 3600
            else:
                identity[key] = "c" * 64 if key == "configuration_sha256" else "invented_other"
            qrs = evaluate_qrs(reference, detected, window_identity=identity)
            rr = evaluate_rr(reference, detected, qrs["matches"], window_identity=identity)
            evaluations[row["window_id"]] = {"qrs": qrs, "rr": rr, "reason": None}
            with self.subTest(key=key), self.assertRaises(ValueError):
                reporting.build_campaign_report(proposal, populations, outputs, evaluations)

    def test_half_reference_invalid_failure_and_evaluation_on_detector_error_rejected(self):
        for variation in ("half", "missing_reason", "success_reason", "detector_error"):
            proposal, populations, outputs, evaluations = fixture()
            identifier = populations["train"][0]["window_id"]
            if variation == "half":
                evaluations[identifier]["rr"] = None
            elif variation == "missing_reason":
                evaluations[identifier] = {"qrs": None, "rr": None, "reason": None}
            elif variation == "success_reason":
                evaluations[identifier]["reason"] = "contradictory"
            else:
                outputs["train"][0] = automatic(identifier, failed=True)
            with self.subTest(variation=variation), self.assertRaises(ValueError):
                reporting.build_campaign_report(proposal, populations, outputs, evaluations)

    def test_corrupted_persisted_evaluation_and_automatic_output_are_technical_errors(self):
        for source in ("evaluation", "output"):
            proposal, populations, outputs, evaluations = fixture()
            if source == "evaluation":
                evaluations[populations["train"][0]["window_id"]]["rr"]["comparable_count"] += 1
            else:
                outputs["train"][0]["features"][0] += .01
            with self.subTest(source=source), self.assertRaises(ValueError):
                reporting.build_campaign_report(proposal, populations, outputs, evaluations)

    def test_no_io_detector_or_ledger_calls_and_explicit_mode_label(self):
        args = fixture()
        with patch("builtins.open", side_effect=AssertionError("No I/O")), \
                patch("wfdb.rdann", side_effect=AssertionError("No annotations")), \
                patch("wfdb.processing.XQRS.detect", side_effect=AssertionError("No detector")):
            report = reporting.build_campaign_report(*args, mode="authorized_development_campaign")
        self.assertEqual(report["mode"], "authorized_development_campaign")
        self.assertFalse(report["gate"]["g1_global_enabled"])
        with self.assertRaises(ValueError):
            reporting.build_campaign_report(*args, mode="unknown")
        args[0]["gate"]["quality_strata"].pop()
        with self.assertRaisesRegex(ValueError, "estratos"):
            reporting.build_campaign_report(*args)


if __name__ == "__main__":
    unittest.main()
