import test from 'node:test';
import assert from 'node:assert/strict';
import { createInferenceClient, validateInferenceResponse, windowBinding } from './inferenceClient.js';
import { OWN_V3_ID, OWN_V3_IDENTITY_FIELDS, v3SessionScope, windowMatchesV3Session } from './ownV3Contract.js';

// Manufactured values only. These fixtures do not load weights or real signals.
const model = { id: OWN_V3_ID, version: '20261030-v3-local', kind: 'own_experimental', hash: 'a'.repeat(64),
  ensemble_sha256: 'a'.repeat(64), manifest_sha256: 'b'.repeat(64), preparation_sha256: 'c'.repeat(64),
  preparation_ref: 'fabricated-preparation-v3', decision_policy_id: 'fabricated-policy-v3',
  decision_policy_sha256: 'd'.repeat(64), decision_tau: 0.21533401574318606,
  service_revision: 'own-nafib-service/3.0.0', authorized: true, loaded: true, available: true,
  members: [42, 43, 44].map((seed, i) => ({ configuration: 'C1', seed, epoch: [6, 5, 13][i], checkpoint_sha256: String(i + 1).repeat(64) })) };
const identity = Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map(k => [k, model[k]]));
const makeWindow = (index = 0, source = 'manufactured-mitbih-source') => ({
  contract_version: 'ecg_signal_inference/1.0.0', execution_id: 'manufactured-execution', window_id: `window-${source}-${index}`,
  source_ref: source, signal_epoch_id: 'epoch0', clock_id: 'source-index', channel_ref: 'MLII',
  identity: { source_type: 'annotated_reference', record_id: '212' },
  timebase: { ticks_per_second: 360 }, channel: { name: 'MLII', lead: 'MLII', unit: 'mV' },
  start_tick: index * 3600, end_tick: (index + 1) * 3600, decision_time: (index + 1) * 3600,
  window_policy_ref: 'manufactured-window-policy', temporal_policy_ref: 'manufactured-temporal-policy',
  availability: 'ready', reason_code: null, X: Array(3600).fill(0.25),
  annotations: { no_predictor_access: true }, expected: { no_predictor_access: true } });
const flush = async () => { for (let i = 0; i < 30; i++) await Promise.resolve(); };
const sessionFor = (scope, ordinal = 1) => ({ session_id: String(ordinal).padStart(32, '0'), status: 'ACTIVE',
  scope: { ...scope, max_windows: Math.ceil((scope.end_tick - scope.start_tick) / scope.ticks_per_second / 10),
    expires_at_unix_ms: Date.now() + 86400000, purpose: 'manual_demo' }, member_forwards: 0 });
function output(request) {
  const w = request.window, scores = [0.7, 0.3], binding = windowBinding(w);
  const proof = { status: 'COMPLETED', model_id: model.id, model_version: model.version, ...identity,
    campaign_id: 'own-nafib-v3-local-20261030', session_id: request.session_id, request_id: 'e'.repeat(32),
    operation_id: 'f'.repeat(32), tensor_sha256: '0'.repeat(64), binding,
    preparation_ref: model.preparation_ref, preparation: { raw_preserved: true, tensor_sha256: '0'.repeat(64) },
    members: model.members.map(member => ({ ...member, tensor_sha256: '0'.repeat(64),
      logits: [Math.log(0.7), Math.log(0.3)], scores })),
    scores, ensemble_score: 0.3, scores_kind: 'complement_and_mean_of_member_AFIB_softmax', predicted_class: 'AFIB',
    decision_certificate: { rule: 'math_fsum_cpu_afib_scores_mean3_strict_gt', member_seeds: [42, 43, 44],
      score: 0.3, tau: model.decision_tau, tie: 'N', predicted_class: 'AFIB' },
    member_forwards: 3, route: 'web', class_order: ['N', 'AFIB'], device: 'cpu', precision: 'float32', batch: 1, threads: 4,
    model_state_unchanged: true, clinical_confidence: false };
  return { request_id: request.request_id, generation: request.generation, model_id: model.id, model_version: model.version,
    model_hash: model.hash, session_id: request.session_id, ...identity, binding,
    result: { contract_version: w.contract_version, result_id: `result-${request.session_id}-${w.window_id}`,
      execution_id: w.execution_id, window_ref: w.window_id, source_ref: w.source_ref, signal_epoch_id: w.signal_epoch_id,
      clock_id: w.clock_id, channel_ref: w.channel_ref, interval: { start_tick: w.start_tick, end_tick: w.end_tick, ticks_per_second: 360 },
      decision_time: w.decision_time, model_ref: `${model.id}/${model.version}/sha256:${model.hash}`,
      status: 'available', reason_code: null, technical_label: null, result_kind: 'model', predicted_class: 'AFIB', scores,
      session_id: request.session_id, ...identity, preparation_ref: model.preparation_ref,
      representation_ref: 'own_sequence/derived360Hz/3600/float32', clinical_confidence: false,
      detail_code: 'own_v3_experimental_inference', execution_evidence: proof } };
}
function transport() {
  const calls = []; let sessions = 0;
  return { calls, request: async (path, options) => {
    const body = JSON.parse(options.body); calls.push({ path, body });
    if (path.endsWith('/session/start')) return { model, session: sessionFor(body.scope, ++sessions) };
    if (path.endsWith('/session/stop')) return { session: { session_id: body.session_id, status: 'STOPPED' } };
    return output(body);
  } };
}

