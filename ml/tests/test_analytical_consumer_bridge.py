"""#141: real #125 adapter -> real JS consumer, entirely fabricated CPU data.

No production authority, ECG, test split, model or predictor is opened. The
existing #125 ReplayFixture constructs a temporary bundle and pins its bytes.
Explicit I/O/import/network guards cover both Python and the Node subprocess;
they are regression-test boundaries, not an OS sandbox against hostile code.
"""
from __future__ import annotations

import builtins
from contextlib import ExitStack
import importlib.abc
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
PROTECTED = tuple(ROOT / item for item in (
    "ml/data", "ml/models", "ml/reports", "ml/notebooks", "backend/captures",
))
NODE_RUNNER = r"""
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { syncBuiltinESMExports } from 'node:module';
import net from 'node:net';
import http from 'node:http';
import https from 'node:https';
import dgram from 'node:dgram';
import child from 'node:child_process';
const root=process.env.ISSUE141_ROOT;
const forbidden=[];
const originalRead=fs.readFileSync;
function blocked(kind) { return (...args) => { forbidden.push(kind); throw new Error('Forbidden bridge operation: '+kind); }; }
function check(file) {
  if (typeof file==='number') return;
  const value=file instanceof URL ? fileURLToPath(file) : file;
  if (typeof value!=='string' && !Buffer.isBuffer(value)) return;
  const resolved=path.resolve(String(value));
  for(const prefix of ['ml/data','ml/models','ml/reports','ml/notebooks','backend/captures']) {
    const protectedPath=path.join(root,prefix);
    if(resolved===protectedPath || resolved.startsWith(protectedPath+path.sep)) {
      forbidden.push('protected_read'); throw new Error('Protected scientific tree');
    }
  }
}
for(const name of ['readFileSync','readFile','openSync','open','createReadStream']) {
  const original=fs[name]; fs[name]=function(file,...rest) {check(file);return original.call(this,file,...rest);};
}
for(const name of ['readFile','open']) {
  const original=fsp[name]; fsp[name]=function(file,...rest) {check(file);return original.call(this,file,...rest);};
}
for(const name of ['writeFileSync','writeFile','appendFileSync','appendFile','createWriteStream']) fs[name]=blocked('filesystem_write');
for(const name of ['writeFile','appendFile','mkdir','rm','unlink']) fsp[name]=blocked('filesystem_write');
for(const name of ['connect','createConnection','createServer']) net[name]=blocked('network');
for(const module of [http,https]) for(const name of ['request','get','createServer']) module[name]=blocked('network');
dgram.createSocket=blocked('network');
for(const name of ['exec','execFile','spawn','fork','execSync','execFileSync','spawnSync']) child[name]=blocked('child_process');
globalThis.fetch=blocked('network');
syncBuiltinESMExports();
const request=JSON.parse(originalRead.call(fs,0,'utf8'));
const {createAnalyticalConsumer}=await import(pathToFileURL(path.join(root,'frontend/src/lib/analyticalConsumer.js')));
const consumer=createAnalyticalConsumer({maxSamples:12000});
const windows=[];
const executions=[];
const states=[];
function collect(output) {
  if(output && Array.isArray(output.windows)) windows.push(...output.windows);
  if(output?.state) states.push(output.state);
}
for(const segment of request.segments) {
  const execution=consumer.beginExecution({reason:segment.reason??'reset',reconstruction:segment.reconstruction??'from_origin'});
  executions.push(execution);
  for(const delivery of segment.deliveries) collect(consumer.ingest(delivery,{executionId:execution,annotations:segment.annotations??null}));
  if(segment.finish) collect(consumer.finish(segment.finish));
  if(segment.staleDelivery) collect(consumer.ingest(segment.staleDelivery,{executionId:executions[0]}));
}
const state=consumer.getState();
consumer.dispose();
process.stdout.write(JSON.stringify({windows,state,states,forbidden,disposed:consumer.getState()}));
"""


class _NoModels(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".", 1)[0] in {"torch", "tensorflow", "jax", "wfdb"}:
            raise PermissionError("Scientific/model framework forbidden in #141 bridge")
        return None


