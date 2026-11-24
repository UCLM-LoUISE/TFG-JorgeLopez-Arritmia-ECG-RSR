import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createEcgIngestion } from './ecgIngestion.js';
import { parseEcgCsv } from './ecgCsv.js';
import { createDemoWindows } from './mitbihDemo.js';
import { MITBIH_DEMO_CASES } from './mitbihDemoCases.js';
import { ownLibraryWindow } from './ownModelWindow.js';
import { createInferenceClient, windowBinding } from './inferenceClient.js';
import { OWN_V3_ID, OWN_V3_IDENTITY_FIELDS } from './ownV3Contract.js';
import { eligibleTemporalWindows, temporalPolicyForStride, V3_TEMPORAL_POLICIES, V3_CONTEXT_PROFILES, contextProfile } from './v3TemporalPolicy.js';

// The committed suite uses manufactured amplitudes only. An explicit local
// E4B_EOF_ADC_CSV can reproduce the archived input through these SAME original
// parser/ingestion/client modules. HTTP responses below are doubles, never V3.
const firstTick = 402058, lastTick = 432062, finalStart = 422058;
const csv = process.env.E4B_EOF_ADC_CSV
  ? await readFile(process.env.E4B_EOF_ADC_CSV, 'utf8')
  : 'value,time_ms,source,acquisition_sampling_rate_hz,sample_index\n' +
    Array.from({ length: 6002 }, (_, i) => `${400 + i % 37},${Math.min(firstTick + i * 5, lastTick)},A0,200,${i}`).join('\n');
const parsed = parseEcgCsv(csv);
const flush = async () => { for (let i = 0; i < 80; i++) await Promise.resolve(); };
const model = { id: OWN_V3_ID, version: 'controlled-eof-fixture', kind: 'own_experimental', hash: 'a'.repeat(64),
  ...Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map((key, i) => [key, String(i + 1).repeat(64)])),
  preparation_ref: 'manufactured-eof-preparation', decision_tau: 0.21533401574318606,
  temporal_runtime_revision: 'manufactured-eof-runtime', temporal_runtime_sha256: 'b'.repeat(64),
  temporal_policies: V3_TEMPORAL_POLICIES,
  temporal_policy_sources: Object.fromEntries(['capture_replay', 'annotated_reference', 'live'].map(source =>
    [source, V3_TEMPORAL_POLICIES.map(policy => policy.ref)])),
  authorized: true, loaded: true, available: true,
  members: [42, 43, 44].map((seed, i) => ({ configuration: 'C1', seed, epoch: [6, 5, 13][i], checkpoint_sha256: 'd'.repeat(64) })) };
