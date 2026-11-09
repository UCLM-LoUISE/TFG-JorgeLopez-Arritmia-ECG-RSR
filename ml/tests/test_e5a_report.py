"""Artificial report-contract fixtures only: no private receipts, ECG or model loads.

Some render tests explicitly emulate the real-archive provenance field to exercise
that contract. Every score, count, receipt and metric in this module is synthetic.
"""
import copy
from html.parser import HTMLParser
import unittest

from ml.scripts.e5a_report import audit_metadata, render, render_audit
from ml.src.rhythm.e5a_trace import CHECKPOINTS, OUTCOMES, trace_card
from ml.tests.test_e5a_trace import fixture as trace_fixture


def metric(matrix):
    """Small artificial confusion counts, independent of production calculations."""
    n = sum(map(sum, matrix))
    tn, fp, unavailable_n = matrix[0]
    fn, tp, unavailable_afib = matrix[1]
    missing = unavailable_n + unavailable_afib
    f1_n = 2 * tn / (2 * tn + fp + fn + unavailable_n) if sum(matrix[0]) else None
    f1_afib = 2 * tp / (2 * tp + fp + fn + unavailable_afib) if sum(matrix[1]) else None
    return {
        "n": n, "matrix": copy.deepcopy(matrix), "row_order": ["N", "AFIB"],
        "column_order": ["N", "AFIB", "unavailable"],
        "reference_support": {"N": sum(matrix[0]), "AFIB": sum(matrix[1])},
        "answered": n - missing, "unavailable": missing,
        "unavailable_N": unavailable_n, "unavailable_AFIB": unavailable_afib,
        "coverage": (n - missing) / n if n else None, "FP": fp, "FN": fn,
        "f1_N": f1_n, "f1_AFIB": f1_afib,
        "macro_f1": (f1_n + f1_afib) / 2 if f1_n is not None and f1_afib is not None else None,
    }