class _FixtureGuard:
    def __init__(self):
        self.denied = []
        self.stack = ExitStack()
        self.finder = _NoModels()

    def _check(self, file, write=False):
        if isinstance(file, int) or file is None:
            return
        try:
            resolved = Path(os.path.realpath(os.fspath(file)))
        except (TypeError, ValueError):
            return
        if any(resolved == item or item in resolved.parents for item in PROTECTED):
            self.denied.append("protected_scientific_path")
            raise PermissionError("Protected scientific path in artificial bridge")
        if write and (resolved == ROOT or ROOT in resolved.parents):
            self.denied.append("repository_write")
            raise PermissionError("Tests may write fixtures only outside repository")

    def __enter__(self):
        original_open, original_io_open, original_os_open = builtins.open, io.open, os.open
        def guarded_open(file, mode="r", *args, **kwargs):
            self._check(file, any(flag in mode for flag in "wax+"))
            return original_open(file, mode, *args, **kwargs)
        def guarded_io_open(file, mode="r", *args, **kwargs):
            self._check(file, any(flag in mode for flag in "wax+"))
            return original_io_open(file, mode, *args, **kwargs)
        def guarded_os_open(file, flags, *args, **kwargs):
            self._check(file, bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)))
            return original_os_open(file, flags, *args, **kwargs)
        def blocked_network(*args, **kwargs):
            self.denied.append("network")
            raise PermissionError("Network forbidden in #141 bridge")
        self.stack.enter_context(patch("builtins.open", guarded_open))
        self.stack.enter_context(patch("io.open", guarded_io_open))
        self.stack.enter_context(patch("os.open", guarded_os_open))
        self.stack.enter_context(patch("socket.socket", blocked_network))
        self.stack.enter_context(patch("socket.create_connection", blocked_network))
        sys.meta_path.insert(0, self.finder)
        return self

    def __exit__(self, *exc):
        sys.meta_path.remove(self.finder)
        return self.stack.__exit__(*exc)


