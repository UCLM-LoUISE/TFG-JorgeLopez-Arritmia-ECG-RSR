// E5-C application admission and output verification. References are never
// projected onto the prediction request; models only receive original ECG.
const { CONTRACT, TEMPORAL_POLICY, canonical, sha256 } = require('./artifactRegistry');
const BINDING = ['execution_id', 'window_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'];
const HASH = /^[a-f0-9]{64}$/;
const SESSION = /^[a-f0-9]{32}$/;
const fail = (code, statusCode = 400) => Object.assign(new Error(code), { code, statusCode });
const requireValue = (condition, code, status = 400) => { if (!condition) throw fail(code, status); };
const text = value => typeof value === 'string' && value.length > 0 && value.length <= 512 && !/[\x00-\x1f\x7f]/.test(value);
const same = (a, b) => canonical(a) === canonical(b);
const near = (a, b) => Number.isFinite(a) && Math.abs(a - b) <= 1e-10;
function normalizeScope(scope, access) {
  const fields = ['source_type','source_ref','signal_epoch_id','clock_id','channel_ref','execution_id','record_id','start_tick','end_tick','ticks_per_second','grid_origin_tick','channel'];
  requireValue(scope && typeof scope === 'object' && !Array.isArray(scope) && Object.keys(scope).every(k => fields.includes(k)), 'expert_scope_invalid');
  requireValue(scope.source_type === 'annotated_reference' && scope.channel?.name === 'MLII' && scope.channel.lead === 'MLII' && scope.channel.unit === 'mV'
    && scope.channel.channel_id === 'MLII' && scope.channel_ref === 'MLII' && scope.ticks_per_second === 360 && scope.grid_origin_tick === 0, 'expert_source_unsupported', 422);
  requireValue(['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id','record_id'].every(k => text(scope[k]))
    && scope.source_ref === `mitbih_original/1.0.0/${scope.record_id}` && scope.signal_epoch_id === `${scope.source_ref}/epoch/0`
    && scope.clock_id === `${scope.source_ref}/clock/source-index`, 'expert_scope_identity');
  requireValue(access?.authorized, 'expert_source_not_authorized', 403);
  const record = access.ctx.catalog.records.find(r => r.record_id === scope.record_id), grant = access.grant.records.find(r => r.record_id === scope.record_id);
  requireValue(record && ['train','validation'].includes(record.split) && grant?.amplitudes && Number.isSafeInteger(scope.channel.index)
    && record.channels.some(c => c.index === scope.channel.index && c.name === 'MLII') && grant.channels.includes(scope.channel.index), 'expert_source_not_authorized', 403);
  requireValue(Number.isSafeInteger(scope.start_tick) && Number.isSafeInteger(scope.end_tick) && scope.start_tick >= grant.start_tick
    && scope.end_tick <= grant.end_tick && scope.end_tick <= record.samples_per_channel && scope.end_tick > scope.start_tick, 'expert_scope_bounds');
  const first = Math.ceil(scope.start_tick / 3600) * 3600, max_windows = Math.floor((scope.end_tick - first) / 3600);
  requireValue(max_windows > 0, 'expert_incomplete_scope', 422);
  return { ...structuredClone(scope), split: record.split, group_id: record.group_id, max_windows, first_start_tick: first };
}
function projectWindow(window, scope) {
  requireValue(window?.contract_version === CONTRACT && BINDING.filter(k => !['start_tick','end_tick'].includes(k)).every(k => text(window[k])), 'expert_window_identity');
  requireValue(['execution_id','source_ref','signal_epoch_id','clock_id','channel_ref'].every(k => window[k] === scope[k])
    && window.identity?.source_type === 'annotated_reference' && window.identity.source_id === scope.source_ref
    && window.identity.record_id === scope.record_id && window.identity.group_id === scope.group_id && window.split === scope.split, 'expert_session_scope', 403);
  requireValue(window.channel?.channel_id === 'MLII' && window.channel.name === 'MLII' && window.channel.lead === 'MLII' && window.channel.unit === 'mV'
    && window.channel.index === scope.channel.index && window.timebase?.clock_id === scope.clock_id && window.timebase.ticks_per_second === 360
    && window.timebase.grid_origin_tick === 0 && window.timebase.uniform_period_ticks === 1 && window.timebase.resolution_ticks === 1
    && window.timebase.timestamp_origin === 'uniform_source_reconstructed', 'expert_source_unsupported', 422);
  requireValue(Number.isSafeInteger(window.start_tick) && Number.isSafeInteger(window.end_tick) && window.start_tick % 3600 === 0
    && window.end_tick - window.start_tick === 3600 && window.start_tick >= scope.start_tick && window.end_tick <= scope.end_tick
    && window.decision_time === window.end_tick && window.temporal_policy_ref === TEMPORAL_POLICY, 'expert_window_support');
  requireValue(window.window_id === `own-library-window:${canonical([scope.source_ref, scope.signal_epoch_id, scope.channel_ref, window.start_tick, window.end_tick])}`, 'expert_window_identity');
  const policy = window.window_policy;
  requireValue(policy && policy.temporal_policy_ref === TEMPORAL_POLICY && policy.clock_id === window.clock_id && policy.signal_epoch_id === window.signal_epoch_id
    && policy.duration_ticks === 3600 && policy.stride_ticks === 3600 && policy.ticks_per_second === 360 && policy.grid_origin_tick === 0
    && policy.first_decision_tick === 3600 && policy.context_before_ticks === 0 && policy.context_after_ticks === 0 && policy.warmup_ticks === 0, 'expert_window_policy');
  const policyKeys = ['window_policy_id','revision','temporal_policy_ref','clock_id','signal_epoch_id','ticks_per_second','duration_ticks','stride_ticks','grid_origin_tick','first_decision_tick','purpose','quality_policy_ref','context_before_ticks','context_after_ticks','warmup_ticks','sha256','ref'];
  requireValue(Object.keys(policy).every(k => policyKeys.includes(k)), 'expert_window_policy');
  const { ref, sha256: digest, ...unsigned } = policy;
  requireValue(HASH.test(digest || '') && sha256(canonical(unsigned)) === digest && ref === window.window_policy_ref
    && ref === `${policy.window_policy_id}/${policy.revision}/sha256:${digest}`, 'expert_window_policy');
  requireValue(window.availability === 'ready' && window.technical_quality?.status === 'pass' && Array.isArray(window.continuity_events) && window.continuity_events.length === 0
    && window.preparation_ref === null && window.representation_ref === null && window.raw_sample_count === 3600 && window.prepared_sample_count === 3600
    && Array.isArray(window.X) && window.X.length === 3600 && Array.isArray(window.samples?.values) && window.samples.values.length === 3600
    && Array.isArray(window.samples.source_indices) && window.samples.source_indices.length === 3600
    && Array.isArray(window.samples.time_ticks) && window.samples.time_ticks.length === 3600, 'expert_incomplete_window', 422);
  for (let i = 0; i < 3600; i++) requireValue(Number.isFinite(window.X[i]) && window.X[i] === window.samples.values[i]
    && window.samples.source_indices[i] === window.start_tick + i && window.samples.time_ticks[i] === window.start_tick + i, 'expert_samples_mismatch', 422);
  const pick = (source, keys) => Object.fromEntries(keys.map(k => [k, source[k]]));
  const keys = [...BINDING, 'contract_version','split','decision_time','window_policy','availability','reason_code',
    'raw_sample_count','prepared_sample_count','X','preparation_ref','representation_ref','continuity_events'];
  // Nested projections also remove unexpected reference/label sidecars.
  return structuredClone({ ...pick(window, keys),
    identity: pick(window.identity, ['source_type','source_id','record_id','group_id']),
    channel: pick(window.channel, ['channel_id','name','lead','unit','index']),
    timebase: pick(window.timebase, ['clock_id','ticks_per_second','grid_origin_tick','uniform_period_ticks','resolution_ticks','timestamp_origin']),
    technical_quality: { status: 'pass', policy_ref: policy.quality_policy_ref },
    samples: pick(window.samples, ['values','source_indices','time_ticks']) });
}
function windowBinding(window) { return Object.fromEntries(BINDING.map(k => [k, window[k]])); }
function validateOutput(output, policy, window, sessionId) {
  requireValue(output && output.session_id === sessionId && output.policy_id === policy.id && output.policy_sha256 === policy.sha256
    && same(output.binding, windowBinding(window)) && ['COMPLETED','UNAVAILABLE'].includes(output.status)
    && Array.isArray(output.experts) && output.experts.length === policy.members.length, 'expert_output_identity', 502);
  let n = 0, afib = 0, missing = 0; const counts = { N: 0, AFIB: 0, unavailable: 0 };
  for (let i = 0; i < policy.members.length; i++) {
    const expected = policy.members[i], actual = output.experts[i];
    requireValue(actual?.id === expected.id && actual.family === expected.family && actual.weight === expected.weight
      && same(actual.checkpoint_sha256s, expected.checkpoint_sha256s) && actual.preparation_ref === expected.preparation_ref
      && actual.preparation_sha256 === expected.preparation_sha256 && ['available','unavailable'].includes(actual.status), 'expert_member_identity', 502);
    if (actual.status !== 'available') {
      requireValue(actual.vote === null && actual.native_score === null && actual.contribution_AFIB === null && actual.contribution_N === null, 'expert_member_unavailable', 502);
      missing++; counts.unavailable++; continue;
    }
    requireValue(Number.isFinite(actual.native_score) && actual.native_score >= 0 && actual.native_score <= 1 && ['N','AFIB'].includes(actual.vote), 'expert_member_score', 502);
    let vote;
    if (expected.id === 'V3') vote = actual.native_score > expected.native_rule.threshold ? 'AFIB' : 'N';
    else {
      requireValue(Array.isArray(actual.native_logits) && actual.native_logits.length === 2 && actual.native_logits.every(Number.isFinite), 'expert_member_score', 502);
      vote = actual.native_logits[1] > actual.native_logits[0] ? 'AFIB' : 'N';
      const max = Math.max(...actual.native_logits), x = Math.exp(actual.native_logits[0] - max), y = Math.exp(actual.native_logits[1] - max);
      requireValue(Math.abs(actual.native_score - y / (x + y)) < 1e-6, 'expert_member_score', 502);
    }
    requireValue(actual.vote === vote && near(actual.contribution_AFIB, vote === 'AFIB' ? actual.weight : 0)
      && near(actual.contribution_N, vote === 'N' ? actual.weight : 0), 'expert_member_vote', 502);
    counts[vote]++; n += actual.contribution_N; afib += actual.contribution_AFIB;
  }
  const result = output.result, predicted = missing || afib === 0.5 ? null : afib > 0.5 ? 'AFIB' : 'N';
  requireValue(result && near(result.afib_mass, afib) && near(result.n_mass, n) && result.predicted_class === predicted
    && result.status === (missing ? 'unavailable' : predicted === null ? 'inconclusive' : 'available')
    && output.opinions?.N === counts.N && output.opinions.AFIB === counts.AFIB && output.opinions.unavailable === counts.unavailable
    && output.disagreement === (counts.N > 0 && counts.AFIB > 0), 'expert_aggregation_invalid', 502);
  requireValue(text(output.execution_receipt?.receipt_ref) && HASH.test(output.execution_receipt.sha256 || '')
    && text(output.execution_receipt.operation_id) && Number.isSafeInteger(output.execution_receipt.checkpoint_forwards)
    && output.execution_receipt.checkpoint_forwards >= 0 && output.execution_receipt.checkpoint_forwards <= 6
    && output.timings && Number.isFinite(output.timings.total_ms) && output.timings.total_ms >= 0, 'expert_execution_receipt', 502);
  return output;
}
module.exports = { BINDING, HASH, SESSION, fail, requireValue, text, same, near, normalizeScope, projectWindow, windowBinding, validateOutput };
