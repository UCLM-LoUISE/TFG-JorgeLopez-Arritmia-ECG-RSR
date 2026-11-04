"""Artificial E4 source fixtures only; no real files, models or held-out access."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rhythm import e4_sources as sources


class GridTests(unittest.TestCase):
    def test_full_source_counts_and_nested_original_zero_grids(self):
        grids = {s: list(sources.window_bounds(0, 650000, stride_seconds=s)) for s in (1, 2, 10)}
        self.assertEqual({s: len(v) for s, v in grids.items()}, {1: 1796, 2: 898, 10: 180})
        self.assertLessEqual(set(grids[10]), set(grids[2]))
        self.assertLessEqual(set(grids[2]), set(grids[1]))
        self.assertEqual(grids[1][0], (0, 3600))
        self.assertEqual(grids[1][-1], (646200, 649800))

    def test_fixed_diagnostics_counts(self):
        expected = {"100": [4, 16, 31], "210": [4, 16, 31], "201": [10, 46, 91], "202": [5, 23, 46]}
        for rid, start, end in sources.DIAGNOSTICS:
            self.assertEqual([len(list(sources.window_bounds(start*360, end*360, stride_seconds=s)))
                              for s in (10, 2, 1)], expected[rid])

    def test_nonaligned_origin_exclusive_support_and_incomplete_tail(self):
        self.assertEqual(list(sources.window_bounds(1, 3960)), [(360, 3960)])
        self.assertEqual(list(sources.window_bounds(1, 3959)), [])
        self.assertEqual(list(sources.window_bounds(3600, 7200)), [(3600, 7200)])
        self.assertEqual(list(sources.window_bounds(0, 3599)), [])

    def test_adc_clock_is_not_assumed_360hz(self):
        self.assertEqual(list(sources.window_bounds(402058, 422000, ticks_per_second=1000, stride_seconds=10)),
                         [(410000, 420000)])
        self.assertEqual(list(sources.window_bounds(402058, 413000, ticks_per_second=1000)), [(403000, 413000)])

    def test_invalid_grid_types_and_durations(self):
        for kwargs in ({"stride_seconds": 5}, {"ticks_per_second": 0}, {"stride_seconds": True}):
            with self.assertRaises(ValueError): list(sources.window_bounds(0, 3600, **kwargs))
        with self.assertRaises(ValueError): list(sources.window_bounds(0.0, 3600))


def selection(start=0, end=10800):
    ref = "mitbih_original/1.0.0/artificial"
    return {"record_id": "artificial", "group_id": "fixture_group", "split": "validation", "subset": "validation",
            "start_tick": start, "end_tick": end, "channel": 0, "channel_ref": "MLII", "unit": "mV",
            "ticks_per_second": 360, "source_ref": ref, "signal_epoch_id": ref + "/epoch/0",
            "clock_id": ref + "/clock/source-index", "source_sha256": {"dat": "a"*64}, "raw_sha256": "a"*64}


def fixture_page(row, request, *, future_change=False):
    start, end = request["start_tick"], request["start_tick"] + request["count"]
    ticks = list(range(start, end))
    values = [float(t if not future_change or t < 3600 else -t) for t in ticks]
    return {"kind": "library_page", "start_tick": start, "end_tick": end, "annotations": None,
            "artificial": False, "read_costs": {"wall_seconds": 0.001}, "signal": {
                "representation": "raw", "processing_ref": None,
                "identity": {"source_id": row["source_ref"], "record_id": row["record_id"], "group_id": row["group_id"]},
                "signal_epoch_id": row["signal_epoch_id"], "split": row["split"],
                "timebase": {"clock_id": row["clock_id"], "ticks_per_second": 360, "grid_origin_tick": 0,
                             "uniform_period_ticks": 1, "timestamp_origin": "uniform_source_reconstructed"},
                "channel": {"index": 0, "name": "MLII", "unit": "mV", "lead": "MLII"}, "raw_ref": "sha256:" + row["raw_sha256"],
                "provenance": {"source_sha256": row["source_sha256"]},
                "samples": {"values": values, "source_indices": ticks, "time_ticks": ticks.copy()}}}


class IteratorTests(unittest.TestCase):
    def run_iterator(self, row=None, mutate=None, change_future=False, authority=None):
        row = row or selection()
        record = {"record_id": row["record_id"], "split": row["split"], "group_id": row["group_id"], "samples_per_channel": 20000}
        context = {"catalog": {"records": [record], "raw_relative_path": "raw"}}
        freeze = {"authority_sha256": "fixture-authority", "files": {}, "selection": [row]}
        requests = []
        def page(root, request, catalog, grant):
            requests.append(request)
            output = fixture_page(row, request, future_change=change_future)
            if mutate: mutate(output)
            return output
        with patch.object(sources.library, "read_authority", side_effect=authority,
                          return_value=(context, {}, "fixture-authority")), \
             patch.object(sources.library, "validate_request"), \
             patch.object(sources.library, "read_page", side_effect=page), \
             patch.object(sources, "file_sha", return_value="a"*64):
            return list(sources.iter_windows(Path("/fixture"), freeze)), requests

    def test_pages_bounded_exact_support_and_annotation_isolation(self):
        rows, requests = self.run_iterator()
        self.assertEqual(len(rows), 21)
        self.assertTrue(all(not q["annotations"] and q["count"] <= 7200 for q in requests))
        self.assertEqual(len(requests), 2)
        first, values, indices, frontier = rows[0]
        self.assertEqual((first["start_tick"], first["end_tick"], frontier), (0, 3600, 3600))
        self.assertEqual(values, [float(v) for v in range(3600)])
        self.assertEqual(indices, list(range(3600)))
        self.assertEqual(first["read_ahead_end_tick"], 7200)
        self.assertNotIn("annotations", first)
        self.assertNotIn("label", first)
        self.assertEqual(first["policy_strides_seconds"], [10, 2, 1])

    def test_mutating_prefetched_future_does_not_change_earlier_support_or_key(self):
        before, _ = self.run_iterator()
        changed, _ = self.run_iterator(change_future=True)
        self.assertEqual(before[0], changed[0])
        self.assertNotEqual(before[1][1], changed[1][1])

    def test_nonaligned_start_keeps_original_clock(self):
        rows, _ = self.run_iterator(selection(1, 3960))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0]["start_tick"], 360)
        self.assertEqual(rows[0][2][0], 360)

    def test_channel_source_epoch_clock_and_sample_gap_rejected(self):
        changes = [lambda p: p["signal"]["channel"].update(index=1),
                   lambda p: p["signal"]["identity"].update(source_id="wrong"),
                   lambda p: p["signal"].update(signal_epoch_id="reset"),
                   lambda p: p["signal"]["timebase"].update(clock_id="new-clock"),
                   lambda p: p["signal"]["timebase"].update(grid_origin_tick=360),
                   lambda p: p["signal"]["timebase"].update(uniform_period_ticks=2),
                   lambda p: p["signal"].update(split="test"),
                   lambda p: p["signal"]["samples"]["source_indices"].__setitem__(3, 99),
                   lambda p: p.update(annotations=[{"label": "(AFIB"}])]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_iterator(mutate=change)

    def test_authority_change_precedes_page_read(self):
        with self.assertRaisesRegex(ValueError, "authority_changed"):
            self.run_iterator(authority=lambda root: ({"catalog": {}}, {}, "different"))

    def test_null_original_is_retained_not_filled_or_silently_normal(self):
        rows, _ = self.run_iterator(mutate=lambda p: p["signal"]["samples"]["values"].__setitem__(5, None))
        self.assertIsNone(rows[0][1][5])


class HashTests(unittest.TestCase):
    def test_stream_hash_and_symlink_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.dat"
            payload = b"artificial" * 20000
            path.write_bytes(payload)
            self.assertEqual(sources.file_sha(path), hashlib.sha256(payload).hexdigest())
            alias = Path(directory) / "alias.dat"
            alias.symlink_to(path)
            with self.assertRaises(ValueError): sources.file_sha(alias)


class PermissionTests(unittest.TestCase):
    def test_changed_validation_selection_stops_before_any_source_open(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / sources.SPLIT
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"partitions": {"validation": {"records": ["101"]}}}))
            with patch.object(sources, "_authority", return_value=({}, {}, "fixture")), \
                 patch.object(sources, "file_sha", side_effect=AssertionError("Source hashing before eligibility")):
                with self.assertRaisesRegex(ValueError, "population_changed"):
                    sources.audit_sources(root)

    def test_forbidden_split_and_changed_channel_stop_before_reader(self):
        row = selection()
        catalog_record = {"record_id": row["record_id"], "group_id": row["group_id"], "split": "validation", "samples_per_channel": 20000}
        for changed in ({**row, "split": "test"}, {**row, "channel": 1}, {**row, "group_id": "different"}):
            with self.subTest(changed=changed), patch.object(sources.library, "validate_request", side_effect=AssertionError("Scope not checked")):
                with self.assertRaisesRegex(ValueError, "selection_scope"):
                    sources._check_scope(changed, {"catalog": {"records": [catalog_record]}}, {})


if __name__ == "__main__":
    unittest.main()