def report_fixture():
    common = {"windows": 6, "by_class": {"N": 4, "AFIB": 2},
              "by_participant": {"mitdb_subject_108": 4, "mitdb_subject_203": 2}}
    full = {"windows": 12, "by_class": {"N": 8, "AFIB": 4},
            "by_participant": {"mitdb_subject_108": 8, "mitdb_subject_203": 4}}
    baseline = metric([[3, 1, 0], [1, 1, 0]])
    comparisons = []
    for identifier, candidate_matrix in (
        ("Artificial-A", [[4, 0, 0], [1, 1, 0]]),
        ("Artificial-B", [[3, 1, 0], [0, 2, 0]]),
    ):
        comparisons.append({
            "candidate_id": identifier, "baseline_id": "V3-C1-mean3",
            "candidate_spec": {"checkpoint_hashes": [CHECKPOINTS[0]]},
            "baseline": copy.deepcopy(baseline), "candidate": metric(candidate_matrix),
            "intersection": copy.deepcopy(common), "expected_candidate": copy.deepcopy(common),
            "expected_baseline": copy.deepcopy(full), "outside_baseline_only": copy.deepcopy(common),
            "outside_candidate_only": {"windows": 0, "by_class": {}, "by_participant": {}},
            "new_predictions_needed_for_pure_10_5": 6,
            "new_predictions_needed_for_full_10_5": 9,
            "by_participant": {
                "mitdb_subject_108": {
                    "baseline": metric([[3, 1, 0], [0, 0, 0]]),
                    "candidate": metric([candidate_matrix[0], [0, 0, 0]]),
                },
                "mitdb_subject_203": {
                    "baseline": metric([[0, 0, 0], [1, 1, 0]]),
                    "candidate": metric([[0, 0, 0], candidate_matrix[1]]),
                },
            },
            "errors": {"baseline_error_corrected": 1, "new_candidate_error": 0, "both_wrong": 1},
            "eligibility": {"independent_additional_expert": True},
        })
    diagnostics = {
        "schema": "e5a_archive_complementarity/1.0.0",
        "execution": {"model_deserializations": 0, "new_thresholds_selected": False,
                      "new_trained_inferences": 0, "new_weights_computed": False, "test_access": False},
        "baseline_spec": {"candidate_id": "V3-C1-mean3", "class_order": ["N", "AFIB"],
                          "checkpoint_hashes": list(CHECKPOINTS), "task": "rhythm_N_AFIB",
                          "n_meaning": "annotated_N_rhythm"},
        "population": {"records": ["108", "203"], "AFIB_participants": ["203"],
                       "split": "validation", "independent_evaluation": False,
                       "historical_10_10": 6, "current_10_5_pure": 12,
                       "all_validation_10s_supports": 15, "excluded_nonbinary_validation_10s": 3},
        "baseline_full_pure": metric([[6, 2, 0], [2, 2, 0]]), "comparisons": comparisons,
    }
    base = {"schema": "e5a_base/1", "head": "a" * 40,
            "branch": "artificial/report-contract", "local_e4_merge_pr": 901,
            "remote_status": "artificial receipt; not remotely verified"}
    inventory = {
        "schema": "e5a_candidate_inventory/1.0",
        "common_contract": {"classes": ["N", "AFIB"], "dataset": "MIT-BIH Arrhythmia Database original",
                            "version": "1.0.0", "channel": "MLII", "unit": "mV", "sampling_rate_hz": 360,
                            "independent_final_test": False, "trained_execution_budget": 0,
                            "validation_groups": list(common["by_participant"]), "validation_windows_10s": 6,
                            "validation_class_support": {"N": 4, "AFIB": 2}},
        "candidate_records": [
            {"01_identifier_family_task": {"id": f"Artificial-member-{index}"},
             "10_artifacts": [{"path": f"artificial/member-{index}.pt", "exists": True, "sha256": digest},
                              {"path": "artificial/config.json", "exists": True, "sha256": "0" * 64}]}
            for index, digest in enumerate(CHECKPOINTS)
        ],
    }
    inventory["candidate_records"].append({
        "01_identifier_family_task": {"id": "Artificial-alias"},
        "10_artifacts": [{"path": "artificial/alias.joblib", "exists": True, "sha256": CHECKPOINTS[0]}],
    })
    return diagnostics, base, inventory


def card_bundle(*, emulate_real_contract=False):
    cards = {}
    for index, (truth, prediction, outcome) in enumerate(OUTCOMES):
        score = .9 if prediction == "AFIB" else .1
        receipt, job = trace_fixture((score, score, score), truth=truth,
                                     rid="108" if truth == "N" else "203", start=3600 * (index + 1))
        card = trace_card(receipt, job, source_sha256="e" * 64)
        card["provenance"] = "artificial"
        if emulate_real_contract:
            card["provenance"] = "real_archived_development"
        cards[outcome] = card
    return {"cards": cards, "eligible_receipts": 4}


