"""Regresiones de informes y corrección con historia completamente inventada.

Comprueban soporte, máscaras, interrupciones, integridad y recuperación
sin ejecutar detectores ni reservar configuraciones científicas.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))

from contextlib import ExitStack
from collections import Counter
from copy import deepcopy
import json
import math
import unittest
from unittest.mock import patch
import numpy as np
import wfdb.processing
import qrs_reporting as reporting
from qrs_reporting import validate_automatic_output, validate_mask_rows, AFIB_GROUPS, gate_implementation_contract
from xqrs_rr import detect_window, extract_g1, G1_FEATURE_NAMES
from qrs_metrics import evaluate_qrs, evaluate_rr
from evaluation_guards import digest_json
import hashlib
import os
import subprocess
import struct
import tempfile
from unittest.mock import Mock, patch
import qrs_rr as history
import qrs_references as references
import qrs_rr as workflow
from qrs_rr_fixtures import (
    ORIGINAL_DIRECTORY, annotation_bytes, in_memory_fixture, make_fixture,
    reference_loader, automatic as fixture_automatic, PEAKS as FIXTURE_PEAKS, PLAN_HASH,
)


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
                       "xqrs_rr._default_detector_factory"):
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
        from qrs_metrics import evaluate_qrs, evaluate_rr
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
        from qrs_metrics import evaluate_qrs, evaluate_rr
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


IMPLEMENTATION = "c" * 64
CLI = ROOT / "ml/src/rhythm/qrs_rr.py"


def fingerprints(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(root).rglob("*")) if path.is_file()}


def run_pure(args, loader=reference_loader, affected=None):
    proposal, populations, outputs, entries = args
    ids = [identifier for identifier, entry in entries.items()
           if entry["evaluation"]["qrs"] is None] if affected is None else affected
    return workflow.run_reference_reevaluation(
        proposal, populations, outputs, entries, affected_ids=ids,
        reference_loader=loader)


class PureCorrectionTests(unittest.TestCase):
    def test_only_three_historical_na_are_read_and_two_evaluations_reused_verbatim(self):
        args = in_memory_fixture()
        before = deepcopy(args)
        loaded = []
        def loader(row):
            loaded.append(row["record_id"])
            return reference_loader(row)
        with patch("xqrs_rr.detect_window", side_effect=AssertionError("No detector")), \
                patch("attempt_ledger.AttemptLedger.reserve", side_effect=AssertionError("No reserve")):
            result = run_pure(args, loader)
        self.assertEqual(loaded, ["208", "210", "203"])
        self.assertEqual(result["counts"], {"population": 5, "reused": 2,
            "reevaluated": 3, "reference_evaluated": 5, "reference_not_evaluable": 0})
        self.assertEqual(args, before)
        for identifier, entry in args[3].items():
            if entry["evaluation"]["qrs"] is not None:
                self.assertEqual(result["evaluations_by_id"][identifier], entry)
        self.assertFalse(result["g1_enabled"])
        # El fixture carece deliberadamente del soporte AFIB real requerido.
        self.assertEqual(result["report"]["gate"]["support_state"], "NOT_EVALUABLE")
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")

    def test_partition_changes_are_rejected_before_any_reference_read(self):
        args = in_memory_fixture()
        affected = [k for k, entry in args[3].items() if entry["evaluation"]["qrs"] is None]
        for changed in (affected[:-1], list(reversed(affected)), affected + affected[:1]):
            with self.subTest(changed=changed), \
                    patch("qrs_rr_fixtures.reference_loader", side_effect=AssertionError("Forbidden read")):
                with self.assertRaises(ValueError):
                    run_pure(args, lambda row: self.fail("read before validation"), changed)

    def test_typed_difficult_reference_stays_na_without_mask_or_cost_selection(self):
        args = in_memory_fixture()
        original = reporting.build_campaign_report(args[0], args[1], args[2],
            {k: entry["evaluation"] for k, entry in args[3].items()})
        def loader(row):
            if row["record_id"] == "210":
                raise references.ReferenceNotEvaluable("unknown_reference_symbol", detail="fixture")
            return reference_loader(row)
        result = run_pure(args, loader)
        self.assertEqual(result["counts"]["reference_not_evaluable"], 1)
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")
        self.assertEqual(result["report"]["masks"], original["masks"])
        self.assertEqual(result["report"]["automatic_outputs_sha256"], original["automatic_outputs_sha256"])

    def test_io_identity_and_evaluation_errors_are_technical_not_na(self):
        for error in (OSError("fixture I/O"), PermissionError("fixture authorization"),
                      ValueError("fixture clock"), RuntimeError("fixture evaluation")):
            def loader(row, error=error):
                raise error
            with self.subTest(error=type(error).__name__), self.assertRaises(type(error)):
                run_pure(in_memory_fixture(), loader)

    def test_interruption_propagates_and_does_not_mutate_original_inputs(self):
        args = in_memory_fixture()
        before = deepcopy(args)
        def interrupted(row):
            raise KeyboardInterrupt("fixture interruption")
        with self.assertRaises(KeyboardInterrupt):
            run_pure(args, interrupted)
        self.assertEqual(args, before)

    def test_mutated_inputs_are_rejected_even_when_loader_returns_valid_reference(self):
        args = in_memory_fixture()
        def loader(row):
            args[0]["unexpected_mutation"] = True
            return reference_loader(row)
        with self.assertRaises(ValueError):
            run_pure(args, loader)

    def test_corrupt_reused_evaluation_fails_before_reference_or_new_detector(self):
        args = in_memory_fixture()
        args[3][next(iter(args[3]))]["evaluation"]["qrs"]["TP"] += 1
        with self.assertRaises(ValueError):
            run_pure(args, lambda row: self.fail("reference on corrupt history"))

    def test_num_sub_candidate_and_cropped_reference_are_integrated(self):
        decoded = references.decode_reference_bytes(annotation_bytes(), "208")
        self.assertEqual(decoded["samples"], [0, 360, 720, 1080, 1440])
        args = in_memory_fixture()
        def loader(row):
            return dict(decoded, record_id=row["record_id"])
        self.assertEqual(run_pure(args, loader)["counts"]["reference_evaluated"], 5)


class PersistedHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="issue121_compact_fixture_")
        self.root = Path(self.temporary.name)
        self.config, self.proposal, self.populations, self.inventory = make_fixture(self.root)

    def tearDown(self):
        self.temporary.cleanup()

    def test_historical_qrs_cost_schema_is_preserved_without_generic_conversion_or_measurement(self):
        policy = {"policy_sha256": "e" * 64,
                  "selected_window_ids": ["invented-cost-1", "invented-cost-2"]}
        proposal = {"environment": {"python_version": "invented"},
                    "resources": {"compute_backend": "cpu", "cpu_threads": 1}}
        record = {"schema_version": "rhythm_qrs_rr_cost/1.0.0",
            "policy_ref": policy["policy_sha256"],
            "window_ids": policy["selected_window_ids"][:],
            "status": "MEASURED", "session_status": "FINISHED", "batch_size": 1,
            "warmups_completed": 10,
            "warmup_observations": [{"fixture_warmup": i} for i in range(10)],
            "observations": [{"window_id": value} for value in policy["selected_window_ids"]],
            "environment": deepcopy(proposal["environment"]),
            "resources_limits": deepcopy(proposal["resources"]),
            "median_seconds": 123.456, "p95_seconds": 234.567}
        before = deepcopy(record)
        with patch("cost_protocol.elapsed_seconds", side_effect=AssertionError("No new timings")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("No real cost data")):
            self.assertIs(history.validate_historical_cost_record(record, policy, proposal), record)
            self.assertEqual(record, before)
            for changed in (
                    {"schema_version": "rhythm_cost_record/1.1.0"},
                    {"policy_ref": "f" * 64}, {"window_ids": list(reversed(record["window_ids"]))},
                    {"warmups_completed": 9}, {"warmup_observations": []},
                    {"status": "NOT_MEASURED"}, {"session_status": "ACTIVE"},
                    {"observations": list(reversed(record["observations"]))}):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    history.validate_historical_cost_record(dict(record, **changed), policy, proposal)
        self.assertEqual(record, before)

    def test_read_only_loading_opens_no_annotations_or_gate_and_preserves_bytes(self):
        before = fingerprints(self.root)
        original_open = Path.open
        def guarded(path, *args, **kwargs):
            if path.suffix in (".atr", ".dat", ".npy"):
                self.fail("Annotation/signal opened during read-only history validation")
            return original_open(path, *args, **kwargs)
        with patch.object(Path, "open", guarded), \
                patch.object(reporting, "build_campaign_report", side_effect=AssertionError("No new gate")):
            bundle = history.load_history(self.root, self.config)
        self.assertEqual(fingerprints(self.root), before)
        self.assertEqual(len(bundle["affected_ids"]), 3)
        self.assertEqual(sum(map(len, bundle["automatic_outputs_by_split"].values())), 5)
        self.assertEqual(bundle["original_report"]["gate"]["state"], "NOT_EVALUABLE")

    def test_tampered_automatic_bytes_are_rejected(self):
        identifier = self.populations["train"][0]["window_id"]
        path = self.root / ORIGINAL_DIRECTORY / "automatic" / (digest_json(identifier) + ".json")
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises((ValueError, PermissionError)):
            history.load_history(self.root, self.config)

    def test_authority_path_outside_package_is_rejected_before_open(self):
        self.config["approved_design_ref"]["path"] = "../outside_design.json"
        with self.assertRaises((ValueError, PermissionError)):
            history.load_history(self.root, self.config)

    def test_reference_allowlist_rejects_test_signals_traversal_and_symlinks(self):
        reader = history.QRSDevelopmentReader(self.root, self.config["allowed_annotations"])
        for relative, split, kind in (
                ("ml/data/raw/mitbih_original/1.0.0/101.atr", "test", "beat_reference"),
                ("ml/data/raw/mitbih_original/1.0.0/208.dat", "train", "signal"),
                ("../outside.atr", "train", "beat_reference"),
                ("ml/data/raw/mitbih_original/1.0.0/208.atr", "validation", "beat_reference")):
            with self.subTest(relative=relative, split=split), \
                    patch.object(Path, "read_bytes", side_effect=AssertionError("Rejected before read")):
                with self.assertRaises((PermissionError, ValueError)):
                    reader.read_bytes(relative, split=split, kind=kind)
        relative = "ml/data/raw/mitbih_original/1.0.0/208.atr"
        path = self.root / relative
        payload = path.read_bytes()
        target = self.root / "invented_annotation_target"
        target.write_bytes(payload)
        path.unlink()
        path.symlink_to(target)
        with self.assertRaises((PermissionError, ValueError)):
            reader.read_bytes(relative, split="train", kind="beat_reference")

    def test_persistence_is_separate_authorized_once_and_preserves_historical_costs(self):
        bundle = history.load_history(self.root, self.config)
        before = fingerprints(self.root)
        destination = self.root / self.config["destination"]
        loader = references.CandidateDevelopmentReferenceLoader(
            history.QRSDevelopmentReader(self.root, self.config["allowed_annotations"]))
        with patch("xqrs_rr.detect_window", side_effect=AssertionError("No detector")), \
                patch("attempt_ledger.AttemptLedger.reserve", side_effect=AssertionError("No reserve")), \
                patch("cost_protocol.elapsed_seconds", side_effect=AssertionError("No new cost")):
            result = workflow.persist_correction(bundle, self.config, destination,
                loader, IMPLEMENTATION, IMPLEMENTATION)
        self.assertTrue(destination.is_dir())
        self.assertFalse(result["g1_enabled"])
        after = fingerprints(self.root)
        for path, sha in before.items():
            self.assertEqual(after[path], sha, path)
        self.assertTrue(any(path.startswith(self.config["destination"] + "/") for path in after))
        with self.assertRaises((FileExistsError, ValueError, PermissionError)):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("Repeated operation"), IMPLEMENTATION, IMPLEMENTATION)
        self.assertEqual(fingerprints(self.root), after)

    def test_wrong_authorization_is_rejected_before_destination_or_annotation(self):
        bundle = history.load_history(self.root, self.config)
        destination = self.root / self.config["destination"]
        before = fingerprints(self.root)
        with self.assertRaises((ValueError, PermissionError)):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("Unauthorized reference"), IMPLEMENTATION, "d" * 64)
        self.assertFalse(destination.exists())
        self.assertEqual(fingerprints(self.root), before)

    def test_failure_before_completed_publication_keeps_result_and_failure_evidence(self):
        bundle = history.load_history(self.root, self.config)
        before = fingerprints(self.root)
        destination = self.root / self.config["destination"]
        original_link = os.link
        def fail_closure(source, target, *args, **kwargs):
            if Path(target).name == "COMPLETED.json":
                raise OSError("fixture before completion publication")
            return original_link(source, target, *args, **kwargs)
        with patch.object(workflow.os, "link", side_effect=fail_closure):
            with self.assertRaisesRegex(OSError, "before completion publication"):
                workflow.persist_correction(bundle, self.config, destination,
                    reference_loader, IMPLEMENTATION, IMPLEMENTATION)
        self.assertTrue((destination / "result.json").is_file())
        self.assertFalse((destination / "COMPLETED.json").exists())
        self.assertFalse((destination / "INTERRUPTED.json").exists())
        failure = json.loads((destination / "FAILED.json").read_text(encoding="utf-8"))
        self.assertEqual(failure["state"], "FAILED")
        self.assertEqual(failure["error_type"], "OSError")
        self.assertFalse(failure["automatic_retry"])
        after = fingerprints(self.root)
        for path, sha in before.items():
            self.assertEqual(after[path], sha, path)
        with self.assertRaises(FileExistsError):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("No retry after failed publication"),
                IMPLEMENTATION, IMPLEMENTATION)
        self.assertEqual(fingerprints(self.root), after)

    def test_interruption_after_completed_publication_does_not_create_conflicting_terminal_state(self):
        bundle = history.load_history(self.root, self.config)
        before = fingerprints(self.root)
        destination = self.root / self.config["destination"]
        write_original = workflow._write_new_json
        def interrupted_after_publication(path, value):
            write_original(path, value)
            if path.name == "COMPLETED.json":
                raise KeyboardInterrupt("fixture after completion publication")
        with patch.object(workflow, "_write_new_json", side_effect=interrupted_after_publication):
            with self.assertRaises(KeyboardInterrupt):
                workflow.persist_correction(bundle, self.config, destination,
                    reference_loader, IMPLEMENTATION, IMPLEMENTATION)
        completed = json.loads((destination / "COMPLETED.json").read_text(encoding="utf-8"))
        result_path = destination / "result.json"
        result = history.unseal(json.loads(result_path.read_text(encoding="utf-8")))
        self.assertEqual(completed["state"], "COMPLETED")
        self.assertEqual(completed["result_sha256"], result["sha256"])
        self.assertEqual(completed["result_file_sha256"], hashlib.sha256(result_path.read_bytes()).hexdigest())
        self.assertFalse((destination / "FAILED.json").exists())
        self.assertFalse((destination / "INTERRUPTED.json").exists())
        after = fingerprints(self.root)
        for path, sha in before.items():
            self.assertEqual(after[path], sha, path)
        with self.assertRaises(FileExistsError):
            workflow.persist_correction(bundle, self.config, destination,
                lambda row: self.fail("No retry after published completion"),
                IMPLEMENTATION, IMPLEMENTATION)
        self.assertEqual(fingerprints(self.root), after)

    def test_exclusive_json_publication_never_overwrites_existing_target_bytes(self):
        path = self.root / "existing_fixture.json"
        original = b'{"historical_fixture": true}\n'
        path.write_bytes(original)
        with self.assertRaises(FileExistsError):
            workflow._write_new_json(path, {"replacement": "forbidden"})
        self.assertEqual(path.read_bytes(), original)
        self.assertEqual(path.stat().st_nlink, 1)

    def test_failure_and_interruption_leave_evidence_without_automatic_retry(self):
        bundle = history.load_history(self.root, self.config)
        for index, error in enumerate((OSError("fixture failure"), KeyboardInterrupt("fixture stop"))):
            destination = self.root / f"derived_failure_{index}"
            calls = []
            def loader(row):
                calls.append(row["window_id"])
                raise error
            with self.subTest(error=type(error).__name__), self.assertRaises(type(error)):
                workflow.persist_correction(bundle, self.config, destination,
                    loader, IMPLEMENTATION, IMPLEMENTATION)
            self.assertEqual(len(calls), 1)
            self.assertTrue(destination.is_dir())
            evidence = list(destination.rglob("*.json"))
            self.assertTrue(evidence)
            combined = "\n".join(path.read_text(encoding="utf-8") for path in evidence)
            self.assertIn(type(error).__name__, combined)
            self.assertNotIn('"state": "COMPLETED"', combined)
            before = fingerprints(self.root)
            with self.assertRaises((FileExistsError, ValueError, PermissionError)):
                workflow.persist_correction(bundle, self.config, destination,
                    lambda row: self.fail("No automatic retry"), IMPLEMENTATION, IMPLEMENTATION)
            self.assertEqual(fingerprints(self.root), before)


class CleanProcessTests(unittest.TestCase):
    def run_python(self, arguments):
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        environment["PYTHONPATH"] = os.pathsep.join((str(ROOT / "ml/src/rhythm"), str(Path(__file__).parent)))
        return subprocess.run([sys.executable, "-B", *arguments], cwd=ROOT,
            env=environment, text=True, capture_output=True, check=False, timeout=90)

    def test_real_entry_help_and_identity_import_from_clean_process(self):
        for arguments in ((str(CLI), "--help"), (str(CLI), "--identity")):
            with self.subTest(arguments=arguments):
                process = self.run_python(arguments)
                self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
                self.assertNotIn("ForbiddenScientificOperation", process.stderr)

    def test_harness_exit_code_rejects_caught_guard_errors_in_temporary_fixtures(self):
        # Ejecutar el arnés real en una raíz ficticia con una suite mínima.
        # Ninguna ruta de sonda corresponde a datos o archivos del proyecto.
        harness = (ROOT / "ml/tests/run_issue121_tests.py").read_bytes()
        cases = (
            ("clean", None, 0, {"forbidden_data_attempts": 0, "forbidden_writes": 0}),
            ("read", "ml/data/guard_probe.json", 1,
             {"forbidden_data_attempts": 1, "forbidden_writes": 0}),
            ("write", "guard_probe.txt", 1,
             {"forbidden_data_attempts": 0, "forbidden_writes": 1}),
        )
        for action, relative, expected_exit, counters in cases:
            with self.subTest(action=action), tempfile.TemporaryDirectory(
                    prefix="issue121_harness_guard_fixture_") as directory:
                fixture_root = Path(directory)
                tests = fixture_root / "ml/tests"
                tests.mkdir(parents=True)
                script = tests / "run_issue121_tests.py"
                script.write_bytes(harness)
                probe = fixture_root / relative if relative else None
                body = "        pass\n" if probe is None else (
                    "        try:\n"
                    f"            with Path({str(probe)!r}).open({'r' if action == 'read' else 'x'!r}):\n"
                    "                pass\n"
                    "        except PermissionError:\n"
                    "            pass\n"
                )
                (tests / "test_qrs_rr_core.py").write_text(
                    "from pathlib import Path\nimport unittest\n"
                    "class GuardProbe(unittest.TestCase):\n"
                    "    def test_caught_guard(self):\n" + body, encoding="utf-8")
                for name in ("test_qrs_rr_references.py", "test_qrs_rr_workflow.py"):
                    (tests / name).write_text("", encoding="utf-8")
                process = self.run_python((str(script),))
                self.assertEqual(process.returncode, expected_exit, process.stdout + process.stderr)
                summary = json.loads(process.stdout.strip().splitlines()[-1])
                self.assertEqual(summary["tests_run"], 1)
                self.assertEqual((summary["failures"], summary["errors"], summary["skipped"]), (0, 0, 0))
                self.assertEqual(summary["guards"], counters)
                if probe is not None:
                    self.assertFalse(probe.exists())

    def test_complete_fixture_pipeline_in_clean_process_without_global_profiler(self):
        code = """
