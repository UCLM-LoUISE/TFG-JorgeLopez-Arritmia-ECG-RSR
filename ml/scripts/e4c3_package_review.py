#!/usr/bin/env python3
"""Build a NEW, archived-only E4-C3 review ZIP. Standard library; zero inference.

The campaign must have stopped and passed its independent audit. No predictor,
checkpoint, raw signal, historical run, or Git operation is opened/executed.
SQLite is copied through its read-only backup API, never by copying a live WAL.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile
import zipfile

ARCHIVE_ROOT = 'E4-C3_revision'
PRIVATE_EXTENSIONS = frozenset(('.json', '.jsonl', '.log', '.md', '.txt', '.py'))
VISUAL_EXTENSIONS = frozenset(('.md', '.txt', '.html', '.png', '.svg', '.pdf'))
FORBIDDEN_EXTENSIONS = frozenset(('.dat', '.atr', '.hea', '.csv', '.npy', '.npz', '.pt',
    '.pth', '.onnx', '.pkl', '.pickle', '.safetensors', '.ckpt', '.h5', '.hdf5', '.pem', '.key'))
FORBIDDEN_PARTS = frozenset(('.git', '.aws', '.ssh', '.codex', '__pycache__', 'node_modules',
    'raw', 'checkpoints', 'credentials', 'chrome-report-profile', 'chrome-profile'))
SECRET_PATTERNS = (
    re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    re.compile(rb'\bgh[pousr]_[A-Za-z0-9]{30,}\b'),
    re.compile(rb'\bgithub_pat_[A-Za-z0-9_]{30,}\b'),
    re.compile(rb'\bAKIA[0-9A-Z]{16}\b'),
    re.compile(rb'\b(?:sk-proj-|sk-ant-)[A-Za-z0-9_-]{24,}\b'),
)


def sha_bytes(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def stable_bytes(path):
    path=Path(path)
    if path.is_symlink()or not path.is_file():
        raise ValueError(f'Expected regular nonsymlink file: {path}')
    before=path.stat();payload=path.read_bytes();after=path.stat()
    if (before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(
            after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
        raise RuntimeError(f'Input changed while reading: {path}')
    return payload


def inspect_name(relative):
    path=Path(relative)
    if path.is_absolute()or '..'in path.parts:
        raise ValueError(f'Invalid archive path: {relative}')
    if path.suffix.lower()in FORBIDDEN_EXTENSIONS or any(
            p.lower()in FORBIDDEN_PARTS or p.lower().startswith('.env')or
            p.lower().endswith(('-wal','-shm','.run.lock','.pyc'))or
            'chrome-profile'in p.lower()or 'chrome-report-profile'in p.lower()
            for p in path.parts):
        raise ValueError(f'Forbidden archive member: {relative}')


def inspect_json(value, location='root'):
    """Results may contain logits/scores, never an array of ECG amplitudes."""
    if isinstance(value,dict):
        for key,item in value.items():
            if key.lower()in ('password','access_token','refresh_token','private_key','client_secret')and item:
                raise ValueError(f'Credential-like JSON key at {location}.{key}')
            if key.lower()in ('samples','amplitudes','raw_samples','ecg_values','signal_values')and isinstance(item,list):
                raise ValueError(f'Signal-like JSON array at {location}.{key}')
            inspect_json(item,f'{location}.{key}')
    elif isinstance(value,list):
        if len(value)>128 and all(isinstance(x,(int,float))and not isinstance(x,bool)for x in value):
            raise ValueError(f'Unexpected long numeric array at {location}')
        for index,item in enumerate(value):inspect_json(item,f'{location}[{index}]')


def inspect_payload(relative,payload):
    inspect_name(relative)
    for pattern in SECRET_PATTERNS:
        if pattern.search(payload):raise ValueError(f'Potential credential in {relative}; refused without echoing it')
    suffix=Path(relative).suffix
    if suffix=='.json':inspect_json(json.loads(payload))
    elif suffix=='.jsonl':
        for index,line in enumerate(payload.splitlines()):
            if line.strip():inspect_json(json.loads(line),f'line[{index+1}]')


@contextmanager
def stopped_campaign(campaign):
    lock=campaign/'campaign.sqlite3.run.lock'
    if lock.is_symlink()or not lock.is_file():raise ValueError('Existing campaign run lock required')
    with lock.open('rb')as stream:
        try:fcntl.flock(stream.fileno(),fcntl.LOCK_SH|fcntl.LOCK_NB)
        except BlockingIOError as exc:raise RuntimeError('Campaign is still running; no package was created')from exc
        try:yield
        finally:fcntl.flock(stream.fileno(),fcntl.LOCK_UN)


def database_snapshot(source,destination):
    """Read source and its WAL under the caller's shared run lock; write NEW DB."""
    if destination.exists():raise FileExistsError(destination)
    before=sha_bytes(stable_bytes(source))
    origin=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)
    copied=sqlite3.connect(destination)
    try:
        origin.execute('PRAGMA query_only=ON')
        counts=dict(origin.execute('SELECT status,COUNT(*) FROM operations GROUP BY status'))
        if counts.get('RESERVED',0)or counts.get('PENDING',0):
            raise RuntimeError('Unfinished campaign operations; finish review before packaging')
        original_counts={name:origin.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]
                         for name in ('metadata','operations','events')}
        origin.backup(copied)
        if copied.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise RuntimeError('SQLite snapshot integrity check failed')
        copied.execute('PRAGMA journal_mode=DELETE')
        counts_copy={name:copied.execute(f'SELECT COUNT(*) FROM {name}').fetchone()[0]
                     for name in ('metadata','operations','events')}
        if original_counts!=counts_copy:raise RuntimeError('SQLite snapshot table counts differ')
        for row in copied.execute('SELECT job_json,result_json FROM operations'):
            for encoded in row:
                if encoded:inspect_json(json.loads(encoded),'sqlite.operation')
        metadata=dict(copied.execute('SELECT key,value FROM metadata'))
        return {'source_sha256':before,'representation':'consistent SQLite backup; logical snapshot, not necessarily byte-identical to original',
                'table_counts':counts_copy,'status_counts':counts,'metadata':metadata,
                'source_unchanged':before==sha_bytes(stable_bytes(source))}
    finally:
        copied.close();origin.close()


