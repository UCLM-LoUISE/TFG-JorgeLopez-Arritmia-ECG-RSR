"""Run the frozen, bounded C2 attribution pilot; no automatic web attribution."""
from pathlib import Path
import argparse
import copy
import datetime
import hashlib
import json
import os
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/'ml/src')]
from ml.scripts.e5c_verify_runtime import window_for_support
from rhythm.e5c_worker import CommitteeResident, read_native_support
from rhythm.e5c_attribution import integrated_gradients, compare_attributions, completeness_passes
from rhythm.e5c_budget import VerificationBudget


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(protocol_path, ledger_path, output):
    protocol_path=Path(protocol_path).absolute();ledger_path=Path(ledger_path).absolute()
    protocol=json.loads(protocol_path.read_text());budget=VerificationBudget(ledger_path,protocol_path)
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    os.environ['E5C_VERIFICATION_PROTOCOL']=str(protocol_path);os.environ['E5C_VERIFICATION_LEDGER']=str(ledger_path)
    receipt={'schema':'e5c-attribution-pilot/1','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'protocol_sha256':sha(protocol_path),'budget_before':budget.snapshot(),'cases':{},
        'scope':'C2 only, score AFIB on prepared input. Not ensemble causal explanation; zero prepared baseline is not healthy ECG.',
        'reference_usage':'Archived labels select cases and captions; no labels enter model or gradient.',
        'expert_review':'revisión experta pendiente','source_code':{}}
    for path in ['ml/scripts/e5c_attribution_pilot.py','ml/src/rhythm/e5c_attribution.py','ml/src/rhythm/e5c_worker.py']:
        dest=output/'code'/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/path).read_bytes());receipt['source_code'][path]=sha(dest)
    resident=CommitteeResident(ROOT);model=resident.models['C2_42'];torch=resident.torch
    checkpoint=next(c for c in resident.checkpoints if c['id']=='C2_42');checkpoint_sha=checkpoint['sha256']
    tensors={};originals={};windows={}
    def save():
        receipt['budget_after']=budget.snapshot()
        (output/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n')
    def operation(name,support,count,callback):
        op='e5c-attribution-'+name
        budget.reserve(op,{'record_id':support['record_id'],'start_tick':support['start_tick'],
            'end_tick':support['end_tick'],'method':name,'parent_checkpoint_sha256':checkpoint_sha},[checkpoint_sha]*count)
        start=time.perf_counter();state='FAILED'
        try:
            answer=callback(lambda:budget.invoking_member(op,checkpoint_sha));state='COMPLETED'
            return answer,{'operation_id':op,'wall_seconds_measured':time.perf_counter()-start,'forward_reservations':count}
        finally:
            budget.finish(op,state);save()
    try:
        for name in ['TN','TP','FP','FN','disagreement']:
            if name=='disagreement':
                support=next(s for s in protocol['supports']if s['record_id']=='108'and s['start_tick']==18000)
            else:support=next(s for s in protocol['supports']if s['category']==name)
            window=window_for_support(support);raw,source=read_native_support(ROOT,window);arrays,preparation=resident.prepare(raw,window)
            tensor=torch.from_numpy(arrays['own'].copy());tensors[name]=tensor;originals[name]=raw;windows[name]=(support,window)
            result,execution=operation('ig16-'+name,support,17,lambda before:integrated_gradients(model,tensor,intervals=16,before_forward=before))
            receipt['cases'][name]={'identity':{k:support[k]for k in ['record_id','start_tick','end_tick','channel','truth','used_to_fit_policy_weights']},
                'case_category_of':'operational committee, not necessarily C2 individual', 'checkpoint':checkpoint,
                'source':source,'preparation':preparation['own'],'integrated_gradients':result,
                'execution':execution,'completeness_pass':completeness_passes(result)};save()
        support,window=windows['TP'];tensor=tensors['TP']
        refinement,execution=operation('ig32-TP',support,33,lambda before:integrated_gradients(model,tensor,intervals=32,before_forward=before))
        comparison=compare_attributions(receipt['cases']['TP']['integrated_gradients']['attribution'],refinement['attribution'])
        receipt['refinement']={'result':refinement,'comparison':comparison,'execution':execution,
            'pass':completeness_passes(refinement)and comparison['cosine_similarity'] is not None and comparison['cosine_similarity']>=.90};save()
        from rhythm.own_model import OwnRhythmNet
        with torch.random.fork_rng():
            torch.manual_seed(20261110);random_model=OwnRhythmNet('C2').eval().requires_grad_(False)
        state_hash=hashlib.sha256(b''.join(key.encode()+value.detach().cpu().numpy().tobytes()for key,value in sorted(random_model.state_dict().items()))).hexdigest()
        randomized,execution=operation('randomized-ig16-TP',support,17,lambda before:integrated_gradients(random_model,tensor,intervals=16,before_forward=before))
        comparison=compare_attributions(receipt['cases']['TP']['integrated_gradients']['attribution'],randomized['attribution'])
        receipt['randomization']={'seed':20261110,'kind':'entire network random initialization; no training; counted conservatively in shared ceiling',
            'state_sha256':state_hash,'result':randomized,'comparison':comparison,'execution':execution,
            'pass':comparison['pearson_correlation'] is not None and abs(comparison['pearson_correlation'])<.5};save()
        def occlude(before):
            result=[]
            for index in [-1,0,1,2,3,4]:
                x=tensor.clone()
                if index>=0:x[:,index*720:(index+1)*720,:]=0
                before()
                with torch.inference_mode():score=float(torch.softmax(model(x),dim=1)[0,1])
                result.append({'bin':index,'score_AFIB':score,'perturbed_samples':None if index<0 else[index*720,(index+1)*720]})
            for row in result[1:]:row['delta_from_unperturbed']=row['score_AFIB']-result[0]['score_AFIB']
            return result
        perturbed,execution=operation('occlusion-TP',support,6,occlude)
        receipt['occlusion']={'baseline':'zero prepared tensor in five disjoint2s bins','results':perturbed,'execution':execution,
            'interpretation':'Sensitivity to an artificial intervention, not identification of physiological cause.'}
        controls=receipt['refinement']['pass']and receipt['randomization']['pass']
        for case in receipt['cases'].values():case['map_eligible']=bool(case['completeness_pass']and controls)
        receipt['online_integration']='not enabled: pilot only; live windows do not trigger attribution'
        receipt['status']='COMPLETED';receipt['map_eligible_count']=sum(c['map_eligible']for c in receipt['cases'].values());save()
        # A map is published only after all frozen engineering gates apply.
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import numpy as np
        for name,case in receipt['cases'].items():
            if not case['map_eligible']:continue
            support,_=windows[name];ticks=(np.arange(3600)+support['start_tick'])/360
            attribution=np.array(case['integrated_gradients']['attribution'])
            fig,axes=plt.subplots(2,1,figsize=(12,5),sharex=True,gridspec_kw={'height_ratios':[3,1]})
            axes[0].plot(ticks,originals[name],lw=.8,color='#135B70');axes[0].set_ylabel('MLII · mV')
            axes[1].fill_between(ticks,attribution,0,where=attribution>=0,color='#A3234C',label='Aporte positivo al score AFIB')
            axes[1].fill_between(ticks,attribution,0,where=attribution<0,color='#135B70',label='Aporte negativo');axes[1].set_xlabel('Tiempo original del registro (s)');axes[1].set_ylabel('IG');axes[1].legend(fontsize=8)
            fig.suptitle(f"C2 · {name} del criterio · registro {support['record_id']} · [{support['start_tick']/360:g}, {support['end_tick']/360:g}) s")
            fig.text(.04,.01,'Atribución al tensor preparado; no interpretación anatómica ni explicación clínica. Baseline: cero preparado.',fontsize=9)
            fig.tight_layout(rect=(0,.04,1,.94));fig.savefig(output/f'{name}.svg',metadata={'Date':None});fig.savefig(output/f'{name}.png',dpi=180);plt.close(fig)
    except Exception as error:
        receipt['status']='FAILED';receipt['error']=type(error).__name__+': '+str(error);save();raise
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--protocol',required=True);p.add_argument('--ledger',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();r=run(a.protocol,a.ledger,a.output)
    print(json.dumps({'status':r['status'],'map_eligible_count':r['map_eligible_count'],'invocations_shared':r['budget_after']['invoked_calls']}))
