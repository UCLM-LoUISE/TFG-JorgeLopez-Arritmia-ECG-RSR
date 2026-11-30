"""#138: ingeniería artificial en CPU; nunca un smoke científico.

Conserva el bootstrap protegido de #127 y las prohibiciones de modelos
históricos de #136. Solo Andreotti admite fixtures completos de 3.600 muestras,
con minibatches de hasta dos ventanas, cuatro hilos y un límite de CPU de 600 s.
Los archivos temporales viven en un directorio exclusivo; no se permite leer
señales, modelos, autorizaciones o informes científicos reales. Estas guardas
de Python no constituyen un sandbox del sistema operativo.

Uso: .venv-ritmos/bin/python -B ml/tests/run_issue138_safe_tests.py
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import resource
import sys
import tempfile
import unittest
from unittest.mock import patch

import run_issue127_safe_tests as inherited
import run_issue136_safe_tests as historical


ROOT = Path(__file__).resolve().parents[2]
HARNESS = Path(__file__).resolve()
SUITES = (
    "test_andreotti_model", "test_andreotti_training",
    "test_andreotti_preregistration", "test_andreotti_experiment",
    "test_operational_evaluation", "test_attempt_ledger", "test_cost_protocol",
)
_ORIGINAL_INSTALL = inherited.install_guards
_HISTORICAL_MODULE_GUARD = historical._module_guard
_SCIENTIFIC_SUFFIXES = frozenset((
    ".atr", ".hea", ".dat", ".csv", ".npy", ".npz", ".pt", ".pth",
    ".pkl", ".pickle", ".joblib", ".bin", ".h5", ".hdf5", ".onnx",
))


class FixtureProtection(inherited.PhaseAProtection):
    """Ninguna excepción de lectura científica; escritura solo en TMP propio."""

    def __init__(self, root=ROOT, *, authorized_metadata=()):
        super().__init__(root, authorized_metadata=())
        self.allowed.clear()
        self.forbidden.append(self.root / "ml/data")
        self.fixture_root = Path(os.environ["ISSUE138_FIXTURE_ROOT"]).resolve()
        self.runtime_roots = tuple(Path(value).resolve()
                                   for value in (sys.prefix, sys.base_prefix))
        self.production_forwards = []
        self.andreotti_fixture_forwards = 0

    def __call__(self, event, args):
        super().__call__(event, args)
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(args[0])).absolute()
        resolved = path.resolve()
        mode, flags = args[1:3]
        writing = bool((flags or 0) & (
            os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        writing = writing or bool(mode and any(char in mode for char in "wax+"))
        fixture = (path.is_relative_to(self.fixture_root)
                   and resolved.is_relative_to(self.fixture_root))
        if writing and not fixture and resolved != Path(os.devnull):
            self._reject(resolved, "Escrituras de fixtures solo en el TMP propio de #138")
        scientific = resolved.suffix.lower() in _SCIENTIFIC_SUFFIXES
        if resolved.suffix.lower() == ".json" and not resolved.is_relative_to(self.root):
            scientific = scientific or not any(
                resolved.is_relative_to(prefix) for prefix in self.runtime_roots)
        authorization = ("authorization" in resolved.name.lower()
                         and resolved.suffix.lower() == ".json")
        if (scientific or authorization) and not fixture:
            self._reject(resolved, "Datos, modelos o autorizaciones reales prohibidos en #138")


def _module_guard(module, protection, stack):
    # Conserva literalmente la protección CUDA y de forwards históricos.
    _HISTORICAL_MODULE_GUARD(module, protection, stack)
    if module.__name__ in ("andreotti_model", "rhythm.andreotti_model"):
        model_type = module.AndreottiResNet
        original_forward = model_type.forward

        def artificial_cpu_forward(model, values, *args, **kwargs):
            torch = sys.modules["torch"]
            if isinstance(values, torch.Tensor):
                if values.device.type != "cpu":
                    protection.cuda_attempts.append("NON_CPU_ANDREOTTI_INPUT")
                    raise AssertionError("Los fixtures Andreotti solo admiten CPU")
                if values.ndim and values.shape[0] > 2:
                    protection._reject(
                        ROOT / "ml/src/rhythm/andreotti_model.py",
                        "Minibatch artificial Andreotti limitado a dos ventanas")
                if any(parameter.device.type != "cpu" for parameter in model.parameters()):
                    protection.cuda_attempts.append("NON_CPU_ANDREOTTI_MODEL")
                    raise AssertionError("El modelo de fixture Andreotti debe permanecer en CPU")
                protection.andreotti_fixture_forwards += 1
            return original_forward(model, values, *args, **kwargs)

        stack.enter_context(patch.object(model_type, "forward", artificial_cpu_forward))


@contextmanager
def install_guards(*, authorized_metadata=(), lazy=True):
    """Las mismas guardas alcanzan los hijos antes de importar sus workers."""
    with ExitStack() as stack:
        stack.enter_context(patch.object(inherited, "HARNESS", HARNESS))
        stack.enter_context(patch.object(inherited, "PhaseAProtection", FixtureProtection))
        stack.enter_context(patch.object(inherited, "_module_guard", _module_guard))
        stack.enter_context(patch.object(
            inherited._GuardedImports, "names",
            inherited._GuardedImports.names | {
                "sequence_models", "rhythm.sequence_models",
                "andreotti_model", "rhythm.andreotti_model",
            }))
        with _ORIGINAL_INSTALL(authorized_metadata=(), lazy=True) as protection:
            yield protection


def _run_guarded_child(kind, arguments):
    with patch.object(inherited, "install_guards", install_guards):
        function = (inherited._guarded_spawn if kind == "--guarded-spawn"
                    else inherited._guarded_child)
        function(arguments)


def _run_suites():
    with install_guards() as protection:
        unique, by_suite = {}, {}
        for name in SUITES:
            cases = inherited._cases(unittest.defaultTestLoader.loadTestsFromName(name))
            added = 0
            for case in cases:
                if case.id() not in unique:
                    unique[case.id()] = case
                    added += 1
            by_suite[name] = added
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(unique.values()))
        torch = sys.modules.get("torch")
        cuda_initialized = bool(torch and torch.cuda.is_initialized())
    summary = {
        "scope": "ISSUE138_ARTIFICIAL_CPU_ENGINEERING_ONLY",
        "tests": result.testsRun, "distinct_ids": len(unique),
        "failures": len(result.failures), "errors": len(result.errors),
        "skips": len(result.skipped), "by_suite": by_suite,
        "authorized_metadata_opened": sorted(protection.metadata_opened),
        "forbidden_operations": protection.denied,
        "cuda_attempts": protection.cuda_attempts,
        "cuda_initialized": cuda_initialized,
        "production_forwards": protection.production_forwards,
        "andreotti_artificial_cpu_forwards": protection.andreotti_fixture_forwards,
        "guarded_child_launches": protection.child_processes,
        "guarded_spawn_launches": protection.spawn_processes,
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if (result.wasSuccessful() and not result.skipped
                 and not protection.denied and not protection.cuda_attempts
                 and not protection.production_forwards and not cuda_initialized) else 1


def main():
    if len(sys.argv) == 3 and sys.argv[1] in ("--guarded-child", "--guarded-spawn"):
        if not os.environ.get("ISSUE138_FIXTURE_ROOT"):
            raise PermissionError("Bootstrap de fixture sin TMP propio #138")
        _run_guarded_child(sys.argv[1], json.loads(sys.argv[2]))
        return 0
    if len(sys.argv) != 1:
        raise SystemExit("Solo ejecución del arnés #138 sin argumentos")
    current_soft, current_hard = resource.getrlimit(resource.RLIMIT_CPU)
    cpu_limit = 600 if current_hard == resource.RLIM_INFINITY else min(600, current_hard)
    if current_soft != resource.RLIM_INFINITY:
        cpu_limit = min(cpu_limit, current_soft)
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, current_hard))
    with tempfile.TemporaryDirectory(prefix="issue138_fixtures_") as directory:
        with patch.dict(os.environ, {
            "ISSUE138_FIXTURE_ROOT": directory, "TMPDIR": directory,
            "MPLCONFIGDIR": str(Path(directory) / "matplotlib"),
            "XDG_CACHE_HOME": str(Path(directory) / "cache"),
            "TORCH_HOME": str(Path(directory) / "torch"),
        }), patch.object(tempfile, "tempdir", directory):
            return _run_suites()


if __name__ == "__main__":
    raise SystemExit(main())
