"""Artificial weights/observations only: never a dataset or trained checkpoint."""
import copy
import fcntl
import hashlib
import json
from pathlib import Path
import tempfile
import sys
import unittest
from unittest.mock import patch

import numpy as np
import torch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm.own_model import OwnRhythmNet
from rhythm.own_preparation import PREPARATION_VERSION, preparation_hash, prepare_window
from rhythm.own_worker import OwnResident, validate_manifest, validate_window, CAMPAIGN, MODEL_ID, VERSION

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = "ml/models/rhythm_v1/own_nafib_20261030_v1/selected.json"
digest = lambda value: hashlib.sha256(value).hexdigest()


def fixture_root(root):
    implementation = {}
    for relative in ["ml/src/rhythm/own_model.py", "ml/src/rhythm/own_preparation.py", "ml/src/rhythm/own_worker.py"]:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        content = (ROOT / relative).read_bytes()
        target.write_bytes(content)
        implementation[relative] = digest(content)
    protocol_path = "ml/configs/rhythm_v1/own_nafib_20261030_v1.json"
    (root / protocol_path).parent.mkdir(parents=True)
    (root / protocol_path).write_bytes((ROOT / protocol_path).read_bytes())
    checkpoint_path = "ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed42/checkpoint.pt"
    (root / checkpoint_path).parent.mkdir(parents=True)
    torch.manual_seed(42)
    torch.save({"schema":"own_nafib_checkpoint/1.0.0", "state_dict":OwnRhythmNet("C1").state_dict(),
                "configuration":"C1", "seed":42, "epoch":1, "preparation_sha256":preparation_hash(),
                "config_sha256":digest((root / protocol_path).read_bytes()), "campaign_id":CAMPAIGN,
                "implementation":{key:value for key,value in implementation.items() if not key.endswith('own_worker.py')}}, root / checkpoint_path)
    m = {"schema":"own_nafib_selected/1.0.0", "campaign_id":CAMPAIGN, "model_id":MODEL_ID, "model_version":VERSION,
         "configuration":"C1", "seed":42, "checkpoint_epoch":1, "authorized":True, "experimental":True,
         "clinical_validated":False, "test_executed":False, "device_efficacy":"NOT_EVALUABLE",
         "scientific_freeze":"FREEZE_BLOCKED", "academic_D02":"PENDING_ACADEMIC_SCOPE_RESOLUTION",
         "source_profiles":["mitbih_mlii","device_adc"], "protocol_path":protocol_path,
         "protocol_sha256":digest((root / protocol_path).read_bytes()), "checkpoint_path":checkpoint_path,
         "checkpoint_sha256":digest((root / checkpoint_path).read_bytes()), "implementation":implementation,
         "preparation":{"version":PREPARATION_VERSION,"sha256":preparation_hash()}}
    data = json.dumps(m).encode()
    (root / MANIFEST).write_bytes(data)
    return m, digest(data)


