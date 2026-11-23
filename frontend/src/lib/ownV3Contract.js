import { temporalPolicy, eligibleTemporalWindows, contextProfile, CONTEXT_BINDING_FIELDS, V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';
import { rhythmModelName } from './rhythmModelNames.js';
export const OWN_V3_ID = 'own-nafib-c1-mean3-v3';
export const OWN_V3_LABEL = rhythmModelName(OWN_V3_ID);
export const OWN_V3_IDENTITY_FIELDS = ['decision_policy_id', 'decision_policy_sha256', 'service_revision',
  'preparation_sha256', 'manifest_sha256', 'ensemble_sha256'];
const HASH = /^[a-f0-9]{64}$/;
const pair = x => Array.isArray(x) && x.length === 2 && x.every(Number.isFinite);
const scorePair = x => pair(x) && x.every(v => v >= 0 && v <= 1) && Math.abs(x[0] + x[1] - 1) <= 1e-6;
const BINDING = ['execution_id', 'window_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref',
  'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'];

// The Python certificate is the only decision implementation. This validator
// checks identities, the complete three-member evidence and numerical coherence;
// it never makes a second classification or interprets scores clinically.
export function validateOwnV3Response(response, request, model) {
  const r = response.result, p = r.execution_evidence, w = request.window;
  const profile = contextProfile(model, w.temporal_policy_ref);
  if (Array.isArray(model.context_profiles) && (!profile || CONTEXT_BINDING_FIELDS.some(key =>
    request[key] !== profile[key] || w[key] !== profile[key] || response[key] !== profile[key] || r[key] !== profile[key] ||
    p && p[key] !== profile[key]))) return false;
  const preparationRef = profile?.profile_preparation_ref ?? model.preparation_ref;
  const representationRef = profile?.profile_representation_ref ?? 'own_sequence/derived360Hz/3600/float32';
  if (profile && r.status === 'available' && JSON.stringify(p?.tensor_shape) !== JSON.stringify([1, profile.context_seconds * 360, 1])) return false;
  if (profile && r.status === 'available' && (CONTEXT_BINDING_FIELDS.some(key => p?.binding?.[key] !== profile[key]) ||
    p.preparation?.preparation_sha256 !== profile.profile_preparation_sha256 ||
    JSON.stringify(p.preparation?.output_shape) !== JSON.stringify([profile.context_seconds * 360, 1]) ||
    p.preparation?.start_tick !== w.start_tick || p.preparation?.end_tick !== w.end_tick)) return false;
  if (Array.isArray(model.temporal_policies) && (response.temporal_policy_ref !== w.temporal_policy_ref ||
      r.temporal_policy_ref !== w.temporal_policy_ref || !temporalPolicy(w.temporal_policy_ref))) return false;
  if (!/^[a-f0-9]{32}$/.test(request.session_id || '') || response.session_id !== request.session_id ||
      r.session_id !== request.session_id || OWN_V3_IDENTITY_FIELDS.some(k =>
        request[k] !== model[k] || response[k] !== model[k] || r[k] !== model[k])) return false;
  if (r.technical_label !== null || r.result_kind !== 'model') return false;
  if (r.status === 'unavailable') return p == null || (p.status === 'UNAVAILABLE' &&
    p.model_id === model.id && p.model_version === model.version && p.session_id === request.session_id &&
    p.campaign_id === 'own-nafib-v3-local-20261030' && OWN_V3_IDENTITY_FIELDS.every(k => p[k] === model[k]) &&
    p.preparation_ref === preparationRef && p.route === 'web' &&
    typeof p.reason === 'string' && p.reason === r.detail_code &&
    p.predicted_class == null && p.scores == null && p.ensemble_score == null && !Object.hasOwn(p, 'logits') &&
    Number.isInteger(p.member_forwards) && p.member_forwards >= 0 && p.member_forwards <= 3 &&
    (!p.binding || BINDING.every(k => p.binding[k] === w[k])));
  if (!p || p.status !== 'COMPLETED' || p.model_id !== model.id || p.model_version !== model.version ||
      p.session_id !== request.session_id || !/^[a-f0-9]{32}$/.test(p.request_id || '') ||
      p.campaign_id !== 'own-nafib-v3-local-20261030' || OWN_V3_IDENTITY_FIELDS.some(k => p[k] !== model[k]) ||
      !HASH.test(p.tensor_sha256 || '') || !/^[a-f0-9]{32}$/.test(p.operation_id || '') ||
      Object.hasOwn(p, 'logits') || Object.hasOwn(r, 'logits') ||
      !scorePair(r.scores) || !scorePair(p.scores) || r.scores.some((v, i) => v !== p.scores[i]) ||
      !['N', 'AFIB'].includes(p.predicted_class) || r.predicted_class !== p.predicted_class ||
      p.scores_kind !== 'complement_and_mean_of_member_AFIB_softmax' ||
      !p.binding || BINDING.some(k => p.binding[k] !== w[k]) ||
      p.device !== 'cpu' || p.precision !== 'float32' || p.batch !== 1 || p.threads !== 4 ||
      p.route !== 'web' || JSON.stringify(p.class_order) !== '["N","AFIB"]' ||
      p.model_state_unchanged !== true || p.clinical_confidence !== false || r.clinical_confidence !== false ||
      p.preparation_ref !== preparationRef || r.preparation_ref !== preparationRef ||
      p.preparation?.tensor_sha256 !== p.tensor_sha256 || p.preparation?.raw_preserved !== true ||
      r.representation_ref !== representationRef ||
      r.channel_ref !== w.channel_ref || r.interval.ticks_per_second !== w.timebase.ticks_per_second ||
      p.member_forwards !== 3 || !Array.isArray(p.members) || p.members.length !== 3 ||
      !Array.isArray(model.members) || model.members.length !== 3) return false;
  for (let i = 0; i < 3; i++) {
    const member = p.members[i], expected = model.members[i];
    if (!member || member.configuration !== 'C1' || member.seed !== [42, 43, 44][i] ||
        member.epoch !== [6, 5, 13][i] || member.seed !== expected.seed || member.epoch !== expected.epoch ||
        !HASH.test(member.checkpoint_sha256 || '') || member.checkpoint_sha256 !== expected.checkpoint_sha256 ||
        member.tensor_sha256 !== p.tensor_sha256 || !pair(member.logits) || !scorePair(member.scores)) return false;
    const peak = Math.max(...member.logits), n = Math.exp(member.logits[0] - peak), a = Math.exp(member.logits[1] - peak);
    if (Math.abs(member.scores[1] - a / (n + a)) > 1e-6) return false;
  }
  const score = p.ensemble_score, certificate = p.decision_certificate;
  // Ordinary JS summation is only a tolerance check of the Python fsum evidence.
  // Its result never chooses or replaces the class supplied by Python.
  if (!Number.isFinite(score) || score < 0 || score > 1 || p.scores[1] !== score || p.scores[0] !== 1 - score ||
      Math.abs(score - p.members.reduce((sum, member) => sum + member.scores[1], 0) / 3) > 4 * Number.EPSILON ||
      !certificate || certificate.rule !== 'math_fsum_cpu_afib_scores_mean3_strict_gt' ||
      JSON.stringify(certificate.member_seeds) !== '[42,43,44]' || certificate.score !== score ||
      certificate.tau !== model.decision_tau || certificate.tie !== 'N' ||
      certificate.predicted_class !== p.predicted_class) return false;
  return true;
}

export function v3SessionScope(window, plan) {
  const ticks = window.timebase?.ticks_per_second;
  const end = plan?.end_tick ?? window.start_tick + (plan?.duration_seconds ?? 1800) * ticks;
  if (!Number.isSafeInteger(ticks) || !Number.isSafeInteger(end) || end < window.end_tick ||
      !['live', 'capture_replay', 'annotated_reference'].includes(window.identity?.source_type)) {
    throw new Error('No se puede delimitar la fuente con su reloj original.');
  }
  const scope = { source_type: window.identity.source_type, source_ref: window.source_ref,
    signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id, channel_ref: window.channel_ref,
    execution_id: window.execution_id, start_tick: window.start_tick, end_tick: end, ticks_per_second: ticks,
    ...(window.identity.source_type === 'annotated_reference' ? { record_id: window.identity.record_id } : {}) };
  if (plan?.temporal_policy_ref != null) {
    const ref = plan.temporal_policy_ref, origin = window.timebase?.grid_origin_tick ?? window.window_policy?.grid_origin_tick;
    if (!temporalPolicy(ref) || window.temporal_policy_ref !== ref || !Number.isSafeInteger(origin) ||
        scope.source_type === 'annotated_reference' && origin !== 0) throw new Error('La política o su reloj original no coincide.');
    Object.assign(scope, { temporal_policy_ref: ref, grid_origin_tick: origin });
    if (plan.context_profile) Object.assign(scope, plan.context_profile);
    if (!eligibleTemporalWindows(scope)?.count) throw new Error('El alcance no contiene una ventana completa alineada.');
  }
  return scope;
}

export function validV3TemporalWindow(window, ref) {
  const policy = temporalPolicy(ref), scale = window?.timebase?.ticks_per_second;
  const origin = window?.timebase?.grid_origin_tick, materialized = window?.window_policy;
  return !!policy && [scale, origin, window.start_tick, window.end_tick].every(Number.isSafeInteger) && scale > 0 &&
    window.temporal_policy_ref === ref && materialized?.temporal_policy_ref === ref &&
    materialized.grid_origin_tick === origin && materialized.ticks_per_second === scale &&
    materialized.duration_ticks === policy.context_seconds * scale && materialized.stride_ticks === policy.stride_seconds * scale &&
    materialized.first_decision_tick === origin + Math.ceil(policy.context_seconds / policy.stride_seconds) * policy.stride_seconds * scale &&
    (window.identity?.source_type !== 'annotated_reference' || origin === 0) &&
    window.start_tick >= origin && window.end_tick - window.start_tick === policy.context_seconds * scale &&
    (window.end_tick - origin) % (policy.stride_seconds * scale) === 0;
}

function sameSessionSource(window, scope) {
  return scope && ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id']
    .every(k => window[k] === scope[k]) && window.identity?.source_type === scope.source_type &&
    window.timebase?.ticks_per_second === scope.ticks_per_second;
}

// This is NOT a relaxed inference scope. It recognizes only the nonclassifiable
// EOF record from the original reader, at the actual declared file boundary.
// The nominal end remains outside the scope and is never posted or reserved.
export function v3EofTailMatchesScope(window, scope, now = Date.now()) {
  const end = window?.source_end, ref = scope?.temporal_policy_ref ?? V3_DEFAULT_TEMPORAL_REF;
  const times = window?.samples?.time_ticks, values = window?.samples?.values;
  return sameSessionSource(window, scope) && ['capture_replay', 'annotated_reference'].includes(scope.source_type) &&
    window.availability === 'not_ready' && ['insufficient_data', 'gap', 'invalid_data'].includes(window.reason_code) &&
    window.decision_time === null && window.X === null && window.prepared_sample_count === null &&
    end?.kind === 'incomplete_eof/1.0.0' &&
    [end.data_complete_until_tick, end.last_sample_tick, scope.end_tick].every(Number.isSafeInteger) &&
    validV3TemporalWindow(window, ref) && window.window_policy.clock_id === window.clock_id &&
    window.window_policy.signal_epoch_id === window.signal_epoch_id &&
    (scope.grid_origin_tick == null || window.timebase.grid_origin_tick === scope.grid_origin_tick) &&
    window.start_tick >= scope.start_tick && window.start_tick < scope.end_tick &&
    end.last_sample_tick >= window.start_tick && end.last_sample_tick < window.end_tick &&
    end.data_complete_until_tick >= end.last_sample_tick &&
    end.data_complete_until_tick <= end.last_sample_tick + (window.timebase.uniform_period_ticks ?? 0) &&
    end.data_complete_until_tick < window.end_tick &&
    scope.end_tick >= end.data_complete_until_tick && scope.end_tick - end.data_complete_until_tick <= 1 &&
    (scope.expires_at_unix_ms == null || Number.isSafeInteger(scope.expires_at_unix_ms) && scope.expires_at_unix_ms > now) &&
    (scope.max_windows == null || scope.max_windows === (scope.temporal_policy_ref ? eligibleTemporalWindows(scope)?.count
      : Math.ceil((scope.end_tick - scope.start_tick) / scope.ticks_per_second / 10))) &&
    Array.isArray(times) && times.length > 0 && times.length === window.raw_sample_count &&
    Array.isArray(values) && values.length === times.length && times.at(-1) === end.last_sample_tick &&
    times.every((tick, index) => Number.isSafeInteger(tick) && tick >= window.start_tick && tick < window.end_tick &&
      (index === 0 || tick > times[index - 1]));
}

export function windowMatchesV3Session(window, session) {
  const scope = session?.scope;
  return session?.status === 'ACTIVE' && sameSessionSource(window, scope) &&
    window.start_tick >= scope.start_tick && window.end_tick <= scope.end_tick &&
    (scope.temporal_policy_ref == null || window.temporal_policy_ref === scope.temporal_policy_ref &&
      (window.timebase?.grid_origin_tick ?? window.window_policy?.grid_origin_tick) === scope.grid_origin_tick &&
      window.end_tick - window.start_tick === temporalPolicy(scope.temporal_policy_ref)?.context_seconds * scope.ticks_per_second &&
      (window.end_tick - scope.grid_origin_tick) % (temporalPolicy(scope.temporal_policy_ref)?.stride_seconds * scope.ticks_per_second) === 0 &&
      CONTEXT_BINDING_FIELDS.every(key => scope[key] == null || window[key] === scope[key])) &&
    (scope.temporal_policy_ref != null || window.temporal_policy_ref === V3_DEFAULT_TEMPORAL_REF || !temporalPolicy(window.temporal_policy_ref));
}
