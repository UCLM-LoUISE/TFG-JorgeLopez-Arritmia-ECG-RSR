"""Batería CPU #127 y regresiones explícitas, con fixtures y guardas heredadas.

No es un sandbox de SO. Las guardas se instalan también en los subprocesos
Python usados por fixtures y antes del bootstrap de workers spawn; los
procesos fork heredan el hook de auditoría. El resource_tracker estándar
de multiprocessing solo administra recursos, no ejecuta workers de tests.
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import importlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from run_issue120_safe_tests import ReadProtection

ROOT = Path(__file__).resolve().parents[2]
HARNESS = Path(__file__).resolve()
SUITES = (
    'test_classical_g2_data', 'test_classical_g2_models',
    'test_classical_g2_workflow', 'test_classical_g2_experiment',
    'test_classical_g2_authorization', 'test_classical_g2_integral_validation',
    'test_classical_g2_phase_b',
    'test_operational_evaluation', 'test_evaluation_guards', 'test_attempt_ledger',
    'test_cost_protocol', 'test_rhythm_evaluation_contract',
    'test_initial_baselines', 'test_compare_duration',
    'test_fcn_model', 'test_fcn_data', 'test_fcn_experiment',
    'test_fcn_costs', 'test_fcn_delivery',
    'test_tst_zerveas_model', 'test_tst_zerveas_smoke', 'test_tst_zerveas_history_verify',
)
PRODUCTION_FLAGS = frozenset(('--execute', '--execute-once', '--prepare', '--smoke',
                              '--fit', '--worker', '--resource-probe', '--finalize'))
HISTORICAL_CONSUMPTION = (
    'ml/reports/rhythm_v1/issue103_duration_v1/fit_ledger.json',
    'ml/reports/rhythm_v1/issue109_initial_baselines_v1/fit_ledger.json',
)
AUTHORIZED_REPORT_METADATA = (*HISTORICAL_CONSUMPTION,
                              'ml/reports/rhythm_v1/sprint09/attempts.json')


def _path(value, descriptor=None):
    path = Path(os.fsdecode(value))
    if not path.is_absolute() and isinstance(descriptor, int) and descriptor >= 0:
        path = Path(os.readlink(f'/proc/self/fd/{descriptor}')) / path
    return path.absolute()


class PhaseAProtection(ReadProtection):
    """#120 ampliada: informes reales, escritura de todo repo y enumeración."""

    def __init__(self, root=ROOT, *, authorized_metadata=AUTHORIZED_REPORT_METADATA):
        super().__init__(root)
        self.allowed.update(self.root / relative for relative in authorized_metadata)
        self.forbidden.append(self.root / 'ml/reports')
        self.readonly = [self.root]
        self.child_processes = 0
        self.spawn_processes = 0
        self.cuda_attempts = []

    def _repository_write(self, value, descriptor=None):
        if not isinstance(value, (str, bytes, os.PathLike)):
            return
        path = _path(value, descriptor)
        resolved = path.resolve()
        if path.is_relative_to(self.root) or resolved.is_relative_to(self.root):
            self._reject(resolved, 'Escritura del repositorio prohibida durante fixtures #127')

    def __call__(self, event, args):
        super().__call__(event, args)
        if event in ('os.listdir', 'os.scandir') and args and isinstance(args[0], (str, bytes, os.PathLike)):
            path = _path(args[0]).resolve()
            if any(path.is_relative_to(folder) for folder in self.forbidden):
                self._reject(path, 'Enumeración de datos/modelos/informes reales prohibida')
        if event in ('os.remove', 'os.rmdir', 'os.mkdir', 'os.chmod', 'os.chown', 'os.truncate'):
            descriptor = args[-1] if len(args) > 1 and isinstance(args[-1], int) else None
            self._repository_write(args[0], descriptor)
        if event in ('os.rename', 'os.replace'):
            self._repository_write(args[0], args[2] if len(args) > 2 else None)
            self._repository_write(args[1], args[3] if len(args) > 3 else None)
        if event in ('os.link', 'os.symlink'):
            self._repository_write(args[1], args[3] if event == 'os.link' and len(args) > 3
                                   else args[2] if len(args) > 2 else None)
        if event in ('os.system', 'os.exec', 'os.posix_spawn'):
            self._reject(self.root, 'Lanzamiento no protegido durante fixtures')
        if event == 'subprocess.Popen':
            command = args[1]
            readonly_uname = isinstance(command, (list, tuple)) and list(command) == ['uname', '-p']
            guarded_python = (isinstance(command, (list, tuple)) and len(command) >= 4
                              and command[2] == str(HARNESS) and command[3] == '--guarded-child')
            if not (readonly_uname or guarded_python):
                self._reject(self.root, 'Subproceso sin bootstrap de protección #127')


def _configure_environment():
    sys.dont_write_bytecode = True
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    os.environ['CUDA_VISIBLE_DEVICES'] = ''
    for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[name] = '4'
    os.environ['MPLBACKEND'] = 'Agg'
    if 'MPLCONFIGDIR' not in os.environ:
        os.environ['MPLCONFIGDIR'] = tempfile.mkdtemp(prefix='issue127_mpl_')
    for directory in (ROOT / 'ml/tests', ROOT / 'ml/src/rhythm'):
        sys.path.insert(0, str(directory))