def window_fixture(adc=False, start=0):
    source = "fixture:adc" if adc else "mitbih_original/1.0.0/203"
    frequency = 1000 if adc else 360
    ticks = np.arange(start, start + frequency * 10, 5 if adc else 1)
    values = (500 + 40 * np.sin(ticks / 30) if adc else np.sin(ticks / 30)).tolist()
    clock = source + ("/clock/observed" if adc else "/clock/source-index")
    return {"execution_id":"fixture-execution", "window_id":f"fixture-window-{adc}-{start}", "source_ref":source,
            "identity":{"source_type":"capture_replay" if adc else "annotated_reference", "source_id":source, "record_id":None if adc else "203"},
            "signal_epoch_id":source + "/epoch/0", "clock_id":clock, "channel_ref":"A0" if adc else "MLII",
            "channel":{"channel_id":"A0" if adc else "MLII", "name":"A0" if adc else "MLII", "unit":"ADC_count" if adc else "mV", "lead":"unknown" if adc else "MLII"},
            "start_tick":start, "end_tick":start + 10 * frequency, "decision_time":start + 10 * frequency,
            "timebase":{"clock_id":clock,"grid_origin_tick":0,"ticks_per_second":frequency,
                        "timestamp_origin":"source_observed" if adc else "uniform_source_reconstructed", "uniform_period_ticks":None if adc else 1},
            "window_policy_ref":"fixture-policy", "temporal_policy_ref":"fixture-temporal-policy", "availability":"ready",
            "technical_quality":{"status":"pass"}, "continuity_events":[], "preparation_ref":None, "representation_ref":None,
            "samples":{"values":values,"time_ticks":ticks.tolist(),"source_indices":(ticks // 5 if adc else ticks).tolist()}, "X":values.copy()}


class OwnWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="own-worker-artificial-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.manifest, self.hash = fixture_root(self.root)

    def test_both_sources_exact_preparation_and_frozen_initialized_weights(self):
        resident = OwnResident(self.root, MANIFEST, self.hash)
        for adc in (False, True):
            window = window_fixture(adc)
            before = copy.deepcopy(window)
            expected = prepare_window(window)
            with torch.inference_mode():
                logits = resident.model(torch.from_numpy(expected.tensor.copy()[None])).tolist()[0]
            result = resident.predict(window)
            self.assertEqual(result["tensor_sha256"], expected.tensor_sha256)
            self.assertEqual(result["logits"], logits)
            self.assertEqual(result["binding"]["source_ref"], window["source_ref"])
            self.assertEqual(result["preparation_ref"], PREPARATION_VERSION)
            self.assertEqual(result["model_id"], MODEL_ID)
            self.assertEqual(window, before)
        records = [json.loads(line) for line in (resident.directory / "operations.jsonl").read_text().splitlines()]
        self.assertEqual([r["status"] for r in records], ["RESERVED","COMPLETED","RESERVED","COMPLETED"])
        self.assertTrue(all(r["campaign_id"] == CAMPAIGN for r in records))

    def test_manifest_rejects_identity_history_or_integrity_before_weights(self):
        for key, value in [("campaign_id","issue142-real-c142-fcn42-epoch14-v1"),("seed",43),("test_executed",True),("clinical_validated",True),
                           ("scientific_freeze","APPROVED"),("academic_D02","RESOLVED"),
                           ("checkpoint_sha256","0" * 64),("protocol_sha256","0" * 64)]:
            changed = {**self.manifest,key:value}
            data = json.dumps(changed).encode()
            (self.root / MANIFEST).write_bytes(data)
            with self.assertRaises((ValueError,PermissionError)):
                validate_manifest(self.root, MANIFEST, digest(data))

    def test_reserved_records_source_mismatch_target_and_split_rejected(self):
        for mutate in [lambda w:w["identity"].update(record_id="101"),lambda w:w.update(source_ref="other"),lambda w:w.update(split="train"),
                       lambda w:w.update(annotations={"expected":"AFIB"}),lambda w:w.update(expected="N"),
                       lambda w:w.update(signal_epoch_id="other"),lambda w:w["samples"]["values"].__setitem__(0,999)]:
            window = window_fixture()
            mutate(window)
            with self.assertRaises((ValueError,PermissionError)):
                validate_window(window)

    def test_preparation_refusal_no_forward_and_no_reservation(self):
        resident = OwnResident(self.root, MANIFEST, self.hash)
        window = window_fixture(True)
        window["samples"]["values"] = [0] * len(window["X"])
        window["X"] = window["samples"]["values"].copy()
        result = resident.predict(window)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertFalse(result["forward_executed"])
        self.assertFalse((resident.directory / "operations.jsonl").exists())

    def test_failure_consumes_reservation_and_restart_preserves_records(self):
        resident = OwnResident(self.root, MANIFEST, self.hash)
        with patch.object(resident.model,"forward",side_effect=RuntimeError("artificial_forward_failure")):
            with self.assertRaises(RuntimeError):
                resident.predict(window_fixture())
        before = (resident.directory / "operations.jsonl").read_text()
        self.assertEqual([json.loads(line)["status"] for line in before.splitlines()],["RESERVED","FAILED"])
        restarted = OwnResident(self.root, MANIFEST, self.hash)
        restarted.predict(window_fixture(True))
        self.assertTrue((resident.directory / "operations.jsonl").read_text().startswith(before))

    def test_concurrent_worker_lock_prevents_forward_and_changed_authority_fails(self):
        resident = OwnResident(self.root, MANIFEST, self.hash)
        with (resident.directory / "worker.lock").open("w") as lock:
            fcntl.flock(lock.fileno(),fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                resident.predict(window_fixture())
        self.assertFalse((resident.directory / "operations.jsonl").exists())
        (self.root / MANIFEST).write_text("{}")
        with self.assertRaises(ValueError):
            resident.predict(window_fixture())

    def test_stop_of_new_campaign_blocks_existing_resident_without_reset(self):
        resident = OwnResident(self.root, MANIFEST, self.hash)
        stop = self.root / "ml/reports/rhythm_v1/own_nafib_20261030_v1/STOP"
        stop.parent.mkdir(parents=True)
        stop.write_text("author stop; artificial test")
        with self.assertRaises(PermissionError):
            resident.predict(window_fixture())
        self.assertFalse((resident.directory / "operations.jsonl").exists())

    def test_stop_during_forward_records_failure_without_releasing_prediction(self):
        resident = OwnResident(self.root, MANIFEST, self.hash)
        original = resident.model.forward
        stop = self.root / "ml/reports/rhythm_v1/own_nafib_20261030_v1/STOP"
        def stop_during_forward(tensor):
            result = original(tensor)
            stop.parent.mkdir(parents=True)
            stop.write_text("artificial stop during forward")
            return result
        with patch.object(resident.model, "forward", side_effect=stop_during_forward):
            with self.assertRaises(PermissionError):
                resident.predict(window_fixture())
        self.assertEqual([json.loads(line)["status"] for line in
                          (resident.directory / "operations.jsonl").read_text().splitlines()], ["RESERVED", "FAILED"])


if __name__ == "__main__":
    unittest.main()
