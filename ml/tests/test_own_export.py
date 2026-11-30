"""Stdlib-only export regressions: fabricated metadata/bytes, no tensors or data."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from rhythm import own_export
from rhythm.own_campaign import CampaignLedger, allowed_ids, compute_selection, sha, write


def fabricated_campaign(root):
    """Context validation is a separate boundary; exercise real export/ledger I/O."""
    config = {"model_id": "own-nafib-multiscale-v1", "model_version": "20261030-v1",
              "configurations": {"C1": {}, "C2": {}}, "training": {"seeds": [42, 43, 44]},
              "controls": {"afib_groups": ["mitdb_subject_201_202", "mitdb_subject_203",
                                          "mitdb_subject_210", "mitdb_subject_217", "mitdb_subject_222"]}}
    reports = root / "ml/reports/rhythm_v1/own_nafib_20261030_v1"
    models = root / "ml/models/rhythm_v1/own_nafib_20261030_v1"
    prereg = {"authorization_sha256": "a" * 64, "artificial_fixture": True}
    write(root / own_export.CONFIG, config)
    write(reports / "preregistration.json", prereg)
    ledger = CampaignLedger(reports, sha(reports / "preregistration.json"), allowed_ids(config))
    ledger.initialize()
    checkpoint = models / "C2_seed42/checkpoint.pt"
    checkpoint.parent.mkdir(parents=True)
    checkpoint.write_bytes(b"ARTIFICIAL HASH FIXTURE; NOT A TORCH CHECKPOINT")
    for filename in ("own_model.py", "own_preparation.py", "own_worker.py"):
        path = root / "ml/src/rhythm" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# fabricated source identity for export test only\n")
    with ledger.lock():
        for configuration in ("C1", "C2"):
            for seed in (42, 43, 44):
                run_id = f"{configuration}_seed{seed}"
                result = {"configuration": configuration, "seed": seed, "status": "COMPLETED",
                          "test_executed": False, "checkpoint_epoch": 2,
                          "checkpoint_sha256": sha(checkpoint),
                          "preparation": {"version": "artificial-export-fixture", "raw_preserved": True},
                          "metrics": {"macro_f1": 0.6 if configuration == "C1" else 0.7}}
                ledger.reserve(run_id)
                result_path = reports / run_id / "result.json"
                write(result_path, result)
                ledger.finish(run_id, "COMPLETED", {"result_sha256": sha(result_path)})
        write(reports / "selection.json", compute_selection(reports, config, ledger))
    return (root, config, reports, models, prereg), ledger


class OwnExportTests(unittest.TestCase):
    def test_representative_export_preserves_ledger_and_cannot_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="own-export-artificial-") as temporary:
            context, ledger = fabricated_campaign(Path(temporary))
            before = ledger.path.read_bytes()
            with patch.object(own_export, "context", return_value=context):
                outcome = own_export.export(context[0])
                manifest_path = Path(outcome["path"])
                manifest_bytes = manifest_path.read_bytes()
                manifest = json.loads(manifest_bytes)
                self.assertEqual((manifest["configuration"], manifest["seed"]), ("C2", 42))
                self.assertEqual(manifest["scientific_freeze"], "FREEZE_BLOCKED")
                self.assertEqual(manifest["academic_D02"], "PENDING_ACADEMIC_SCOPE_RESOLUTION")
                self.assertEqual(manifest["device_efficacy"], "NOT_EVALUABLE")
                self.assertFalse(manifest["test_executed"])
                self.assertFalse(manifest["clinical_validated"])
                self.assertEqual(outcome["sha256"], sha(manifest_path))
                with self.assertRaises(FileExistsError):
                    own_export.export(context[0])
                self.assertEqual(manifest_path.read_bytes(), manifest_bytes)
                self.assertEqual(ledger.path.read_bytes(), before)

    def test_modified_selection_result_or_checkpoint_cannot_be_exported(self):
        for artifact in ("selection", "result", "checkpoint"):
            with self.subTest(artifact=artifact), tempfile.TemporaryDirectory(prefix="own-export-artificial-") as temporary:
                context, _ = fabricated_campaign(Path(temporary))
                root, _, reports, models, _ = context
                if artifact == "checkpoint":
                    (models / "C2_seed42/checkpoint.pt").write_bytes(b"CHANGED ARTIFICIAL BYTES")
                else:
                    path = reports / ("selection.json" if artifact == "selection" else "C2_seed42/result.json")
                    value = json.loads(path.read_text())
                    value["configuration"] = "C1"
                    path.write_text(json.dumps(value))
                with patch.object(own_export, "context", return_value=context):
                    with self.assertRaises(ValueError):
                        own_export.export(root)
                self.assertFalse((models / "selected.json").exists())

    def test_stop_active_fit_and_concurrent_lock_prevent_export(self):
        for state in ("STOP", "RUNNING", "LOCKED"):
            with self.subTest(state=state), tempfile.TemporaryDirectory(prefix="own-export-artificial-") as temporary:
                context, ledger = fabricated_campaign(Path(temporary))
                root, _, reports, models, _ = context
                with patch.object(own_export, "context", return_value=context):
                    if state == "STOP":
                        (reports / "STOP").write_text("artificial stop marker")
                        with self.assertRaises(InterruptedError):
                            own_export.export(root)
                    elif state == "RUNNING":
                        with ledger.lock():
                            ledger.reserve("control_201_202")
                        with self.assertRaises(ValueError):
                            own_export.export(root)
                        self.assertTrue(ledger.state()["attempts"]["control_201_202"]["consumed"])
                    else:
                        with ledger.lock():
                            with self.assertRaises(BlockingIOError):
                                own_export.export(root)
                self.assertFalse((models / "selected.json").exists())


if __name__ == "__main__":
    unittest.main()