def protected_popen(original, protection):
    def launch(arguments, *positional, **kwargs):
        if kwargs.get('shell') or not isinstance(arguments, (list, tuple)):
            raise PermissionError('Solo argv explícito y sin shell')
        arguments = [os.fspath(arg) for arg in arguments]
        if arguments == ['uname', '-p']:
            return original(arguments, *positional, **kwargs)
        if Path(arguments[0]).resolve() != Path(sys.executable).resolve():
            raise PermissionError('Solo subprocesos Python protegidos')
        if any(arg.split('=', 1)[0] in PRODUCTION_FLAGS for arg in arguments[1:]):
            raise PermissionError('CLI de producción prohibida en tests')
        protection.child_processes += 1
        command = [sys.executable, '-B', str(HARNESS), '--guarded-child', json.dumps(arguments[1:])]
        return original(command, *positional, **kwargs)
    return launch


def protected_spawn_command(protection):
    """Bootstrap real de multiprocessing.spawn, protegido antes del unpickle.

    multiprocessing no pasa por subprocess.Popen. Se conserva spawn_main,
    sus descriptores y el mismo Process de producción; solo el ejecutable
    de prueba antepone las guardas de Fase A al arranque del intérprete.
    """
    def command_line(**kwargs):
        if (set(kwargs) != {'tracker_fd', 'pipe_handle'}
                or any(type(value) is not int or value < 0 for value in kwargs.values())):
            raise PermissionError('Descriptores spawn de fixture inválidos')
        protection.spawn_processes += 1
        return [sys.executable, '-B', str(HARNESS), '--guarded-spawn', json.dumps(kwargs)]
    return command_line


def _module_guard(module, protection, stack):
    """Protege cada dependencia al terminar su import natural, sin precargarla."""
    def no_cuda(*args, **kwargs):
        protection.cuda_attempts.append('CUDA_API')
        raise AssertionError('CUDA prohibida durante ingeniería CPU #127')

    def no_historical_model(*args, **kwargs):
        raise AssertionError('RF/Dummy reales prohibidos; usar dobles de test')

    if module.__name__ == 'torch':
        def cpu_optimizer_health_check(optimizer):
            # Adam CPU consulta captura CUDA: se omite solo esa consulta.
            if any(parameter.device.type != 'cpu' for group in optimizer.param_groups
                   for parameter in group['params']):
                no_cuda()

        module.set_num_threads(4)
        for name in ('is_available', 'init', '_lazy_init', 'manual_seed_all', 'manual_seed',
                     'mem_get_info', 'current_device', 'get_device_properties', 'get_device_name',
                     'device_count', 'synchronize', 'memory_allocated', 'memory_reserved'):
            stack.enter_context(patch.object(module.cuda, name, side_effect=no_cuda))
        stack.enter_context(patch.object(module.optim.Optimizer, '_cuda_graph_capture_health_check',
                                        cpu_optimizer_health_check))
    elif module.__name__ in ('sklearn.ensemble', 'sklearn.dummy'):
        estimator = (module.RandomForestClassifier if module.__name__ == 'sklearn.ensemble'
                     else module.DummyClassifier)
        for method in ('fit', 'predict', 'predict_proba'):
            stack.enter_context(patch.object(estimator, method, side_effect=no_historical_model))
    elif module.__name__ in ('fcn_model', 'tst_zerveas_model'):
        torch = sys.modules['torch']
        model_type = module.FCN if module.__name__ == 'fcn_model' else module.TSTZerveas
        original_forward = model_type.forward

        def fixture_forward(model, inputs):
            if isinstance(inputs, torch.Tensor) and inputs.device.type != 'cpu':
                raise ValueError('Solo forward fixture CPU')
            if (module.__name__ == 'tst_zerveas_model' and not model.cpu_fixture
                    and isinstance(inputs, torch.Tensor) and inputs.ndim == 3
                    and inputs.shape[1:] == (3600, 1)):
                raise AssertionError('Solo forward TST fixture CPU')
            return original_forward(model, inputs)

        stack.enter_context(patch.object(model_type, 'forward', fixture_forward))


class _GuardedLoader:
    def __init__(self, loader, activate):
        self.loader, self.activate = loader, activate

    def __getattr__(self, name):
        return getattr(self.loader, name)

    def create_module(self, spec):
        return self.loader.create_module(spec) if hasattr(self.loader, 'create_module') else None

    def exec_module(self, module):
        self.loader.exec_module(module)
        self.activate(module)


class _GuardedImports:
    names = frozenset(('torch', 'sklearn.ensemble', 'sklearn.dummy',
                       'fcn_model', 'tst_zerveas_model'))

    def __init__(self, activate):
        self.activate = activate

    def find_spec(self, fullname, path=None, target=None):
        if fullname not in self.names:
            return None
        for finder in sys.meta_path:
            if finder is self or not hasattr(finder, 'find_spec'):
                continue
            spec = finder.find_spec(fullname, path, target)
            if spec is not None:
                spec.loader = _GuardedLoader(spec.loader, self.activate)
                return spec
        return None


