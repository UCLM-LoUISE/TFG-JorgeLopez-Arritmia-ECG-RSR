/** Authorized READ ONLY proof: #125 -> HTTP -> #141. No model is imported.
 * Requires the private, unexpired 100/203 grant and capture-isolated backend.
 * Does not create/renew permissions or persist raw amplitudes. */
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { createHash, randomUUID } from 'node:crypto';
import { createReferenceReplay } from '../src/lib/referenceReplay.js';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const api = process.argv.find(a => a.startsWith('--api='))?.slice(6) || 'http://127.0.0.1:4110';
assert.ok(['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Local backend required');
const json = async (url, options) => { const response = await fetch(api + url, options); assert.equal(response.ok, true); return response.json(); };
const caps = await json('/api/inference/capabilities');
assert.equal(caps.replay_read_review, true); assert.equal(caps.isolated, false);
assert.equal(caps.models.find(m => m.id === 'fcn-wang-seed42').loaded, false);
assert.equal(caps.models.find(m => m.id === 'fcn-wang-seed42').authorized, false);
const catalog = await json('/api/replay/development/catalog');
assert.equal(catalog.authorized, true);
assert.deepEqual(catalog.records.map(r => [r.record_id, r.split, r.start_tick, r.end_tick]), [['100','train',0,7200],['203','validation',0,7200]]);
for (const [record, body] of [
  ['201', { split:'train', start_tick:0, count:7200 }],
  ['203', { split:'test', start_tick:0, count:7200 }],
  ['100', { split:'train', start_tick:0, count:7201 }],
  ['100', { split:'train', start_tick:7200, count:7200 }],
  ['100', { split:'train', start_tick:0, count:7200, path:'../private' }]
]) {
  const denied = await fetch(`${api}/api/replay/development/${record}`, { method:'POST',
    headers:{'content-type':'application/json'}, body:JSON.stringify(body) });
  assert.equal(denied.status,403,'Reject outside scope before the adapter');
}
// Independent direct #125 readings produce only hashes + original metadata.
const python = String.raw`
import hashlib,json,numpy as np,sys
from pathlib import Path
from rhythm import mitbih_replay as replay
from rhythm.web_replay_bridge import validate_development_request
root=Path.cwd()
grant=json.loads((root/'private/issue142/replay_development_authorization.json').read_text())
rows=[]
for rid,split in [('100','train'),('203','validation')]:
 validate_development_request({'mode':'development','record_id':rid,'split':split,'start_tick':0,'count':7201,'authorization':grant})
 adapter=replay.MitBihReplayAdapter(rid,split=split)
 chunks=[adapter.read_chunk(3600),adapter.read_chunk(3600),adapter.read_chunk(1)]
 descriptor=adapter.describe()
 windows=[]
 for chunk in chunks[:2]:
  s=chunk['signal']['samples']
  windows.append({k:hashlib.sha256(np.asarray(s[field],dtype=dtype).tobytes()).hexdigest() for k,field,dtype in [('X','values','<f8'),('ticks','time_ticks','<i8'),('indices','source_indices','<i8')]})
 rows.append({'record_id':rid,'descriptor':descriptor,'windows':windows})
print(json.dumps(rows,allow_nan=False))
`;
const expectedProcess = spawnSync(path.join(root, '.venv-ritmos/bin/python'), ['-B', '-c', python], {
  cwd: root, env: { ...process.env, PYTHONPATH: path.join(root, 'ml/src'), PYTHONDONTWRITEBYTECODE: '1' }, encoding: 'utf8', maxBuffer: 1024 * 1024
});
assert.equal(expectedProcess.status, 0, 'Direct adapter verification failed (private stderr not published)');
const expected = JSON.parse(expectedProcess.stdout);
const hash = (values, integers = false) => {
  const bytes = Buffer.alloc(values.length * 8);
  values.forEach((value, i) => integers ? bytes.writeBigInt64LE(BigInt(value), i * 8) : bytes.writeDoubleLE(value, i * 8));
  return createHash('sha256').update(bytes).digest('hex');
};
const results = [];
for (const row of catalog.records) {
  const payload = await json(`/api/replay/development/${row.record_id}`, { method: 'POST',
    headers: { 'content-type': 'application/json' }, body: JSON.stringify({ split: row.split, start_tick: 0, count: 7200 }) });
  assert.equal(payload.manifest.artificial, false); assert.equal(payload.manifest.record_id, row.record_id);
  assert.equal(payload.descriptor.source_end_tick, 650000);
  assert.equal(payload.fragments.at(-1).reader_state.end_of_source, false);
  assert.equal(payload.fragments.flatMap(f => f.signal.samples.values).length, 7201);
  const direct = expected.find(e => e.record_id === row.record_id);
  assert.deepEqual(payload.descriptor, direct.descriptor);
  const windows = [], bufferRef = { current: [] };
  const replay = createReferenceReplay({ bufferRef, visualCapacity: 9000, onWindow: w => windows.push(w) });
  replay.load(payload); replay.advanceTo(19999);
  assert.equal(windows.length, 1, 'Second interval may not be emitted before causal boundary');
  replay.advanceTo(20000);
  assert.deepEqual(windows.map(w => [w.start_tick,w.end_tick,w.availability]), [[0,3600,'ready'],[3600,7200,'ready']]);
  assert.equal(bufferRef.current.length, 7200); assert.equal(bufferRef.current.at(-1).time_ticks, 7199);
  const checks = windows.map((w, i) => {
    const hashes = { X: hash(w.X), ticks: hash(w.samples.time_ticks,true), indices: hash(w.samples.source_indices,true) };
    assert.deepEqual(hashes, direct.windows[i]); assert.deepEqual(w.X,w.samples.values);
    assert.equal(w.source_ref, payload.descriptor.identity.source_id);
    assert.equal(w.clock_id,payload.descriptor.timebase.clock_id);
    assert.equal(w.signal_epoch_id,payload.descriptor.signal_epoch_id);
    assert.deepEqual(w.channel,payload.descriptor.channel); assert.deepEqual(w.provenance,payload.descriptor.provenance);
    return { support:[w.start_tick,w.end_tick], hashes, availability:w.availability, expected:w.expected,
      reference_status:w.reference_status, clock_id:w.clock_id, signal_epoch_id:w.signal_epoch_id };
  });
  results.push({record_id:row.record_id,split:row.split,visible_samples:7200,auxiliary_samples:1,source_end_tick:650000,
    end_of_source:false,windows:checks,reference:payload.annotations.intervals});
}
const directory = path.join(root,'private/issue142/review'); fs.mkdirSync(directory,{recursive:true,mode:0o700});
const filename=path.join(directory,`read-proof-${randomUUID()}.json`);
fs.writeFileSync(filename,JSON.stringify({observed_at:new Date().toISOString(),result:'PASS',
  scope:'authorized real development reading only',model_forwards:0,normalization_for_drawing:false,
  denied_http_requests:5,comparison:'float64 LE X; int64 LE ticks/indices; exact metadata',results},null,2)+'\n',{flag:'wx',mode:0o600});
console.log(JSON.stringify({result:'PASS',records:['100','203'],windows:4,model_forwards:0,evidence:path.relative(root,filename)}));