from pathlib import Path
import tempfile
from qrs_rr_fixtures import make_fixture, reference_loader
from qrs_rr import load_history, QRSDevelopmentReader
from qrs_references import CandidateDevelopmentReferenceLoader
from qrs_rr import persist_correction
with tempfile.TemporaryDirectory(prefix='issue121_clean_process_') as directory:
 root = Path(directory)
 config, _, _, _ = make_fixture(root)
 bundle = load_history(root, config)
 loader = CandidateDevelopmentReferenceLoader(QRSDevelopmentReader(root, config['allowed_annotations']))
 result = persist_correction(bundle, config, root/config['destination'], loader, 'c'*64, 'c'*64)
 assert result['g1_enabled'] is False
 print('FIXTURE_END_TO_END_PASS')
"""
        process = self.run_python(("-c", code))
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("FIXTURE_END_TO_END_PASS", process.stdout)

    def test_real_cli_validation_and_correction_with_only_fixture_configuration_injected(self):
        code = """
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import json, sys, tempfile
from unittest.mock import patch
from qrs_rr_fixtures import make_fixture
import qrs_rr as history
import qrs_rr as workflow
action, entry = sys.argv[1:]
with tempfile.TemporaryDirectory(prefix='issue121_real_cli_fixture_') as directory:
 root = Path(directory)
 config, _, _, _ = make_fixture(root)
 code_policy = history.active_config()
 config['implementation_files'] = code_policy['implementation_files']
 config['infrastructure120_refs'] = code_policy['infrastructure120_refs']
 identity = history.implementation_identity(config=config)['implementation_sha256']
 sys.argv = [entry, action, '--historical-root', str(root), '--expected-implementation', identity]
 if action == '--correct-references':
  sys.argv += ['--references-root', str(root), '--destination', str(root/config['destination']), '--authorize-reference-correction', identity]
 output = StringIO()
 with patch.object(workflow, 'active_config', return_value=config), redirect_stdout(output):
  try:
   raise SystemExit(workflow.main())
  except SystemExit as stopped:
   assert stopped.code == 0, stopped.code
 result = json.loads(output.getvalue())
 assert result['g1_enabled'] is False
 if action == '--validate-history':
  assert result['validation'] == 'PASS' and result['new_gate_calculated'] is False
  assert not (root/config['destination']).exists()
 else:
  assert result['state'] == 'COMPLETED'
  assert result['counts']['reused'] == 2 and result['counts']['reevaluated'] == 3
 print('REAL_CLI_FIXTURE_PASS')
