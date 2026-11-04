#!/usr/bin/env python3
"""Explicit E4 technical continuation; retains failures, quotas and original freeze.

No automatic retry. Only unseen supports may run; the preserved first attempt
remains evidence. The only runtime adapter change is bounded SQLite lock wait.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import resource
import sqlite3
import sys
import time
from types import SimpleNamespace

import e4_cadencia as study

ROOT, DIRECTORY, FREEZE = study.ROOT, study.DIRECTORY, study.FREEZE
AMENDMENT = DIRECTORY / "continuation-freeze.json"
PRESERVED = DIRECTORY / "attempt-01-preserved"
ORPHAN = "db2273096bff408eaaf92834b51ddc35"


def configure_sqlite_wait(runtime_module):
    """Replace this module's connector, not the global sqlite3 implementation."""
    def connect(*args, **kwargs):
        kwargs['timeout'] = 5.0
        return sqlite3.connect(*args, **kwargs)
    runtime_module.sqlite3 = SimpleNamespace(connect=connect, Row=sqlite3.Row)


def support(row):
    return row['record_id'], row['start_tick'], row['end_tick']


def seen_outputs(path):
    rows = {}
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            key = support(row)
            if key in rows:
                raise RuntimeError('Duplicate attempted support')
            rows[key] = row
    return rows


def check_original():
    frozen = study.read(FREEZE)
    for name, expected in frozen['files'].items():
        if study.sha(ROOT / name) != expected:
            raise RuntimeError(f'Original frozen input changed: {name}')
    preservation = study.read(PRESERVED / 'preservation.json')
    for name, metadata in preservation.items():
        if study.sha(PRESERVED / name) != metadata['sha256']:
            raise RuntimeError(f'Preserved evidence changed: {name}')
    return frozen


def freeze_continuation():
    frozen = check_original()
    if AMENDMENT.exists() or (DIRECTORY / 'run-completed.json').exists():
        raise RuntimeError('Continuation already frozen or campaign complete')
    previous = study.read(DIRECTORY / 'run-failed.json')
    if previous['counts'] != {'COMPLETED': 3337, 'UNAVAILABLE': 2}:
        raise RuntimeError('Unexpected first-attempt accounting')
    rows = seen_outputs(DIRECTORY / 'predictions.jsonl')
    if len(rows) != 3339 or study.sha(DIRECTORY / 'predictions.jsonl') != study.sha(PRESERVED / 'predictions.jsonl'):
        raise RuntimeError('Original output prefix differs')
    try:
        os.kill(study.read(DIRECTORY / 'run-start.json')['pid'], 0)
    except ProcessLookupError:
        pass
    else:
        raise RuntimeError('Original process still present; do not resume')
    files = ['scripts/e4_reanudar.py', 'ml/tests/test_e4_recovery.py', 'docs/ml/e4_cadencia_continuacion_tecnica.md']
    amendment = {
        'schema':'e4_technical_continuation/1.0.0', 'created_at':datetime.now(timezone.utc).isoformat(),
        'original_freeze_sha256':study.sha(FREEZE), 'selection_and_metrics_unchanged':True,
        'weights_preparation_threshold_unchanged':True, 'new_inference_before_this_amendment':False,
        'technical_change':'SQLite connection wait 0 -> 5 s; no live database readers; not a client/RPC timeout change',
        'cause_status':'reproduced contention mechanism; exact original exception unavailable',
        'preservation_sha256':study.sha(PRESERVED / 'preservation.json'),
        'files':{name:study.sha(ROOT/name) for name in files},
        'retained_unique_outputs':3339, 'retained_unavailable':2, 'retained_repeats':12,
        'remaining_unique':frozen['planned_unique']-len(rows), 'remaining_repeats':36,
        'remaining_planned_operations':11264, 'cumulative_operation_ceiling':18000,
        'cumulative_member_ceiling':54000, 'retry_attempted_supports':False,
        'orphan_to_finalize_failed':ORPHAN,
        'resource_reporting':'First-process global CPU/peak unavailable; retain measured phase wall and per-operation times. Continuation CPU/peak reported separately.'}
    study.write_new(AMENDMENT, amendment)
    print(json.dumps({'amendment_sha256':study.sha(AMENDMENT),'remaining_unique':11228},indent=2))


def check_amendment(expected_sha=None):
    if expected_sha is not None and study.sha(AMENDMENT) != expected_sha:
        raise RuntimeError('Continuation freeze itself changed')
    amendment = study.read(AMENDMENT)
    if amendment['original_freeze_sha256'] != study.sha(FREEZE):
        raise RuntimeError('Original freeze changed')
    if amendment['preservation_sha256'] != study.sha(PRESERVED/'preservation.json'):
        raise RuntimeError('Preservation inventory changed')
    for name, expected in amendment['files'].items():
        if study.sha(ROOT / name) != expected:
            raise RuntimeError(f'Continuation implementation changed: {name}')
    return amendment