const identity = Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map(key => [key, model[key]]));
function response(request, selectedModel = model) {
  const profile = contextProfile(selectedModel, request.window.temporal_policy_ref);
  const w = request.window, binding = { ...windowBinding(w), ...(profile || {}) }, scores = [0.75, 0.25];
  const proof = { status: 'COMPLETED', model_id: model.id, model_version: model.version, ...identity,
    campaign_id: 'own-nafib-v3-local-20261030', session_id: request.session_id, request_id: 'e'.repeat(32),
    operation_id: 'f'.repeat(32), tensor_sha256: '0'.repeat(64), binding,
    preparation_ref: profile?.profile_preparation_ref ?? model.preparation_ref, ...(profile || {}), tensor_shape: [1, (profile?.context_seconds ?? 10) * 360, 1], preparation: { raw_preserved: true, tensor_sha256: '0'.repeat(64), preparation_sha256: profile?.profile_preparation_sha256, output_shape: [(profile?.context_seconds ?? 10)*360,1], start_tick: w.start_tick, end_tick: w.end_tick },
    members: model.members.map(member => ({ ...member, tensor_sha256: '0'.repeat(64), logits: scores.map(Math.log), scores })),
    scores, ensemble_score: 0.25, scores_kind: 'complement_and_mean_of_member_AFIB_softmax', predicted_class: 'AFIB',
    decision_certificate: { rule: 'math_fsum_cpu_afib_scores_mean3_strict_gt', member_seeds: [42, 43, 44],
      score: 0.25, tau: model.decision_tau, tie: 'N', predicted_class: 'AFIB' },
    member_forwards: 3, route: 'web', class_order: ['N', 'AFIB'], device: 'cpu', precision: 'float32', batch: 1, threads: 4,
    model_state_unchanged: true, clinical_confidence: false };
  return { request_id: request.request_id, generation: request.generation, model_id: model.id, model_version: model.version,
    model_hash: model.hash, session_id: request.session_id, ...identity, ...(profile || {}), temporal_policy_ref: w.temporal_policy_ref, binding,
    result: { contract_version: w.contract_version, result_id: request.request_id, execution_id: w.execution_id,
      window_ref: w.window_id, source_ref: w.source_ref, signal_epoch_id: w.signal_epoch_id, clock_id: w.clock_id,
      channel_ref: w.channel_ref, interval: { start_tick: w.start_tick, end_tick: w.end_tick, ticks_per_second: w.timebase.ticks_per_second },
      decision_time: w.decision_time, model_ref: `${model.id}/${model.version}/sha256:${model.hash}`,
      status: 'available', reason_code: null, technical_label: null, result_kind: 'model', predicted_class: 'AFIB', scores,
      session_id: request.session_id, ...identity, ...(profile || {}), preparation_ref: profile?.profile_preparation_ref ?? model.preparation_ref,
      temporal_policy_ref: w.temporal_policy_ref, representation_ref: profile?.profile_representation_ref ?? 'own_sequence/derived360Hz/3600/float32',
      clinical_confidence: false, detail_code: 'simulated_transport_eof_regression', execution_evidence: proof } };
}
function harness(stride, { holdStart = false, holdAt = finalStart, input = parsed, legacy = false, sessionPlan = {}, contextSeconds = null } = {}) {
  const ref = (contextSeconds === null ? temporalPolicyForStride(stride) : V3_CONTEXT_PROFILES.find(p => p.context_seconds === contextSeconds && p.stride_seconds === stride)).ref, calls = [], emitted = [], releases = [];
  let releaseStart;
  const contextualModel = contextSeconds === null ? model : { ...model,
    context_profiles: V3_CONTEXT_PROFILES.map(p => ({ ...p,
      adapter_revision: 'own-v3-context-adapter-e4c2/1.0.0', profile_preparation_ref: `manufactured-${p.context_seconds}s`,
      profile_preparation_sha256: '7'.repeat(64), profile_representation_ref: `own_sequence/derived360Hz/${p.context_seconds*360}/float32` })),
    context_profile_sources: Object.fromEntries(['capture_replay','live','annotated_reference'].map(source => [source,V3_CONTEXT_PROFILES.map(p => p.ref)])) };
  const selectedModel = legacy ? Object.fromEntries(Object.entries(model).filter(([key]) =>
    !['temporal_runtime_revision', 'temporal_runtime_sha256', 'temporal_policies', 'temporal_policy_sources'].includes(key))) : contextualModel;
  const client = createInferenceClient({ request: async (path, options) => {
    const body = JSON.parse(options.body); calls.push({ path, body, signal: options.signal });
    if (path.endsWith('/start')) {
      const answer = { model: selectedModel, session: { session_id: '1'.repeat(32), status: 'ACTIVE', scope: { ...body.scope,
        max_windows: legacy ? Math.ceil((body.scope.end_tick - body.scope.start_tick) / body.scope.ticks_per_second / 10)
          : eligibleTemporalWindows(body.scope).count,
        expires_at_unix_ms: Date.now() + 60000, purpose: 'manual_demo' } } };
      if (holdStart) return new Promise(resolve => { releaseStart = () => resolve(answer); });
      return answer;
    }
    if (path.endsWith('/stop')) return { session: { session_id: body.session_id, status: 'STOPPED' } };
    if (body.window.start_tick >= holdAt) return new Promise(resolve => { releases.push(() => resolve(response(body, selectedModel))); });
    return response(body, selectedModel);
  } });
  const ingestion = createEcgIngestion({ sourceType: 'capture_replay', sourceId: 'controlled-eof-csv',
    consumerOptions: { temporalPolicyRef: ref }, onWindow: window => { emitted.push(window); client.submitWindow(window); } });
  ingestion.loadReplay(input, { sourceId: 'controlled-eof-csv', captureId: 'controlled-eof-capture' });
  client.configure(selectedModel);
  client.armV3Session({ end_tick: input.analyticalRows.at(-1).time_ms + 1, source_type: 'capture_replay',
    ...(legacy ? {} : { temporal_policy_ref: ref }), ...sessionPlan });
  return { client, ingestion, calls, emitted, releases, releaseStart: () => releaseStart(),
    async feed() { for (let n = 600; n < input.samples.length + 600; n += 600) {
      ingestion.deliverReplayThrough(Math.min(n, input.samples.length)); await flush();
    } },
    async close() { client.dispose(); releases.forEach(release => release()); await flush(); ingestion.dispose(); } };
}

