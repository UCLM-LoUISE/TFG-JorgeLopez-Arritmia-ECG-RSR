"""Pruebas de entradas FCN con registros ficticios, nunca ECG real."""
from copy import deepcopy
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/rhythm"))
import evaluation_guards as guards
import fcn_data


def fixture_row(rid, start, label):
    split = "train" if rid in ("201", "202") else "validation"
    group = "mitdb_subject_201_202" if split == "train" else f"mitdb_subject_{rid}"
    return {"window_id": f"fixture_{rid}_{start}", "record_id": rid, "group_id": group,
            "split": split, "clock_id": f"mitbih_original/1.0.0/{rid}/epoch_0",
            "start_sample": start, "end_sample": start + 3600, "target_class": label,
            "pure_label": "(N" if label == 0 else "(AFIB", "duration_s": 10,
            "fs_hz": 360, "channel_name": "MLII", "units": "mV",
            "complete": True, "eligible": True, "reference_purity": 1.0}


class MaterializedFixture:
    def __init__(self, root):
        self.root = Path(root)
        self.rows = {"train": [fixture_row("201", 3600, 0), fixture_row("202", 3600, 1)],
                     "validation": [fixture_row("203", 0, 0), fixture_row("203", 3600, 1)]}
        self.contract = {
            "source_refs": {}, "development_partitions": {
                "train": {"records": ["201", "202"], "groups": ["mitdb_subject_201_202"]},
                "validation": {"records": ["203"], "groups": ["mitdb_subject_203"]}},
            "development_index_refs": {"main_index.jsonl": {"sha256": "1" * 64}},
            "population": {},
        }
        self.contract["evaluation_identity"] = {
            "task_id": guards.TASK_ID, "split_sha256": guards.SPLIT_SHA,
            "preparation_ref": guards.PREPARATION_REF, "label_mapping": {"N": 0, "AFIB": 1},
            "positive_class": 1, "channel": "MLII", "units": "mV", "fs_hz": 360,
            "duration_s": 10, "samples": 3600, "stride_samples": 3600,
            "grid_origin_sample": 0, "purity": 1.0, "split": "validation",
            "reference_sha256": "2" * 64,
        }
        self.manifest = {"records": [], "artifacts": {}}
        for offset, rid in enumerate(("201", "202", "203")):
            record = {"record_id": rid, "samples_per_channel": 7200,
                      "split": "train" if rid != "203" else "validation",
                      "group_id": "mitdb_subject_201_202" if rid != "203" else "mitdb_subject_203",
                      "fs_hz": 360, "channel": {"name": "MLII", "units": "mV"}}
            self.manifest["records"].append(record)
            self.write_signal(rid, np.arange(7200, dtype="<f8") + offset * 10000)
        self.refresh_rows()
        self.pin_manifest()
        self.write_baselines()

    def refresh_rows(self):
        for split, rows in self.rows.items():
            self.contract["population"][split] = {
                "windows": len(rows), "by_class": {str(c): sum(r["target_class"] == c for r in rows)
                                                      for c in (0, 1)},
                "groups": len({r["group_id"] for r in rows}),
                "window_ids_sha256": guards.digest_json([r["window_id"] for r in rows]),
            }
        rows = self.rows["validation"]
        self.contract["evaluation_identity"].update({
            "population_ids_sha256": guards.digest_json([r["window_id"] for r in rows]),
            "reference_rows_sha256": guards.digest_json([
                {k: r[k] for k in ("window_id", "target_class", "group_id")} for r in rows]),
        })

    def write(self, relative, payload):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        return hashlib.sha256(payload).hexdigest()

    def write_signal(self, rid, signal):
        stream = io.BytesIO()
        np.save(stream, signal, allow_pickle=False)
        relative = f"signals/{rid}.npy"
        self.manifest["artifacts"][relative] = self.write(f"{fcn_data.SIGNAL_BASE}/{relative}", stream.getvalue())

    def pin_manifest(self):
        self.contract["source_refs"][fcn_data.BUILD_MANIFEST] = self.write(
            fcn_data.BUILD_MANIFEST, json.dumps(self.manifest).encode())

    def write_baselines(self, *, bad_label=False, reverse=False):
        for name, (manifest, predictions, candidate) in fcn_data.HISTORICAL.items():
            stream = io.StringIO(newline="")
            writer = csv.DictWriter(stream, fieldnames=["candidate_id", "record_id", "group_id",
                                                       "window_id", "end_sample", "target_class", "predicted_class"])
            writer.writeheader()
            rows = list(reversed(self.rows["validation"])) if reverse else self.rows["validation"]
            for row in rows:
                values = {k: row[k] for k in ("record_id", "group_id", "window_id", "end_sample", "target_class")}
                values.update(candidate_id=candidate, predicted_class=row["target_class"] if name == "rf_g2" else 0)
                if bad_label:
                    values["target_class"] = 1 - values["target_class"]
                writer.writerow(values)
            sha = self.write(predictions, stream.getvalue().encode())
            self.contract["source_refs"][manifest] = self.write(
                manifest, json.dumps({"artifacts": {predictions: sha}}).encode())


class FCNDataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="fcn_artificial_")
        self.addCleanup(self.tmp.cleanup)
        self.fixture = MaterializedFixture(self.tmp.name)
        self.f = self.fixture
        # Solo el origen del contrato se sustituye. Hashes, DevelopmentReader,
        # decoder NumPy y evaluador compartido se ejercitan realmente.
        self.metadata = patch.object(fcn_data, "load_metadata", side_effect=lambda root: (
            deepcopy(self.f.contract), deepcopy(self.f.rows)))
        self.metadata.start()
        self.addCleanup(self.metadata.stop)

    def load(self, split="train"):
        return fcn_data.load_amplitudes(self.f.root, self.f.contract, self.f.rows, split)

    def test_exact_shape_boundaries_order_and_records(self):
        x = self.load()
        self.assertEqual(x.shape, (2, 3600, 1))
        self.assertEqual(x.dtype, np.dtype("float64"))
        np.testing.assert_array_equal(x[0, :, 0], np.arange(3600, 7200))
        np.testing.assert_array_equal(x[1, :, 0], np.arange(13600, 17200))
        validation = self.load("validation")
        self.assertEqual(validation[0, 0, 0], 20000)
        self.assertEqual(validation[1, -1, 0], 27199)

    def test_signal_opens_once_per_record(self):
        original = guards.DevelopmentReader.read_bytes
        paths = []
        def recording(reader, relative, **kwargs):
            paths.append(relative)
            return original(reader, relative, **kwargs)
        with patch.object(guards.DevelopmentReader, "read_bytes", recording):
            self.load("validation")
        self.assertEqual(paths, [f"{fcn_data.SIGNAL_BASE}/signals/203.npy"])

    def test_smoke_first_batch_only_and_no_validation_records(self):
        self.f.rows["train"] = [fixture_row(rid, i * 3600, label)
                                for rid, label in (("201", 0), ("202", 1)) for i in range(16)]
        for offset, rid in enumerate(("201", "202")):
            self.f.write_signal(rid, np.arange(57600, dtype="<f8") + offset * 100000)
            next(r for r in self.f.manifest["records"] if r["record_id"] == rid)["samples_per_channel"] = 57600
        self.f.refresh_rows()
        self.f.pin_manifest()
        original = guards.DevelopmentReader.read_bytes
        for batch in (16, 8, 4):
            paths = []
            def recording(reader, relative, **kwargs):
                paths.append(relative)
                return original(reader, relative, **kwargs)
            with self.subTest(batch=batch), patch.object(guards.DevelopmentReader, "read_bytes", recording):
                result = fcn_data.load_smoke_train(self.f.root, self.f.contract, self.f.rows, batch)
            self.assertEqual(result.shape, (batch, 3600, 1))
            np.testing.assert_array_equal(result[:, :, 0], np.arange(batch * 3600).reshape(batch, 3600))
            self.assertEqual(paths, [f"{fcn_data.SIGNAL_BASE}/signals/201.npy"])

    def test_smoke_arbitrary_batch_and_caller_subset_rejected_before_signal(self):
        with patch.object(guards.DevelopmentReader, "read_bytes", side_effect=AssertionError("signal opened")):
            for batch in (True, 0, 2, 32, 4.0, "4"):
                with self.subTest(batch=batch), self.assertRaises(ValueError):
                    fcn_data.load_smoke_train(self.f.root, self.f.contract, self.f.rows, batch)
            with self.assertRaises(ValueError):
                fcn_data.load_smoke_train(self.f.root, self.f.contract, self.f.rows, 4)
            changed = deepcopy(self.f.rows)
            changed["train"] = changed["train"][:1]
            with self.assertRaises(ValueError):
                fcn_data.load_smoke_train(self.f.root, self.f.contract, changed, 4)

    def test_original_bytes_and_metadata_unchanged(self):
        path = self.f.root / f"{fcn_data.SIGNAL_BASE}/signals/201.npy"
        before = path.read_bytes()
        rows = deepcopy(self.f.rows)
        result = self.load()
        result.fill(-123)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.f.rows, rows)

    def test_labels_are_not_features(self):
        original = self.load()
        for row in self.f.rows["train"]:
            row["target_class"] = 1 - row["target_class"]
            row["pure_label"] = "(N" if row["target_class"] == 0 else "(AFIB"
        self.f.refresh_rows()
        np.testing.assert_array_equal(self.load(), original)

    def test_reserved_split_rejected_before_metadata_or_bytes(self):
        with patch.object(fcn_data, "load_metadata", side_effect=AssertionError("opened metadata")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("opened bytes")):
            for split in ("test", "testing", "real", None):
                with self.subTest(split=split), self.assertRaises(PermissionError):
                    self.load(split)

    def test_wrong_order_or_untrusted_rows_denied_before_signal(self):
        wrong = deepcopy(self.f.rows)
        wrong["train"].reverse()
        with patch.object(np, "load", side_effect=AssertionError("decoded signal")):
            with self.assertRaises(ValueError):
                fcn_data.load_amplitudes(self.f.root, self.f.contract, wrong, "train")

    def test_nonallowlisted_record_denied_before_signal(self):
        self.f.rows["train"][0]["record_id"] = "999"
        with patch.object(np, "load", side_effect=AssertionError("decoded signal")):
            with self.assertRaises((ValueError, PermissionError)):
                self.load()

    def test_altered_signal_hash_rejected_before_decode(self):
        path = self.f.root / f"{fcn_data.SIGNAL_BASE}/signals/201.npy"
        path.write_bytes(path.read_bytes() + b"tamper")
        with patch.object(np, "load", side_effect=AssertionError("decoded tampered signal")):
            with self.assertRaises(ValueError):
                self.load()

    def test_altered_manifest_denied_before_signal(self):
        path = self.f.root / fcn_data.BUILD_MANIFEST
        path.write_bytes(path.read_bytes() + b" ")
        with patch.object(np, "load", side_effect=AssertionError("decoded signal")):
            with self.assertRaises(ValueError):
                self.load()

    def test_wrong_dtype_and_dimensions_rejected(self):
        for signal in (np.zeros(7200, dtype="float32"), np.zeros((7200, 1)), np.zeros(7199)):
            with self.subTest(shape=signal.shape, dtype=signal.dtype):
                self.f.write_signal("201", signal)
                self.f.pin_manifest()
                with self.assertRaises(ValueError):
                    self.load()

    def test_window_nonfinite_rejected_but_outside_not_used(self):
        values = np.arange(7200, dtype="<f8")
        values[0] = np.nan
        self.f.write_signal("201", values)
        self.f.pin_manifest()
        self.assertTrue(np.isfinite(self.load()).all())
        values[3600] = np.nan
        self.f.write_signal("201", values)
        self.f.pin_manifest()
        with self.assertRaises(ValueError):
            self.load()

    def test_record_bounds_reject_incomplete_windows(self):
        self.f.rows["train"][0]["start_sample"] = 7200
        self.f.rows["train"][0]["end_sample"] = 10800
        with self.assertRaises(ValueError):
            self.load()

    def test_group_clock_channel_units_and_fs_checked(self):
        for field, value in (("clock_id", "merged"), ("group_id", "mitdb_subject_201"),
                             ("channel_name", "V1"), ("units", "ADC_count"), ("fs_hz", 200)):
            original = self.f.rows["train"][0][field]
            self.f.rows["train"][0][field] = value
            with self.subTest(field=field), patch.object(np, "load", side_effect=AssertionError("decoded")):
                with self.assertRaises(ValueError):
                    self.load()
            self.f.rows["train"][0][field] = original

    def test_signal_symlink_rejected_before_read(self):
        path = self.f.root / f"{fcn_data.SIGNAL_BASE}/signals/201.npy"
        target = path.with_suffix(".fixture")
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaises(PermissionError):
            self.load()

    def test_manifest_duplicate_records_rejected(self):
        self.f.manifest["records"].append(deepcopy(self.f.manifest["records"][0]))
        self.f.pin_manifest()
        with self.assertRaises(ValueError):
            self.load()

    def test_historical_predictions_evaluated_without_model_or_arrays(self):
        with patch.object(np, "load", side_effect=AssertionError("array/model read")):
            results = fcn_data.historical_baselines(self.f.root, self.f.contract, self.f.rows["validation"])
        self.assertEqual(results["rf_g2"]["metrics"]["confusion_matrix"], [[1, 0, 0], [0, 1, 0]])
        self.assertEqual(results["dummy"]["predictions"], [0, 0])
        self.assertEqual(results["dummy"]["metrics"]["coverage"], 1)

    def test_historical_label_and_order_tamper_rejected(self):
        for option in ({"bad_label": True}, {"reverse": True}):
            self.f.write_baselines(**option)
            with self.subTest(option=option), self.assertRaises(ValueError):
                fcn_data.historical_baselines(self.f.root, self.f.contract, self.f.rows["validation"])

    def test_historical_csv_hash_mismatch_rejected(self):
        path = self.f.root / fcn_data.HISTORICAL["rf_g2"][1]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            fcn_data.historical_baselines(self.f.root, self.f.contract, self.f.rows["validation"])


class MetadataDelegationTests(unittest.TestCase):
    def test_shared_guards_used_and_coverage_checked(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = MaterializedFixture(directory)
            with patch.object(guards, "load_evaluation_contract", return_value=fixture.contract) as contract_mock, \
                    patch.object(guards, "load_development_indices", return_value=(fixture.rows, [])) as index_mock:
                result = fcn_data.load_metadata(Path(directory))
                self.assertEqual(result, (fixture.contract, fixture.rows))
                contract_mock.assert_called_once_with(Path(directory))
                index_mock.assert_called_once_with(Path(directory), fixture.contract)
                fixture.contract["population"]["train"]["windows"] += 1
                with self.assertRaises(ValueError):
                    fcn_data.load_metadata(Path(directory))


if __name__ == "__main__":
    unittest.main()