@contextmanager
def install_guards(*, authorized_metadata=AUTHORIZED_REPORT_METADATA, lazy=False):
    """E/S y procesos antes de imports; hijos conservan imports CLI en frío."""
    _configure_environment()
    protection = PhaseAProtection(authorized_metadata=authorized_metadata)
    sys.addaudithook(protection)
    with ExitStack() as stack:
        import multiprocessing.spawn
        stack.enter_context(patch.object(subprocess, 'Popen',
                                        side_effect=protected_popen(subprocess.Popen, protection)))
        stack.enter_context(patch.object(multiprocessing.spawn, 'get_command_line',
                                        side_effect=protected_spawn_command(protection)))
        activated = set()

        def activate(module):
            if module.__name__ not in activated:
                _module_guard(module, protection, stack)
                activated.add(module.__name__)

        imports = _GuardedImports(activate)
        sys.meta_path.insert(0, imports)
        stack.callback(sys.meta_path.remove, imports)
        for name in imports.names:
            if name in sys.modules:
                activate(sys.modules[name])
        if not lazy:
            for name in ('torch', 'sklearn.ensemble', 'sklearn.dummy',
                         'fcn_model', 'tst_zerveas_model'):
                importlib.import_module(name)
            from threadpoolctl import threadpool_limits
            stack.enter_context(threadpool_limits(limits=4))
        yield protection


def _guarded_child(arguments):
    while arguments and arguments[0] == '-B':
        arguments.pop(0)
    with install_guards(lazy=True) as protection:
        try:
            if arguments and arguments[0] == '-c':
                sys.argv = ['-c', *arguments[2:]]
                exec(compile(arguments[1], '<protected-child>', 'exec'), {'__name__': '__main__'})
            elif arguments and not arguments[0].startswith('-'):
                sys.argv = list(arguments)
                runpy.run_path(arguments[0], run_name='__main__')
            else:
                raise PermissionError('Forma de invocación Python no admitida por fixtures')
        finally:
            if protection.denied or protection.cuda_attempts:
                print(json.dumps({'forbidden_operations': protection.denied,
                                  'cuda_attempts': protection.cuda_attempts}), file=sys.stderr)
                pending = sys.exc_info()[1]
                if pending is None or isinstance(pending, SystemExit) and pending.code in (None, 0):
                    raise SystemExit(97)


def _guarded_spawn(arguments):
    """Instala protección antes de reconstruir el Process o importar su worker."""
    if (not isinstance(arguments, dict) or set(arguments) != {'tracker_fd', 'pipe_handle'}
            or any(type(value) is not int or value < 0 for value in arguments.values())):
        raise PermissionError('Bootstrap spawn de fixture inválido')
    with install_guards(lazy=True) as protection:
        import multiprocessing.spawn
        sys._issue127_spawn_protection_active = True
        sys.argv = [str(HARNESS), '--multiprocessing-fork']
        try:
            multiprocessing.spawn.spawn_main(**arguments)
        finally:
            if protection.denied or protection.cuda_attempts:
                print(json.dumps({'forbidden_operations': protection.denied,
                                  'cuda_attempts': protection.cuda_attempts}), file=sys.stderr)
                pending = sys.exc_info()[1]
                if pending is None or isinstance(pending, SystemExit) and pending.code in (None, 0):
                    raise SystemExit(97)


def _cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _cases(item)
        else:
            yield item


def main():
    if len(sys.argv) == 3 and sys.argv[1] == '--guarded-spawn':
        _guarded_spawn(json.loads(sys.argv[2]))
        return 0
    if len(sys.argv) == 3 and sys.argv[1] == '--guarded-child':
        _guarded_child(json.loads(sys.argv[2]))
        return 0
    if len(sys.argv) != 1:
        raise SystemExit('Solo ejecución del arnés sin argumentos')
    with install_guards() as protection:
        import torch
        unique, by_suite = {}, {}
        for name in SUITES:
            cases = list(_cases(unittest.defaultTestLoader.loadTestsFromName(name)))
            added = 0
            for case in cases:
                if case.id() not in unique:
                    unique[case.id()] = case
                    added += 1
            by_suite[name] = added
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(unique.values()))
        cuda_initialized = torch.cuda.is_initialized()
    summary = {'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
               'skips': len(result.skipped), 'distinct_ids': len(unique), 'by_suite': by_suite,
               'authorized_metadata_opened': sorted(protection.metadata_opened),
               'forbidden_operations': protection.denied, 'cuda_attempts': protection.cuda_attempts,
               'cuda_initialized': cuda_initialized, 'guarded_child_launches': protection.child_processes,
               'guarded_spawn_launches': protection.spawn_processes}
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if result.wasSuccessful() and not result.skipped and not protection.denied and not protection.cuda_attempts and not cuda_initialized else 1


if __name__ == '__main__':
    raise SystemExit(main())
