"""#127: ciclo de intento supervisado; sin modelos ni E/S al importar.

El llamador valida autorización, identidades y datos antes de esta frontera.
Las pruebas usan exclusivamente ledgers y procesos ficticios en /tmp.
"""
from contextlib import contextmanager
import ctypes
import fcntl
import json
import math
import multiprocessing
import os
from pathlib import Path
import signal
import re
import tempfile
import time

import psutil

from attempt_ledger import TERMINAL
from evaluation_guards import digest_json, sha256_file


def read_json(path):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError('Clave JSON duplicada')
            value[key] = item
        return value
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))


def create_json(path, value):
    """Publicación atómica create-only: nunca sustituye evidencia existente."""
    payload = (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2)+'\n').encode()
    create_bytes(path,payload)


def create_bytes(path,payload):
    """Publica bytes completos con fsync y enlace exclusivo en el mismo FS."""
    path = Path(path).absolute()
    if path != path.resolve():
        raise PermissionError('Destino con alias')
    descriptor, temporary = tempfile.mkstemp(prefix='.pending-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        os.unlink(temporary)


@contextmanager
def campaign_lock(directory):
    directory = Path(directory).absolute()
    if directory != directory.resolve():
        raise PermissionError('Directorio con alias')
    directory.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(directory / '.campaign.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(descriptor)


def attempt_state(ledger, attempt):
    events = [e for e in ledger.read()['events'] if e['attempt_id'] == attempt]
    return events[-1] if events else None


def resource_preflight(limits, available=None):
    for key in ('maximum_wall_seconds','maximum_process_rss_bytes','minimum_available_ram_bytes'):
        value = limits[key]
        if type(value) not in (int,float) or not 0 < value < float('inf'):
            raise ValueError('Límite no finito o no positivo')
    memory = psutil.virtual_memory().available if available is None else available
    if memory < limits['minimum_available_ram_bytes']:
        raise RuntimeError('BLOCKED_RAM_BEFORE_RESERVATION')
    return {'available_ram_bytes': memory, 'limits': limits}


def _resource_observation(directory, attempt, resources):
    """Bajo campaign_lock y sin reserva: observa de nuevo, nunca sobrescribe."""
    for name in ('worker_started.json','worker_result.json','supervisor.json','result.json'):
        path=directory/name
        if path.exists() or path.is_symlink():
            raise RuntimeError('BLOCKED_EXECUTION_EVIDENCE_WITHOUT_RESERVATION: '+name)
    first=directory/'resource_precheck.json'
    later=sorted(directory.glob('resource_precheck_*.json'))
    if later and not first.exists():
        raise ValueError('Cadena precheck sin observación inicial')
    paths=([first] if first.exists() or first.is_symlink() else [])+later
    previous=None
    for sequence,path in enumerate(paths,1):
        expected='resource_precheck.json' if sequence==1 else f'resource_precheck_{sequence:06d}.json'
        if path.name!=expected or path.is_symlink():
            raise ValueError('Secuencia precheck incompleta o alias')
        value=read_json(path)
        if (not isinstance(value,dict) or value.get('limits')!=resources['limits']
                or type(value.get('available_ram_bytes')) is not int or value['available_ram_bytes']<0):
            raise ValueError('Observación precheck inválida o de otros límites')
        legacy=sequence==1 and set(value)=={'available_ram_bytes','limits'}
        if not legacy and (value.get('attempt_id')!=attempt or type(value.get('sequence')) is not int
                           or value['sequence']!=sequence
                           or value.get('previous_sha256')!=previous):
            raise ValueError('Identidad/enlace SHA de precheck incoherente')
        previous=sha256_file(path)
    sequence=len(paths)+1
    name='resource_precheck.json' if sequence==1 else f'resource_precheck_{sequence:06d}.json'
    path=directory/name
    create_json(path,dict(resources,attempt_id=attempt,sequence=sequence,previous_sha256=previous))
    return {'path':name,'sha256':sha256_file(path)}


def _child(directory, worker, args, parent_pid):
    """Un worker por reserva. Muerte del supervisor termina el worker Linux."""
    if os.name != 'posix' or not Path('/proc').is_dir():
        raise RuntimeError('Supervisor requiere Linux')
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(1, signal.SIGTERM) != 0 or os.getppid() != parent_pid:
        raise RuntimeError('No se pudo fijar muerte ligada al supervisor')
    proc = psutil.Process()
    directory = Path(directory)
    create_json(directory/'worker_started.json', {'pid':os.getpid(),'create_time':proc.create_time()})
    try:
        payload = worker(directory, *args)
        create_json(directory/'worker_result.json', {'status':'COMPLETED','payload':payload})
    except BaseException as error:
        create_json(directory/'worker_result.json', {'status':'FAILED',
                    'reason':type(error).__name__+': '+str(error)})
        raise


def supervise(process, limits, *, clock=time.monotonic, sleep=time.sleep, memory=None):
    """Control activo: supera pared/RSS => termina proceso antes de devolver."""
    start, peak, samples = clock(), None, 0
    memory = memory or (lambda: psutil.Process(process.pid).memory_info().rss)
    state, reason = 'COMPLETED', None
    try:
        while process.is_alive():
            elapsed = clock()-start
            try:
                rss = memory()
            except psutil.NoSuchProcess:
                if process.is_alive():
                    raise RuntimeError('No se puede medir RSS del worker activo')
                break
            if type(rss) is not int or rss < 0:
                raise ValueError('RSS inválido')
            peak = max(peak or 0,rss)
            samples += 1
            if elapsed > limits['maximum_wall_seconds'] or rss > limits['maximum_process_rss_bytes']:
                state,reason='CENSORED','WALL_LIMIT' if elapsed > limits['maximum_wall_seconds'] else 'RSS_LIMIT'
                process.terminate()
                break
            sleep(0.05)
    except BaseException:
        if process.is_alive():
            process.terminate()
        process.join(timeout=3)
        if process.is_alive():
            process.kill()
            process.join(timeout=3)
        raise
    process.join(timeout=3)
    if process.is_alive():
        process.kill()
        process.join(timeout=3)
    if process.is_alive():
        raise RuntimeError('Worker no terminado; recuperación bloqueada')
    wall_seconds=clock()-start
    if state=='COMPLETED' and wall_seconds > limits['maximum_wall_seconds']:
        state,reason='CENSORED','WALL_LIMIT'
    if state=='COMPLETED' and process.exitcode != 0:
        state,reason='FAILED','WORKER_EXIT_'+str(process.exitcode)
    return {'state':state,'reason':reason,'wall_seconds':wall_seconds,
            'sampled_peak_rss_bytes':peak,'rss_sampling_seconds':0.05,'rss_samples':samples,
            'rss_observation_status':'MEASURED' if samples else 'NOT_MEASURED'}


def _result(directory, attempt, validator):
    outcome=read_json(directory/'worker_result.json')
    if not isinstance(outcome,dict) or outcome.get('status') not in ('COMPLETED','FAILED'):
        raise ValueError('Resultado worker inválido')
    if outcome['status']=='COMPLETED':
        if not isinstance(outcome.get('payload'),dict):
            raise ValueError('Payload worker debe ser un objeto')
        validator(directory,outcome['payload'])
    elif not isinstance(outcome.get('reason'),str) or not outcome['reason']:
        raise ValueError('Fallo sin motivo')
    return outcome


def finish(ledger, directory, attempt, result):
    path=directory/'result.json'
    create_json(path,result)
    state=result['state']
    ledger.transition(attempt,state,reason=result.get('reason'),
                      result={'result_sha256':sha256_file(path)})
    return result


def _worker_inactive(directory):
    """Exige identidad válida; ausencia/ambigüedad nunca acreditan muerte."""
    marker=directory/'worker_started.json'
    if not marker.exists() or marker.is_symlink():
        raise RuntimeError('BLOCKED_UNKNOWN_WORKER; no relanzamiento automático')
    identity=read_json(marker)
    if (not isinstance(identity,dict) or type(identity.get('pid')) is not int or identity['pid']<=0
            or type(identity.get('create_time')) not in (int,float)
            or not math.isfinite(identity['create_time']) or identity['create_time']<0):
        raise ValueError('Identidad de worker inválida; proceso desconocido')
    try:
        proc=psutil.Process(identity['pid'])
        if proc.create_time()==identity['create_time'] and proc.status()!=psutil.STATUS_ZOMBIE:
            raise RuntimeError('BLOCKED_WORKER_STILL_ACTIVE')
    except psutil.NoSuchProcess:
        return
    except psutil.AccessDenied as error:
        raise RuntimeError('BLOCKED_UNKNOWN_WORKER; acceso a identidad denegado') from error


def _invalid_recovery(ledger,directory,attempt,event,error):
    """Conserva bytes y SHA; solo terminaliza si se acredita worker inactivo."""
    evidence={}
    for name in ('result.json','supervisor.json','worker_result.json'):
        path=directory/name
        if path.is_symlink():
            raise ValueError('BLOCKED_INVALID_RECOVERY_EVIDENCE; alias en '+name) from error
        if path.is_file():
            evidence[name]=sha256_file(path)
    observation={'attempt_id':attempt,'status':'INVALID_RECOVERY_EVIDENCE',
                 'reason':type(error).__name__+': '+str(error),'evidence':evidence}
    path=directory/('recovery_invalid_'+digest_json(observation)+'.json')
    if path.exists():
        if read_json(path)!=observation:
            raise ValueError('Observación de recuperación previa alterada') from error
    else:
        create_json(path,observation)
    observation_sha=sha256_file(path)
    detail='; evidence_sha256='+observation_sha+'; '+str(error)
    if event['state'] in TERMINAL:
        raise ValueError('BLOCKED_INVALID_RECOVERY_EVIDENCE; terminal preservado'+detail) from error
    try:
        _worker_inactive(directory)
    except (ValueError,RuntimeError,OSError,OverflowError) as ambiguity:
        raise ValueError('BLOCKED_INVALID_RECOVERY_EVIDENCE'+detail+'; '+str(ambiguity)) from error
    ledger.transition(attempt,'FAILED',reason='INVALID_RECOVERY_EVIDENCE'+detail,
                      result={'invalid_evidence_sha256':observation_sha,'invalid_evidence_file':path.name})
    raise ValueError('FAILED_INVALID_RECOVERY_EVIDENCE'+detail) from error


def reconcile(ledger, directory, attempt, validator):
    """Nunca reserva ni ejecuta. La ambigüedad de proceso requiere revisión."""
    directory=Path(directory)
    event=attempt_state(ledger,attempt)
    if event is None:
        raise RuntimeError('No existe intento para recuperar')
    final=directory/'result.json'
    if final.exists() or final.is_symlink():
        try:
            if final.is_symlink():
                raise ValueError('Resultado final es un alias')
            result=read_json(final)
            if (not isinstance(result,dict) or result.get('attempt_id')!=attempt
                    or not isinstance(result.get('state'),str) or result['state'] not in TERMINAL):
                raise ValueError('Resultado final debe ser objeto con identidad/estado terminal válidos')
            if result['state']!='COMPLETED' and (not isinstance(result.get('reason'),str) or not result['reason']):
                raise ValueError('Estado fallido sin motivo textual')
            if result['state']=='COMPLETED':
                if not isinstance(result.get('supervisor'),dict):
                    raise ValueError('Supervisor anidado debe ser objeto')
                for name, key in (('worker_result.json','worker_result_sha256'),
                                  ('supervisor.json','supervisor_sha256')):
                    if result.get(key)!=sha256_file(directory/name):
                        raise ValueError('Evidencia de recuperación alterada: '+name)
                telemetry=read_json(directory/'supervisor.json')
                if (not isinstance(telemetry,dict) or telemetry!=result['supervisor']
                        or telemetry.get('state')!='COMPLETED'):
                    raise ValueError('Supervisor no confirma finalización')
                for key in ('wall_seconds','rss_sampling_seconds'):
                    value=telemetry.get(key)
                    if (type(value) not in (int,float) or not math.isfinite(value)
                            or value<0 or (key=='rss_sampling_seconds' and value==0)):
                        raise ValueError('Telemetría numérica inválida: '+key)
                count,peak=telemetry.get('rss_samples'),telemetry.get('sampled_peak_rss_bytes')
                if (type(count) is not int or count<0 or telemetry.get('reason') is not None
                        or (count==0 and (peak is not None or telemetry.get('rss_observation_status')!='NOT_MEASURED'))
                        or (count>0 and (type(peak) is not int or peak<0
                                        or telemetry.get('rss_observation_status')!='MEASURED'))):
                    raise ValueError('RSS/razón de supervisor no acredita éxito')
                reservations=[e for e in ledger.read()['events']
                              if e['attempt_id']==attempt and e['state']=='RESERVED']
                if len(reservations)!=1:
                    raise ValueError('Falta reserva única para contrastar supervisor')
                limits=reservations[0]['preregistration']['resources']
                if (telemetry['wall_seconds']>limits['maximum_wall_seconds']
                        or (peak is not None and peak>limits['maximum_process_rss_bytes'])):
                    raise ValueError('Supervisor COMPLETED excede límites reservados')
                if _result(directory,attempt,validator)['status']!='COMPLETED':
                    raise ValueError('Worker no completado')
            if event['state'] in TERMINAL:
                recorded=event.get('result')
                if (not isinstance(recorded,dict) or event['state']!=result['state']
                        or recorded.get('result_sha256')!=sha256_file(final)):
                    raise ValueError('Resultado terminal no coincide con ledger')
        except (ValueError,TypeError,KeyError,OSError,OverflowError) as error:
            _invalid_recovery(ledger,directory,attempt,event,error)
        if event['state'] not in TERMINAL:
            _worker_inactive(directory)
            ledger.transition(attempt,result['state'],reason=result.get('reason'),
                              result={'result_sha256':sha256_file(final)})
        return result
    if event['state'] in TERMINAL:
        if event['state']=='COMPLETED':
            raise RuntimeError('BLOCKED_MISSING_COMPLETION_EVIDENCE')
        return {'attempt_id':attempt,'state':event['state'],'reason':event.get('reason'),
                'evidence':'NO_FINAL_RESULT; inspect conserved failure'}
    _worker_inactive(directory)
    # Sin telemetría final del supervisor no convertir salida huérfana en PASS.
    return finish(ledger,directory,attempt,{'attempt_id':attempt,'state':'INTERRUPTED',
                  'reason':'Supervisor incompleto; evidencia worker conservada sin repetir cálculo'})


def run_attempt(ledger, campaign, directory, attempt, preregistration, worker, args, validator,
                *, limits, expected_ledger_sha, process_factory=None, prerequisite=None):
    """El código de producción llama solo tras autorización y sello validados."""
    campaign,directory=Path(campaign),Path(directory)
    with campaign_lock(campaign):
        if attempt_state(ledger,attempt):
            return reconcile(ledger,directory,attempt,validator)
        if not ledger.path.is_file() or sha256_file(ledger.path)!=expected_ledger_sha:
            raise RuntimeError('Ledger distinto del snapshot sellado; no reservar')
        if prerequisite is not None:
            prerequisite()
        resources=resource_preflight(limits)
        _resource_observation(directory,attempt,resources)
        ledger.reserve(attempt,preregistration)
        process=None
        try:
            ledger.transition(attempt,'STARTED')
            factory=process_factory or multiprocessing.get_context('spawn').Process
            process=factory(target=_child,args=(str(directory),worker,args,os.getpid()))
            process.start()
            telemetry=supervise(process,limits)
            create_json(directory/'supervisor.json',telemetry)
            if telemetry['state']!='COMPLETED':
                return finish(ledger,directory,attempt,{'attempt_id':attempt,**telemetry})
            outcome=_result(directory,attempt,validator)
            if outcome['status']=='FAILED':
                return finish(ledger,directory,attempt,{'attempt_id':attempt,'state':'FAILED',
                              'reason':outcome['reason'],'supervisor':telemetry})
            return finish(ledger,directory,attempt,{'attempt_id':attempt,'state':'COMPLETED',
                          'worker_result_sha256':sha256_file(directory/'worker_result.json'),
                          'supervisor_sha256':sha256_file(directory/'supervisor.json'),
                          'supervisor':telemetry})
        except BaseException as error:
            if process is not None and process.is_alive():
                process.terminate()
                process.join(timeout=3)
                if process.is_alive():
                    process.kill()
                    process.join(timeout=3)
                if process.is_alive():
                    raise RuntimeError('BLOCKED_WORKER_STILL_ACTIVE') from error
            event=attempt_state(ledger,attempt)
            if event['state'] not in TERMINAL and not (directory/'result.json').exists():
                ledger.transition(attempt,'INTERRUPTED' if isinstance(error,KeyboardInterrupt) else 'FAILED',
                                  reason=type(error).__name__+': '+str(error))
            raise