test('v3 loaded capabilities never infer until explicit arm; start binds first complete window, strips labels and preserves Python class', async () => {
  const t = transport(), client = createInferenceClient({ request: t.request }); client.configure(model);
  assert.equal(client.submitWindow(makeWindow()), false); await flush(); assert.equal(t.calls.length, 0);
  assert.equal(client.armV3Session({ end_tick: 10800 }), true); assert.equal(t.calls.length, 0);
  client.submitWindow(makeWindow()); await flush();
  assert.deepEqual(t.calls.map(c => c.path), ['/api/inference/session/start', '/api/inference/windows']);
  const sent = t.calls[1].body; assert.equal(sent.window.annotations, undefined); assert.equal(sent.window.expected, undefined);
  assert.equal(sent.session_id, t.calls[0] && client.getState().v3Session.session.session_id);
  assert.equal(client.getState().results[0].result.predicted_class, 'AFIB');
  assert.equal(client.getState().results[0].result.scores[0], 0.7); client.dispose(); await flush();
});

test('v3 proof rejects missing, reordered, nonfinite and mismatched members, partial mean, aggregate logits and certificate changes', () => {
  const request = { request_id: 'web-artificial', generation: 1, model_id: model.id, session_id: '1'.repeat(32), ...identity, window: makeWindow() };
  const good = output(request); assert.equal(validateInferenceResponse(good, request, model), true);
  const mutations = [r => r.result.execution_evidence.members.pop(), r => r.result.execution_evidence.members.reverse(),
    r => r.result.execution_evidence.members[0].scores[1] = NaN, r => r.result.execution_evidence.members[0].scores[1] = 2,
    r => r.result.execution_evidence.members[0].checkpoint_sha256 = '9'.repeat(64),
    r => r.result.execution_evidence.members[0].tensor_sha256 = '9'.repeat(64),
    r => r.result.execution_evidence.logits = [1, 0], r => r.result.execution_evidence.ensemble_score = 0.4,
    r => r.result.execution_evidence.decision_certificate.tie = 'AFIB', r => r.result.execution_evidence.decision_certificate.tau = 0.5,
    r => r.result.execution_evidence.session_id = '2'.repeat(32), r => r.result.manifest_sha256 = '9'.repeat(64),
    r => r.session_id = '2'.repeat(32), r => r.result.execution_evidence.binding.clock_id = 'other-clock'];
  for (const mutate of mutations) { const bad = structuredClone(good); mutate(bad); assert.equal(validateInferenceResponse(bad, request, model), false); }
});

