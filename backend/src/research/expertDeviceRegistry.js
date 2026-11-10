// E5-D authority is a locally approved, pinned private registry. A browser
// reference is an identity assertion, never calibration or authorization.
const { readChecked, strictJson } = require('./libraryAuthority');
const { canonical, sha256 } = require('./artifactRegistry');
const { requireValue, text, HASH } = require('./expertCriterionContract');
const ADAPTER_VERSION = 'e5d-device-signal-adapter/1.0.0';
const POLICY_ID = 'e5d-device-native-vote-v1';
const IDENTITY = ['device_id', 'device_session_id', 'firmware_build_id', 'capture_sha256'];
const SOURCE_BINDING = ['source_type', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref'];
const object = value => value && typeof value === 'object' && !Array.isArray(value);
const finite = (value, min = -Infinity, max = Infinity) => Number.isFinite(value) && value >= min && value <= max;
const privatePath = value => text(value) && value.startsWith('private/') && !value.split('/').some(part => ['', '.', '..'].includes(part));
const check = (value, code = 'e5d_physical_profile_invalid') => requireValue(value, code, 422);

function validateProfile(profile, { allowFixtures = false, readEvidence } = {}) {
  check(object(profile) && profile.schema === 'e5d_physical_profile/1');
  check(profile.state === 'research_admitted', 'e5d_calibration_not_admitted');
  check(profile.fixture === false || (allowFixtures && profile.fixture === true), 'e5d_artificial_profile_forbidden');
  check(['id', 'hardware_id', 'hardware_revision'].every(key => text(profile[key])));
  check(Array.isArray(profile.firmware_build_ids) && profile.firmware_build_ids.length > 0
    && profile.firmware_build_ids.every(text) && new Set(profile.firmware_build_ids).size === profile.firmware_build_ids.length);
  const c = profile.channel, t = profile.transfer, r = profile.range, q = profile.quality, a = profile.response, evidence = profile.characterization;
  check(c?.name === 'A0' && c.unit === 'ADC_count' && text(c.lead) && !/^(unknown|unconfirmed|ml ii assumed|ml ii)$/i.test(c.lead) && text(c.electrode_placement));
  check(t?.method === 'affine_chain_v1' && finite(t.adc_offset_count, 0, 1023) && finite(t.adc_volts_per_count, Number.MIN_VALUE)
    && finite(t.a0_to_module_ratio, Number.MIN_VALUE) && finite(t.module_offset_volts) && finite(t.analog_gain_v_per_v, Number.MIN_VALUE)
    && [-1, 1].includes(t.polarity));
  check(r && finite(r.adc_min, 0, 1023) && finite(r.adc_max, 0, 1023) && r.adc_min < r.adc_max
    && finite(r.input_mv_min) && finite(r.input_mv_max) && r.input_mv_min < r.input_mv_max
    && finite(r.module_volts_min) && finite(r.module_volts_max) && r.module_volts_min < r.module_volts_max);
  check(q && finite(q.max_gap_ms, Number.MIN_VALUE, 15) && finite(q.max_jitter_ms, 0, q.max_gap_ms)
    && finite(q.min_fs_hz, Number.MIN_VALUE, 360) && finite(q.max_fs_hz, q.min_fs_hz, 360)
    && finite(q.max_rail_fraction, 0, 0.01) && finite(q.min_std_mv, Number.MIN_VALUE));
  check(a?.affine_validated === true && Array.isArray(a.measured_bandwidth_hz) && a.measured_bandwidth_hz.length === 2
    && finite(a.measured_bandwidth_hz[0], 0) && finite(a.measured_bandwidth_hz[1], a.measured_bandwidth_hz[0], q.min_fs_hz / 2)
    && a.measured_bandwidth_hz[1] > a.measured_bandwidth_hz[0] && a.measured_bandwidth_hz[1] < q.min_fs_hz / 2
    && finite(a.antialias_at_min_nyquist_db, Number.MIN_VALUE) && text(a.phase_description));
  check(evidence && /^\d{4}-\d{2}-\d{2}$/.test(evidence.date || '') && Number.isFinite(Date.parse(evidence.date))
    && new Date(evidence.date).toISOString().slice(0, 10) === evidence.date
    && text(evidence.instrument) && text(evidence.operator_ref) && finite(evidence.uncertainty_mv, 0)
    && Array.isArray(evidence.evidence) && evidence.evidence.length > 0 && evidence.evidence.length <= 32);
  for (const row of evidence.evidence) {
    check(object(row) && privatePath(row.path) && HASH.test(row.sha256 || ''), 'e5d_evidence_invalid');
    check(typeof readEvidence === 'function' && sha256(readEvidence(row.path)) === row.sha256, 'e5d_evidence_changed');
  }
  check(profile.research?.admitted === true && profile.research.domain_generalization === 'not_evaluated'
    && canonical(profile.research.preparations) === '["C1-original","C2-original","FCN-training-global","TCN-original-mV"]');
  return profile;
}

function createDeviceRegistry({ repoRoot, registryPath = process.env.E5D_DEVICE_REGISTRY,
  registrySha256 = process.env.E5D_DEVICE_REGISTRY_SHA256, allowFixtures = false,
  read = (relative, limit) => readChecked(repoRoot, relative, limit, true) } = {}) {
  function resolve(source) {
    check(privatePath(registryPath) && HASH.test(registrySha256 || ''), 'e5d_registry_unconfigured');
    const bytes = read(registryPath, 1024 * 1024);
    check(sha256(bytes) === registrySha256, 'e5d_registry_changed');
    const registry = strictJson(bytes.toString('utf8'));
    check(registry.schema === 'e5d_physical_registry/1' && Array.isArray(registry.profiles) && registry.profiles.length <= 64
      && Array.isArray(registry.bindings) && registry.bindings.length <= 1024, 'e5d_registry_invalid');
    check(new Set(registry.profiles.map(row => row.id)).size === registry.profiles.length, 'e5d_registry_invalid');
    const d = source?.device_identity;
    check(object(d) && Object.keys(d).length === IDENTITY.length && IDENTITY.every(key => Object.hasOwn(d, key))
      && IDENTITY.filter(key => key !== 'capture_sha256').every(key => text(d[key]))
      && (source.source_type === 'capture_replay' ? HASH.test(d.capture_sha256 || '') : source.source_type === 'live' && d.capture_sha256 === null), 'e5d_device_identity_unverified');
    const bindings = registry.bindings.filter(row => SOURCE_BINDING.every(key => row[key] === source[key])
      && IDENTITY.every(key => row[key] === d[key]));
    check(bindings.length === 1, 'e5d_source_binding_unverified');
    const binding = bindings[0];
    check(['hardware_id', 'hardware_revision', 'profile_id'].every(key => text(binding[key]))
      && ['start_tick', 'end_tick', 'grid_origin_tick'].every(key => Number.isSafeInteger(binding[key]))
      && binding.start_tick >= binding.grid_origin_tick && binding.end_tick > binding.start_tick
      && binding.grid_origin_tick >= 0, 'e5d_source_binding_invalid');
    const profiles = registry.profiles.filter(row => row.id === binding.profile_id);
    check(profiles.length === 1 && privatePath(profiles[0].path) && HASH.test(profiles[0].sha256 || ''), 'e5d_profile_reference_invalid');
    const reference = profiles[0], profileBytes = read(reference.path, 512 * 1024);
    check(sha256(profileBytes) === reference.sha256, 'e5d_profile_changed');
    const profile = validateProfile(strictJson(profileBytes.toString('utf8')), { allowFixtures, readEvidence: relative => read(relative, 8 * 1024 * 1024) });
    check(profile.id === binding.profile_id && profile.hardware_id === binding.hardware_id && profile.hardware_revision === binding.hardware_revision
      && profile.firmware_build_ids.includes(binding.firmware_build_id), 'e5d_hardware_profile_mismatch');
    const admission = { state: 'research_admitted', physical_profile_id: profile.id, physical_profile_sha256: reference.sha256,
      hardware_id: profile.hardware_id, hardware_revision: profile.hardware_revision, firmware_id: binding.firmware_build_id,
      registry_sha256: registrySha256 };
    for (const key of Object.keys(admission)) if (Object.hasOwn(source, key)) check(source[key] === admission[key], 'e5d_source_profile_mismatch');
    return { admission, profile, binding, registry_path: registryPath, registry_sha256: registrySha256, profile_sha256: reference.sha256 };
  }
  return { resolve };
}

function devicePolicy(base, authority) {
  const policyBinding = { schema: 'e5d_device_policy/1', base_policy_sha256: base.sha256,
    registry_sha256: authority.registry_sha256, profile_sha256: authority.profile_sha256, adapter_version: ADAPTER_VERSION };
  return { ...structuredClone(base), id: POLICY_ID, sha256: sha256(canonical(policyBinding)), domain: 'device_research',
    adapter_version: ADAPTER_VERSION, physical_profile_id: authority.profile.id, physical_profile_sha256: authority.profile_sha256,
    registry_sha256: authority.registry_sha256, generalization: 'not_evaluated',
    weight_basis: `${base.weight_basis}; transferidos de MIT-BIH, sin optimización ni eficacia evaluada en dispositivo` };
}
module.exports = { ADAPTER_VERSION, POLICY_ID, SOURCE_BINDING, IDENTITY, createDeviceRegistry, validateProfile, devicePolicy };
