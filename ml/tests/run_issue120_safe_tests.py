"""Ejecuta únicamente las suites auditadas de #120, sin experimentos.

Uso desde la raíz: .venv-ritmos/bin/python -B ml/tests/run_issue120_safe_tests.py
El hook de auditoría vive hasta terminar este proceso. No es un sandbox de SO.
"""
from __future__ import annotations

from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
SUITES = (
    "test_operational_evaluation", "test_evaluation_guards", "test_attempt_ledger",
    "test_cost_protocol", "test_rhythm_evaluation_contract",
    "test_initial_baselines", "test_compare_duration",
)


class ReadProtection:
    """Niega ECG/modelos y escrituras científicas antes de abrir el archivo."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.allowed = {self.root / f"ml/data/processed/rhythm_v1/development_build_v1/{name}"
                        for name in ("main_index.jsonl", "common_validation.jsonl")}
        self.forbidden = [self.root / p for p in
                          ("ml/data/raw", "ml/data/real", "ml/data/processed", "ml/models")]
        self.readonly = [self.root / p for p in
                         ("ml/data", "ml/models", "ml/reports", "ml/configs")]
        self.metadata_opened = set()
        self.denied = []

    def _reject(self, path, reason):
        name = path.relative_to(self.root).as_posix() if path.is_relative_to(self.root) else "external_alias"
        self.denied.append({"path": name, "reason": reason})
        raise PermissionError(reason)

    def __call__(self, event, args):
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(args[0])).absolute()
        resolved = path.resolve()
        mode, flags = args[1:3]
        writing = bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND))
        writing = writing or bool(mode and any(c in mode for c in "wax+"))
        if writing and any(p.is_relative_to(folder) for p in (path, resolved) for folder in self.readonly):
            self._reject(resolved, "Escritura de evidencia científica prohibida en las suites #120.")
        if any(p.is_relative_to(folder) for p in (path, resolved) for folder in self.forbidden):
            if path != resolved or resolved not in self.allowed:
                self._reject(resolved, "Lectura de señal/modelo o alias no autorizado en #120.")
            self.metadata_opened.add(resolved.relative_to(self.root).as_posix())


def fixture_model_loader(original_loader):
    """La suite #103 serializa su FakeEstimator temporal, no un modelo real."""
    temporary_root = Path(tempfile.gettempdir()).resolve()

    def load(path, *args, **kwargs):
        candidate = Path(path).resolve()
        if not candidate.is_relative_to(temporary_root) or candidate.is_relative_to(ROOT):
            raise AssertionError("No se permite cargar un modelo histórico.")
        value = original_loader(path, *args, **kwargs)
        if type(value).__name__ != "FakeEstimator" or type(value).__module__ != "test_compare_duration":
            raise AssertionError("Solo se autoriza el estimador ficticio de la suite #103.")
        return value
    return load


def main():
    protection = ReadProtection(ROOT)
    sys.addaudithook(protection)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / "ml/tests"))
    # Imports ya disponibles en .venv-ritmos. No se instalan dependencias.
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.dummy import DummyClassifier
    import joblib

    def prohibited(*args, **kwargs):
        raise AssertionError("Un fit/predict real está prohibido durante la revisión de #120.")

    with ExitStack() as stack:
        for estimator in (RandomForestClassifier, DummyClassifier):
            for method in ("fit", "predict", "predict_proba"):
                stack.enter_context(patch.object(estimator, method, side_effect=prohibited))
        stack.enter_context(patch.object(joblib, "load", side_effect=fixture_model_loader(joblib.load)))
        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in SUITES)
        result = unittest.TextTestRunner(verbosity=1).run(suite)
    summary = {"tests": result.testsRun, "failures": len(result.failures),
               "errors": len(result.errors), "skips": len(result.skipped),
               "authorized_metadata_opened": sorted(protection.metadata_opened),
               "forbidden_open_attempts": protection.denied}
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0 if result.wasSuccessful() and not protection.denied else 1


if __name__ == "__main__":
    raise SystemExit(main())
