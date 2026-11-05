import contract from '../../../shared/v3TemporalPolicies.json' with { type: 'json' };

export const V3_DEFAULT_TEMPORAL_REF = contract.default_ref;
export const V3_TEMPORAL_POLICIES = Object.freeze(contract.policies.map(policy => Object.freeze({ ...policy })));
export const temporalPolicy = ref => V3_TEMPORAL_POLICIES.find(policy => policy.ref === ref) || null;
export const temporalPolicyForStride = stride => V3_TEMPORAL_POLICIES.find(policy => policy.stride_seconds === stride) || null;
export function temporalPolicyAllowed(model, sourceType, ref) {
  const policy = temporalPolicy(ref);
  if (!policy) return false;
  // Older services retain their original 10/10 contract; they never grant 10/5.
  if (!Array.isArray(model?.temporal_policies)) return ref === V3_DEFAULT_TEMPORAL_REF;
  const offered = model.temporal_policies.find(item => item.ref === ref);
  return !!offered && Object.keys(policy).every(key => offered[key] === policy[key]) &&
    Array.isArray(model.temporal_policy_sources?.[sourceType]) && model.temporal_policy_sources[sourceType].includes(ref);
}
export function eligibleTemporalWindows(scope) {
  const policy = temporalPolicy(scope?.temporal_policy_ref ?? V3_DEFAULT_TEMPORAL_REF);
  const scale = scope?.ticks_per_second, origin = scope?.grid_origin_tick ?? 0;
  if (!policy || ![scale, origin, scope?.start_tick, scope?.end_tick].every(Number.isSafeInteger) || scale <= 0) return null;
  const duration = policy.context_seconds * scale, stride = policy.stride_seconds * scale;
  const first = origin + Math.ceil((scope.start_tick - origin) / stride) * stride;
  return { first_start_tick: first, first_end_tick: first + duration, context_ticks: duration, stride_ticks: stride,
    count: Math.max(0, Math.floor((scope.end_tick - first - duration) / stride) + 1) };
}
export function temporalPolicyText(ref) {
  const policy = temporalPolicy(ref);
  return policy ? `Ventana: ${policy.context_seconds} s · Análisis cada ${policy.stride_seconds} s` : 'Política temporal histórica';
}