class AnalyticalConsumerBridgeTest(unittest.TestCase):
    """Only deterministic temporary fixtures; no scientific execution."""
    def setUp(self):
        self.guard = self.enterContext(_FixtureGuard())
        previous_path = list(sys.path)
        self.addCleanup(lambda: sys.path.__setitem__(slice(None), previous_path))
        sys.path.insert(0, str(ROOT / "ml/tests"))
        from test_mitbih_replay import ReplayFixture
        self.directory = self.enterContext(tempfile.TemporaryDirectory(prefix="issue141-adapter-fixture-"))
        self.fixture = ReplayFixture(self.directory, count=7205)

    def tearDown(self):
        self.assertEqual(self.guard.denied, [])
        self.assertNotIn("torch", sys.modules)
        self.assertNotIn("wfdb", sys.modules)

    def deliveries(self, rid="100", batch=32, *, seek=None):
        adapter = self.fixture.adapter(rid, "validation" if rid == "203" else "train")
        annotations = adapter.read_annotations()
        if seek is not None:
            adapter.seek(seek)
        chunks = []
        while True:
            chunk = adapter.read_chunk(batch)
            chunks.append(chunk)
            if chunk["reader_state"]["end_of_source"]:
                break
        return {"deliveries": chunks, "annotations": annotations,
                "finish": chunks[-1]["reader_state"]}

    def run_consumer(self, segments):
        result = subprocess.run(
            ["node", "--input-type=module", "--eval", NODE_RUNNER],
            input=json.dumps({"segments": segments}, allow_nan=False),
            text=True, capture_output=True, cwd=ROOT, timeout=120,
            env={"PATH": os.environ.get("PATH", ""), "ISSUE141_ROOT": str(ROOT),
                 "TZ": "UTC", "NODE_OPTIONS": ""},
        )
        self.assertEqual(result.returncode, 0, result.stderr[-8000:])
        output = json.loads(result.stdout)
        self.assertEqual(output["forbidden"], [])
        return output

    def test_real_adapter_batches_1_10_32_have_identical_windows_and_exact_values(self):
        outputs = []
        for batch in (1, 10, 32):
            segment = self.deliveries(batch=batch)
            before = json.dumps(segment, sort_keys=True, allow_nan=False)
            output = self.run_consumer([segment])
            self.assertEqual(json.dumps(segment, sort_keys=True, allow_nan=False), before)
            windows = output["windows"]
            ready = [w for w in windows if w["availability"] == "ready"]
            self.assertEqual([(w["start_tick"], w["end_tick"]) for w in ready], [(0, 3600), (3600, 7200)])
            for index, window in enumerate(ready):
                expected = self.fixture.arrays["100"][index * 3600:(index + 1) * 3600].tolist()
                self.assertEqual(window["X"], expected)
                self.assertEqual(window["raw_sample_count"], 3600)
                self.assertEqual(window["samples"]["time_ticks"], list(range(index * 3600, (index + 1) * 3600)))
                self.assertEqual(window["decision_time"], window["end_tick"])
                self.assertIsNone(window["expected"])
            outputs.append(windows)
        self.assertEqual(outputs[0], outputs[1])
        self.assertEqual(outputs[1], outputs[2])

    def test_real_adapter_eof_keeps_incomplete_tail_and_does_not_duplicate_it(self):
        output = self.run_consumer([self.deliveries(batch=32)])
        tail = [w for w in output["windows"] if w["start_tick"] == 7200]
        self.assertEqual(len(tail), 1)
        self.assertEqual(tail[0]["availability"], "not_ready")
        self.assertEqual(tail[0]["reason_code"], "insufficient_data")
        self.assertIsNone(tail[0]["X"])
        self.assertEqual(tail[0]["raw_sample_count"], 5)
        self.assertIsNone(tail[0]["decision_time"])

    def test_real_reference_annotations_remain_separate_from_exact_x(self):
        segment = self.deliveries("203", batch=32)
        output = self.run_consumer([segment])
        ready = [w for w in output["windows"] if w["availability"] == "ready"]
        self.assertEqual(len(ready), 2)
        for index, window in enumerate(ready):
            self.assertEqual(window["X"], self.fixture.arrays["203"][index * 3600:(index + 1) * 3600].tolist())
            self.assertEqual(window["annotations"], segment["annotations"])
            self.assertNotIn("predicted_class", window)
            self.assertNotIn("scores", window)
            self.assertIsNone(window["expected"])

    def test_201_and_202_keep_separate_clocks_despite_shared_group(self):
        first, second = self.deliveries("201", batch=32), self.deliveries("202", batch=32)
        second["reason"] = "source_changed"
        output = self.run_consumer([first, second])
        ready = [w for w in output["windows"] if w["availability"] == "ready"]
        self.assertEqual(len(ready), 4)
        groups = {w["identity"]["group_id"] for w in ready}
        self.assertEqual(groups, {"mitdb_subject_201_202"})
        self.assertEqual(len({w["clock_id"] for w in ready}), 2)
        self.assertEqual(len({w["source_ref"] for w in ready}), 2)
        self.assertEqual(len({w["signal_epoch_id"] for w in ready}), 2)
        self.assertEqual([w["start_tick"] for w in ready], [0, 3600, 0, 3600])
        self.assertEqual(ready[0]["X"], self.fixture.arrays["201"][:3600].tolist())
        self.assertEqual(ready[2]["X"], self.fixture.arrays["202"][:3600].tolist())

    def test_positive_seek_preserves_unproven_prefix_and_does_not_create_ready_window(self):
        segment = self.deliveries(batch=32, seek=3600)
        self.assertEqual(segment["deliveries"][0]["reader_state"]["data_complete_until_tick"], 0)
        segment["reconstruction"] = "unverified"
        output = self.run_consumer([segment])
        self.assertFalse(any(w["availability"] == "ready" for w in output["windows"]))
        # No valid interval can be materialized from the undelivered prefix:
        # the consumer reports an explicit state rather than inventing a window.
        self.assertEqual(output["state"]["availability"], "not_ready")
        self.assertEqual(output["state"]["reason_code"], "invalid_data")
        self.assertIn("reconstruction_not_verified", output["state"]["flags"])
        self.assertEqual(output["state"]["data_complete_until_tick"], 0)

    def test_new_execution_reconstruction_from_original_adapter_is_deterministic(self):
        first, second = self.deliveries(batch=32), self.deliveries(batch=10)
        second["reason"] = "reset"
        output = self.run_consumer([first, second])
        ready = [w for w in output["windows"] if w["availability"] == "ready"]
        self.assertEqual(len(ready), 4)
        self.assertEqual(ready[0]["window_id"], ready[2]["window_id"])
        self.assertEqual(ready[1]["window_id"], ready[3]["window_id"])
        self.assertEqual(ready[0]["X"], ready[2]["X"])
        self.assertEqual(ready[1]["X"], ready[3]["X"])
        self.assertNotEqual(ready[0]["execution_id"], ready[2]["execution_id"])


if __name__ == "__main__":
    unittest.main()
