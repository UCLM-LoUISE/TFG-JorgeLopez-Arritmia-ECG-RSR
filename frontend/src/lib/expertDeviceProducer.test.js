import assert from 'node:assert/strict';
import test from 'node:test';
import { createEcgIngestion } from './ecgIngestion.js';
import { parseEcgCsv } from './ecgCsv.js';
import { V3_DEFAULT_TEMPORAL_REF, V3_TEMPORAL_POLICIES, V3_CONTEXT_PROFILES } from './v3TemporalPolicy.js';
const samples = (n = 6001) => Array.from({ length: n }, (_, i) => ({ value: 450 + i % 41,
  time_ms: i * 5, sample_index: i, source: 'A0', lead: 'unknown', acquisition_sampling_rate_hz: 200,
  device_id: 'ARTIFICIAL', device_session_id: 'fixture-only', firmware_build_id: 'test-fw' }));
const csv = rows => Object.keys(rows[0]).join(',') + '\n' + rows.map(row => Object.values(row).join(',')).join('\n');
const project = w => ({ values: w.samples.values, times: w.samples.time_ticks, indices: w.samples.source_indices,
  start: w.start_tick, end: w.end_tick, left: w.left_context && [w.left_context.time_tick,w.left_context.source_index,w.left_context.value],
  right: w.right_context && [w.right_context.time_tick,w.right_context.source_index,w.right_context.value] });
const message = rows => ({ type: 'ecg_batch', samples: rows });
function run(mode, n = 6001, mutate = x => x, step = 31) {
  const output = [], input = mutate(samples(n));
  const ingress = createEcgIngestion({ sourceType: mode, sourceId: 'TEST', visualCapacity: 5, onExpertWindow: w => output.push(w) });
  if (mode === 'capture_replay') {
    const parsed = parseEcgCsv(csv(input)); ingress.loadReplay(parsed, { sourceId: 'test-csv', artifactHash: 'a'.repeat(64) });
    for (let end = step; end < parsed.samples.length + step; end += step) ingress.deliverReplayThrough(Math.min(end, parsed.samples.length));
  } else for (let i = 0; i < input.length; i += step) ingress.ingestMessage(message(input.slice(i, i + step)));
  return { ingress, output, input };
}
for (const mode of ['live', 'capture_replay']) test(`decision B: ${mode} defaults to no research producer and preserves V3/observation`, () => {
  const output = [], rows = samples(4001);
  const ingress = createEcgIngestion({ sourceType: mode, onWindow: window => output.push(window) });
  if (mode === 'capture_replay') {
    ingress.loadReplay(parseEcgCsv(csv(rows)), { sourceId: 'ARTIFICIAL-default', artifactHash: 'a'.repeat(64) });
    ingress.deliverReplayThrough(rows.length); ingress.finishReplay();
  } else ingress.ingestMessage(message(rows));
  assert.equal(ingress.getExpertSource(), null);
  assert.equal(ingress.getExpertState(), null);
  assert.ok(output.some(window => window.availability === 'ready'));
  assert.equal(ingress.observation.getState().lastSample.value, rows.at(-1).value);
  assert.equal(ingress.observation.getState().lastSample.sample_index, rows.at(-1).sample_index);
});
test('CSV and live use identical RAW values, indices, ms supports and explicit edge guards', () => {
  const live = run('live'), replay = run('capture_replay');
  assert.deepEqual(live.output.map(project), replay.output.map(project));
  assert.equal(live.output.length, 3);
  assert.equal(live.output[0].right_context.time_tick, 10000);
  assert.equal(live.output[0].samples.time_ticks.at(-1), 9995);
  assert.equal(live.output[1].left_context.time_tick, 9995);
  assert.equal(replay.output[0].device_identity.capture_sha256, 'a'.repeat(64));
  assert.equal(live.output[0].device_identity.firmware_build_id, 'test-fw');
});
test('committee 10/10 collection is invariant to V3 temporal profiles and batching', () => {
  const expected = run('live').output.map(project);
  for (const ref of [...V3_TEMPORAL_POLICIES, ...V3_CONTEXT_PROFILES].map(policy => policy.ref)) {
    const output = [], ingress = createEcgIngestion({ onExpertWindow: w => output.push(w) });
    ingress.getConsumer().setTemporalPolicy(ref);
    ingress.ingestMessage(message(samples()));
    assert.deepEqual(output.map(project), expected);
    assert.equal(output[0].temporal_policy_ref, V3_DEFAULT_TEMPORAL_REF);
  }
});
test('changing V3 profile mid-stream does not reset the committee clock or raw buffer', () => {
  const output = [], ingress = createEcgIngestion({ onExpertWindow: w => output.push(w) });
  ingress.ingestMessage(message(samples().slice(0,1000)));
  const before = ingress.getExpertSource();
  const ref = [...V3_TEMPORAL_POLICIES, ...V3_CONTEXT_PROFILES].map(policy => policy.ref).find(ref => ref !== V3_DEFAULT_TEMPORAL_REF);
  ingress.getConsumer().setTemporalPolicy(ref);
  ingress.ingestMessage(message(samples().slice(1000)));
  assert.equal(ingress.getExpertSource().execution_id, before.execution_id);
  assert.equal(output.length,3);
});
test('EOF emits complete supports before rejecting the incomplete tail, with no extrapolated right guard', () => {
  const { ingress, output } = run('capture_replay',4501);
  ingress.finishReplay(); ingress.finishReplay();
  assert.equal(output.length,2); assert.deepEqual(output.map(w => w.end_tick),[10000,20000]);
  assert.equal(ingress.getExpertState().end_of_source,true);
  assert.equal(ingress.getExpertState().last_window.availability,'not_ready');
});
test('index gap remains a failed support; no repair or normal fallback', () => {
  const { output } = run('live',2001, rows => rows.filter(row => row.sample_index !== 800));
  assert.equal(output.length,1); assert.equal(output[0].availability,'not_ready'); assert.equal(output[0].reason_code,'gap');
  assert.equal(output[0].X,null);
});
test('constant RAW is rejected before committee submission', () => {
  const { output } = run('live',2001, rows => rows.map(row => ({...row,value:512})));
  assert.equal(output[0].availability,'not_ready'); assert.equal(output[0].X,null);
});
test('retained messages cannot bootstrap a new committee source', () => {
  const output = [], ingress = createEcgIngestion({ onExpertWindow: w => output.push(w) });
  ingress.ingestMessage({...message(samples()),retained:true});
  assert.equal(output.length,0); assert.equal(ingress.getExpertSource(),null);
});
test('firmware change invalidates descriptor and cannot mix the two supports', () => {
  const output = [], ingress = createEcgIngestion({ onExpertWindow: w => output.push(w) });
  ingress.ingestMessage(message(samples().slice(0,1000)));
  const before=ingress.getExpertSource();
  ingress.ingestMessage(message(samples().slice(1000,3001).map(row => ({...row,firmware_build_id:'different'}))));
  const after=ingress.getExpertSource();
  assert.notEqual(after.execution_id,before.execution_id);
  assert.equal(after.device_identity.firmware_build_id,'different');
  assert.equal(output.length,0);
});
test('rebuild preserves original sample math and creates a distinct execution', () => {
  const {ingress,output}=run('capture_replay',2001); const first=output[0];
  ingress.rebuildReplay(2001);
  assert.deepEqual(project(output[1]),project(first));
  assert.notEqual(output[1].execution_id,first.execution_id);
});