function manufacturedCsv(endTick, { missingTick = null, invalidTick = null } = {}) {
  const times = Array.from({ length: Math.floor((endTick - firstTick) / 5) + 1 }, (_, i) => firstTick + i * 5);
  if (times.at(-1) !== endTick) times.push(endTick);
  return parseEcgCsv('value,time_ms,source,acquisition_sampling_rate_hz,sample_index\n' + times.map((tick, index) =>
    tick === missingTick ? null : `${tick === invalidTick ? 'invalid' : 400 + index % 37},${tick},A0,200,${index}`)
    .filter(row => row !== null).join('\n'));
}

for (const stride of [10, 5]) {
  for (const variant of ['already completed', 'complete windows queued', 'remote start pending']) {
    test(`ADC ${stride}s EOF drains correctly with ${variant}`, async () => {
      const queued = variant === 'complete windows queued', starting = variant === 'remote start pending';
      const h = harness(stride, { holdAt: queued ? firstTick : Infinity, holdStart: starting });
      const expected = stride === 10 ? 3 : 5;
      try {
        await h.feed();
        const before = h.client.getState(), generation = before.generation;
        if (starting) assert.equal(before.v3Session.status, 'STARTING');
        if (queued) assert.equal(before.pending, expected - 1);
        if (!queued && !starting) assert.equal(before.results.length, expected);
        h.ingestion.finishReplay(); h.client.finishV3Session();
        assert.equal(h.client.getState().generation, generation + (!queued && !starting ? 1 : 0));
        if (starting) { h.releaseStart(); await flush(); }
        if (queued) for (let n = 0; n < expected; n++) { h.releases[n](); await flush(); }
        await flush();
        const after = h.client.getState();
        assert.equal(after.v3Session.status, 'FINISHED'); assert.equal(after.previousResults.length, 0);
        assert.equal(after.results.length, expected); assert.equal(after.results.at(-1).binding.start_tick, finalStart);
        assert.equal(after.eofTail.result.status, 'unavailable'); assert.equal(after.eofTail.result.predicted_class, null);
        assert.equal(h.calls.filter(call => call.path.endsWith('/windows')).length, expected);
      } finally { await h.close(); }
    });
  }
  for (const endTick of [432058, 432062]) {
    test(`ADC ${stride}s original final tick ${endTick} preserves the exact complete-window budget`, async () => {
      const h = harness(stride, { holdAt: Infinity, input: manufacturedCsv(endTick) });
      try {
        await h.feed(); h.ingestion.finishReplay(); h.client.finishV3Session(); await flush();
        const expected = stride === 10 ? 3 : 5;
        assert.equal(h.client.getState().results.length, expected);
        assert.equal(h.calls.find(call => call.path.endsWith('/start')).body.scope.end_tick, endTick + 1);
        assert.equal(h.calls.filter(call => call.path.endsWith('/windows')).length, expected);
        assert.equal(h.client.getState().v3Session.status, 'FINISHED');
      } finally { await h.close(); }
    });
  }
  test(`ADC ${stride}s too-short file ends without opening or reserving a remote operation`, async () => {
    const h = harness(stride, { input: manufacturedCsv(firstTick + 495) });
    try {
      await h.feed(); h.ingestion.finishReplay(); h.client.finishV3Session(); await flush();
      assert.equal(h.calls.length, 0); assert.equal(h.client.getState().results.length, 0);
      assert.equal(h.client.getState().eofTail.result.reason_code, 'insufficient_data');
      assert.equal(h.client.getState().v3Session.status, 'FINISHED');
    } finally { await h.close(); }
  });
  for (const [quality, mutation] of [['gap', { missingTick: 433103 }], ['invalid_data', { invalidTick: 433103 }]]) {
    test(`ADC ${stride}s unclassifiable EOF ${quality} preserves earlier accepted and pending complete outputs`, async () => {
      const h = harness(stride, { input: manufacturedCsv(434062, mutation) });
      try {
        await h.feed(); const before = h.client.getState();
        const tail = h.ingestion.finishReplay().windows.at(-1);
        assert.equal(tail.reason_code, quality); assert.equal(tail.X, null);
        assert.equal(h.client.getState().generation, before.generation);
        h.client.finishV3Session(); h.releases[0](); await flush();
        assert.equal(h.client.getState().results.length, stride === 10 ? 3 : 5);
        assert.equal(h.client.getState().eofTail.result.reason_code, quality);
        assert.equal(h.client.getState().results.at(-1).binding.start_tick, finalStart);
        assert.equal(h.calls.filter(call => call.path.endsWith('/windows')).length, stride === 10 ? 3 : 5);
      } finally { await h.close(); }
    });
  }
}

