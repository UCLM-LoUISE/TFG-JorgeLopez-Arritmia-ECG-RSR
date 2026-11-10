"""Prospective E5-B archive-only experiment. Freeze before fitting; never loads ECG models."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import subprocess
import time
from datetime import datetime, timezone
from ml.src.rhythm.e5b_data import load_cohort, digest, require, experiment_sets, repetitions, RECORDS
from ml.src.rhythm.e5b_ledger import Ledger, LIMITS, evidence_directory, write_new
from ml.src.rhythm import e5b_math as calc

CODE = ['ml/scripts/e5b_run.py','ml/scripts/e5b_audit.py','ml/src/rhythm/e5b_data.py',
        'ml/src/rhythm/e5b_ledger.py','ml/src/rhythm/e5b_math.py',
        'ml/scripts/e5a_compare_archives.py','ml/src/rhythm/e5a_archive.py']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def save_once(path, data):
    if path.exists():
        require(read(path)==data, 'existing result differs: '+str(path))
    else: write_new(path,data)


def versions():
    import sklearn, numpy, scipy, sqlite3
    return {'python':platform.python_version(),'sklearn':sklearn.__version__,
            'numpy':numpy.__version__,'scipy':scipy.__version__,'sqlite':sqlite3.sqlite_version}


def freeze(root, output):
    root=Path(root).resolve()
    require(subprocess.check_output(['git','branch','--show-current'],cwd=root,text=True).strip()
            =='feat/comite-expertos-ritmo-e5b','wrong branch')
    cohort,experts,sources=load_cohort(root)
    protocol={'schema':'e5b_protocol/1','created_utc':datetime.now(timezone.utc).isoformat(),
              'git_base':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
              'branch':'feat/comite-expertos-ritmo-e5b','strict_population':True,
              'experts':experts,'source_hashes':sources,'cohort_hash':digest(cohort),
              'code_hashes':{p:sha(root/p) for p in CODE},'versions':versions(),
              'population':{'n':1154,'classes':{'N':1019,'AFIB':135},'participants':list(RECORDS)},
              'sets':experiment_sets(),'repetitions':repetitions(),'budgets':dict(LIMITS),
              'base_inferences':0,'threads':4,'wall_seconds':1800,'memory_bytes':2*1024**3,
              'calibration':calc.CALIBRATOR_PARAMETERS,'tolerances':{'scores':1e-10,'metrics':1e-12},
              'scientific_protocol_sha256':sha(root/'docs/ml/e5b_protocolo_propuesto.md'),
              'rules':{'calibration':'adjustment subjects only, bounded logit clip 1e-6; SVM signed margin',
                       'cutoff':.5,'operator':'>','tie':'N','selection':'exact rational macro, fewer FN, FP, positive weights, descending lexicographic weights',
                       'availability':'all required experts, including zero weights; no renormalization',
                       'resume':'completed/failed never retried; interrupted reservation spent and failed',
                       'acceptance':'macro >= V3+0.01; FN/FP/AFIB-person FN <= V3; each principal fold macro>=V3 and FN/FP<=V3; complete coverage',
                       'sensitivity':'six leave-one-N-adjustment repeats; two AFIB-excluded non-estimable; eight evaluation exclusions without fitting'},
              'extensions_not_authorized':{'RF_base_calls':1162,'full_10_5_base_calls':20252}}
    directory=evidence_directory(root,output,create=True)
    write_new(directory/'cohort.json',cohort);write_new(directory/'manifest.json',protocol)
    write_new(directory/'freeze-receipt.json',{'manifest_hash':digest(protocol),'cohort_hash':digest(cohort),
                'dry_run':{'valid_repetitions':8,'non_estimable_repetitions':2,'upper_bounds':dict(LIMITS),'base_inference':0}})
    return directory


def evaluate(ids, supports, predictions, scores=None):
    truth=[supports[i]['truth'] for i in ids]
    people=sorted({supports[i]['participant'] for i in ids})
    result={'metrics':calc.metrics(truth,predictions), 'per_participant':{}}
    for p in people:
        indexes=[j for j,i in enumerate(ids) if supports[i]['participant']==p]
        result['per_participant'][p]=calc.metrics([truth[j] for j in indexes],[predictions[j] for j in indexes])
    if scores is not None:result['calibration']=calc.brier_calibration(truth,scores)
    return result


def prediction_rows(ids, transformed, spec, weights):
    """No reference annotation is accepted by the decision path."""
    if weights is None:return [None]*len(ids)
    result=[]
    for i in ids:
        means=[]
        for block in spec['block_order']:
            values=[transformed[expert][i] for expert in spec['blocks'][block]]
            means.append(math.fsum(values)/len(values) if all(v is not None for v in values) else None)
        result.append(calc.combine(means,weights))
    return result


def run_study(manifest, cohort, directory):
    """Bounded offline fits; fixtures may call this with a separate artificial manifest."""
    directory=Path(directory); ledger=Ledger(directory/'ledger.sqlite',digest(manifest),manifest['budgets'])
    supports={s['id']:s for s in cohort['supports']};ids=list(supports)
    baseline=cohort['native_predictions']['V3'];native=cohort['native_scores']
    calibrators={};evaluations=[];candidates={};started=time.monotonic()
    # Reserve elapsed wall time across abnormal exits. A session gets no fresh 30-min budget.
    time_path=directory/'run-clock.json'
    previous=read(time_path) if time_path.exists() else {'started_unix':time.time()}
    if not time_path.exists():write_new(time_path,previous)
    def guard():
        require(time.time()-previous['started_unix']<=manifest['wall_seconds'],'campaign wall budget exhausted; no new jobs')
        require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024<=manifest['memory_bytes'],'memory budget exhausted')
    def job(identifier,kind,inputs,fn,metadata):
        guard();return ledger.run(identifier,kind,inputs,fn,metadata)
    try:
        for rep in manifest['repetitions']:
            rid=rep['id'];candidates[rid]={}
            if rep['status']!='ready':continue
            fit=[i for i in ids if supports[i]['participant'] in rep['fit_participants']]
            test=[i for i in ids if supports[i]['participant'] in rep['evaluation_participants']]
            require(fit and test and not set(fit)&set(test),'overlapping or empty partition')
            require(set(supports[i]['truth'] for i in fit)=={'N','AFIB'},'missing fit class')
            transformed={};cal_ids={}
            for expert in manifest['experts']:
                cid=rid+'/'+expert;cal_ids[expert]=cid
                inputs={'scores':[native[expert][i] for i in fit],'labels':[supports[i]['truth'] for i in fit],
                        'ids':fit,'expert':expert,'kind':manifest['experts'][expert]['score_kind'],
                        'parameters':manifest['calibration']}
                fitted=job(cid,'calibrator',inputs,lambda:calc.fit_calibrator(inputs['scores'],inputs['labels'],inputs['kind']),
                           {'rep_id':rid,'expert':expert})
                # Interrupted jobs have no coefficients and must remain unavailable.
                if 'schema' not in fitted:
                    fitted=dict(fitted,schema=calc.CALIBRATOR_SCHEMA,kind=inputs['kind'],classes=['N','AFIB'],
                                parameters=manifest['calibration'],clip=1e-6 if inputs['kind']=='afib_score' else None,
                                n=len(fit),class_counts=dict(Counter(inputs['labels'])),coef=None,intercept=None,
                                n_iter=None,negative_slope=None)
                calibrators[cid]=dict(fitted,id=cid,expert=expert,fit_participants=rep['fit_participants'],fit_support_ids=fit)
                transformed[expert]=dict(zip(ids,calc.apply_calibrator(calibrators[cid],[native[expert][i] for i in ids])))
            for level,spec in manifest['sets'].items():
                leaves=[e for v in spec['blocks'].values() for e in v]
                valid=all(calibrators[cal_ids[e]]['status']=='completed' for e in leaves)
                k=len(spec['blocks']);uniform=[1/k]*k;grid=[];prop=None;selected=None
                if valid:
                    block_metrics=[]
                    for block in spec['block_order']:
                        one={'blocks':{block:spec['blocks'][block]},'block_order':[block]}
                        scores=prediction_rows(fit,transformed,one,[1.0])
                        block_metrics.append(calc.metrics([supports[i]['truth'] for i in fit],[calc.classify(v) for v in scores]))
                    pinput={'individual_metrics':block_metrics,'fit_ids':fit,'calibrator_ids':[cal_ids[e] for e in leaves]}
                    p=job(rid+'/'+level+'/proportional','proportional',pinput,
                          lambda:{'status':'completed','weights':calc.proportional_weights(block_metrics)},
                          {'rep_id':rid,'level':level})
                    prop=p.get('weights')
                    grid=calc.weight_candidates(k,prop,level)
                    for cand in grid:
                        if cand['status']!='valid':continue
                        def score_candidate():
                            vals=prediction_rows(fit,transformed,spec,cand['weights'])
                            return {'metrics':calc.metrics([supports[i]['truth'] for i in fit],[calc.classify(v) for v in vals])}
                        inp={'fit_ids':fit,'calibrator_ids':[cal_ids[e] for e in leaves],
                             'calibrator_hashes':{e:digest(calibrators[cal_ids[e]]) for e in leaves},'blocks':spec['blocks'],'weights':cand['weights']}
                        value=job(rid+'/'+level+'/candidate/'+cand['id'],'candidate',inp,score_candidate,
                                  {'rep_id':rid,'level':level,'candidate_id':cand['id']})
                        cand.update(value)
                        if value.get('status')=='not_estimable':cand['status']='failed'
                    selected=calc.select_candidate(grid)
                candidates[rid][level]=grid
                for method,weights in [('uniform',uniform if valid else None),('macro_f1',prop),('joint',selected['weights'] if selected else None)]:
                    vals=prediction_rows(test,transformed,spec,weights);pred=[calc.classify(v) for v in vals]
                    record={'id':rid+'/'+level+'/'+method,'level':level,'method':method,'rep_id':rid,
                            'fit_participants':rep['fit_participants'],'evaluation_participants':rep['evaluation_participants'],
                            'ids':test,'blocks':spec['blocks'],'block_order':spec['block_order'],'weights':weights,
                            'calibrator_ids':{e:cal_ids[e] for e in leaves},'reported_scores':vals,'decisions':pred,
                            'status':'completed' if valid and weights else 'not_estimable',
                            'selected_candidate_id':selected['id'] if method=='joint' and selected else None,
                            'sensitivity':rep['sensitivity']}
                    record.update(evaluate(test,supports,pred,vals))
                    record['complementarity']=calc.complementarity([supports[i]['truth'] for i in test],[baseline[i] for i in test],pred)
                    evaluations.append(record)
            # Controls use the same fitted sigmoids but are not additional fitting jobs.
            if not rep['sensitivity']:
                controls={e:{'blocks':{e:[e]},'block_order':[e]} for e in manifest['experts']}
                c1=[e for e in manifest['experts'] if e.startswith('C1_')]
                if c1:controls['C1_mean']={'blocks':{'C1':c1},'block_order':['C1']}
                for name,spec in controls.items():
                    vals=prediction_rows(test,transformed,spec,[1.0]);pred=[calc.classify(v) for v in vals]
                    leaves=[e for v in spec['blocks'].values() for e in v]
                    record={'id':rid+'/individual/'+name,'level':'individual:'+name,'method':'individual','rep_id':rid,
                            'fit_participants':rep['fit_participants'],'evaluation_participants':rep['evaluation_participants'],
                            'ids':test,'blocks':spec['blocks'],'block_order':spec['block_order'],'weights':[1.0],
                            'calibrator_ids':{e:cal_ids[e] for e in leaves},'reported_scores':vals,'decisions':pred,
                            'status':'completed' if all(v is not None for v in vals) else 'not_estimable','sensitivity':False}
                    record.update(evaluate(test,supports,pred,vals));record['complementarity']=calc.complementarity([supports[i]['truth'] for i in test],[baseline[i] for i in test],pred)
                    evaluations.append(record)
        jobs=ledger.export()
        output={'calibrators':calibrators,'evaluations':evaluations,'candidates':candidates,'ledger':jobs}
        for name,value in output.items():save_once(directory/(name+'.json'),value)
        return output
    finally:
        ledger.close()


def summarize(manifest,cohort,evaluations,jobs):
    supports={s['id']:s for s in cohort['supports']};ids=list(supports)
    baseline=cohort['native_predictions']['V3'];truth=[supports[i]['truth'] for i in ids]
    summary={'baseline':evaluate(ids,supports,[baseline[i] for i in ids]),'methods':[],'individuals':[]}
    principal=[e for e in evaluations if not e['sensitivity']]
    def merge(rows):
        mapping={i:p for row in rows for i,p in zip(row['ids'],row['decisions'])}
        require(len(mapping)==len(ids)==sum(len(r['ids']) for r in rows),'principal folds not disjoint/complete')
        pred=[mapping[i] for i in ids];return pred,evaluate(ids,supports,pred)
    for level in manifest['sets']:
        for method in ('uniform','macro_f1','joint'):
            rows=[e for e in principal if e['level']==level and e['method']==method]
            pred,result=merge(rows);base=summary['baseline']['metrics'];metric=result['metrics']
            folds=[{'id':r['rep_id'],'metrics':r['metrics'],'weights':r['weights'],'block_order':r['block_order']} for r in rows]
            block_criteria={}
            for row in rows:
                bm=calc.metrics([supports[i]['truth'] for i in row['ids']],[baseline[i] for i in row['ids']]);m=row['metrics']
                block_criteria[row['rep_id']]=m['macro_f1'] is not None and m['macro_f1']>=bm['macro_f1'] and m['FN']<=bm['FN'] and m['FP']<=bm['FP']
            criteria={'macro_gain_001':metric['macro_f1'] is not None and metric['macro_f1']>=base['macro_f1']+.01,
                      'FN':metric['FN']<=base['FN'],'FP':metric['FP']<=base['FP'],'full_coverage':metric['coverage']==1,
                      'AFIB_participants':all(m['FN']<=summary['baseline']['per_participant'][p]['FN'] for p,m in result['per_participant'].items() if m['reference_support']['AFIB']),
                      'principal_blocks':all(block_criteria.values())}
            result.update(id=level+'/'+method,level=level,method=method,folds=folds,criteria=criteria,eligible=all(criteria.values()),block_criteria=block_criteria,
                          complementarity=calc.complementarity(truth,[baseline[i] for i in ids],pred))
            result['leave_one_participant_out']={p:calc.metrics([truth[j] for j,i in enumerate(ids) if supports[i]['participant']!=p],
                                                              [pred[j] for j,i in enumerate(ids) if supports[i]['participant']!=p]) for p in sorted(result['per_participant'])}
            summary['methods'].append(result)
    for expert,preds in cohort['native_predictions'].items():
        summary['individuals'].append(dict(id=expert,kind='native',**evaluate(ids,supports,[preds[i] for i in ids])))
    for name in sorted({e['level'] for e in principal if e['method']=='individual'}):
        _,result=merge([e for e in principal if e['level']==name]);summary['individuals'].append(dict(id=name.split(':',1)[1],kind='calibrated',**result))
    summary['budget']={kind:sum(j['cost'] for j in jobs if j['kind']==kind) for kind in LIMITS}
    summary['budget']['base_inference']=0
    summary['cost']={'calibration_seconds':sum(j['elapsed_seconds'] or 0 for j in jobs if j['kind']=='calibrator'),
                     'weight_evaluation_seconds':sum(j['elapsed_seconds'] or 0 for j in jobs if j['kind']!='calibrator'),
                     'base_inference':'not_measured','measurement':'time.perf_counter per durable job; not ECG end-to-end latency'}
    summary['eligible']=[m['id'] for m in summary['methods'] if m['eligible']]
    summary['limitations']=['Historical reused validation, not independent test.','Only two AFIB participants: 203 (126 supports), 217 (9).',
                            'Filtered 1154-support historical intersection, not complete temporal trajectories.',
                            'Native V3 CPU and archived individual C1/C2 GPU contexts retained; no new base-model execution.',
                            'Scores are not clinically calibrated probabilities; sigmoid can invert orientation.',
                            'RF and full 10/5 extension not authorized or executed.','Signal attribution not calculated; expert review pending.']
    return summary


def execute(root,output):
    root=Path(root).resolve();directory=evidence_directory(root,output)
    manifest=read(directory/'manifest.json');cohort=read(directory/'cohort.json');seal=read(directory/'freeze-receipt.json')
    require(digest(manifest)==seal['manifest_hash'] and digest(cohort)==manifest['cohort_hash'],'frozen input modified')
    require(versions()==manifest['versions'],'dependency drift')
    for path,value in {**manifest['code_hashes'],**manifest['source_hashes']}.items():require(sha(root/path)==value,'frozen file changed: '+path)
    os.environ['OMP_NUM_THREADS']='4';os.environ['OPENBLAS_NUM_THREADS']='4'
    from threadpoolctl import threadpool_limits
    with threadpool_limits(limits=manifest['threads']):
        result=run_study(manifest,cohort,directory)
    summary=summarize(manifest,cohort,result['evaluations'],result['ledger']);save_once(directory/'summary.json',summary)
    return {'budget':summary['budget'],'eligible':summary['eligible']}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','run']);p.add_argument('--root',default='.');p.add_argument('--output',required=True)
    a=p.parse_args();print(json.dumps(str(freeze(a.root,a.output)) if a.action=='freeze' else execute(a.root,a.output),ensure_ascii=False))

if __name__=='__main__':main()
