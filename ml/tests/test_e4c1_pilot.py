"""Artificial fixtures only: no trained checkpoints, original DAT or test data."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from rhythm import e4c1_pilot as pilot


def fixture_inventory():
    selection, annotations = [], {}
    for rid in pilot.VALIDATION:
        source = "fixture/" + rid
        selection.append({"record_id": rid, "group_id": "group_" + rid, "split": "validation",
                          "source_kind": "mitbih", "channel": 0, "channel_name": "MLII", "unit": "mV",
                          "start_tick": 0, "end_tick": 72000, "ticks_per_second": 360,
                          "grid_origin_tick": 0, "source_ref": source,
                          "signal_epoch_id": source + "/epoch", "clock_id": source + "/clock",
                          "source_sha256": {"dat": "a" * 64}, "raw_sha256": "a" * 64})
        annotations[rid] = [{"start_tick": 0, "end_tick": 36000, "label": "(N"},
                            {"start_tick": 36000, "end_tick": 54000, "label": "(AFIB"},
                            {"start_tick": 54000, "end_tick": 72000, "label": "(NOD"}]
    return {"selection": selection, "annotations": annotations, "files": {}, "authority_sha256": "fixture"}


def fixture_job():
    return pilot.select_pilot(fixture_inventory())["jobs"][0]


def fixture_prepared():
    return SimpleNamespace(tensor_sha256="b" * 64,
                           metadata={"output_shape": [1800, 1], "fixture": True})


def fixture_runtime():
    return {"code_sha256": {"fixture.py": "c" * 64}, "checkpoints": ["1" * 64, "2" * 64, "3" * 64],
            "decision_policy_sha256": "d" * 64, "tau_hex": (0.25).hex(),
            "preparation_sha256": "e" * 64, "hardware": "artificial", "dtype": "float32", "threads": 1}


class ReferenceTests(unittest.TestCase):
    def test_semiclosed_exclusive_end_changes_support_reference(self):
        episodes = [{"start_tick": 0, "end_tick": 1800, "label": "(N"},
                    {"start_tick": 1800, "end_tick": 7200, "label": "(AFIB"}]
        self.assertEqual(pilot.support_reference(episodes, 0, 1800)["label"], "N")
        self.assertEqual(pilot.support_reference(episodes, 1800, 3600)["label"], "AFIB")
        self.assertEqual(pilot.support_reference(episodes, 0, 3600)["disposition"], "mixed")

    def test_nonbinary_is_not_normal(self):
        for label in ("(NOD", "(AFL", "unknown", None):
            reference = pilot.support_reference([{"start_tick": 0, "end_tick": 3600, "label": label}], 0, 3600)
            self.assertIsNone(reference["label"])
            self.assertEqual(reference["disposition"], "nonbinary")

    def test_annotation_gaps_not_fabricated(self):
        ref = pilot.support_reference([{"start_tick": 1, "end_tick": 3599, "label": "(N"}], 0, 3600)
        self.assertEqual(ref["disposition"], "uncovered")
        self.assertEqual(ref["covered_ticks"], 3598)
        self.assertIsNone(ref["label"])

    def test_annotation_overlaps_and_reverse_support_rejected(self):
        with self.assertRaises(ValueError):
            pilot.support_reference([{"start_tick": 0, "end_tick": 100, "label": "(N"},
                                     {"start_tick": 90, "end_tick": 200, "label": "(AFIB"}], 0, 200)
        with self.assertRaises(ValueError):
            pilot.support_reference([], 1, 1)

    def test_each_length_has_own_reference_not_long_window_label(self):
        inv = fixture_inventory()
        # Decision at t=100: long support is mixed, five-second tail is AFIB.
        episodes = [{"start_tick": 0, "end_tick": 95 * 360, "label": "(N"},
                    {"start_tick": 95 * 360, "end_tick": 72000, "label": "(AFIB"}]
        inv["annotations"] = {rid: episodes for rid in pilot.VALIDATION}
        result = pilot.select_pilot(inv)
        mixed = [row for row in result["instants"] if row["category"] == "transition"]
        self.assertTrue(mixed)
        at100 = next(row for row in mixed if row["end_tick"] == 100 * 360)
        self.assertEqual(at100["supports"][0]["reference"]["label"], "AFIB")
        self.assertIsNone(at100["supports"][2]["reference"]["label"])
        self.assertIsNone(at100["common_reference"])


class SelectionTests(unittest.TestCase):
    def test_same_original_ends_360_samples_per_second_no_padding(self):
        result = pilot.select_pilot(fixture_inventory())
        self.assertEqual(result["counts"]["instants"], 80)
        self.assertEqual(result["counts"]["ensemble_combinations"], 240)
        for instant in result["instants"]:
            self.assertEqual(instant["end_tick"] % 1800, 0)
            self.assertEqual([s["end_tick"] for s in instant["supports"]], [instant["end_tick"]] * 3)
            self.assertEqual([s["end_tick"] - s["start_tick"] for s in instant["supports"]], [1800, 2520, 3600])
            self.assertTrue(all(s["start_tick"] >= 0 for s in instant["supports"]))

    def test_selection_is_deterministic_and_ignores_prediction_fields(self):
        inv = fixture_inventory()
        original = pilot.select_pilot(inv)
        for row in inv["selection"]:
            row["prediction"] = "N"
            row["score"] = 0.99
        changed = pilot.select_pilot(inv)
        self.assertEqual(original["instants"], changed["instants"])
        self.assertTrue(original["sample_enriched_by_annotations"])

    def test_grid_origin_and_nonaligned_scope(self):
        self.assertEqual(pilot.common_ends(1, 5400), [5400])
        self.assertEqual(pilot.common_ends(0, 3599), [])
        self.assertEqual(pilot.common_ends(0, 3600), [3600])
        self.assertEqual(pilot.common_ends(402058, 432063, ticks_per_second=1000, grid_origin_tick=402058),
                         [412058, 417058, 422058, 427058, 432058])

    def test_group_inventory_cannot_be_arbitrarily_reassigned(self):
        inv = fixture_inventory()
        inv["selection"][0]["record_id"] = "101"
        with self.assertRaises(ValueError):
            pilot.select_pilot(inv)

    def test_bad_counts_clocks_and_sources_rejected(self):
        for limit in (0, 11, True):
            with self.assertRaises(ValueError):
                pilot.select_pilot(fixture_inventory(), per_record=limit)
        with self.assertRaises(ValueError):
            pilot.common_ends(0.0, 3600)
        with self.assertRaises(ValueError):
            pilot.common_ends(3600, 0)
        inv = fixture_inventory()
        inv["selection"][0]["split"] = "test"
        with self.assertRaises(ValueError):
            pilot.select_pilot(inv)

    def test_common_cohort_uses_references_before_technical_success(self):
        result = pilot.select_pilot(fixture_inventory())
        for row in result["instants"]:
            labels = [s["reference"]["label"] for s in row["supports"]]
            self.assertEqual(row["common_reference"], labels[0] if labels[0] is not None and len(set(labels)) == 1 else None)

    def test_predictor_payload_has_no_annotation_or_reference_leak(self):
        row = fixture_job()
        row.update(reference={"label": "AFIB"}, future_annotations={"secret": True}, predicted_class="N")
        result = pilot.predictor_input(row)
        for field in ("reference", "common_reference", "selection_reason", "future_annotations", "predicted_class"):
            self.assertNotIn(field, result)

    def test_predictor_rejects_unsupported_duration_scope_grid(self):
        for changes in ({"length_seconds": 6}, {"end_tick": 1}, {"start_tick": -1},
                        {"route": "original"}, {"source_kind": "other"}):
            row = fixture_job()
            row.update(changes)
            with self.assertRaises(ValueError):
                pilot.predictor_input(row)


class ReaderTests(unittest.TestCase):
    def test_reader_exact_support_no_annotations_no_future(self):
        inv, job = fixture_inventory(), fixture_job()
        ticks = list(range(job["start_tick"], job["end_tick"]))
        calls = []
        def read(root, request, catalog, grant):
            calls.append(request)
            return {"start_tick": ticks[0], "end_tick": ticks[-1] + 1, "annotations": None, "signal": {
                "representation": "raw", "identity": {"source_id": job["source_ref"], "record_id": job["record_id"], "group_id": job["group_id"]},
                "signal_epoch_id": job["signal_epoch_id"], "split": "validation", "processing_ref": None,
                "channel": {"index": 0, "name": "MLII", "lead": "MLII", "unit": "mV"},
                "timebase": {"clock_id": job["clock_id"], "ticks_per_second": 360,
                             "grid_origin_tick": 0, "uniform_period_ticks": 1},
                "raw_ref": "sha256:" + job["raw_sha256"], "provenance": {"source_sha256": job["source_sha256"]},
                "samples": {"values": [float(t) for t in ticks], "time_ticks": ticks, "source_indices": ticks}}}
        with patch.object(pilot.library, "read_authority", return_value=({"catalog": {}}, {}, "fixture")), \
             patch.object(pilot.library, "read_page", side_effect=read):
            values = pilot.read_mitbih_support("/fixture", inv, job)
        self.assertEqual(values, [float(t) for t in ticks])
        self.assertEqual(calls, [{"record_id": job["record_id"], "channel": 0,
                                  "start_tick": job["start_tick"], "count": 1800, "annotations": False}])

    def test_reader_rejects_changed_frozen_identity_before_io(self):
        job = fixture_job()
        job["clock_id"] = "different"
        with patch.object(pilot.library, "read_authority") as authority:
            with self.assertRaises(ValueError):
                pilot.read_mitbih_support("/fixture", fixture_inventory(), job)
            authority.assert_not_called()


class InventoryTests(unittest.TestCase):
    def test_inventory_never_opens_train_or_heldout_source_files(self):
        import wfdb
        from data import audit_mitbih_original
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            split_path = root / pilot.SPLIT_PATH
            split_path.parent.mkdir(parents=True)
            split_path.write_text(json.dumps({"partitions": {
                "validation": {"records": list(pilot.VALIDATION)}, "test": {"records": ["101"]}},
                "excluded_records": [{"record_id": "102"}]}))
            rows = [{"record_id": rid, "group_id": "group_" + rid, "split": "validation", "fs_hz": 360,
                     "samples_per_channel": 7200,
                     "channels": [{"name": "MLII", "index": 0, "unit": "mV"}],
                     "source_sha256": {"dat": "a" * 64, "hea": "a" * 64, "atr": "a" * 64}}
                    for rid in pilot.VALIDATION]
            rows += [{"record_id": rid, "group_id": "mitdb_subject_201_202", "split": "train"}
                     for rid in ("201", "202")]
            context = {"catalog": {"records": rows, "raw_relative_path": "raw"}}
            hashed, opened_headers, opened_annotations = [], [], []
            def hashed_file(path):
                hashed.append(str(Path(path).relative_to(root)))
                return "a" * 64
            def header(path):
                opened_headers.append(Path(path).name)
                return SimpleNamespace(fs=360, sig_len=7200, n_sig=2, sig_name=["MLII", "V1"], units=["mV", "mV"])
            def annotation(path, extension):
                opened_annotations.append(Path(path).name)
                return SimpleNamespace(sample=[], symbol=[], aux_note=[])
            with patch.object(pilot.library, "read_authority", return_value=(context, {}, "fixture")), \
                 patch.object(pilot.library, "validate_request"), \
                 patch.object(pilot, "file_sha256", side_effect=hashed_file), \
                 patch.object(wfdb, "rdheader", side_effect=header), \
                 patch.object(wfdb, "rdann", side_effect=annotation), \
                 patch.object(audit_mitbih_original, "rhythm_episodes", return_value=([
                     {"start_sample": 0, "end_sample": 7200, "label": "(N"}], {})):
                inventory = pilot.audit_sources(root)
            self.assertEqual(opened_headers, list(pilot.VALIDATION))
            self.assertEqual(opened_annotations, list(pilot.VALIDATION))
            self.assertTrue(all(Path(path).stem in pilot.VALIDATION for path in hashed if path.startswith("raw/")))
            self.assertFalse(inventory["held_out_signals_or_annotations_opened"])
            self.assertFalse(inventory["train_signals_opened"])
            self.assertFalse(inventory["raw_amplitudes_decoded"])
            self.assertEqual(inventory["group_201_202"], "mitdb_subject_201_202")

    def test_changed_validation_partition_fails_before_any_source_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / pilot.SPLIT_PATH
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"partitions": {"validation": {"records": ["101"]}}}))
            with patch.object(pilot.library, "read_authority") as authority:
                with self.assertRaisesRegex(ValueError, "validation_partition_changed"):
                    pilot.audit_sources(root)
                authority.assert_not_called()


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "new-experiment.sqlite3"
        self.ledger = pilot.PilotLedger(self.path, "f" * 64)

    def tearDown(self):
        self.ledger.close()
        self.temp.cleanup()

    def run_fake(self, *, job=None, prepared=None, runtime=None, callback=None):
        return pilot.execute_prepared(self.ledger, job or fixture_job(), prepared or fixture_prepared(),
                                      runtime or fixture_runtime(), callback or (lambda index, prep: {"scores": [0.8, 0.2], "logits": [1.0, 0.0]}), tau=0.25)

    def test_every_callback_observes_its_existing_durable_reservation(self):
        seen = []
        def callback(index, prepared):
            check = pilot.sqlite3.connect(self.path)
            try:
                seen.append(check.execute("SELECT status FROM members WHERE member_index=?", (index,)).fetchall())
            finally:
                check.close()
            return {"scores": [0.8, 0.2], "logits": [1.0, 0.0]}
        result = self.run_fake(callback=callback)
        self.assertEqual(result["status"], "COMPLETED")
        self.assertEqual(seen, [[("RESERVED",)]] * 3)
        self.assertEqual(self.ledger.summary()["members_reserved"], 3)

    def test_completed_identity_reused_without_duplicate_forward(self):
        first = self.run_fake()
        second = self.run_fake(callback=lambda *_: self.fail("cached callback must not execute"))
        self.assertFalse(first["reused"])
        self.assertTrue(second["reused"])
        self.assertEqual(self.ledger.summary()["ensembles_reserved"], 1)
        self.assertEqual(self.ledger.summary()["members_reserved"], 3)
        self.assertEqual(self.ledger.summary()["reused"], 1)

    def test_changed_tensor_model_policy_preparation_runtime_do_not_reuse(self):
        self.run_fake()
        changed = SimpleNamespace(tensor_sha256="0" * 64, metadata=fixture_prepared().metadata)
        self.assertFalse(self.run_fake(prepared=changed)["reused"])
        for key, value in (("code_sha256", {"new.py": "0" * 64}), ("checkpoints", ["0" * 64] * 3),
                           ("decision_policy_sha256", "0" * 64), ("preparation_sha256", "0" * 64),
                           ("hardware", "changed"), ("threads", 2)):
            runtime = fixture_runtime()
            runtime[key] = value
            self.assertFalse(self.run_fake(runtime=runtime)["reused"])
        self.assertEqual(self.ledger.summary()["ensembles_reserved"], 8)

    def test_annotation_changes_do_not_alter_full_computational_cache_key(self):
        self.run_fake()
        job = fixture_job()
        job["reference"] = {"label": "AFIB", "disposition": "pure_binary"}
        result = self.run_fake(job=job)
        self.assertTrue(result["reused"])
        # Persisted result is immutable; evaluation must join fresh manifest.
        self.assertNotEqual(result["reference"], job["reference"])

    def test_failure_preserved_and_never_becomes_normal(self):
        def broken(index, prepared):
            raise RuntimeError("fixture interruption")
        result = self.run_fake(callback=broken)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertIsNone(result["predicted_class"])
        self.assertEqual(self.ledger.summary()["ensemble_statuses"], {"FAILED": 1})
        self.assertEqual(self.ledger.summary()["member_statuses"], {"FAILED": 1})
        with self.assertRaisesRegex(ValueError, "explicit_retry"):
            self.run_fake()

    def test_middle_member_failure_retains_success_and_spends_attempts(self):
        def partial(index, prepared):
            if index == 1:
                raise RuntimeError("fixture failure")
            return {"scores": [0.8, 0.2], "logits": [1.0, 0.0]}
        result = self.run_fake(callback=partial)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(len(result["members"]), 1)
        self.assertEqual(self.ledger.summary()["members_reserved"], 2)
        self.assertEqual(self.ledger.summary()["member_statuses"], {"COMPLETED": 1, "FAILED": 1})

    def test_compute_time_is_distinct_from_ledger_wall_time(self):
        result = self.run_fake(callback=lambda *_: {"scores": [0.8, 0.2], "logits": [1.0, 0.0], "forward_seconds": 0.1})
        self.assertEqual(result["inference_seconds"], 0.30000000000000004)
        self.assertGreater(result["operation_wall_seconds"], 0)
        self.assertTrue(all("callback_wall_seconds" in row for row in result["members"]))

    def test_pending_attempt_survives_reopen_and_requires_explicit_retry(self):
        identity = pilot.operation_identity("f" * 64, fixture_job(), fixture_prepared(), fixture_runtime())
        self.ledger.reserve(identity)
        self.ledger.close()
        self.ledger = pilot.PilotLedger(self.path, "f" * 64)
        with self.assertRaisesRegex(ValueError, "explicit_retry"):
            self.ledger.reserve(identity)
        self.ledger.reserve(identity, explicit_retry=True)
        self.assertEqual(self.ledger.summary()["ensembles_reserved"], 2)

    def test_fixed_threshold_is_strict_greater_and_never_recalibrated(self):
        result = self.run_fake(callback=lambda *_: {"scores": [0.75, 0.25], "logits": [1.0, 0.0]})
        self.assertEqual(result["predicted_class"], "N")
        with self.assertRaisesRegex(ValueError, "threshold_identity"):
            pilot.execute_prepared(self.ledger, fixture_job(), fixture_prepared(), fixture_runtime(), lambda *_: {}, tau=0.5)

    def test_budget_cannot_expand_and_reserved_failures_not_refunded(self):
        with self.assertRaises(ValueError):
            pilot.PilotLedger(Path(self.temp.name) / "bad.sqlite3", "f" * 64, ensemble_limit=301)
        limited = pilot.PilotLedger(Path(self.temp.name) / "small.sqlite3", "f" * 64, ensemble_limit=1, member_limit=3)
        try:
            identity = {"protocol_sha256": "f" * 64, "fixture": 1}
            limited.reserve(identity)
            with self.assertRaisesRegex(ValueError, "budget_exhausted"):
                limited.reserve({**identity, "fixture": 2})
            with self.assertRaisesRegex(ValueError, "campaign_changed"):
                pilot.PilotLedger(limited.path, "0" * 64, ensemble_limit=1, member_limit=3)
        finally:
            limited.close()

    def test_duplicate_member_and_early_complete_rejected(self):
        operation = self.ledger.reserve({"protocol_sha256": "f" * 64, "fixture": 1})["operation_id"]
        self.ledger.reserve_member(operation, 0)
        with self.assertRaises(Exception):
            self.ledger.reserve_member(operation, 0)
        with self.assertRaisesRegex(ValueError, "incomplete_ensemble"):
            self.ledger.finish(operation, {})

    def test_foreign_historical_database_is_rejected_without_schema_mutation(self):
        path = Path(self.temp.name) / "historical.sqlite3"
        connection = pilot.sqlite3.connect(path)
        connection.execute("CREATE TABLE operational_journal (id INTEGER)")
        connection.commit()
        connection.close()
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "foreign_ledger_rejected"):
            pilot.PilotLedger(path, "f" * 64)
        self.assertEqual(before, path.read_bytes())

    def test_incomplete_identity_and_invalid_scores_rejected(self):
        with self.assertRaisesRegex(ValueError, "incomplete_runtime_identity"):
            self.run_fake(runtime={"tau_hex": (0.25).hex()})
        result = self.run_fake(callback=lambda *_: {"scores": [float("nan"), 0.2], "logits": [1.0, 0.0]})
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertEqual(self.ledger.summary()["members_reserved"], 1)


if __name__ == "__main__":
    unittest.main()