class TableParser(HTMLParser):
    """Read rendered cells rather than relying on whitespace or HTML formatting."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("th", "td"):
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("th", "td") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None


class ReportMetadataTests(unittest.TestCase):
    def setUp(self):
        self.diagnostics, self.base, self.inventory = report_fixture()

    def metadata(self):
        return audit_metadata(self.diagnostics, self.base, self.inventory)

    def test_unestimable_baseline_metric_has_explicit_text(self):
        for item in self.diagnostics["comparisons"]:
            item["baseline"]["macro_f1"] = None
        document = render_audit(self.diagnostics, self.base, self.inventory)
        self.assertIn("V3 en esta intersección: Macro-F1 No estimable", document)

    def test_valid_artificial_population_drives_headings_and_table(self):
        before = copy.deepcopy((self.diagnostics, self.base, self.inventory))
        document = render_audit(self.diagnostics, self.base, self.inventory)
        self.assertIn("6 ventanas de 10 s: 4 N y 2 AFIB", document)
        self.assertIn("2 participantes", document)
        self.assertIn("1 aportan AFIB", document)
        self.assertIn("12 soportes (8 N y 4 AFIB)", document)
        self.assertIn("4 entradas inventariadas, 3 artefactos entrenados distintos", document)
        self.assertIn("2 comparadores", document)
        self.assertIn(self.base["head"], document)
        self.assertIn(self.base["branch"], document)
        self.assertIn("#901", document)
        parsed = TableParser(); parsed.feed(document)
        self.assertEqual(len(parsed.rows), 3)
        self.assertIn("Cobertura / no disponibles", parsed.rows[0])
        for cells, item in zip(parsed.rows[1:], self.diagnostics["comparisons"]):
            self.assertTrue(cells[0].startswith(item["candidate_id"]))
            self.assertEqual(cells[1], f"{item['candidate']['macro_f1'] * 100:.2f} %")
            self.assertEqual(cells[2:4], [str(item["candidate"]["FP"]), str(item["candidate"]["FN"])])
            self.assertEqual(cells[-1], "100.00 % / 0")
        self.assertEqual((self.diagnostics, self.base, self.inventory), before)

    def test_changed_git_and_inventory_metadata_reaches_report(self):
        self.base.update(head="b" * 40, branch="artificial/<new>&branch", local_e4_merge_pr=902,
                         remote_status="unverified <artificial>")
        self.inventory["candidate_records"].append({
            "01_identifier_family_task": {"id": "Artificial-extra"},
            "10_artifacts": [{"path": "artificial/extra.joblib", "exists": True, "sha256": "f" * 64}],
        })
        document = render_audit(self.diagnostics, self.base, self.inventory)
        self.assertIn("5 entradas inventariadas, 4 artefactos entrenados distintos", document)
        self.assertIn("b" * 40, document)
        self.assertIn("artificial/&lt;new&gt;&amp;branch", document)
        self.assertIn("unverified &lt;artificial&gt;", document)
        self.assertIn("#902", document)
        self.assertNotIn("715c0a0", document)
        self.assertNotIn("1.154", document)

    def test_optional_merge_is_explicitly_unknown(self):
        self.base.pop("local_e4_merge_pr")
        self.assertIn("Merge E4 documentado: No consta", render_audit(self.diagnostics, self.base, self.inventory))

    def test_inventory_counts_unique_trained_hashes_not_configurations(self):
        self.inventory["candidate_records"][0]["10_artifacts"].append(
            {"path": "artificial/unavailable.pt", "exists": False, "sha256": None})
        result = self.metadata()
        self.assertEqual(result["inventory_entries"], 4)
        self.assertEqual(result["distinct_trained_artifacts"], 3)

    def test_required_metadata_cannot_silently_default(self):
        cases = [("diagnostics", "population"), ("diagnostics", "baseline_full_pure"),
                 ("base", "head"), ("base", "remote_status"), ("inventory", "common_contract")]
        for name, key in cases:
            diagnostics, base, inventory = report_fixture()
            {"diagnostics": diagnostics, "base": base, "inventory": inventory}[name].pop(key)
            with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)

    def test_missing_comparator_counts_fail_explicitly(self):
        for key in ("n", "reference_support", "coverage", "unavailable", "matrix"):
            diagnostics, base, inventory = report_fixture()
            diagnostics["comparisons"][1]["candidate"].pop(key)
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)

    def test_unsupported_schemas_fail_explicitly(self):
        for index in range(3):
            entries = list(report_fixture()); entries[index]["schema"] = "unsupported/99"
            with self.subTest(index=index), self.assertRaises(ValueError):
                audit_metadata(*entries)

    def test_incompatible_dataset_or_reference_contract_is_rejected(self):
        for key, value in (("classes", ["AFIB", "N"]), ("unit", "ADC"),
                           ("sampling_rate_hz", 250), ("independent_final_test", True)):
            diagnostics, base, inventory = report_fixture()
            inventory["common_contract"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)
        self.diagnostics["baseline_spec"]["checkpoint_hashes"] = ["0" * 64] * 3
        with self.assertRaises(ValueError): self.metadata()

    def test_distinct_global_populations_between_comparators_are_rejected(self):
        self.diagnostics["comparisons"][1]["intersection"]["by_class"] = {"N": 3, "AFIB": 3}
        with self.assertRaises(ValueError): self.metadata()

    def test_participant_populations_cannot_be_swapped_preserving_total(self):
        self.diagnostics["comparisons"][1]["intersection"]["by_participant"] = {
            "mitdb_subject_108": 2, "mitdb_subject_203": 4}
        with self.assertRaises(ValueError): self.metadata()

    def test_participant_class_composition_cannot_change_preserving_global_matrix(self):
        parts = self.diagnostics["comparisons"][1]["by_participant"]
        parts["mitdb_subject_108"]["candidate"] = metric([[2, 1, 0], [0, 1, 0]])
        parts["mitdb_subject_203"]["candidate"] = metric([[1, 0, 0], [0, 1, 0]])
        with self.assertRaises(ValueError): self.metadata()

    def test_same_population_cannot_have_different_reference_metrics(self):
        self.diagnostics["comparisons"][1]["baseline"]["macro_f1"] = .99
        with self.assertRaises(ValueError): self.metadata()

    def test_declared_AFIB_participants_must_match_class_support(self):
        self.diagnostics["population"]["AFIB_participants"] = ["108", "203"]
        with self.assertRaises(ValueError): self.metadata()

    def test_full_population_must_equal_common_plus_missing(self):
        self.diagnostics["comparisons"][0]["outside_baseline_only"]["windows"] = 7
        with self.assertRaises(ValueError): self.metadata()

    def test_inventory_population_must_match_diagnostics(self):
        self.inventory["common_contract"]["validation_class_support"] = {"N": 3, "AFIB": 3}
        with self.assertRaises(ValueError): self.metadata()

    def test_comparator_artifact_must_belong_to_received_inventory(self):
        self.diagnostics["comparisons"][1]["candidate_spec"]["checkpoint_hashes"] = ["f" * 64]
        with self.assertRaises(ValueError): self.metadata()

    def test_additional_support_counts_must_match_received_population(self):
        for key in ("new_predictions_needed_for_pure_10_5", "new_predictions_needed_for_full_10_5"):
            diagnostics, base, inventory = report_fixture()
            diagnostics["comparisons"][1][key] += 1
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)

    def test_empty_comparators_and_duplicate_ids_are_rejected(self):
        self.diagnostics["comparisons"] = []
        with self.assertRaises(ValueError): self.metadata()
        self.diagnostics, self.base, self.inventory = report_fixture()
        self.diagnostics["comparisons"][1]["candidate_id"] = self.diagnostics["comparisons"][0]["candidate_id"]
        with self.assertRaises(ValueError): self.metadata()

    def test_matrix_class_order_must_agree_with_table(self):
        self.diagnostics["comparisons"][0]["candidate"]["row_order"] = ["AFIB", "N"]
        with self.assertRaises(ValueError): self.metadata()

    def test_inconsistent_coverage_and_missing_counts_are_rejected(self):
        for key, value in (("coverage", .5), ("unavailable", 1), ("answered", 5)):
            diagnostics, base, inventory = report_fixture()
            diagnostics["comparisons"][1]["candidate"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)

    def test_boolean_and_nonfinite_coverage_are_rejected(self):
        for value in (True, float("nan"), float("inf"), -1, 2):
            diagnostics, base, inventory = report_fixture()
            diagnostics["comparisons"][0]["candidate"]["coverage"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)

    def test_counts_require_integers_even_when_values_compare_equal(self):
        for key, value in (("n", 6.0), ("answered", 6.0), ("unavailable", False), ("FN", True)):
            diagnostics, base, inventory = report_fixture()
            diagnostics["comparisons"][0]["candidate"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)

    def test_missing_predictions_are_shown_without_hiding_them(self):
        item = self.diagnostics["comparisons"][0]
        item["candidate"] = metric([[3, 0, 1], [1, 1, 0]])
        item["by_participant"]["mitdb_subject_108"]["candidate"] = metric([[3, 0, 1], [0, 0, 0]])
        document = render_audit(self.diagnostics, self.base, self.inventory)
        parsed = TableParser(); parsed.feed(document)
        self.assertEqual(parsed.rows[1][-1], "83.33 % / 1")
        self.assertIn("V3 100.00 %", document)

    def test_nonfinite_archived_metrics_are_rejected(self):
        for value in (float("nan"), float("inf"), -0.1, 1.1, True):
            diagnostics, base, inventory = report_fixture()
            diagnostics["comparisons"][0]["candidate"]["macro_f1"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit_metadata(diagnostics, base, inventory)

    def test_non_estimable_metric_is_explicit_in_table(self):
        self.diagnostics["comparisons"][0]["candidate"]["macro_f1"] = None
        document = render_audit(self.diagnostics, self.base, self.inventory)
        parsed = TableParser(); parsed.feed(document)
        self.assertEqual(parsed.rows[1][1], "No estimable")


class ReportTraceTests(unittest.TestCase):
    def test_all_four_cards_and_pending_states_are_preserved(self):
        bundle = card_bundle(emulate_real_contract=True)
        before = copy.deepcopy(bundle)
        document = render(bundle)
        for outcome, card in bundle["cards"].items():
            self.assertIn(f'id="{outcome}"', document)
            self.assertIn(f'href="#{outcome}"', document)
            self.assertIn(card["identity"]["job_id"], document)
            self.assertIn(f"{card['calculation']['score_afib']:.17g}", document)
            self.assertEqual(card["ecg_attribution"]["status"], "no calculada")
            self.assertEqual(card["expert_review"]["status"], "pendiente de revisión experta")
        self.assertEqual(document.count("Atribución al ECG: <b>no calculada</b>"), 4)
        self.assertEqual(document.count("Revisión de Carlos: <b>pendiente</b>"), 4)
        self.assertEqual(bundle, before)

    def test_artificial_card_cannot_be_rendered_as_real_evidence(self):
        with self.assertRaises(ValueError): render(card_bundle())

    def test_missing_outcome_cannot_leave_false_four_card_heading(self):
        bundle = card_bundle(emulate_real_contract=True); bundle["cards"].pop("FN")
        with self.assertRaises(ValueError): render(bundle)

    def test_outcome_labels_cannot_disagree_with_card_reference(self):
        bundle = card_bundle(emulate_real_contract=True)
        bundle["cards"]["TN"], bundle["cards"]["FP"] = bundle["cards"]["FP"], bundle["cards"]["TN"]
        with self.assertRaises(ValueError): render(bundle)

    def test_computed_attribution_cannot_be_hidden_by_fixed_pending_text(self):
        bundle = card_bundle(emulate_real_contract=True)
        bundle["cards"]["TP"]["ecg_attribution"]["status"] = "calculada"
        with self.assertRaises(ValueError): render(bundle)

    def test_expert_verdict_cannot_be_hidden_by_fixed_pending_text(self):
        bundle = card_bundle(emulate_real_contract=True)
        bundle["cards"]["FP"]["expert_review"]["judgment"] = "artificial verdict"
        with self.assertRaises(ValueError): render(bundle)

    def test_changed_real_calculation_is_rejected_before_render(self):
        bundle = card_bundle(emulate_real_contract=True)
        bundle["cards"]["FN"]["calculation"]["score_afib"] = .8
        with self.assertRaises(ValueError): render(bundle)


if __name__ == "__main__":
    unittest.main()
