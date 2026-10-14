"""Fixtures adversariales sin ECG, modelos, QRS ni test científico."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import evaluation_guards as guards


def identity():
    return {"task_id": guards.TASK_ID, "split_sha256": guards.SPLIT_SHA,
            "preparation_ref": guards.PREPARATION_REF, "label_mapping": {"N": 0, "AFIB": 1},
            "positive_class": 1, "channel": "MLII", "units": "mV", "fs_hz": 360,
            "duration_s": 10, "samples": 3600, "stride_samples": 3600,
            "grid_origin_sample": 0, "purity": 1.0, "split": "validation",
            "population_ids_sha256": guards.digest_json(["fixture_1"]),
            "reference_sha256": "1" * 64, "reference_rows_sha256": "2" * 64}


def partitions():
    return {"train": {"records": ["201", "202"], "groups": ["mitdb_subject_201_202"]},
            "validation": {"records": ["203"], "groups": ["mitdb_subject_203"]}}


def row(rid="201"):
    return {"window_id": rid + "_0", "record_id": rid, "group_id": "mitdb_subject_201_202",
            "split": "train", "clock_id": f"mitbih_original/1.0.0/{rid}/epoch_0",
            "start_sample": 0, "end_sample": 3600, "target_class": 0, "pure_label": "(N",
            "duration_s": 10, "fs_hz": 360, "channel_name": "MLII", "units": "mV",
            "complete": True, "eligible": True, "reference_purity": 1.0}


class IdentityAndAlignmentTests(unittest.TestCase):
    def test_canonical_hash_order_utf8_and_nonfinite(self):
        self.assertEqual(guards.digest_json({"ñ": 1, "a": 2}),
                         guards.digest_json({"a": 2, "ñ": 1}))
        with self.assertRaises(ValueError):
            guards.digest_json({"value": float("nan")})

    def test_identity_exact_no_retyping_or_missing_fields(self):
        guards.validate_scientific_identity(identity(), identity())
        for key, value in (("task_id", "heartbeat_N_S_V_F_Q"), ("split_sha256", "2" * 64),
                           ("label_mapping", {"N": 1, "AFIB": 0}), ("samples", 187),
                           ("units", "ADC_count"), ("positive_class", True)):
            with self.subTest(key=key):
                changed = identity()
                changed[key] = value
                with self.assertRaises(ValueError):
                    guards.validate_scientific_identity(changed, identity())
                with self.assertRaises(ValueError):
                    guards.validate_scientific_identity(changed, changed)

    def test_empty_or_malformed_identity(self):
        for value in ({}, None, {"a": float("inf")}):
            with self.assertRaises((ValueError, TypeError)):
                guards.validate_identity(value, identity())

    def test_population_signature_incompatible(self):
        changed = identity()
        changed["population_ids_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            guards.validate_identity(changed, identity())

    def test_alignment_order_duplicates_missing_and_foreign(self):
        guards.assert_alignment(["a", "b"], X=["a", "b"], predictions=["a", "b"])
        for ids in (["b", "a"], ["a", "a"], ["a"], ["a", "c"], ["a", None]):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                guards.assert_alignment(["a", "b"], mask_ids=ids)


class FeatureTests(unittest.TestCase):
    def validate(self, X, names=("std", "rms"), ids=("a", "b"), **kwargs):
        guards.validate_feature_input(X, feature_names=names, allowed_feature_names=["std", "rms"],
                                      window_ids=ids, authorized_ids=["a", "b"], **kwargs)

    def test_numeric_features_only(self):
        self.validate([[1., 2.], [3., 4.]])

    def test_privileged_and_nested_columns(self):
        for name in ("label", "annotations", "group_id", "target_class", "pure_label", "split"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.validate([[1, 2], [3, 4]], names=("std", name))
        for X in ([{"std": 1, "label": 0}, {"std": 2, "label": 1}],
                  [[1, {"annotation": 0}], [2, 3]]):
            with self.assertRaises(ValueError):
                self.validate(X)

    def test_features_order_shape_finitude_and_types(self):
        cases = ([[1], [2]], [[1, float("nan")], [2, 3]],
                 [[True, 1], [2, 3]], [["1", 1], [2, 3]], [[1, 2]])
        for X in cases:
            with self.subTest(X=X), self.assertRaises(ValueError):
                self.validate(X)
        with self.assertRaises(ValueError):
            self.validate([[1, 2], [3, 4]], names=("rms", "std"))

    def test_heartbeat_task_rejected(self):
        with self.assertRaises(ValueError):
            self.validate([[1, 2], [3, 4]], task_id="heartbeat_N_S_V_F_Q")


class GroupAndClockTests(unittest.TestCase):
    def test_201_202_share_group_but_keep_clocks(self):
        rows = [row("201"), row("202")]
        guards.validate_development_windows(rows, split="train", partitions=partitions(),
                                            expected_ids=["201_0", "202_0"])

    def test_overlap_and_split_201_202_rejected(self):
        shared = partitions()
        shared["validation"]["groups"].append("mitdb_subject_201_202")
        separate = partitions()
        separate["train"]["records"].remove("202")
        separate["validation"]["records"].append("202")
        for p in (shared, separate):
            with self.assertRaises((ValueError, PermissionError)):
                guards.validate_development_windows([row()], split="train", partitions=p)

    def test_identity_clock_and_window_failures(self):
        changes = {"group_id": "mitdb_subject_201", "clock_id": "concatenated_clock",
                   "start_sample": 1, "end_sample": 3599, "pure_label": "N",
                   "target_class": True, "units": "ADC_count", "eligible": False}
        for key, value in changes.items():
            changed = row()
            changed[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                guards.validate_development_windows([changed], split="train", partitions=partitions())


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.relative = "development/validation/fixture.json"
        self.path = self.root / self.relative
        self.path.parent.mkdir(parents=True)
        self.payload = b'{"fixture": true}\n'
        self.path.write_bytes(self.payload)
        self.artifacts = {self.relative: {"sha256": hashlib.sha256(self.payload).hexdigest(),
                                        "split": "validation", "record_ids": ["203"]}}

    def reader(self):
        return guards.DevelopmentReader(self.root, artifacts=self.artifacts, allowed_records=["203"],
                                        identity=identity(), expected_identity=identity())

    def test_authorized_json_and_hash(self):
        self.assertEqual(self.reader().read_json(self.relative, split="validation"), {"fixture": True})
        self.path.write_text("changed", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.reader().read_bytes(self.relative, split="validation")

    def test_test_and_foreign_path_rejected_before_resolve_and_reader(self):
        reader = self.reader()
        spy = Mock()
        for name, split in (("fake/test/secret.atr", "test"), (self.relative, "test"),
                            ("development/train/forged.json", "validation"),
                            ("../outside.json", "validation"), ("/fake/test.json", "validation")):
            with self.subTest(name=name), patch.object(Path, "resolve", side_effect=AssertionError("resolve called")):
                with self.assertRaises(PermissionError):
                    reader.read_bytes(name, split=split, reader=spy)
                spy.assert_not_called()

    def test_untrusted_manifest_test_and_record_rejected(self):
        for key, value in (("split", "test"), ("record_ids", ["999"])):
            self.artifacts[self.relative][key] = value
            with self.assertRaises(PermissionError):
                self.reader()
            self.artifacts[self.relative] = {"sha256": hashlib.sha256(self.payload).hexdigest(),
                                            "split": "validation", "record_ids": ["203"]}

    def test_foreign_record_cannot_be_disguised_as_development(self):
        self.artifacts[self.relative]["record_ids"] = ["101"]
        spy = Mock()
        with self.assertRaises(PermissionError):
            guards.DevelopmentReader(self.root, artifacts=self.artifacts, allowed_records=["101"],
                                     identity=identity(), expected_identity=identity())
        spy.assert_not_called()

    def test_descriptor_record_ids_must_be_unique_sequence(self):
        for ids in ("203", ["203", "203"], None):
            self.artifacts[self.relative]["record_ids"] = ids
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.reader()

    def test_symlink_rejected_before_reader(self):
        target = self.root / "fixture_target"
        target.write_bytes(self.payload)
        self.path.unlink()
        self.path.symlink_to(target)
        spy = Mock()
        with self.assertRaises(PermissionError):
            self.reader().read_bytes(self.relative, split="validation", reader=spy)
        spy.assert_not_called()

    def test_nonfinite_json_rejected(self):
        data = b'{"bad": NaN}'
        self.path.write_bytes(data)
        self.artifacts[self.relative]["sha256"] = hashlib.sha256(data).hexdigest()
        with self.assertRaises(ValueError):
            self.reader().read_json(self.relative, split="validation")


if __name__ == "__main__":
    unittest.main()
