// Artificial calibration, source, ADC and model outputs for contract tests.
// Never a physical measurement, real capture, admitted production profile or inference.
const { canonical, sha256, CONTRACT, TEMPORAL_POLICY } = require('../../src/research/artifactRegistry');
const { createDeviceRegistry, devicePolicy } = require('../../src/research/expertDeviceRegistry');
const { deviceSupportHash } = require('../../src/research/expertDeviceContract');
const { POLICY_SHA256 } = require('../../src/research/expertCriterionExecutor');
const F = require('./expertCriterionFixture');
function profile() {
  return { schema: 'e5d_physical_profile/1', id: 'ARTIFICIAL-PROFILE', state: 'research_admitted', fixture: true,
    hardware_id: 'ARTIFICIAL-HARDWARE', hardware_revision: 'fixture-1', firmware_build_ids: ['FIXTURE-FW'],
    channel: { name: 'A0', unit: 'ADC_count', lead: 'ARTIFICIAL-LEAD', electrode_placement: 'No electrodes; fabricated fixture' },
    transfer: { method: 'affine_chain_v1', adc_offset_count: 0, adc_volts_per_count: 0.001, a0_to_module_ratio: 1,
      module_offset_volts: 0.5, analog_gain_v_per_v: 1000, polarity: 1 },
    range: { adc_min: 1, adc_max: 1022, input_mv_min: -1, input_mv_max: 1, module_volts_min: 0, module_volts_max: 1.1 },
    quality: { max_gap_ms: 15, max_jitter_ms: 5, min_fs_hz: 180, max_fs_hz: 210, max_rail_fraction: 0, min_std_mv: 0.00001 },
    response: { measured_bandwidth_hz: [0.1, 40], antialias_at_min_nyquist_db: 40, phase_description: 'Artificial fixture only', affine_validated: true },
    characterization: { date: '2026-11-10', instrument: 'ARTIFICIAL TEST FIXTURE', operator_ref: 'automated-test-not-measurement', uncertainty_mv: 0.01,
      evidence: [{ path: 'private/e5d-fixture/evidence.txt', sha256: sha256('Artificial test evidence, no measurement') }] },
    research: { admitted: true, domain_generalization: 'not_evaluated', preparations: ['C1-original', 'C2-original', 'FCN-training-global', 'TCN-original-mV'] } };
}
function scope(source_type = 'capture_replay') {
  return { source_type, source_ref: `artificial-${source_type}`, signal_epoch_id: 'artificial-epoch', clock_id: 'artificial-clock',
    channel_ref: 'artificial:A0', execution_id: 'artificial-execution', start_tick: 0, end_tick: 40000, ticks_per_second: 1000, grid_origin_tick: 0,
    nominal_sampling_rate_hz: 200, device_identity: { device_id: 'FIXTURE-DEVICE', device_session_id: 'FIXTURE-SESSION', firmware_build_id: 'FIXTURE-FW',
      capture_sha256: source_type === 'capture_replay' ? 'c'.repeat(64) : null },
    channel: { channel_id: 'artificial:A0', name: 'A0', unit: 'ADC_count', lead: 'unknown', calibration_ref: null },
    timebase: { clock_id: 'artificial-clock', ticks_per_second: 1000, grid_origin_tick: 0, uniform_period_ticks: null, resolution_ticks: 1, timestamp_origin: 'source_observed' } };
}
function registryFixture({ source = scope(), mutateProfile, mutateRegistry, allowFixtures = true } = {}) {
  const p = profile(); mutateProfile?.(p);
  const entry = { id: p.id, path: 'private/e5d-fixture/profile.json', sha256: sha256(JSON.stringify(p)) };
  const registry = { schema: 'e5d_physical_registry/1', profiles: [entry], bindings: [{
    ...Object.fromEntries(['source_type', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick', 'grid_origin_tick'].map(key => [key, source[key]])),
    ...source.device_identity, hardware_id: p.hardware_id, hardware_revision: p.hardware_revision, profile_id: p.id }] };
  mutateRegistry?.(registry);
  const files = { [entry.path]: Buffer.from(JSON.stringify(p)), 'private/e5d-fixture/registry.json': Buffer.from(JSON.stringify(registry)),
    'private/e5d-fixture/evidence.txt': Buffer.from('Artificial test evidence, no measurement') };
  const options = { repoRoot: '/tmp', registryPath: 'private/e5d-fixture/registry.json', registrySha256: sha256(files['private/e5d-fixture/registry.json']), allowFixtures,
    read: file => { if (!files[file]) throw Object.assign(Error('ENOENT'), { code: 'ENOENT' }); return files[file]; } };
  return { source, p, registry, files, options, authority: createDeviceRegistry(options) };
}
function windowAt(start = 0, source = scope()) {
  const values = Array.from({ length: 2000 }, (_, i) => 500 + i % 50);
  const end = start + 10000, policy = { window_policy_id: 'artificial-device-window', revision: '1.0.0', temporal_policy_ref: TEMPORAL_POLICY,
    clock_id: source.clock_id, signal_epoch_id: source.signal_epoch_id, ticks_per_second: 1000, duration_ticks: 10000, stride_ticks: 10000,
    grid_origin_tick: 0, first_decision_tick: 10000, purpose: 'application', quality_policy_ref: 'artificial-original', context_before_ticks: 0, context_after_ticks: 0, warmup_ticks: 0 };
  policy.sha256 = sha256(canonical(policy)); policy.ref = `${policy.window_policy_id}/${policy.revision}/sha256:${policy.sha256}`;
  return { contract_version: CONTRACT, window_id: `e5d-device-window:sha256:${sha256(canonical([source.source_ref, source.signal_epoch_id,
    source.clock_id, source.channel_ref, start, end, TEMPORAL_POLICY]))}`, ...Object.fromEntries(['execution_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref'].map(k => [k, source[k]])),
    identity: { source_type: source.source_type, source_id: source.source_ref, subject_id: 'MUST-BE-STRIPPED', annotations: 'MUST-BE-STRIPPED' },
    device_identity: structuredClone(source.device_identity), channel: structuredClone(source.channel), timebase: structuredClone(source.timebase),
    start_tick: start, end_tick: end, decision_time: end, data_complete_until_tick: end, window_policy_ref: policy.ref, window_policy: policy,
    temporal_policy_ref: TEMPORAL_POLICY, availability: 'ready', reason_code: null, technical_quality: { status: 'pass' }, raw_sample_count: 2000,
    prepared_sample_count: 2000, X: [...values], samples: { values, time_ticks: values.map((_, i) => start + i * 5), source_indices: values.map((_, i) => start / 5 + i) },
    preparation_ref: null, representation_ref: null, continuity_events: [], left_context: null,
    right_context: { time_tick: end, source_index: end / 5, value: 500, source_ref: source.source_ref, signal_epoch_id: source.signal_epoch_id, clock_id: source.clock_id },
    annotations: { reference: 'MUST-BE-STRIPPED' } };
}
function basePolicy() { return { ...F.policy(), sha256: POLICY_SHA256 }; }
function output(window, sessionId, policy, source) {
  const result = F.output(window, sessionId, policy);
  result.execution_receipt.source = { adapter_version: policy.adapter_version, policy_id: policy.id, policy_sha256: policy.sha256,
    registry_sha256: source.registry_sha256, profile_sha256: source.physical_profile_sha256, physical_profile_id: source.physical_profile_id,
    hardware_id: source.hardware_id, hardware_revision: source.hardware_revision, ...Object.fromEntries(['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick'].map(k => [k, window[k]])),
    source_type: source.source_type, ticks_per_second: 1000, unit: 'mV', raw_sha256: deviceSupportHash(window), physical_grid_sha256: 'd'.repeat(64),
    raw_preserved: true, annotations_read: false, derived_samples: 3600, derived_grid_hz: 360, domain_generalization: 'not_evaluated', admission: 'technically_compatible' };
  Object.assign(result.execution_receipt, { budget_protocol_sha256: 'e'.repeat(64), checkpoint_calls_reserved: 6, checkpoint_calls_attempted: 6 });
  return result;
}
function executor(registry, run) {
  let loaded = null; const calls = [], loads = [], selected = s => s?.device_identity ? devicePolicy(basePolicy(), registry.resolve(s)) : basePolicy();
  return { calls, loads, capabilities: s => { const p = selected(s); return { available: true, loaded: loaded === p.sha256, policy: p, state: loaded === p.sha256 ? 'READY' : 'NOT_PREPARED' }; },
    load: async s => { const p = selected(s); if (loaded !== p.sha256) loads.push(p.id); loaded = p.sha256; },
    execute: async (window, opts) => { calls.push({ window, opts }); const p = selected(opts.scope); return run ? run(window, opts, p) : output(window, opts.session_id, p, opts.scope); },
    close: () => { loaded = null; } };
}
module.exports = { profile, scope, registryFixture, windowAt, basePolicy, output, executor };
