"""Regresiones #121 con fixtures y barreras explícitas de lectura y escritura.

Importar WFDB es legítimo. Los tres casos que invocan su detector utilizan
arrays fabricados y no constituyen intentos ni mediciones científicas.
"""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
# El intérprete existente permite localizar el repositorio de origen incluso
# si se comprueba esta entrega en otro checkout, sin rutas personales fijas.
EXECUTABLE = Path(sys.executable).absolute()
ORIGINAL = (EXECUTABLE.parents[2]
            if EXECUTABLE.parents[1].name in (".venv", ".venv-ritmos") else ROOT)
COUNTERS = {"forbidden_data_attempts": 0, "forbidden_writes": 0}
TEST_MODULES = (
    "test_qrs_rr_core",
    "test_qrs_rr_references",
    "test_qrs_rr_workflow",
)
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))
sys.path.insert(0, str(ROOT / "ml/tests"))


def guard(event, args):
    """Permite fixtures temporales y rechaza los datos y artefactos reales."""
    if event != "open" or isinstance(args[0], int):
        return
    resolved = Path(os.fsdecode(args[0])).absolute().resolve()
    mode, flags = args[1], args[2]
    writing = bool((mode and any(c in mode for c in "wax+"))
                   or flags & (os.O_WRONLY | os.O_RDWR))
    for base in (ROOT, ORIGINAL):
        if any(resolved.is_relative_to(base / suffix)
               for suffix in ("ml/data", "ml/reports", "ml/models")):
            COUNTERS["forbidden_data_attempts"] += 1
            raise PermissionError("Fixtures cannot access scientific inputs or evidence")
    if writing and (resolved.is_relative_to(ROOT) or resolved.is_relative_to(ORIGINAL)):
        COUNTERS["forbidden_writes"] += 1
        raise PermissionError("Tests only write fabricated temporary fixtures")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.addaudithook(guard)
    suite = unittest.defaultTestLoader.loadTestsFromNames(TEST_MODULES)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps({
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "guards": COUNTERS,
        "real_ecg_detections": 0,
        "qrs_reservations": 0,
        "classification_fits": 0,
        "scope": "fabricated inputs; real WFDB detector only on three fabricated arrays",
    }, sort_keys=True))
    # Capturar PermissionError dentro de una prueba no valida el intento denegado.
    success = result.wasSuccessful() and not result.skipped and not any(COUNTERS.values())
    raise SystemExit(0 if success else 1)
