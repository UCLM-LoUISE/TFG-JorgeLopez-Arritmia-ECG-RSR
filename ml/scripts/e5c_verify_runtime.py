"""Bounded technical parity against frozen development archives, never test.

Requires the frozen E5-C technical protocol and durable budget environment.
Uses the production JS window bridge and Python resident. No training or fits.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'ml/src'))
from rhythm.e5c_worker import CommitteeResident, read_native_support, POLICY_PATH, POLICY_SHA256
from rhythm.e5c_budget import VerificationBudget
from rhythm.mitbih_library import read_authority, read_page


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def window_for_support(support):
    ctx, grant, _ = read_authority(ROOT)
    record=next(r for r in ctx['catalog']['records']if r['record_id']==support['record_id'])
    channel=next(c['index']for c in record['channels']if c['name']=='MLII')
    page=read_page(ROOT,{'record_id':support['record_id'],'channel':channel,
        'start_tick':support['start_tick'],'count':3600,'annotations':False},ctx['catalog'],grant)
    javascript="""import fs from 'node:fs';
import {createDemoWindows} from './frontend/src/lib/mitbihDemo.js';
import {ownLibraryWindow} from './frontend/src/lib/ownModelWindow.js';
import {expertRequestWindow} from './frontend/src/lib/expertCriterion.js';
const page=JSON.parse(fs.readFileSync(0,'utf8'));let result=null;
const builder=createDemoWindows((row,signal)=>{result=expertRequestWindow(ownLibraryWindow(row,signal,null));});
builder.reset(page.start_tick);builder.feed(page.signal,page.start_tick,page.end_tick,()=>null);
if(!result)throw Error('No complete original window');process.stdout.write(JSON.stringify(result));"""
    output=subprocess.run(['node','--input-type=module','-e',javascript],cwd=ROOT,
        input=json.dumps(page),text=True,capture_output=True,check=True)
    return json.loads(output.stdout)


def run(protocol_path, ledger_path, output, attempt):
    protocol_path=Path(protocol_path).absolute();ledger_path=Path(ledger_path).absolute()
    protocol=json.loads(protocol_path.read_text())
    budget=VerificationBudget(ledger_path,protocol_path)
    if sha(ROOT/POLICY_PATH)!=protocol['policy_sha256'] or POLICY_SHA256!=protocol['policy_sha256']:
        raise ValueError('Technical policy mismatch')
    for path,digest in protocol['source_files_sha256'].items():
        if sha(ROOT/path)!=digest:raise ValueError('Source changed: '+path)
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    code=['ml/scripts/e5c_verify_runtime.py','ml/src/rhythm/e5c_worker.py',
          'ml/src/rhythm/e5c_budget.py','ml/src/rhythm/e5c_committee.py',
          'frontend/src/lib/ownModelWindow.js','frontend/src/lib/mitbihDemo.js','frontend/src/lib/expertCriterion.js']
    snapshot=output/'code';snapshot.mkdir()
    code_hashes={}
    for name in code:
        target=snapshot/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes());code_hashes[name]=sha(target)
    header={'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'protocol_sha256':sha(protocol_path),
        'code_sha256':code_hashes,'attempt':attempt,'scope':'Real CPU checkpoints; authentic MLII development windows; no physical acquisition or reserved test.',
        'budget_before':budget.snapshot(),'parity_atol':1e-5,'parity_rtol':1e-4,'cases':[]}
    (output/'receipt.json').write_text(json.dumps(header,indent=2)+'\n')
    os.environ['E5C_VERIFICATION_PROTOCOL']=str(protocol_path);os.environ['E5C_VERIFICATION_LEDGER']=str(ledger_path)
    resident=None
    cohort_path='private/e5b-comite-expertos/revision-20261109-01/cohort.json'
    policy=json.loads((ROOT/POLICY_PATH).read_text())
    cohort_bytes=(ROOT/cohort_path).read_bytes()
    cohort_sha256=hashlib.sha256(cohort_bytes).hexdigest()
    if cohort_sha256!=policy['archive_hashes'][cohort_path]:
        raise ValueError('Archived comparison inputs changed')
    header['comparison_archive_sha256']=cohort_sha256
    cohort=json.loads(cohort_bytes)
    try:
        started=time.perf_counter();resident=CommitteeResident(ROOT)
        header['load_seconds_measured']=time.perf_counter()-started
        if budget.snapshot()['invoked_calls']!=header['budget_before']['invoked_calls']:
            raise AssertionError('Loading executed weights')
        for index,support in enumerate(protocol['supports']):
            window=window_for_support(support)
            result=resident.predict(window,'technical-'+attempt,'support-'+str(index))
            case={'record_id':support['record_id'],'start_tick':support['start_tick'],'end_tick':support['end_tick'],
                  'reference_from_archive_not_model_input':support['truth'],'archived_category':support['category'],
                  'used_to_fit_weights':support['used_to_fit_policy_weights'],'result':result,'comparisons':[]}
            header['cases'].append(case)
            if result['status']!='COMPLETED':raise AssertionError('Resident failure: '+str(result.get('error')))
            for expert in result['experts']:
                expected_score=cohort['native_scores'][expert['id']][support['id']]
                expected_vote=cohort['native_predictions'][expert['id']][support['id']]
                difference=abs(expert['native_score']-expected_score)
                passed=difference<=1e-5+1e-4*abs(expected_score)and expert['vote']==expected_vote
                case['comparisons'].append({'expert':expert['id'],'archived_score':expected_score,
                    'real_score':expert['native_score'],'absolute_difference':difference,
                    'archived_vote':expected_vote,'real_vote':expert['vote'],'pass':passed})
                if not passed:raise AssertionError('Native parity failed: '+expert['id'])
            if result['result']['predicted_class']!=support['predicted_class']:
                raise AssertionError('Global decision differs from frozen native votes')
            case['parity_pass']=True
            (output/'receipt.json').write_text(json.dumps(header,indent=2,ensure_ascii=False)+'\n')
        header['status']='PASSED'
    except Exception as error:
        header['status']='FAILED';header['error']=type(error).__name__+': '+str(error)
        raise
    finally:
        header['budget_after']=budget.snapshot()
        (output/'receipt.json').write_text(json.dumps(header,indent=2,ensure_ascii=False)+'\n')
    return header


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--protocol',required=True);p.add_argument('--ledger',required=True)
    p.add_argument('--output',required=True);p.add_argument('--attempt',required=True)
    a=p.parse_args();result=run(a.protocol,a.ledger,a.output,a.attempt)
    print(json.dumps({'status':result['status'],'cases':len(result['cases']),'budget':result['budget_after']['invoked_calls']}))