for (const [name, action] of [
  ['explicit STOP', h => h.client.stopV3Session()],
  ['seek', h => h.client.reset('seek')],
  ['source change', h => h.client.reset('source_changed')],
  ['clock change', h => h.client.reset('clock_changed')],
  ['policy change', h => h.client.reset('temporal_policy_changed')],
  ['unmount', h => h.client.dispose()]
]) {
  test(`EOF does not weaken ${name}: held late reply cannot reenter a current or later session`, async () => {
    const h = harness(5);
    try {
      await h.feed(); h.ingestion.finishReplay(); h.client.finishV3Session();
      action(h); const before = h.client.getState(); h.releases[0](); await flush();
      const after = h.client.getState();
      assert.deepEqual(after.results, before.results); assert.deepEqual(after.previousResults, before.previousResults);
      assert.equal(after.results.some(row => row.binding.start_tick === finalStart), false);
      assert.equal(after.inFlight, 0); assert.equal(after.pending, 0);
    } finally { await h.close(); }
  });
}

for (const [name, mutate] of [
  ['no EOF marker', tail => delete tail.source_end],
  ['source', tail => tail.source_ref = 'another-source'],
  ['source type', tail => tail.identity.source_type = 'live'],
  ['epoch', tail => tail.signal_epoch_id = 'another-epoch'],
  ['clock', tail => tail.clock_id = 'another-clock'],
  ['channel', tail => tail.channel_ref = 'another-channel'],
  ['execution', tail => tail.execution_id = 'another-execution'],
  ['policy', tail => tail.temporal_policy_ref = temporalPolicyForStride(10).ref],
  ['grid', tail => tail.timebase.grid_origin_tick++],
  ['frontier beyond scope', tail => tail.source_end.data_complete_until_tick += 2],
  ['incoherent last sample', tail => tail.source_end.last_sample_tick--],
  ['policy clock', tail => tail.window_policy.clock_id = 'another-clock'],
  ['ready input disguised as EOF', tail => { tail.availability = 'ready'; tail.X = [1, 2]; }]
]) {
  test(`an out-of-scope tail with ${name} still invalidates instead of bypassing the scope guard`, async () => {
    const h = harness(5);
    try {
      await h.feed();
      // Obtain the real producer's EOF envelope without delivering it to this
      // client, then submit a deliberately incoherent copy.
      const isolated = createEcgIngestion({ consumerOptions: { temporalPolicyRef: temporalPolicyForStride(5).ref } });
      isolated.loadReplay(parsed, { sourceId: 'controlled-eof-csv', captureId: 'controlled-eof-capture' });
      isolated.deliverReplayThrough(parsed.samples.length);
      const tail = isolated.finishReplay().windows.at(-1); isolated.dispose(); mutate(tail);
      const generation = h.client.getState().generation;
      assert.equal(h.client.submitWindow(tail), false); assert.equal(h.client.getState().generation, generation + 1);
      h.releases[0](); await flush();
      assert.equal(h.client.getState().results.length, 0); assert.equal(h.client.getState().eofTail, null);
      assert.equal(h.calls.filter(call => call.path.endsWith('/windows')).length, 5);
    } finally { await h.close(); }
  });
}

for (const field of ['expires_at_unix_ms', 'max_windows']) {
  test(`an EOF tail cannot bypass the confirmed session ${field}`, async () => {
    const h = harness(5);
    try {
      await h.feed(); const state = h.client.getState(), generation = state.generation;
      state.v3Session.session.scope[field] = field === 'max_windows' ? 999 : Date.now() - 1;
      h.ingestion.finishReplay(); assert.equal(h.client.getState().generation, generation + 1);
      h.releases[0](); await flush(); assert.equal(h.client.getState().results.length, 0);
    } finally { await h.close(); }
  });
}

