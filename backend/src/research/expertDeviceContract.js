const { CONTRACT, TEMPORAL_POLICY, canonical, sha256 } = require('./artifactRegistry');
const { requireValue, text, HASH, BINDING } = require('./expertCriterionContract');
const DEVICE_KINDS = new Set(['capture_replay', 'live']);
const PHYSICAL_FIELDS = ['physical_profile_id', 'physical_profile_sha256', 'hardware_id', 'hardware_revision', 'firmware_id', 'registry_sha256'];
const SOURCE_FIELDS = ['source_type', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id',
  'start_tick', 'end_tick', 'ticks_per_second', 'grid_origin_tick', 'channel', 'timebase', 'nominal_sampling_rate_hz', 'device_identity', ...PHYSICAL_FIELDS];
const CLOCK_FIELDS = ['clock_id', 'ticks_per_second', 'grid_origin_tick', 'uniform_period_ticks', 'resolution_ticks', 'timestamp_origin'];
const check = (condition, code, status = 422) => requireValue(condition, code, status);
const pick = (value, keys) => Object.fromEntries(keys.filter(key => Object.hasOwn(value, key)).map(key => [key, value[key]]));
function normalizeDeviceScope(scope, authority) {
  check(scope && Object.keys(scope).every(key => SOURCE_FIELDS.includes(key)), 'e5d_scope_invalid');
  check(DEVICE_KINDS.has(scope.source_type) && ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id'].every(key => text(scope[key])), 'e5d_scope_identity');
  check(scope.channel?.name === 'A0' && scope.channel.channel_id === scope.channel_ref && scope.channel.unit === 'ADC_count'
    && scope.ticks_per_second === 1000 && Number.isSafeInteger(scope.grid_origin_tick), 'e5d_original_adc_required');
  const clock = scope.timebase;
  check(clock?.clock_id === scope.clock_id && clock.ticks_per_second === 1000 && clock.grid_origin_tick === scope.grid_origin_tick
    && clock.uniform_period_ticks === null && clock.resolution_ticks === 1 && clock.timestamp_origin === 'source_observed', 'e5d_original_clock_required');
  check(scope.nominal_sampling_rate_hz == null || scope.nominal_sampling_rate_hz === 200, 'e5d_nominal_rate_unsupported');
  const { binding, admission } = authority;
  check(Number.isSafeInteger(scope.start_tick) && Number.isSafeInteger(scope.end_tick) && scope.start_tick >= binding.start_tick
    && scope.end_tick <= binding.end_tick && scope.end_tick > scope.start_tick && scope.grid_origin_tick === binding.grid_origin_tick, 'e5d_scope_bounds', 403);
  const first = scope.grid_origin_tick + Math.ceil((scope.start_tick - scope.grid_origin_tick) / 10000) * 10000;
  const maxWindows = Math.floor((scope.end_tick - first) / 10000);
  check(maxWindows > 0, 'e5d_incomplete_scope');
  return { ...structuredClone(scope), ...pick(admission, PHYSICAL_FIELDS), first_start_tick: first, max_windows: maxWindows };
}
function projectDeviceWindow(window, scope) {
  check(window?.contract_version === CONTRACT && BINDING.filter(key => !['start_tick', 'end_tick'].includes(key)).every(key => text(window[key])), 'e5d_window_identity');
  check(['execution_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref'].every(key => window[key] === scope[key])
    && window.identity?.source_type === scope.source_type && window.identity.source_id === scope.source_ref
    && canonical(window.device_identity) === canonical(scope.device_identity), 'e5d_window_source_mismatch', 403);
  check(window.channel?.channel_id === scope.channel_ref && window.channel.name === 'A0' && window.channel.unit === 'ADC_count'
    && window.channel.lead === scope.channel.lead && window.channel.calibration_ref === scope.channel.calibration_ref
    && CLOCK_FIELDS.every(key => window.timebase?.[key] === scope.timebase[key]), 'e5d_window_source_mismatch', 403);
  const start = window.start_tick, end = window.end_tick, policy = window.window_policy;
  check(Number.isSafeInteger(start) && Number.isSafeInteger(end) && start >= scope.start_tick && end <= scope.end_tick
    && (start - scope.grid_origin_tick) % 10000 === 0 && end - start === 10000 && window.decision_time === end
    && window.temporal_policy_ref === TEMPORAL_POLICY, 'e5d_window_support');
  check(Number.isSafeInteger(window.data_complete_until_tick) && window.data_complete_until_tick >= end, 'e5d_window_not_closed');
  check(window.window_id === `e5d-device-window:sha256:${sha256(canonical([scope.source_ref, scope.signal_epoch_id,
    scope.clock_id, scope.channel_ref, start, end, window.temporal_policy_ref]))}`, 'e5d_window_identity');
  check(policy && policy.temporal_policy_ref === TEMPORAL_POLICY && policy.duration_ticks === 10000 && policy.stride_ticks === 10000
    && policy.ticks_per_second === 1000 && policy.clock_id === scope.clock_id && policy.signal_epoch_id === scope.signal_epoch_id
    && policy.grid_origin_tick === scope.grid_origin_tick && policy.first_decision_tick === scope.grid_origin_tick + 10000
    && policy.context_before_ticks === 0 && policy.context_after_ticks === 0 && policy.warmup_ticks === 0, 'e5d_window_policy');
  const { ref, sha256: digest, ...unsigned } = policy;
  check(HASH.test(digest || '') && sha256(canonical(unsigned)) === digest && ref === window.window_policy_ref
    && ref === `${policy.window_policy_id}/${policy.revision}/sha256:${digest}`, 'e5d_window_policy');
  const s = window.samples;
  check(window.availability === 'ready' && window.technical_quality?.status === 'pass' && Array.isArray(window.continuity_events)
    && window.continuity_events.length === 0 && window.preparation_ref === null && window.representation_ref === null
    && Array.isArray(s?.values) && s.values.length >= 2 && s.values.length <= 5000 && Array.isArray(s.time_ticks) && Array.isArray(s.source_indices)
    && s.values.length === s.time_ticks.length && s.values.length === s.source_indices.length && window.raw_sample_count === s.values.length
    && window.prepared_sample_count === s.values.length && Array.isArray(window.X) && window.X.length === s.values.length, 'e5d_incomplete_window');
  check(!Object.hasOwn(window, 'lead_off') || window.lead_off === false, 'e5d_lead_off_or_invalid_flag');
  for (let i = 0; i < s.values.length; i++) {
    check(Number.isSafeInteger(s.values[i]) && s.values[i] >= 0 && s.values[i] <= 1023 && window.X[i] === s.values[i], 'e5d_adc_invalid');
    check(Number.isSafeInteger(s.time_ticks[i]) && s.time_ticks[i] >= start && s.time_ticks[i] < end
      && (!i || s.time_ticks[i] > s.time_ticks[i - 1]) && Number.isSafeInteger(s.source_indices[i]) && s.source_indices[i] >= 0
      && (!i || s.source_indices[i] === s.source_indices[i - 1] + 1), 'e5d_original_support_invalid');
  }
  const guard = (value, side) => {
    if (value == null) return null;
    const fields = ['time_tick', 'source_index', 'value', 'source_ref', 'signal_epoch_id', 'clock_id'];
    check(Object.keys(value).length === fields.length && fields.every(key => Object.hasOwn(value, key))
      && ['source_ref', 'signal_epoch_id', 'clock_id'].every(key => value[key] === scope[key])
      && Number.isSafeInteger(value.time_tick) && Number.isSafeInteger(value.source_index) && value.source_index >= 0
      && Number.isSafeInteger(value.value) && value.value >= 0 && value.value <= 1023, 'e5d_guard_identity');
    check(side === 'left' ? value.time_tick < start && value.source_index === s.source_indices[0] - 1
      : value.time_tick >= end && value.source_index === s.source_indices.at(-1) + 1, 'e5d_guard_support');
    return pick(value, fields);
  };
  const left = guard(window.left_context, 'left'), right = guard(window.right_context, 'right');
  check((s.time_ticks[0] <= start || left) && (s.time_ticks.at(-1) >= end - 1000 / 360 || right), 'e5d_no_extrapolation');
  const projected = { ...pick(window, [...BINDING, 'contract_version', 'decision_time', 'window_policy', 'availability', 'reason_code',
    'raw_sample_count', 'prepared_sample_count', 'X', 'preparation_ref', 'representation_ref', 'continuity_events', 'data_complete_until_tick']),
    identity: pick(window.identity, ['source_type', 'source_id']), device_identity: structuredClone(scope.device_identity),
    channel: pick(window.channel, ['channel_id', 'name', 'lead', 'unit', 'index', 'calibration_ref']), timebase: pick(window.timebase, CLOCK_FIELDS),
    technical_quality: { status: 'pass', policy_ref: policy.quality_policy_ref }, samples: pick(s, ['values', 'time_ticks', 'source_indices']),
    left_context: left, right_context: right };
  return structuredClone(projected);
}
function deviceSupportHash(window) {
  return sha256(canonical({ samples: window.samples, left_context: window.left_context ?? null, right_context: window.right_context ?? null }));
}
function validateDeviceOutput(output, scope, policy, window) {
  const receipt = output.execution_receipt, source = receipt?.source;
  check(source && source.adapter_version === policy.adapter_version && source.policy_id === policy.id && source.policy_sha256 === policy.sha256
    && source.profile_sha256 === scope.physical_profile_sha256 && source.registry_sha256 === scope.registry_sha256
    && source.physical_profile_id === scope.physical_profile_id && source.hardware_id === scope.hardware_id && source.hardware_revision === scope.hardware_revision
    && ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick'].every(key => source[key] === window[key])
    && source.source_type === scope.source_type && source.ticks_per_second === 1000 && source.unit === 'mV'
    && source.raw_sha256 === deviceSupportHash(window) && HASH.test(source.physical_grid_sha256 || '') && source.raw_preserved === true
    && source.annotations_read === false && source.derived_samples === 3600 && source.derived_grid_hz === 360
    && source.domain_generalization === 'not_evaluated' && source.admission === 'technically_compatible', 'e5d_output_adaptation_invalid', 502);
  check(HASH.test(receipt.budget_protocol_sha256 || '') && receipt.checkpoint_calls_reserved === 6
    && receipt.checkpoint_calls_attempted === receipt.checkpoint_forwards, 'e5d_output_budget_invalid', 502);
  return source;
}
module.exports = { DEVICE_KINDS, PHYSICAL_FIELDS, SOURCE_FIELDS, normalizeDeviceScope, projectDeviceWindow, deviceSupportHash, validateDeviceOutput };