"""
        for action in ("--validate-history", "--correct-references"):
            with self.subTest(action=action):
                process = self.run_python(("-c", code, action, str(CLI)))
                self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
                self.assertIn("REAL_CLI_FIXTURE_PASS", process.stdout)


# Regresiones del motor histórico con los módulos de la entrega final.
def window_evaluation(row):
    identity = {key: row[key] for key in (
        "window_id", "record_id", "start_sample", "end_sample")}
    identity["configuration_sha256"] = PLAN_HASH
    qrs = evaluate_qrs(FIXTURE_PEAKS, FIXTURE_PEAKS, window_identity=identity)
    rr = evaluate_rr(FIXTURE_PEAKS, FIXTURE_PEAKS, qrs["matches"], window_identity=identity)
    return {"evaluation": {"qrs": qrs, "rr": rr, "reason": None}, "reference_issue": None,
            "window_id": row["window_id"], "identity_sha256": "f" * 64}


def seal_full_population(proposal, populations):
    proposal["population"], proposal["original_support_by_group_class"] = {}, {}
    for split, rows in populations.items():
        proposal["population"][split] = {
            "windows": len(rows), "window_ids_sha256": digest_json([r["window_id"] for r in rows]),
            "by_class": dict(Counter(str(r["target_class"]) for r in rows)),
            "groups": len({r["group_id"] for r in rows})}
        counts = Counter((r["group_id"], r["target_class"]) for r in rows)
        proposal["original_support_by_group_class"][split] = [
            {"group_id": group, "class": label, "windows": count}
            for (group, label), count in sorted(counts.items())]


def full_support_fixture():
    proposal = {"config_hash": "b" * 64, "scientific_plan_sha256": PLAN_HASH,
                "gate": {"quality_strata": reporting.gate_implementation_contract()["quality_strata"]}}
    populations, outputs, originals, affected = {}, {}, {}, []
    for split, pairs in (("train", (("208", 0), ("201", 1), ("210", 1), ("222", 1))),
                         ("validation", (("108", 0), ("203", 1), ("217", 1)))):
        populations[split], outputs[split] = [], []
        for record, label in pairs:
            for index in range(2):
                identifier = f"invented_{split}_{record}_{index}"
                group = "201_202" if record == "201" else record
                row = {"window_id": identifier, "record_id": record, "split": split,
                       "group_id": "mitdb_subject_" + group, "target_class": label,
                       "start_sample": index * 3600, "end_sample": (index + 1) * 3600,
                       "fs_hz": 360, "clock_id": f"mitbih_original/1.0.0/{record}/epoch_0"}
                populations[split].append(row)
                outputs[split].append(fixture_automatic(identifier))
                if record in ("208", "210", "203"):
                    affected.append(identifier)
                    originals[identifier] = {
                        "evaluation": {"qrs": None, "rr": None, "reason": "decoder_reference_format"},
                        "reference_issue": {"reason": "decoder_reference_format", "detail": "invented historical",
                                            "unknown_annotations": []},
                        "window_id": identifier, "identity_sha256": "f" * 64}
                else:
                    originals[identifier] = window_evaluation(row)
    seal_full_population(proposal, populations)
    return proposal, populations, outputs, originals, affected


def full_reference(row):
    return {"samples": [row["start_sample"] + p for p in FIXTURE_PEAKS],
            "symbols": ["N"] * len(FIXTURE_PEAKS), "record_id": row["record_id"], "sample_origin": 0}



class PreservedEngineRegressions(unittest.TestCase):
    def setUp(self):
        guard = ExitStack()
        self.addCleanup(guard.close)
        for name in ("builtins.open", "io.open", "os.open", "numpy.load", "wfdb.rdann",
                     "wfdb.rdrecord", "wfdb.rdsamp", "wfdb.rdheader", "xqrs_rr.detect_window",
                     "attempt_ledger.AttemptLedger.reserve"):
            guard.enter_context(patch(name, side_effect=AssertionError("Solo memoria inventada")))
        self.args = full_support_fixture()
        self.before = deepcopy(self.args)
        self.loader = Mock(side_effect=full_reference)

    def run_core(self, **kwargs):
        proposal, populations, outputs, originals, affected = self.args
        return workflow.run_reference_reevaluation(
            proposal, populations, outputs, originals, affected_ids=affected,
            reference_loader=self.loader, **kwargs)

    def assert_no_input_change(self):
        self.assertEqual(self.args, self.before)

    def test_only_exact_affected_subset_is_loaded_and_all_denominators_survive(self):
        result = self.run_core()
        self.assertEqual([call.args[0]["window_id"] for call in self.loader.call_args_list], self.args[4])
        self.assertEqual(result["counts"], {"population": 14, "reused": 8, "reevaluated": 6,
                         "reference_evaluated": 14, "reference_not_evaluable": 0})
        self.assertEqual([row["window_id"] for row in result["provenance"]], list(self.args[3]))
        self.assertEqual(len(result["report"]["windows"]), 14)
        self.assertEqual(result["report"]["gate"]["state"], "PASS")
        self.assertFalse(result["report"]["gate"]["g1_global_enabled"])
        self.assertFalse(result["g1_enabled"])
        self.assert_no_input_change()

    def test_reused_entries_are_deep_copies_including_their_original_identity(self):
        result = self.run_core()
        for identifier, entry in self.args[3].items():
            if identifier not in self.args[4]:
                self.assertEqual(result["evaluations_by_id"][identifier], entry)
                self.assertIsNot(result["evaluations_by_id"][identifier], entry)
                self.assertIsNot(result["evaluations_by_id"][identifier]["evaluation"], entry["evaluation"])
        for identifier in self.args[4]:
            self.assertNotIn("identity_sha256", result["evaluations_by_id"][identifier])
        self.assert_no_input_change()

    def test_evaluated_reference_never_calls_loader_or_evaluators_again(self):
        for rows in self.args[1].values():
            for row in rows:
                self.args[3][row["window_id"]] = window_evaluation(row)
        self.args[4].clear()
        with patch.object(workflow, "evaluate_qrs", side_effect=AssertionError("No replacement")), \
                patch.object(workflow, "evaluate_rr", side_effect=AssertionError("No replacement")):
            result = self.run_core()
        self.loader.assert_not_called()
        self.assertEqual(result["counts"]["reused"], 14)

    def test_reused_evaluation_is_validated_against_frozen_detected_peaks(self):
        identifier = next(k for k in self.args[3] if k not in self.args[4])
        self.args[3][identifier]["evaluation"]["qrs"]["TP"] = 0
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_affected_order_duplicates_extra_or_omitted_are_rejected_before_loader(self):
        original = self.args[4][:]
        for changed in (list(reversed(original)), original + original[:1], original[:-1],
                        original + ["invented_extra"]):
            with self.subTest(changed=changed):
                self.args[4][:] = changed
                with self.assertRaises(ValueError):
                    self.run_core()
                self.loader.assert_not_called()
        self.args[4][:] = original

    def test_affected_selection_cannot_include_a_previously_evaluated_window(self):
        self.args[4].append(next(k for k in self.args[3] if k not in self.args[4]))
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_other_historical_na_reason_cannot_be_selected(self):
        entry = self.args[3][self.args[4][0]]
        entry["evaluation"]["reason"] = "unknown_reference_symbol"
        entry["reference_issue"]["reason"] = "unknown_reference_symbol"
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_legitimate_new_na_keeps_full_population_original_masks_and_fallback(self):
        self.loader.side_effect = references.ReferenceNotEvaluable("duplicate_reference_beats", detail="invented")
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_not_evaluable"], 6)
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")
        for row in result["report"]["windows"]:
            self.assertTrue(row["available"])
            self.assertTrue(row["fallback_used"])
            if row["window_id"] in self.args[4]:
                self.assertIsNone(row["qrs"])
                self.assertEqual(row["reference_reason"], "duplicate_reference_beats")
        self.assert_no_input_change()

    def test_unknown_reference_symbols_are_typed_na_without_turning_into_zeros(self):
        def unknown(row):
            value = full_reference(row)
            value["symbols"][1] = "invented_unknown"
            return value
        self.loader.side_effect = unknown
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_not_evaluable"], 6)
        entry = result["evaluations_by_id"][self.args[4][0]]
        self.assertEqual(entry["evaluation"], {"qrs": None, "rr": None, "reason": "unknown_reference_symbol"})
        self.assertEqual(len(entry["reference_issue"]["unknown_annotations"]), 1)

    def test_loader_io_permission_integrity_and_unexpected_errors_propagate(self):
        for error in (PermissionError("denied"), OSError("broken"), ValueError("sha mismatch"),
                      RuntimeError("decoder defect")):
            with self.subTest(error=error):
                self.loader.reset_mock(side_effect=True)
                self.loader.side_effect = error
                with self.assertRaises(type(error)) as raised:
                    self.run_core()
                self.assertIs(raised.exception, error)
                self.loader.assert_called_once()
        self.assert_no_input_change()

    def test_matcher_and_evaluators_defects_are_technical_not_reference_na(self):
        for module, name in ((workflow, "evaluate_qrs"), (workflow, "evaluate_rr")):
            error = ValueError("fixture evaluator defect")
            with self.subTest(name=name), patch.object(module, name, side_effect=error):
                with self.assertRaises(ValueError) as raised:
                    self.run_core()
                self.assertIs(raised.exception, error)
        error = RuntimeError("fixture matcher defect")
        with patch("qrs_metrics.match_events", side_effect=error):
            with self.assertRaises(RuntimeError) as raised:
                self.run_core()
            self.assertIs(raised.exception, error)
        self.assert_no_input_change()

    def test_unexpected_typed_na_reason_is_technical(self):
        self.loader.side_effect = references.ReferenceNotEvaluable("sha_mismatch")
        with self.assertRaisesRegex(ValueError, "fuera de los casos previstos") as raised:
            self.run_core()
        self.assertNotIsInstance(raised.exception, references.ReferenceNotEvaluable)
        self.assert_no_input_change()

    def test_interrupt_is_not_swallowed_or_returned_as_completed(self):
        self.loader.side_effect = KeyboardInterrupt("invented interruption")
        with self.assertRaises(KeyboardInterrupt):
            self.run_core()
        self.assert_no_input_change()

    def test_semiclosed_reference_boundaries_do_not_mix_windows(self):
        def boundaries(row):
            value = full_reference(row)
            value["samples"] += [row["end_sample"]]
            value["symbols"] += ["N"]
            return value
        self.loader.side_effect = boundaries
        result = self.run_core()
        first = result["evaluations_by_id"][self.args[4][0]]["evaluation"]["qrs"]
        self.assertEqual(first["reference_peaks"], FIXTURE_PEAKS)
        self.assertEqual(first["TP"], 5)
        second = result["evaluations_by_id"][self.args[4][1]]["evaluation"]["qrs"]
        self.assertEqual(second["reference_peaks"], FIXTURE_PEAKS)

    def test_foreign_record_clock_or_sampling_rate_is_technical(self):
        for change in ({"record_id": "210"}, {"clock_id": "foreign"}, {"fs_hz": 250}):
            self.loader.side_effect = lambda row, change=change: dict(full_reference(row), **change)
            with self.subTest(change=change), self.assertRaises(ValueError) as raised:
                self.run_core()
            self.assertNotIsInstance(raised.exception, references.ReferenceNotEvaluable)

    def test_wrong_population_or_original_entry_order_fails_before_load(self):
        proposal, populations, outputs, originals, affected = self.args
        with self.subTest(source="originals"):
            with self.assertRaises(ValueError):
                workflow.run_reference_reevaluation(proposal, populations, outputs,
                    dict(reversed(list(originals.items()))), affected_ids=affected,
                    reference_loader=self.loader)
            self.loader.assert_not_called()
        populations["train"].reverse()
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_changed_or_reordered_automatic_outputs_are_rejected_before_load(self):
        self.args[2]["train"].reverse()
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()
        self.args[2]["train"].reverse()
        self.args[2]["train"][0]["features"][0] = 12345
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_mismatched_original_window_identity_is_rejected(self):
        self.args[3][self.args[4][0]]["window_id"] = "invented_other"
        with self.assertRaises(ValueError):
            self.run_core()
        self.loader.assert_not_called()

    def test_test_partition_and_foreign_metadata_are_denied_before_loader(self):
        self.args[1]["train"][0]["record_id"] = "102"
        self.args[1]["train"][0]["clock_id"] = "mitbih_original/1.0.0/102/epoch_0"
        with self.assertRaises(PermissionError):
            self.run_core()
        self.loader.assert_not_called()

    def test_invalid_mode_or_loader_rejected_without_any_reference_access(self):
        with self.assertRaises(ValueError):
            self.run_core(mode="free_test")
        with self.assertRaises(TypeError):
            workflow.run_reference_reevaluation(*self.args[:4], affected_ids=self.args[4], reference_loader=None)
        self.loader.assert_not_called()

    def test_result_hash_and_provenance_are_deterministic_and_binding(self):
        result = self.run_core()
        self.assertEqual(result, self.run_core())
        self.assertEqual(result["reevaluation_sha256"],
                         digest_json({k: v for k, v in result.items() if k != "reevaluation_sha256"}))
        for row in result["provenance"]:
            self.assertEqual(row["original_entry_sha256"], digest_json(self.args[3][row["window_id"]]))
            self.assertEqual(row["derived_entry_sha256"],
                             digest_json(result["evaluations_by_id"][row["window_id"]]))
        self.assertEqual(result["automatic_outputs_sha256"], digest_json(self.args[2]))

    def test_negative_num_sub_artificial_bytes_reach_new_reference_evaluation(self):
        def signed_payload(row):
            word = lambda code, data=0: struct.pack("<H", (code << 10) | data)
            payload = word(1) + word(60, 1023) + word(61, 1022)
            payload += b"".join(word(1, 360) for _ in range(4)) + b"\0\0"
            value = references.decode_reference_bytes(payload, row["record_id"])
            value["sample_origin"] = row["start_sample"]
            return value
        self.loader.side_effect = signed_payload
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_evaluated"], 14)
        self.assertEqual(result["report"]["gate"]["quality_state"], "PASS")

    def test_invalid_artificial_framing_remains_typed_na(self):
        def malformed(row):
            try:
                return references.decode_reference_bytes(b"\x00", row["record_id"])
            except ValueError as error:
                raise references.ReferenceNotEvaluable("decoder_reference_format", detail=str(error)) from error
        self.loader.side_effect = malformed
        result = self.run_core()
        self.assertEqual(result["counts"]["reference_not_evaluable"], 6)
        self.assertEqual(result["report"]["gate"]["state"], "NOT_EVALUABLE")
        self.assert_no_input_change()

    def test_input_mutation_during_callback_is_detected(self):
        def mutation(row):
            self.args[2]["train"][0]["warnings"].append({"category": "invented", "message": "mutation"})
            return full_reference(row)
        self.loader.side_effect = mutation
        with self.assertRaisesRegex(ValueError, "entradas originales cambiaron"):
            self.run_core()


# Recuperación de una corrección terminada con resultados totalmente inventados.
class CompletedRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='issue121_completed_fixture_')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.config, _, _, _ = make_fixture(self.root)
        self.bundle = history.load_history(self.root, self.config)
        self.destination = self.root / self.config['destination']
        self.historical_implementation = 'c' * 64
        result = workflow.persist_correction(
            self.bundle, self.config, self.destination, reference_loader,
            self.historical_implementation, self.historical_implementation)
        self.config['completed_correction'] = {
            'operation_id': result['operation']['operation_id'],
            'implementation_sha256': self.historical_implementation,
            'configuration_sha256': result['operation']['configuration_sha256'],
            'result_sha256': result['sha256'],
            'report_sha256': result['derived']['report']['report_sha256'],
            'files': {name: hashlib.sha256((self.destination / name).read_bytes()).hexdigest()
                      for name in ('operation.json', 'result.json', 'COMPLETED.json')},
        }

    def recover(self):
        return workflow.verify_completed_correction(self.bundle, self.config, self.destination)

    def rewritten_result(self, mutate):
        """Resella fixtures alterados para probar semántica además de bytes."""
        path = self.destination / 'result.json'
        value = json.loads(path.read_text(encoding='utf-8'))
        mutate(value)
        derived = value['derived']
        derived['reevaluation_sha256'] = digest_json(
            {k: v for k, v in derived.items() if k != 'reevaluation_sha256'})
        value['sha256'] = digest_json({k: v for k, v in value.items() if k != 'sha256'})
        path.write_text(json.dumps(value, sort_keys=True, allow_nan=False) + '\n', encoding='utf-8')
        expected = self.config['completed_correction']
        expected['result_sha256'] = value['sha256']
        expected['files']['result.json'] = hashlib.sha256(path.read_bytes()).hexdigest()
        terminal_path = self.destination / 'COMPLETED.json'
        terminal = json.loads(terminal_path.read_text(encoding='utf-8'))
        terminal.update(result_sha256=value['sha256'], result_file_sha256=expected['files']['result.json'])
        terminal_path.write_text(json.dumps(terminal, sort_keys=True) + '\n', encoding='utf-8')
        expected['files']['COMPLETED.json'] = hashlib.sha256(terminal_path.read_bytes()).hexdigest()

    def test_complete_recovery_is_readonly_without_decoder_detector_matching_or_reservation(self):
        before = fingerprints(self.root)
        bundle_before = deepcopy(self.bundle)
        with ExitStack() as guards:
            for target in ('xqrs_rr.detect_window', 'wfdb.processing.XQRS.detect',
                           'qrs_references.decode_reference_bytes', 'qrs_metrics.match_events',
                           'qrs_rr.evaluate_qrs', 'qrs_rr.evaluate_rr',
                           'attempt_ledger.AttemptLedger.reserve', 'cost_protocol.elapsed_seconds',
                           'qrs_rr._write_new_json'):
                guards.enter_context(patch(target, side_effect=AssertionError('Recovery is read-only')))
            result = self.recover()
        self.assertEqual(result['execution_state'], 'COMPLETED')
        self.assertEqual(result['evidence_integrity'], 'PASS')
        self.assertEqual(result['counts'], {'population': 5, 'reused': 2, 'reevaluated': 3,
                                          'reference_evaluated': 5, 'reference_not_evaluable': 0})
        self.assertEqual(result['historical_implementation_sha256'], self.historical_implementation)
        self.assertFalse(result['g1_enabled'])
        self.assertEqual(self.bundle, bundle_before)
        self.assertEqual(fingerprints(self.root), before)

    def test_missing_completion_marker_does_not_become_completed_by_reading_valid_result(self):
        (self.destination / 'COMPLETED.json').unlink()
        with self.assertRaisesRegex(ValueError, 'incompleta'):
            self.recover()

    def test_failed_interrupted_or_pending_markers_conflict_with_completed(self):
        for name in ('FAILED.json', 'INTERRUPTED.json', '.result.json.pending'):
            with self.subTest(name=name):
                path = self.destination / name
                path.write_text('{}\n', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'estados adicionales'):
                    self.recover()
                path.unlink()

    def test_result_byte_hash_change_is_rejected_before_reconstruction(self):
        with (self.destination / 'result.json').open('ab') as stream:
            stream.write(b' ')
        with patch.object(workflow, 'build_campaign_report', side_effect=AssertionError('Too late')):
            with self.assertRaisesRegex(ValueError, 'SHA'):
                self.recover()

    def test_resigned_result_cannot_claim_a_nonterminal_state(self):
        self.rewritten_result(lambda result: result.update(state='STARTED'))
        with self.assertRaisesRegex(ValueError, 'Cierre'):
            self.recover()

    def test_current_implementation_cannot_replace_historical_producer_identity(self):
        self.config['completed_correction']['implementation_sha256'] = 'd' * 64
        with self.assertRaisesRegex(ValueError, 'identidad'):
            self.recover()

    def test_reused_entry_metadata_remains_literal_even_after_resigning(self):
        reused = next(identifier for identifier in self.bundle['original_evaluations_by_id']
                      if identifier not in self.bundle['affected_ids'])
        def change(result):
            result['derived']['evaluations_by_id'][reused]['unexpected_metadata'] = 'changed'
        self.rewritten_result(change)
        with self.assertRaisesRegex(ValueError, 'reutilizada alterada'):
            self.recover()

    def test_corrected_entry_identity_and_provenance_cannot_be_relabelled(self):
        affected = self.bundle['affected_ids'][0]
        def change(result):
            for row in result['derived']['provenance']:
                if row['window_id'] == affected:
                    row['source'] = 'reused_original_evaluation'
        self.rewritten_result(change)
        with self.assertRaisesRegex(ValueError, 'Procedencia'):
            self.recover()

    def test_reordered_provenance_is_rejected_even_with_same_population(self):
        self.rewritten_result(lambda result: result['derived']['provenance'].reverse())
        with self.assertRaisesRegex(ValueError, 'procedencia desordenada'):
            self.recover()

    def test_resigned_counts_cannot_reclassify_corrected_entries_as_reused(self):
        def change(result):
            result['derived']['counts']['reused'] += 1
            result['derived']['counts']['reevaluated'] -= 1
        self.rewritten_result(change)
        with self.assertRaisesRegex(ValueError, 'Conteos'):
            self.recover()

    def test_report_gate_must_equal_recomputed_persisted_evaluations(self):
        def change(result):
            report = result['derived']['report']
            report['gate']['state'] = 'PASS' if report['gate']['state'] != 'PASS' else 'FAIL'
            report['report_sha256'] = digest_json({k: v for k, v in report.items() if k != 'report_sha256'})
            result['scientific_state'] = report['gate']['state']
            self.config['completed_correction']['report_sha256'] = report['report_sha256']
        self.rewritten_result(change)
        with self.assertRaisesRegex(ValueError, 'resumen guardado'):
            self.recover()

    def test_historical_costs_and_masks_cannot_be_replaced_by_resigned_values(self):
        for key in ('historical_costs', 'historical_masks'):
            with self.subTest(key=key):
                original = {p.name: p.read_bytes() for p in self.destination.iterdir()}
                original_expected = deepcopy(self.config['completed_correction'])
                self.rewritten_result(lambda result: result.update({key: {'altered': True}}))
                with self.assertRaisesRegex(ValueError, 'Costes, máscaras'):
                    self.recover()
                for name, payload in original.items():
                    (self.destination / name).write_bytes(payload)
                self.config['completed_correction'] = original_expected

    def test_concurrent_completed_file_change_is_detected_after_arithmetic(self):
        build_report = workflow.build_campaign_report
        def changing(*args, **kwargs):
            value = build_report(*args, **kwargs)
            with (self.destination / 'COMPLETED.json').open('ab') as stream:
                stream.write(b' ')
            return value
        with patch.object(workflow, 'build_campaign_report', side_effect=changing):
            with self.assertRaisesRegex(ValueError, 'cambió durante'):
                self.recover()

    def test_concurrent_historical_input_change_is_detected_after_arithmetic(self):
        build_report = workflow.build_campaign_report
        original = self.root / next(iter(self.bundle['fingerprints']))
        def changing(*args, **kwargs):
            value = build_report(*args, **kwargs)
            with original.open('ab') as stream:
                stream.write(b' ')
            return value
        with patch.object(workflow, 'build_campaign_report', side_effect=changing):
            with self.assertRaisesRegex(ValueError, 'Entrada histórica modificada'):
                self.recover()

    def test_recovery_refuses_symlink_and_hardlink_aliases(self):
        link = self.root / 'correction_alias'
        link.symlink_to(self.destination, target_is_directory=True)
        with self.assertRaises(PermissionError):
            workflow.verify_completed_correction(self.bundle, self.config, link)
        hardlink = self.root / 'shared_completed.json'
        os.link(self.destination / 'COMPLETED.json', hardlink)
        with self.assertRaises(PermissionError):
            self.recover()


class CompletedRecoveryCleanProcessTests(unittest.TestCase):
    def test_cli_verify_completed_uses_current_identity_but_preserves_historical_producer(self):
        code = r'''
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
import hashlib, json, sys, tempfile
from unittest.mock import patch
import qrs_rr
from qrs_rr_fixtures import make_fixture, reference_loader
with tempfile.TemporaryDirectory(prefix='issue121_recovery_clean_process_') as directory:
 root = Path(directory)
 config, _, _, _ = make_fixture(root)
 bundle = qrs_rr.load_history(root, config)
 destination = root/config['destination']
 result = qrs_rr.persist_correction(bundle, config, destination, reference_loader, 'c'*64, 'c'*64)
 config['completed_correction'] = {
  'operation_id':result['operation']['operation_id'], 'implementation_sha256':'c'*64,
  'configuration_sha256':result['operation']['configuration_sha256'],
  'result_sha256':result['sha256'], 'report_sha256':result['derived']['report']['report_sha256'],
  'files':{name:hashlib.sha256((destination/name).read_bytes()).hexdigest()
           for name in ('operation.json','result.json','COMPLETED.json')}}
 policy=qrs_rr.active_config()
 config.update(implementation_files=policy['implementation_files'], infrastructure120_refs=policy['infrastructure120_refs'])
 current=qrs_rr.implementation_identity(config=config)['implementation_sha256']
 assert current != 'c'*64
 before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
 sys.argv=[sys.argv[1], '--verify-completed', '--historical-root', str(root),
           '--completed-root', str(destination), '--expected-implementation', current]
 output=StringIO()
 with ExitStack() as guards, redirect_stdout(output):
  guards.enter_context(patch.object(qrs_rr,'active_config',return_value=config))
  for target in ('xqrs_rr.detect_window','qrs_references.decode_reference_bytes','qrs_metrics.match_events',
                 'qrs_rr.evaluate_qrs','qrs_rr.evaluate_rr','attempt_ledger.AttemptLedger.reserve',
                 'cost_protocol.elapsed_seconds','qrs_rr._write_new_json'):
   guards.enter_context(patch(target,side_effect=AssertionError('Read-only fixture recovery')))
  assert qrs_rr.main()==0
 observed=json.loads(output.getvalue())
 assert observed['execution_state']=='COMPLETED' and observed['evidence_integrity']=='PASS'
 assert observed['verification_implementation_sha256']==current
 assert observed['historical_implementation_sha256']=='c'*64
 assert before=={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
 print('RECOVERY_REAL_MAIN_FIXTURE_PASS')
'''
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        environment['PYTHONPATH'] = os.pathsep.join((str(ROOT / 'ml/src/rhythm'), str(ROOT / 'ml/tests')))
        process = subprocess.run([sys.executable, '-B', '-c', code, str(ROOT / 'ml/src/rhythm/qrs_rr.py')],
                                 cwd=ROOT, env=environment, text=True, capture_output=True,
                                 check=False, timeout=90)
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn('RECOVERY_REAL_MAIN_FIXTURE_PASS', process.stdout)


if __name__ == "__main__":
    unittest.main()
