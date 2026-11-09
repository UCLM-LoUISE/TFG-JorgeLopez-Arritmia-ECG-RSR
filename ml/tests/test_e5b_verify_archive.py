"""Artificial provenance attacks; no real campaign, estimator or trained model."""
from copy import deepcopy
import inspect
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from ml.scripts import e5b_verify_archive as verify
from ml.scripts.e5b_export import export
from ml.tests.test_e5b_audit import example_campaign


def write_json(path, data):
    path.write_text(json.dumps(data, sort_keys=True, indent=2), encoding="utf-8")


def read_json(path):
    return json.loads(path.read_text())


def fixture(directory):
    manifest, cohort, calibrators, _, ledger = example_campaign()
    for support in cohort["supports"]:
        support["participant_id"] = "mitdb_subject_" + support["participant"]
    cohort["execution_context"] = "artificial fixture; no trained models"
    for spec in manifest["sets"].values():
        spec["block_order"] = list(spec["blocks"])
    for cal in calibrators.values():
        cal["schema"] = "e5b.sigmoid.v1"
    manifest["cohort_hash"] = verify.canonical_hash(cohort)
    evaluations, candidates = [], {}
    for rep in manifest["repetitions"]:
        if rep["sensitivity"]:
            continue
        rid = rep["id"]
        candidates[rid] = {}
        supports = [s for s in cohort["supports"] if s["participant"] in rep["evaluation_participants"]]
        fit_supports = [s for s in cohort["supports"] if s["participant"] in rep["fit_participants"]]
        for level, spec in manifest["sets"].items():
            weights = [1 / len(spec["block_order"])] * len(spec["block_order"])
            candidates[rid][level] = [{"id": "artificial-chosen", "weights": weights,
                                      "metrics": verify._metrics([s["truth"] for s in fit_supports], [s["truth"] for s in fit_supports])}]
            members = [e for group in spec["blocks"].values() for e in group]
            scores = []
            for support in supports:
                block_values = [sum(verify.independent.calibrated_score(cohort["native_scores"][e][support["id"]], manifest["experts"][e]["score_kind"], 1., 0.) for e in spec["blocks"][b]) / len(spec["blocks"][b]) for b in spec["block_order"]]
                scores.append(sum(v * w for v, w in zip(block_values, weights)))
            for method in verify.METHODS:
                evaluations.append({"id": "/".join((rid, level, method)), "rep_id": rid, "level": level,
                                    "method": method, "status": "completed", "sensitivity": False,
                                    "fit_participants": rep["fit_participants"], "evaluation_participants": rep["evaluation_participants"],
                                    "ids": [s["id"] for s in supports], "blocks": spec["blocks"], "block_order": spec["block_order"],
                                    "weights": weights, "calibrator_ids": {e: rid + "/" + e for e in members},
                                    "reported_scores": scores, "decisions": [s["truth"] for s in supports],
                                    "metrics": verify._metrics([s["truth"] for s in supports], [s["truth"] for s in supports]),
                                    "selected_candidate_id": "artificial-chosen" if method == "joint" else None})
    inputs = {"manifest.json": manifest, "cohort.json": cohort, "calibrators.json": calibrators,
              "evaluations.json": evaluations, "candidates.json": candidates, "ledger.json": ledger,
              "summary.json": {"fixture": True},
              "audit.json": {"schema": "e5b_independent_audit/1", "status": "passed", "fixture": True},
              "freeze-receipt.json": {"manifest_hash": verify.canonical_hash(manifest), "cohort_hash": verify.canonical_hash(cohort)}}
    for name, value in inputs.items():
        write_json(directory / name, value)
    reseal(directory)
    export(directory)


def reseal(directory):
    sealed = set(verify.CORE) - {"freeze-receipt.json", "audit-receipt.json", "web/index.json"}
    write_json(directory / "audit-receipt.json", {"schema": "e5b_audit_seal/1", "inputs": {name: verify.sha((directory / name).read_bytes()) for name in sealed}})


