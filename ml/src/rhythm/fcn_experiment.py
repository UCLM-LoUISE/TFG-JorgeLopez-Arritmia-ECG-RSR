"""#123: FCN de desarrollo, un smoke y un cribado, sin acceso al test.

La CLI no reserva ni abre señales al importarse. Las ejecuciones son explícitas.
El entrenamiento no tiene resume ni reintento automático. La finalización solo
recarga el checkpoint ya seleccionado y conserva el intento original.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time

import numpy as np
import psutil
import torch

from attempt_ledger import AttemptLedger, load_historical_consumption
from evaluation_guards import digest_json
from operational_evaluation import evaluate_windows
from fcn_model import (FCN, fit_normalizer, normalize_windows, class_weights,
                       configure_determinism, make_optimizer, weighted_cross_entropy,
                       predict_from_logits)
from fcn_data import load_metadata, load_amplitudes, load_smoke_train, historical_baselines
from fcn_costs import measure_inference_costs, build_cost_record

CONFIG = 'ml/configs/rhythm_v1/fcn_inicial_v1.json'
IMPLEMENTATION = [CONFIG] + ['ml/src/rhythm/' + n for n in (
    'fcn_model.py', 'fcn_data.py', 'fcn_costs.py', 'fcn_experiment.py')]
FIT_ID = 'issue123_fcn_screening_01'


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def pairs(items):
        obj = {}
        for key, value in items:
            if key in obj:
                raise ValueError('Clave JSON duplicada.')
            obj[key] = value
        return obj
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def write_json(path, value, *, replace=False):
    """Persistencia atómica, sin sobrescribir entregas salvo snapshots en curso."""
    path = Path(path)
    encoded = (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                          indent=2) + '\n').encode('utf-8')
    write_bytes(path, encoded, replace=replace)


def write_bytes(path, value, *, replace=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(value)
            f.flush()
            os.fsync(f.fileno())
        if replace:
            os.replace(tmp, path)
        else:
            os.link(tmp, path)  # O_EXCL equivalente y contenido ya sincronizado.
        directory = os.open(path.parent, os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def git(root, *args):
    return subprocess.check_output(['git', '--no-optional-locks', '-C', str(root), *args],
                                   text=True).strip()


def ignored(root, *paths):
    for path in paths:
        relative = Path(path).relative_to(root).as_posix()
        result = subprocess.run(['git', '-C', str(root), 'check-ignore', '-q', relative])
        if result.returncode != 0:
            raise ValueError('Destino científico no ignorado: ' + relative)
        if Path(path).resolve() != Path(path):
            raise ValueError('Destino con alias/enlace no autorizado.')


def paths(root, config):
    reports = root / config['paths']['reports']
    models = root / config['paths']['models'] / FIT_ID
    ignored(root, reports / 'preregistration.json', models / 'checkpoint.pt')
    return reports, models


def ledger_for(root, contract):
    history = load_historical_consumption(root, contract['historical_ledger_sources'])
    path = root / contract['future_ledger_path']
    if not path.is_file():
        raise FileNotFoundError('Falta el ledger común existente. No reiniciar consumo QRS/FCN.')
    return AttemptLedger(path, history)


def states(ledger):
    return {e['attempt_id']: e['state'] for e in ledger.read()['events']}


def implementation(root):
    files = {p: sha(root / p) for p in IMPLEMENTATION}
    return {'files': files, 'sha256': digest_json(files)}


def peak_rss():
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)


def runtime_environment(batch):
    """Inventario CUDA, sin forward ni ensayo de viabilidad no contabilizado."""
    configure_determinism(seed=42, threads=4, cuda=True)
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA no accesible. No se autoriza fallback CPU.')
    driver_path = Path('/proc/driver/nvidia/version')
    if not driver_path.is_file():
        raise RuntimeError('No puede identificarse el controlador NVIDIA cargado.')
    driver = driver_path.read_text().splitlines()[0]
    # NVML puede no estar disponible. Se conservan su error y la evidencia directa.
    try:
        nvml = subprocess.run(['nvidia-smi', '--query-gpu=driver_version', '--format=csv,noheader'],
                              capture_output=True, text=True)
    except OSError as error:
        nvml = subprocess.CompletedProcess(['nvidia-smi'], 127, '', type(error).__name__)
    users = subprocess.run(['fuser', '/dev/nvidia0', '/dev/nvidiactl', '/dev/nvidia-uvm'],
                           capture_output=True, text=True)
    if users.returncode not in (0, 1):
        raise RuntimeError('No se pudo inspeccionar la ocupación de NVIDIA.')
    other = {int(v) for v in users.stdout.split() if v.isdigit()} - {os.getpid()}
    if other:
        raise RuntimeError('GPU en uso por otros procesos. No se detienen: ' + str(sorted(other)))
    if any('permission denied' in line.lower() for line in users.stderr.splitlines()):
        raise RuntimeError('Ocupación GPU no comprobable por permisos de fuser.')
    cpu = next((l.split(':', 1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines()
                if l.startswith('model name')), platform.machine())
    libraries = {'torch': torch.__version__, 'numpy': np.__version__, 'psutil': psutil.__version__}
    env = {'hardware_id': 'local_issue123_cuda0', 'cpu_model': cpu,
           'logical_cpus': psutil.cpu_count(), 'ram_bytes': psutil.virtual_memory().total,
           'gpu_model': torch.cuda.get_device_name(0), 'gpu_count': torch.cuda.device_count(),
           'cuda_available': True, 'cuda_runtime_version': torch.version.cuda,
           'cuda_driver_version': driver, 'python_version': platform.python_version(),
           'libraries': libraries, 'threads': 4, 'training_batch_size': batch, 'seed': 42,
           'determinism': {'algorithms': True, 'cudnn_benchmark': False,
                           'cudnn_deterministic': True, 'tf32': False,
                           'cublas_workspace_config': ':4096:8',
                           'cross_platform_bitwise_guarantee': False}}
    diagnostics = {'nvml_returncode': nvml.returncode,
                   'nvml_output': (nvml.stdout + nvml.stderr).strip(),
                   'other_nvidia_pids_observed': sorted(other),
                   'gpu_free_total_bytes': list(torch.cuda.mem_get_info(0)),
                   'ram_available_bytes': psutil.virtual_memory().available,
                   'disk_free_bytes': psutil.disk_usage('.').free}
    return env, diagnostics


@contextmanager
def execution_lock(reports):
    reports.mkdir(parents=True, exist_ok=True)
    with (reports / 'execution.lock').open('a') as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        previous = signal.getsignal(signal.SIGTERM)
        def interrupted(_number, _frame):
            raise KeyboardInterrupt('SIGTERM: conservar intento, sin reinicio.')
        signal.signal(signal.SIGTERM, interrupted)
        try:
            yield
        finally:
            signal.signal(signal.SIGTERM, previous)
            fcntl.flock(f, fcntl.LOCK_UN)


class ResourceLimit(RuntimeError):
    pass


class Guard:
    def __init__(self, seconds=7200, rss=10737418240):
        self.start = time.perf_counter()
        self.seconds, self.rss = seconds, rss

    def check(self):
        if time.perf_counter() - self.start > self.seconds or peak_rss() > self.rss:
            raise ResourceLimit('Límite operativo de pared/RSS excedido.')


class EarlyStopping:
    def __init__(self, patience=8):
        self.patience, self.best, self.best_epoch, self.bad = patience, None, None, 0

    def update(self, epoch, score):
        if not math.isfinite(score):
            raise ValueError('Métrica de selección no finita.')
        improved = self.best is None or score > self.best
        if improved:
            self.best, self.best_epoch, self.bad = score, epoch, 0
        else:
            self.bad += 1
        return improved, self.bad >= self.patience


def evaluate(rows, predictions, scores, identity):
    ids = [r['window_id'] for r in rows]
    return evaluate_windows(authorized_ids=ids, window_ids=ids, predicted_ids=ids,
                            y_true=[r['target_class'] for r in rows],
                            group_ids=[r['group_id'] for r in rows],
                            y_pred=predictions, scores=scores,
                            score_metadata={'kind': 'probability', 'calibrated': False,
                                            'source': 'FCN_softmax_AFIB'},
                            identity=identity, expected_identity=identity)


def infer_batches(model, x, normalizer, batch, device, guard=None, *, fixture=False):
    model.eval()
    predictions, scores = [], []
    with torch.inference_mode():
        for offset in range(0, len(x), batch):
            if guard:
                guard.check()
            value = normalize_windows(x[offset:offset + batch], normalizer, fixture=fixture)
            logits = model(torch.from_numpy(value).to(device))
            pred, probs = predict_from_logits(logits)
            predictions.extend(pred.cpu().tolist())
            scores.extend(probs[:, 1].cpu().tolist())
            if guard:
                guard.check()
    return predictions, scores


def train_epochs(model, optimizer, x, y, validation_x, validation_rows, normalizer,
                 weights, identity, directory, *, batch, max_epochs, patience,
                 device, guard, fixture=False):
    """Mismo bucle para fixtures CPU y ejecución CUDA, sin reservas ocultas."""
    selector = EarlyStopping(patience)
    rng = np.random.default_rng(42)
    curve = []
    phase = {'training_seconds': 0.0, 'validation_seconds': 0.0, 'selection_seconds': 0.0}
    sync = torch.cuda.synchronize if str(device).startswith('cuda') else lambda: None
    for epoch in range(1, max_epochs + 1):
        model.train()
        order = rng.permutation(len(y))
        numerator, denominator = 0.0, 0.0
        sync()
        start = time.perf_counter()
        for offset in range(0, len(y), batch):
            guard.check()
            indices = order[offset:offset + batch]
            inputs = normalize_windows(x[indices], normalizer, fixture=fixture)
            target = torch.as_tensor(y[indices], dtype=torch.int64, device=device)
            optimizer.zero_grad(set_to_none=True)
            logits = model(torch.from_numpy(inputs).to(device))
            loss = weighted_cross_entropy(logits, target, weights)
            if not torch.isfinite(loss):
                raise FloatingPointError('Loss no finita.')
            loss.backward()
            if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                raise FloatingPointError('Gradientes no finitos.')
            optimizer.step()
            if any(not torch.isfinite(p).all() for p in model.parameters()):
                raise FloatingPointError('Pesos no finitos.')
            count_weight = float(np.asarray(weights)[y[indices]].sum())
            numerator += float(loss.detach().cpu()) * count_weight
            denominator += count_weight
            guard.check()
        sync()
        training_seconds = time.perf_counter() - start
        start = time.perf_counter()
        predictions, scores = infer_batches(model, validation_x, normalizer, batch,
                                            device, guard, fixture=fixture)
        report = evaluate(validation_rows, predictions, scores, identity)
        sync()
        validation_seconds = time.perf_counter() - start
        start = time.perf_counter()
        improved, stop = selector.update(epoch, report['macro_f1'])
        if improved:
            state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            buffer = io.BytesIO()
            torch.save({'state_dict': state, 'normalizer': normalizer,
                        'class_weights': np.asarray(weights).tolist(), 'epoch': epoch}, buffer)
            write_bytes(directory / 'checkpoint.pt', buffer.getvalue(), replace=True)
            write_json(directory / 'selected_predictions.json',
                       {'ids': [r['window_id'] for r in validation_rows],
                        'predictions': predictions, 'scores': scores, 'metrics': report}, replace=True)
        selection_seconds = time.perf_counter() - start
        phase['training_seconds'] += training_seconds
        phase['validation_seconds'] += validation_seconds
        phase['selection_seconds'] += selection_seconds
        curve.append({'epoch': epoch, 'train_weighted_loss': numerator / denominator,
                      'validation_macro_f1': report['macro_f1'],
                      'validation_confusion': report['confusion_matrix'],
                      'improved': improved, 'patience_counter': selector.bad,
                      'training_seconds': training_seconds,
                      'validation_seconds': validation_seconds,
                      'selection_seconds': selection_seconds})
        write_json(directory / 'curve.json', curve, replace=True)
        print(json.dumps(curve[-1]), flush=True)
        guard.check()
        if stop:
            break
    return {'best_epoch': selector.best_epoch, 'best_macro_f1': selector.best,
            'epochs': len(curve), 'stop_reason': 'patience_8' if stop else 'max_epochs',
            'phase_times': phase}


def preregistration(root, config, contract, rows, impl, env, batch, *, smoke=False, retry_of=None):
    parameters = {'design_sha256': digest_json(config), 'batch': batch, 'parameters': config}
    prereg = {'category': 'technical_smoke' if smoke else 'screening', 'family': 'FCN_1D',
              'configuration_id': 'fcn_wang_nafib_v1', 'representation': 'amplitudes_3600x1',
              'seed': 42, 'protocol_ref': 'issue123_fcn_initial_v1',
              'split_sha256': contract['evaluation_identity']['split_sha256'],
              'recipe_ref': contract['evaluation_identity']['preparation_ref'],
              'configuration_sha256': digest_json(parameters),
              'population_sha256': digest_json({k: [r['window_id'] for r in v] for k, v in rows.items()}),
              'code_sha256': impl['sha256'], 'parameters': parameters,
              'environment': {'python_version': env['python_version'], 'platform': platform.platform(),
                              'libraries': env['libraries'], 'dependencies_sha256': digest_json(env['libraries'])},
              'resources': {'compute_backend': 'cuda', 'gpu_device': env['gpu_model'], 'cpu_threads': 4,
                            'maximum_wall_seconds': 7200, 'maximum_process_rss_bytes': 10737418240}}
    if smoke:
        prereg['smoke_kind'] = 'retry' if retry_of else 'initial'
        if retry_of:
            prereg['retry_of'] = retry_of
    return prereg


def check_prereg(root, reports, config):
    stored = read_json(reports / 'preregistration.json')
    if stored['implementation'] != implementation(root) or stored['design'] != config:
        raise ValueError('Código/configuración distintos de los preregistrados. No ejecutar.')
    return stored


def prepare(root, config):
    reports, models = paths(root, config)
    contract, rows = load_metadata(root)
    ledger = ledger_for(root, contract)
    if any(e.get('preregistration', {}).get('family') == 'FCN_1D' for e in ledger.read()['events']):
        raise ValueError('Ya existe intento FCN. Recuperar su estado, no preparar otra campaña.')
    if (reports / 'preregistration.json').exists() or models.exists():
        raise FileExistsError('Evidencia FCN preexistente. No sobrescribir.')
    env, diagnostics = runtime_environment(16)
    baselines = historical_baselines(root, contract, rows['validation'])
    impl = implementation(root)
    prior = ledger.read()
    with execution_lock(reports):
        write_json(reports / 'ledger_before.json', prior)
        write_json(reports / 'historical_baselines.json', baselines)
        for name in IMPLEMENTATION:
            write_bytes(reports / 'source_snapshot' / name, (root / name).read_bytes())
        record = {'created_utc': now(), 'base_commit': git(root, 'rev-parse', 'HEAD'),
                  'branch': git(root, 'branch', '--show-current'), 'design': config,
                  'implementation': impl, 'contract_hash': contract['config_hash'],
                  'population': contract['population'], 'environment': env,
                  'diagnostics': diagnostics, 'budget_before': ledger.budget(),
                  'ledger_before_sha256': sha(reports / 'ledger_before.json'),
                  'train_ids': [r['window_id'] for r in rows['train']],
                  'validation_ids': [r['window_id'] for r in rows['validation']],
                  'baseline_file_sha256': sha(reports / 'historical_baselines.json'),
                  'authorization': 'user_prompt_issue123_one_initial_smoke_and_one_screening_with_conditional_global_retries'}
        write_json(reports / 'preregistration.json', record)
    print(json.dumps({'state': 'PREREGISTERED_NO_RESERVATION', 'implementation': impl['sha256'],
                      'preregistration_sha256': sha(reports / 'preregistration.json'),
                      'budget': ledger.budget()}), flush=True)


def finish_failure(ledger, attempt, error, directory):
    state = ('INTERRUPTED' if isinstance(error, (KeyboardInterrupt, SystemExit)) else
             'CENSORED' if isinstance(error, ResourceLimit) else 'FAILED')
    evidence = {'state': state, 'exception': type(error).__name__, 'reason': str(error), 'at': now()}
    try:
        write_json(directory / 'failure.json', evidence)
    finally:
        if states(ledger).get(attempt) in ('RESERVED', 'STARTED'):
            ledger.transition(attempt, state, reason=type(error).__name__ + ': ' + str(error))


def smoke(root, config, batch):
    reports, _ = paths(root, config)
    check_prereg(root, reports, config)
    sequence = config['training']['batch_sequence']
    if batch not in sequence:
        raise ValueError('Batch fuera de la secuencia preregistrada.')
    index = sequence.index(batch)
    ids = [config['smoke']['initial_id'], *config['smoke']['retry_ids']]
    attempt = ids[index]
    contract, rows = load_metadata(root)
    ledger = ledger_for(root, contract)
    with execution_lock(reports):
        if attempt in states(ledger) or FIT_ID in states(ledger):
            raise ValueError('Invocación repetida o fit ya reservado.')
        previous = ids[index - 1] if index else None
        if previous:
            failure = read_json(reports / previous / 'failure.json')
            if failure['exception'] != 'OutOfMemoryError' or states(ledger).get(previous) != 'FAILED':
                raise ValueError('Solo retry técnico por OOM del batch previo, antes del fit.')
        env, diagnostics = runtime_environment(batch)
        entry = preregistration(root, config, contract, rows, implementation(root), env, batch,
                                smoke=True, retry_of=previous)
        directory = reports / attempt
        write_json(directory / 'preregistration.json', {'at': now(), 'entry': entry, 'environment': env,
                                                        'diagnostics': diagnostics})
        ledger.reserve(attempt, entry)
        try:
            ledger.transition(attempt, 'STARTED')
            start = time.perf_counter()
            guard = Guard()
            configure_determinism(seed=42, threads=4, cuda=True)
            torch.cuda.reset_peak_memory_stats()
            model = FCN().to('cuda:0')
            optimizer = make_optimizer(model)
            rng = np.random.default_rng(42)
            fixture = rng.normal(size=(batch, 3600, 1))
            # First synthetic batch, then a small authorized train batch. No validation.
            source = load_smoke_train(root, contract, rows, batch)
            normalizer = fit_normalizer(fixture)
            normalizer.update(mu=0.0, sigma=1.0)
            targets = (np.arange(batch) % 2,
                       np.asarray([r['target_class'] for r in rows['train'][:batch]]))
            for data, labels in zip((fixture, source), targets):
                guard.check()
                x = torch.from_numpy(normalize_windows(data, normalizer)).to('cuda:0')
                y = torch.as_tensor(labels, dtype=torch.int64, device='cuda:0')
                optimizer.zero_grad(set_to_none=True)
                loss = weighted_cross_entropy(model(x), y, np.ones(2, dtype=np.float32))
                if not torch.isfinite(loss):
                    raise FloatingPointError('Smoke loss no finita.')
                loss.backward()
                if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in model.parameters()):
                    raise FloatingPointError('Smoke gradiente no finito.')
                optimizer.step()
                if any(not torch.isfinite(p).all() for p in model.parameters()):
                    raise FloatingPointError('Smoke pesos no finitos.')
                guard.check()
            model.eval()
            expected = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            buffer = io.BytesIO()
            torch.save(expected, buffer)
            write_bytes(directory / 'technical_state.pt', buffer.getvalue())
            recovered = torch.load(directory / 'technical_state.pt', map_location='cpu', weights_only=True)
            if any(not torch.equal(expected[k], recovered[k]) for k in expected):
                raise ValueError('Smoke serialización no equivalente.')
            torch.cuda.synchronize()
            result = {'state': 'PASS', 'attempt_id': attempt, 'batch': batch, 'minibatches_total': 2,
                      'wall_seconds': time.perf_counter() - start, 'peak_rss_bytes': peak_rss(),
                      'cuda_peak_allocated_bytes': torch.cuda.max_memory_allocated(),
                      'cuda_peak_reserved_bytes': torch.cuda.max_memory_reserved(), 'at': now(),
                      'train_ids': [r['window_id'] for r in rows['train'][:batch]],
                      'targets': 'alternating_fixture_and_materialized_train_labels',
                      'normalizer': 'mu0_sigma1_artificial'}
            write_json(directory / 'result.json', result)
            ledger.transition(attempt, 'COMPLETED', result=result)
            write_json(reports / 'smoke_pass.json', result)
            print(json.dumps(result), flush=True)
        except BaseException as error:
            finish_failure(ledger, attempt, error, directory)
            raise


def fit(root, config):
    reports, models = paths(root, config)
    frozen = check_prereg(root, reports, config)
    contract, rows = load_metadata(root)
    ledger = ledger_for(root, contract)
    with execution_lock(reports):
        smoke_result = read_json(reports / 'smoke_pass.json')
        smoke_ids = [config['smoke']['initial_id'], *config['smoke']['retry_ids']]
        if (smoke_result['attempt_id'] not in smoke_ids or
                smoke_result['batch'] != config['training']['batch_sequence'][smoke_ids.index(smoke_result['attempt_id'])]):
            raise ValueError('ID/batch del smoke ajenos a la receta.')
        if smoke_result['state'] != 'PASS' or states(ledger).get(smoke_result['attempt_id']) != 'COMPLETED':
            raise ValueError('Smoke no completado.')
        events = [e for e in ledger.read()['events'] if e['attempt_id'] == smoke_result['attempt_id']]
        if (events[-1].get('result') != smoke_result or
                read_json(reports / smoke_result['attempt_id'] / 'result.json') != smoke_result):
            raise ValueError('Resultado smoke distinto del registrado en el ledger.')
        if FIT_ID in states(ledger) or models.exists():
            raise ValueError('Fit ya reservado o artefactos existentes. No repetir.')
        batch = smoke_result['batch']
        env, diagnostics = runtime_environment(batch)
        entry = preregistration(root, config, contract, rows, frozen['implementation'], env, batch)
        smoke_entry = next(e['preregistration'] for e in events if e.get('preregistration'))
        for key in ('family', 'configuration_id', 'representation', 'configuration_sha256',
                    'code_sha256', 'population_sha256', 'recipe_ref', 'split_sha256', 'parameters'):
            if smoke_entry[key] != entry[key]:
                raise ValueError('Smoke y fit difieren fuera de su categoría: ' + key)
        directory = reports / FIT_ID
        write_json(directory / 'preregistration.json', {'at': now(), 'entry': entry,
                   'environment': env, 'diagnostics': diagnostics,
                   'smoke_pass_sha256': sha(reports / 'smoke_pass.json'),
                   'preregistration_sha256': sha(reports / 'preregistration.json')})
        ledger.reserve(FIT_ID, entry)
        try:
            ledger.transition(FIT_ID, 'STARTED')
            start = time.perf_counter()
            guard = Guard(config['resources']['maximum_wall_seconds'], config['resources']['maximum_process_rss_bytes'])
            def alarm(_number, _frame):
                raise ResourceLimit('Límite de 7200 s.')
            previous = signal.signal(signal.SIGALRM, alarm)
            signal.setitimer(signal.ITIMER_REAL, guard.seconds)
            configure_determinism(seed=42, threads=4, cuda=True)
            torch.cuda.reset_peak_memory_stats()
            cpu_start = time.process_time()
            load_start = time.perf_counter()
            train_x = load_amplitudes(root, contract, rows, 'train')
            validation_x = load_amplitudes(root, contract, rows, 'validation')
            io_seconds = time.perf_counter() - load_start
            preparation_start = time.perf_counter()
            normalizer = fit_normalizer(train_x)
            y = np.asarray([r['target_class'] for r in rows['train']], dtype=np.int64)
            weights = class_weights(y)
            preparation_seconds = time.perf_counter() - preparation_start
            model = FCN().to('cuda:0')
            optimizer = make_optimizer(model)  # new process, new parameters/BN/optimizer
            models.mkdir(parents=True, exist_ok=False)
            write_json(models / 'transform.json', normalizer)
            write_json(models / 'executed_config.json', {'design': config, 'batch': batch,
                       'preregistration_sha256': sha(directory / 'preregistration.json')})
            summary = train_epochs(model, optimizer, train_x, y, validation_x, rows['validation'],
                                   normalizer, weights, contract['evaluation_identity'], models,
                                   batch=batch, max_epochs=config['training']['max_epochs'],
                                   patience=config['training']['patience'], device='cuda:0', guard=guard)
            torch.cuda.synchronize()
            guard.check()
            summary.update(at=now(), state='FIT_COMPLETED_PENDING_DELIVERY', batch=batch,
                           environment=env, io_and_hashing_seconds=io_seconds,
                           normalizer_fit_seconds=preparation_seconds,
                           fit_wall_seconds=time.perf_counter() - start,
                           process_cpu_seconds=time.process_time() - cpu_start,
                           peak_rss_bytes=peak_rss(),
                           cuda_peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                           cuda_peak_reserved_bytes=torch.cuda.max_memory_reserved(),
                           preregistration_sha256=sha(directory / 'preregistration.json'),
                           artifacts={p.name: sha(p) for p in models.iterdir() if p.is_file()})
            write_json(directory / 'training_finished.json', summary)
            print(json.dumps(summary), flush=True)
        except BaseException as error:
            finish_failure(ledger, FIT_ID, error, directory)
            raise
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            if 'previous' in locals():
                signal.signal(signal.SIGALRM, previous)


def finalize(root, config):
    """Proceso limpio: recarga autorizada y un recorrido de costes, sin fit."""
    reports, models = paths(root, config)
    check_prereg(root, reports, config)
    directory = reports / FIT_ID
    if (directory / 'result.json').exists():
        # Recuperación puramente administrativa si se cortó después de guardar
        # la entrega completa. No carga modelos ni vuelve a medir costes.
        result = verify(root, config, allow_pending=True)
        contract, _ = load_metadata(root)
        ledger = ledger_for(root, contract)
        with execution_lock(reports):
            complete_delivery(ledger, reports, directory, result['selected_epoch'])
        return verify(root, config)
    contract, rows = load_metadata(root)
    ledger = ledger_for(root, contract)
    with execution_lock(reports):
        if states(ledger).get(FIT_ID) != 'STARTED':
            raise ValueError('No hay fit completado pendiente de entrega en este intento.')
        summary = read_json(directory / 'training_finished.json')
        for name, expected in summary['artifacts'].items():
            if sha(models / name) != expected:
                raise ValueError('Artefacto de entrenamiento distinto: ' + name)
        if (directory / 'finalization_started.json').exists():
            raise RuntimeError('Finalización previa incierta. No repetir predicciones/costes automáticamente.')
        env, diagnostics = runtime_environment(summary['batch'])
        write_json(directory / 'finalization_started.json', {'at': now(), 'pid': os.getpid(),
                   'environment': env, 'diagnostics': diagnostics,
                   'training_finished_sha256': sha(directory / 'training_finished.json')})
        start = time.perf_counter()
        cpu_start = time.process_time()
        torch.cuda.reset_peak_memory_stats()
        checkpoint = torch.load(models / 'checkpoint.pt', map_location='cpu', weights_only=True)
        normalizer = read_json(models / 'transform.json')
        if checkpoint['normalizer'] != normalizer or checkpoint['epoch'] != summary['best_epoch']:
            raise ValueError('Checkpoint/transformación/época no alineados.')
        model = FCN().to('cuda:0')
        model.load_state_dict(checkpoint['state_dict'], strict=True)
        model.eval()
        before_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        loading_seconds = time.perf_counter() - start
        start = time.perf_counter()
        validation_x = load_amplitudes(root, contract, rows, 'validation')
        data_seconds = time.perf_counter() - start
        guard = Guard()
        start = time.perf_counter()
        pred, scores = infer_batches(model, validation_x, normalizer, summary['batch'], 'cuda:0', guard)
        saved = read_json(models / 'selected_predictions.json')
        if pred != saved['predictions'] or saved['ids'] != [r['window_id'] for r in rows['validation']]:
            raise ValueError('Recarga no reproduce clases/IDs del checkpoint seleccionado.')
        if not np.allclose(scores, saved['scores'], **{k: config['reload_tolerance'][k] for k in ('rtol', 'atol')}):
            raise ValueError('Recarga no reproduce scores con tolerancia preregistrada.')
        metrics = evaluate(rows['validation'], pred, scores, contract['evaluation_identity'])
        reload_seconds = time.perf_counter() - start
        baselines = historical_baselines(root, contract, rows['validation'])
        reload_record = {'ids': saved['ids'], 'predictions': pred, 'scores': scores,
                         'metrics': metrics, 'classes_exact': True,
                         'max_score_absolute_difference': float(np.max(np.abs(np.asarray(scores) - saved['scores']))),
                         'reload_tolerance': config['reload_tolerance']}
        write_json(directory / 'reload_predictions.json', reload_record)

        def one(window):
            guard.check()
            begin = time.perf_counter()
            data = normalize_windows(window[np.newaxis, ...], normalizer)
            prep_seconds = time.perf_counter() - begin
            torch.cuda.synchronize()
            begin = time.perf_counter()
            tensor = torch.from_numpy(data).to('cuda:0')
            torch.cuda.synchronize()
            transfer_seconds = time.perf_counter() - begin
            begin = time.perf_counter()
            with torch.inference_mode():
                p, probability = predict_from_logits(model(tensor))
            torch.cuda.synchronize()
            model_seconds = time.perf_counter() - begin
            begin = time.perf_counter()
            prediction, score = int(p.cpu().item()), float(probability[0, 1].cpu())
            torch.cuda.synchronize()
            transfer_seconds += time.perf_counter() - begin
            guard.check()
            return prediction, score, {'preparation_wall_seconds': prep_seconds,
                                      'transfer_wall_seconds': transfer_seconds,
                                      'model_wall_seconds': model_seconds}

        artifacts = [
            {'path': (models / 'checkpoint.pt').relative_to(root).as_posix(), 'format': 'torch_state_dict', 'role': 'model'},
            {'path': (models / 'transform.json').relative_to(root).as_posix(), 'format': 'json', 'role': 'recipe'},
            {'path': (models / 'executed_config.json').relative_to(root).as_posix(), 'format': 'json', 'role': 'recipe'},
            {'path': CONFIG, 'format': 'json', 'role': 'recipe'},
            {'path': 'ml/src/rhythm/fcn_model.py', 'format': 'python', 'role': 'implementation'}]
        counts = {'total': sum(p.numel() for p in model.parameters()),
                  'trainable': sum(p.numel() for p in model.parameters() if p.requires_grad)}
        costs, observations = measure_inference_costs(
            policy=contract['cost_policy'], validation_rows=rows['validation'], windows=validation_x,
            predict_one=one, environment=env, artifact_paths=artifacts, root=root,
            fit_wall_seconds=summary['fit_wall_seconds'], peak_rss_bytes=max(peak_rss(), summary['peak_rss_bytes']),
            peak_cuda_allocated_bytes=max(torch.cuda.max_memory_allocated(), summary['cuda_peak_allocated_bytes']),
            peak_cuda_reserved_bytes=max(torch.cuda.max_memory_reserved(), summary['cuda_peak_reserved_bytes']),
            parameter_counts=counts, synchronize=torch.cuda.synchronize)
        from cost_protocol import measurement, validate_cost_record
        for key, value in {'process_peak_RSS_bytes': max(peak_rss(), summary['peak_rss_bytes']),
                           'cuda_peak_allocated_bytes': max(torch.cuda.max_memory_allocated(), summary['cuda_peak_allocated_bytes']),
                           'cuda_peak_reserved_bytes': max(torch.cuda.max_memory_reserved(), summary['cuda_peak_reserved_bytes'])}.items():
            costs['resources'][key] = measurement(value, unit='bytes', source='maximum_of_fit_and_finalize_process_peaks')
        validate_cost_record(costs, contract['cost_policy'])
        write_json(directory / 'costs.json', costs)
        write_json(directory / 'cost_observations.json', observations)
        if costs['status'] != 'MEASURED':
            raise RuntimeError('Costes parciales conservados. Entrega incompleta, no repetir fit.')
        if any(not torch.equal(before_state[k], v.detach().cpu()) for k, v in model.state_dict().items()):
            raise ValueError('La inferencia alteró pesos o buffers BatchNorm.')
        prior = read_json(reports / 'ledger_before.json')
        current = ledger.read()
        if current['events'][:len(prior['events'])] != prior['events'] or current['historical_snapshot'] != prior['historical_snapshot']:
            raise ValueError('Historia del ledger alterada.')
        result = {'state': 'ISSUE123_COMPLETED_LOCAL', 'at': now(),
                  'attempt_id': FIT_ID, 'selected_epoch': summary['best_epoch'],
                  'epochs': summary['epochs'], 'stop_reason': summary['stop_reason'],
                  'metrics': metrics, 'baselines': baselines, 'RF_G1G2': {'state': 'NOT_PERFORMED', 'metrics': None},
                  'implementation': implementation(root), 'cost_status': costs['status'],
                  'reload_state': 'PASS', 'buffers_unchanged': True,
                  'loading_model_seconds': loading_seconds, 'loading_data_seconds': data_seconds,
                  'reload_evaluation_seconds': reload_seconds,
                  'finalization_process_cpu_seconds': time.process_time() - cpu_start,
                  'budget': ledger.budget(),
                  'artifacts': {p.relative_to(root).as_posix(): sha(p)
                                for p in [models / n for n in summary['artifacts']] +
                                [directory / n for n in ('training_finished.json', 'preregistration.json',
                                  'reload_predictions.json', 'costs.json', 'cost_observations.json')]}}
        write_json(directory / 'result.json', result)
        complete_delivery(ledger, reports, directory, summary['best_epoch'])
        print(json.dumps({'state': result['state'], 'macro_f1': metrics['macro_f1'], 'budget': ledger.budget()}), flush=True)


def complete_delivery(ledger, reports, directory, epoch):
    if states(ledger).get(FIT_ID) == 'STARTED':
        ledger.transition(FIT_ID, 'COMPLETED', result={'result_sha256': sha(directory / 'result.json'),
                          'selected_epoch': epoch, 'cost_status': 'MEASURED'})
    elif states(ledger).get(FIT_ID) != 'COMPLETED':
        raise ValueError('No se promociona un intento fallido a entrega completa.')
    if not (reports / 'ledger_after.json').exists():
        write_json(reports / 'ledger_after.json', ledger.read())


def verify(root, config, *, allow_pending=False):
    """Solo lectura y aritmética de predicciones persistidas, sin modelo/forward."""
    reports, _ = paths(root, config)
    check_prereg(root, reports, config)
    directory = reports / FIT_ID
    result = read_json(directory / 'result.json')
    if (result['state'] != 'ISSUE123_COMPLETED_LOCAL' or result['cost_status'] != 'MEASURED'
            or result['reload_state'] != 'PASS' or not result['buffers_unchanged']
            or result['implementation'] != implementation(root)):
        raise ValueError('Entrega incompleta o implementación distinta.')
    for relative, expected in result['artifacts'].items():
        if sha(root / relative) != expected:
            raise ValueError('Identidad de artefacto distinta: ' + relative)
    contract, rows = load_metadata(root)
    record = read_json(directory / 'reload_predictions.json')
    if record['ids'] != [r['window_id'] for r in rows['validation']]:
        raise ValueError('Orden de IDs persistidos distinto.')
    metrics = evaluate(rows['validation'], record['predictions'], record['scores'], contract['evaluation_identity'])
    if metrics != result['metrics'] or metrics != record['metrics']:
        raise ValueError('Métricas persistidas no reproducibles desde predicciones.')
    from cost_protocol import validate_cost_record
    costs = read_json(directory / 'costs.json')
    validate_cost_record(costs, contract['cost_policy'])
    observations = read_json(directory / 'cost_observations.json')
    rebuilt = build_cost_record(policy=contract['cost_policy'],
        observations=observations['measurements'], warmup_observations=observations['warmups'],
        environment=costs['environment'], artifacts=costs['artifacts'],
        fit_wall_seconds=costs['timings']['fit_wall_seconds']['value'],
        peak_rss_bytes=costs['resources']['process_peak_RSS_bytes']['value'],
        peak_cuda_allocated_bytes=costs['resources']['cuda_peak_allocated_bytes']['value'],
        peak_cuda_reserved_bytes=costs['resources']['cuda_peak_reserved_bytes']['value'],
        parameter_counts={k: v['value'] for k, v in costs['parameters'].items()})
    for key in ('status', 'timings', 'latency_batch1', 'prediction_outcomes'):
        if rebuilt[key] != costs[key]:
            raise ValueError('Costes no reproducibles desde observaciones: ' + key)
    ledger = ledger_for(root, contract)
    prior = read_json(reports / 'ledger_before.json')
    current = ledger.read()
    if (current['events'][:len(prior['events'])] != prior['events'] or
            current['historical_snapshot'] != prior['historical_snapshot']):
        raise ValueError('Eventos históricos del ledger alterados.')
    state = states(ledger).get(FIT_ID)
    if state == 'COMPLETED':
        terminal = [e for e in current['events'] if e['attempt_id'] == FIT_ID][-1]
        if terminal['result']['result_sha256'] != sha(directory / 'result.json'):
            raise ValueError('La entrega difiere del hash terminal del ledger.')
    elif not (allow_pending and state == 'STARTED'):
        raise ValueError('Resultado presente sin entrega terminal en ledger. Revisar sin reentrenar.')
    print(json.dumps({'state': 'VERIFY_ONLY_PASS', 'macro_f1': metrics['macro_f1'],
                      'confusion': metrics['confusion_matrix'], 'budget': ledger.budget()}), flush=True)
    return result


def fixture_check(directory):
    """Recorrido CPU fabricado, imposible seleccionar datos/ledger de producción."""
    directory = Path(directory).resolve()
    if directory.exists():
        raise FileExistsError('El fixture requiere destino nuevo y aislado.')
    directory.mkdir(parents=True)
    configure_determinism(seed=42, threads=2, cuda=False)
    rng = np.random.default_rng(42)
    x = rng.normal(size=(8, 32, 1))
    y = np.asarray([0, 1] * 4)
    val = rng.normal(size=(4, 32, 1))
    rows = [{'window_id': 'fixture_' + str(i), 'target_class': i % 2,
             'group_id': 'fixture_class_' + str(i % 2)} for i in range(4)]
    identity = {'scope': 'FABRICATED_CPU_ONLY',
                'population_ids_sha256': digest_json([r['window_id'] for r in rows]),
                'reference_rows_sha256': digest_json(rows)}
    n = fit_normalizer(x, fixture=True)
    model = FCN(window_samples=32, fixture=True)
    weights = class_weights(y)
    summary = train_epochs(model, make_optimizer(model), x, y, val, rows, n, weights,
                           identity, directory, batch=3, max_epochs=3, patience=2,
                           device='cpu', guard=Guard(), fixture=True)
    write_json(directory / 'fixture_inputs.json', {'validation_x': val.tolist(), 'rows': rows, 'identity': identity})
    write_json(directory / 'fixture_summary.json', summary)
    # Subprocess reload is part of this same tested public CLI.
    result = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()),
                             '--fixture-reload', str(directory)], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    print(result.stdout, end='')
    print('FIXTURE_CHECK_PASS_NO_SCIENTIFIC_RESERVATION', flush=True)


def fixture_reload(directory):
    directory = Path(directory).resolve()
    configure_determinism(seed=42, threads=2, cuda=False)
    raw = read_json(directory / 'fixture_inputs.json')
    checkpoint = torch.load(directory / 'checkpoint.pt', map_location='cpu', weights_only=True)
    model = FCN(window_samples=32, fixture=True)
    model.load_state_dict(checkpoint['state_dict'])
    predictions, scores = infer_batches(model, np.asarray(raw['validation_x']), checkpoint['normalizer'],
                                        3, 'cpu', fixture=True)
    saved = read_json(directory / 'selected_predictions.json')
    if predictions != saved['predictions'] or not np.allclose(scores, saved['scores'], rtol=1e-5, atol=1e-6):
        raise ValueError('Recarga ficticia no reproduce el checkpoint.')
    if evaluate(raw['rows'], predictions, scores, raw['identity'])['confusion_matrix'] != saved['metrics']['confusion_matrix']:
        raise ValueError('Evaluación ficticia diferente.')
    print('FIXTURE_RELOAD_PASS_CPU', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    for option in ('prepare', 'smoke', 'fit', 'finalize', 'verify-only'):
        group.add_argument('--' + option, action='store_true')
    group.add_argument('--fixture-check', metavar='NEW_DIRECTORY')
    group.add_argument('--fixture-reload', metavar='DIRECTORY')
    parser.add_argument('--batch', type=int, default=16, help='Smoke only, fixed sequence16/8/4')
    args = parser.parse_args()
    if args.fixture_check:
        return fixture_check(args.fixture_check)
    if args.fixture_reload:
        return fixture_reload(args.fixture_reload)
    root = Path(__file__).resolve().parents[3]
    config = read_json(root / CONFIG)
    for name, action in [('prepare', prepare), ('smoke', smoke), ('fit', fit),
                         ('finalize', finalize), ('verify_only', verify)]:
        if getattr(args, name):
            return action(root, config, args.batch) if name == 'smoke' else action(root, config)


if __name__ == '__main__':
    main()