test('v3 STOP during session start closes its late session and never sends a forward', async () => {
  let complete; const calls = [];
  const client = createInferenceClient({ request: async (path, options) => {
    const body = JSON.parse(options.body); calls.push({ path, body });
    if (path.endsWith('/session/start')) return new Promise(resolve => { complete = () => resolve({ model, session: sessionFor(body.scope) }); });
    return {};
  } });
  client.configure(model); client.armV3Session({ end_tick: 10800 }); client.submitWindow(makeWindow()); await flush();
  client.stopV3Session(); complete(); await flush();
  assert.equal(calls.filter(c => c.path.endsWith('/windows')).length, 0);
  assert.equal(calls.filter(c => c.path.endsWith('/session/stop')).length, 1);
  assert.equal(client.getState().v3Session.status, 'STOPPED'); client.dispose(); await flush();
});

test('v3 late forward after source change is discarded; new explicit session has a fresh identity and old history is retained', async () => {
  const t = transport(); let complete, hold = false;
  const client = createInferenceClient({ request: async (path, options) => {
    if (hold && path.endsWith('/windows')) return new Promise(resolve => { complete = () => resolve(output(JSON.parse(options.body))); });
    return t.request(path, options);
  } });
  client.configure(model); client.armV3Session({ end_tick: 10800 }); client.submitWindow(makeWindow()); await flush();
  const firstId = client.getState().results[0].session_id;
  hold = true; client.submitWindow(makeWindow(1)); await flush();
  assert.equal(client.submitWindow(makeWindow(2, 'changed-source')), false); complete(); await flush();
  assert.equal(client.getState().results.length, 0); assert.equal(client.getState().previousResults.length, 1);
  hold = false; client.armV3Session({ end_tick: 10800 }); client.submitWindow(makeWindow(0, 'another-source')); await flush();
  assert.notEqual(client.getState().results[0].session_id, firstId);
  assert.equal(client.getState().previousResults[0].session_id, firstId); client.dispose(); await flush();
});

test('v3 failed or unavailable member stops session without fallback/retry; source boundary and live limit are explicit', async () => {
  const t = transport();
  const client = createInferenceClient({ request: async (path, options) => {
    if (!path.endsWith('/windows')) return t.request(path, options);
    const response = output(JSON.parse(options.body));
    Object.assign(response.result, { status: 'unavailable', reason_code: 'inference_error', detail_code: 'member_failed',
      predicted_class: null, scores: null, execution_evidence: null }); return response;
  } });
  client.configure(model); client.armV3Session({ end_tick: 10800 }); client.submitWindow(makeWindow()); await flush();
  assert.equal(client.getState().v3Session.status, 'ERROR'); assert.equal(client.getState().results[0].result.predicted_class, null);
  assert.equal(client.submitWindow(makeWindow(1)), false); client.dispose(); await flush();
  const live = { ...makeWindow(), identity: { source_type: 'live' } }, scope = v3SessionScope(live, { duration_seconds: 1800 });
  assert.equal(scope.end_tick - scope.start_tick, 1800 * 360);
  assert.equal(windowMatchesV3Session(live, sessionFor(scope)), true);
  assert.equal(windowMatchesV3Session({ ...live, clock_id: 'other' }, sessionFor(scope)), false);
  assert.throws(() => v3SessionScope(live, { end_tick: 100 }));
});

test('v3 queue remains bounded while explicit session start is pending and STOP discards queued work', async () => {
  let complete; const calls = [];
  const client = createInferenceClient({ queueLimit: 2, request: async (path, options) => {
    const body = JSON.parse(options.body); calls.push(path);
    if (path.endsWith('/session/start')) return new Promise(resolve => { complete = () => resolve({ model, session: sessionFor(body.scope) }); });
    return {};
  } });
  client.configure(model); client.armV3Session({ end_tick: 36000 });
  client.submitWindow(makeWindow()); await flush();
  for (let i = 1; i < 5; i++) client.submitWindow(makeWindow(i));
  assert.equal(client.getState().pending, 2); assert.equal(client.getState().dropped, 2);
  client.stopV3Session(); complete(); await flush();
  assert.equal(client.getState().pending, 0); assert.equal(calls.filter(path => path.endsWith('/windows')).length, 0);
  client.dispose(); await flush();
});