test('historical V3 service retains the original 10/10 EOF drain without requiring new capabilities', async () => {
  const h = harness(10, { legacy: true });
  try {
    await h.feed(); h.ingestion.finishReplay(); h.client.finishV3Session(); h.releases[0](); await flush();
    assert.equal(h.client.getState().results.length, 3); assert.equal(h.client.getState().v3Session.status, 'FINISHED');
    assert.equal(h.calls.find(call => call.path.endsWith('/start')).body.scope.temporal_policy_ref, undefined);
  } finally { await h.close(); }
});

for (const preset of MITBIH_DEMO_CASES) for (const stride of [10, 5]) {
  test(`canonical E2 ${preset.id}/${preset.record_id} ${stride}s preserves its last complete original-clock result`, async () => {
    const ref = temporalPolicyForStride(stride).ref, final = preset.end_tick - 3600;
    const h = harness(stride, { holdAt: final, sessionPlan: { source_type: 'annotated_reference', end_tick: preset.end_tick } });
    const sourceId = `manufactured-e2/${preset.record_id}`;
    const signal = { identity: { source_type: 'annotated_reference', source_id: sourceId, record_id: preset.record_id },
      signal_epoch_id: 'manufactured-e2-epoch', channel: { channel_id: 'MLII', name: 'MLII', lead: 'MLII', unit: 'mV', index: 0 },
      timebase: { clock_id: sourceId + '/clock', ticks_per_second: 360, grid_origin_tick: 0,
        uniform_period_ticks: 1, timestamp_origin: 'uniform_source_reconstructed' },
      raw_ref: 'manufactured-no-signal-read', provenance: {} };
    const producer = createDemoWindows((row, original) => h.client.submitWindow(ownLibraryWindow(row, original, null)),
      stride === 10 ? {} : { temporalPolicyRef: ref });
    try {
      producer.reset(preset.start_tick);
      for (let start = preset.start_tick; start < preset.end_tick; start += 900) {
        const end = Math.min(start + 900, preset.end_tick), ticks = Array.from({ length: end - start }, (_, i) => start + i);
        const page = { ...signal, samples: { time_ticks: ticks, source_indices: ticks, values: ticks.map(tick => tick % 37 / 37) } };
        producer.feed(page, start, end, () => ({ label: 'unknown', eligible: false })); await flush();
      }
      assert.equal(h.client.getState().inFlight, 1); h.client.finishV3Session(); h.releases[0](); await flush();
      const expected = (preset.end_tick - preset.start_tick - 3600) / (stride * 360) + 1;
      assert.equal(h.client.getState().results.length, expected);
      assert.equal(h.client.getState().results.at(-1).binding.end_tick, preset.end_tick);
      assert.equal(h.client.getState().v3Session.status, 'FINISHED');
      assert.equal(h.calls.find(call => call.path.endsWith('/start')).body.scope.start_tick, preset.start_tick);
      assert.equal(h.calls.filter(call => call.path.endsWith('/windows')).length, expected);
    } finally { await h.close(); }
  });
}

for (const stride of [10, 5]) {
  test(`ADC ${stride}s EOF preserves the held final complete reply and accepted history; tail never posts`, async () => {
    const h = harness(stride), expected = stride === 10 ? 3 : 5;
    try {
      assert.equal(parsed.analyticalRows[0].time_ms, firstTick);
      assert.equal(parsed.analyticalRows.at(-1).time_ms, lastTick);
      if (process.env.E4B_EOF_ADC_CSV) assert.equal(parsed.samples.length, 5544);
      await h.feed();
      const before = h.client.getState(), generation = before.generation;
      assert.equal(before.results.length, expected - 1); assert.equal(before.inFlight, 1);
      assert.equal(before.v3Session.session.scope.end_tick, 432063);
      const tail = h.ingestion.finishReplay().windows.at(-1);
      assert.deepEqual([tail.start_tick, tail.end_tick], stride === 10 ? [432058, 442058] : [427058, 437058]);
      assert.equal(tail.decision_time, null); assert.equal(tail.reason_code, 'insufficient_data');
      assert.equal(h.client.getState().generation, generation, 'EOF must not reset the active generation');
      assert.equal(h.client.getState().results.length, expected - 1);
      assert.equal(h.client.getState().previousResults.length, 0);
      assert.equal(h.calls.findLast(call => call.path.endsWith('/windows')).signal.aborted, false);
      h.client.finishV3Session(); h.releases[0](); await flush();
      const after = h.client.getState();
      assert.equal(after.results.length, expected); assert.equal(after.previousResults.length, 0);
      assert.equal(after.results.at(-1).binding.start_tick, finalStart);
      assert.equal(after.results.at(-1).result.status, 'available');
      assert.equal(after.v3Session.status, 'FINISHED'); assert.equal(after.pending, 0);
      assert.equal(h.calls.filter(call => call.path.endsWith('/windows')).length, expected);
      assert.equal(h.calls.filter(call => call.path.endsWith('/stop')).length, 1);
      h.releases[0](); await flush(); assert.equal(h.client.getState().results.length, expected);
    } finally { await h.close(); }
  });
}