class ArchiveVerification(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.campaign = self.root / "artificial"
        self.campaign.mkdir()
        fixture(self.campaign)

    def check(self, **kwargs):
        return verify.verify_archive(self.campaign, self.root, strict_population=False, **kwargs)

    def mutate(self, config="P_to_Q/A/uniform", callback=lambda row: None, *, row_index=-1):
        path = self.campaign / "web" / (config.replace("/", "__") + ".json")
        data = read_json(path)
        callback(data["decisions"][row_index])
        write_json(path, data)
        index = read_json(self.campaign / "web/index.json")
        next(c for c in index["configurations"] if c["id"] == config)["decisions_sha256"] = verify.sha(path.read_bytes())
        write_json(self.campaign / "web/index.json", index)

    def test_full_24_configurations_and_all_last_rows_reconstructed(self):
        report = self.check()
        self.assertEqual(report["configuration_count"], 24)
        self.assertEqual(report["decisions_checked"], 96)
        self.assertEqual(report["calibrators_checked"], 112)
        self.assertEqual(report["new_model_inferences"], 0)
        self.assertFalse(report["trust"]["digital_signature"])
        self.assertFalse(report["trust"]["external_authenticity_proven"])

    def test_verifier_has_no_runner_exporter_or_estimator_dependency(self):
        source = inspect.getsource(verify)
        for forbidden in ("from ml.src.rhythm", "import sklearn", "from ml.scripts.e5b_export", "from ml.scripts.e5b_run"):
            self.assertNotIn(forbidden, source)

    def test_bytes_hash_differs_from_canonical_and_is_used_at_correct_boundary(self):
        result = self.check()
        self.assertNotEqual(result["canonical_hashes"]["manifest"], result["byte_hashes"]["manifest.json"])
        self.check(expected_manifest_sha256=result["canonical_hashes"]["manifest"])
        with self.assertRaisesRegex(verify.AuditError, "external_manifest_anchor"):
            self.check(expected_manifest_sha256=result["byte_hashes"]["manifest.json"])

    def test_rehashed_index_cannot_bypass_pinned_external_anchor(self):
        digest = verify.sha((self.campaign / "web/index.json").read_bytes())
        self.mutate(callback=lambda row: row["reference"].update(label="AFIB"))
        with self.assertRaisesRegex(verify.AuditError, "external_index_anchor"):
            self.check(expected_index_sha256=digest)

    def test_last_decision_of_last_configuration_checked(self):
        self.mutate("Q_to_P/C_hier/joint", lambda row: row["result"].update(score=.7))
        with self.assertRaisesRegex(verify.AuditError, "Q_to_P/C_hier/joint.*result"):
            self.check()

    def test_reference_cannot_be_changed_without_changing_frozen_cohort(self):
        self.mutate(callback=lambda row: row["reference"].update(label="AFIB"))
        with self.assertRaisesRegex(verify.AuditError, "reference"):
            self.check()

    def test_score_vote_contribution_and_weight_attacks(self):
        original = (self.campaign / "web/P_to_Q__A__uniform.json").read_bytes()
        for field, value in (("native_score", .2), ("transformed_score", .2), ("vote", "AFIB"),
                             ("contribution", .3), ("effective_weight", 1.)):
            (self.campaign / "web/P_to_Q__A__uniform.json").write_bytes(original)
            self.mutate(callback=lambda row, f=field, v=value: row["experts"][0].update({f: v}))
            with self.subTest(field=field), self.assertRaises(verify.AuditError):
                self.check()

    def test_wrong_calibrator_hash_and_checkpoint_rejected(self):
        self.mutate(callback=lambda row: row["experts"][0]["calibrator"].update(sha256="0" * 64))
        with self.assertRaisesRegex(verify.AuditError, "calibrator.sha256"):
            self.check()

    def test_checkpoint_duplicate_rejected(self):
        self.mutate(callback=lambda row: row["experts"][1].update(checkpoint_sha256s=row["experts"][0]["checkpoint_sha256s"]))
        with self.assertRaises(verify.AuditError):
            self.check()

    def test_both_repetitions_reject_wrong_adjustment_populations(self):
        for rid, wrong in (("P_to_Q", ["108", "118", "209", "212"]), ("Q_to_P", ["116", "212", "233", "203"])):
            self.mutate(rid + "/A/uniform", lambda row: row["weighting"].update(adjustment_participants=wrong))
            with self.subTest(rid=rid), self.assertRaisesRegex(verify.AuditError, "exact_participant_set"):
                self.check()
            # Restore the first repetition before exercising the opposite one.
            for path in (self.campaign / "web").iterdir():
                path.unlink()
            (self.campaign / "web").rmdir()
            export(self.campaign)

    def test_additional_missing_and_duplicate_fit_people_rejected(self):
        path = self.campaign / "web/P_to_Q__A__uniform.json"
        raw = path.read_bytes()
        for people in (["108", "118", "209"], ["108", "118", "209", "203", "212"], ["108", "118", "209", "203", "203"]):
            path.write_bytes(raw)
            self.mutate(callback=lambda row: row["experts"][0]["calibrator"].update(adjustment_participants=people))
            with self.subTest(people=people), self.assertRaisesRegex(verify.AuditError, "exact_participant_set"):
                self.check()

    def test_set_order_is_accepted_without_relaxing_population(self):
        self.mutate(callback=lambda row: row["experts"][0]["calibrator"]["adjustment_participants"].reverse())
        self.assertEqual(self.check()["status"], "passed")

    def test_hierarchical_leaf_wrong_population_rejected(self):
        self.mutate("Q_to_P/C_hier/joint", lambda row: row["experts"][0]["leaves"][0]["calibrator"].update(adjustment_participants=list(verify.independent.BLOCK_P)))
        with self.assertRaisesRegex(verify.AuditError, "exact_participant_set"):
            self.check()

    def test_repetition_identity_and_support_must_match(self):
        self.mutate(callback=lambda row: row["identity"].update(record_id="108", participant_id="108"))
        with self.assertRaisesRegex(verify.AuditError, "identity"):
            self.check()

    def test_duplicates_or_missing_configurations_rejected(self):
        path = self.campaign / "web/index.json"
        index = read_json(path)
        index["configurations"][-1] = deepcopy(index["configurations"][0])
        write_json(path, index)
        with self.assertRaisesRegex(verify.AuditError, "exact_24"):
            self.check()

    def test_duplicate_window_identity_rejected(self):
        path = self.campaign / "web/P_to_Q__A__uniform.json"
        payload = read_json(path)
        payload["decisions"][-1] = deepcopy(payload["decisions"][0])
        write_json(path, payload)
        self.mutate()
        with self.assertRaisesRegex(verify.AuditError, "support_inventory"):
            self.check()

    def test_other_campaign_and_cohort_provenance_rejected(self):
        self.mutate(callback=lambda row: row["provenance"].update(cohort_sha256="0" * 64))
        with self.assertRaisesRegex(verify.AuditError, "provenance"):
            self.check()

    def test_attribution_and_review_cannot_be_promoted(self):
        self.mutate(callback=lambda row: row["explanation"].update(expert_review="approved"))
        with self.assertRaisesRegex(verify.AuditError, "explanation"):
            self.check()

    def test_hash_mismatch_and_symlink_rejected(self):
        path = self.campaign / "web/P_to_Q__A__uniform.json"
        path.write_text(path.read_text() + " ")
        with self.assertRaisesRegex(verify.AuditError, "decision_file_hash"):
            self.check()
        external = self.root / "external.json"
        path.rename(external)
        path.symlink_to(external)
        with self.assertRaisesRegex(verify.AuditError, "symlink"):
            self.check()

    def test_path_traversal_rejected(self):
        with self.assertRaisesRegex(verify.AuditError, "unsafe_path"):
            verify.read_snapshot(self.campaign, "../anything")

    def test_directory_swapped_to_symlink_before_open_never_reads_external_file(self):
        inside = self.campaign / "racing"
        inside.mkdir()
        (inside / "file.json").write_text("allowed fixture")
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "file.json").write_text("external fixture must not be read")
        original_open = os.open
        def racing_open(name, flags, *args, **kwargs):
            if name == "racing":
                inside.rename(self.campaign / "retained-original")
                inside.symlink_to(outside, target_is_directory=True)
            return original_open(name, flags, *args, **kwargs)
        with patch.object(verify.os, "open", side_effect=racing_open):
            with self.assertRaisesRegex(verify.AuditError, "symlink_or_non_directory"):
                verify.read_snapshot(self.campaign, "racing/file.json")

    def test_directory_swapped_after_open_keeps_descriptor_and_rejects_changed_path(self):
        inside = self.campaign / "pinned"
        inside.mkdir()
        (inside / "file.json").write_text("allowed fixture")
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "file.json").write_text("external fixture must not be read")
        original_open, observed = os.open, []
        def racing_open(name, flags, *args, **kwargs):
            if name == "file.json":
                inside.rename(self.campaign / "retained-original")
                inside.symlink_to(outside, target_is_directory=True)
            descriptor = original_open(name, flags, *args, **kwargs)
            if name == "file.json":
                observed.append(os.pread(descriptor, 100, 0))
            return descriptor
        with patch.object(verify.os, "open", side_effect=racing_open):
            with self.assertRaisesRegex(verify.AuditError, "directory_changed_during_read"):
                verify.read_snapshot(self.campaign, "pinned/file.json")
        self.assertEqual(observed, [b"allowed fixture"])

    def test_root_with_symlink_ancestor_is_rejected(self):
        actual = self.root / "real"
        actual.mkdir()
        (actual / "child").mkdir()
        (actual / "child/file.json").write_text("fixture")
        link = self.root / "alias"
        link.symlink_to(actual, target_is_directory=True)
        with self.assertRaisesRegex(verify.AuditError, "symlink_or_non_directory"):
            verify.read_snapshot(link / "child", "file.json")

    def test_duplicate_json_keys_and_nonfinite_rejected(self):
        for raw in ('{"a":1,"a":2}', '{"a":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(verify.AuditError):
                verify._json(raw)

    def test_preserved_zip_compares_all_35_files(self):
        archive = self.root / "preserved.zip"
        with zipfile.ZipFile(archive, "w") as target:
            for path in self.campaign.rglob("*.json"):
                target.write(path, str(Path(self.campaign.name) / path.relative_to(self.campaign)))
        result = self.check(original_zip=archive, expected_zip_sha256=verify.sha(archive.read_bytes()))
        self.assertEqual(result["trust"]["zip_entries_compared"], 35)
        self.mutate(callback=lambda row: row.update(unused_extra_field=True))
        with self.assertRaisesRegex(verify.AuditError, "preserved_zip_mismatch"):
            self.check(original_zip=archive)

    def test_zip_pin_cannot_be_claimed_without_reading_the_zip(self):
        with self.assertRaisesRegex(verify.AuditError, "zip_pin_requires_preserved_zip"):
            self.check(expected_zip_sha256="0" * 64)

    def test_receipt_is_exclusive_and_not_overwritten(self):
        output = self.root / "receipt.json"
        output.write_text("existing")
        with self.assertRaisesRegex(verify.AuditError, "receipt_already_exists"):
            verify.main(["--campaign", str(self.campaign), "--output", str(output)])
        self.assertEqual(output.read_text(), "existing")

    def test_historical_receipt_drift_rejected(self):
        path = self.campaign / "calibrators.json"
        path.write_text(path.read_text() + "\n")
        with self.assertRaisesRegex(verify.AuditError, "historical_audit_bytes"):
            self.check()


if __name__ == "__main__":
    unittest.main()
