"""E5-D physically characterized ADC adapter. No models, inference or fitting.

Only a backend-pinned registry can supply physical authority. Artificial profiles
are accepted by explicit unit-test calls, never by environment/worker admission.
"""
from __future__ import annotations

import datetime
import hashlib
import math
import os
import re

import numpy as np

from .e5c_committee import digest, require

ADAPTER_VERSION = 'e5d-device-signal-adapter/1.0.0'
POLICY_ID = 'e5d-device-native-vote-v1'
BASE_POLICY_SHA256 = 'fac5e49f361323417e23952e4e898dfa6ddcf46ab19439f786fdc4055024f487'
HEX = re.compile(r'[0-9a-f]{64}\Z')
TEMPORAL_POLICY = 'rhythm_nonoverlap_10s/1.0.0/sha256:00180f34060389cfcbe3243b803bf1de63f49a80626803687960c61deaf4d731'
SOURCE_KEYS = ('source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'source_type')
DEVICE_KEYS = ('device_id', 'device_session_id', 'firmware_build_id', 'capture_sha256')
PREPARATIONS = ['C1-original', 'C2-original', 'FCN-training-global', 'TCN-original-mV']


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def text(value):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 512


def validate_profile(profile, *, fixture=False):
    require(isinstance(profile, dict) and profile.get('schema') == 'e5d_physical_profile/1', 'e5d_profile_schema')
    require(profile.get('fixture') is fixture and profile.get('state') == 'research_admitted', 'e5d_profile_not_admitted')
    require(all(text(profile.get(k)) for k in ('id', 'hardware_id', 'hardware_revision')), 'e5d_profile_identity')
    require(isinstance(profile.get('firmware_build_ids'), list) and profile['firmware_build_ids']
            and all(text(v) for v in profile['firmware_build_ids']) and len(set(profile['firmware_build_ids'])) == len(profile['firmware_build_ids']), 'e5d_profile_firmware')
    channel = profile.get('channel', {})
    require(channel.get('name') == 'A0' and channel.get('unit') == 'ADC_count'
            and text(channel.get('lead')) and channel['lead'].lower() not in ('unknown', 'unconfirmed', 'ml ii assumed', 'ml ii')
            and text(channel.get('electrode_placement')), 'e5d_profile_channel')
    transfer = profile.get('transfer', {})
    keys = ('adc_offset_count', 'adc_volts_per_count', 'a0_to_module_ratio', 'module_offset_volts', 'analog_gain_v_per_v')
    require(transfer.get('method') == 'affine_chain_v1' and all(number(transfer.get(k)) for k in keys)
            and all(transfer[k] > 0 for k in ('adc_volts_per_count', 'a0_to_module_ratio', 'analog_gain_v_per_v'))
            and 0 <= transfer['adc_offset_count'] <= 1023 and type(transfer.get('polarity')) is int and transfer['polarity'] in (-1, 1), 'e5d_profile_transfer')
    ranges = profile.get('range', {})
    for low, high in (('adc_min', 'adc_max'), ('input_mv_min', 'input_mv_max'), ('module_volts_min', 'module_volts_max')):
        require(number(ranges.get(low)) and number(ranges.get(high)) and ranges[low] < ranges[high], 'e5d_profile_range')
    require(0 <= ranges['adc_min'] < ranges['adc_max'] <= 1023, 'e5d_profile_adc_range')
    quality = profile.get('quality', {})
    require(all(number(quality.get(k)) for k in ('max_gap_ms', 'max_jitter_ms', 'min_fs_hz', 'max_fs_hz', 'max_rail_fraction', 'min_std_mv'))
            and 0 < quality['max_gap_ms'] <= 15 and 0 <= quality['max_jitter_ms'] <= quality['max_gap_ms']
            and 0 < quality['min_fs_hz'] <= quality['max_fs_hz'] <= 360
            and 0 <= quality['max_rail_fraction'] <= .01 and quality['min_std_mv'] > 0, 'e5d_profile_quality')
    response = profile.get('response', {})
    band = response.get('measured_bandwidth_hz', [])
    require(isinstance(band, list) and len(band) == 2 and all(number(v) for v in band)
            and 0 <= band[0] < band[1] < quality['min_fs_hz'] / 2
            and number(response.get('antialias_at_min_nyquist_db')) and response['antialias_at_min_nyquist_db'] > 0
            and text(response.get('phase_description')) and response.get('affine_validated') is True, 'e5d_profile_response')
    characterization = profile.get('characterization', {})
    require(text(characterization.get('date')), 'e5d_profile_characterization')
    try:
        datetime.date.fromisoformat(characterization['date'])
    except ValueError:
        raise ValueError('e5d_profile_date') from None
    require(text(characterization.get('instrument')) and text(characterization.get('operator_ref'))
            and number(characterization.get('uncertainty_mv')) and characterization['uncertainty_mv'] >= 0,
            'e5d_profile_characterization')
    evidence = characterization.get('evidence')
    require(isinstance(evidence, list) and 1 <= len(evidence) <= 32 and all(isinstance(e, dict) and text(e.get('path'))
            and HEX.fullmatch(e.get('sha256', '')) for e in evidence), 'e5d_profile_evidence')
    research = profile.get('research', {})
    require(research.get('admitted') is True and research.get('domain_generalization') == 'not_evaluated'
            and research.get('preparations') == PREPARATIONS, 'e5d_profile_four_expert_review')
    return profile


def source_descriptor(source):
    identity = source.get('identity', {})
    return {**{key: source.get(key) for key in SOURCE_KEYS},
            'source_type': source.get('source_type', identity.get('source_type')),
            'device_identity': source.get('device_identity', identity.get('device_identity', {}))}


def read_admission(root, source, *, registry_path=None, registry_sha256=None):
    from .e5c_worker import read_pinned, strict_json
    path = registry_path if registry_path is not None else os.environ.get('E5D_DEVICE_REGISTRY')
    checksum = registry_sha256 if registry_sha256 is not None else os.environ.get('E5D_DEVICE_REGISTRY_SHA256')
    require(path is not None and checksum is not None, 'e5d_uncalibrated')
    require(isinstance(path, str) and path.startswith('private/') and HEX.fullmatch(checksum), 'e5d_registry_configuration')
    registry = strict_json(read_pinned(root, path, checksum, 1024 * 1024))
    require(registry.get('schema') == 'e5d_physical_registry/1' and isinstance(registry.get('profiles'), list)
            and isinstance(registry.get('bindings'), list) and len(registry['profiles']) <= 64 and len(registry['bindings']) <= 1024, 'e5d_registry_schema')
    require(len({p.get('id') for p in registry['profiles']}) == len(registry['profiles']), 'e5d_duplicate_profiles')
    descriptor = source_descriptor(source)
    require(descriptor['source_type'] in ('live', 'capture_replay')
            and all(text(descriptor.get(k)) for k in SOURCE_KEYS), 'e5d_source_identity')
    device = descriptor['device_identity']
    require(isinstance(device, dict) and set(device) == set(DEVICE_KEYS) and all(text(device.get(k)) for k in DEVICE_KEYS[:3]), 'e5d_device_identity')
    if descriptor['source_type'] == 'capture_replay':
        require(isinstance(device.get('capture_sha256'), str) and HEX.fullmatch(device['capture_sha256']), 'e5d_capture_identity')
    else:
        require(device.get('capture_sha256') is None, 'e5d_live_capture_identity')
    matches = [b for b in registry['bindings'] if all(b.get(k) == descriptor[k] for k in SOURCE_KEYS)
               and all(b.get(k) == device.get(k) for k in DEVICE_KEYS)]
    require(len(matches) == 1, 'e5d_source_not_registered' if not matches else 'e5d_ambiguous_source')
    binding = matches[0]
    require(all(type(binding.get(k)) is int for k in ('start_tick', 'end_tick', 'grid_origin_tick'))
            and 0 <= binding['grid_origin_tick'] <= binding['start_tick'] < binding['end_tick'] <= 2**53 - 1, 'e5d_binding_support')
    candidates = [p for p in registry['profiles'] if p.get('id') == binding.get('profile_id')]
    require(len(candidates) == 1, 'e5d_profile_not_registered')
    entry = candidates[0]
    require(isinstance(entry.get('path'), str) and entry['path'].startswith('private/')
            and HEX.fullmatch(entry.get('sha256', '')), 'e5d_profile_path')
    profile = validate_profile(strict_json(read_pinned(root, entry['path'], entry['sha256'], 512 * 1024)))
    require(profile['id'] == entry['id'] and profile['hardware_id'] == binding.get('hardware_id')
            and profile['hardware_revision'] == binding.get('hardware_revision')
            and device['firmware_build_id'] in profile['firmware_build_ids'], 'e5d_hardware_or_firmware_mismatch')
    for evidence in profile['characterization']['evidence']:
        require(evidence['path'].startswith('private/'), 'e5d_evidence_path')
        read_pinned(root, evidence['path'], evidence['sha256'], 8 * 1024 * 1024)
    policy_document = {'schema': 'e5d_device_policy/1', 'base_policy_sha256': BASE_POLICY_SHA256,
                       'registry_sha256': checksum, 'profile_sha256': entry['sha256'], 'adapter_version': ADAPTER_VERSION}
    return {'profile': profile, 'binding': binding, 'registry_path': path, 'registry_sha256': checksum,
            'profile_sha256': entry['sha256'], 'policy_id': POLICY_ID, 'policy_sha256': digest(policy_document),
            'policy_document': policy_document}


def original_hash(window):
    """Canonical original samples+guards; no transport/session or rounded floats."""
    return digest({key: window.get(key) for key in ('samples', 'left_context', 'right_context')})


def _array(values, name):
    require(isinstance(values, list) and values and all(number(v) for v in values), 'e5d_invalid_' + name)
    array = np.asarray(values, dtype=np.float64)
    require(array.ndim == 1 and np.isfinite(array).all(), 'e5d_invalid_' + name)
    return array


def adapt_window(window, admission):
    """Exact half-open 10 s physical support, optionally bracketed by original guards.

    Linear first-order interpolation is deterministic and adds no information.
    No downsampling, edge hold, missing-index repair or gap filling is permitted.
    Analog antialias characterization is a required registry admission artifact.
    """
    from .e5c_worker import reject_targets, BINDING
    reject_targets(window)
    profile, authorized = admission['profile'], admission['binding']
    source = source_descriptor(window)
    require(all(source.get(k) == authorized.get(k) for k in SOURCE_KEYS)
            and all(source['device_identity'].get(k) == authorized.get(k) for k in DEVICE_KEYS), 'e5d_window_identity')
    require(window.get('contract_version') == 'ecg_signal_inference/1.0.0'
            and all(text(window.get(k)) for k in BINDING if k not in ('start_tick', 'end_tick')), 'e5d_window_contract')
    start, end = window.get('start_tick'), window.get('end_tick')
    require(type(start) is int and type(end) is int and end - start == 10000
            and 0 <= authorized['start_tick'] <= start < end <= authorized['end_tick'] <= 2**53 - 1
            and (start - authorized['grid_origin_tick']) % 10000 == 0, 'e5d_support')
    timebase, channel = window.get('timebase', {}), window.get('channel', {})
    require(timebase.get('ticks_per_second') == 1000 and timebase.get('clock_id') == authorized['clock_id']
            and timebase.get('grid_origin_tick') == authorized['grid_origin_tick']
            and timebase.get('uniform_period_ticks') is None and timebase.get('timestamp_origin') == 'source_observed'
            and timebase.get('resolution_ticks') == 1
            and channel.get('name') == 'A0' and channel.get('channel_id') == window['channel_ref']
            and channel.get('unit') == 'ADC_count', 'e5d_original_adc_timebase')
    policy = window.get('window_policy', {})
    require(window.get('temporal_policy_ref') == TEMPORAL_POLICY and window.get('decision_time') == end
            and window.get('identity', {}).get('source_id') == window['source_ref'], 'e5d_original_identity')
    expected_window_id = 'e5d-device-window:sha256:' + digest([window[k] for k in
        ('source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick', 'temporal_policy_ref')])
    require(window['window_id'] == expected_window_id, 'e5d_window_id')
    require(policy.get('duration_ticks') == policy.get('stride_ticks') == 10000
            and policy.get('temporal_policy_ref') == TEMPORAL_POLICY and policy.get('ticks_per_second') == 1000
            and policy.get('clock_id') == window['clock_id'] and policy.get('signal_epoch_id') == window['signal_epoch_id']
            and policy.get('grid_origin_tick') == authorized['grid_origin_tick']
            and policy.get('first_decision_tick') == authorized['grid_origin_tick'] + 10000
            and all(policy.get(k) == 0 for k in ('context_before_ticks', 'context_after_ticks', 'warmup_ticks')), 'e5d_cadence')
    unsigned_policy = {key: value for key, value in policy.items() if key not in ('sha256', 'ref')}
    require(policy.get('sha256') == digest(unsigned_policy) and policy.get('ref') == window.get('window_policy_ref')
            and policy['ref'] == f"{policy.get('window_policy_id')}/{policy.get('revision')}/sha256:{policy['sha256']}", 'e5d_window_policy_hash')
    require(window.get('preparation_ref') is None and window.get('representation_ref') is None, 'e5d_requires_raw')
    require(window.get('availability') == 'ready' and window.get('technical_quality', {}).get('status') == 'pass'
            and window.get('continuity_events') == [] and window.get('lead_off', False) is False, 'e5d_input_quality')
    require(type(window.get('data_complete_until_tick')) is int and end <= window['data_complete_until_tick'] <= 2**53 - 1, 'e5d_window_not_closed')
    samples = window.get('samples', {})
    raw, ticks, indices = (_array(samples.get(k), k) for k in ('values', 'time_ticks', 'source_indices'))
    require(len(raw) == len(ticks) == len(indices) and 2 <= len(raw) <= 5000 and np.array_equal(raw, window.get('X'))
            and window.get('raw_sample_count') == window.get('prepared_sample_count') == len(raw), 'e5d_samples_alignment')
    require(np.all(ticks == np.floor(ticks)) and np.all(indices == np.floor(indices))
            and np.all(raw == np.floor(raw)) and np.all(indices >= 0) and np.all(indices <= 2**53 - 1)
            and np.all(ticks >= start) and np.all(ticks < end), 'e5d_original_samples')
    interior_count = len(raw)
    for side in ('left', 'right'):
        guard = window.get(side + '_context')
        if guard is None:
            continue
        require(isinstance(guard, dict) and all(guard.get(k) == window.get(k)
                for k in ('source_ref', 'signal_epoch_id', 'clock_id')), 'e5d_guard_identity')
        require(all(type(guard.get(k)) is int and 0 <= guard[k] <= 2**53 - 1
                    for k in ('time_tick', 'source_index', 'value')), 'e5d_guard_original')
        require(guard['time_tick'] < start if side == 'left' else guard['time_tick'] >= end, 'e5d_guard_support')
        if side == 'left':
            raw, ticks, indices = (np.r_[guard[k], arr] for k, arr in zip(('value', 'time_tick', 'source_index'), (raw, ticks, indices)))
        else:
            raw, ticks, indices = (np.r_[arr, guard[k]] for k, arr in zip(('value', 'time_tick', 'source_index'), (raw, ticks, indices)))
    dt = np.diff(ticks)
    require(np.all(dt > 0), 'e5d_clock_regression')
    require(np.all(np.diff(indices) == 1), 'e5d_lost_samples')
    quality, limits, transform = profile['quality'], profile['range'], profile['transfer']
    require(float(dt.max()) <= quality['max_gap_ms'], 'e5d_time_gap')
    rate = (len(ticks) - 1) * 1000 / (ticks[-1] - ticks[0])
    require(quality['min_fs_hz'] <= rate <= quality['max_fs_hz'] <= 360, 'e5d_observed_rate')
    jitter = float(np.max(np.abs(dt - np.median(dt))))
    require(jitter <= quality['max_jitter_ms'], 'e5d_jitter')
    require(np.all((raw >= limits['adc_min']) & (raw <= limits['adc_max'])), 'e5d_adc_outside_characterized_range')
    rails = float(np.mean((raw <= 0) | (raw >= 1023)))
    require(rails <= quality['max_rail_fraction'] and (rails == 0 or rails < .01), 'e5d_digital_saturation')
    module = (raw - transform['adc_offset_count']) * transform['adc_volts_per_count'] * transform['a0_to_module_ratio']
    require(np.all((module >= limits['module_volts_min']) & (module <= limits['module_volts_max'])), 'e5d_analog_saturation')
    physical = transform['polarity'] * 1000 * (module - transform['module_offset_volts']) / transform['analog_gain_v_per_v']
    require(np.isfinite(physical).all() and np.all((physical >= limits['input_mv_min']) & (physical <= limits['input_mv_max'])), 'e5d_physical_amplitude')
    require(float(np.std(physical[(ticks >= start) & (ticks < end)])) > quality['min_std_mv'], 'e5d_constant_signal')
    grid = start + np.arange(3600, dtype=np.float64) * (1000 / 360)
    require(ticks[0] <= grid[0] and ticks[-1] >= grid[-1], 'e5d_extrapolation_forbidden')
    mv = np.interp(grid, ticks, physical)
    mv.setflags(write=False)
    metadata = {'adapter_version': ADAPTER_VERSION, 'policy_id': admission['policy_id'],
        'policy_sha256': admission['policy_sha256'], 'registry_sha256': admission['registry_sha256'],
        'profile_sha256': admission['profile_sha256'], 'physical_profile_id': profile['id'],
        'source_type': source['source_type'], 'source_ref': window['source_ref'], 'signal_epoch_id': window['signal_epoch_id'],
        'clock_id': window['clock_id'], 'channel_ref': window['channel_ref'], 'hardware_id': profile['hardware_id'],
        'hardware_revision': profile['hardware_revision'], 'start_tick': start, 'end_tick': end, 'ticks_per_second': 1000,
        'lead': profile['channel']['lead'], 'unit': 'mV', 'raw_preserved': True, 'annotations_read': False,
        'raw_sha256': original_hash(window), 'physical_grid_sha256': hashlib.sha256(mv.astype('<f8').tobytes()).hexdigest(),
        'raw_sample_count': interior_count, 'guard_samples': len(raw) - interior_count, 'observed_rate_hz': float(rate),
        'max_gap_ms': float(dt.max()), 'max_jitter_ms': jitter, 'digital_rail_fraction': rails,
        'derived_samples': 3600, 'derived_grid_hz': 360, 'resampling': 'linear_original_brackets_no_extrapolation',
        'up_sampling_recovers_missing_information': False, 'downsampling_supported': False,
        'domain_generalization': 'not_evaluated', 'admission': 'technically_compatible'}
    return mv, metadata
