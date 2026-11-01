export const OWN_V3_ID = 'own-nafib-c1-mean3-v3';
export const OWN_V3_LABEL = 'CNN 1D multiescala · ensemble v3';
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
  if (!/^[a-f0-9]{32}$/.test(request.session_id || '') || response.session_id !== request.session_id ||
      r.session_id !== request.session_id || OWN_V3_IDENTITY_FIELDS.some(k =>
        request[k] !== model[k] || response[k] !== model[k] || r[k] !== model[k])) return false;
  if (r.technical_label !== null || r.result_kind !== 'model') return false;
  if (r.status === 'unavailable') return p == null || (p.status === 'UNAVAILABLE' &&
    p.model_id === model.id && p.model_version === model.version && p.session_id === request.session_id &&
    p.campaign_id === 'own-nafib-v3-local-20261030' && OWN_V3_IDENTITY_FIELDS.every(k => p[k] === model[k]) &&
    p.preparation_ref === model.preparation_ref && p.route === 'web' &&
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
      p.preparation_ref !== model.preparation_ref || r.preparation_ref !== model.preparation_ref ||
      p.preparation?.tensor_sha256 !== p.tensor_sha256 || p.preparation?.raw_preserved !== true ||
      r.representation_ref !== 'own_sequence/derived360Hz/3600/float32' ||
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
  return { source_type: window.identity.source_type, source_ref: window.source_ref,
    signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id, channel_ref: window.channel_ref,
    execution_id: window.execution_id, start_tick: window.start_tick, end_tick: end, ticks_per_second: ticks,
    ...(window.identity.source_type === 'annotated_reference' ? { record_id: window.identity.record_id } : {}) };
}

export function windowMatchesV3Session(window, session) {
  const scope = session?.scope;
  return session?.status === 'ACTIVE' && scope && ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id']
    .every(k => window[k] === scope[k]) && window.identity?.source_type === scope.source_type &&
    window.timebase?.ticks_per_second === scope.ticks_per_second &&
    window.start_tick >= scope.start_tick && window.end_tick <= scope.end_tick;
}
