"""Artificial arithmetic/security fixtures; no ECG/checkpoint reads or clinical claims."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import subprocess
import unittest
from unittest.mock import patch

import numpy as np

from rhythm import e5d_device as adapter
from rhythm.e5c_committee import digest
from rhythm.e5c_worker import CommitteeResident
from rhythm.own_preparation import prepare_mitbih, prepare_adc


def profile():
    # Fictional bench transfer for exact arithmetic tests only, never exported.
    return {'schema': 'e5d_physical_profile/1', 'id': 'artificial-bench', 'fixture': True,
        'state': 'research_admitted', 'hardware_id': 'synthetic-hardware', 'hardware_revision': 'test1',
        'firmware_build_ids': ['artificial-fw'],
        'channel': {'name': 'A0', 'unit': 'ADC_count', 'lead': 'test differential', 'electrode_placement': 'isolated synthetic bench'},
        'transfer': {'method': 'affine_chain_v1', 'adc_offset_count': 0, 'adc_volts_per_count': .001,
            'a0_to_module_ratio': 1, 'module_offset_volts': .512, 'analog_gain_v_per_v': 100, 'polarity': 1},
        'range': {'adc_min': 1, 'adc_max': 1022, 'input_mv_min': -5.2, 'input_mv_max': 5.2,
                  'module_volts_min': .001, 'module_volts_max': 1.022},
        'quality': {'max_gap_ms': 15, 'max_jitter_ms': 2, 'min_fs_hz': 180, 'max_fs_hz': 210,
                    'max_rail_fraction': 0, 'min_std_mv': .00001},
        'response': {'measured_bandwidth_hz': [.5, 40], 'antialias_at_min_nyquist_db': 40,
                     'phase_description': 'artificial bench fixture, not actual measurement', 'affine_validated': True},
        'characterization': {'date': '2026-11-10', 'instrument': 'artificial unit test', 'operator_ref': 'test',
              'uncertainty_mv': .01, 'evidence': [{'path': 'private/e5d-test/evidence.txt', 'sha256': 'a' * 64}]},
        'research': {'admitted': True, 'domain_generalization': 'not_evaluated', 'preparations': adapter.PREPARATIONS.copy()}}


def window(source_type='capture_replay', period=5):
    ticks = list(range(0, 10000, period))
    values = [512 + int(60 * np.sin(t / 100)) for t in ticks]
    identity = {'device_id': 'synthetic-device', 'device_session_id': 'synthetic-epoch',
                'firmware_build_id': 'artificial-fw', 'capture_sha256': 'b' * 64 if source_type == 'capture_replay' else None}
    result = {'contract_version': 'ecg_signal_inference/1.0.0', 'execution_id': 'execution-test', 'window_id': 'window-test',
        'source_ref': 'synthetic-source', 'signal_epoch_id': 'synthetic-epoch', 'clock_id': 'synthetic-clock',
        'channel_ref': 'synthetic-source:A0', 'start_tick': 0, 'end_tick': 10000, 'data_complete_until_tick': 10000,
        'window_policy_ref': 'synthetic-window', 'temporal_policy_ref': 'synthetic-10-10',
        'window_policy': {'duration_ticks': 10000, 'stride_ticks': 10000},
        'identity': {'source_type': source_type, 'source_id': 'synthetic-source'}, 'device_identity': identity,
        'timebase': {'clock_id': 'synthetic-clock', 'ticks_per_second': 1000, 'grid_origin_tick': 0, 'uniform_period_ticks': None, 'timestamp_origin': 'source_observed', 'resolution_ticks': 1},
        'channel': {'channel_id': 'synthetic-source:A0', 'name': 'A0', 'unit': 'ADC_count'},
        'availability': 'ready', 'technical_quality': {'status': 'pass'}, 'continuity_events': [],
        'samples': {'values': values, 'time_ticks': ticks, 'source_indices': list(range(len(ticks)))},
        'X': values.copy(), 'raw_sample_count': len(ticks), 'prepared_sample_count': len(ticks), 'preparation_ref': None, 'representation_ref': None,
        'right_context': {'value': 512 + int(60 * np.sin(10000 / 100)), 'time_tick': 10000,
              'source_index': len(ticks), 'source_ref': 'synthetic-source', 'signal_epoch_id': 'synthetic-epoch', 'clock_id': 'synthetic-clock'}}
    result['temporal_policy_ref'] = adapter.TEMPORAL_POLICY
    result['decision_time'] = result['end_tick']
    policy = {'window_policy_id': 'synthetic', 'revision': '1', 'duration_ticks': 10000, 'stride_ticks': 10000,
        'temporal_policy_ref': adapter.TEMPORAL_POLICY, 'ticks_per_second': 1000, 'clock_id': result['clock_id'],
        'signal_epoch_id': result['signal_epoch_id'], 'grid_origin_tick': 0, 'first_decision_tick': 10000,
        'context_before_ticks': 0, 'context_after_ticks': 0, 'warmup_ticks': 0}
    policy['sha256'] = digest(policy); policy['ref'] = 'synthetic/1/sha256:' + policy['sha256']
    result['window_policy'] = policy; result['window_policy_ref'] = policy['ref']
    result['window_id'] = 'e5d-device-window:sha256:' + digest([result[k] for k in
        ('source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick', 'temporal_policy_ref')])
    return result


def admission(w=None):
    w = window() if w is None else w
    source = adapter.source_descriptor(w)
    binding = {**{k: source[k] for k in adapter.SOURCE_KEYS}, **source['device_identity'],
               'hardware_id': 'synthetic-hardware', 'hardware_revision': 'test1', 'profile_id': 'artificial-bench',
               'start_tick': 0, 'end_tick': 100000, 'grid_origin_tick': 0}
    return {'profile': adapter.validate_profile(profile(), fixture=True), 'binding': binding,
            'registry_sha256': 'c' * 64, 'profile_sha256': 'd' * 64, 'policy_id': adapter.POLICY_ID, 'policy_sha256': 'e' * 64}


class ProfileTests(unittest.TestCase):
    def test_artificial_profile_requires_explicit_fixture_mode(self):
        self.assertEqual(adapter.validate_profile(profile(), fixture=True)['id'], 'artificial-bench')
        with self.assertRaisesRegex(ValueError, 'not_admitted'):
            adapter.validate_profile(profile())

    def test_incomplete_and_pending_profiles_rejected(self):
        for key in ('transfer', 'range', 'quality', 'response', 'characterization', 'research'):
            p = profile(); del p[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                adapter.validate_profile(p, fixture=True)
        p = profile(); p['state'] = 'calibration_pending'
        with self.assertRaisesRegex(ValueError, 'not_admitted'):
            adapter.validate_profile(p, fixture=True)

    def test_invalid_gain_polarity_and_bandwidth_rejected(self):
        for group, key, value in [('transfer', 'analog_gain_v_per_v', 0), ('transfer', 'polarity', True),
                                  ('transfer', 'adc_volts_per_count', float('nan')),
                                  ('response', 'measured_bandwidth_hz', [.5, 120])]:
            p = profile(); p[group][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                adapter.validate_profile(p, fixture=True)

    def test_downsampling_profile_rejected(self):
        p = profile(); p['quality']['max_fs_hz'] = 400
        with self.assertRaisesRegex(ValueError, 'quality'):
            adapter.validate_profile(p, fixture=True)

    def test_missing_registry_is_uncalibrated_without_loading(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaisesRegex(ValueError, 'uncalibrated'):
            adapter.read_admission('/tmp', window())

    def test_registry_profile_evidence_hashes_and_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); target = root / 'private/e5d-test'; target.mkdir(parents=True)
            evidence = target / 'evidence.txt'; evidence.write_text('ARTIFICIAL UNIT TEST ONLY')
            p = profile(); p['fixture'] = False
            p['characterization']['evidence'][0]['sha256'] = hashlib.sha256(evidence.read_bytes()).hexdigest()
            raw = json.dumps(p).encode(); (target / 'profile.json').write_bytes(raw)
            entry = {'id': p['id'], 'path': 'private/e5d-test/profile.json', 'sha256': hashlib.sha256(raw).hexdigest()}
            registry = {'schema': 'e5d_physical_registry/1', 'profiles': [entry], 'bindings': [admission()['binding']]}
            content = json.dumps(registry).encode(); (target / 'registry.json').write_bytes(content)
            kwargs = {'registry_path': 'private/e5d-test/registry.json', 'registry_sha256': hashlib.sha256(content).hexdigest()}
            self.assertEqual(adapter.read_admission(root, window(), **kwargs)['policy_id'], adapter.POLICY_ID)
            w = window(); w['device_identity']['firmware_build_id'] = 'other-firmware'
            with self.assertRaisesRegex(ValueError, 'not_registered'):
                adapter.read_admission(root, w, **kwargs)
            evidence.write_text('altered')
            with self.assertRaisesRegex(ValueError, 'artifact_hash'):
                adapter.read_admission(root, window(), **kwargs)


class AdaptationTests(unittest.TestCase):
    def setUp(self):
        self.w = window(); self.a = admission(self.w)

    def adapt(self):
        return adapter.adapt_window(self.w, self.a)

    def test_exact_affine_grid_shape_and_raw_immutable(self):
        original = copy.deepcopy(self.w)
        mv, receipt = self.adapt()
        self.assertEqual(mv.shape, (3600,))
        self.assertEqual(mv.dtype, np.float64)
        self.assertFalse(mv.flags.writeable)
        np.testing.assert_allclose(mv[::9], (np.asarray(self.w['X'])[::5] - 512) / 100, atol=1e-14)
        self.assertEqual(self.w, original)
        self.assertEqual(receipt['guard_samples'], 1)
        self.assertEqual(receipt['observed_rate_hz'], 200)
        self.assertEqual(receipt['end_tick'], 10000)

    def test_csv_directo_mathematical_parity(self):
        mv, r = self.adapt()
        live = window('live'); other, q = adapter.adapt_window(live, admission(live))
        np.testing.assert_array_equal(mv, other)
        self.assertEqual(r['raw_sha256'], q['raw_sha256'])
        self.assertEqual(r['physical_grid_sha256'], q['physical_grid_sha256'])
        self.assertNotEqual(r['source_type'], q['source_type'])

    def test_repeated_preparation_exact_hash(self):
        first, a = self.adapt(); second, b = self.adapt()
        np.testing.assert_array_equal(first, second); self.assertEqual(a, b)

    def test_polarity_is_physical_not_guessed(self):
        first, _ = self.adapt(); self.a['profile']['transfer']['polarity'] = -1
        second, _ = self.adapt(); np.testing.assert_array_equal(first, -second)

    def test_no_extrapolation_without_actual_successor(self):
        del self.w['right_context']
        with self.assertRaisesRegex(ValueError, 'extrapolation'):
            self.adapt()

    def test_guard_identity_and_contiguity_rejected(self):
        for key, value, code in [('source_ref', 'foreign', 'identity'), ('source_index', 2002, 'lost_samples'),
                                 ('time_tick', 10030, 'time_gap')]:
            w = copy.deepcopy(self.w); w['right_context'][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, code):
                adapter.adapt_window(w, self.a)

    def test_missing_indices_and_clock_regression(self):
        for key, index, value, code in [('source_indices', 10, 12, 'lost_samples'), ('time_ticks', 10, 45, 'clock_regression')]:
            w = copy.deepcopy(self.w); w['samples'][key][index] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, code):
                adapter.adapt_window(w, self.a)

    def test_rate_and_jitter_are_measured(self):
        self.a['profile']['quality']['max_fs_hz'] = 190
        with self.assertRaisesRegex(ValueError, 'observed_rate'):
            self.adapt()
        self.a['profile']['quality']['max_fs_hz'] = 210
        self.w['samples']['time_ticks'][10] += 3
        with self.assertRaisesRegex(ValueError, 'jitter'):
            self.adapt()

    def test_constant_saturation_and_nonfinite_rejected(self):
        for value, code in [(512, 'constant'), (0, 'range'), (float('nan'), 'invalid')]:
            w = copy.deepcopy(self.w); w['samples']['values'] = [value] * len(w['X']); w['X'] = w['samples']['values'].copy()
            w['right_context']['value'] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, code):
                adapter.adapt_window(w, self.a)

    def test_guard_variation_cannot_disguise_constant_interior(self):
        self.w['samples']['values'] = [512] * len(self.w['X'])
        self.w['X'] = self.w['samples']['values'].copy()
        self.w['right_context']['value'] = 550
        with self.assertRaisesRegex(ValueError, 'constant_signal'):
            self.adapt()

    def test_analog_and_physical_ranges_enforced(self):
        self.a['profile']['range']['module_volts_max'] = .55
        with self.assertRaisesRegex(ValueError, 'analog_saturation'):
            self.adapt()
        self.a['profile']['range']['module_volts_max'] = 1.022
        self.a['profile']['range']['input_mv_max'] = .1
        with self.assertRaisesRegex(ValueError, 'physical_amplitude'):
            self.adapt()

    def test_incomplete_eof_never_filled(self):
        self.w['data_complete_until_tick'] = 9995
        with self.assertRaisesRegex(ValueError, 'not_closed'):
            self.adapt()

    def test_reference_labels_are_not_input(self):
        self.w['expected'] = 'N'
        with self.assertRaisesRegex(ValueError, 'reference_is_not_input'):
            self.adapt()

    def test_raw_projection_and_visual_filter_rejected(self):
        self.w['X'][10] += .1
        with self.assertRaisesRegex(ValueError, 'alignment'):
            self.adapt()
        self.w['X'] = self.w['samples']['values'].copy(); self.w['preparation_ref'] = 'canvas-filter'
        with self.assertRaisesRegex(ValueError, 'requires_raw'):
            self.adapt()

    def test_boolean_values_and_fractional_adc_rejected(self):
        for value in (True, 512.5):
            w = copy.deepcopy(self.w); w['X'][0] = w['samples']['values'][0] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                adapter.adapt_window(w, self.a)

    def test_profile_or_epoch_cannot_be_changed_by_frontend(self):
        self.w['signal_epoch_id'] = 'foreign'
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.adapt()

    def test_original_c1_c2_preparation_and_fcn_tcn_differences(self):
        mv, receipt = self.adapt()
        resident = CommitteeResident.__new__(CommitteeResident); resident.np = np
        resident.normalizer = {'method': 'train_global_zscore_v1', 'mu': -.40324062358276647,
            'sigma': .4438291238219716, 'epsilon': 1e-8, 'n': 3600, 'window_count': 1,
            'window_samples': 3600, 'ddof': 0, 'dtype_accumulation': 'float64', 'dtype_output': 'float32'}
        resident.policy = {'normalizer_path': 'synthetic', 'model_metadata_hashes': {'synthetic': 'a' * 64}}
        arrays, metadata = resident.prepare(mv, self.w, receipt)
        own = prepare_mitbih(mv)
        np.testing.assert_array_equal(arrays['own'][0], own.tensor)
        np.testing.assert_array_equal(arrays['TCN'][0, :, 0], mv.astype('float32'))
        self.assertFalse(np.array_equal(arrays['FCN_42'], arrays['own']))
        for name, array in arrays.items():
            self.assertEqual(array.shape, (1, 3600, 1)); self.assertEqual(array.dtype, np.float32)
            self.assertEqual(metadata[name]['tensor_sha256'], hashlib.sha256(array.astype('<f4').tobytes()).hexdigest())

    def test_prior_adc_path_differs_at_right_edge_and_units(self):
        mv, _ = self.adapt()
        previous = prepare_adc(self.w['X'], self.w['samples']['time_ticks'], self.w['samples']['source_indices'],
            window_start_tick=0, grid_origin_tick=0, source_id='test', signal_epoch_id='epoch', clock_id='clock', data_complete_until_tick=10000)
        # Older single-model ADC path explicitly holds its last observation;
        # E5-D uses a real successor, so tensor hashes need not be identical.
        self.assertNotEqual(previous.tensor_sha256, prepare_mitbih(mv).tensor_sha256)


class NodePythonParityTests(unittest.TestCase):
    def test_projected_node_csv_and_live_reach_same_math_with_distinct_provenance(self):
        script = r"""
