"""#127 B0: integración spawn con señales/modelos de software fabricados.

Todos los permisos, reservas y archivos se construyen en TemporaryDirectory.
No se leen ECG ni modelos históricos; tampoco se crea autorización operativa.
"""
from contextlib import ExitStack
from copy import deepcopy
from functools import partial
import io
import json
import multiprocessing
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/rhythm'))
import classical_g2_data as data
import classical_g2_experiment as runner
import classical_g2_models as models
import classical_g2_workflow as workflow
from evaluation_guards import digest_json, sha256_file
from g2_features import extract_g2
from test_classical_g2_experiment import IntegratedRunnerTests


INTEGRAL = 'integral_costs_v1.json'
FAILURE = 'integral_cost_failure_v1.json'


def _journal(root, value):
    with (Path(root) / 'fabricated_worker_calls.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(json.dumps(value, sort_keys=True) + '\n')


def phase_b_fixture_worker(directory, root, family, kind, seal_sha, *, metadata, fault):
    """Importable por spawn; inyecta únicamente autoridades de /tmp en el hijo."""
    import fcn_data
    if (multiprocessing.get_start_method() != 'spawn'
            or getattr(sys, '_issue127_spawn_protection_active', False) is not True):
        raise AssertionError('Fixture B0 requiere spawn protegido desde bootstrap')
    root = Path(root)
    source_fit = models.fit_model
    source_integral = runner.measure_integral_costs

    def fit(family_name, X, y, X_validation=None, y_validation=None, *, technical=False):
        _journal(root, {'stage':'fit', 'kind':kind, 'family':family_name,
                        'technical':technical, 'rows':len(X)})
        return source_fit(family_name, X, y, X_validation, y_validation, technical=technical)

    def integral(root_path, family_name, model, **kwargs):
        ledger = runner.context(root_path, family_name)[3]
        state = workflow.attempt_state(ledger, runner.attempt_id(family_name, 'fit'))['state']
        _journal(root, {'stage':'integral', 'kind':kind, 'family':family_name, 'state':state,
                        'start_method':multiprocessing.get_start_method(), 'pid':workflow.os.getpid()})
        if state != 'STARTED' or kind != 'fit':
            raise AssertionError('Integral fuera del mismo fit STARTED')
        if fault == 'crash_after_fit':
            raise RuntimeError('fabricated crash after fit before integral persistence')
        if fault == 'abrupt_exit':
            # Intencionalmente no atraviesa el except del worker: simula muerte
            # real del proceso tras conservar pesos/métricas/costes parciales.
            workflow.os._exit(7)
        if fault == 'reload':
            path = Path(directory) / 'reload.json'
            value = runner.read_json(path)
            value['classes_identical'] = False
            path.write_text(json.dumps(value), encoding='utf-8')
        with ExitStack() as stack:
            if fault == 'reader':
                stack.enter_context(patch.object(fcn_data, 'load_amplitudes',
                                    side_effect=OSError('fabricated integral reader failure')))
            if fault == 'g2':
                original_reader = data.read_g2

                def drift(*args, **options):
                    X, y, rows = original_reader(*args, **options)
                    X = np.array(X, copy=True)
                    X[:, 0] += 1.0
                    return X, y, rows

                stack.enter_context(patch.object(data, 'read_g2', side_effect=drift))
            return source_integral(root_path, family_name, model, **kwargs)

    with ExitStack() as stack:
        stack.enter_context(patch.object(data, 'load_metadata', return_value=metadata))
        stack.enter_context(patch.object(fcn_data, 'load_metadata',
                            return_value=(metadata['contract'], metadata['indices'])))
        stack.enter_context(patch.object(models, 'fit_model', side_effect=fit))
        stack.enter_context(patch.object(runner, 'measure_integral_costs', side_effect=integral))
        return runner.scientific_worker(directory, root, family, kind, seal_sha)


class PhaseBSpawnTests(unittest.TestCase):
    def setUp(self):
        # Composición: no heredar los tests H11 ni sus mocks de aislamiento.
        self.base = IntegratedRunnerTests('test_prepare_fit_before_smoke_keeps_fictional_ledger_unchanged')
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.root, self.metadata, self.ledger = self.base.root, self.base.metadata, self.base.ledger
        self._fabricate_resident_signals_and_g2()
        self._refresh_fixture_authorities()
        self.auth_before = (self.root / runner.AUTHORIZATION).read_bytes()
        self.initial_ledger = self.ledger.path.read_bytes()

    def _fabricate_resident_signals_and_g2(self):
        import fcn_data
        rows = self.metadata['indices']['validation']
        records, artifacts, features = [], {}, []
        counters, windows = {}, {}
        base = np.linspace(-.2, .3, 3600, dtype=np.float64)
        for i, row in enumerate(rows):
            rid = row['record_id']
            offset = counters.get(rid, 0)
            counters[rid] = offset + 1
            row.update(start_sample=offset * 3600, end_sample=(offset + 1) * 3600,
                       clock_id=f'mitbih_original/1.0.0/{rid}/epoch_0', duration_s=10,
                       fs_hz=360, channel_name='MLII', units='mV', complete=True,
                       eligible=True, reference_purity=1.0,
                       pure_label='(AFIB' if row['target_class'] else '(N')
            values = base * (1 + (i % 17) / 100) + (i % 7) / 1000
            windows.setdefault(rid, []).append(values)
            features.append(extract_g2(values))
        for rid, portions in windows.items():
            path = self.root / fcn_data.SIGNAL_BASE / f'signals/{rid}.npy'
            path.parent.mkdir(parents=True, exist_ok=True)
            buffer = io.BytesIO()
            np.save(buffer, np.concatenate(portions))
            path.write_bytes(buffer.getvalue())
            records.append({'record_id':rid, 'group_id':f'mitdb_subject_{rid}', 'split':'validation',
                            'fs_hz':360, 'channel':{'name':'MLII', 'units':'mV'},
                            'samples_per_channel':len(portions) * 3600})
            artifacts[f'signals/{rid}.npy'] = sha256_file(path)
        path = self.root / fcn_data.BUILD_MANIFEST
        path.parent.mkdir(parents=True, exist_ok=True)
        runner.create_json(path, {'records':records, 'artifacts':artifacts})
        self.metadata['contract']['source_refs'] = {fcn_data.BUILD_MANIFEST:sha256_file(path)}
        for split, split_rows in self.metadata['indices'].items():
            self.metadata['contract']['development_partitions'][split]['groups'] = sorted(
                {row['group_id'] for row in split_rows})
        path = self.root / f'{data.FEATURE_BASE}/10s_{data.SPLIT_NAMES["validation"]}_X.npy'
        buffer = io.BytesIO()
        np.save(buffer, np.asarray(features, dtype=np.float64))
        path.write_bytes(buffer.getvalue())
        relative = path.relative_to(self.root).as_posix()
        self.metadata['manifest']['artifacts'][relative] = sha256_file(path)
        self.metadata['descriptors']['validation'][relative]['sha256'] = sha256_file(path)

    def _refresh_fixture_authorities(self):
        # Changes precede the first fixture seal. The resulting permission is
        # then immutable across both families and all four fictional attempts.
        copies = ('g2_features', 'signal_preparation', 'fcn_data', 'fcn_costs',
                  'evaluation_guards', 'operational_evaluation', 'attempt_ledger', 'cost_protocol')
        for name in copies:
            relative = f'ml/src/rhythm/{name}.py'
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((runner.ROOT / relative).read_bytes())
        for relative in ('ml/configs/rhythm_v1/g2_features_v1.json',
                         'ml/configs/rhythm_v1/preparacion_perfiles_v1.json'):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((runner.ROOT / relative).read_bytes())
        configs = {}
        for family, relative in runner.CONFIGS.items():
            path = self.root / relative
            value = runner.read_json(path)
            value['data']['array_refs'] = deepcopy(self.metadata['manifest']['artifacts'])
            value['config_hash'] = digest_json({k:v for k,v in value.items() if k != 'config_hash'})
            path.write_text(json.dumps(value), encoding='utf-8')
            configs[family] = value['config_hash']
        manifest_path = self.root / runner.MANIFEST
        manifest = runner.read_json(manifest_path)
        manifest['configs'] = {name:sha256_file(self.root / name) for name in runner.CONFIGS.values()}
        manifest['manifest_hash'] = digest_json({k:v for k,v in manifest.items() if k != 'manifest_hash'})
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
        auth = {'issue':127, 'phase':'B', 'approved':True, 'approved_by':'SOFTWARE_FIXTURE_ONLY',
                'implementation_manifest_hash':manifest['manifest_hash'], 'config_hashes':configs,
                'attempt_ids':[runner.attempt_id(family, kind) for family in runner.CONFIGS for kind in ('smoke', 'fit')],
                'integral_cost_measurement_approved':True,
                'integral_cost_method_hashes':{family:runner.integral_cost_method(self.metadata, family)['method_hash']
                                               for family in runner.CONFIGS}}
        (self.root / runner.AUTHORIZATION).write_text(json.dumps(auth), encoding='utf-8')

    def execute(self, family, kind, *, fault=None):
        worker = partial(phase_b_fixture_worker, metadata=self.metadata, fault=fault)
        with patch.object(data, 'load_metadata', return_value=self.metadata), \
             patch.object(runner, 'scientific_worker', worker):
            return runner.execute(self.root, family, kind)

    def prepare(self, family, kind):
        with patch.object(data, 'load_metadata', return_value=self.metadata):
            return runner.prepare(self.root, family, kind)

    def calls(self):
        path = self.root / 'fabricated_worker_calls.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def directory(self, family='svm', kind='fit'):
        return self.root / runner.REPORTS / runner.attempt_id(family, kind)

    def run_smoke(self, family='svm'):
        self.prepare(family, 'smoke')
        self.assertEqual(self.execute(family, 'smoke')['state'], 'COMPLETED')

    def forbid_recovery(self, stack):
        import joblib
        for owner, name in ((joblib, 'load'), (models, 'fit_model'),
                            (models, 'predict_scores'), (data, 'read_g2')):
            stack.enter_context(patch.object(owner, name, side_effect=AssertionError('Recovery ran ' + name)))
        stack.enter_context(patch.object(runner, 'measure_integral_costs',
                            side_effect=AssertionError('Recovery reran integral inference')))

    def assert_consumed_failure_and_artifacts(self):
        directory = self.directory()
        for name in ('model.joblib', 'diagnostics.json', 'reload.json',
                     'metrics.json', 'predictions.json', 'costs.json', FAILURE):
            self.assertTrue((directory / name).is_file(), name)
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)
        events = self.ledger.read()['events']
        self.assertEqual(events[-1]['state'], 'FAILED')
        self.assertEqual(sum(call['stage'] == 'fit' and call['kind'] == 'fit' for call in self.calls()), 1)
        before, calls = self.ledger.path.read_bytes(), self.calls()
        with ExitStack() as stack:
            self.forbid_recovery(stack)
            result = self.execute('svm', 'fit')
        self.assertEqual(result['state'], 'FAILED')
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(self.calls(), calls)

    def test_same_immutable_authorization_both_families_spawn_integral_started_and_recovery(self):
        methods = runner.read_json(self.root / runner.AUTHORIZATION)['integral_cost_method_hashes']
        self.assertNotEqual(methods['svm'], methods['lightgbm'])
        for family in ('svm', 'lightgbm'):
            self.run_smoke(family)
            self.assertFalse((self.directory(family, 'smoke') / INTEGRAL).exists())
            self.prepare(family, 'fit')
            result = self.execute(family, 'fit')
            self.assertEqual(result['state'], 'COMPLETED')
            directory = self.directory(family)
            self.assertTrue((directory / INTEGRAL).is_file(), 'Worker completed without integral evidence')
            integral, partial_cost = runner.read_json(directory / INTEGRAL), runner.read_json(directory / 'costs.json')
            policy = self.metadata['contract']['cost_policy']
            self.assertEqual(partial_cost['record']['status'], 'PARTIALLY_MEASURED')
            self.assertEqual(partial_cost['model_only_batch1']['scope'], 'MODEL_PLUS_INTRINSIC_TRANSFORM_ONLY')
            self.assertEqual(integral['record']['latency_batch1']['status'], 'MEASURED')
            self.assertEqual([item['window_id'] for item in integral['measurements']], policy['selected_window_ids'])
            self.assertEqual([item['window_id'] for item in integral['warmups']], policy['warmup_window_ids'])
            self.assertEqual(len(integral['warmups']), 10)
            self.assertEqual(len(integral['measurements']), 100)
            before, calls = self.ledger.path.read_bytes(), self.calls()
            with ExitStack() as stack:
                self.forbid_recovery(stack)
                self.assertEqual(self.execute(family, 'fit'), result)
            self.assertEqual(self.ledger.path.read_bytes(), before)
            self.assertEqual(self.calls(), calls)
            self.assertEqual((self.root / runner.AUTHORIZATION).read_bytes(), self.auth_before)
        calls = self.calls()
        self.assertEqual(sum(call['stage'] == 'fit' and call['kind'] == 'fit' for call in calls), 2)
        integral = [call for call in calls if call['stage'] == 'integral']
        self.assertEqual([call['family'] for call in integral], ['svm', 'lightgbm'])
        self.assertTrue(all(call['state'] == 'STARTED' and call['start_method'] == 'spawn' for call in integral))
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 4)

    def test_reader_failure_after_fit_preserves_consumption_without_rerun(self):
        self.run_smoke()
        self.prepare('svm', 'fit')
        self.assertEqual(self.execute('svm', 'fit', fault='reader')['state'], 'FAILED')
        self.assert_consumed_failure_and_artifacts()

    def test_G2_mismatch_after_fit_preserves_consumption_without_rerun(self):
        self.run_smoke()
        self.prepare('svm', 'fit')
        self.assertEqual(self.execute('svm', 'fit', fault='g2')['state'], 'FAILED')
        self.assert_consumed_failure_and_artifacts()

    def test_crash_after_fit_before_integral_persistence_is_consumed(self):
        self.run_smoke()
        self.prepare('svm', 'fit')
        self.assertEqual(self.execute('svm', 'fit', fault='crash_after_fit')['state'], 'FAILED')
        self.assertFalse((self.directory() / INTEGRAL).exists())
        self.assert_consumed_failure_and_artifacts()

    def test_abrupt_worker_exit_after_fit_preserves_artifacts_and_never_retries(self):
        self.run_smoke()
        self.prepare('svm', 'fit')
        result = self.execute('svm', 'fit', fault='abrupt_exit')
        self.assertEqual(result['state'], 'FAILED')
        self.assertEqual(result['reason'], 'WORKER_EXIT_7')
        directory = self.directory()
        for name in ('model.joblib', 'diagnostics.json', 'reload.json',
                     'metrics.json', 'predictions.json', 'costs.json'):
            self.assertTrue((directory / name).is_file(), name)
        self.assertFalse((directory / INTEGRAL).exists())
        self.assertFalse((directory / FAILURE).exists())
        self.assertFalse((directory / 'worker_result.json').exists())
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)
        self.assertEqual(sum(call['stage'] == 'fit' and call['kind'] == 'fit' for call in self.calls()), 1)
        before, calls = self.ledger.path.read_bytes(), self.calls()
        with ExitStack() as stack:
            self.forbid_recovery(stack)
            self.assertEqual(self.execute('svm', 'fit'), result)
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(self.calls(), calls)

    def test_reload_change_before_integral_is_rejected_after_preserving_fit(self):
        self.run_smoke()
        self.prepare('svm', 'fit')
        self.assertEqual(self.execute('svm', 'fit', fault='reload')['state'], 'FAILED')
        self.assert_consumed_failure_and_artifacts()

    def test_absent_authorization_denied_without_reservation(self):
        (self.root / runner.AUTHORIZATION).unlink()
        with self.assertRaises(PermissionError):
            self.prepare('svm', 'smoke')
        self.assertEqual(self.ledger.path.read_bytes(), self.initial_ledger)
        self.assertEqual(self.calls(), [])

    def test_wrong_method_permission_rejected_before_first_seal(self):
        path = self.root / runner.AUTHORIZATION
        auth = runner.read_json(path)
        auth['integral_cost_method_hashes']['svm'] = '0' * 64
        path.write_text(json.dumps(auth), encoding='utf-8')
        with self.assertRaises(PermissionError):
            self.prepare('svm', 'smoke')
        self.assertEqual(self.ledger.path.read_bytes(), self.initial_ledger)
        self.assertEqual(self.calls(), [])

    def test_RAM_preflight_failure_precedes_signal_reads_and_reservations(self):
        import fcn_data
        with patch.object(data, 'load_metadata', return_value=self.metadata), \
             patch.object(workflow.psutil, 'virtual_memory', return_value=SimpleNamespace(available=0)), \
             patch.object(fcn_data, 'load_amplitudes', side_effect=AssertionError('signal reached')):
            with self.assertRaisesRegex(RuntimeError, 'RAM'):
                runner.preflight_integral_inputs(self.root, 'svm')
        self.assertEqual(self.ledger.path.read_bytes(), self.initial_ledger)
        self.assertEqual(self.calls(), [])

    def test_authorization_change_after_first_smoke_blocks_other_family_before_seal(self):
        self.run_smoke()
        path = self.root / runner.AUTHORIZATION
        original = path.read_bytes()
        changed = runner.read_json(path)
        changed['approved_by'] = 'DIFFERENT_FICTIONAL_TEST_OPERATOR'
        alterations = (json.dumps(changed).encode(), original + b'\n')
        before, calls = self.ledger.path.read_bytes(), self.calls()
        for altered in alterations:
            with self.subTest(change='operator' if altered == alterations[0] else 'bytes'):
                path.write_bytes(altered)
                with self.assertRaises(PermissionError):
                    self.prepare('lightgbm', 'smoke')
                self.assertFalse((self.directory('lightgbm', 'smoke') / 'preregistration.json').exists())
                self.assertEqual(self.ledger.path.read_bytes(), before)
                self.assertEqual(self.calls(), calls)
                path.write_bytes(original)

    def test_integral_truncation_rejected_during_readonly_recovery(self):
        self.run_smoke()
        self.prepare('svm', 'fit')
        self.assertEqual(self.execute('svm', 'fit')['state'], 'COMPLETED')
        directory = self.directory()
        (directory / INTEGRAL).write_bytes(b'{"truncated":')
        before = self.ledger.path.read_bytes()
        with ExitStack() as stack:
            self.forbid_recovery(stack)
            with self.assertRaises(ValueError):
                self.execute('svm', 'fit')
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_rehashed_semantic_integral_tampering_rejected_without_models(self):
        self.run_smoke()
        self.prepare('svm', 'fit')
        self.assertEqual(self.execute('svm', 'fit')['state'], 'COMPLETED')
        directory = self.directory()
        path = directory / INTEGRAL
        value = runner.read_json(path)
        value['record']['latency_batch1']['median_seconds']['value'] += 1.0
        path.write_text(json.dumps(value), encoding='utf-8')
        worker_path = directory / 'worker_result.json'
        worker = runner.read_json(worker_path)
        worker['payload']['artifacts'][INTEGRAL] = sha256_file(path)
        worker_path.write_text(json.dumps(worker), encoding='utf-8')
        final_path = directory / 'result.json'
        final = runner.read_json(final_path)
        final['worker_result_sha256'] = sha256_file(worker_path)
        final_path.write_text(json.dumps(final), encoding='utf-8')
        before = self.ledger.path.read_bytes()
        with ExitStack() as stack:
            self.forbid_recovery(stack)
            with self.assertRaisesRegex(ValueError, 'integral|latenc|cost|mediana|percentil'):
                self.execute('svm', 'fit')
        self.assertEqual(self.ledger.path.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