def collect(root,campaign,presentation):
    """Explicit roots and file types. No traversal of raw data or model trees."""
    selected={};excluded=[]
    def add(path):
        relative=path.relative_to(root).as_posix()
        inspect_name(relative)
        if path.is_symlink():raise ValueError(f'Symlink refused: {relative}')
        if path.is_file():selected[relative]=path
    for pattern in ('ml/src/rhythm/e4c3_*.py','ml/scripts/e4c3_*.py',
                    'ml/tests/test_e4c3*.py','ml/tests/test_independent_e4c3*.py',
                    'docs/ml/e4c3*.md'):
        for path in sorted(root.glob(pattern)):add(path)
    for path in sorted(campaign.rglob('*')):
        if path.is_symlink():raise ValueError('Campaign symlink refused')
        if not path.is_file():continue
        local=path.relative_to(campaign)
        directories=local.parts[:-1]
        browser_or_draft=any(part.lower().startswith(('chrome','draft'))or part in FORBIDDEN_PARTS
                             for part in directories)or path.name.lower().startswith('draft')
        temporary_render=any(part.lower().startswith('render-')for part in directories)
        review_receipt=path.suffix=='.json'and any(token in path.stem for token in ('receipt','verification'))
        if browser_or_draft or(temporary_render and not review_receipt):
            excluded.append({'path':path.relative_to(root).as_posix(),'reason':'temporary rendering or browser state'});continue
        if path.name=='campaign.sqlite3':continue
        if path.suffix not in PRIVATE_EXTENSIONS:
            excluded.append({'path':path.relative_to(root).as_posix(),'reason':'private file type not allowed'});continue
        add(path)
    for path in sorted(presentation.rglob('*')):
        if path.is_symlink():raise ValueError('Presentation symlink refused')
        if path.is_file():
            if path.suffix not in VISUAL_EXTENSIONS:raise ValueError('Unexpected presentation type: '+path.suffix)
            add(path)
    # Minimal immutable historical context. No full pilot run or old journal.
    for relative in ('private/e4c1-longitudes/protocol.json',
                     'private/e4c1-longitudes/analysis/pilot-manifest.json',
                     'private/e4c1-longitudes/analysis/pilot-results.jsonl'):
        add(root/relative)
    required=('ml/src/rhythm/e4c3_analysis.py','ml/src/rhythm/e4c3_temporal.py',
              'ml/scripts/e4c3_render_report.py','ml/scripts/e4c3_audit_pilot.py')
    if not all(relative in selected for relative in required):raise ValueError('Missing review source')
    return selected,excluded


VERIFY_SCRIPT='''"""Verify the included archive manifest; standard library and no inference."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'MANIFEST_SHA256.json').read_text())
expected=manifest['files']
errors=[]
actual={p.relative_to(root).as_posix()for p in root.rglob('*')if p.is_file()}
if actual!=set(expected)|{'MANIFEST_SHA256.json'}:errors.append('inventory differs from manifest')
for name,item in expected.items():
    path=root/name
    if Path(name).is_absolute()or '..'in Path(name).parts or not path.is_file()or path.is_symlink()or hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:
        errors.append(name)
if errors:raise SystemExit('FAIL: '+', '.join(errors))
print('PASS: '+str(len(expected))+' archived files, zero trained forwards')
'''