def reconcile_orphan(ledger, previous_rows, amendment_sha):
    """Never erase a reservation; close only the documented zero-member orphan."""
    row = next(r for r in previous_rows.values() if r['operation_id'] == ORPHAN)
    if row['status'] != 'UNAVAILABLE' or row['member_forwards'] != 0:
        raise RuntimeError('Orphan evidence is not the documented zero-forward failure')
    with ledger.execution_lock():
        with ledger._connection() as db:
            running = db.execute("SELECT operation_id FROM operations WHERE status='RUNNING'").fetchall()
            if [r[0] for r in running] != [ORPHAN]:
                raise RuntimeError('Unexpected orphan set; never guess recovery')
            if db.execute('SELECT COUNT(*) FROM members WHERE operation_id=?',(ORPHAN,)).fetchone()[0] != 0:
                raise RuntimeError('Orphan has member reservations; cannot infer execution')
        ledger.event('explicit_continuation_before_orphan_resolution', {'amendment_sha256':amendment_sha,
                     'preserved_diary_sha256':study.sha(PRESERVED/'ledger.sqlite3'),'operation_id':ORPHAN})
        ledger.finish(ORPHAN, 'FAILED', reason='e4_retained_interrupted_zero_member_operation')


def run_continuation():
    frozen = check_original()
    amendment = check_amendment()
    amendment_sha = study.sha(AMENDMENT)
    if (DIRECTORY/'continuation-start.json').exists():
        raise RuntimeError('Continuation already started; automatic retries forbidden')
    rows = seen_outputs(DIRECTORY/'predictions.jsonl')
    if len(rows) != 3339 or study.sha(DIRECTORY/'predictions.jsonl') != study.sha(PRESERVED/'predictions.jsonl'):
        raise RuntimeError('Prior output prefix changed')
    if study.sha(DIRECTORY/'repeats.jsonl') != study.sha(PRESERVED/'repeats.jsonl'):
        raise RuntimeError('Prior technical repetitions changed')
    if study.sha(DIRECTORY/'ledger.sqlite3') != study.sha(PRESERVED/'ledger.sqlite3'):
        raise RuntimeError('Prior ledger changed since preservation')
    with sqlite3.connect(f'file:{DIRECTORY}/ledger.sqlite3?mode=ro',uri=True) as db:
        before=db.execute('SELECT COUNT(*),SUM(repeat),SUM(1-repeat) FROM operations').fetchone()
        members=db.execute('SELECT COUNT(*) FROM members').fetchone()[0]
        if tuple(before)!=(3351,12,3339) or members!=10049:
            raise RuntimeError('Prior ledger accounting differs')
    db.close()
    from rhythm import e4_runtime as runtime_module
    from rhythm.e4_sources import iter_windows, device_audit
    configure_sqlite_wait(runtime_module)
    study.write_new(DIRECTORY/'continuation-start.json', {'amendment_sha256':amendment_sha,
                    'started_at':datetime.now(timezone.utc).isoformat(),'pid':os.getpid()})
    wall, cpu = time.perf_counter(), time.process_time()
    runtime = None
    counts = Counter(r['status'] for r in rows.values())
    emitted = 0
    try:
        runtime = runtime_module.E4Runtime(ROOT, FREEZE)
        reconcile_orphan(runtime.ledger, rows, amendment_sha)
        current = None
        with (DIRECTORY/'predictions.jsonl').open('a') as output, (DIRECTORY/'repeats.jsonl').open('a') as technical:
            for row, values, indices, frontier in iter_windows(ROOT, frozen):
                if support(row) in rows:
                    continue
                check_amendment(amendment_sha)
                if row['record_id'] != current:
                    current = row['record_id']
                    print(json.dumps({'record':current,'retained_and_completed':sum(counts.values()),'resume_elapsed_seconds':time.perf_counter()-wall}),flush=True)
                native = {key:row[key] for key in runtime_module.ROW_KEYS}
                result = runtime.infer(native,values,indices,frontier,production_preparation=row['start_tick']%3600==0)
                result.update(execution_phase='continuation-01',continuation_sha256=amendment_sha,
                              source_provenance={key:row[key] for key in ('raw_sha256','source_sha256','raw_values_sha256')})
                output.write(json.dumps(result,allow_nan=False)+'\n');output.flush()
                counts[result['status']] += 1; emitted += 1
                if result['status'] != 'COMPLETED':
                    os.fsync(output.fileno())
                    raise RuntimeError('Continuation stopped after retained unavailable result: '+result.get('reason','unknown'))
                if row['split']=='validation' and row['start_tick']==3600:
                    for stride in frozen['technical_repeat_order']:
                        check_amendment(amendment_sha)
                        repeated=runtime.infer(native,values,indices,frontier,repeat=True,production_preparation=True)
                        repeated.update(technical_schedule_label=stride,execution_phase='continuation-01',continuation_sha256=amendment_sha)
                        technical.write(json.dumps(repeated,allow_nan=False)+'\n');technical.flush()
                        if repeated['status']!='COMPLETED':
                            os.fsync(technical.fileno())
                            raise RuntimeError('Continuation technical repetition failed; no retry')
                if emitted%100==0:os.fsync(output.fileno())
            os.fsync(output.fileno());os.fsync(technical.fileno())
        if emitted != amendment['remaining_unique'] or sum(counts.values())!=frozen['planned_unique']:
            raise RuntimeError('Incomplete continuation coverage')
        study.write_new(DIRECTORY/'device-preparation.json',device_audit(ROOT))
        first=study.read(DIRECTORY/'run-failed.json')
        finished=datetime.now(timezone.utc)
        result={'freeze_sha256':study.sha(FREEZE),'continuation_sha256':amendment_sha,'counts':counts,'ledger':runtime.stats(),
                'retained_first_attempt_failures':2,'interrupted_campaign_reconciled':True,
                'wall_seconds':first['wall_seconds']+time.perf_counter()-wall,
                'wall_scope':'sum of two measured execution phases; excludes diagnosis/repair pause',
                'elapsed_start_to_finish_seconds':(finished-datetime.fromisoformat(study.read(DIRECTORY/'run-start.json')['started_at'])).total_seconds(),
                'continuation_wall_seconds':time.perf_counter()-wall,
                'process_cpu_seconds':time.process_time()-cpu,'process_cpu_scope':'continuation process only; first-process total CPU unavailable',
                'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                'peak_rss_method':'Linux getrusage RUSAGE_SELF high water mark, continuation process only',
                'first_process_observed_rss_kib':739136,'first_process_peak_rss_kib':None,
                'cold_load_seconds':runtime.cold_load_seconds,
                'cold_load_seconds_by_attempt':[first['ledger']['cold_load_seconds'],runtime.cold_load_seconds],
                'predictions_sha256':study.sha(DIRECTORY/'predictions.jsonl'),'repeats_sha256':study.sha(DIRECTORY/'repeats.jsonl'),
                'finished_at':finished.isoformat()}
        study.write_new(DIRECTORY/'run-completed.json',result)
        print(json.dumps(result,indent=2),flush=True)
    except BaseException as error:
        study.write_new(DIRECTORY/'continuation-failed.json',{'type':type(error).__name__,'error':str(error),
                        'counts':counts,'ledger':runtime.stats() if runtime else None,'wall_seconds':time.perf_counter()-wall})
        raise
    finally:
        if runtime:runtime.close()


