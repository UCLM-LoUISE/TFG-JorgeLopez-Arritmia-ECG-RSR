"""#126: un smoke técnico supervisado, sin entrenamiento científico ni datos ECG.

Importar o pedir ayuda no consulta CUDA, datos ni ledger. La CLI de ejecución
requiere configuración sellada, presupuesto existente y exclusividad observada.
La recuperación cierra el intento existente y nunca vuelve a ejecutar el modelo.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import platform
import random
import resource
import signal
import subprocess
import sys
import tempfile
import time

if __package__:
    from .attempt_ledger import AttemptLedger, TERMINAL, load_historical_consumption
    from .evaluation_guards import (digest_json, checked_path, load_evaluation_contract,
                                    SPLIT_SHA, PREPARATION_REF)
else:
    from attempt_ledger import AttemptLedger, TERMINAL, load_historical_consumption
    from evaluation_guards import (digest_json, checked_path, load_evaluation_contract,
                                   SPLIT_SHA, PREPARATION_REF)

CONFIG = 'ml/configs/rhythm_v1/tst_zerveas_supervised_v1.json'
REPORTS = 'ml/reports/rhythm_v1/issue126_tst_resource_smoke_v1'
ATTEMPT = 'issue126_tst_smoke_01'
IMPLEMENTATION = [CONFIG, 'ml/src/rhythm/tst_zerveas_model.py',
                  'ml/src/rhythm/tst_zerveas_smoke.py']
CHECKS = ('logits_finite', 'loss_finite', 'gradients_finite', 'parameters_finite',
          'buffers_finite', 'optimizer_finite', 'backward', 'optimizer_step',
          'reload_states_equal', 'reload_classes_equal', 'reload_max_abs_diff_ok')
SIGNAL_IDENTITY = {'dataset_id': 'mitbih_original', 'dataset_version': '1.0.0',
                   'channel': 'MLII', 'unit': 'mV', 'fs_hz': 360, 'length': 3600}
FIXTURE = {'fixture_id': 'ISSUE126-FABRICATED-TECHNICAL-01', 'shape': [1, 3600, 1],
           'dtype': 'float32', 'formula': '(arange(3600) % 31 - 15) / 16',
           'target': 0, 'physical_unit': 'not_physically_calibrated',
           'clinical_signal': False, 'source': 'fabricated', 'minibatches': 1}
OPTIMIZER = {'name': 'AdamW', 'lr': 0.001, 'betas': [0.9, 0.999], 'eps': 1e-8,
             'weight_decay': 0, 'foreach': False, 'fused': False,
             'zero_grad_set_to_none': True}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Clave JSON duplicada.')
            result[key] = value
        return result
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def write_json(path, value, *, replace=False):
    path = Path(path)
    if path != path.resolve():
        raise PermissionError('Destino con alias o symlink.')
    encoded = (json.dumps(value, sort_keys=True, ensure_ascii=False,
                          allow_nan=False, indent=2) + '\n').encode('utf-8')
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.' + path.name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(temporary, path)
        else:
            os.link(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)


def validate_signal_identity(identity):
    """Comprueba metadata externa, nunca deduce unidades de las amplitudes."""
    if not isinstance(identity, dict) or any(identity.get(k) != v for k, v in SIGNAL_IDENTITY.items()):
        raise PermissionError('Perfil externo incompatible con MLII/mV/360 Hz.')
    return dict(SIGNAL_IDENTITY)


def read_smoke_input(source='fabricated', split=None):
    """Este preregistro elige solo fixture: cualquier ruta real se deniega antes de E/S."""
    if source != 'fabricated' or split is not None:
        raise PermissionError('El smoke #126 solo autoriza su fixture, sin leer particiones.')
    import torch
    x = ((torch.arange(3600, dtype=torch.float32, device='cpu') % 31 - 15) / 16).reshape(1, 3600, 1)
    y = torch.tensor([0], dtype=torch.long, device='cpu')
    return x, y


def load_config(root):
    if __package__:
        from .tst_zerveas_model import architecture_spec
    else:
        from tst_zerveas_model import architecture_spec
    config = read_json(checked_path(root, CONFIG))
    if config.get('config_hash') != digest_json({k: v for k, v in config.items() if k != 'config_hash'}):
        raise ValueError('Hash canónico de configuración inválido.')
    expected = {'configuration_id': 'tst_zerveas_supervised_v1', 'schema_version': '1.0.0',
                'family': 'TST_Zerveas', 'attempt_id': ATTEMPT, 'architecture': architecture_spec(),
                'seed': 42, 'batch': 1, 'fixture': FIXTURE, 'optimizer': OPTIMIZER,
                'maximum_wall_seconds': 900, 'maximum_process_rss_bytes': 10 * 1024**3,
                'minimum_cuda_free_bytes': 4 * 1024**3, 'minimum_ram_available_bytes': 4 * 1024**3,
                'watchdog_poll_seconds': 0.2, 'retries_authorized': 0,
                'train_minibatch': 'NOT_REQUESTED', 'split_sha256': SPLIT_SHA,
                'recipe_ref': PREPARATION_REF, 'reload_tolerance': 1e-6,
                'determinism': {'sdpa': 'MATH_ONLY', 'mha_fastpath': False,
                                'algorithms': True, 'warn_only': False,
                                'cublas_workspace_config': ':4096:8',
                                'cudnn_deterministic': True, 'cudnn_benchmark': False,
                                'tf32': False, 'amp': False, 'matmul_precision': 'highest'}}
    if any(digest_json(config.get(k)) != digest_json(v) for k, v in expected.items()):
        raise ValueError('Desviación respecto al único perfil técnico autorizado.')
    validate_signal_identity(config['signal_identity'])
    return config


@contextmanager
def math_only():
    import torch
    from torch.nn.attention import sdpa_kernel, SDPBackend
    previous = torch.backends.mha.get_fastpath_enabled()
    torch.backends.mha.set_fastpath_enabled(False)
    try:
        with sdpa_kernel(SDPBackend.MATH):
            flags = {name: getattr(torch.backends.cuda, name + '_sdp_enabled')()
                     for name in ('math', 'flash', 'mem_efficient', 'cudnn')}
            if flags != {'math': True, 'flash': False, 'mem_efficient': False, 'cudnn': False}:
                raise RuntimeError('DETERMINISM_UNAVAILABLE: Math-only no verificable.')
            yield {**flags, 'mha_fastpath': torch.backends.mha.get_fastpath_enabled()}
    finally:
        torch.backends.mha.set_fastpath_enabled(previous)


def configure_determinism(cuda=False):
    import numpy as np
    import torch
    if cuda:
        if torch.cuda.is_initialized():
            raise RuntimeError('El proceso técnico requiere contexto CUDA nuevo.')
        os.environ['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
    random.seed(42)
    np.random.seed(42)
    torch.random.default_generator.manual_seed(42)
    if cuda:
        torch.manual_seed(42)
        torch.cuda.manual_seed_all(42)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True, warn_only=False)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision('highest')


def ledger_for(root, contract):
    path = checked_path(root, contract['future_ledger_path'])
    if not path.is_file():
        raise FileNotFoundError('Falta ledger común: no se crea uno sustitutorio.')
    history = load_historical_consumption(root, contract['historical_ledger_sources'])
    return AttemptLedger(path, history)


def states(ledger):
    return {e['attempt_id']: e['state'] for e in ledger.read()['events']}


def assert_budget(ledger, allow_attempt=False):
    data, budget = ledger.read(), ledger.budget()
    reservations = [e for e in data['events'] if e['state'] == 'RESERVED']
    tst = [e for e in reservations if e['preregistration']['family'] == 'TST_Zerveas']
    extra = int(bool(tst)) if allow_attempt else 0
    if ((tst and (not allow_attempt or len(tst) != 1 or tst[0]['attempt_id'] != ATTEMPT))
            or budget['prefreeze_scientific']['used'] != 4
            or budget['categories']['technical_smoke']['used'] != 1 + extra
            or budget['categories']['qrs_configuration']['used'] != 1
            or any(e['preregistration'].get('smoke_kind') == 'retry' for e in reservations)
            or any(state not in TERMINAL for aid, state in states(ledger).items() if aid != ATTEMPT)):
        raise ValueError('Presupuesto, intento previo o concurrencia incompatibles.')
    return budget


def implementation(root):
    return {p: sha(checked_path(root, p)) for p in IMPLEMENTATION}


def check_implementation(root, sealed):
    if implementation(root) != sealed['implementation']:
        raise ValueError('Implementación/configuración distinta del preregistro sellado.')


def validate_seal(root, sealed):
    check_implementation(root, sealed)
    config = load_config(root)
    contract = load_evaluation_contract(root)
    if sealed.get('config') != config or sealed.get('contract_sha256') != contract['config_hash']:
        raise ValueError('Configuración/contrato sellados incompatibles.')
    expected = {'category': 'technical_smoke', 'family': 'TST_Zerveas', 'smoke_kind': 'initial',
                'configuration_id': config['configuration_id'], 'representation': 'raw_sequence_3600x1',
                'seed': 42, 'protocol_ref': 'rhythm_evaluation_preregistration_v1/1.0.0/' + contract['config_hash'],
                'split_sha256': SPLIT_SHA, 'recipe_ref': PREPARATION_REF,
                'configuration_sha256': config['config_hash'], 'population_sha256': digest_json(FIXTURE),
                'code_sha256': digest_json(sealed['implementation']), 'parameters': config['architecture'], 'fixture': FIXTURE}
    if any(digest_json(sealed.get('entry', {}).get(k)) != digest_json(v) for k, v in expected.items()):
        raise ValueError('La entrada sellada no autoriza exactamente el único smoke técnico.')
    resources = sealed['entry']['resources']
    expected_resources = {'compute_backend': 'cuda', 'cpu_threads': 4, 'maximum_wall_seconds': 900,
                          'maximum_process_rss_bytes': 10 * 1024**3,
                          'gpu_device': sealed['resources_observed']['gpu']}
    if resources != expected_resources:
        raise ValueError('Recursos sellados distintos del perfil aprobado.')
    if sha(root / 'ml/requirements-ritmos.lock.txt') != sealed['requirements_sha256']:
        raise ValueError('Lock de dependencias modificado.')
    return config, contract


def gpu_occupancy():
    """fuser host complementa NVML. Permisos/visibilidad insuficientes bloquean."""
    if not Path('/proc/1/comm').read_text().strip() == 'systemd':
        raise RuntimeError('RESOURCE_BLOCKED: no se dispone de visibilidad de procesos del host.')
    devices = ['/dev/nvidia0', '/dev/nvidiactl', '/dev/nvidia-uvm']
    if any(not Path(p).exists() for p in devices):
        raise RuntimeError('RESOURCE_BLOCKED: faltan dispositivos NVIDIA.')
    result = subprocess.run(['fuser', *devices], capture_output=True, text=True, timeout=15)
    errors = result.stderr.lower()
    if result.returncode not in (0, 1) or any(w in errors for w in ('permission denied', 'cannot', 'error')):
        raise RuntimeError('RESOURCE_BLOCKED: ocupación no demostrada por fuser.')
    other = sorted({int(p) for p in result.stdout.split() if p.isdigit()} - {os.getpid()})
    if other:
        raise RuntimeError('RESOURCE_BLOCKED: otros procesos usan NVIDIA: ' + str(other))
    return {'method': 'host_fuser_nvidia0_ctl_uvm', 'other_nvidia_pids': other,
            'returncode': result.returncode, 'checked_utc': now()}


def runtime_environment():
    import numpy as np
    import psutil
    import torch
    started = time.perf_counter()
    configure_determinism(cuda=True)
    occupancy = gpu_occupancy()
    with math_only() as policy:
        if not torch.cuda.is_available():
            raise RuntimeError('RESOURCE_BLOCKED: CUDA no disponible.')
        free, total = torch.cuda.mem_get_info(0)
        if free < 4 * 1024**3:
            raise RuntimeError('RESOURCE_BLOCKED: menos de 4 GiB CUDA libres antes del intento.')
        if psutil.virtual_memory().available < 4 * 1024**3:
            raise RuntimeError('RESOURCE_BLOCKED: menos de 4 GiB RAM disponibles.')
        libraries = {'torch': str(torch.__version__), 'numpy': np.__version__, 'psutil': psutil.__version__}
        environment = {'python_version': platform.python_version(), 'platform': platform.platform(),
                       'libraries': libraries, 'dependencies_sha256': digest_json(libraries)}
        nvml = subprocess.run(['nvidia-smi', '--query-gpu=driver_version', '--format=csv,noheader'],
                              capture_output=True, text=True, timeout=15)
        inventory = {d.metadata['Name']: d.version for d in importlib.metadata.distributions()}
        details = {'gpu': torch.cuda.get_device_name(0), 'capability': list(torch.cuda.get_device_capability(0)),
                   'cuda_runtime': torch.version.cuda, 'free_total_bytes': [free, total],
                   'ram_total_bytes': psutil.virtual_memory().total,
                   'ram_available_bytes': psutil.virtual_memory().available,
                   'driver': Path('/proc/driver/nvidia/version').read_text().splitlines()[0],
                   'nvml_returncode': nvml.returncode, 'nvml_output': (nvml.stdout + nvml.stderr).strip(),
                   'occupancy': occupancy, 'sdpa_effective': policy,
                   'determinism_effective': {
                       'algorithms': torch.are_deterministic_algorithms_enabled(),
                       'warn_only': torch.is_deterministic_algorithms_warn_only_enabled(),
                       'cublas_workspace_config': os.environ['CUBLAS_WORKSPACE_CONFIG'],
                       'cudnn_deterministic': torch.backends.cudnn.deterministic,
                       'cudnn_benchmark': torch.backends.cudnn.benchmark,
                       'matmul_tf32': torch.backends.cuda.matmul.allow_tf32,
                       'cudnn_tf32': torch.backends.cudnn.allow_tf32,
                       'matmul_precision': torch.get_float32_matmul_precision(),
                       'autocast_cuda': torch.is_autocast_enabled('cuda'),
                       'threads': torch.get_num_threads()},
                   'installed_libraries': inventory, 'installed_libraries_sha256': digest_json(inventory),
                   'preflight_seconds': time.perf_counter() - started}
    return environment, details


def prepare(root):
    """Verificación/seal sin reserva ni forward, ejecutada en proceso propio."""
    config = load_config(root)
    contract = load_evaluation_contract(root)
    if config['contract_sha256'] != contract['config_hash']:
        raise ValueError('Contrato #120 distinto.')
    signal_contract = 'docs/architecture/issue_94_contrato_senal_procesamiento_inferencia.md'
    if (config['signal_identity']['contract_path'] != signal_contract
            or config['signal_identity']['contract_sha256'] != sha(root / signal_contract)):
        raise ValueError('Contrato de señal distinto del perfil declarado.')
    ledger = ledger_for(root, contract)
    budget = assert_budget(ledger)
    directory = checked_path(root, REPORTS)
    for target in ('preregistration.json', 'checkpoint.pt'):
        subprocess.run(['git', '-C', str(root), 'check-ignore', '-q', REPORTS + '/' + target], check=True)
    if (directory / 'preregistration.json').exists():
        raise FileExistsError('Preregistro ya sellado: no sobrescribir.')
    environment, details = runtime_environment()
    refs = implementation(root)
    entry = {'category': 'technical_smoke', 'family': 'TST_Zerveas', 'smoke_kind': 'initial',
             'configuration_id': config['configuration_id'], 'representation': 'raw_sequence_3600x1',
             'seed': 42, 'protocol_ref': 'rhythm_evaluation_preregistration_v1/1.0.0/' + contract['config_hash'],
             'split_sha256': SPLIT_SHA, 'recipe_ref': PREPARATION_REF,
             'configuration_sha256': config['config_hash'], 'population_sha256': digest_json(FIXTURE),
             'code_sha256': digest_json(refs), 'environment': environment,
             'resources': {'compute_backend': 'cuda', 'cpu_threads': 4, 'maximum_wall_seconds': 900,
                           'maximum_process_rss_bytes': 10 * 1024**3, 'gpu_device': details['gpu']},
             'parameters': config['architecture'], 'fixture': FIXTURE}
    sealed = {'sealed_utc': now(), 'entry': entry, 'implementation': refs, 'resources_observed': details,
              'config': config, 'budget_before': budget, 'ledger_before_sha256': sha(ledger.path),
              'contract_sha256': contract['config_hash'],
              'future_train_population_sha256': contract['population']['train']['window_ids_sha256'],
              'requirements_sha256': sha(root / 'ml/requirements-ritmos.lock.txt')}
    snapshot = directory / 'ledger_before.json'
    if not snapshot.exists():
        write_json(snapshot, ledger.read())
    if sha(snapshot) != sealed['ledger_before_sha256']:
        raise ValueError('Snapshot previo no coincide byte a byte con el ledger.')
    validate_seal(root, sealed)
    write_json(directory / 'preregistration.json', sealed)
    return {'status': 'PREREGISTERED_NOT_RESERVED', 'preregistration_sha256': sha(directory / 'preregistration.json'),
            'gpu': details['gpu'], 'free_total_bytes': details['free_total_bytes']}


def _h2_require(condition, message):
    if not condition:
        raise ValueError('Evidencia H2 inválida: ' + message)


def _h2_number(value, name, *, integer=False, positive=False):
    import math
    _h2_require(type(value) in ((int,) if integer else (int, float)), name + ': tipo numérico')
    _h2_require(math.isfinite(value) and (value > 0 if positive else value >= 0), name + ': rango/finitud')
    return value


def _h2_object(value, name):
    _h2_require(isinstance(value, dict), name + ': objeto requerido')
    return value


def _h2_same(actual, expected, name):
    _h2_require(digest_json(actual) == digest_json(expected), name + ': identidad/estructura')


def _validate_checkpoint(path, config_hash):
    """Carga segura solo CPU. Verifica estados reales sin ejecutar la red."""
    import torch
    if __package__:
        from .tst_zerveas_model import TSTZerveas
    else:
        from tst_zerveas_model import TSTZerveas
    path = Path(path)
    _h2_require(path.is_file() and not path.is_symlink() and path == path.resolve(), 'checkpoint regular')
    try:
        payload = torch.load(path, weights_only=True, map_location='cpu')
    except Exception as error:
        raise ValueError('Evidencia H2 inválida: checkpoint no cargable de forma segura en CPU') from error
    _h2_object(payload, 'checkpoint')
    _h2_require(set(payload) == {'model', 'optimizer', 'configuration_sha256', 'technical_only'}, 'checkpoint keys')
    _h2_require(payload['configuration_sha256'] == config_hash and payload['technical_only'] is True,
                'checkpoint configuración/procedencia')
    state = _h2_object(payload['model'], 'model state')
    saved_rng = torch.random.get_rng_state()
    try:
        expected_model = TSTZerveas()  # Solo construcción CPU para comparar schema.
    finally:
        torch.random.set_rng_state(saved_rng)
    expected = expected_model.state_dict()
    _h2_require(set(state) == set(expected), 'model state keys')
    for name, template in expected.items():
        value = state[name]
        _h2_require(type(value) is torch.Tensor and value.device.type == 'cpu'
                    and value.layout == torch.strided and value.shape == template.shape
                    and value.dtype == template.dtype and bool(torch.isfinite(value).all()),
                    'tensor modelo ' + name)
        if name.endswith('running_var'):
            _h2_require(bool((value >= 0).all()), 'BN varianza negativa')
        if name.endswith('num_batches_tracked'):
            _h2_require(value.item() == 1, 'BN requiere un minibatch técnico')
    optimizer = _h2_object(payload['optimizer'], 'optimizer')
    _h2_require(set(optimizer) == {'state', 'param_groups'}, 'optimizer keys')
    _h2_require(type(optimizer['param_groups']) is list and len(optimizer['param_groups']) == 1,
                'un grupo AdamW')
    parameters = list(expected_model.parameters())
    reference = torch.optim.AdamW(parameters, lr=.001, betas=(.9, .999), eps=1e-8,
                                  weight_decay=0, foreach=False, fused=False).state_dict()
    _h2_same(optimizer['param_groups'], reference['param_groups'], 'AdamW hyperparameters y IDs')
    states = _h2_object(optimizer['state'], 'AdamW states')
    ids = reference['param_groups'][0]['params']
    _h2_require(all(type(key) is int for key in states) and set(states) == set(ids), 'AdamW estados completos')
    for identifier, parameter in zip(ids, parameters):
        item = _h2_object(states[identifier], 'AdamW state')
        _h2_require(set(item) == {'step', 'exp_avg', 'exp_avg_sq'}, 'AdamW state keys')
        for name, value in item.items():
            shape = torch.Size([]) if name == 'step' else parameter.shape
            _h2_require(type(value) is torch.Tensor and value.device.type == 'cpu'
                        and value.layout == torch.strided and value.shape == shape
                        and value.dtype == torch.float32 and bool(torch.isfinite(value).all()),
                        'AdamW tensor ' + name)
        _h2_require(item['step'].item() == 1 and bool((item['exp_avg_sq'] >= 0).all()), 'AdamW paso/momentos')
    return {'checkpoint_validation': 'PASS', 'load_device': 'cpu', 'weights_only': True,
            'trainable_parameters': 758274, 'optimizer_steps': 1}


def _validate_pass_evidence(result, directory, attempt_id):
    """Éxito requiere telemetría coherente y checkpoint real, no solo banderas."""
    result = validate_result_object(result, attempt_id)
    if __package__:
        from .tst_zerveas_model import architecture_spec
    else:
        from tst_zerveas_model import architecture_spec
    directory = Path(directory)
    seal_path = directory / 'preregistration.json'
    sealed = _h2_object(read_json(seal_path), 'preregistration')
    config = _h2_object(sealed.get('config'), 'config')
    entry = _h2_object(sealed.get('entry'), 'entry')
    config_hash = config.get('config_hash')
    _h2_require(type(config_hash) is str and len(config_hash) == 64
                and all(character in '0123456789abcdef' for character in config_hash), 'configuration SHA')
    _h2_same(config_hash, digest_json({k: v for k, v in config.items() if k != 'config_hash'}), 'config canónica')
    _h2_require(attempt_id == ATTEMPT and result.get('attempt_id') == attempt_id
                and result.get('status') == 'SMOKE_PASS' and result.get('technical_only') is True,
                'intento/estado/procedencia técnica')
    _h2_require(result.get('configuration_sha256') == config_hash
                and result.get('preregistration_sha256') == sha(seal_path), 'identidades del resultado')
    expected_config = {'configuration_id': 'tst_zerveas_supervised_v1', 'architecture': architecture_spec(),
        'seed': 42, 'batch': 1, 'fixture': FIXTURE, 'optimizer': OPTIMIZER,
        'maximum_wall_seconds': 900, 'maximum_process_rss_bytes': 10 * 1024**3,
        'minimum_cuda_free_bytes': 4 * 1024**3, 'minimum_ram_available_bytes': 4 * 1024**3,
        'reload_tolerance': 1e-6, 'retries_authorized': 0, 'train_minibatch': 'NOT_REQUESTED',
        'determinism': {'sdpa': 'MATH_ONLY', 'mha_fastpath': False, 'algorithms': True,
            'warn_only': False, 'cublas_workspace_config': ':4096:8', 'cudnn_deterministic': True,
            'cudnn_benchmark': False, 'tf32': False, 'amp': False, 'matmul_precision': 'highest'}}
    for key, value in expected_config.items():
        _h2_same(config.get(key), value, 'config.' + key)
    expected_entry = {'configuration_sha256': config_hash, 'family': 'TST_Zerveas',
        'configuration_id': 'tst_zerveas_supervised_v1', 'fixture': FIXTURE,
        'category': 'technical_smoke', 'smoke_kind': 'initial', 'seed': 42,
        'split_sha256': SPLIT_SHA, 'recipe_ref': PREPARATION_REF,
        'population_sha256': digest_json(FIXTURE), 'representation': 'raw_sequence_3600x1',
        'parameters': architecture_spec(), 'code_sha256': digest_json(_h2_object(sealed.get('implementation'), 'implementation')),
        'protocol_ref': 'rhythm_evaluation_preregistration_v1/1.0.0/' + config['contract_sha256']}
    for key, value in expected_entry.items():
        _h2_same(entry.get(key), value, 'entry.' + key)
    _h2_require(type(result.get('effective_minibatches')) is int and result['effective_minibatches'] == 1,
                'un minibatch efectivo')
    _h2_require(result.get('science_fit') == 'NOT_PERFORMED'
                and result.get('train_minibatch') == 'NOT_EXECUTED_NOT_REQUESTED', 'alcance')
    _h2_same(result.get('input'), {'shape': [1, 3600, 1], 'dtype': 'torch.float32', 'fixture': FIXTURE}, 'input')
    _h2_same(result.get('target'), {'shape': [1], 'dtype': 'torch.int64', 'values': [0],
                                   'source': 'fabricated_technical_loss_only'}, 'target')
    _h2_same(result.get('logits_shape'), [1, 2], 'logits shape')
    _h2_require(result.get('logits_dtype') == 'torch.float32', 'logits dtype')
    checks = _h2_object(result.get('checks'), 'checks')
    _h2_require(all(checks.get(key) is True for key in CHECKS), 'checks de finitud/pasos/recarga')
    topology = {'profile': 'PRODUCTION', 'input_shape': ['B', 3600, 1],
        'projected_shape': ['B', 3600, 64], 'positions_shape': [1, 3600, 64],
        'encoder_output_shape': ['B', 3600, 64], 'flatten_shape': ['B', 230400],
        'logits_shape': ['B', 2], 'parameters': {'total': 758274, 'trainable': 758274},
        'parameter_groups': {'projection': 128, 'positions': 230400,
                             'encoder_blocks': [33472, 33472], 'classifier': 460802},
        'batch_norm': [{'channels': 64, 'eps': 1e-5, 'momentum': .1, 'affine': True,
                        'track_running_stats': True} for _ in range(4)]}
    _h2_same(result.get('topology'), topology, 'topología')
    policy = {'math': True, 'flash': False, 'mem_efficient': False, 'cudnn': False, 'mha_fastpath': False}
    _h2_same(result.get('sdpa_effective'), policy, 'SDPA')
    initial = _h2_object(result.get('resources_initial'), 'resources_initial')
    _h2_same(initial.get('sdpa_effective'), policy, 'SDPA inicial')
    deterministic = {'algorithms': True, 'warn_only': False, 'cublas_workspace_config': ':4096:8',
        'cudnn_deterministic': True, 'cudnn_benchmark': False, 'matmul_tf32': False,
        'cudnn_tf32': False, 'matmul_precision': 'highest', 'autocast_cuda': False, 'threads': 4}
    _h2_same(initial.get('determinism_effective'), deterministic, 'determinismo')
    environment = _h2_object(result.get('environment'), 'environment')
    _h2_same(environment, entry.get('environment'), 'entorno sellado')
    libraries = _h2_object(environment.get('libraries'), 'libraries')
    _h2_require(all(type(libraries.get(k)) is str and libraries[k] for k in ('torch', 'numpy', 'psutil'))
                and all(type(environment.get(k)) is str and environment[k] for k in ('python_version', 'platform'))
                and environment.get('dependencies_sha256') == digest_json(libraries), 'entorno observado')
    sealed_resources = _h2_object(sealed.get('resources_observed'), 'resources_observed')
    _h2_require(type(initial.get('gpu')) is str and bool(initial['gpu'])
                and initial['gpu'] == sealed_resources.get('gpu')
                and type(initial.get('cuda_runtime')) is str and bool(initial['cuda_runtime']), 'GPU/runtime')
    capability = initial.get('capability')
    _h2_require(type(capability) is list and len(capability) == 2
                and all(type(value) is int and value >= 0 for value in capability)
                and capability[0] > 0, 'capacidad GPU')
    for field in ('driver', 'nvml_output'):
        _h2_require(type(initial.get(field)) is str and bool(initial[field]), field)
    _h2_require(type(initial.get('nvml_returncode')) is int, 'NVML estado explícito')
    def occupancy(value, name):
        value = _h2_object(value, name)
        _h2_require(value.get('method') == 'host_fuser_nvidia0_ctl_uvm'
                    and value.get('other_nvidia_pids') == []
                    and type(value.get('returncode')) is int and value['returncode'] in (0, 1)
                    and type(value.get('checked_utc')) is str and value['checked_utc'], name)
    occupancy(initial.get('occupancy'), 'ocupación inicial')
    occupancy(result.get('occupancy_final'), 'ocupación final')
    memory = _h2_object(result.get('cuda_memory'), 'cuda_memory')
    def memory_pair(value, name):
        _h2_require(type(value) is list and len(value) == 2, name)
        free = _h2_number(value[0], name + '.free', integer=True)
        total = _h2_number(value[1], name + '.total', integer=True, positive=True)
        _h2_require(free <= total, name + ': free > total')
        return free, total
    free_start, total = memory_pair(initial.get('free_total_bytes'), 'CUDA inicial')
    free_final, total_final = memory_pair(memory.get('free_total_final_bytes'), 'CUDA final')
    _h2_require(total_final == total and free_start >= config['minimum_cuda_free_bytes'], 'memoria GPU inicial/final')
    for name in ('allocated_bytes', 'reserved_bytes', 'max_allocated_bytes', 'max_reserved_bytes'):
        _h2_number(memory.get(name), 'CUDA.' + name, integer=True, positive=True)
    allocated, reserved = memory['allocated_bytes'], memory['reserved_bytes']
    peak_allocated, peak_reserved = memory['max_allocated_bytes'], memory['max_reserved_bytes']
    _h2_require(allocated <= reserved <= peak_reserved <= total and allocated <= peak_allocated <= peak_reserved
                and reserved + free_final <= total, 'memoria CUDA físicamente incoherente')
    ram_total = _h2_number(initial.get('ram_total_bytes'), 'RAM total', integer=True, positive=True)
    ram_free = _h2_number(initial.get('ram_available_bytes'), 'RAM disponible', integer=True, positive=True)
    rss_start = _h2_number(result.get('rss_initial_bytes'), 'RSS inicial', integer=True, positive=True)
    rss_peak = _h2_number(result.get('rss_peak_bytes'), 'RSS pico', integer=True, positive=True)
    _h2_require(config['minimum_ram_available_bytes'] <= ram_free <= ram_total
                and rss_start <= rss_peak <= min(ram_total, config['maximum_process_rss_bytes']), 'RAM/RSS límites')
    _h2_require(result.get('rss_method') == 'Linux getrusage RUSAGE_SELF high_water, includes process initialization',
                'RSS método')
    phases = ('construction', 'transfer', 'forward', 'loss', 'backward', 'optimizer_step',
              'save', 'fixed_eval', 'reload_construction', 'reload', 'reload_fixed_eval')
    timings = _h2_object(result.get('timings_seconds'), 'timings_seconds')
    _h2_require(set(timings) == set(phases), 'fases medidas completas')
    for name in phases:
        _h2_number(timings[name], 'timing.' + name, positive=True)
    preflight = _h2_number(initial.get('preflight_seconds'), 'preflight seconds', positive=True)
    wall = _h2_number(result.get('wall_seconds'), 'wall seconds', positive=True)
    _h2_require(sum(timings.values()) + preflight <= wall + 1e-6
                and wall <= config['maximum_wall_seconds'], 'tiempos incoherentes')
    try:
        started = datetime.fromisoformat(result['started_utc'])
        finished = datetime.fromisoformat(result['finished_utc'])
        _h2_require(started.tzinfo is not None and finished.tzinfo is not None and started <= finished, 'fechas')
    except (KeyError, TypeError) as error:
        raise ValueError('Evidencia H2 inválida: fechas') from error
    _h2_number(result.get('technical_loss_not_predictive_metric'), 'pérdida técnica')
    difference = _h2_number(result.get('reload_max_abs_diff'), 'recarga diferencia')
    tolerance = _h2_number(result.get('reload_tolerance'), 'recarga tolerancia', positive=True)
    _h2_require(tolerance == config['reload_tolerance'] == 1e-6 and difference <= tolerance, 'tolerancia recarga')
    checkpoint = _h2_object(result.get('checkpoint'), 'checkpoint manifest')
    checkpoint_path = directory / 'checkpoint.pt'
    _h2_require(checkpoint.get('path') == 'checkpoint.pt' and checkpoint_path.is_file()
                and not checkpoint_path.is_symlink() and checkpoint_path == checkpoint_path.resolve(), 'checkpoint path')
    size = _h2_number(checkpoint.get('bytes'), 'checkpoint bytes', integer=True, positive=True)
    _h2_require(size == checkpoint_path.stat().st_size and checkpoint.get('sha256') == sha(checkpoint_path),
                'checkpoint SHA/tamaño')
    validate_checkpoint(checkpoint_path, config_hash)
    return True


def validate_checkpoint(path, config_hash):
    try:
        return _validate_checkpoint(path, config_hash)
    except (KeyError, TypeError, AttributeError, OverflowError, OSError) as error:
        raise ValueError('Evidencia H2 inválida: schema/checkpoint CPU') from error


def validate_pass_evidence(result, directory, attempt_id):
    try:
        return _validate_pass_evidence(result, directory, attempt_id)
    except (KeyError, TypeError, AttributeError, OverflowError, OSError) as error:
        raise ValueError('Evidencia H2 inválida: schema/telemetría') from error


def _pass_result(result, directory, attempt_id):
    try:
        validate_pass_evidence(result, directory, attempt_id)
        return True
    except (ValueError, OSError, KeyError, TypeError):
        return False


def validate_result_object(result, attempt_id):
    """Valida el sobre incluso para fallos: JSON parseable no implica objeto."""
    if not isinstance(result, dict):
        raise ValueError('result.json debe contener un objeto JSON.')
    if result.get('attempt_id') != attempt_id:
        raise ValueError('Identidad de intento incompatible en result.json.')
    status = result.get('status')
    allowed = {'SMOKE_PASS', 'OOM', 'NONFINITE', 'DETERMINISM_UNAVAILABLE',
               'RESOURCE_BLOCKED', 'INTERRUPTED', 'NOT_EXECUTED', 'FAILED',
               'TIMEOUT', 'RSS_LIMIT'}
    if not isinstance(status, str) or status not in allowed:
        raise ValueError('Estado ausente, desconocido o de tipo incorrecto.')
    for key in ('checks', 'checkpoint', 'cuda_memory', 'timings_seconds', 'topology',
                'input', 'target', 'environment', 'resources_initial', 'sdpa_effective'):
        if key in result and not isinstance(result[key], dict):
            raise ValueError('Objeto obligatorio de tipo incorrecto: ' + key)
    if 'reason' in result and (not isinstance(result['reason'], str) or not result['reason'].strip()):
        raise ValueError('El motivo de fallo debe ser texto no vacío.')
    if status != 'SMOKE_PASS' and 'reason' not in result:
        raise ValueError('Falta el motivo trazable del fallo.')
    return result


def _validate_completed_evidence(ledger, attempt_id, directory, result):
    validate_pass_evidence(result, directory, attempt_id)
    sealed = read_json(Path(directory) / 'preregistration.json')
    reservations = [e for e in ledger.read()['events']
                    if e['attempt_id'] == attempt_id and e['state'] == 'RESERVED']
    if len(reservations) != 1 or sealed['entry'] != reservations[0]['preregistration']:
        raise ValueError('El resultado no corresponde a la reserva original.')


def reconcile(ledger, attempt_id, directory):
    """Solo reconcilia evidencia persistida. Nunca reserva ni ejecuta CUDA."""
    current = states(ledger).get(attempt_id)
    if current in TERMINAL:
        if current == 'COMPLETED':
            path = Path(directory) / 'result.json'
            result = validate_result_object(read_json(path), attempt_id)
            _validate_completed_evidence(ledger, attempt_id, directory, result)
            event = [e for e in ledger.read()['events'] if e['attempt_id'] == attempt_id][-1]
            terminal_result = event.get('result')
            if not isinstance(terminal_result, dict) or terminal_result.get('result_sha256') != sha(path):
                raise ValueError('Resultado distinto del cierre ya registrado.')
        return current
    if current not in ('RESERVED', 'STARTED'):
        raise ValueError('No existe intento reservado para reconciliar.')
    marker = Path(directory) / 'worker_started.json'
    if marker.exists():
        import psutil
        try:
            owner = read_json(marker)
            if (not isinstance(owner, dict) or type(owner.get('pid')) is not int or owner['pid'] <= 0
                    or type(owner.get('create_time')) not in (int, float)
                    or not math.isfinite(owner['create_time']) or owner['create_time'] <= 0):
                raise ValueError('Identidad de worker inválida.')
        except (ValueError, OSError) as error:
            raise RuntimeError('Worker indeterminado: recuperación bloqueada por marcador inválido.') from error
        try:
            process = psutil.Process(owner['pid'])
            if (process.create_time() == owner['create_time']
                    and process.status() != psutil.STATUS_ZOMBIE):
                raise RuntimeError('Worker aún activo: no reconciliar ni repetir.')
        except psutil.NoSuchProcess:
            pass
        except psutil.Error as error:
            raise RuntimeError('Worker indeterminado: no se puede comprobar su estado.') from error
    path = Path(directory) / 'result.json'
    state, reason = 'INTERRUPTED', 'Sin resultado persistido, no se reejecuta.'
    if path.is_file():
        try:
            result = validate_result_object(read_json(path), attempt_id)
            status = result['status']
            if status == 'SMOKE_PASS':
                if current != 'STARTED':
                    raise ValueError('No se puede completar un intento que no llegó a STARTED.')
                _validate_completed_evidence(ledger, attempt_id, directory, result)
                ledger.transition(attempt_id, 'COMPLETED', result={'result_sha256': sha(path)})
                return 'COMPLETED'
            state = {'TIMEOUT': 'CENSORED', 'RSS_LIMIT': 'CENSORED', 'INTERRUPTED': 'INTERRUPTED',
                     'RESOURCE_BLOCKED': 'BLOCKED'}.get(status, 'FAILED')
            reason = result.get('reason') or ('Resultado no acredita éxito: ' + str(status))
        except (ValueError, OSError, KeyError, TypeError) as error:
            state, reason = 'FAILED', 'Evidencia inválida: ' + type(error).__name__ + ': ' + str(error)
    ledger.transition(attempt_id, state, reason=reason, result={'result_sha256': sha(path)} if path.is_file() else None)
    return state


def supervise(process, ledger, attempt_id, directory, maximum_wall_seconds=900,
              maximum_rss_bytes=10 * 1024**3, poll_seconds=0.2):
    import psutil
    begin, peak, failure, reason = time.perf_counter(), 0, None, None
    try:
        while process.poll() is None:
            elapsed = time.perf_counter() - begin
            try:
                rss = psutil.Process(process.pid).memory_info().rss
                peak = max(peak, rss)
            except psutil.NoSuchProcess:
                continue
            if elapsed > maximum_wall_seconds:
                failure = 'TIMEOUT'
                break
            if rss > maximum_rss_bytes:
                failure = 'RSS_LIMIT'
                break
            time.sleep(poll_seconds)
    except (KeyboardInterrupt, SystemExit):
        failure = 'INTERRUPTED'
    except Exception as error:
        failure = 'INTERRUPTED'
        reason = type(error).__name__ + ': ' + str(error)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
        path = Path(directory) / 'result.json'
        if failure:
            # Una evidencia parcial del hijo se conserva aparte, sin atribuir PASS.
            if path.exists():
                try:
                    write_json(Path(directory) / 'child_result_before_stop.json', read_json(path))
                except (ValueError, OSError):
                    # Se conserva el hash de bytes corruptos, sin aceptarlos como resultado.
                    write_json(Path(directory) / 'invalid_child_result.json', {'sha256': sha(path)})
            write_json(path, {'attempt_id': attempt_id, 'status': failure,
                             'reason': reason or ('Supervisor: ' + failure)}, replace=True)
        elif process.returncode != 0 and path.exists():
            try:
                partial = read_json(path)
            except (ValueError, OSError):
                partial = {}
            if isinstance(partial, dict) and partial.get('status') == 'SMOKE_PASS':
                write_json(Path(directory) / 'child_result_before_stop.json', partial)
                write_json(path, {'attempt_id': attempt_id, 'status': 'INTERRUPTED',
                                 'reason': 'El proceso no terminó correctamente.'}, replace=True)
        write_json(Path(directory) / 'supervisor.json', {'wall_seconds': time.perf_counter() - begin,
                   'sampled_child_rss_peak_bytes': peak, 'poll_seconds': poll_seconds,
                   'returncode': process.returncode, 'failure': failure})
        return reconcile(ledger, attempt_id, directory)


def worker(root):
    """Hijo de una reserva STARTED: un minibatch, checkpoint y recarga."""
    import psutil
    import torch
    import ctypes
    if __package__:
        from .tst_zerveas_model import TSTZerveas
    else:
        from tst_zerveas_model import TSTZerveas
    directory = checked_path(root, REPORTS)
    sealed = read_json(directory / 'preregistration.json')
    config, contract = validate_seal(root, sealed)
    ledger = ledger_for(root, contract)
    if states(ledger).get(ATTEMPT) != 'STARTED':
        raise PermissionError('El worker exige el intento STARTED ya reservado.')
    reservations = [e for e in ledger.read()['events'] if e['attempt_id'] == ATTEMPT and e['state'] == 'RESERVED']
    if len(reservations) != 1 or reservations[0]['preregistration'] != sealed['entry']:
        raise PermissionError('La reserva no coincide con el preregistro.')
    parent = int(os.environ.get('ISSUE126_SUPERVISOR_PID', '0'))
    if parent <= 1 or os.getppid() != parent:
        raise PermissionError('El worker requiere su supervisor activo.')
    # Si el padre muere abruptamente, Linux termina al hijo. Recuperación posterior
    # reconcilia la misma reserva, sin volver a ejecutar una actualización.
    if ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGTERM) != 0 or os.getppid() != parent:
        raise RuntimeError('No se puede establecer la guarda de vida del supervisor.')
    write_json(directory / 'worker_started.json', {'pid': os.getpid(),
               'create_time': psutil.Process().create_time(), 'started_utc': now()})
    def interrupted(_number, _frame):
        raise KeyboardInterrupt('SIGTERM del supervisor.')
    signal.signal(signal.SIGTERM, interrupted)
    result = {'attempt_id': ATTEMPT, 'started_utc': now(), 'status': 'NOT_EXECUTED',
              'preregistration_sha256': sha(directory / 'preregistration.json'),
              'effective_minibatches': 0, 'train_minibatch': 'NOT_EXECUTED_NOT_REQUESTED',
              'checks': {}, 'timings_seconds': {}, 'science_fit': 'NOT_PERFORMED',
              'technical_only': True, 'configuration_sha256': config['config_hash'],
              'reload_tolerance': config['reload_tolerance']}
    phase, start = 'resource_preflight', time.perf_counter()
    try:
        environment, actual = runtime_environment()
        if environment != sealed['entry']['environment'] or actual['gpu'] != sealed['resources_observed']['gpu']:
            raise RuntimeError('RESOURCE_BLOCKED: entorno cambiado después del preregistro.')
        result['environment'] = environment
        result['resources_initial'] = actual
        result['rss_initial_bytes'] = psutil.Process().memory_info().rss
        torch.cuda.reset_peak_memory_stats(0)
        def measured(name, operation):
            nonlocal phase
            phase = name
            torch.cuda.synchronize()
            begin = time.perf_counter()
            value = operation()
            torch.cuda.synchronize()
            result['timings_seconds'][name] = time.perf_counter() - begin
            return value
        def finite(values, name):
            if not all(bool(torch.isfinite(t).all()) for t in values):
                raise FloatingPointError('NONFINITE: ' + name)
            result['checks'][name] = True
        with math_only() as policy:
            result['sdpa_effective'] = policy
            model = measured('construction', lambda: TSTZerveas().to('cuda:0'))
            result['topology'] = model.topology()
            optimizer = torch.optim.AdamW(model.parameters(), lr=0.001, betas=(0.9, 0.999),
                eps=1e-8, weight_decay=0, foreach=False, fused=False)
            x, y = read_smoke_input()
            x, y = measured('transfer', lambda: (x.to('cuda:0'), y.to('cuda:0')))
            result['input'] = {'shape': list(x.shape), 'dtype': str(x.dtype), 'fixture': FIXTURE}
            result['target'] = {'shape': list(y.shape), 'dtype': str(y.dtype),
                                'values': y.tolist(), 'source': 'fabricated_technical_loss_only'}
            model.train()
            optimizer.zero_grad(set_to_none=True)
            logits = measured('forward', lambda: model(x))
            finite([logits], 'logits_finite')
            result['logits_shape'] = list(logits.shape)
            result['logits_dtype'] = str(logits.dtype)
            loss = measured('loss', lambda: torch.nn.functional.cross_entropy(logits, y))
            finite([loss], 'loss_finite')
            result['technical_loss_not_predictive_metric'] = loss.item()
            measured('backward', loss.backward)
            result['checks']['backward'] = True
            gradients = [p.grad for p in model.parameters()]
            if any(g is None for g in gradients):
                raise RuntimeError('Falta gradiente de un parámetro entrenable.')
            finite(gradients, 'gradients_finite')
            measured('optimizer_step', optimizer.step)
            result['checks']['optimizer_step'] = True
            finite(list(model.parameters()), 'parameters_finite')
            finite(list(model.buffers()), 'buffers_finite')
            finite([v for state in optimizer.state.values() for v in state.values() if torch.is_tensor(v)], 'optimizer_finite')
            result['effective_minibatches'] = 1
            checkpoint = directory / 'checkpoint.pt'
            if checkpoint.exists():
                raise FileExistsError('No sobrescribir checkpoint técnico.')
            def save():
                with checkpoint.open('xb') as stream:
                    torch.save({'model': model.state_dict(), 'optimizer': optimizer.state_dict(),
                                'configuration_sha256': config['config_hash'], 'technical_only': True}, stream)
                    stream.flush()
                    os.fsync(stream.fileno())
            measured('save', save)
            result['checkpoint'] = {'path': checkpoint.name, 'sha256': sha(checkpoint), 'bytes': checkpoint.stat().st_size}
            model.eval()
            with torch.no_grad():
                reference = measured('fixed_eval', lambda: model(x))
                fresh = measured('reload_construction', lambda: TSTZerveas().to('cuda:0'))
                def reload():
                    payload = torch.load(checkpoint, weights_only=True, map_location='cpu')
                    if payload['configuration_sha256'] != config['config_hash'] or payload['technical_only'] is not True:
                        raise ValueError('Checkpoint de otra configuración.')
                    fresh.load_state_dict(payload['model'], strict=True)
                    restored_optimizer = torch.optim.AdamW(fresh.parameters(), lr=0.001, betas=(0.9, 0.999),
                        eps=1e-8, weight_decay=0, foreach=False, fused=False)
                    restored_optimizer.load_state_dict(payload['optimizer'])
                    return restored_optimizer
                restored = measured('reload', reload)
                fresh.eval()
                reloaded = measured('reload_fixed_eval', lambda: fresh(x))
                diff = float((reference - reloaded).abs().max().item())
                state_equal = all(torch.equal(v, fresh.state_dict()[k]) for k, v in model.state_dict().items())
                original_opt, restored_opt = optimizer.state_dict(), restored.state_dict()
                optimizer_equal = (original_opt['param_groups'] == restored_opt['param_groups']
                    and original_opt['state'].keys() == restored_opt['state'].keys()
                    and all(state.keys() == restored_opt['state'][k].keys()
                        and all(torch.equal(v.cpu(), restored_opt['state'][k][name].cpu())
                                if torch.is_tensor(v) else v == restored_opt['state'][k][name]
                                for name, v in state.items())
                        for k, state in original_opt['state'].items()))
                result['checks'].update(reload_states_equal=state_equal and optimizer_equal,
                    reload_classes_equal=bool(torch.equal(reference.argmax(1), reloaded.argmax(1))),
                    reload_max_abs_diff_ok=bool(torch.isfinite(reloaded).all()) and diff <= config['reload_tolerance'])
                result['reload_max_abs_diff'] = diff
            if not all(result['checks'].get(k) is True for k in CHECKS):
                raise RuntimeError('Recarga o verificaciones incompletas.')
            result['occupancy_final'] = gpu_occupancy()
            result['status'] = 'SMOKE_PASS'
    except BaseException as error:
        status = ('OOM' if isinstance(error, torch.OutOfMemoryError) else
                  'NONFINITE' if isinstance(error, FloatingPointError) or 'no finit' in str(error).lower() else
                  'INTERRUPTED' if isinstance(error, (KeyboardInterrupt, SystemExit)) else
                  'RESOURCE_BLOCKED' if 'RESOURCE_BLOCKED' in str(error) else
                  'DETERMINISM_UNAVAILABLE' if 'determin' in str(error).lower() else 'FAILED')
        result.update(status=status, failure_phase=phase, reason=type(error).__name__ + ': ' + str(error))
    finally:
        if torch.cuda.is_initialized():
            try:
                result['cuda_memory'] = {'max_allocated_bytes': torch.cuda.max_memory_allocated(0),
                    'max_reserved_bytes': torch.cuda.max_memory_reserved(0), 'allocated_bytes': torch.cuda.memory_allocated(0),
                    'reserved_bytes': torch.cuda.memory_reserved(0), 'free_total_final_bytes': list(torch.cuda.mem_get_info(0))}
            except Exception as memory_error:
                result['cuda_memory'] = {'state': 'NOT_MEASURED', 'reason': type(memory_error).__name__}
                if result['status'] == 'SMOKE_PASS':
                    result.update(status='FAILED', failure_phase='memory_final',
                                  reason='No se pudo acreditar la memoria final del smoke.')
        else:
            result['cuda_memory'] = {'state': 'NOT_MEASURED', 'reason': 'CUDA context not initialized'}
        result.update(finished_utc=now(), wall_seconds=time.perf_counter() - start,
                      rss_peak_bytes=int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024),
                      rss_method='Linux getrusage RUSAGE_SELF high_water, includes process initialization')
        write_json(directory / 'result.json', result)
    return result


def write_resource_recheck(directory, observed):
    """Observaciones create-only encadenadas; no implica reserva ni retry técnico.

    El llamador mantiene execution.lock. Cada nueva observación inventaría los
    hashes anteriores, incluido el nombre heredado, que nunca se sobrescribe.
    """
    directory = Path(directory)
    previous = {}
    legacy = directory / 'resource_recheck.json'
    if legacy.exists():
        if legacy.resolve() != legacy or not legacy.is_file():
            raise ValueError('Observación previa con alias o tipo incorrecto.')
        previous[legacy.name] = sha(legacy)
    sequence = 1
    for path in sorted(directory.glob('resource_recheck_*.json')):
        if path.name != f'resource_recheck_{sequence:06d}.json' or path.resolve() != path:
            raise ValueError('Secuencia de observaciones incoherente.')
        item = read_json(path)
        if (not isinstance(item, dict) or item.get('sequence') != sequence
                or item.get('previous') != previous or not isinstance(item.get('observed'), dict)):
            raise ValueError('Inventario de recursos previo alterado.')
        previous[path.name] = sha(path)
        sequence += 1
    target = directory / f'resource_recheck_{sequence:06d}.json'
    write_json(target, {'sequence': sequence, 'observed_utc': now(),
                        'observed': observed, 'previous': previous})
    return target


def execute(root):
    directory = checked_path(root, REPORTS)
    sealed = read_json(directory / 'preregistration.json')
    _config, contract = validate_seal(root, sealed)
    ledger = ledger_for(root, contract)
    assert_budget(ledger)
    if sha(ledger.path) != sealed['ledger_before_sha256']:
        raise ValueError('Ledger cambió desde el preregistro.')
    lock_fd = os.open(directory / 'execution.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(lock_fd, 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        # Revalidar bajo lock ANTES de otro probe. Un fallo sin reserva permite
        # otra observación administrativa; cualquier reserva previa lo impide.
        assert_budget(ledger)
        if sha(ledger.path) != sealed['ledger_before_sha256']:
            raise ValueError('Ledger cambió antes de adquirir el lock.')
        if any((directory / name).exists() for name in (
                'result.json', 'checkpoint.pt', 'supervisor.json', 'worker_started.json',
                'stdout.log', 'stderr.log', 'child_result_before_stop.json', 'invalid_child_result.json')):
            raise FileExistsError('Ya existe una ejecución o evidencia parcial.')
        # Proceso de preflight aislado: el supervisor no retiene contexto GPU.
        probe = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--resource-probe'],
                               capture_output=True, text=True, timeout=60, cwd=root)
        if probe.returncode != 0:
            raise RuntimeError('RESOURCE_BLOCKED antes de reserva: ' + probe.stderr[-2000:])
        observed = json.loads(probe.stdout)
        if (not isinstance(observed, dict) or not isinstance(observed.get('details'), dict)
                or observed.get('environment') != sealed['entry']['environment']
                or observed['details'].get('gpu') != sealed['resources_observed']['gpu']):
            raise RuntimeError('RESOURCE_BLOCKED: entorno diferente del sellado.')
        write_resource_recheck(directory, observed)
        previous_signal = signal.getsignal(signal.SIGTERM)
        def interrupted(_number, _frame):
            raise KeyboardInterrupt('SIGTERM al supervisor.')
        signal.signal(signal.SIGTERM, interrupted)
        try:
            ledger.reserve(ATTEMPT, sealed['entry'])
            ledger.transition(ATTEMPT, 'STARTED')
            with (directory / 'stdout.log').open('x') as out, (directory / 'stderr.log').open('x') as err:
                process = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()), '--worker'],
                    stdout=out, stderr=err, cwd=root, env={**os.environ, 'CUBLAS_WORKSPACE_CONFIG': ':4096:8',
                                                       'ISSUE126_SUPERVISOR_PID': str(os.getpid())})
                return supervise(process, ledger, ATTEMPT, directory)
        except BaseException:
            if states(ledger).get(ATTEMPT) in ('RESERVED', 'STARTED'):
                reconcile(ledger, ATTEMPT, directory)
            raise
        finally:
            signal.signal(signal.SIGTERM, previous_signal)


def verify(root):
    directory = checked_path(root, REPORTS)
    sealed = read_json(directory / 'preregistration.json')
    _config, contract = validate_seal(root, sealed)
    ledger = ledger_for(root, contract)
    budget = assert_budget(ledger, allow_attempt=True)
    before = read_json(directory / 'ledger_before.json')
    if sha(directory / 'ledger_before.json') != sealed['ledger_before_sha256']:
        raise ValueError('Snapshot previo del ledger alterado.')
    current = ledger.read()
    if current['events'][:len(before['events'])] != before['events']:
        raise ValueError('Historial anterior alterado.')
    result = validate_result_object(read_json(directory / 'result.json'), ATTEMPT)
    terminal = states(ledger).get(ATTEMPT)
    if terminal == 'COMPLETED':
        _validate_completed_evidence(ledger, ATTEMPT, directory, result)
    elif result['status'] == 'SMOKE_PASS':
        raise ValueError('SMOKE_PASS incompatible con un intento no completado.')
    else:
        expected = {'TIMEOUT': 'CENSORED', 'RSS_LIMIT': 'CENSORED', 'INTERRUPTED': 'INTERRUPTED',
                    'RESOURCE_BLOCKED': 'BLOCKED'}.get(result['status'], 'FAILED')
        if terminal != expected:
            raise ValueError('Estado terminal incompatible con el fallo persistido.')
    events = [e for e in current['events'] if e['attempt_id'] == ATTEMPT]
    terminal_result = events[-1].get('result') if events else None
    if (terminal not in TERMINAL or not events or events[0].get('preregistration') != sealed['entry']
            or not isinstance(terminal_result, dict)
            or terminal_result.get('result_sha256') != sha(directory / 'result.json')):
        raise ValueError('Ledger y resultado no coinciden.')
    return {'verification': 'PASS', 'technical_smoke': result['status'], 'ledger_state': terminal, 'budget': budget}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    for option in ('prepare', 'execute', 'verify-only', 'reconcile'):
        modes.add_argument('--' + option, action='store_true')
    modes.add_argument('--resource-probe', action='store_true', help=argparse.SUPPRESS)
    modes.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    if args.prepare:
        output = prepare(root)
    elif args.execute:
        output = {'ledger_state': execute(root)}
    elif args.verify_only:
        output = verify(root)
    elif args.reconcile:
        ledger = ledger_for(root, load_evaluation_contract(root))
        output = {'ledger_state': reconcile(ledger, ATTEMPT, checked_path(root, REPORTS))}
    elif args.resource_probe:
        environment, details = runtime_environment()
        output = {'environment': environment, 'details': details}
    else:
        output = worker(root)
    print(json.dumps(output, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
