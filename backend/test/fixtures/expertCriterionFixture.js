// Artificial amplitudes, weights and receipts. This fixture never loads a model.
const { CONTRACT, TEMPORAL_POLICY, canonical, sha256 } = require('../../src/research/artifactRegistry');
const { windowBinding } = require('../../src/research/expertCriterionContract');
const source = 'mitbih_original/1.0.0/100';
function scope(overrides = {}) { return { source_type: 'annotated_reference', source_ref: source, signal_epoch_id: `${source}/epoch/0`,
  clock_id: `${source}/clock/source-index`, channel_ref: 'MLII', execution_id: 'expert-library-1', record_id: '100',
  start_tick: 0, end_tick: 14400, ticks_per_second: 360, grid_origin_tick: 0,
  channel: { channel_id: 'MLII', name: 'MLII', lead: 'MLII', unit: 'mV', index: 0 }, ...overrides }; }
function access() { return { authorized: true, ctx: { catalog: { records: [{ record_id: '100', group_id: 'mitdb_subject_100',
  split: 'train', channels: [{ index: 0, name: 'MLII' }], samples_per_channel: 14400 }] } },
  grant: { records: [{ record_id: '100', amplitudes: true, channels: [0], start_tick: 0, end_tick: 14400 }] } }; }
function windowAt(start = 0, base = scope()) {
  const policy = { window_policy_id: `own-library/${base.source_ref}/MLII`, revision: '1.0.0', temporal_policy_ref: TEMPORAL_POLICY,
    clock_id: base.clock_id, signal_epoch_id: base.signal_epoch_id, ticks_per_second: 360, duration_ticks: 3600, stride_ticks: 3600,
    grid_origin_tick: 0, first_decision_tick: 3600, purpose: 'application', quality_policy_ref: 'own_library_native_support/1.0.0',
    context_before_ticks: 0, context_after_ticks: 0, warmup_ticks: 0 };
  policy.sha256 = sha256(canonical(policy)); policy.ref = `${policy.window_policy_id}/${policy.revision}/sha256:${policy.sha256}`;
  const X = Array.from({ length: 3600 }, (_, i) => (i % 30 - 15) / 100);
  return { contract_version: CONTRACT, window_id: `own-library-window:${canonical([base.source_ref, base.signal_epoch_id, 'MLII', start, start + 3600])}`,
    execution_id: base.execution_id, source_ref: base.source_ref,
    identity: { source_type: 'annotated_reference', source_id: base.source_ref, record_id: '100', group_id: 'mitdb_subject_100' }, split: 'train',
    signal_epoch_id: base.signal_epoch_id, clock_id: base.clock_id, channel_ref: 'MLII', channel: structuredClone(base.channel),
    timebase: { clock_id: base.clock_id, ticks_per_second: 360, grid_origin_tick: 0, uniform_period_ticks: 1, resolution_ticks: 1, timestamp_origin: 'uniform_source_reconstructed' },
    start_tick: start, end_tick: start + 3600, decision_time: start + 3600, window_policy_ref: policy.ref, window_policy: policy,
    temporal_policy_ref: TEMPORAL_POLICY, availability: 'ready', reason_code: null, technical_quality: { status: 'pass' }, raw_sample_count: 3600,
    prepared_sample_count: 3600, X, samples: { values: [...X], source_indices: X.map((_, i) => start + i), time_ticks: X.map((_, i) => start + i) },
    preparation_ref: null, representation_ref: null, continuity_events: [], annotations: { reference: 'AFIB' } };
}
function policy(weights = [0.34, 0.28, 0.14, 0.24]) {
  return { id: 'artificial-policy', sha256: 'a'.repeat(64), rule: 'Artificial vote > 0.5', weight_basis: 'artificial',
    members: ['V3', 'C2_42', 'FCN_42', 'TCN'].map((id, i) => ({ id, family: ['V3','C2','FCN','TCN'][i], label: id, weight: weights[i],
      checkpoint_sha256s: [sha256(id)], preparation_ref: 'artificial', preparation_sha256: sha256('artificial'), native_rule: { threshold: 0.21533401574318606 } })) };
}
function output(window, session_id, p = policy(), votes = ['N','N','N','N']) {
  const experts = p.members.map((m, i) => { const vote = votes[i], score = vote === 'AFIB' ? 0.8 : vote === 'N' ? 0.1 : null;
    return { ...structuredClone(m), native_score: score, native_logits: score === null ? null : [Math.log(1 - score), Math.log(score)],
      vote, status: vote === null ? 'unavailable' : 'available', contribution_AFIB: vote === null ? null : vote === 'AFIB' ? m.weight : 0,
      contribution_N: vote === null ? null : vote === 'N' ? m.weight : 0 }; });
  const afib = experts.reduce((n, e) => n + (e.contribution_AFIB || 0), 0), n = experts.reduce((n, e) => n + (e.contribution_N || 0), 0);
  const opinions = { N: votes.filter(x => x === 'N').length, AFIB: votes.filter(x => x === 'AFIB').length, unavailable: votes.filter(x => x === null).length };
  const decision = opinions.unavailable || afib === 0.5 ? null : afib > 0.5 ? 'AFIB' : 'N';
  return { status: opinions.unavailable ? 'UNAVAILABLE' : 'COMPLETED', session_id, policy_id: p.id, policy_sha256: p.sha256, binding: windowBinding(window), experts,
    result: { status: opinions.unavailable ? 'unavailable' : decision === null ? 'inconclusive' : 'available', predicted_class: decision, afib_mass: afib, n_mass: n },
    opinions, disagreement: opinions.N > 0 && opinions.AFIB > 0, execution_receipt: { receipt_ref: 'private/artificial/receipt.json', sha256: 'b'.repeat(64), operation_id: 'artificial-1', checkpoint_forwards: 6 },
    timings: { total_ms: 2 } };
}
function fakeExecutor({ p = policy(), run } = {}) {
  let loaded = false; const calls = [], loads = [];
  return { calls, loads, capabilities: () => ({ available: true, loaded, state: loaded ? 'READY' : 'NOT_PREPARED', policy: structuredClone(p) }),
    load: async () => { if (!loaded) loads.push('zero forwards'); loaded = true; },
    execute: async (window, opts) => { calls.push({ window, opts }); return run ? run(window, opts, p) : output(window, opts.session_id, p); },
    close: () => { loaded = false; } };
}
function journal() { const events = [], stopped = []; return { events, stopped, create: (id, x) => events.push(['create', id, x]),
  append: (id, x) => events.push([x.type, id, x]), stop: id => stopped.push(id), stopPath: id => `/tmp/artificial/${id}/STOP` }; }
module.exports = { scope, access, windowAt, policy, output, fakeExecutor, journal };
