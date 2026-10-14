"""Regresiones compactas #121 con fixtures y barreras de E/S explícitas.

No usa perfiladores globales. Importar WFDB y definir GQRS es legítimo.
Los tres tests del detector usan arrays fabricados, nunca ECG de desarrollo.
"""
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
# La ruta original se obtiene del ejecutable de entorno reutilizado para que
# el arnés no necesite almacenar rutas personales en su configuración.
ORIGINAL = (Path(sys.executable).absolute().parents[2]
            if Path(sys.executable).absolute().parents[1].name in ('.venv', '.venv-ritmos') else ROOT)
COUNTERS = {'forbidden_data_attempts': 0, 'forbidden_writes': 0}
sys.path.insert(0, str(ROOT / 'ml/src/rhythm'))
sys.path.insert(0, str(ROOT / 'ml/tests/qrs_rr'))


def guard(event, args):
    if event != 'open' or isinstance(args[0], int):
        return
    path = Path(os.fsdecode(args[0])).absolute()
    resolved = path.resolve()
    mode, flags = args[1], args[2]
    writing = bool((mode and any(c in mode for c in 'wax+')) or flags & (os.O_WRONLY | os.O_RDWR))
    for base in (ROOT, ORIGINAL):
        if any(resolved.is_relative_to(base / suffix) for suffix in ('ml/data', 'ml/reports', 'ml/models')):
            COUNTERS['forbidden_data_attempts'] += 1
            raise PermissionError('Fixtures cannot access actual scientific inputs or evidence')
    if writing and (resolved.is_relative_to(ROOT) or resolved.is_relative_to(ORIGINAL)):
        COUNTERS['forbidden_writes'] += 1
        raise PermissionError('Tests only write fabricated temporary fixtures')


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.addaudithook(guard)
    suite = unittest.defaultTestLoader.discover(str(ROOT / 'ml/tests/qrs_rr'), pattern='test_*.py')
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps({'tests_run': result.testsRun, 'failures': len(result.failures),
        'errors': len(result.errors), 'skipped': len(result.skipped), 'guards': COUNTERS,
        'real_ecg_detections': 0, 'qrs_reservations': 0, 'classification_fits': 0,
        'scope': 'fabricated inputs; real WFDB detector only on three fabricated arrays'}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() and not result.skipped else 1)