def readme(campaign_relative,presentation_relative,protocol,source_state):
    return f'''# E4-C3 · Paquete técnico de revisión

Este paquete contiene código, pruebas, resultados archivados y presentación.
No contiene señales ECG, anotaciones originales `.atr`, pesos, credenciales ni
metadatos Git. Los archivos JSON/JSONL privados usan identificadores anónimos de
registros y contienen soportes, referencias derivadas, scores y recibos técnicos.
No se ha ejecutado ninguna inferencia para construir este ZIP.

Estado archivado: `{json.dumps(source_state,sort_keys=True)}`.
Protocolo: `{protocol.get('schema')}`; techo propio 40 000 ensembles / 120 000 miembros.
La instantánea SQLite procede de una conexión de solo lectura: conserva tablas y
resultados, pero sus bytes pueden diferir del fichero original debido al WAL.
El manifiesto distingue ambos hashes. No copia WAL, SHM ni bloqueos.

## Verificación del contenido

Descomprime en una carpeta nueva, entra en `E4-C3_revision/` y ejecuta:

```bash
python3 verificar_paquete.py
```

El manifiesto acredita integridad del paquete, no validación clínica.

## Recalcular métricas archivadas sin modelos

Solo requiere Python y biblioteca estándar. Las carpetas de salida deben ser nuevas.
El paquete `rhythm` usa un namespace: no necesita crear `__init__.py`.

```bash
PYTHONPATH=ml/src python3 -m rhythm.e4c3_analysis \\
  --manifest {campaign_relative}/protocol.json \\
  --results {campaign_relative}/results.jsonl \\
  --pilot-results private/e4c1-longitudes/analysis/pilot-results.jsonl \\
  --output-dir revision_recalculada
```

Se regeneran `summary.json`, `temporal.json` y `rows.jsonl`. Se calculan referencias,
matrices, métricas y recorridos a partir de los soportes y resultados guardados;
no se importan redes, Torch ni lectores de señal. Entrenamiento y validación
permanecen separados. Las ventanas iniciales adicionales de 5 s no se mezclan
con la comparación pareada principal.

La fidelidad respecto a los 240 soportes archivados del piloto se puede comprobar:

```bash
python3 ml/scripts/e4c3_audit_pilot.py --root . \\
  --campaign {campaign_relative} --output revision_piloto.json
```

## Regenerar figuras e informe sin inferencias

Requiere Matplotlib, NumPy y Google Chrome o Chromium en modo headless. Usa una
carpeta de presentación nueva. La auditoría archivada conserva su identidad de
inputs; no es una nueva auditoría de señales ni de pesos.

```bash
python3 ml/scripts/e4c3_render_report.py --root . \\
  --analysis {campaign_relative}/analysis/summary.json \\
  --audit {campaign_relative}/independent-audit.json \\
  --private {campaign_relative} --output revision_figuras
```

El generador aplica cifras archivadas y no carga modelos. La presentación
original está en `{presentation_relative}/`. El borrador Teams no se ha enviado.
El cruce de soportes históricos de entrenamiento ya verificado se conserva en
`{campaign_relative}/analysis/training-overlap.json`; reproducir su procedencia
completa exige el índice auténtico y los informes históricos del repositorio,
que no se duplican aquí.

## Alcance de la reproducción

`e4c3_audit_results.py` se incluye para revisión de su implementación. Su auditoría
completa requiere los archivos originales congelados para verificar sus hashes,
incluidas señales autorizadas y checkpoints. Estos bytes no están en el ZIP; no
se afirma que pueda repetirse íntegramente fuera del repositorio original.
Tampoco se incluyen dependencias operativas completas para iniciar una campaña.
No ejecutar `e4c3_cli run`: este paquete está destinado a revisión y recálculo
archivado, no a nuevas inferencias. Los scripts de ejecución se aportan como código.

Los pesos proceden del entrenamiento con 10 s; 5/7 s son transferencia de esos
pesos. La validación ya fue utilizada para desarrollo y solo dos participantes
aportan AFIB. No hay test reservado, eficacia clínica ni adquisición física nueva.
'''