// E4-C2: same production parser, ingestion and client, explicitly simulated HTTP.
for (const [seconds, stride, expected] of [[10,10,3],[10,5,5],[7,5,5],[5,5,6]]) {
  test(`E4-C2 ${seconds}/${stride} drains a held penultimate response and queued final support at ADC EOF`, async () => {
    const h = harness(stride, { contextSeconds: seconds, holdAt: firstTick + (stride===10?10000:25000-seconds*1000) });
    try {
      await h.feed(); h.ingestion.finishReplay(); h.client.finishV3Session();
      assert.equal(h.client.getState().inFlight, 1);
      assert.equal(h.client.getState().pending, 1);
      for (let i=0;i<2;i++) { assert.ok(h.releases[i]); h.releases[i](); await flush(); }
      const state=h.client.getState();
      assert.equal(state.results.length,expected);assert.equal(state.v3Session.status,'FINISHED');
      assert.equal(state.inFlight,0);assert.equal(state.pending,0);
      assert.equal(state.results.at(-1).binding.end_tick,firstTick+30000);
      assert.ok(state.results.every(r=>r.window.end_tick-r.window.start_tick===seconds*1000));
      assert.equal(h.calls.filter(c=>c.path.endsWith('/windows')).length,expected);
      assert.equal(h.calls.filter(c=>c.path.endsWith('/stop')).length,1);
    } finally { await h.close(); }
  });
  test(`E4-C2 ${seconds}/${stride} STOP during EOF drain cancels queued support and rejects late reply`, async () => {
    const h=harness(stride,{contextSeconds:seconds,holdAt:firstTick+(stride===10?10000:25000-seconds*1000)});
    try {
      await h.feed();h.ingestion.finishReplay();h.client.finishV3Session();
      const accepted=h.client.getState().results.length;
      h.client.stopV3Session('author_stop');h.releases[0]();await flush();
      assert.equal(h.client.getState().results.length,accepted);
      assert.equal(h.client.getState().pending,0);assert.equal(h.client.getState().v3Session.status,'STOPPED');
      assert.equal(h.calls.filter(c=>c.path.endsWith('/windows')).length,expected-1);
    } finally {await h.close();}
  });
}
for (const seconds of [5,7]) for (const ending of ['insufficient','exact','tail']) {
  test(`E4-C2 ${seconds}/5 ${ending} EOF never invents support or class N`, async () => {
    const endOffset=ending==='insufficient'?4000:seconds===5?5000:10000;
    const input=manufacturedCsv(firstTick+endOffset+(ending==='tail'?2000:0));
    const h=harness(5,{contextSeconds:seconds,input,holdAt:Infinity});
    try{
      await h.feed();h.ingestion.finishReplay();h.client.finishV3Session();await flush();
      const windows = h.calls.filter(call => call.path.endsWith('/windows'));
      const state = h.client.getState();
      const expectedCount = ending === 'insufficient' ? 0 : 1;
      assert.equal(windows.length, expectedCount);
      assert.equal(state.results.length, expectedCount);
      assert.equal(state.pending, 0);
      assert.equal(state.inFlight, 0);
      if (expectedCount === 1) {
        const end = firstTick + endOffset;
        const start = end - seconds * 1000;
        const request = windows[0].body;
        const { result } = state.results[0];
        assert.equal(request.window.start_tick, start);
        assert.equal(request.window.end_tick, end);
        assert.equal(result.result_id, request.request_id);
        assert.deepEqual(result.interval, { start_tick: start, end_tick: end, ticks_per_second: 1000 });
        assert.equal(result.status, 'available');
        assert.equal(result.predicted_class, 'AFIB');
        assert.deepEqual(result.scores, [0.75, 0.25]);
      }
    }finally{await h.close();}
  });
}
