"""#125: archivos temporales fabricados, sin ECG, anotaciones ni modelos reales.

Los identificadores 100/201/202/203 ejercitan la allowlist congelada. Ningún
valor ni episodio de estas fixtures procede de esos registros clínicos. Los
dominios de ticks de I107-F-TR e I107-F-EOF son ejemplos documentales, no datos.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ml/src"))
from rhythm import mitbih_replay as replay


class ReplayFixture:
    """Bundle artificial identificable, con la estructura de #103 y hashes reales.

    Solo este helper de pruebas crea una autoridad temporal. La API pública
    del adaptador no admite una raíz ni un manifiesto aportados por el usuario.
    """

    def __init__(self, root, *, record_ids=("100", "201", "202", "203"), count=64):
        self.root = Path(root)
        self.base = self.root / "ml/data/processed/rhythm_v1/development_build_v1"
        self.manifest_path = self.root / "ml/data/manifests/rhythm_development_build_v1.json"
        (self.base / "signals").mkdir(parents=True)
        self.manifest_path.parent.mkdir(parents=True)
        self.rows = []
        self.arrays = {}
        self.manifest = {
            "build_id": "rhythm_development_build_v1", "revision": "1.0.0",
            "identity": {"dataset_id": "mitbih_original", "version": "1.0.0"},
            "records": [], "artifacts": {}, "population": {},
        }
        for index, rid in enumerate(record_ids):
            split = "validation" if rid == "203" else "train"
            group = "mitdb_subject_201_202" if rid in ("201", "202") else f"mitdb_subject_{rid}"
            descriptor = {
                "record_id": rid, "group_id": group, "split": split,
                "fs_hz": 360, "samples_per_channel": count,
                "channel": {"name": "MLII", "units": "mV", "index": 0,
                            "adc_gain": 200.0, "baseline": 1024},
                "source_sha256": {
                    f"{rid}.{suffix}": hashlib.sha256(
                        f"ISSUE125-FABRICATED-{rid}-{suffix}".encode()).hexdigest()
                    for suffix in ("hea", "dat", "atr")
                },
            }
            self.manifest["records"].append(descriptor)
            self.rows.append({**copy.deepcopy(descriptor), "episodes": [
                {"start_sample": 0, "end_sample": 3, "label": None},
                {"start_sample": 3, "end_sample": 20, "label": "(N"},
                {"start_sample": 20, "end_sample": 40, "label": "(AFIB"},
                {"start_sample": 40, "end_sample": count, "label": "(VT"},
            ]})
            self.arrays[rid] = (np.arange(count) % 17 / 10 - 2 + index).astype("<f8")
        for split in ("train", "validation"):
            selected = [r for r in self.manifest["records"] if r["split"] == split]
            self.manifest["population"][split] = {
                "records": sorted(r["record_id"] for r in selected),
                "groups": sorted({r["group_id"] for r in selected}),
            }
        self.persist()

    def persist(self):
        """Reancla las mutaciones artificiales para probar validación semántica."""
        artifacts = self.manifest["artifacts"]
        for rid, values in self.arrays.items():
            path = self.base / f"signals/{rid}.npy"
            with path.open("wb") as stream:
                np.save(stream, values, allow_pickle=values.dtype == object)
            artifacts[f"signals/{rid}.npy"] = hashlib.sha256(path.read_bytes()).hexdigest()
        path = self.base / "intervals.jsonl"
        path.write_text("".join(json.dumps(row, allow_nan=False) + "\n" for row in self.rows),
                        encoding="utf-8")
        artifacts["intervals.jsonl"] = hashlib.sha256(path.read_bytes()).hexdigest()
        self.manifest_path.write_text(json.dumps(self.manifest, allow_nan=False), encoding="utf-8")
        self.authority = replay._Authority(
            root=self.root,
            manifest_sha256=hashlib.sha256(self.manifest_path.read_bytes()).hexdigest(),
            namespace="ISSUE125-FABRICATED-FIXTURE",
            records=frozenset(self.arrays),
        )

    def adapter(self, rid="100", split="train"):
        adapter = replay.MitBihReplayAdapter.__new__(replay.MitBihReplayAdapter)
        adapter._initialize(rid, split, self.authority)
        return adapter


class MitBihReplayTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="issue125-fabricated-")
        self.addCleanup(directory.cleanup)
        self.fixture = ReplayFixture(directory.name)

    def assert_rejected(self, operation):
        with self.assertRaises((ValueError, PermissionError)):
            operation()

    def test_signal_contract_and_annotation_channel_are_separate(self):
        adapter = self.fixture.adapter()
        descriptor = adapter.describe()
        signal = adapter.read_chunk(10)["signal"]
        reference = adapter.read_annotations()
        required = {"contract_version", "fragment_id", "identity", "signal_epoch_id",
                    "channel", "nominal_sampling_rate_hz", "timebase", "samples",
                    "representation", "raw_ref", "processing_ref", "continuity", "provenance"}
        self.assertTrue(required <= signal.keys())
        self.assertEqual(signal["contract_version"], "ecg_signal_inference/1.0.0")
        self.assertEqual(signal["identity"]["source_type"], "annotated_reference")
        for key in ("capture_id", "device_session_id", "subject_id", "device_id", "firmware_build_id"):
            self.assertIn(key, signal["identity"])
            self.assertIsNone(signal["identity"][key])
        self.assertEqual(signal["representation"], "raw")
        self.assertIsNone(signal["processing_ref"])
        self.assertEqual(signal["channel"]["name"], "MLII")
        self.assertEqual(signal["channel"]["lead"], "MLII")
        self.assertEqual(signal["channel"]["unit"], "mV")
        self.assertTrue(signal["channel"]["calibration_ref"])
        self.assertEqual(signal["nominal_sampling_rate_hz"], 360)
        self.assertEqual(descriptor["split"], "train")
        self.assertIn("model_preprocessing_ref", descriptor)
        for key, value in {"ticks_per_second": 360, "resolution_ticks": 1,
                           "uniform_period_ticks": 1, "grid_origin_tick": 0,
                           "timestamp_origin": "uniform_source_reconstructed"}.items():
            self.assertEqual(signal["timebase"][key], value)
        self.assertEqual(set(signal["samples"]), {"values", "source_indices", "time_ticks"})
        self.assertTrue(all(type(value) in (int, float) for value in signal["samples"]["values"]))
        self.assertNotIn("annotations", signal)
        self.assertNotIn("target_class", signal)
        self.assertNotIn("expected_label", signal)
        for key in ("annotation_set_id", "version", "origin_ref", "hash", "source_id", "record_id",
                    "group_id", "clock_id", "signal_epoch_id", "annotation_type", "intervals"):
            self.assertIn(key, reference)
        self.assertEqual(reference["annotation_type"], "rhythm")
        self.assertEqual(reference["hash"], self.fixture.manifest["artifacts"]["intervals.jsonl"])
        self.assertEqual(reference["source_id"], signal["identity"]["source_id"])
        self.assertEqual(reference["clock_id"], signal["timebase"]["clock_id"])
        self.assertEqual(reference["signal_epoch_id"], signal["signal_epoch_id"])
        json.dumps({"descriptor": descriptor, "signal": signal, "annotations": reference},
                   allow_nan=False)

    def test_fragment_sizes_1_10_32_preserve_raw_indices_ticks_and_continuity(self):
        expected = self.fixture.arrays["100"].tolist()
        for batch in (1, 10, 32):
            with self.subTest(batch=batch):
                adapter = self.fixture.adapter()
                combined = {key: [] for key in ("values", "source_indices", "time_ticks")}
                while True:
                    chunk = adapter.read_chunk(batch)
                    signal = chunk["signal"]
                    self.assertEqual(signal["continuity"]["status"], "continuous")
                    self.assertFalse({"index_gap", "time_gap"} & {
                        e["kind"] for e in signal["continuity"]["events"]})
                    for key in combined:
                        combined[key].extend(signal["samples"][key])
                    if chunk["reader_state"]["end_of_source"]:
                        break
                self.assertEqual(combined["values"], expected)
                self.assertEqual(combined["source_indices"], list(range(64)))
                self.assertEqual(combined["time_ticks"], list(range(64)))
                self.assertEqual(chunk["reader_state"]["data_complete_until_tick"], 64)

    def test_authorized_validation_reads_its_own_signal_and_reference(self):
        adapter = self.fixture.adapter("203", "validation")
        descriptor = adapter.describe()
        signal = adapter.read_chunk(64)["signal"]
        reference = adapter.read_annotations()
        self.assertEqual(descriptor["split"], "validation")
        self.assertEqual(signal["identity"]["record_id"], "203")
        self.assertEqual(reference["record_id"], "203")
        self.assertEqual(reference["source_id"], signal["identity"]["source_id"])
        self.assertEqual(signal["samples"]["values"], self.fixture.arrays["203"].tolist())
        self.assertEqual([row["label"] for row in reference["intervals"]],
                         [None, "(N", "(AFIB", "(VT"])
        self.assertNotIn("intervals", signal)

    def test_annotations_preserve_unknown_foreign_rhythm_and_original_intervals(self):
        adapter = self.fixture.adapter()
        intervals = adapter.read_annotations()["intervals"]
        self.assertEqual(intervals, [
            {"start_tick": 0, "end_tick": 3, "label": None},
            {"start_tick": 3, "end_tick": 20, "label": "(N"},
            {"start_tick": 20, "end_tick": 40, "label": "(AFIB"},
            {"start_tick": 40, "end_tick": 64, "label": "(VT"},
        ])
        adapter.seek(21)
        adapter.read_chunk(10)
        self.assertEqual(adapter.read_annotations()["intervals"], intervals)

    def test_group_201_202_does_not_merge_source_clock_epoch_or_samples(self):
        first = self.fixture.adapter("201").read_chunk(10)["signal"]
        second = self.fixture.adapter("202").read_chunk(10)["signal"]
        self.assertEqual(first["identity"]["group_id"], "mitdb_subject_201_202")
        self.assertEqual(first["identity"]["group_id"], second["identity"]["group_id"])
        self.assertNotEqual(first["identity"]["source_id"], second["identity"]["source_id"])
        self.assertNotEqual(first["timebase"]["clock_id"], second["timebase"]["clock_id"])
        self.assertNotEqual(first["signal_epoch_id"], second["signal_epoch_id"])
        self.assertNotEqual(first["samples"]["values"], second["samples"]["values"])
        self.assertEqual(second["samples"]["source_indices"], list(range(10)))

    def test_seek_preserves_data_epoch_and_origin_but_does_not_assume_left_continuity(self):
        adapter = self.fixture.adapter()
        original = adapter.read_chunk(10)["signal"]
        adapter.seek(24)
        after = adapter.read_chunk(1)
        self.assertEqual(after["signal"]["samples"]["source_indices"], [24])
        self.assertEqual(after["signal"]["continuity"]["status"], "unknown")
        self.assertEqual(after["signal"]["signal_epoch_id"], original["signal_epoch_id"])
        self.assertEqual(after["signal"]["timebase"]["grid_origin_tick"], 0)
        self.assertEqual(after["reader_state"]["delivered_start_tick"], 24)
        self.assertEqual(adapter.read_chunk(1)["signal"]["continuity"]["status"], "continuous")
        adapter.seek(0)
        self.assertEqual(adapter.read_chunk(10)["signal"], original)

    def test_seek_does_not_claim_undelivered_prefix_complete(self):
        adapter = self.fixture.adapter()
        first = adapter.read_chunk(10)
        self.assertEqual(first["reader_state"]["data_complete_until_tick"], 10)
        adapter.seek(40)
        skipped = adapter.read_chunk(10)
        self.assertEqual(skipped["reader_state"]["data_complete_until_tick"], 10)
        self.assertEqual(skipped["reader_state"]["delivered_start_tick"], 40)
        self.assertEqual(skipped["reader_state"]["delivered_end_tick"], 50)
        self.assertFalse(skipped["reader_state"]["end_of_source"])
        adapter.seek(10)
        prefix = adapter.read_chunk(30)
        self.assertEqual(prefix["reader_state"]["data_complete_until_tick"], 40)
        adapter.seek(0)
        complete = adapter.read_chunk(64)
        self.assertEqual(complete["reader_state"]["data_complete_until_tick"], 64)
        self.assertTrue(complete["reader_state"]["end_of_source"])

    def test_documental_transition_171815_and_eof_650000_are_not_extrapolated(self):
        with tempfile.TemporaryDirectory(prefix="issue125-I107-F-TR-EOF-") as directory:
            fixture = ReplayFixture(directory, record_ids=("201",), count=650000)
            fixture.rows[0]["episodes"] = [
                {"start_sample": 0, "end_sample": 1, "label": None},
                {"start_sample": 1, "end_sample": 171815, "label": "(N"},
                {"start_sample": 171815, "end_sample": 650000, "label": "(AFIB"},
            ]
            fixture.persist()
            adapter = fixture.adapter("201")
            adapter.seek(171814)
            fragment = adapter.read_chunk(2)["signal"]
            self.assertEqual(fragment["samples"]["time_ticks"], [171814, 171815])
            intervals = adapter.read_annotations()["intervals"]
            self.assertEqual(intervals[1]["end_tick"], intervals[2]["start_tick"])
            self.assertEqual(intervals[2]["start_tick"], 171815)
            adapter.seek(648000)
            tail = adapter.read_chunk(3600)
            self.assertEqual(len(tail["signal"]["samples"]["values"]), 2000)
            self.assertEqual(tail["signal"]["samples"]["time_ticks"][-1], 649999)
            self.assertEqual(tail["reader_state"]["data_complete_until_tick"], 0)
            self.assertEqual(tail["reader_state"]["delivered_end_tick"], 650000)
            self.assertTrue(tail["reader_state"]["end_of_source"])
            empty = adapter.read_chunk(10)
            self.assertEqual(empty["signal"]["samples"]["values"], [])
            self.assertEqual(empty["reader_state"]["data_complete_until_tick"], 0)
            self.assertEqual(empty["reader_state"]["delivered_end_tick"], 650000)
            self.assertTrue(empty["reader_state"]["end_of_source"])
            self.assertNotIn("window", tail)
            self.assertNotIn("prediction", tail)

    def test_nonfinite_samples_become_json_null_without_mutating_raw(self):
        self.fixture.arrays["100"][:3] = [np.nan, np.inf, -np.inf]
        self.fixture.persist()
        path = self.fixture.base / "signals/100.npy"
        before = path.read_bytes()
        signal = self.fixture.adapter().read_chunk(10)["signal"]
        self.assertEqual(signal["samples"]["values"][:3], [None, None, None])
        self.assertEqual(signal["samples"]["source_indices"], list(range(10)))
        self.assertEqual(signal["continuity"]["status"], "discontinuous")
        self.assertIn("invalid_sample", [e["kind"] for e in signal["continuity"]["events"]])
        json.dumps(signal, allow_nan=False)
        self.assertEqual(path.read_bytes(), before)

    def test_test_wrong_partition_unknown_and_traversal_rejected_before_any_open_or_hash(self):
        cases = [("100", "test"), ("203", "train"), ("100", "validation"),
                 ("101", "train"), ("../100", "train"), ("/100", "train"),
                 ("100.npy", "train"), (100, "train"), ("100", "TRAIN")]
        for rid, split in cases:
            with self.subTest(record_id=rid, split=split):
                with patch.object(Path, "open", side_effect=AssertionError("Prohibited open")) as opened, \
                     patch.object(Path, "read_bytes", side_effect=AssertionError("Prohibited read")) as read, \
                     patch.object(hashlib, "sha256", side_effect=AssertionError("Prohibited hash")) as hashed, \
                     patch.object(np, "load", side_effect=AssertionError("Prohibited load")) as loaded:
                    with self.assertRaises(PermissionError):
                        self.fixture.adapter(rid, split)
                    self.assertEqual([opened.call_count, read.call_count, hashed.call_count, loaded.call_count],
                                     [0, 0, 0, 0])

    def test_public_constructor_does_not_accept_arbitrary_root_or_manifest(self):
        for kwargs in ({"root": self.fixture.root}, {"authority": self.fixture.authority},
                       {"manifest": self.fixture.manifest}):
            with self.subTest(kwargs=tuple(kwargs)):
                with patch.object(Path, "open", side_effect=AssertionError("Prohibited open")) as opened:
                    with self.assertRaises(TypeError):
                        replay.MitBihReplayAdapter("100", split="train", **kwargs)
                    self.assertEqual(opened.call_count, 0)

    def test_public_production_path_checks_pinned_split_using_only_fixture(self):
        split_path = self.fixture.root / replay.SPLIT_PATH
        split_path.parent.mkdir(parents=True)
        split_path.write_text(json.dumps({"partitions": self.fixture.manifest["population"]}),
                              encoding="utf-8")
        split_sha = hashlib.sha256(split_path.read_bytes()).hexdigest()
        # La sustitución es privada al test. El constructor público sigue sin
        # admitir rutas, autoridades o manifiestos suministrados por callers.
        with patch.object(replay, "_PRODUCTION", self.fixture.authority), \
             patch.object(replay, "SPLIT_SHA", split_sha), \
             patch.object(np, "load", side_effect=AssertionError("Descriptor must not load signal")) as loaded:
            adapter = replay.MitBihReplayAdapter("100", split="train")
            self.assertEqual(adapter.describe()["identity"]["record_id"], "100")
            split_path.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                replay.MitBihReplayAdapter("100", split="train")
            self.assertEqual(loaded.call_count, 0)

    def test_descriptor_claiming_test_cannot_authorize_fixture_signal(self):
        self.fixture.manifest["records"][0]["split"] = "test"
        self.fixture.rows[0]["split"] = "test"
        self.fixture.persist()
        with patch.object(np, "load", side_effect=AssertionError("Signal must not load")) as loaded:
            self.assert_rejected(self.fixture.adapter)
            self.assertEqual(loaded.call_count, 0)

    def test_tampered_manifest_is_rejected(self):
        self.fixture.manifest_path.write_text("{}", encoding="utf-8")
        self.assert_rejected(self.fixture.adapter)

    def test_tampered_signal_is_rejected_before_numpy_load(self):
        path = self.fixture.base / "signals/100.npy"
        path.write_bytes(path.read_bytes() + b"tamper")
        with patch.object(np, "load", side_effect=AssertionError("Hash must fail first")) as loaded:
            self.assert_rejected(lambda: self.fixture.adapter().read_chunk(10))
            self.assertEqual(loaded.call_count, 0)

    def test_tampered_intervals_are_rejected(self):
        adapter = self.fixture.adapter()
        path = self.fixture.base / "intervals.jsonl"
        path.write_bytes(path.read_bytes() + b"{}\n")
        self.assert_rejected(adapter.read_annotations)

    def test_signal_and_manifest_symlinks_are_rejected(self):
        for relative in ("ml/data/processed/rhythm_v1/development_build_v1/signals/100.npy",
                         "ml/data/manifests/rhythm_development_build_v1.json"):
            with self.subTest(path=relative):
                with tempfile.TemporaryDirectory(prefix="issue125-symlink-fixture-") as directory:
                    fixture = ReplayFixture(directory)
                    path = fixture.root / relative
                    original = path.read_bytes()
                    target = fixture.root / "same-content-external-alias"
                    target.write_bytes(original)
                    path.unlink()
                    path.symlink_to(target)
                    self.assert_rejected(lambda: fixture.adapter().read_chunk(10))

    def test_adc_unit_channel_or_incompatible_sampling_and_gain_are_rejected(self):
        cases = [("channel", "units", "ADC_count"), ("channel", "name", "A0"),
                 ("channel", "adc_gain", 0), ("channel", "adc_gain", None),
                 ("channel", "baseline", None), ("channel", "baseline", True),
                 ("channel", "index", 2), ("channel", "lead", "unknown"),
                 (None, "fs_hz", 200)]
        original_descriptor = copy.deepcopy(self.fixture.manifest["records"][0])
        original_row = copy.deepcopy(self.fixture.rows[0])
        for section, key, value in cases:
            with self.subTest(key=key, value=value):
                descriptor = copy.deepcopy(original_descriptor)
                row = copy.deepcopy(original_row)
                for record in (descriptor, row):
                    (record[section] if section else record)[key] = value
                self.fixture.manifest["records"][0] = descriptor
                self.fixture.rows[0] = row
                self.fixture.persist()
                self.assert_rejected(self.fixture.adapter)

    def test_forged_group_and_record_metadata_are_rejected(self):
        for field, value in (("group_id", "mitdb_subject_else"), ("record_id", "203")):
            with self.subTest(field=field):
                with tempfile.TemporaryDirectory(prefix="issue125-identity-fixture-") as directory:
                    fixture = ReplayFixture(directory)
                    fixture.manifest["records"][0][field] = value
                    fixture.rows[0][field] = value
                    fixture.persist()
                    self.assert_rejected(fixture.adapter)

    def test_wrong_shape_dtype_length_and_pickle_arrays_are_rejected(self):
        arrays = [np.zeros((64, 1), dtype="<f8"), np.zeros(64, dtype=np.int16),
                  np.zeros(64, dtype=">f8"), np.zeros(63, dtype="<f8"),
                  np.array([{"not": "signal"}] * 64, dtype=object)]
        for values in arrays:
            with self.subTest(shape=values.shape, dtype=str(values.dtype)):
                self.fixture.arrays["100"] = values
                self.fixture.persist()
                self.assert_rejected(lambda: self.fixture.adapter().read_chunk(10))

    def test_descriptor_only_never_opens_signal_or_annotation_bytes(self):
        original = Path.open
        observed = []

        def audited(path, *args, **kwargs):
            observed.append(str(path))
            if path.suffix == ".npy" or path.name == "intervals.jsonl":
                raise AssertionError("Metadata requested, data access forbidden")
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", audited):
            descriptor = self.fixture.adapter().describe()
        self.assertEqual(descriptor["source_end_tick"], 64)
        self.assertTrue(any(name.endswith("rhythm_development_build_v1.json") for name in observed))

    def test_annotations_reject_overlap_gaps_out_of_order_and_invalid_label(self):
        original = copy.deepcopy(self.fixture.rows[0]["episodes"])
        cases = [(1, "start_sample", 2), (1, "start_sample", 4),
                 (2, "end_sample", 19), (3, "end_sample", 65),
                 (1, "label", 0), (1, "label", "("), (1, "label", "(N\0x")]
        for position, field, value in cases:
            with self.subTest(position=position, field=field, value=value):
                self.fixture.rows[0]["episodes"] = copy.deepcopy(original)
                self.fixture.rows[0]["episodes"][position][field] = value
                self.fixture.persist()
                self.assert_rejected(lambda: self.fixture.adapter().read_annotations())

    def test_annotations_reject_descriptor_mismatch_and_duplicate_record(self):
        self.fixture.rows[0]["group_id"] = "mitdb_subject_else"
        self.fixture.persist()
        self.assert_rejected(lambda: self.fixture.adapter().read_annotations())
        self.fixture.rows[0]["group_id"] = "mitdb_subject_100"
        self.fixture.rows.append(copy.deepcopy(self.fixture.rows[0]))
        self.fixture.persist()
        self.assert_rejected(lambda: self.fixture.adapter().read_annotations())

    def test_unrequested_signal_files_are_never_opened(self):
        original = Path.open
        observed = []

        def audited(path, *args, **kwargs):
            observed.append(str(path))
            if path.suffix == ".npy" and path.name != "100.npy":
                raise AssertionError("Unrequested signal opened")
            return original(path, *args, **kwargs)

        with patch.object(Path, "open", audited):
            adapter = self.fixture.adapter()
            adapter.read_chunk(10)
            adapter.read_annotations()
        self.assertTrue(any(name.endswith("100.npy") for name in observed))
        self.assertFalse(any(name.endswith(("201.npy", "202.npy", "203.npy")) for name in observed))

    def test_repeat_adaptation_is_identical_and_does_not_write_bundle(self):
        before = {str(path.relative_to(self.fixture.root)): hashlib.sha256(path.read_bytes()).hexdigest()
                  for path in self.fixture.root.rglob("*") if path.is_file()}
        first, second = self.fixture.adapter(), self.fixture.adapter()
        self.assertEqual(first.describe(), second.describe())
        self.assertEqual(first.read_chunk(10), second.read_chunk(10))
        self.assertEqual(first.read_annotations(), second.read_annotations())
        after = {str(path.relative_to(self.fixture.root)): hashlib.sha256(path.read_bytes()).hexdigest()
                 for path in self.fixture.root.rglob("*") if path.is_file()}
        self.assertEqual(before, after)

    def test_limits_reject_invalid_counts_and_seek_without_advancing(self):
        adapter = self.fixture.adapter()
        for value in (0, -1, 4097, 1.5, True, "10"):
            with self.subTest(count=value):
                self.assert_rejected(lambda: adapter.read_chunk(value))
        for value in (-1, 65, 1.5, True, "10"):
            with self.subTest(seek=value):
                self.assert_rejected(lambda: adapter.seek(value))
        self.assertEqual(adapter.read_chunk(1)["signal"]["samples"]["source_indices"], [0])

    def test_import_and_help_do_not_open_data_models_or_reports(self):
        source = r'''
import sys
def guard(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        path = str(args[0]).replace("\\", "/")
        if any(token in path for token in ("/ml/data/", "/ml/models/", "/ml/reports/")):
            raise AssertionError("Forbidden data access: " + path)
sys.addaudithook(guard)
sys.path.insert(0, sys.argv[1])
import rhythm.mitbih_replay
import runpy
sys.argv = ["mitbih_replay", "--help"]
runpy.run_module("rhythm.mitbih_replay", run_name="__main__")
'''
        result = subprocess.run([sys.executable, "-B", "-c", source, str(ROOT / "ml/src")],
                                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("usage", result.stdout.lower())


class ReplayContinuityTest(unittest.TestCase):
    def continuity(self, *, values=(1.0, 2.0), indices=(0, 1), ticks=(0, 1),
                   previous=None, start_of_source=False):
        return replay.assess_continuity(
            values=list(values), indices=list(indices), ticks=list(ticks),
            source_id="fixture/source", signal_epoch_id="fixture/epoch", channel_id="MLII",
            previous=previous, start_of_source=start_of_source)

    def previous(self, **changes):
        result = {"source_id": "fixture/source", "signal_epoch_id": "fixture/epoch",
                  "channel_id": "MLII", "index": 0, "tick": 0, "value": 1.0}
        result.update(changes)
        return result

    def test_origin_is_epoch_boundary_not_gap_and_events_have_contract_fields(self):
        continuity = self.continuity(start_of_source=True)
        self.assertEqual(continuity["status"], "continuous")
        self.assertIn("epoch_boundary", [event["kind"] for event in continuity["events"]])
        required = {"event_id", "kind", "left_sample_ref", "right_sample_ref", "left_tick",
                    "right_tick", "missing_source_samples", "rule_ref", "evidence"}
        for event in continuity["events"]:
            self.assertTrue(required <= event.keys())
        self.assertFalse({"index_gap", "time_gap"} & {event["kind"] for event in continuity["events"]})

    def test_single_sample_without_predecessor_remains_unknown(self):
        result = self.continuity(values=(2.0,), indices=(1,), ticks=(1,))
        self.assertEqual(result["status"], "unknown")
        known = self.continuity(values=(2.0,), indices=(1,), ticks=(1,), previous=self.previous())
        self.assertEqual(known["status"], "continuous")

    def test_gap_is_detected_across_batch_and_uses_one_tick_not_adc_threshold(self):
        result = self.continuity(values=(2.0,), indices=(2,), ticks=(2,), previous=self.previous())
        self.assertEqual(result["status"], "discontinuous")
        kinds = {event["kind"] for event in result["events"]}
        self.assertTrue({"index_gap", "time_gap"} <= kinds)
        gaps = [event for event in result["events"] if event["kind"] == "index_gap"]
        self.assertEqual(gaps[0]["missing_source_samples"], 1)
        self.assertEqual((gaps[0]["left_tick"], gaps[0]["right_tick"]), (0, 2))

    def test_missing_nonfinite_values_and_invalid_timestamps_are_reported(self):
        for value in (None, float("nan"), float("inf")):
            with self.subTest(value=value):
                result = self.continuity(values=(1.0, value), start_of_source=True)
                self.assertEqual(result["status"], "discontinuous")
                self.assertIn("invalid_sample", [e["kind"] for e in result["events"]])
                json.dumps(result, allow_nan=False)
        for ticks in ((0, 0), (1, 0), (0, None)):
            with self.subTest(ticks=ticks):
                result = self.continuity(ticks=ticks)
                self.assertEqual(result["status"], "discontinuous")
                self.assertIn("invalid_timestamp", [e["kind"] for e in result["events"]])

    def test_changed_context_cannot_inherit_previous_continuity(self):
        for field in ("source_id", "signal_epoch_id", "channel_id"):
            with self.subTest(field=field):
                previous = self.previous(**{field: "other"})
                result = self.continuity(values=(2.0,), indices=(1,), ticks=(1,), previous=previous)
                self.assertNotEqual(result["status"], "continuous")
                self.assertIn("epoch_boundary", [e["kind"] for e in result["events"]])

    def test_invalid_previous_index_or_clock_cannot_become_continuous(self):
        for previous, kind in ((self.previous(index="0"), "invalid_sample"),
                               (self.previous(tick=-1), "invalid_timestamp")):
            with self.subTest(previous=previous):
                result = self.continuity(values=(2.0,), indices=(1,), ticks=(1,), previous=previous)
                self.assertEqual(result["status"], "discontinuous")
                self.assertIn(kind, [e["kind"] for e in result["events"]])

    def test_mismatched_array_lengths_fail_explicitly(self):
        with self.assertRaises(ValueError):
            self.continuity(values=(1.0,), indices=(0, 1), ticks=(0, 1))


if __name__ == "__main__":
    unittest.main()
