// Client routing only; registration, physical conversion and admission are server-owned.
import { canonicalJson } from './analyticalIdentity.js';
import { V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';
export const DEVICE_SCOPE_FIELDS = ['physical_profile_id', 'physical_profile_sha256', 'hardware_id',
  'hardware_revision', 'firmware_id', 'registry_sha256'];
const HASH = /^[a-f0-9]{64}$/;
const text = value => typeof value === 'string' && value.length > 0;
export const isDeviceSource = source => ['capture_replay', 'live'].includes(source?.source_type);
export function deviceSourceWithAdmission(source, admission) {
  if (!isDeviceSource(source) || admission?.state !== 'research_admitted' ||
      !HASH.test(admission.physical_profile_sha256 || '') || !HASH.test(admission.registry_sha256 || '') ||
      !HASH.test(admission.policy_sha256 || '') || !text(admission.policy_id) ||
      !DEVICE_SCOPE_FIELDS.every(key => text(admission[key]))) return null;
  return { ...source, ...Object.fromEntries(DEVICE_SCOPE_FIELDS.map(key => [key, admission[key]])),
    device_policy_id: admission.policy_id, device_policy_sha256: admission.policy_sha256 };
}
export function deviceScope(source, cursorTick) {
  const identity = source?.device_identity;
  if (!isDeviceSource(source) || !DEVICE_SCOPE_FIELDS.every(key => text(source[key])) ||
      !HASH.test(source.physical_profile_sha256) || !HASH.test(source.registry_sha256) ||
      !['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id'].every(key => text(source[key])) ||
      !['device_id','device_session_id','firmware_build_id'].every(key => text(identity?.[key])) ||
      (source.source_type === 'capture_replay' ? !HASH.test(identity?.capture_sha256 || '') : identity?.capture_sha256 !== null) ||
      source.channel?.name !== 'A0' || source.channel?.unit !== 'ADC_count' || source.channel.channel_id !== source.channel_ref ||
      source.ticks_per_second !== 1000 || ![source.grid_origin_tick,source.start_tick,source.end_tick,cursorTick].every(Number.isSafeInteger))
    throw Error('Fuente del dispositivo sin admisión física verificable.');
  const origin = source.grid_origin_tick;
  const start = origin + Math.ceil((Math.max(source.start_tick,cursorTick)-origin)/10000)*10000;
  if (start+10000 > source.end_tick) throw Error('No queda un segmento completo de 10 s.');
  const keys = ['source_type','source_ref','signal_epoch_id','clock_id','channel_ref','execution_id',
    'start_tick','end_tick','ticks_per_second','grid_origin_tick','channel','timebase',
    'nominal_sampling_rate_hz','device_identity', ...DEVICE_SCOPE_FIELDS];
  return { ...Object.fromEntries(keys.map(key => [key,structuredClone(source[key])])), start_tick:start };
}
export function deviceWindowMatches(window, scope) {
  return !!scope && isDeviceSource(scope) && window?.identity?.source_type === scope.source_type &&
    ['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id'].every(key => window[key] === scope[key]) &&
    canonicalJson(window.device_identity) === canonicalJson(scope.device_identity) &&
    window.channel?.name === 'A0' && window.channel.unit === 'ADC_count' &&
    window.timebase?.ticks_per_second === 1000 && window.timebase.grid_origin_tick === scope.grid_origin_tick &&
    window.temporal_policy_ref === V3_DEFAULT_TEMPORAL_REF &&
    window.window_policy?.duration_ticks === 10000 && window.window_policy.stride_ticks === 10000 &&
    Number.isSafeInteger(window.start_tick) && Number.isSafeInteger(window.end_tick) &&
    (window.start_tick-scope.grid_origin_tick)%10000 === 0 && window.end_tick-window.start_tick === 10000 &&
    window.start_tick >= scope.start_tick && window.end_tick <= scope.end_tick;
}