def report():
    check_original();check_amendment()
    completed=study.read(DIRECTORY/'run-completed.json')
    for name,key in [('freeze.json','freeze_sha256'),('predictions.jsonl','predictions_sha256'),('repeats.jsonl','repeats_sha256')]:
        if study.sha(DIRECTORY/name)!=completed[key]:raise RuntimeError('Output hash mismatch: '+name)
    verification=study.read(DIRECTORY/'closure-verification.json')
    if not verification.get('interrupted_campaign_reconciled'):raise RuntimeError('Run the independent closure audit first')
    from rhythm.e4_evaluation import evaluate
    frozen=study.read(FREEZE)
    rows=list(seen_outputs(DIRECTORY/'predictions.jsonl').values())
    result=evaluate(frozen['selection'],frozen['sources']['annotations'],rows)
    result.update(freeze_sha256=study.sha(FREEZE),continuation_sha256=study.sha(AMENDMENT),run=completed)
    study.write_new(DIRECTORY/'evaluation.json',result)
    import e4_figuras as figures
    original_save=figures.save
    def save_with_resource_scope(fig,name,title,subtitle,footer):
        if name=='04_coste_y_cola':
            footer=(f"Tiempo activo acumulado: {completed['wall_seconds']:.1f} s; pausa de reparación excluida. Dos fallos originales conservados.\n"
                    f"Solo continuación: CPU {completed['process_cpu_seconds']:.1f} s; pico RSS {completed['peak_rss_kib']/1024:.0f} MiB. Sin transporte ni pintado medidos.")
        return original_save(fig,name,title,subtitle,footer)
    figures.save=save_with_resource_scope
    figures.main()
    print('Report generated with retained failures and explicit resource-measurement scope.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('freeze','run','report'))
    args=parser.parse_args()
    {'freeze':freeze_continuation,'run':run_continuation,'report':report}[args.command]()
