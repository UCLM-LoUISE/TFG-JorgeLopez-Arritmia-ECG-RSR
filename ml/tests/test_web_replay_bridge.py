"""#142 bridge regression: only self-generated arithmetic fixtures on CPU."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
from copy import deepcopy
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'ml/src'))
from rhythm import web_replay_bridge as bridge
from rhythm import mitbih_replay as replay


class WebReplayBridgeTest(unittest.TestCase):
    def valid_read_request(self):
        issued = datetime.now(timezone.utc) - timedelta(minutes=1)
        grant = {"approved": True, "revoked": False, "operation": "replay_development",
                 "build_sha256": replay.BUILD_SHA, "author": "ARTIFICIAL TEST", "authorization_id": "fixture-read",
                 "issued_at": issued.isoformat(), "expires_at": (issued + timedelta(hours=24)).isoformat(),
                 "records": [{"record_id": rid, "split": split, "start_tick": 0, "end_tick": 7201,
                              "visible_end_tick": 7200, "auxiliary_purpose": "causal_boundary"}
                             for rid, split in bridge.READ_RECORDS.items()]}
        return {"mode": "development", "record_id": "100", "split": "train", "start_tick": 0,
                "count": 7201, "authorization": grant}

    def test_read_scope_includes_exactly_one_auxiliary_sample(self):
        request = self.valid_read_request()
        self.assertEqual(bridge.validate_development_request(request), request["authorization"])
        # Pure validation: no signal/adapter is opened.
        for change in (lambda r: r.update(count=7200), lambda r: r.update(count=7202),
                       lambda r: r.update(start_tick=1), lambda r: r.update(record_id="201"),
                       lambda r: r.update(split="test"), lambda r: r.update(path="../private")):
            invalid = deepcopy(request); change(invalid)
            with patch.object(replay, "MitBihReplayAdapter", side_effect=AssertionError("MUST_NOT_READ")):
                with self.assertRaises(PermissionError): bridge.dispatch(invalid)

    def test_expired_revoked_and_extended_grant_denied_before_adapter(self):
        request = self.valid_read_request()
        for change in (lambda g: g.update(revoked=True), lambda g: g.update(approved=False),
                       lambda g: g.update(expires_at="2000-01-01T00:00:00Z"),
                       lambda g: g.update(expires_at="2099-01-01T00:00:00Z"),
                       lambda g: g["records"][0].update(visible_end_tick=7201)):
            invalid = deepcopy(request); change(invalid["authorization"])
            with patch.object(replay, "MitBihReplayAdapter", side_effect=AssertionError("MUST_NOT_READ")):
                with self.assertRaises(PermissionError): bridge.dispatch(invalid)

    def test_prefix_context_is_not_eof_and_preserves_original_support(self):
        with tempfile.TemporaryDirectory(prefix="issue142-context-fixture-") as root:
            authority = bridge.build_fixture(root)
            adapter = replay.MitBihReplayAdapter.__new__(replay.MitBihReplayAdapter)
            adapter._initialize("201", "train", authority)
            result = bridge.collect(adapter, count=7201)
            self.assertEqual(result["descriptor"]["source_end_tick"], 9000)
            self.assertFalse(result["fragments"][-1]["reader_state"]["end_of_source"])
            self.assertEqual(sum(len(row["signal"]["samples"]["values"]) for row in result["fragments"]), 7201)
            self.assertEqual(result["fragments"][-1]["signal"]["samples"]["time_ticks"][-1], 7200)

    def test_deterministic_manifest_and_separate_reference(self):
        a = bridge.artificial_reference('201')
        b = bridge.artificial_reference('201')
        self.assertEqual(a, b)
        self.assertTrue(a['manifest']['artificial'])
        self.assertFalse(a['manifest']['clinical_data'])
        self.assertEqual(len(a['fragments']), 3)
        self.assertEqual(a['annotations']['annotation_type'], 'rhythm')
        self.assertNotIn('annotations', a['fragments'][0]['signal'])
        self.assertEqual(a['fragments'][-1]['reader_state']['data_complete_until_tick'], 9000)
        self.assertTrue(a['fragments'][-1]['reader_state']['end_of_source'])

    def test_adapter_io_is_bounded_to_transport_pages_not_browser_frames(self):
        reads = []
        original = replay._read_pinned
        def counted(authority, relative, expected):
            reads.append(relative)
            return original(authority, relative, expected)
        with patch.object(replay, '_read_pinned', side_effect=counted):
            bridge.artificial_reference('201')
        # Authentic #125 validates each page. One25s HTTP resource = three pages;
        # Node's bounded cache then serves replay/seek without calling the bridge.
        self.assertEqual(sum(p.endswith('/signals/201.npy') for p in reads), 3)
        self.assertEqual(sum(p.endswith('/intervals.jsonl') for p in reads), 1)
        self.assertFalse(any(p.endswith('/signals/202.npy') for p in reads))

    def test_authentic_adapter_identity_and_two_clocks(self):
        a, b = bridge.artificial_reference('201'), bridge.artificial_reference('202')
        self.assertEqual(a['descriptor']['identity']['group_id'], b['descriptor']['identity']['group_id'])
        self.assertNotEqual(a['descriptor']['timebase']['clock_id'], b['descriptor']['timebase']['clock_id'])
        self.assertNotEqual(a['descriptor']['signal_epoch_id'], b['descriptor']['signal_epoch_id'])
        self.assertEqual(a['descriptor']['provenance']['adapter_ref'], replay.ADAPTER_REF)
        self.assertEqual(a['descriptor']['timebase']['grid_origin_tick'], 0)

    def test_development_denial_precedes_adapter_or_file_access(self):
        with patch.object(replay, 'MitBihReplayAdapter', side_effect=AssertionError('MUST_NOT_OPEN')):
            for request in ({'mode':'fixture','record_id':'../private'}, {'mode':'development'},
                            {'mode':'development','record_id':'201','split':'test','start_tick':0,'count':1,'authorization':{}}):
                with self.assertRaises(PermissionError): bridge.dispatch(request)

    def test_reserved_membership_rejected_before_any_file_read(self):
        grant = {'approved':True,'operation':'replay_development','build_sha256':replay.BUILD_SHA,
                 'records':[{'record_id':'201','split':'test','start_tick':0,'end_tick':10}]}
        with patch.object(replay, '_read_pinned', side_effect=AssertionError('MUST_NOT_READ')):
            with self.assertRaises(PermissionError):
                bridge.dispatch({'mode':'development','record_id':'201','split':'test',
                                 'start_tick':0,'count':1,'authorization':grant})

    def test_bounded_transport_rejects_overrun(self):
        with tempfile.TemporaryDirectory(prefix='issue142-artificial-test-') as root:
            authority = bridge.build_fixture(root)
            adapter = replay.MitBihReplayAdapter.__new__(replay.MitBihReplayAdapter)
            adapter._initialize('201', 'train', authority)
            for kwargs in ({'count':9001},{'count':0},{'start_tick':1,'count':9000}):
                with self.assertRaises(ValueError): bridge.collect(adapter, **kwargs)

if __name__ == '__main__': unittest.main()
