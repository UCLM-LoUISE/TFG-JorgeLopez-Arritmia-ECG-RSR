"""Integración #127 con contextos, matrices y modelos ficticios temporales."""
from contextlib import ExitStack, contextmanager
from copy import deepcopy
import io
import json
import multiprocessing
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
import unittest
import warnings

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/rhythm'))
import classical_g2_experiment as runner
import classical_g2_data as data
import classical_g2_models as models
import classical_g2_workflow as workflow
from cost_protocol import make_cost_policy, make_cost_record
from evaluation_guards import digest_json, sha256_file
from test_attempt_ledger import fixture_history, ledger as ledger_module


class FabricatedClassifier:
    classes_ = np.array([0, 1])

    def predict(self, X):
        return np.zeros(len(X), dtype=np.int64)

    def decision_function(self, X):
        return np.full(len(X), -1.0)


class DifferentFixture(FabricatedClassifier):
    def decision_function(self, X):
        return np.full(len(X), -2.0)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='issue127_runner_fixture_')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.directory = self.root / 'attempt'
        self.directory.mkdir()
        self.entry = {'fixture': True}
        self.config = runner.read_json(runner.ROOT / runner.CONFIGS['svm'])
        self.config['config_hash'] = 'a' * 64
        self.manifest = {'manifest_hash': 'b' * 64}
        self.ids = [f'fabricated-{i}' for i in range(1154)]
        self.rows = [{'window_id': identifier, 'group_id': 'group-a' if i < 1000 else 'group-b',
                      'split': 'validation', 'target_class': 0 if i < 1019 else 1}
                     for i, identifier in enumerate(self.ids)]
        self.train_rows = [{'window_id':f'fabricated-train-{i}', 'group_id':'train-group',
                            'split':'train', 'target_class':int(i >= 16)} for i in range(32)]
        identity = deepcopy(self.config['data']['evaluation_identity'])
        references = [{key:row[key] for key in ('window_id', 'target_class', 'group_id')}
                      for row in self.rows]
        identity.update(population_ids_sha256=digest_json(self.ids),
                        reference_rows_sha256=digest_json(references))
        self.metadata = {'contract':{'evaluation_identity':identity, 'population':{}},
                         'indices':{'train':self.train_rows, 'validation':self.rows},
                         'smoke_train_ids':[row['window_id'] for row in self.train_rows]}
        self.metadata['smoke_train_ids_sha256'] = digest_json(self.metadata['smoke_train_ids'])
        for split, rows in self.metadata['indices'].items():
            self.metadata['contract']['population'][split] = {
                'windows':len(rows), 'window_ids_sha256':digest_json([row['window_id'] for row in rows]),
                'by_class':{str(label):sum(row['target_class'] == label for row in rows) for label in (0, 1)},
                'groups':len({row['group_id'] for row in rows})}
        policy = make_cost_policy(self.rows, 'd' * 64)
        history = {'pair_selection':policy['sampling_algorithm'], 'batch_size':1, 'warmups':10,
                   'pair_ids':policy['selected_window_ids'], 'pair_ids_sha256':policy['selected_window_ids_sha256'],
                   'measurement_pairs':100}
        self.metadata['contract']['cost_policy'] = make_cost_policy(self.rows, 'd' * 64,
                                                                  historical_policy=history)
        self.context = (self.config, self.manifest, self.metadata, object())
        self.seal = {'issue':127, 'attempt_id': 'issue127_svm_fit_01', 'state':'SEALED', 'family':'svm', 'kind':'fit',
                     'authorization_sha256':'c' * 64, 'environment':{'fixture':True},
                     'config_hash': self.config['config_hash'],
                     'manifest_hash': self.manifest['manifest_hash'], 'entry': self.entry}
        runner.create_json(self.directory / 'preregistration.json', self.seal)
        self.seal_sha = sha256_file(self.directory / 'preregistration.json')
        self.X = np.tile(np.arange(6, dtype=np.float64), (32, 1))
        self.y = np.array([0] * 16 + [1] * 16, dtype=np.int64)
        self.V = np.tile(np.arange(6, dtype=np.float64), (1154, 1))
        self.z = np.array([0] * 1019 + [1] * 135, dtype=np.int64)

    def worker_context(self, stack, state='STARTED'):
        # H9-H11 regression fixtures exercise the pre-existing model-only
        # layer. The genuine integrated path has separate spawn B0 tests.
        stack.enter_context(patch.object(runner,'measure_integral_costs',return_value={'isolated_H11_fixture':True}))
        stack.enter_context(patch.object(runner,'_validate_integral_completion',return_value=None))
        stack.enter_context(patch.object(runner, 'context', return_value=self.context))
        stack.enter_context(patch.object(runner, 'draft_entry', return_value=self.entry))
        stack.enter_context(patch.object(runner, 'attempt_state', return_value={'state': state}))
        stack.enter_context(patch.object(runner, 'require_smoke', return_value={'state':'COMPLETED'}))
        stack.enter_context(patch.object(runner, 'authorization', return_value='c' * 64))
        stack.enter_context(patch.object(runner, 'runtime_environment', return_value={'fixture':True}))
        def reader(root, *, split, authorized):
            self.assertTrue(authorized)
            self.assertEqual(root, self.root)
            if split == 'train':
                return self.X, self.y, self.train_rows
            self.assertEqual(split, 'validation')
            return self.V, self.z, self.rows
        stack.enter_context(patch.object(data, 'read_g2', side_effect=reader))

    def test_prepare_without_authorization_denied_before_resources_or_writes(self):
        before = sorted(p.relative_to(self.root) for p in self.root.rglob('*'))
        with patch.object(runner, 'context', return_value=self.context), \
             patch.object(runner, 'campaign_lock', side_effect=AssertionError('lock reached')), \
             patch.object(runner, 'resource_preflight', side_effect=AssertionError('resources reached')):
            with self.assertRaises(PermissionError):
                runner.prepare(self.root, 'svm', 'smoke')
        self.assertEqual(before, sorted(p.relative_to(self.root) for p in self.root.rglob('*')))

    def test_execute_without_authorization_denied_before_reservation(self):
        with patch.object(runner, 'context', return_value=self.context), \
             patch.object(runner, 'run_attempt', side_effect=AssertionError('reservation reached')):
            with self.assertRaises(PermissionError):
                runner.execute(self.root, 'lightgbm', 'fit')

    def test_wrong_authorization_identity_is_not_approval(self):
        path = self.root / runner.AUTHORIZATION
        path.parent.mkdir(parents=True)
        runner.create_json(path, {'issue':127, 'phase':'B', 'approved':True, 'approved_by':'fixture',
                                 'implementation_manifest_hash':'c' * 64,
                                 'config_hashes':{'svm':self.config['config_hash']},
                                 'attempt_ids':['issue127_svm_fit_01']})
        with self.assertRaises(PermissionError):
            runner.authorization(self.root, 'svm', 'fit', self.config, self.manifest)

    def test_worker_changed_seal_denied_before_data_and_model(self):
        with patch.object(runner, 'context', return_value=self.context), \
             patch.object(data, 'read_g2', side_effect=AssertionError('data reached')), \
             patch.object(models, 'fit_model', side_effect=AssertionError('fit reached')):
            with self.assertRaises(ValueError):
                runner.scientific_worker(self.directory, self.root, 'svm', 'fit', 'f' * 64)

    def test_worker_requires_started_attempt_before_data(self):
        with patch.object(runner, 'context', return_value=self.context), \
             patch.object(runner, 'draft_entry', return_value=self.entry), \
             patch.object(runner, 'attempt_state', return_value={'state':'RESERVED'}), \
             patch.object(runner, 'authorization', return_value='c' * 64), \
             patch.object(runner, 'runtime_environment', return_value={'fixture':True}), \
             patch.object(data, 'read_g2', side_effect=AssertionError('data reached')):
            with self.assertRaises(PermissionError):
                runner.scientific_worker(self.directory, self.root, 'svm', 'fit', self.seal_sha)

    def test_model_failure_diagnostics_survive_worker_failure(self):
        diagnostic = {'promotable':False, 'warnings':[{'message':'retained'}], 'stdout':'failed backend'}
        failure = models.ModelFitFailure('fixture failure', diagnostic, FabricatedClassifier())
        with ExitStack() as stack:
            self.worker_context(stack)
            stack.enter_context(patch.object(models, 'fit_model', side_effect=failure))
            with self.assertRaises(models.ModelFitFailure):
                runner.scientific_worker(self.directory, self.root, 'svm', 'fit', self.seal_sha)
        self.assertEqual(runner.read_json(self.directory / 'fit_failure_diagnostics.json'), diagnostic)
        self.assertTrue((self.directory / 'failed_model.joblib').is_file())
        self.assertFalse(runner.read_json(self.directory / 'failed_model_identity.json')['promotable'])
        self.assertFalse((self.directory / 'metrics.json').exists())

    def test_nonconvergence_keeps_model_and_diagnostics_before_failure(self):
        diagnostic = {'promotable':False, 'fit_status':1, 'warnings':[]}
        with ExitStack() as stack:
            self.worker_context(stack)
            stack.enter_context(patch.object(models, 'fit_model', return_value=(FabricatedClassifier(), diagnostic)))
            with self.assertRaises(ValueError):
                runner.scientific_worker(self.directory, self.root, 'svm', 'fit', self.seal_sha)
        self.assertEqual(runner.read_json(self.directory / 'diagnostics.json'), diagnostic)
        self.assertTrue((self.directory / 'model.joblib').is_file())
        self.assertFalse((self.directory / 'metrics.json').exists())

    def test_roundtrip_checks_classes_scores_and_create_only(self):
        estimator, _ = models.fit_model('svm', self.X, self.y, technical=True)
        result = runner._serialize_and_reload(self.directory, 'model.joblib', estimator, 'svm', self.X)
        self.assertIs(result['classes_identical'], True)
        self.assertEqual(result['max_score_difference'], 0.0)
        with self.assertRaises(FileExistsError):
            runner._serialize_and_reload(self.directory, 'model.joblib', estimator, 'svm', self.X)

    def test_roundtrip_mismatch_preserves_artifact_and_fails(self):
        import joblib
        estimator, _ = models.fit_model('svm', self.X, self.y, technical=True)
        with patch.object(joblib, 'load', return_value=DifferentFixture()):
            with self.assertRaises(ValueError):
                runner._serialize_and_reload(self.directory, 'model.joblib', estimator, 'svm', self.X)
        self.assertTrue((self.directory / 'model.joblib').is_file())

    def test_h9_completed_rejects_text_models_and_non_json_smoke_diagnostics(self):
        """Hashes correctos no acreditan modelos ni diagnósticos de smoke."""
        self.seal.update(attempt_id='issue127_svm_smoke_01', kind='smoke')
        (self.directory / 'preregistration.json').write_text(json.dumps(self.seal))
        for name in ('fixture.joblib', 'train.joblib'):
            (self.directory / name).write_text('This is fabricated text, not a serialized estimator.')
        for name in ('fixture_diagnostics.json', 'train_diagnostics.json'):
            (self.directory / name).write_text('This is fabricated text, not JSON.')
        runner.create_json(self.directory / 'reload.json',
                           {'classes_identical':True, 'max_score_difference':0.0})
        names = ('fixture.joblib', 'train.joblib', 'fixture_diagnostics.json',
                 'train_diagnostics.json', 'reload.json')
        payload = {'promotable':True, 'family':'svm', 'kind':'smoke',
                   'attempt_id':self.seal['attempt_id'],
                   'preregistration_sha256':sha256_file(self.directory / 'preregistration.json'),
                   'artifacts':{name:sha256_file(self.directory / name) for name in names}}
        with self.assertRaises(ValueError):
            runner._validate_completed(self.directory, payload)

    def test_h10_completed_rejects_ghost_population_bad_labels_and_impossible_metrics(self):
        """El cierre debe contrastar contenido y autoridad, además de hashes."""
        (self.directory / 'model.joblib').write_text('This is fabricated text, not a serialized estimator.')
        runner.create_json(self.directory / 'diagnostics.json', {'promotable':True})
        runner.create_json(self.directory / 'reload.json',
                           {'classes_identical':True, 'max_score_difference':0.0})
        runner.create_json(self.directory / 'metrics.json',
                           {'total':1154, 'coverage':1.0, 'by_group':{'ghost-group':{}},
                            'macro_f1':1000000000, 'recall_AFIB':'EXCELLENT'})
        runner.create_json(self.directory / 'predictions.json',
                           {'window_ids':[f'ghost-window-{i}' for i in range(1154)],
                            'predicted_class':['BAD'] * 1154, 'scores':['not-a-score'] * 1154})
        policy = make_cost_policy(self.rows, 'd' * 64)
        record = make_cost_record(policy)
        record['status'] = 'PARTIALLY_MEASURED'
        runner.create_json(self.directory / 'costs.json', {'policy':policy, 'record':record})
        names = ('model.joblib', 'diagnostics.json', 'reload.json', 'metrics.json',
                 'predictions.json', 'costs.json')
        payload = {'promotable':True, 'family':'svm', 'kind':'fit',
                   'attempt_id':self.seal['attempt_id'],
                   'preregistration_sha256':sha256_file(self.directory / 'preregistration.json'),
                   'artifacts':{name:sha256_file(self.directory / name) for name in names}}
        with self.assertRaises(ValueError):
            runner._validate_completed(self.directory, payload)

    def test_worker_fixture_complete_population_and_valid_artifacts(self):
        with ExitStack() as stack:
            self.worker_context(stack)
            result = runner.scientific_worker(self.directory, self.root, 'svm', 'fit', self.seal_sha)
            runner._validate_completed(self.directory, result, root=self.root)
        metrics = runner.read_json(self.directory / 'metrics.json')
        self.assertEqual(metrics['total'], 1154)
        self.assertEqual(metrics['coverage'], 1.0)
        self.assertEqual([sum(row) for row in metrics['confusion_matrix']], [1019, 135])
        self.assertTrue(all(len(row) == 3 for row in metrics['confusion_matrix']))
        self.assertEqual(set(metrics['by_group']), {'group-a', 'group-b'})
        self.assertEqual(runner.read_json(self.directory / 'costs.json')['record']['status'], 'PARTIALLY_MEASURED')

    def test_completed_rejects_altered_identity_inventory_and_result(self):
        with ExitStack() as stack:
            self.worker_context(stack)
            result = runner.scientific_worker(self.directory, self.root, 'svm', 'fit', self.seal_sha)
            for field, value in [('attempt_id','issue127_lightgbm_fit_01'), ('preregistration_sha256','e'*64),
                             ('family','lightgbm'), ('kind','smoke'), ('promotable',False)]:
                changed = deepcopy(result)
                changed[field] = value
                with self.subTest(field=field), self.assertRaises(ValueError):
                    runner._validate_completed(self.directory, changed, root=self.root)
            for change in ('missing', 'traversal', 'hash'):
                changed = deepcopy(result)
                if change == 'missing':
                    del changed['artifacts']['metrics.json']
                elif change == 'traversal':
                    changed['artifacts']['../outside.json'] = 'd' * 64
                else:
                    changed['artifacts']['metrics.json'] = 'e' * 64
                with self.subTest(change=change), self.assertRaises(ValueError):
                    runner._validate_completed(self.directory, changed, root=self.root)

    def test_cost_warmups_use_prefixed_ids_and_no_false_full_measurement(self):
        policy = make_cost_policy(self.rows, 'd' * 64)
        record = make_cost_record(policy)
        X = np.zeros((1154, 6), dtype=np.float64)
        X[:, 0] = np.arange(len(X))
        seen = []
        def prediction(family, estimator, values):
            seen.append(int(values[0, 0]))
            return np.array([0]), np.array([-1.0]), {'kind':'decision_function','calibrated':False,'source':'fixture'}
        model_path = self.directory / 'fixture.bin'
        model_path.write_bytes(b'fabricated')
        with patch.object(data, 'make_classical_cost_template', return_value=(policy, record)), \
             patch.object(models, 'predict_scores', side_effect=prediction):
            result = runner._partial_costs({}, 'svm', FabricatedClassifier(), X, self.rows, 0.01, model_path)
        lookup = {row['window_id']:i for i,row in enumerate(self.rows)}
        self.assertEqual(seen[:10], [lookup[i] for i in policy['warmup_window_ids']])
        self.assertEqual(seen[10:], [lookup[i] for i in policy['selected_window_ids']])
        self.assertEqual(result['record']['status'], 'PARTIALLY_MEASURED')
        self.assertEqual(result['record']['latency_batch1']['status'], 'NOT_MEASURED')
        self.assertTrue(result['full_pipeline'].startswith('NOT_MEASURED'))


class IntegratedRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='issue127_complete_fixture_')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.history, historical_sources = fixture_history(self.root)
        self.ledger = ledger_module.AttemptLedger(self.root / runner.LEDGER, self.history)
        self.ledger.path.parent.mkdir(parents=True)
        self.ledger._write(self.ledger.read())
        self.rows, self.descriptors, array_hashes = {}, {}, {}
        for split, count, normal_count, records in (
                ('train', 32, 16, ('201', '202')), ('validation', 1154, 1019, ('108', '203'))):
            self.rows[split] = [
                {'window_id':f'fabricated-{split}-{i}', 'split':split,
                 'record_id':records[int(i >= normal_count)],
                 'group_id':'mitdb_subject_201_202' if split == 'train' else 'mitdb_subject_' + records[int(i >= normal_count)],
                 'target_class':int(i >= normal_count)} for i in range(count)]
            X = (np.arange(count * 6).reshape(count, 6) % 23).astype(np.float64)
            y = np.asarray([r['target_class'] for r in self.rows[split]], dtype=np.int64)
            self.descriptors[split] = {}
            for suffix, values in [('X', X), ('y', y)]:
                path = f'{data.FEATURE_BASE}/10s_{data.SPLIT_NAMES[split]}_{suffix}.npy'
                buffer = io.BytesIO()
                np.save(buffer, values)
                target = self.root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(buffer.getvalue())
                array_hashes[path] = sha256_file(target)
                self.descriptors[split][path] = {'sha256':array_hashes[path], 'split':split, 'record_ids':list(records)}
        base_config = runner.read_json(runner.ROOT / runner.CONFIGS['svm'])
        identity = deepcopy(base_config['data']['evaluation_identity'])
        validation_ids = [r['window_id'] for r in self.rows['validation']]
        reference_rows = [{k:r[k] for k in ('window_id','target_class','group_id')} for r in self.rows['validation']]
        identity.update(population_ids_sha256=digest_json(validation_ids), reference_sha256='2' * 64,
                        reference_rows_sha256=digest_json(reference_rows))
        policy = make_cost_policy(self.rows['validation'], '4' * 64)
        history = {'pair_selection':policy['sampling_algorithm'], 'batch_size':1, 'warmups':10,
                   'pair_ids':policy['selected_window_ids'], 'pair_ids_sha256':policy['selected_window_ids_sha256'],
                   'measurement_pairs':100}
        policy = make_cost_policy(self.rows['validation'], '4' * 64, historical_policy=history)
        contract = {'config_hash':'1' * 64, 'historical_ledger_sources':historical_sources,
                    'evaluation_identity':identity, 'cost_policy':policy,
                    'development_index_refs':{'main_index.jsonl':{'sha256':'3' * 64}},
                    'development_partitions':{}, 'population':{}}
        identities = {}
        for split, rows in self.rows.items():
            ids = [r['window_id'] for r in rows]
            contract['population'][split] = {'windows':len(rows), 'window_ids_sha256':digest_json(ids),
                'by_class':{str(c):sum(r['target_class'] == c for r in rows) for c in (0, 1)},
                'groups':len({r['group_id'] for r in rows})}
            contract['development_partitions'][split] = {'records':sorted({r['record_id'] for r in rows})}
            identities[split] = deepcopy(identity)
            identities[split].update(split=split, population_ids_sha256=digest_json(ids))
            if split == 'train':
                identities[split].update(reference_sha256='3' * 64, reference_rows_sha256=digest_json(rows))
        smoke_ids = [r['window_id'] for r in self.rows['train']]
        self.metadata = {'contract':contract, 'manifest':{'g2_ref':data.G2_REF, 'artifacts':array_hashes},
                         'indices':self.rows, 'identities':identities, 'descriptors':self.descriptors,
                         'reference_ids':{data.SPLIT_NAMES[s]:[r['window_id'] for r in rows] for s, rows in self.rows.items()},
                         'feature_names':list(models.FEATURE_ORDER), 'smoke_train_ids':smoke_ids,
                         'smoke_train_ids_sha256':digest_json(smoke_ids)}
        config_hashes, files = {}, {}
        for family, relative in runner.CONFIGS.items():
            config = runner.read_json(runner.ROOT / relative)
            config['data'].update(contract_config_hash=contract['config_hash'], population=contract['population'],
                                  evaluation_identity=identity, array_refs=array_hashes)
            config['resources']['minimum_available_ram_bytes'] = 1
            config['environment'].update(runner.runtime_environment())
            config['fixture_only'] = True
            config['config_hash'] = digest_json({k:v for k,v in config.items() if k != 'config_hash'})
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            runner.create_json(target, config)
            config_hashes[family] = config['config_hash']
            files[relative] = sha256_file(target)
        source_hashes = {}
        for relative in runner.IMPLEMENTATION:
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((runner.ROOT / relative).read_bytes())
            source_hashes[relative] = sha256_file(target)
        manifest = {'status':'DRAFT', 'sealed':False, 'implementation':source_hashes, 'configs':files}
        manifest['manifest_hash'] = digest_json(manifest)
        runner.create_json(self.root / runner.MANIFEST, manifest)
        authorization = {'issue':127, 'phase':'B', 'approved':True, 'approved_by':'FICTIONAL_TEST_OPERATOR',
                         'implementation_manifest_hash':manifest['manifest_hash'], 'config_hashes':config_hashes,
                         'attempt_ids':[f'issue127_{family}_{kind}_01'
                                        for family in runner.CONFIGS for kind in ('smoke', 'fit')],
                         'integral_cost_measurement_approved':True,
                         'integral_cost_method_hashes':{family:runner.integral_cost_method(self.metadata,family)['method_hash']
                                                        for family in runner.CONFIGS}}
        (self.root / runner.AUTHORIZATION).parent.mkdir(parents=True, exist_ok=True)
        runner.create_json(self.root / runner.AUTHORIZATION, authorization)

    def completed_fixture(self, stack, family='svm'):
        """Backend real CPU, autoridad e inputs enteramente inventados en /tmp."""
        self.isolate_integral_layer(stack)
        if family == 'lightgbm':
            stack.enter_context(warnings.catch_warnings())
            warnings.filterwarnings('ignore',
                message='X does not have valid feature names, but LGBMClassifier was fitted with feature names',
                category=UserWarning)
        stack.enter_context(patch.object(data, 'load_metadata', return_value=self.metadata))
        stack.enter_context(patch.object(workflow.multiprocessing, 'get_context',
                                        return_value=multiprocessing.get_context('fork')))
        results = {}
        for kind in ('smoke', 'fit'):
            runner.prepare(self.root, family, kind)
            results[kind] = runner.execute(self.root, family, kind)
            self.assertEqual(results[kind]['state'], 'COMPLETED')
        directory = self.root / runner.REPORTS / runner.attempt_id(family, 'fit')
        payload = runner.read_json(directory / 'worker_result.json')['payload']
        return directory, payload, results

    def isolate_integral_layer(self, stack):
        """H9-H11 fixtures have G2 only; B0 owns genuine signal fixtures."""
        stack.enter_context(patch.object(runner,'measure_integral_costs',return_value={'isolated_H11_fixture':True}))
        stack.enter_context(patch.object(runner,'_validate_integral_completion',return_value=None))

    def forbid_recovery_execution(self, stack):
        import joblib
        for owner, name in ((joblib, 'load'), (models, 'fit_model'),
                            (models, 'predict_scores'), (data, 'read_g2')):
            stack.enter_context(patch.object(owner, name,
                                side_effect=AssertionError('Recovery executed forbidden ' + name)))

    def test_cpu_lightgbm_completion_accepts_and_terminal_recovery_never_executes_models(self):
        # Las otras suites ya pueden haber iniciado OpenMP: este fixture necesita
        # un padre fresco antes de sus forks CPU, como los imports de producción.
        program = r'''
import sys
sys.path.insert(0, 'ml/tests')
from test_classical_g2_experiment import IntegratedRunnerTests
case = IntegratedRunnerTests('test_cpu_lightgbm_completion_accepts_and_terminal_recovery_never_executes_models')
try:
    case.setUp()
    case._cpu_lightgbm_completion_fixture()
finally:
    case.doCleanups()
'''
        result = subprocess.run([sys.executable, '-B', '-c', program],
                                cwd=runner.ROOT, capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def _cpu_lightgbm_completion_fixture(self):
        with ExitStack() as stack:
            directory, payload, results = self.completed_fixture(stack, 'lightgbm')
            before = self.ledger.path.read_bytes()
            self.forbid_recovery_execution(stack)
            runner._validate_completed(directory, payload, root=self.root)
            for kind in ('smoke', 'fit'):
                self.assertEqual(runner.execute(self.root, 'lightgbm', kind), results[kind])
            self.assertEqual(self.ledger.path.read_bytes(), before)
            self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)

    def _assert_h11_cost_rejections(self, changes):
        """Solo cambia costs.json y su SHA; el fit ficticio válido se conserva."""
        with ExitStack() as stack:
            directory, payload, _ = self.completed_fixture(stack)
            self.forbid_recovery_execution(stack)
            runner._validate_completed(directory, payload, root=self.root)
            original = (directory / 'costs.json').read_bytes()
            ledger_before = self.ledger.path.read_bytes()
            other_hashes = {name:sha256_file(directory / name)
                            for name in payload['artifacts'] if name != 'costs.json'}
            try:
                for name, path, value, remove in changes:
                    with self.subTest(h11=name):
                        cost = json.loads(original)
                        node = cost
                        for key in path[:-1]:
                            node = node[key]
                        if remove:
                            del node[path[-1]]
                        else:
                            node[path[-1]] = value
                        # Los NaN/Inf se escriben literalmente para probar el
                        # rechazo de JSON no finito, sin normalizarlos.
                        (directory / 'costs.json').write_text(json.dumps(cost))
                        changed = deepcopy(payload)
                        changed['artifacts']['costs.json'] = sha256_file(directory / 'costs.json')
                        with self.assertRaises(ValueError):
                            runner._validate_completed(directory, changed, root=self.root)
                        self.assertEqual(self.ledger.path.read_bytes(), ledger_before)
                        self.assertEqual({key:sha256_file(directory / key) for key in other_hashes},
                                         other_hashes)
            finally:
                (directory / 'costs.json').write_bytes(original)

    def test_h11_reproduced_rehashed_cost_false_completions_are_rejected(self):
        """Casos 1/3/5/6 del operador, mismo baseline y SHA actualizado."""
        self._assert_h11_cost_rejections((
            ('case1_negative_median', ('model_only_batch1','median_seconds'), -777.0, False),
            ('case3_ghost_ids', ('model_only_batch1','window_ids'), ['ghost-id'] * 100, False),
            ('case5_false_full_pipeline', ('full_pipeline',), 'MEASURED_FULL_PIPELINE_PASS', False),
            ('case6_wrong_model_size', ('record','resources','model_only_size_bytes','value'), 9999999, False),
        ))

    def test_h11_preventive_cost_shape_types_units_and_recomputed_values(self):
        changes = (
            ('p95_outlier', ('model_only_batch1','p95_seconds'), 100000000.0, False),
            ('samples_short', ('model_only_batch1','samples_seconds'), [0.0] * 99, False),
            ('samples_negative', ('model_only_batch1','samples_seconds'), [-1.0] * 100, False),
            ('samples_nan', ('model_only_batch1','samples_seconds'), [float('nan')] * 100, False),
            ('samples_posinf', ('model_only_batch1','samples_seconds'), [float('inf')] * 100, False),
            ('samples_neginf', ('model_only_batch1','samples_seconds'), [float('-inf')] * 100, False),
            ('samples_bool', ('model_only_batch1','samples_seconds'), [False] * 100, False),
            ('samples_string', ('model_only_batch1','samples_seconds'), ['0.0'] * 100, False),
            ('median_mismatch', ('model_only_batch1','median_seconds'), 10000.0, False),
            ('p95_mismatch', ('model_only_batch1','p95_seconds'), 10000.0, False),
            ('model_wall_mismatch', ('record','timings','model_wall_seconds','value'), 10000.0, False),
            ('scope_wrong', ('model_only_batch1','scope'), 'FULL_PIPELINE', False),
            ('warmups_wrong', ('model_only_batch1','warmups'), 9, False),
            ('warmups_bool', ('model_only_batch1','warmups'), True, False),
            ('warmups_float', ('model_only_batch1','warmups'), 10.0, False),
            ('ids_reordered', ('model_only_batch1','window_ids'),
             list(reversed(make_cost_policy(self.rows['validation'], '4' * 64)['selected_window_ids'])), False),
            ('record_measured', ('record','status'), 'MEASURED', False),
            ('missing_secondary', ('model_only_batch1',), None, True),
            ('extra_secondary', ('model_only_batch1','full_latency_seconds'), 0.01, False),
            ('missing_cost_root', ('full_pipeline',), None, True),
            ('extra_cost_root', ('integral_latency_seconds',), 0.01, False),
            ('extra_record', ('record','full_pipeline_pass'), True, False),
            ('missing_record_timings', ('record','timings','preparation_wall_seconds'), None, True),
            ('full_latency_measured', ('record','timings','full_inference_wall_seconds'),
             {'status':'MEASURED','value':0.01,'unit':'seconds','source':'fabricated full pipeline'}, False),
            ('preparation_measured', ('record','timings','preparation_wall_seconds'),
             {'status':'MEASURED','value':0.01,'unit':'seconds','source':'fabricated preparation'}, False),
            ('g2_measured', ('record','timings','g2_extraction_wall_seconds'),
             {'status':'MEASURED','value':0.01,'unit':'seconds','source':'fabricated extraction'}, False),
            ('model_size_float', ('record','resources','model_only_size_bytes','value'), 9999999.0, False),
            ('model_size_bool', ('record','resources','model_only_size_bytes','value'), True, False),
            ('model_size_wrong_unit', ('record','resources','model_only_size_bytes','unit'), 'seconds', False),
            ('wall_bool', ('record','timings','model_wall_seconds','value'), True, False),
            ('median_bool', ('model_only_batch1','median_seconds'), False, False),
            ('p95_bool', ('model_only_batch1','p95_seconds'), False, False),
            ('full_pipeline_nonstring', ('full_pipeline',), {'status':'NOT_MEASURED'}, False),
        )
        self._assert_h11_cost_rejections(changes)

    def test_h11_reconcile_rejects_rehashed_cost_and_preserves_terminal_ledger(self):
        with ExitStack() as stack:
            directory, payload, results = self.completed_fixture(stack)
            self.forbid_recovery_execution(stack)
            before = self.ledger.path.read_bytes()
            self.assertEqual(runner.execute(self.root, 'svm', 'fit'), results['fit'])
            self.assertEqual(self.ledger.path.read_bytes(), before)
            cost = runner.read_json(directory / 'costs.json')
            cost['model_only_batch1']['median_seconds'] = -777.0
            (directory / 'costs.json').write_text(json.dumps(cost))
            payload['artifacts']['costs.json'] = sha256_file(directory / 'costs.json')
            (directory / 'worker_result.json').write_text(json.dumps({'status':'COMPLETED', 'payload':payload}))
            terminal = runner.read_json(directory / 'result.json')
            terminal['worker_result_sha256'] = sha256_file(directory / 'worker_result.json')
            (directory / 'result.json').write_text(json.dumps(terminal))
            with patch.object(runner, '_validate_partial_costs', wraps=runner._validate_partial_costs) as checker:
                with self.assertRaisesRegex(ValueError, 'INVALID_RECOVERY_EVIDENCE') as caught:
                    workflow.reconcile(self.ledger, directory, runner.attempt_id('svm', 'fit'),
                                       runner.completion_validator(self.root))
                self.assertEqual(checker.call_count, 1)
                self.assertIsInstance(caught.exception.__cause__, ValueError)
                self.assertIn('Coste requiere números finitos no negativos', str(caught.exception.__cause__))
            self.assertEqual(self.ledger.path.read_bytes(), before)
            self.assertEqual(workflow.attempt_state(self.ledger, runner.attempt_id('svm', 'fit'))['state'],
                             'COMPLETED')
            self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)

    def test_h11_consistent_zero_elapsed_samples_remain_measured(self):
        """Un reloj puede devolver cero: es MEASURED, nunca NOT_MEASURED."""
        with ExitStack() as stack:
            directory, payload, _ = self.completed_fixture(stack)
            self.forbid_recovery_execution(stack)
            cost = runner.read_json(directory / 'costs.json')
            cost['model_only_batch1'].update(samples_seconds=[0.0] * 100,
                                           median_seconds=0.0, p95_seconds=0.0)
            cost['record']['timings']['model_wall_seconds']['value'] = 0.0
            (directory / 'costs.json').write_text(json.dumps(cost, allow_nan=False))
            payload['artifacts']['costs.json'] = sha256_file(directory / 'costs.json')
            before = self.ledger.path.read_bytes()
            runner._validate_completed(directory, payload, root=self.root)
            self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_completed_fixture_rejects_rehashed_semantic_tampering_without_deserialization(self):
        with ExitStack() as stack:
            directory, payload, _ = self.completed_fixture(stack)
            original = {name:(directory / name).read_bytes() for name in payload['artifacts']}
            self.forbid_recovery_execution(stack)

            def mutate(case):
                metrics = runner.read_json(directory / 'metrics.json')
                predictions = runner.read_json(directory / 'predictions.json')
                diagnostics = runner.read_json(directory / 'diagnostics.json')
                reload = runner.read_json(directory / 'reload.json')
                filename = 'metrics.json'
                value = metrics
                if case == 'impossible_macro_f1':
                    metrics['macro_f1'] = 1000000000
                elif case == 'text_recall':
                    metrics['recall_AFIB'] = 'EXCELLENT'
                elif case == 'missing_group':
                    metrics['by_group'].pop(next(iter(metrics['by_group'])))
                elif case == 'invented_group':
                    metrics['by_group']['ghost-group'] = deepcopy(next(iter(metrics['by_group'].values())))
                elif case == 'identity_hash':
                    metrics['identity']['population_ids_sha256'] = 'malformed'
                elif case.startswith('predictions_'):
                    filename, value = 'predictions.json', predictions
                    if case == 'predictions_ghost_id':
                        predictions['window_ids'][0] = 'ghost-window'
                    elif case == 'predictions_duplicate':
                        predictions['window_ids'][1] = predictions['window_ids'][0]
                    elif case == 'predictions_order':
                        predictions['window_ids'][0:2] = reversed(predictions['window_ids'][0:2])
                    elif case == 'predictions_bad_label':
                        predictions['labels'][0] = 'BAD'
                    elif case == 'predictions_inverted_classes':
                        predictions['labels'] = [1 - label for label in predictions['labels']]
                    elif case == 'predictions_missing_row':
                        for key in ('window_ids', 'labels', 'scores'):
                            predictions[key].pop()
                    elif case == 'predictions_nonfinite':
                        (directory / filename).write_text(json.dumps(dict(predictions, scores=[float('nan')] * 1154)))
                        return filename
                    elif case == 'predictions_score_orientation':
                        predictions['score_metadata']['source'] = 'SVC.decision_function_N'
                elif case == 'diagnostics_nonconvergence':
                    filename, value = 'diagnostics.json', diagnostics
                    diagnostics.update(promotable=False, fit_status=1)
                    (directory / filename).write_text(json.dumps(value, allow_nan=False))
                    reload['stages']['fit']['diagnostics']['sha256'] = sha256_file(directory / filename)
                    (directory / 'reload.json').write_text(json.dumps(reload, allow_nan=False))
                    return
                elif case == 'diagnostics_not_json':
                    (directory / 'diagnostics.json').write_text('Fabricated non-JSON diagnostics.')
                    reload['stages']['fit']['diagnostics']['sha256'] = sha256_file(directory / 'diagnostics.json')
                    (directory / 'reload.json').write_text(json.dumps(reload, allow_nan=False))
                    return
                elif case in ('estimator_wrong_family', 'estimator_inverted_classes',
                              'estimator_wrong_parameters', 'training_wrong_ids', 'training_wrong_technical_state'):
                    filename, value = 'reload.json', reload
                    stage = reload['stages']['fit']
                    if case == 'estimator_wrong_family':
                        stage['estimator']['family'] = 'lightgbm'
                    elif case == 'estimator_inverted_classes':
                        stage['estimator']['classes'] = [1, 0]
                    elif case == 'estimator_wrong_parameters':
                        stage['estimator']['parameters']['classifier']['C'] = 2.0
                    elif case == 'training_wrong_ids':
                        stage['training']['ids_sha256'] = 'e' * 64
                    else:
                        stage['training']['technical'] = True
                    stage['reloaded_estimator_sha256'] = digest_json(stage['estimator'])
                elif case == 'reload_missing_stage':
                    filename, value = 'reload.json', reload
                    reload['stages'] = {}
                elif case == 'binary_replaced_with_text':
                    filename = 'model.joblib'
                    (directory / filename).write_text('Fabricated replacement text.')
                    return filename
                else:
                    raise AssertionError(case)
                (directory / filename).write_text(json.dumps(value, allow_nan=False))
                return filename

            cases = ('impossible_macro_f1', 'text_recall', 'missing_group', 'invented_group',
                     'identity_hash', 'predictions_ghost_id', 'predictions_duplicate',
                     'predictions_order', 'predictions_bad_label', 'predictions_inverted_classes',
                     'predictions_missing_row', 'predictions_nonfinite', 'predictions_score_orientation',
                     'diagnostics_nonconvergence', 'diagnostics_not_json', 'estimator_wrong_family',
                     'estimator_inverted_classes', 'estimator_wrong_parameters', 'training_wrong_ids',
                     'training_wrong_technical_state', 'reload_missing_stage', 'binary_replaced_with_text')
            for case in cases:
                with self.subTest(case=case):
                    for name, content in original.items():
                        (directory / name).write_bytes(content)
                    changed = deepcopy(payload)
                    mutate(case)
                    changed['artifacts'] = {name:sha256_file(directory / name) for name in original}
                    with self.assertRaises(ValueError):
                        runner._validate_completed(directory, changed, root=self.root)

    def test_reconcile_rejects_rehashed_invalid_worker_metrics_and_preserves_terminal(self):
        with ExitStack() as stack:
            directory, payload, _ = self.completed_fixture(stack)
            metrics = runner.read_json(directory / 'metrics.json')
            metrics['macro_f1'] = 1000000000
            (directory / 'metrics.json').write_text(json.dumps(metrics))
            payload['artifacts']['metrics.json'] = sha256_file(directory / 'metrics.json')
            (directory / 'worker_result.json').write_text(json.dumps({'status':'COMPLETED', 'payload':payload}))
            result = runner.read_json(directory / 'result.json')
            result['worker_result_sha256'] = sha256_file(directory / 'worker_result.json')
            (directory / 'result.json').write_text(json.dumps(result))
            before = self.ledger.path.read_bytes()
            self.forbid_recovery_execution(stack)
            with self.assertRaisesRegex(ValueError, 'INVALID_RECOVERY_EVIDENCE'):
                workflow.reconcile(self.ledger, directory, runner.attempt_id('svm', 'fit'),
                                   runner.completion_validator(self.root))
            self.assertEqual(self.ledger.path.read_bytes(), before)
            self.assertEqual(workflow.attempt_state(self.ledger, runner.attempt_id('svm', 'fit'))['state'],
                             'COMPLETED')
            self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)

    def test_started_fixture_reconciles_valid_completed_evidence_without_rereserving(self):
        with ExitStack() as stack:
            directory, _, result = self.completed_fixture(stack)
            started = self.ledger.read()
            self.assertEqual(started['events'][-1]['state'], 'COMPLETED')
            started['events'].pop()
            self.ledger._write(started)
            self.assertEqual(workflow.attempt_state(self.ledger, runner.attempt_id('svm', 'fit'))['state'],
                             'STARTED')
            self.forbid_recovery_execution(stack)
            recovered = workflow.reconcile(self.ledger, directory, runner.attempt_id('svm', 'fit'),
                                           runner.completion_validator(self.root))
            self.assertEqual(recovered, result['fit'])
            self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)
            self.assertEqual([event['state'] for event in self.ledger.read()['events']],
                             ['RESERVED', 'STARTED', 'COMPLETED', 'RESERVED', 'STARTED', 'COMPLETED'])

    def test_failed_and_interrupted_fixtures_cannot_be_promoted_by_completed_files(self):
        with ExitStack() as stack:
            directory, _, _ = self.completed_fixture(stack)
            started = self.ledger.read()
            started['events'].pop()
            self.forbid_recovery_execution(stack)
            for state in ('FAILED', 'INTERRUPTED'):
                with self.subTest(state=state):
                    self.ledger._write(deepcopy(started))
                    self.ledger.transition(runner.attempt_id('svm', 'fit'), state, reason='Fabricated terminal state')
                    before = self.ledger.path.read_bytes()
                    with self.assertRaisesRegex(ValueError, 'INVALID_RECOVERY_EVIDENCE'):
                        workflow.reconcile(self.ledger, directory, runner.attempt_id('svm', 'fit'),
                                           runner.completion_validator(self.root))
                    self.assertEqual(self.ledger.path.read_bytes(), before)
                    self.assertEqual(workflow.attempt_state(self.ledger, runner.attempt_id('svm', 'fit'))['state'], state)
                    self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)

    def test_real_prepare_execute_ledger_smoke_then_fit_with_fabricated_inputs(self):
        fork_context = multiprocessing.get_context('fork')
        source_reader = data.read_g2
        read_log = self.root / 'fixture_read_splits.jsonl'
        def fixture_read(root, *, split, authorized):
            self.assertEqual(Path(root), self.root)
            with read_log.open('a') as stream:
                stream.write(json.dumps({'split':split}) + '\n')
            return source_reader(root, split=split, authorized=authorized)
        source_fit = models.fit_model
        def fixture_fit(family, X, y, X_validation=None, y_validation=None, *, technical=False):
            self.assertEqual(family, 'svm')
            if technical:
                self.assertIsNone(X_validation)
                self.assertIsNone(y_validation)
            return source_fit(family, X, y, X_validation, y_validation, technical=technical)
        with ExitStack() as integral_stack, patch.object(data, 'load_metadata', return_value=self.metadata), \
             patch.object(data, 'read_g2', side_effect=fixture_read), \
             patch.object(models, 'fit_model', side_effect=fixture_fit), \
             patch.object(workflow.multiprocessing, 'get_context', return_value=fork_context):
            self.isolate_integral_layer(integral_stack)
            prepared = runner.prepare(self.root, 'svm', 'smoke')
            self.assertEqual(prepared['status'], 'SEALED_NOT_RESERVED')
            self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 0)
            smoke = runner.execute(self.root, 'svm', 'smoke')
            self.assertEqual(smoke['state'], 'COMPLETED')
            self.assertEqual([json.loads(line)['split'] for line in read_log.read_text().splitlines()], ['train'])
            before = self.ledger.path.read_bytes()
            self.assertEqual(runner.execute(self.root, 'svm', 'smoke'), smoke)
            self.assertEqual(before, self.ledger.path.read_bytes())
            runner.prepare(self.root, 'svm', 'fit')
            fitted = runner.execute(self.root, 'svm', 'fit')
            self.assertEqual(fitted['state'], 'COMPLETED')
        events = self.ledger.read()['events']
        self.assertEqual([event['state'] for event in events],
                         ['RESERVED','STARTED','COMPLETED','RESERVED','STARTED','COMPLETED'])
        self.assertEqual([events[i]['preregistration']['category'] for i in (0, 3)], ['technical_smoke','screening'])
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 2)
        self.assertEqual([json.loads(line)['split'] for line in read_log.read_text().splitlines()], ['train','train','validation'])

    def test_prepare_fit_before_smoke_keeps_fictional_ledger_unchanged(self):
        before = self.ledger.path.read_bytes()
        with patch.object(data, 'load_metadata', return_value=self.metadata):
            with self.assertRaisesRegex(RuntimeError, 'Smoke'):
                runner.prepare(self.root, 'svm', 'fit')
        self.assertEqual(self.ledger.path.read_bytes(), before)

    def test_changed_array_after_seal_is_rejected_before_reservation(self):
        with patch.object(data, 'load_metadata', return_value=self.metadata):
            runner.prepare(self.root, 'svm', 'smoke')
            before = self.ledger.path.read_bytes()
            path = self.root / f'{data.FEATURE_BASE}/10s_train_X.npy'
            path.write_bytes(path.read_bytes() + b'fabricated corruption')
            with self.assertRaisesRegex(ValueError, 'Matriz G2'):
                runner.execute(self.root, 'svm', 'smoke')
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 0)

    def test_changed_smoke_after_fit_seal_is_rejected_before_fit_reservation(self):
        fork_context = multiprocessing.get_context('fork')
        with patch.object(data, 'load_metadata', return_value=self.metadata), \
             patch.object(workflow.multiprocessing, 'get_context', return_value=fork_context):
            runner.prepare(self.root, 'svm', 'smoke')
            self.assertEqual(runner.execute(self.root, 'svm', 'smoke')['state'], 'COMPLETED')
            runner.prepare(self.root, 'svm', 'fit')
            before = self.ledger.path.read_bytes()
            prior = self.root / runner.REPORTS / 'issue127_svm_smoke_01' / 'train.joblib'
            prior.write_bytes(prior.read_bytes() + b'fabricated corruption')
            with self.assertRaisesRegex(ValueError, 'Artefacto'):
                runner.execute(self.root, 'svm', 'fit')
        self.assertEqual(self.ledger.path.read_bytes(), before)
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'], 1)


    def test_config_drift_while_entering_prepare_lock_precedes_seal_or_resources(self):
        @contextmanager
        def changing_lock(_):
            path=self.root/runner.CONFIGS['svm']
            value=runner.read_json(path)
            value['model_parameters']['C']=2.0
            path.write_text(json.dumps(value),encoding='utf-8')
            yield
        before=self.ledger.path.read_bytes()
        with patch.object(data,'load_metadata',return_value=self.metadata), \
             patch.object(runner,'campaign_lock',changing_lock), \
             patch.object(runner,'resource_preflight',side_effect=AssertionError('resources reached')):
            with self.assertRaises(ValueError):
                runner.prepare(self.root,'svm','smoke')
        self.assertEqual(before,self.ledger.path.read_bytes())
        self.assertFalse((self.root/runner.REPORTS/runner.attempt_id('svm','smoke')).exists())

    def test_source_drift_while_entering_attempt_lock_precedes_arrays_or_reservation(self):
        @contextmanager
        def changing_lock(_):
            path=self.root/'ml/src/rhythm/classical_g2_workflow.py'
            path.write_bytes(path.read_bytes()+b'\n# fabricated concurrent drift\n')
            yield
        with patch.object(data,'load_metadata',return_value=self.metadata):
            runner.prepare(self.root,'svm','smoke')
            before=self.ledger.path.read_bytes()
            with patch.object(workflow,'campaign_lock',changing_lock), \
                 patch.object(runner,'verify_array_hashes',side_effect=AssertionError('arrays reached')):
                with self.assertRaises(ValueError):
                    runner.execute(self.root,'svm','smoke')
        self.assertEqual(before,self.ledger.path.read_bytes())
        self.assertEqual(self.ledger.budget()['new_reserved_attempts'],0)


