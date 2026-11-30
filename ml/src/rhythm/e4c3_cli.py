"""Separate offline E4-C3 campaign: plan, freeze, run/resume and export.

Only ``run --execute-authorized-frozen-protocol`` can call trained networks.
No operational service, historical ledger, app setting or scientific file is
modified. Root/private/e4c3-mitbih-completo is the only campaign output tree.
"""
import argparse
from datetime import datetime, timezone
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import time

from .e4c3_planning import make_plan,add_historical_parity,file_sha256,canonical,digest,require
from .e4c3_ledger import CampaignLedger

SELECTED='ml/models/rhythm_v1/own_nafib_20261030_v3_local/selected.json'
HISTORICAL='private/e4c1-longitudes/analysis/pilot-results.jsonl'


def utc():return datetime.now(timezone.utc).isoformat()


def write_new(path,value):
    with Path(path).open('x',encoding='utf-8')as stream:
        json.dump(value,stream,sort_keys=True,indent=2,ensure_ascii=True,allow_nan=False)
        stream.write('\n');stream.flush();os.fsync(stream.fileno())


def replace_snapshot(path,value):
    temporary=Path(str(path)+'.tmp')
    require(not temporary.is_symlink()and not Path(path).is_symlink(),'e4c3_snapshot_symlink')
    with temporary.open('w',encoding='utf-8')as stream:
        json.dump(value,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
        stream.flush();os.fsync(stream.fileno())
    os.replace(temporary,path)


def campaign_directory(root,path):
    """Accept absolute or process-CWD-relative paths inside the campaign tree."""
    root=Path(root).resolve();candidate=Path(path).absolute()
    current=Path(candidate.anchor)
    # Check links before '..' or resolve can hide the component traversed.
    for part in candidate.parts[1:]:
        current=current.parent if part=='..'else current/part
        require(not current.is_symlink(),'e4c3_campaign_symlink')
    candidate=candidate.resolve()
    require(candidate.is_relative_to(root/'private/e4c3-mitbih-completo'),'e4c3_private_directory_required')
    candidate.mkdir(parents=True,exist_ok=True)
    return candidate


def environment():
    return {'device':'cpu','dtype':'float32','batch':1,'threads':4,'interop_threads':1,
        'deterministic_algorithms':True,'python':platform.python_version(),
        'dependencies':{name:importlib.metadata.version(name)for name in('numpy','scipy','torch','wfdb')},
        'machine':platform.machine(),'logical_cpus':os.cpu_count(),
        'cpu_model':next((line.split(':',1)[1].strip()for line in Path('/proc/cpuinfo').read_text().splitlines()
                          if line.startswith('model name')),platform.machine())}


def code_files(root):
    paths=list((root/'ml/src/rhythm').glob('*.py'))+list((root/'ml/tests').glob('test_e4c3*.py'))
    paths += [root/'shared/v3ContextProfiles.json',root/'shared/v3TemporalPolicies.json']
    return {str(path.relative_to(root)):file_sha256(path)for path in sorted(paths)}


def build(root,directory):
    inventory=json.loads((directory/'inventory.json').read_text())
    require(inventory['status']in('PASS','PASS_WITH_DECLARED_LIMITS'),'e4c3_inventory_not_authorized')
    plan=make_plan(inventory)
    historical=[json.loads(line)for line in(root/HISTORICAL).read_text().splitlines()if line.strip()]
    return add_historical_parity(plan,historical)


def dry_run(root,directory):
    plan=build(root,directory)
    write_new(directory/'dry-run.json',{'schema':'e4c3_dry_run/1.0.0','utc':utc(),'trained_forwards':0,
        'plan_sha256':digest(plan),'counts':plan['counts'],'budget':plan['budget'],
        'parity_jobs':[{key:job[key]for key in('job_id','record_id','length_seconds','start_tick','end_tick')}
                       for job in plan['jobs']if job['kind']=='parity'],
        'records':len(plan['records']),'participants':len({r['group_id']for r in plan['records']})})
    return plan['budget']


def freeze(root,directory,preflight,methodology):
    require(not(directory/'protocol.json').exists(),'e4c3_protocol_already_frozen')
    plan=build(root,directory);code=code_files(root)
    pre=json.loads(Path(preflight).read_text())
    require(pre.get('status')=='PASS'and pre.get('trained_forwards')==0 and pre.get('code_sha256')==code,
            'e4c3_current_artificial_preflight_required')
    git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    branch=subprocess.check_output(['git','branch','--show-current'],cwd=root,text=True).strip()
    require(branch=='experiment/contextos-multiescala-e4c','e4c3_branch_changed')
    files={str(Path(preflight).resolve().relative_to(root)):file_sha256(preflight),
        str((directory/'inventory.json').relative_to(root)):file_sha256(directory/'inventory.json'),
        HISTORICAL:file_sha256(root/HISTORICAL),SELECTED:file_sha256(root/SELECTED)}
    for relative in methodology:
        path=(root/relative).resolve()
        require(path.is_relative_to(root)and path.is_file(),'e4c3_methodology_missing')
        files[str(path.relative_to(root))]=file_sha256(path)
    require(bool(methodology),'e4c3_frozen_metrics_protocol_required')
    for record in plan['records']:
        for extension,item in record['source_files'].items():
            require(item['path']==f"ml/data/raw/mitbih_original/1.0.0/{record['record_id']}.{extension}"
                    and extension in('hea','atr','dat'),'e4c3_source_path')
            require(file_sha256(root/item['path'])==item['sha256'],'e4c3_source_changed_before_freeze')
            files[item['path']]=item['sha256']
    from .own_worker_v3 import validate_manifest
    manifest,policy,_=validate_manifest(root,SELECTED,files[SELECTED],weights=False)
    for member in manifest['members']:
        require(file_sha256(root/member['checkpoint_path'])==member['checkpoint_sha256'],'e4c3_checkpoint_changed')
        files[member['checkpoint_path']]=member['checkpoint_sha256']
    policy_path=manifest['decision_policy']['path'];files[policy_path]=file_sha256(root/policy_path)
    for job in plan['jobs']:
        if job['kind']=='parity':
            record=next(r for r in plan['records']if r['record_id']==job['record_id'])
            require(job['historical_expected']['source_sha256']==record['source_sha256'],'e4c3_archived_source_incompatible')
            require(all(all(old[k]==new[k]for k in('configuration','seed','epoch','checkpoint_sha256'))
                        for old,new in zip(job['historical_expected']['members'],manifest['members'])),'e4c3_archived_members_incompatible')
    protocol={**plan,'schema':'e4c3_frozen_protocol/1.0.0','frozen_utc':utc(),'base_commit':git_head,'branch':branch,
        'code_sha256':code,'files_sha256':files,'conditions':environment(),
        'selected_manifest_sha256':files[SELECTED],'members':manifest['members'],'decision_policy':policy,
        'ensemble_sha256':manifest['ensemble_sha256'],'preflight_sha256':file_sha256(preflight),
        'frozen_methodology':methodology,'historical_file_sha256':files[HISTORICAL],
        'timing':'perf_counter; preparation includes window projection/guard; inference sums model+softmax of three members; preparation and inference exclude ledger commits; total includes three durable before-member hooks and controls, but excludes source decoding, ensemble reservation/finalization, transport and signal wait; source-load time separate',
        'failure_rule':'reserve1+3 before preparation; no refund/retry; interrupted reserved attempts terminal unavailable',
        'resume_rule':'same sealed protocol/code/dependencies/inputs; own terminal results reused without forwards; all unattempted jobs remain pending',
        'new_training':False,'app_modified':False,'test_access':False,'trained_forwards_before_freeze':0}
    write_new(directory/'protocol.json',protocol)
    write_new(directory/'freeze-receipt.json',{'utc':utc(),'protocol_sha256':file_sha256(directory/'protocol.json'),
        'trained_forwards_before_freeze':0,'budget':protocol['budget']})
    return {'protocol_sha256':file_sha256(directory/'protocol.json'),'budget':protocol['budget']}


def verify_seal(root,directory):
    receipt=json.loads((directory/'freeze-receipt.json').read_text())
    require(file_sha256(directory/'protocol.json')==receipt['protocol_sha256'],'e4c3_protocol_changed')
    protocol=json.loads((directory/'protocol.json').read_text())
    require(code_files(root)==protocol['code_sha256'],'e4c3_code_changed_after_freeze')
    require(environment()==protocol['conditions'],'e4c3_environment_changed_after_freeze')
    require(all(file_sha256(root/path)==value for path,value in protocol['files_sha256'].items()),'e4c3_frozen_file_changed')
    require(build(root,directory)['jobs']==protocol['jobs'],'e4c3_plan_changed')
    return protocol,receipt['protocol_sha256']


def run(root,directory,*,execute=False,max_new_jobs=None):
    require(execute is True,'e4c3_explicit_frozen_execution_required')
    protocol,protocol_hash=verify_seal(root,directory)
    require(max_new_jobs is None or type(max_new_jobs)is int and max_new_jobs>0,'e4c3_max_new_jobs')
    from .e4c3_runtime import NativeSource,OfflinePredictor,compare_parity
    ledger=CampaignLedger(directory/'campaign.sqlite3',protocol_hash,protocol['jobs'])
    started=time.perf_counter();new=0;parity=[];initial=ledger.state();error=None;predictor=None;source=None
    try:
        with ledger.exclusive_run():
            recovered=ledger.recover_interrupted()
            rows={row['job_id']:row for row in ledger.rows()}
            source=NativeSource(root,protocol['records'])
            records={row['record_id']:row for row in protocol['records']}
            for job in protocol['jobs']:
                old=rows[job['job_id']]
                if old['status']!='PENDING':
                    if job['kind']=='parity':
                        parity.append(compare_parity(job,old,records[job['record_id']],protocol['members'],
                            atol=protocol['parity']['atol'],rtol=protocol['parity']['rtol']))
                    continue
                if max_new_jobs is not None and new>=max_new_jobs:break
                if (directory/'STOP').exists():break
                if job['kind']!='parity':require(len(parity)==6,'e4c3_parity_incomplete')
                if predictor is None:
                    predictor=OfflinePredictor(root,protocol['selected_manifest_sha256'])
                    write_new(directory/f'load-{time.time_ns()}.json',{'utc':utc(),'load_seconds':predictor.load_seconds,
                        'protocol_sha256':protocol_hash,'trained_forwards_for_load':0})
                require(ledger.reserve(job),'e4c3_unexpected_concurrent_operation')
                try:
                    values=source.support(job)
                    result=predictor.predict(job,values,lambda index:ledger.before_member(job['job_id'],index))
                except Exception as exception:
                    result={'job_id':job['job_id'],'status':'FAILED','predicted_class':None,'reason':str(exception),
                        'error_type':type(exception).__name__,'member_forwards':0}
                result['protocol_sha256']=protocol_hash
                ledger.finish(job['job_id'],result);new+=1
                if job['kind']=='parity':
                    parity.append(compare_parity(job,result,records[job['record_id']],protocol['members'],
                        atol=protocol['parity']['atol'],rtol=protocol['parity']['rtol']))
                    replace_snapshot(directory/'parity-receipt.json',{'status':'PASS'if len(parity)==6 else'PARTIAL',
                        'protocol_sha256':protocol_hash,'comparisons':parity})
                if any(word in result.get('reason','')for word in('state_changed','tensor_changed','source_changed','header_changed')):
                    raise RuntimeError('e4c3_integrity_failure_stop:'+result['reason'])
                if new%100==0:
                    print(canonical({'new_operations_this_process':new,'record_id':job['record_id'],
                        'split':job['split'],'elapsed_seconds':time.perf_counter()-started,'ledger':ledger.state()}),flush=True)
                if new%1080==0:ledger.export(directory/'results.jsonl')
    except BaseException as exception:
        error={'type':type(exception).__name__,'reason':str(exception)}
        # Exclusive lock was released by context manager; no recovery here.
        # A fresh run marks any stranded RESERVED row INTERRUPTED under lock.
    finally:
        ledger.export(directory/'results.jsonl');state=ledger.state()
        receipt={'utc':utc(),'protocol_sha256':protocol_hash,'state':state,'initial_state':initial,
            'new_operations_this_process':new,'reused_terminal_this_process':sum(initial['status_counts'].get(k,0)
                for k in('COMPLETED','FAILED','INTERRUPTED')),'elapsed_seconds':time.perf_counter()-started,
            'status':'STOPPED_ERROR'if error else'COMPLETE'if not any(state['status_counts'].get(k,0)for k in('PENDING','RESERVED'))else'PARTIAL',
            'error':error,'source_loads':source.loads if source else[],'parity_passed':len(parity),
            'load_seconds':predictor.load_seconds if predictor else None}
        write_new(directory/f'run-{time.time_ns()}.json',receipt)
        ledger.close()
    if error:raise RuntimeError(canonical(receipt))
    verify_seal(root,directory)
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('dry-run','freeze','verify','run'))
    parser.add_argument('--root',type=Path,default=Path.cwd());parser.add_argument('--directory',type=Path,required=True)
    parser.add_argument('--preflight',type=Path);parser.add_argument('--methodology',action='append',default=[])
    parser.add_argument('--execute-authorized-frozen-protocol',action='store_true')
    parser.add_argument('--max-new-jobs',type=int)
    args=parser.parse_args();root=args.root.resolve();directory=campaign_directory(root,args.directory)
    if args.command=='dry-run':result=dry_run(root,directory)
    elif args.command=='freeze':
        require(args.preflight is not None,'e4c3_preflight_required');result=freeze(root,directory,args.preflight,args.methodology)
    elif args.command=='verify':
        _,value=verify_seal(root,directory);result={'verified':True,'protocol_sha256':value,'trained_forwards':0}
    else:result=run(root,directory,execute=args.execute_authorized_frozen_protocol,max_new_jobs=args.max_new_jobs)
    print(canonical(result),flush=True)


if __name__=='__main__':main()
