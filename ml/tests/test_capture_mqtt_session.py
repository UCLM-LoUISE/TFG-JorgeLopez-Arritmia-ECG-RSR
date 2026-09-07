"""Contract checks for historical samples and object batches in CLI captures."""

import csv
import importlib.util
import io
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "src/data/capture_mqtt_session.py"
SPEC = importlib.util.spec_from_file_location("capture_mqtt_session", SCRIPT)
capture = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(capture)


class CaptureMqttSessionTest(unittest.TestCase):
    def test_historical_sample_keeps_raw_zero_values(self):
        payload = {"sample_index": 0, "time_ms": 0, "value": 0}
        samples = capture.extract_samples(payload)
        self.assertEqual(samples, [payload])
        row = capture.normalize_message(samples[0], "ecg/test")
        self.assertEqual(row["value"], 0)
        self.assertEqual(row["time_s"], 0)
        self.assertEqual(list(row), capture.CSV_COLUMNS)

    def test_batch_expands_to_one_csv_row_per_sample_and_inherits_metadata(self):
        payload = {
            "type": "ecg_batch", "device_id": "test", "source": "A0",
            "lead": "unknown", "acquisition_sampling_rate_hz": 200,
            "publish_interval_ms": 100, "dropped_samples": 7,
            "queue_capacity": 512, "queue_depth": 300, "queue_high_watermark": 438,
            "free_heap_bytes": 12000, "oldest_sample_age_ms": 1500,
            "samples": [
                {"sample_index": 40, "time_ms": 1000, "value": 512},
                {"sample_index": 41, "time_ms": 1005, "value": 0, "protocol": 'a,"b"'},
            ],
        }
        samples = capture.extract_samples(payload)
        target = io.StringIO()
        writer = csv.DictWriter(target, fieldnames=capture.CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(capture.normalize_message(sample, "ecg/test") for sample in samples)
        rows = list(csv.DictReader(io.StringIO(target.getvalue())))
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["sample_index"] for row in rows], ["40", "41"])
        self.assertEqual([row["time_ms"] for row in rows], ["1000", "1005"])
        self.assertEqual([row["value"] for row in rows], ["512", "0"])
        self.assertEqual(rows[1]["protocol"], 'a,"b"')
        for row in rows:
            self.assertEqual(row["acquisition_sampling_rate_hz"], "200")
            self.assertEqual(row["lead"], "unknown")
        self.assertNotIn("device_id", payload["samples"][0])
        self.assertEqual(samples[0]["dropped_samples"], 7)

    def test_malformed_batch_is_not_mistaken_for_a_single_empty_sample(self):
        for payload in [None, [], {"type": "ecg_batch"}, {"samples": None}, {"samples": [[0, 0, 512]]}]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                capture.extract_samples(payload)
        self.assertEqual(capture.extract_samples({"samples": []}), [])


if __name__ == "__main__":
    unittest.main()