class IntegralCostMethodTests(unittest.TestCase):
    """Método integral sobre registros software: ningún ECG/modelo histórico."""

    def setUp(self):
        import fcn_data
        from g2_features import extract_g2
        temporary=tempfile.TemporaryDirectory(prefix='issue127_integral_fabricated_')
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name).resolve()
        self.config=runner.read_json(runner.ROOT/runner.CONFIGS['svm'])
        self.impl={'manifest_hash':'b'*64}
        self.rows=[]
        windows=[]
        for i in range(100):
            label=int(i>=90)
            self.rows.append({'window_id':f'fabricated-integral-{i}','split':'validation',
                'record_id':'108','group_id':'mitdb_subject_108','target_class':label,
                'start_sample':i*3600,'end_sample':(i+1)*3600,'clock_id':'mitbih_original/1.0.0/108/epoch_0',
                'duration_s':10,'fs_hz':360,'channel_name':'MLII','units':'mV',
                'complete':True,'eligible':True,'reference_purity':1.0,'pure_label':'(AFIB' if label else '(N'})
            windows.append(np.linspace(-.2,.3,3600,dtype=np.float64)*(1+i/100)+i/1000)
        self.official=np.asarray([extract_g2(values) for values in windows],dtype=np.float64)
        signal_path=self.root/fcn_data.SIGNAL_BASE/'signals/108.npy'
        signal_path.parent.mkdir(parents=True)
        buffer=io.BytesIO();np.save(buffer,np.concatenate(windows));signal_path.write_bytes(buffer.getvalue())
        self.signal_path=signal_path
        build={'records':[{'record_id':'108','group_id':'mitdb_subject_108','split':'validation',
                           'fs_hz':360,'channel':{'name':'MLII','units':'mV'},'samples_per_channel':360000}],
               'artifacts':{'signals/108.npy':sha256_file(signal_path)}}
        build_path=self.root/fcn_data.BUILD_MANIFEST;build_path.parent.mkdir(parents=True)
        runner.create_json(build_path,build)
        identity=deepcopy(self.config['data']['evaluation_identity'])
        identity.update(population_ids_sha256=digest_json([r['window_id'] for r in self.rows]),
                        reference_rows_sha256=digest_json([{k:r[k] for k in ('window_id','target_class','group_id')} for r in self.rows]))
        policy=make_cost_policy(self.rows,'d'*64)
        historical={'pair_selection':policy['sampling_algorithm'],'batch_size':1,'warmups':10,
            'pair_ids':policy['selected_window_ids'],'pair_ids_sha256':policy['selected_window_ids_sha256'],'measurement_pairs':100}
        policy=make_cost_policy(self.rows,'d'*64,historical_policy=historical)
        self.contract={'evaluation_identity':identity,'cost_policy':policy,
            'source_refs':{fcn_data.BUILD_MANIFEST:sha256_file(build_path)},
            'development_partitions':{'train':{'records':['201','202'],'groups':['mitdb_subject_201_202']},
                                      'validation':{'records':['108'],'groups':['mitdb_subject_108']}}}
        self.indices={'train':[],'validation':self.rows}
        self.metadata={'contract':self.contract,'indices':self.indices,'manifest':{'g2_ref':data.G2_REF}}
        from types import SimpleNamespace
        self.entry={'fabricated_integral_entry':True}
        self.events=[]
        self.ledger=SimpleNamespace(read=lambda:{'events':self.events})
        self.context=(self.config,self.impl,self.metadata,self.ledger)
        for relative in (runner.CONFIGS['svm'],'ml/configs/rhythm_v1/g2_features_v1.json',
                         'ml/configs/rhythm_v1/preparacion_perfiles_v1.json'):
            target=self.root/relative;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((runner.ROOT/relative).read_bytes())
        for name in ('classical_g2_data','classical_g2_models','classical_g2_experiment',
                     'classical_g2_workflow','evaluation_guards','attempt_ledger','operational_evaluation',
                     'cost_protocol','signal_preparation','g2_features','fcn_data','fcn_costs',
                     'classical_g2_authorization','classical_g2_integral_validation'):
            target=self.root/f'ml/src/rhythm/{name}.py';target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((runner.ROOT/f'ml/src/rhythm/{name}.py').read_bytes())
        model_path=self.root/runner.REPORTS/'issue127_svm_fit_01/model.joblib'
        import joblib
        self.estimator,_=models.fit_model('svm',self.official[:64],np.arange(64,dtype=np.int64)%2,technical=True)
        model_path.parent.mkdir(parents=True);joblib.dump(self.estimator,model_path)
        self.model_path=model_path

    def _authorize_fixture(self,*,family='svm',**changes):
        method=runner.integral_cost_method(self.metadata,family)
        auth={'issue':127,'phase':'B','approved':True,'approved_by':'SOFTWARE_FIXTURE_ONLY',
              'implementation_manifest_hash':self.impl['manifest_hash'],
              'config_hashes':{family:self.config['config_hash']},'attempt_ids':[runner.attempt_id(family,'fit')],
              'integral_cost_measurement_approved':True,'integral_cost_method_hashes':{family:method['method_hash']}}
        auth.update(changes)
        path=self.root/runner.AUTHORIZATION;path.parent.mkdir(parents=True,exist_ok=True)
        runner.create_json(path,auth)
        aid=runner.attempt_id(family,'fit')
        seal={'issue':127,'state':'SEALED','attempt_id':aid,'kind':'fit','family':family,
              'config_hash':self.config['config_hash'],'manifest_hash':self.impl['manifest_hash'],
              'authorization_sha256':sha256_file(path),'entry':self.entry,'environment':runner.runtime_environment()}
        directory=self.root/runner.REPORTS/aid
        runner.create_json(directory/'preregistration.json',seal)
        self.events[:]=[{'attempt_id':aid,'state':'RESERVED','preregistration':deepcopy(self.entry)},
                        {'attempt_id':aid,'state':'STARTED'}]
        stage={'binary':{'file':'model.joblib','sha256':sha256_file(self.model_path),'bytes':self.model_path.stat().st_size},
               'estimator':models.describe_estimator(family,self.estimator)}
        runner.create_json(directory/'reload.json',{'schema':'issue127_trusted_reload/1.0.0','family':family,'kind':'fit',
            'attempt_id':aid,'preregistration_sha256':sha256_file(directory/'preregistration.json'),
            'config_hash':self.config['config_hash'],'manifest_hash':self.impl['manifest_hash'],
            'classes_identical':True,'max_score_difference':0.0,'stages':{'fit':stage}})

    def _patch_context(self,stack,state='STARTED'):
        import fcn_data
        stack.enter_context(patch.object(runner,'context',return_value=self.context))
        stack.enter_context(patch.object(runner,'attempt_state',return_value={'state':state}))
        stack.enter_context(patch.object(runner,'draft_entry',return_value=self.entry))
        stack.enter_context(patch.object(runner,'require_smoke',return_value={'state':'COMPLETED'}))
        # The frozen signal reader/hash/decoder/shape/windows remain genuine.
        stack.enter_context(patch.object(fcn_data,'load_metadata',return_value=(self.contract,self.indices)))
        stack.enter_context(patch.object(data,'read_g2',return_value=(self.official,np.zeros(100,dtype=np.int64),self.rows)))
        stack.enter_context(patch.object(data,'load_metadata',return_value=self.metadata))
        # These tiny synthetic signals do not claim production RAM capacity.
        stack.enter_context(patch.object(runner,'resource_preflight',return_value={'fixture_only':True}))

    def test_method_is_draft_not_a_measurement_or_permission(self):
        method=runner.integral_cost_method(self.metadata,'svm')
        self.assertEqual(method['status'],'DRAFT_NOT_EXECUTED')
        self.assertEqual(method['g2_equivalence'],{'rtol':0.,'atol':0.,'precheck_windows':100,
                                                'policy':'reject before predictor; never overwrite official G2'})
        self.assertEqual(method['method_hash'],digest_json({k:v for k,v in method.items() if k!='method_hash'}))
        self.assertFalse((self.root/runner.AUTHORIZATION).exists())

    def test_integral_denied_without_B_before_signal_or_predictor(self):
        import fcn_data
        with patch.object(runner,'context',return_value=self.context), \
             patch.object(fcn_data,'load_amplitudes',side_effect=AssertionError('signal reached')), \
             patch.object(models,'predict_scores',side_effect=AssertionError('predictor reached')):
            with self.assertRaises(PermissionError):
                runner.measure_integral_costs(self.root,'svm',self.estimator)

    def test_integral_needs_specific_method_permission_and_started_fit(self):
        import fcn_data
        self._authorize_fixture(integral_cost_method_hashes={'svm':'0'*64})
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(fcn_data,'load_amplitudes',side_effect=AssertionError('signal reached')))
            with self.assertRaisesRegex(PermissionError,'método'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)
        path=self.root/runner.AUTHORIZATION;path.unlink()
        (self.model_path.parent/'preregistration.json').unlink();(self.model_path.parent/'reload.json').unlink()
        self._authorize_fixture()
        with ExitStack() as stack:
            self._patch_context(stack,state='RESERVED')
            stack.enter_context(patch.object(fcn_data,'load_amplitudes',side_effect=AssertionError('signal reached')))
            with self.assertRaisesRegex(PermissionError,'STARTED'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)

    def test_integral_rejects_changed_seal_before_signal(self):
        import fcn_data
        self._authorize_fixture()
        path=self.model_path.parent/'preregistration.json';seal=runner.read_json(path)
        seal['config_hash']='0'*64;path.write_text(json.dumps(seal),encoding='utf-8')
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(fcn_data,'load_amplitudes',side_effect=AssertionError('signal reached')))
            with self.assertRaisesRegex(ValueError,'Preregistro'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)

    def test_integral_rejects_stale_started_reservation_before_signal(self):
        import fcn_data
        self._authorize_fixture();self.events[0]['preregistration']={'different_fixture':True}
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(fcn_data,'load_amplitudes',side_effect=AssertionError('signal reached')))
            with self.assertRaisesRegex(PermissionError,'Reserva STARTED'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)

    def test_integral_requires_same_smoke_and_worker_model_before_signal(self):
        import fcn_data
        self._authorize_fixture()
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(fcn_data,'load_amplitudes',side_effect=AssertionError('signal reached')))
            with patch.object(runner,'require_smoke',side_effect=RuntimeError('no fixture smoke')):
                with self.assertRaisesRegex(RuntimeError,'smoke'):
                    runner.measure_integral_costs(self.root,'svm',self.estimator)
            self.model_path.write_bytes(b'changed fabricated model')
            with self.assertRaisesRegex(ValueError,'binario/estado'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)

    def test_integral_end_to_end_uses_frozen_reader_preparation_G2_and_110_calls(self):
        import joblib
        self._authorize_fixture();seen=[]
        original=models.predict_scores
        def predict(family,model,X):
            seen.append(np.array(X,copy=True));return original(family,model,X)
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(models,'predict_scores',side_effect=predict))
            result=runner.measure_integral_costs(self.root,'svm',self.estimator,fit_wall_seconds=.25)
        policy=self.contract['cost_policy'];lookup={row['window_id']:i for i,row in enumerate(self.rows)}
        self.assertEqual(len(seen),110)
        for X,identifier in zip(seen,policy['warmup_window_ids']+policy['selected_window_ids']):
            np.testing.assert_array_equal(X,self.official[lookup[identifier]].reshape(1,6))
        self.assertEqual([r['window_id'] for r in result['measurements']],policy['selected_window_ids'])
        self.assertEqual(result['g2_equivalence'],'EXACT_MATCH_100_PREFROZEN_IDS')
        record=result['record']
        self.assertEqual(record['latency_batch1']['status'],'MEASURED')
        self.assertEqual(record['latency_batch1']['warmups_completed']['value'],10)
        self.assertEqual(len(record['latency_batch1']['samples_seconds']),100)
        self.assertEqual(record['prediction_outcomes']['counts']['PREDICTION_AVAILABLE'],100)
        self.assertEqual(record['resources']['model_only_size_bytes']['value'],self.model_path.stat().st_size)
        self.assertEqual(record['resources']['deployment_artifacts_size_bytes']['value'],sum(e['size_bytes']['value'] for e in record['artifacts']))
        self.assertEqual(record['resources']['cuda_peak_allocated_bytes']['status'],'NOT_APPLICABLE')
        self.assertEqual(len({e['path'] for e in record['artifacts']}),len(record['artifacts']))
        self.assertEqual(sum(e['role']=='model' for e in record['artifacts']),1)
        self.assertGreaterEqual(result['data_access_seconds']['value'],0)

    def test_integral_lightgbm_fixture_has_no_scaler_and_uses_same_complete_path(self):
        import joblib
        self.config=runner.read_json(runner.ROOT/runner.CONFIGS['lightgbm'])
        self.context=(self.config,self.impl,self.metadata,self.ledger)
        target=self.root/runner.CONFIGS['lightgbm'];target.write_bytes((runner.ROOT/runner.CONFIGS['lightgbm']).read_bytes())
        self.model_path=self.root/runner.REPORTS/'issue127_lightgbm_fit_01/model.joblib'
        self.model_path.parent.mkdir(parents=True)
        self.estimator,_=models.fit_model('lightgbm',self.official[:64],np.arange(64,dtype=np.int64)%2,technical=True)
        joblib.dump(self.estimator,self.model_path)
        self._authorize_fixture(family='lightgbm')
        with ExitStack() as stack:
            self._patch_context(stack)
            result=runner.measure_integral_costs(self.root,'lightgbm',self.estimator)
        self.assertEqual(len(result['warmups']),10)
        self.assertEqual(result['record']['prediction_outcomes']['counts']['PREDICTION_AVAILABLE'],100)
        self.assertEqual(result['record']['latency_batch1']['status'],'MEASURED')
        self.assertEqual(result['record']['timings']['fit_wall_seconds']['status'],'NOT_MEASURED')
        self.assertEqual(result['record']['status'],'PARTIALLY_MEASURED')
        self.assertTrue(all(0<=row['score']<=1 for row in result['measurements']))

    def test_integral_G2_drift_stops_before_predictor_without_rewriting(self):
        self._authorize_fixture();before=self.official.copy();self.official[0,0]+=.001
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(models,'predict_scores',side_effect=AssertionError('predictor reached')))
            with self.assertRaisesRegex(ValueError,'rtol=atol=0'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)
        self.assertEqual(self.official[0,0],before[0,0]+.001)

    def test_integral_corrupted_signal_rejected_by_real_DevelopmentReader(self):
        self._authorize_fixture();self.signal_path.write_bytes(b'corrupted fabricated signal')
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(models,'predict_scores',side_effect=AssertionError('predictor reached')))
            with self.assertRaisesRegex(ValueError,'firma de bytes'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)

    def test_integral_failure_stops_without_retry_and_keeps_all_denominators(self):
        self._authorize_fixture();calls=[];original=models.predict_scores
        def predict(*args):
            calls.append(None)
            if len(calls)==12:raise RuntimeError('fabricated predictor failure')
            return original(*args)
        with ExitStack() as stack:
            self._patch_context(stack)
            stack.enter_context(patch.object(models,'predict_scores',side_effect=predict))
            result=runner.measure_integral_costs(self.root,'svm',self.estimator)
        self.assertEqual(len(calls),12)
        self.assertEqual(len(result['measurements']),100)
        record=result['record']
        self.assertEqual(record['status'],'PARTIALLY_MEASURED')
        self.assertEqual(record['prediction_outcomes']['counts']['PREDICTION_AVAILABLE'],1)
        self.assertEqual(record['prediction_outcomes']['counts']['FAILURE'],1)
        self.assertEqual(record['prediction_outcomes']['counts']['NOT_MEASURED'],98)
        self.assertEqual(record['latency_batch1']['status'],'NOT_MEASURED')

    def test_integral_warmup_failure_never_measures_main_latency(self):
        self._authorize_fixture()
        with ExitStack() as stack:
            self._patch_context(stack)
            predictor=stack.enter_context(patch.object(models,'predict_scores',side_effect=ValueError('fixture')))
            result=runner.measure_integral_costs(self.root,'svm',self.estimator)
        self.assertEqual(predictor.call_count,1)
        self.assertEqual(len(result['warmups']),1)
        self.assertEqual(result['record']['prediction_outcomes']['counts']['NOT_MEASURED'],100)
        self.assertEqual(result['record']['latency_batch1']['status'],'NOT_MEASURED')

    def test_integral_inventory_rejects_hardlink_alias(self):
        self._authorize_fixture()
        duplicate=self.root/'ml/configs/rhythm_v1/g2_features_v1.json'
        duplicate.unlink();os.link(self.model_path,duplicate)
        with ExitStack() as stack:
            self._patch_context(stack)
            with self.assertRaisesRegex(ValueError,'alias'):
                runner.measure_integral_costs(self.root,'svm',self.estimator)


