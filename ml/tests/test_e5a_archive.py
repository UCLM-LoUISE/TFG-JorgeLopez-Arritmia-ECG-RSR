"""Artificial E5-A archives only: no checkpoints, RAW, networks or test data."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from ml.src.rhythm.e5a_archive import (
    ArchivedPrediction, CandidateSpec, SegmentIdentity, compare_candidates,
    expected_index, index_predictions, metrics,
)
from ml.scripts.e5a_compare_archives import array_predictions, neural_preparation, write_new


def ident(index=0, label="N", **changes):
    record = "108" if label == "N" else "203"
    values = dict(dataset="mitbih_original", version="1.0.0", record_id=record,
                  group_id="mitdb_subject_" + record, split="validation", channel="MLII",
                  unit="mV", clock_id=record + "/source-index", start_tick=index * 3600,
                  end_tick=(index + 1) * 3600, ticks_per_second=360, reference=label)
    values.update(changes)
    return SegmentIdentity(**values)


def candidate(name="reference", checkpoint="a", **changes):
    base = CandidateSpec(name, "CNN", "rhythm_N_AFIB", ("N", "AFIB"), "annotated_N_rhythm",
                         (checkpoint * 64,), "ownprep", "afib_score", "archived argmax", "COMPLETED")
    return replace(base, **changes)


def pred(identity, label="reference", **changes):
    label = identity.reference if label == "reference" else label
    base = ArchivedPrediction(identity, label, .8 if label == "AFIB" else .1, "afib_score")
    return replace(base, **changes)


class IdentityAndEligibility(unittest.TestCase):
    def test_test_reserved_and_unknown_splits_rejected(self):
        for split in ("test", "heldout", "unknown"):
            with self.subTest(split=split), self.assertRaisesRegex(ValueError, "reserved"):
                ident(split=split)

    def test_reserved_record_cannot_claim_development_split(self):
        for record in ("101", "221"):
            for split in ("train", "validation"):
                with self.subTest(record=record, split=split), self.assertRaisesRegex(ValueError, "unauthorized"):
                    ident(record_id=record, split=split)

    def test_201_202_are_same_participant(self):
        for record in ("201", "202"):
            valid = ident(record_id=record, group_id="mitdb_subject_201_202", split="train")
            self.assertEqual(valid.group_id, "mitdb_subject_201_202")
            with self.assertRaisesRegex(ValueError, "shared_participant"):
                replace(valid, group_id="mitdb_subject_" + record)

    def test_exact_integer_support_required(self):
        for field, value in (("start_tick", 1.2), ("end_tick", 0), ("ticks_per_second", 0)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                ident(**{field: value})

    def test_duplicate_expected_and_prediction_support_rejected(self):
        i = ident()
        with self.assertRaisesRegex(ValueError, "duplicate_expected"):
            expected_index([i, i])
        with self.assertRaisesRegex(ValueError, "duplicate_prediction"):
            index_predictions([i], [pred(i), pred(i)])

    def test_classes_order_and_N_semantics_are_not_implicitly_converted(self):
        for changes in ({"class_order": ("AFIB", "N")}, {"class_order": ("N", "S", "V", "F", "Q")},
                        {"task": "AFIB_versus_other"}, {"n_meaning": "all_non_AFIB"}):
            with self.subTest(changes=changes):
                self.assertFalse(candidate(**changes).eligibility()["comparable_task"])

    def test_shared_checkpoint_is_not_additional_expert(self):
        baseline = candidate(checkpoint_hashes=("a" * 64, "b" * 64, "c" * 64))
        shared = candidate("v2", "a").eligibility(baseline)
        self.assertTrue(shared["comparable_task"])
        self.assertFalse(shared["independent_additional_expert"])
        self.assertEqual(shared["shared_checkpoints_with_reference"], ["a" * 64])

    def test_duplicated_checkpoint_inside_candidate(self):
        info = candidate(checkpoint_hashes=("a" * 64,) * 2).eligibility()
        self.assertIn("duplicate_checkpoint_inside_candidate", info["reasons"])

    def test_failed_campaign_is_descriptive_only(self):
        info = candidate(campaign_state="FAILED").eligibility()
        self.assertTrue(info["comparable_task"])
        self.assertFalse(info["independent_additional_expert"])
        self.assertIn("campaign_not_completed", info["admission_reasons"])

    def test_missing_rule_or_hash_fails_eligibility(self):
        self.assertFalse(candidate(decision_rule=None).eligibility()["comparable_task"])
        self.assertFalse(candidate(checkpoint_hashes=("unknown",)).eligibility()["comparable_task"])

    def test_andreotti_is_explicitly_excluded(self):
        self.assertFalse(candidate(name="Andreotti").eligibility()["comparable_task"])

    def test_same_timestamp_other_channel_version_or_unit_does_not_join(self):
        a = ident()
        for changes in ({"channel": "V5"}, {"version": "2.0.0"}, {"unit": "ADC"},
                        {"clock_id": "otherclock"}, {"ticks_per_second": 250},
                        {"start_tick": 1}, {"end_tick": 3599}):
            with self.subTest(changes=changes):
                b = replace(a, **changes)
                out = compare_candidates(candidate(), candidate("other", "b"), [a], [b], [pred(a)], [pred(b)])
                self.assertEqual(out["intersection"]["windows"], 0)
                self.assertEqual(out["outside_baseline_only"]["windows"], 1)

    def test_reference_disagreement_is_rejected_not_dropped(self):
        a = ident()
        b = replace(a, reference="AFIB")
        with self.assertRaisesRegex(ValueError, "reference_disagreement"):
            compare_candidates(candidate(), candidate("other", "b"), [a], [b], [pred(a)], [pred(b)])

    def test_prediction_identity_must_match_expected(self):
        a = ident()
        with self.assertRaisesRegex(ValueError, "outside_expected"):
            index_predictions([a], [pred(replace(a, channel="V5"))])


class DescriptiveMetrics(unittest.TestCase):
    def test_shuffled_rows_are_joined_by_identity(self):
        ids = [ident(0), ident(1, "AFIB")]
        rows = [pred(i) for i in reversed(ids)]
        self.assertEqual(metrics(ids, index_predictions(ids, rows))["matrix"], [[1, 0, 0], [0, 1, 0]])

    def test_missing_result_keeps_denominator_and_is_not_N(self):
        ids = [ident(0), ident(1, "AFIB")]
        out = metrics(ids, index_predictions(ids, [pred(ids[0])]))
        self.assertEqual(out["matrix"], [[1, 0, 0], [0, 0, 1]])
        self.assertEqual(out["coverage"], .5)
        self.assertEqual(out["macro_f1"], .5)
        self.assertEqual(out["FN"], 0)
        self.assertEqual(out["unavailable_AFIB"], 1)

    def test_failed_nonfinite_and_out_of_range_count_unavailable(self):
        i = ident(label="AFIB")
        for row in (pred(i, status="FAILED"), pred(i, score=float("nan")),
                    pred(i, score=float("inf")), pred(i, score=-.1), pred(i, score=1.1)):
            with self.subTest(row=row):
                out = metrics([i], {i: row})
                self.assertEqual(out["unavailable_AFIB"], 1)
                self.assertEqual(out["matrix"][1][0], 0)

    def test_scores_without_historical_label_do_not_invent_threshold(self):
        i = ident()
        self.assertIsNone(pred(i, score=.99, label=None).usable()[0])

    def test_label_only_has_usable_historical_decision(self):
        self.assertEqual(pred(ident(), score=None, score_kind="label_only").usable(), ("N", None))

    def test_margin_is_not_limited_to_probability_range(self):
        self.assertEqual(pred(ident(), score=-42, score_kind="margin").usable(), ("N", None))

    def test_zero_denominator_and_single_class_macro_are_not_estimated(self):
        self.assertIsNone(metrics([], {})["macro_f1"])
        self.assertIsNone(metrics([], {})["coverage"])
        i = ident()
        self.assertIsNone(metrics([i], {i: pred(i)})["macro_f1"])

    def test_candidate_can_correct_errors_and_introduce_more(self):
        ids = [ident(n, "N" if n < 4 else "AFIB") for n in range(8)]
        baseline = ["AFIB", "N", "N", "AFIB", "N", "AFIB", "AFIB", "N"]
        other = ["N", "AFIB", "AFIB", "AFIB", "AFIB", "N", "AFIB", "N"]
        out = compare_candidates(candidate(), candidate("other", "b"), ids, ids,
                                 [pred(i, label=l) for i, l in zip(ids, baseline)],
                                 [pred(i, label=l) for i, l in zip(ids, other)])
        errors = out["errors"]
        self.assertEqual([errors[k] for k in ("baseline_error_corrected", "new_candidate_error", "both_wrong", "both_correct")],
                         [2, 3, 2, 1])
        self.assertEqual(out["by_class"]["N"]["disagreement"], 3)
        self.assertEqual(out["by_class"]["AFIB"]["disagreement"], 2)
        self.assertIsNone(out["by_participant"]["mitdb_subject_108"]["candidate"]["macro_f1"])

    def test_unavailable_pair_is_neither_corrected_nor_new_error(self):
        i = ident()
        out = compare_candidates(candidate(), candidate("other", "b"), [i], [i], [pred(i)], [])
        self.assertEqual(out["errors"]["candidate_unavailable"], 1)
        self.assertEqual(out["errors"]["new_candidate_error"], 0)
        self.assertEqual(out["candidate"]["unavailable"], 1)

    def test_margin_score_correlation_not_reported_as_probability(self):
        i = ident()
        out = compare_candidates(candidate(), candidate("svm", "b", score_kind="margin"), [i], [i],
                                 [pred(i)], [pred(i, score_kind="margin", score=-4)])
        self.assertEqual(out["score_relation"]["status"], "not_comparable")

    def test_score_semantics_must_match_candidate_spec(self):
        i = ident()
        with self.assertRaisesRegex(ValueError, "candidate_score_semantics"):
            compare_candidates(candidate(), candidate("svm", "b", score_kind="margin"),
                               [i], [i], [pred(i)], [pred(i)])


class ArchiveAdaptersAndDestinations(unittest.TestCase):
    def test_fcn_requires_its_train_fitted_transform(self):
        self.assertIn("train-fitted", neural_preparation("FCN", transform={
            "method": "train_global_zscore_v1", "dtype_output": "float32", "window_samples": 3600}))
        with self.assertRaisesRegex(ValueError, "training_transform"):
            neural_preparation("FCN", transform={"method": "identity"})

    def test_tst_and_sequences_preserve_external_identity(self):
        cfg = {"input": {"preparation": "identity", "dtype": "float32", "window_samples": 3600,
                         "sampling_rate_hz": 360, "source_unit": "mV"}}
        for family in ("TST", "BiLSTM", "TCN"):
            self.assertIn("no external normalization", neural_preparation(family, configuration=cfg))
        cfg["input"]["preparation"] = "train_global_zscore_v1"
        with self.assertRaisesRegex(ValueError, "identity_input"):
            neural_preparation("TST", configuration=cfg)

    def test_within_archive_columns_use_ID_not_reference_order(self):
        refs = {"a": ident(), "b": ident(1, "AFIB")}
        rows = array_predictions({"ids": ["b", "a"], "predictions": [1, 0], "scores": [.9, .1]},
                                 "ids", "predictions", refs, "afib_score")
        self.assertEqual(metrics(refs.values(), index_predictions(refs.values(), rows))["macro_f1"], 1)

    def test_unequal_columns_or_unknown_ID_rejected(self):
        refs = {"a": ident()}
        for payload in ({"ids": ["a"], "predictions": [], "scores": []},
                        {"ids": ["unknown"], "predictions": [0], "scores": [.1]}):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                array_predictions(payload, "ids", "predictions", refs, "afib_score")

    def test_output_is_exclusive_and_roundtrips(self):
        with tempfile.TemporaryDirectory() as tmp:
            rel = "private/e5a-auditoria-ensemble/artificial/diagnostics.json"
            write_new(tmp, rel, {"artificial": True})
            self.assertEqual(json.loads((Path(tmp) / rel).read_text()), {"artificial": True})
            with self.assertRaisesRegex(ValueError, "output_exists"):
                write_new(tmp, rel, {})

    def test_output_escape_other_delivery_absolute_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel in ("private/e5a-auditoria-ensemble/../outside.json", "private/e4c3/receipt.json", "/tmp/receipt.json"):
                with self.subTest(rel=rel), self.assertRaises(ValueError):
                    write_new(tmp, rel, {})
            base = Path(tmp) / "private/e5a-auditoria-ensemble"
            base.mkdir(parents=True)
            (base / "escape").symlink_to(Path(tmp), target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "output_symlink"):
                write_new(tmp, "private/e5a-auditoria-ensemble/escape/out.json", {})


if __name__ == "__main__":
    unittest.main()
