"""Archive preservation and fail-closed freeze tests, with synthetic bytes only."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ml.scripts import e5c_study


class StudyPreservationTests(unittest.TestCase):
    def test_existing_freeze_directory_is_not_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "freeze_output_exists"):
                e5c_study.freeze(Path(directory), Path(directory))

    def test_wrong_archived_hash_fails_before_creating_output(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            with patch.object(e5c_study, "read_snapshot", return_value=b"changed"):
                with self.assertRaisesRegex(ValueError, "sealed_archive_changed"):
                    e5c_study.freeze(Path(directory), output)
            self.assertFalse(output.exists())

    def test_receipts_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            e5c_study.write_new(path, {"generation": "original"})
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                e5c_study.write_new(path, {"generation": "replacement"})
            self.assertEqual(path.read_bytes(), original)

    def test_changed_implementation_is_rejected_before_evaluation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "output"
            output.mkdir()
            protocol = {"inputs": {}, "model_metadata": {}, "implementation": {"code.py": "0" * 64}}
            (output / "protocol.json").write_text(json.dumps(protocol))
            (root / "code.py").write_text("changed implementation")
            with self.assertRaisesRegex(ValueError, "freeze_changed"):
                e5c_study.run(root, output)
            self.assertFalse((output / "results.json").exists())


if __name__ == "__main__":
    unittest.main()
