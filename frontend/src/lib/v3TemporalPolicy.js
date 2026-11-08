import contract from '../../../shared/v3TemporalPolicies.json' with { type: 'json' };
import contexts from '../../../shared/v3ContextProfiles.json' with { type: 'json' };

export const V3_DEFAULT_TEMPORAL_REF = contract.default_ref;
export const V3_TEMPORAL_POLICIES = Object.freeze(contract.policies.map(policy => Object.freeze({ ...policy })));
export const V3_CONTEXT_PROFILES = Object.freeze(contexts.policies.map(policy => Object.freeze({ ...policy })));
// Preserve historical descriptor objects and their exact identity.
export const temporalPolicy = ref => V3_TEMPORAL_POLICIES.find(policy => policy.ref === ref) || V3_CONTEXT_PROFILES.find(policy => policy.ref === ref) || null;
export const temporalPolicyForStride = stride => V3_TEMPORAL_POLICIES.find(policy => policy.stride_seconds === stride) || null;
export const CONTEXT_BINDING_FIELDS = Object.freeze(['context_seconds', 'stride_seconds', 'alignment_rule',
  'profile_preparation_ref', 'profile_preparation_sha256', 'profile_representation_ref', 'adapter_revision']);
export function contextProfile(model, ref) {
  const policy = V3_CONTEXT_PROFILES.find(item => item.ref === ref);
  const offered = model?.context_profiles?.find(item => item.ref === ref);
  return policy && offered && Object.keys(policy).every(key => policy[key] === offered[key]) &&
    offered.adapter_revision === contexts.adapter_revision &&
    typeof offered.profile_preparation_ref === 'string' && /^[a-f0-9]{64}$/.test(offered.profile_preparation_sha256 || '') &&
    offered.profile_representation_ref === `own_sequence/derived360Hz/${policy.context_seconds * 360}/float32`
    ? Object.fromEntries(CONTEXT_BINDING_FIELDS.map(key => [key, offered[key]])) : null;
}
export function temporalPolicyAllowed(model, sourceType, ref) {
  const policy = temporalPolicy(ref);
  if (!policy) return false;
  if (Array.isArray(model?.context_profiles)) return !!contextProfile(model, ref) &&
    model.context_profile_sources?.[sourceType]?.includes(ref) === true;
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
  const end = origin + Math.ceil((scope.start_tick + duration - origin) / stride) * stride;
  const first = end - duration;
  if (![duration, stride, end, first].every(Number.isSafeInteger)) return null;
  return { first_start_tick: first, first_end_tick: first + duration, context_ticks: duration, stride_ticks: stride,
    count: Math.max(0, Math.floor((scope.end_tick - first - duration) / stride) + 1) };
}
export function temporalPolicyText(ref) {
  const policy = temporalPolicy(ref);
  return policy ? `Segmento: ${policy.context_seconds} s · Análisis cada ${policy.stride_seconds} s` : 'Política temporal histórica';
}