def package(args):
    root=args.root.resolve();campaign=args.campaign.resolve();presentation=args.presentation.resolve()
    output=args.output_zip.absolute();sidecar=output.with_suffix(output.suffix+'.manifest.json')
    if output.suffix.lower()!='.zip':raise ValueError('Output must end in .zip')
    if output.exists()or sidecar.exists():raise FileExistsError('Choose new ZIP and manifest paths')
    if not campaign.is_relative_to(root/'private')or not presentation.is_relative_to(root/'artifacts/tfg'):
        raise ValueError('Expected campaign under private and presentation under artifacts/tfg')
    if output.is_relative_to(campaign)or output.is_relative_to(presentation):
        raise ValueError('ZIP must be outside its input trees')
    if any(name=='torch'or name.startswith(('torch.','rhythm.','ml.src.rhythm.'))for name in sys.modules):
        raise RuntimeError('Packager must not import model or campaign modules')
    audit_path=campaign/'independent-audit.json'
    audit=json.loads(stable_bytes(audit_path))
    if audit.get('status')!='PASS':raise ValueError('Independent archived audit must pass')
    for required in ('01_Resumen_Roberto.pdf','02_Informe_completo.html','03_Tablas_resultados.html'):
        if not(presentation/required).is_file():raise ValueError('Presentation not finished')
    protocol=json.loads(stable_bytes(campaign/'protocol.json'))
    output.parent.mkdir(parents=True,exist_ok=True)
    with stopped_campaign(campaign),tempfile.TemporaryDirectory(prefix='e4c3-package-',dir=output.parent)as scratch:
        temporary=Path(scratch);snapshot=temporary/'campaign.sqlite3'
        snapshot_info=database_snapshot(campaign/'campaign.sqlite3',snapshot)
        if not snapshot_info['source_unchanged']:raise RuntimeError('Source database changed during snapshot')
        selected,excluded=collect(root,campaign,presentation)
        entries={};payloads={}
        for relative,path in selected.items():
            payload=stable_bytes(path);inspect_payload(relative,payload)
            payloads[relative]=payload
            entries[relative]={'sha256':sha_bytes(payload),'bytes':len(payload),'origin':'unchanged archived file'}
        db_relative=(campaign/'campaign.sqlite3').relative_to(root).as_posix()
        payload=stable_bytes(snapshot);payloads[db_relative]=payload
        entries[db_relative]={'sha256':sha_bytes(payload),'bytes':len(payload),'origin':'read-only SQLite logical backup',**snapshot_info}
        campaign_relative=campaign.relative_to(root).as_posix();presentation_relative=presentation.relative_to(root).as_posix()
        generated={'README_REVISION.md':readme(campaign_relative,presentation_relative,protocol,snapshot_info['status_counts']).encode(),
                   'verificar_paquete.py':VERIFY_SCRIPT.encode()}
        for relative,payload in generated.items():
            inspect_payload(relative,payload);payloads[relative]=payload
            entries[relative]={'sha256':sha_bytes(payload),'bytes':len(payload),'origin':'generated review instructions'}
        if any(sha_bytes(stable_bytes(path))!=entries[relative]['sha256']for relative,path in selected.items()):
            raise RuntimeError('Archived input changed before ZIP sealing')
        manifest={'schema':'e4c3_review_package/1.0.0','utc':datetime.now(timezone.utc).isoformat(),
            'trained_forwards':0,'checkpoint_deserialization':False,'raw_amplitudes_read':False,
            'git_operations':False,'files':entries,'excluded':excluded,
            'archive_root':ARCHIVE_ROOT,'sqlite_snapshot':snapshot_info,
            'limits':['Review package, not a deployable model/runtime bundle.',
                      'Integrity is not scientific or clinical validation.',
                      'Full original provenance audit requires original excluded inputs.']}
        payloads['MANIFEST_SHA256.json']=(json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
        staged=temporary/'review.zip'
        with zipfile.ZipFile(staged,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True)as archive:
            for relative,payload in sorted(payloads.items()):
                info=zipfile.ZipInfo(ARCHIVE_ROOT+'/'+relative,date_time=(2026,11,9,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16
                archive.writestr(info,payload,compresslevel=6)
        with zipfile.ZipFile(staged)as archive:
            if archive.testzip()is not None:raise RuntimeError('ZIP CRC verification failed')
            if len(archive.namelist())!=len(payloads):raise RuntimeError('ZIP member count mismatch')
            for relative,item in entries.items():
                if sha_bytes(archive.read(ARCHIVE_ROOT+'/'+relative))!=item['sha256']:
                    raise RuntimeError('ZIP SHA256 verification failed')
        archive_sha=sha_bytes(stable_bytes(staged))
        with output.open('xb')as destination,staged.open('rb')as source:
            shutil.copyfileobj(source,destination);destination.flush();os.fsync(destination.fileno())
        receipt={**manifest,'zip':{'filename':output.name,'sha256':archive_sha,'bytes':output.stat().st_size,
            'crc_test':'PASS','member_sha256_test':'PASS','members':len(payloads)}}
        with sidecar.open('x',encoding='utf-8')as stream:
            json.dump(receipt,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write('\n')
        print(canonical({'status':'PASS','zip':str(output),'sha256':archive_sha,'files':len(payloads),
                         'bytes':output.stat().st_size,'trained_forwards':0,'manifest':str(sidecar)}))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--campaign',type=Path,required=True)
    parser.add_argument('--presentation',type=Path,required=True)
    parser.add_argument('--output-zip',type=Path,required=True)
    package(parser.parse_args())


if __name__=='__main__':main()