class ImportHelpTests(unittest.TestCase):
    def test_cold_import_default_and_help_without_scientific_io_or_torch(self):
        program = r'''
import json, os, pathlib, sys
root = pathlib.Path(sys.argv[1])
requested = sys.argv[2:]
forbidden = []
def guard(event, args):
    if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
        path = pathlib.Path(os.fsdecode(args[0])).absolute()
        if path.is_relative_to(root):
            mode, flags = args[1:3]
            write = isinstance(mode,str) and any(c in mode for c in 'wax+')
            write = write or isinstance(flags,int) and bool(flags & (os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC))
            library_or_source = (path.is_relative_to(root / 'ml/src')
                                 or path.is_relative_to(root / '.venv-ritmos'))
            if write or not library_or_source:
                forbidden.append(str(path))
                raise PermissionError('Scientific IO or repository write during import/help')
    if event == 'import' and args[0].startswith('torch'):
        raise PermissionError('No torch permitted')
sys.addaudithook(guard)
sys.path.insert(0, str(root/'ml/src/rhythm'))
import classical_g2_experiment as runner
sys.argv = ['classical_g2_experiment.py'] + requested
try:
    result = runner.main()
except SystemExit as error:
    result = error.code
assert result == 0 and not forbidden and 'torch' not in sys.modules
print(json.dumps({'forbidden':forbidden, 'torch_imported':False}))
'''
        for arguments in ([], ['--help']):
            result = subprocess.run([sys.executable, '-B', '-c', program, str(runner.ROOT), *arguments],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn('"forbidden": []', result.stdout)


if __name__ == '__main__':
    unittest.main()
