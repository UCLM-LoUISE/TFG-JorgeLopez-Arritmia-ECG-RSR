"""#139: artificial CPU engineering, never a scientific smoke or screening.

Reuse the protected subprocess/spawn bootstrap from #127, file guards
from #137 and CPU/CUDA guards from #136. No real metadata, ECG, model, authorization,
ledger or network access is permitted. Files may be written only in the
dedicated temporary fixture directory. Python guards are not an OS sandbox.

Usage: .venv-ritmos/bin/python -B ml/tests/run_issue139_safe_tests.py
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
    "test_finalist_preregistration", "test_fcn_stability_training",
    "test_fcn_stability_experiment", "test_finalist_analysis", "test_operational_evaluation",
    "test_attempt_ledger", "test_cost_protocol", "test_evaluation_guards",
)
_ORIGINAL_INSTALL = inherited.install_guards
_HISTORICAL_MODULE_GUARD = historical._module_guard
_SCIENTIFIC_SUFFIXES = frozenset((
    ".atr", ".hea", ".dat", ".csv", ".jsonl", ".npy", ".npz", ".pt", ".pth",
    ".pkl", ".pickle", ".joblib", ".bin", ".h5", ".hdf5", ".onnx",
))


class FixtureProtection(inherited.PhaseAProtection):
    """No real scientific inputs; all mutable fixture paths stay in one TMP."""

    def __init__(self, root=ROOT, *, authorized_metadata=()):
        super().__init__(root, authorized_metadata=())
        self.allowed.clear()
        self.forbidden.append(self.root / "ml/data")
        self.fixture_root = Path(os.environ["ISSUE139_FIXTURE_ROOT"]).resolve()
        self.runtime_roots = tuple(Path(value).resolve()
                                   for value in (sys.prefix, sys.base_prefix))
        self.production_forwards = []
        self.fcn_short_cpu_forwards = 0
        self.network_attempts = []

    def _fixture_path(self, value, descriptor=None):
        path = inherited._path(value, descriptor)
        return path, path.resolve()

    def _mutable_path(self, value, descriptor=None):
        if not isinstance(value, (str, bytes, os.PathLike)):
            return
        path, resolved = self._fixture_path(value, descriptor)
        if not (path.is_relative_to(self.fixture_root)
                and resolved.is_relative_to(self.fixture_root)):
            self._reject(resolved, "Fixture mutations must remain in the dedicated #139 TMP")

    def __call__(self, event, args):
        if event == "os.remove" and isinstance(args[0], (str, bytes, os.PathLike)):
            # unlink/remove affect the directory entry, never the symlink's
            # target. Permit cleanup of our own aliases without permitting
            # a write/chmod/rename through the same external alias.
            descriptor = args[1] if len(args) > 1 else None
            path = inherited._path(args[0], descriptor)
            if (path.is_relative_to(self.fixture_root) and path.is_symlink()
                    and path.parent.resolve().is_relative_to(self.fixture_root)):
                return
        super().__call__(event, args)
        if event in ("socket.connect", "socket.bind", "socket.sendto"):
            # AF_UNIX paths under our TMP can be used by multiprocessing;
            # internet sockets, abstract sockets and external paths cannot.
            address = args[1] if len(args) > 1 else None
            local = isinstance(address, (str, bytes, os.PathLike))
            if local:
                path, resolved = self._fixture_path(address)
                local = (path.is_relative_to(self.fixture_root)
                         and resolved.is_relative_to(self.fixture_root))
            if not local:
                self.network_attempts.append(event)
                self._reject(self.root, "Network access is forbidden in #139 fixtures")
        if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr", "socket.getnameinfo"):
            self.network_attempts.append(event)
            self._reject(self.root, "DNS access is forbidden in #139 fixtures")
        if event in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.truncate"):
            descriptor = args[-1] if len(args) > 1 and isinstance(args[-1], int) else None
            self._mutable_path(args[0], descriptor)
        if event in ("os.rename", "os.replace"):
            self._mutable_path(args[0], args[2] if len(args) > 2 else None)
            self._mutable_path(args[1], args[3] if len(args) > 3 else None)
        if event in ("os.link", "os.symlink"):
            if event == "os.link":
                self._mutable_path(args[0], args[2] if len(args) > 2 else None)
            self._mutable_path(args[1], args[3] if event == "os.link" and len(args) > 3
                               else args[2] if len(args) > 2 else None)
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path, resolved = self._fixture_path(args[0])
        mode, flags = args[1:3]
        writing = bool((flags or 0) & (
            os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        writing = writing or bool(mode and any(char in mode for char in "wax+"))
        fixture = (path.is_relative_to(self.fixture_root)
                   and resolved.is_relative_to(self.fixture_root))
        if writing and not fixture and resolved != Path(os.devnull):
            self._reject(resolved, "Fixture writes must remain in the dedicated #139 TMP")
        scientific = resolved.suffix.lower() in _SCIENTIFIC_SUFFIXES
        if resolved.suffix.lower() == ".json" and not resolved.is_relative_to(self.root):
            scientific = scientific or not any(
                resolved.is_relative_to(prefix) for prefix in self.runtime_roots)
        authorization = ("authorization" in resolved.name.lower()
                         and resolved.suffix.lower() == ".json")
        if (scientific or authorization) and not fixture:
            self._reject(resolved, "Real data, models and authorizations are forbidden in #139")


def _module_guard(module, protection, stack):
    _HISTORICAL_MODULE_GUARD(module, protection, stack)
    if module.__name__ in ("fcn_model", "rhythm.fcn_model"):
        model_type = module.FCN
        original_forward = model_type.forward

        def short_cpu_forward(model, values, *args, **kwargs):
            torch = sys.modules["torch"]
            if (not 2 <= model.window_samples <= 64
                    or not isinstance(values, torch.Tensor)
                    or values.device.type != "cpu"
                    or values.ndim != 3 or values.shape[1] != model.window_samples
                    or any(parameter.device.type != "cpu" for parameter in model.parameters())):
                protection.production_forwards.append("FCN_NOT_SHORT_CPU_FIXTURE")
                protection._reject(ROOT / "ml/src/rhythm/fcn_model.py",
                                   "Only short manufactured CPU FCN fixtures may run")
            protection.fcn_short_cpu_forwards += 1
            return original_forward(model, values, *args, **kwargs)

        stack.enter_context(patch.object(model_type, "forward", short_cpu_forward))
    elif module.__name__ in ("tst_zerveas_model", "rhythm.tst_zerveas_model",
                             "andreotti_model", "rhythm.andreotti_model"):
        model_type = (module.TSTZerveas if "tst_zerveas" in module.__name__
                      else module.AndreottiResNet)

        def no_other_model(*args, **kwargs):
            protection.production_forwards.append(module.__name__)
            protection._reject(ROOT / "ml/src/rhythm", "Other model forwards are outside #139")

        stack.enter_context(patch.object(model_type, "forward", no_other_model))


@contextmanager
def install_guards(*, authorized_metadata=(), lazy=True):
    """Protect imports and spawned children before worker reconstruction."""
    with ExitStack() as stack:
        stack.enter_context(patch.object(inherited, "HARNESS", HARNESS))
        stack.enter_context(patch.object(inherited, "PhaseAProtection", FixtureProtection))
        stack.enter_context(patch.object(inherited, "_module_guard", _module_guard))
        stack.enter_context(patch.object(
            inherited._GuardedImports, "names",
            inherited._GuardedImports.names | {
                "sequence_models", "rhythm.sequence_models", "rhythm.tst_zerveas_model",
                "andreotti_model", "rhythm.andreotti_model", "rhythm.fcn_model",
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
        "scope": "ISSUE139_ARTIFICIAL_CPU_ENGINEERING_ONLY",
        "tests": result.testsRun, "distinct_ids": len(unique),
        "failures": len(result.failures), "errors": len(result.errors),
        "skips": len(result.skipped), "by_suite": by_suite,
        "authorized_metadata_opened": sorted(protection.metadata_opened),
        "forbidden_operations": protection.denied,
        "cuda_attempts": protection.cuda_attempts,
        "cuda_initialized": cuda_initialized,
        "production_forwards": protection.production_forwards,
        "fcn_short_cpu_forwards": protection.fcn_short_cpu_forwards,
        "network_attempts": protection.network_attempts,
        "guarded_child_launches": protection.child_processes,
        "guarded_spawn_launches": protection.spawn_processes,
    }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if (result.wasSuccessful() and not result.skipped
                 and not protection.denied and not protection.cuda_attempts
                 and not protection.production_forwards and not protection.network_attempts
                 and not cuda_initialized) else 1


def main():
    if len(sys.argv) == 3 and sys.argv[1] in ("--guarded-child", "--guarded-spawn"):
        if not os.environ.get("ISSUE139_FIXTURE_ROOT"):
            raise PermissionError("Guarded #139 bootstrap requires its dedicated fixture TMP")
        _run_guarded_child(sys.argv[1], json.loads(sys.argv[2]))
        return 0
    if len(sys.argv) != 1:
        raise SystemExit("Only the argument-free #139 fixture harness may run")
    current_soft, current_hard = resource.getrlimit(resource.RLIMIT_CPU)
    cpu_limit = 600 if current_hard == resource.RLIM_INFINITY else min(600, current_hard)
    if current_soft != resource.RLIM_INFINITY:
        cpu_limit = min(cpu_limit, current_soft)
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit, current_hard))
    with tempfile.TemporaryDirectory(prefix="issue139_fixtures_") as directory:
        with patch.dict(os.environ, {
            "ISSUE139_FIXTURE_ROOT": directory, "TMPDIR": directory,
            "MPLCONFIGDIR": str(Path(directory) / "matplotlib"),
            "XDG_CACHE_HOME": str(Path(directory) / "cache"),
            "TORCH_HOME": str(Path(directory) / "torch"),
        }), patch.object(tempfile, "tempdir", directory):
            return _run_suites()


if __name__ == "__main__":
    raise SystemExit(main())