const F = require('./backend/test/fixtures/expertDeviceFixture');
const {projectDeviceWindow,normalizeDeviceScope,deviceSupportHash} = require('./backend/src/research/expertDeviceContract');
const {devicePolicy} = require('./backend/src/research/expertDeviceRegistry');
const result = ['capture_replay','live'].map(type => {
  const source=F.scope(type),fixture=F.registryFixture({source}),a=fixture.authority.resolve(source),p=devicePolicy(F.basePolicy(),a);
  const window=projectDeviceWindow(F.windowAt(0,source),normalizeDeviceScope(source,a));
  return {window,profile:fixture.p,binding:a.binding,registry_sha256:a.registry_sha256,profile_sha256:a.profile_sha256,
    policy_id:p.id,policy_sha256:p.sha256,raw_sha256:deviceSupportHash(window)};
});
process.stdout.write(JSON.stringify(result));
"""
        repo = Path(__file__).resolve().parents[2]
        completed = subprocess.run(['node', '-e', script], cwd=repo, text=True, capture_output=True, check=True, timeout=30)
        sources = json.loads(completed.stdout)
        grids = []
        for source in sources:
            source['profile'] = adapter.validate_profile(source['profile'], fixture=True)
            physical, receipt = adapter.adapt_window(source['window'], source)
            self.assertEqual(receipt['raw_sha256'], source['raw_sha256'])
            self.assertEqual(source['policy_sha256'], digest({'schema': 'e5d_device_policy/1',
                'base_policy_sha256': adapter.BASE_POLICY_SHA256, 'registry_sha256': source['registry_sha256'],
                'profile_sha256': source['profile_sha256'], 'adapter_version': adapter.ADAPTER_VERSION}))
            grids.append((physical, receipt))
        np.testing.assert_array_equal(grids[0][0], grids[1][0])
        self.assertEqual(grids[0][1]['physical_grid_sha256'], grids[1][1]['physical_grid_sha256'])
        self.assertNotEqual(grids[0][1]['raw_sha256'], grids[1][1]['raw_sha256'])
        self.assertNotEqual(grids[0][1]['source_ref'], grids[1][1]['source_ref'])


if __name__ == '__main__':
    unittest.main()
