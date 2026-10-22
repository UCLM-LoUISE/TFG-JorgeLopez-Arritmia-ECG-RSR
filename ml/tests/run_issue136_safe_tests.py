"""#136: ingeniería CPU con fixtures cortos y regresiones pertinentes de #120.

Reutiliza las guardas y el bootstrap spawn de #127 antes de importar suites o
modelos. Niega datos, informes y modelos reales, CUDA y escrituras del repo.
No es un sandbox de SO ni ejecuta smokes o campañas científicas.
Uso: .venv-ritmos/bin/python -B ml/tests/run_issue136_safe_tests.py
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import run_issue127_safe_tests as inherited


ROOT = Path(__file__).resolve().parents[2]
HARNESS = Path(__file__).resolve()
SUITES = (
    "test_sequence_models", "test_sequence_preregistration",
    "test_sequence_experiment", "test_operational_evaluation",
    "test_attempt_ledger", "test_cost_protocol",
)
_ORIGINAL_INSTALL = inherited.install_guards
_ORIGINAL_MODULE_GUARD = inherited._module_guard
_SCIENTIFIC_SUFFIXES = frozenset((
    ".atr", ".hea", ".dat", ".csv", ".npy", ".npz", ".pt", ".pth",
    ".pkl", ".pickle", ".joblib", ".bin", ".h5", ".hdf5", ".onnx",
))


class FixtureProtection(inherited.PhaseAProtection):
    """Sin excepciones de metadata real; ficheros científicos solo en TMP propio."""

    def __init__(self, root=ROOT, *, authorized_metadata=()):
        super().__init__(root, authorized_metadata=())
        self.allowed.clear()
        self.forbidden.append(self.root / "ml/data")
        self.fixture_root = Path(os.environ["ISSUE136_FIXTURE_ROOT"]).resolve()
        self.runtime_roots = tuple(Path(value).resolve() for value in (sys.prefix, sys.base_prefix))
        self.production_forwards = []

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
        fixture = path.is_relative_to(self.fixture_root) and resolved.is_relative_to(self.fixture_root)
        if writing and not fixture and resolved != Path(os.devnull):
            self._reject(resolved, "Escrituras de fixtures solo en el TMP propio de #136")
        scientific = resolved.suffix.lower() in _SCIENTIFIC_SUFFIXES
        if resolved.suffix.lower() == ".json" and not resolved.is_relative_to(self.root):
            scientific = scientific or not any(resolved.is_relative_to(prefix)
                                                for prefix in self.runtime_roots)
        authorization = "authorization" in resolved.name.lower() and resolved.suffix == ".json"
        if (scientific or authorization) and not fixture:
            self._reject(resolved, "Datos, modelos o autorizaciones reales prohibidos en #136")


def _module_guard(module, protection, stack):
    _ORIGINAL_MODULE_GUARD(module, protection, stack)
    if module.__name__ == "torch":
        def no_cuda(*args, **kwargs):
            protection.cuda_attempts.append("CUDA_API")
            raise AssertionError("CUDA y sus sondeos están prohibidos en fixtures #136")

        for name in (
            "is_current_stream_capturing", "empty_cache", "ipc_collect",
            "memory_stats", "memory_summary", "memory_snapshot",
            "max_memory_allocated", "max_memory_reserved", "reset_peak_memory_stats",
            "reset_accumulated_memory_stats", "current_stream", "default_stream",
            "set_device", "utilization", "temperature", "power_draw",
        ):
            if hasattr(module.cuda, name):
                stack.enter_context(patch.object(module.cuda, name, side_effect=no_cuda))
    elif module.__name__ in ("sequence_models", "rhythm.sequence_models"):
        original_input = module._input

        def fixture_input(values, window_samples):
            torch = sys.modules["torch"]
            formal = window_samples >= 3600
            if isinstance(values, torch.Tensor):
                formal = formal or (values.ndim == 3 and values.shape[1] >= 3600)
                if values.device.type != "cpu":
                    protection.cuda_attempts.append("NON_CPU_SEQUENCE_INPUT")
                    raise AssertionError("Los fixtures #136 solo admiten CPU")
            if formal:
                protection.production_forwards.append("SEQUENCE_3600")
                protection.denied.append({"path": "sequence_models", "reason": "Forward formal prohibido"})
                raise AssertionError("Forward formal de 3600 muestras prohibido en #136")
            return original_input(values, window_samples)

        stack.enter_context(patch.object(module, "_input", fixture_input))
    elif module.__name__ in ("fcn_model", "tst_zerveas_model"):
        model_type = module.FCN if module.__name__ == "fcn_model" else module.TSTZerveas
        original_forward = model_type.forward

        def short_fixture_forward(model, values):
            torch = sys.modules["torch"]
            if (isinstance(values, torch.Tensor) and values.ndim == 3
                    and values.shape[1] >= 3600):
                protection.production_forwards.append(module.__name__)
                protection.denied.append({"path": module.__name__, "reason": "Forward formal prohibido"})
                raise AssertionError("Solo ventanas cortas fabricadas en el arnés #136")
            return original_forward(model, values)

        stack.enter_context(patch.object(model_type, "forward", short_fixture_forward))


@contextmanager
def install_guards(*, authorized_metadata=(), lazy=True):
    """La protección heredada alcanza subprocess y spawn antes de su unpickle."""
    with ExitStack() as stack:
        stack.enter_context(patch.object(inherited, "HARNESS", HARNESS))
        stack.enter_context(patch.object(inherited, "PhaseAProtection", FixtureProtection))
        stack.enter_context(patch.object(inherited, "_module_guard", _module_guard))
        stack.enter_context(patch.object(
            inherited._GuardedImports, "names",
            inherited._GuardedImports.names | {"sequence_models", "rhythm.sequence_models"}))
        with _ORIGINAL_INSTALL(authorized_metadata=(), lazy=True) as protection:
            yield protection


def _run_guarded_child(kind, arguments):
    # El bootstrap heredado llama install_guards antes de ejecutar o importar
    # el worker. Se cambia solo el contexto; no se duplica spawn_main.
    with patch.object(inherited, "install_guards", install_guards):
        function = inherited._guarded_spawn if kind == "--guarded-spawn" else inherited._guarded_child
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
        "tests": result.testsRun, "distinct_ids": len(unique),
        "failures": len(result.failures), "errors": len(result.errors),
        "skips": len(result.skipped), "by_suite": by_suite,
        "authorized_metadata_opened": sorted(protection.metadata_opened),
        "forbidden_operations": protection.denied,
        "cuda_attempts": protection.cuda_attempts,
        "cuda_initialized": cuda_initialized,
        "production_forwards": protection.production_forwards,
        "guarded_child_launches": protection.child_processes,
        "guarded_spawn_launches": protection.spawn_processes,
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if (result.wasSuccessful() and not result.skipped
                 and not protection.denied and not protection.cuda_attempts
                 and not protection.production_forwards and not cuda_initialized) else 1


def main():
    if len(sys.argv) == 3 and sys.argv[1] in ("--guarded-child", "--guarded-spawn"):
        if not os.environ.get("ISSUE136_FIXTURE_ROOT"):
            raise PermissionError("Bootstrap de fixture sin TMP propio")
        _run_guarded_child(sys.argv[1], json.loads(sys.argv[2]))
        return 0
    if len(sys.argv) != 1:
        raise SystemExit("Solo ejecución del arnés #136 sin argumentos")
    with tempfile.TemporaryDirectory(prefix="issue136_fixtures_") as directory:
        with patch.dict(os.environ, {
            "ISSUE136_FIXTURE_ROOT": directory, "TMPDIR": directory,
            "MPLCONFIGDIR": str(Path(directory) / "matplotlib"),
            "XDG_CACHE_HOME": str(Path(directory) / "cache"),
            "TORCH_HOME": str(Path(directory) / "torch"),
        }), patch.object(tempfile, "tempdir", directory):
            return _run_suites()


if __name__ == "__main__":
    raise SystemExit(main())
