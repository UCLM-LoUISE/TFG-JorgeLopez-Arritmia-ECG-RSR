"""E4-C3 offline predictor using the unchanged operational E4-C2 numerical route.

No web sessions or historical journals are instantiated. Importing this module
does not load a checkpoint. The campaign CLI owns freeze validation and ledger
reservations; every trained member call requires its durable callback first.
"""
import io
import math
from pathlib import Path
import time

from .e4c3_planning import canonical, file_sha256, require, validate_records


def native_window(job, values):
    """Only amplitudes enter the network; reference metadata never enters this projection."""
    from .own_temporal_e4c2 import read_contract, profile_binding, first_end
    length=job['length_seconds'];start,end=job['start_tick'],job['end_tick']
    require(length in (5,7,10) and end-start==length*360 and start>=0 and end%1800==0,'e4c3_support_grid')
    require(job['channel_name']=='MLII'and job['unit']=='mV'and job['ticks_per_second']==360,'e4c3_native_profile')
    source=f"mitbih_original/1.0.0/{job['record_id']}";epoch=source+'/epoch/0';clock=source+'/clock/source-index'
    policy=next(row for row in read_contract()['policies']if(row['context_seconds'],row['stride_seconds'])==(length,5))
    quality='e4c3_native_finite_contiguous/1.0.0'
    content={'window_policy_id':'e4c3_native_support','revision':'1.0.0','temporal_policy_ref':policy['ref'],
        'clock_id':clock,'signal_epoch_id':epoch,'ticks_per_second':360,'duration_ticks':length*360,
        'stride_ticks':1800,'grid_origin_tick':0,'first_decision_tick':first_end(0,360,0,policy['ref']),
        'purpose':'development_duration_comparison','quality_policy_ref':quality,
        'context_before_ticks':0,'context_after_ticks':0,'warmup_ticks':0,
        'context_policy':'raw_collection_without_external_context_or_stateful_preparation'}
    import hashlib
    digest=hashlib.sha256(canonical(content).encode()).hexdigest()
    ref=f"{content['window_policy_id']}/{content['revision']}/sha256:{digest}"
    amplitudes=values.tolist()if hasattr(values,'tolist')else list(values)
    return {'execution_id':'e4c3-offline','window_id':job['job_id'],'source_ref':source,
        'identity':{'source_type':'annotated_reference','source_id':source,'record_id':job['record_id']},
        'split':job['split'],'signal_epoch_id':epoch,'clock_id':clock,'channel_ref':'MLII',
        'channel':{'channel_id':'MLII','name':'MLII','lead':'MLII','unit':'mV'},
        'start_tick':start,'end_tick':end,'decision_time':end,
        'timebase':{'clock_id':clock,'grid_origin_tick':0,'ticks_per_second':360,'uniform_period_ticks':1,
            'timestamp_origin':'uniform_source_reconstructed'},
        'window_policy':{**content,'sha256':digest,'ref':ref},'window_policy_ref':ref,
        'temporal_policy_ref':policy['ref'],**profile_binding(policy['ref']),
        'availability':'ready','technical_quality':{'status':'pass','policy_ref':quality},'continuity_events':[],
        'preparation_ref':None,'representation_ref':None,
        'samples':{'values':amplitudes,'time_ticks':list(range(start,end)),'source_indices':list(range(start,end))},
        'X':amplitudes.copy()}


class NativeSource:
    """One verified complete record buffer, causal independent window preparation."""
    def __init__(self, root, records):
        self.root=Path(root).resolve()
        self.records={row['record_id']:row for row in validate_records(records)}
        self.current=None;self.values=None;self.loads=[]

    def support(self, job):
        import numpy as np
        import wfdb
        rid=job['record_id'];require(rid in self.records,'e4c3_source_unauthorized')
        record=self.records[rid]
        require(all(job[k]==record[k]for k in('record_id','group_id','split','channel_index','channel_name','unit','ticks_per_second')),
                'e4c3_job_source_identity')
        if self.current!=rid:
            started=time.perf_counter()
            for extension,item in record['source_files'].items():
                expected=f'ml/data/raw/mitbih_original/1.0.0/{rid}.{extension}'
                require(extension in('hea','dat','atr')and item['path']==expected,'e4c3_source_path')
                require(file_sha256(self.root/item['path'])==item['sha256'],'e4c3_source_changed')
            base=(self.root/record['source_files']['hea']['path']).with_suffix('')
            header=wfdb.rdheader(str(base))
            require(header.sig_name.count('MLII')==1,'e4c3_MLII_not_unique')
            channel=header.sig_name.index('MLII')
            require(channel==record['channel_index']and header.fs==360 and header.sig_len==record['end_tick']
                    and header.units[channel]=='mV','e4c3_header_changed')
            signal=wfdb.rdrecord(str(base),channels=[channel],physical=True,return_res=64)
            require(signal.p_signal.shape==(record['end_tick'],1),'e4c3_native_signal_shape')
            self.values=np.ascontiguousarray(signal.p_signal[:,0],dtype=np.float64)
            self.values.setflags(write=False);self.current=rid
            self.loads.append({'record_id':rid,'read_seconds':time.perf_counter()-started,'samples':len(self.values)})
        start,end=job['start_tick'],job['end_tick']
        require(type(start)is int and type(end)is int and 0<=start<end<=record['end_tick'],'e4c3_source_bounds')
        return self.values[start:end]


class OfflinePredictor:
    def __init__(self, root, manifest_sha256):
        from .own_worker_v3 import SELECTED, validate_manifest
        from .e4c1_model import ExperimentalC1LengthNet
        import numpy as np
        import torch
        started=time.perf_counter()
        self.np,self.torch=np,torch
        self.manifest,self.policy,blobs=validate_manifest(root,SELECTED,manifest_sha256)
        torch.set_num_threads(4)
        if torch.get_num_interop_threads()!=1:torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        self.models=[];self.original=[]
        origin=self.manifest['checkpoint_origin']
        for member,blob in zip(self.manifest['members'],blobs):
            checkpoint=torch.load(io.BytesIO(blob),map_location='cpu',weights_only=True)
            require(checkpoint.get('schema')=='own_nafib_checkpoint/1.0.0'and
                all(checkpoint.get(k)==origin[k]for k in('campaign_id','config_sha256','implementation'))and
                all(checkpoint.get(k)==member[k]for k in('configuration','seed','epoch'))and
                checkpoint.get('preparation_sha256')==self.manifest['preparation']['sha256'],'e4c3_checkpoint_metadata')
            state=checkpoint.get('state_dict')
            require(isinstance(state,dict)and all(isinstance(v,torch.Tensor)and torch.isfinite(v).all()and
                (not v.is_floating_point()or v.dtype==torch.float32)for v in state.values()),'e4c3_checkpoint_state')
            model=ExperimentalC1LengthNet();model.load_state_dict(state,strict=True);model.eval().requires_grad_(False)
            self.models.append(model);self.original.append({k:v.clone()for k,v in model.state_dict().items()})
        self.load_seconds=time.perf_counter()-started
        self.manifest_sha256=manifest_sha256

    def predict(self, job, values, before_member):
        from .own_temporal_e4c2 import prepare_window
        from .own_worker_v3 import decide_members
        started=time.perf_counter();members=[];durations=[];prepared=None
        result={'job_id':job['job_id'],'status':'FAILED','predicted_class':None,'member_forwards':0,
                'members':members,'manifest_sha256':self.manifest_sha256,
                'ensemble_sha256':self.manifest['ensemble_sha256'],'decision_policy_sha256':self.policy['sha256']}
        try:
            require(len(self.models)==len(self.original)==len(self.manifest['members'])==3,'e4c3_missing_member')
            begin=time.perf_counter();window=native_window(job,values);prepared=prepare_window(window)
            result['preparation_seconds']=time.perf_counter()-begin
            array=self.np.array(prepared.tensor,dtype=self.np.float32,copy=True)
            require(array.shape==(job['length_seconds']*360,1)and self.np.isfinite(array).all(),'e4c3_prepared_shape')
            tensor=self.torch.from_numpy(array[None]);before=tensor.clone()
            result.update(tensor_sha256=prepared.tensor_sha256,tensor_shape=list(tensor.shape),preparation=prepared.metadata)
            for index,(model,member,original)in enumerate(zip(self.models,self.manifest['members'],self.original)):
                require(not any(module.training for module in model.modules())and
                        not any(parameter.requires_grad for parameter in model.parameters()),'e4c3_model_mode')
                require(all(self.torch.equal(original[key],value)for key,value in model.state_dict().items()),'e4c3_model_state_changed')
                before_member(index);result['member_forwards']+=1
                begin=time.perf_counter()
                with self.torch.inference_mode():
                    logits=model(tensor);scores=self.torch.softmax(logits,dim=1)
                elapsed=time.perf_counter()-begin
                require(logits.shape==(1,2)and scores.shape==(1,2)and
                        self.torch.isfinite(logits).all()and self.torch.isfinite(scores).all(),'e4c3_member_output')
                require(self.torch.equal(tensor,before)and all(self.torch.equal(original[key],value)
                        for key,value in model.state_dict().items()),'e4c3_model_or_tensor_changed')
                members.append({**member,'logits':logits[0].tolist(),'scores':scores[0].tolist(),
                                'forward_seconds':elapsed,'tensor_sha256':prepared.tensor_sha256})
                durations.append(elapsed)
            result.update(decide_members(members,self.policy));result['status']='COMPLETED'
            result['model_state_unchanged']=True
        except Exception as error:
            result.update(status='FAILED',predicted_class=None,reason=getattr(error,'code',None)or str(error),
                          error_type=type(error).__name__)
        result.update(inference_seconds=math.fsum(durations),member_inference_seconds=durations,
            total_seconds=time.perf_counter()-started,device='cpu',precision='float32',batch=1,threads=4,
            timing_note='preparation and summed member forward+softmax exclude ledger commits; total includes three durable before-member hooks and controls, but excludes source decoding, ensemble reservation/finalization, transport and signal wait')
        return result


def compare_parity(job,result,record,members,*,atol=1e-7,rtol=1e-6):
    expected=job['historical_expected']
    require(expected['source_sha256']==record['source_sha256'],'e4c3_parity_source_changed')
    require(result['status']=='COMPLETED'and result['tensor_sha256']==expected['tensor_sha256']and
            result['predicted_class']==expected['predicted_class'],'e4c3_parity_tensor_or_class')
    require(len(expected['members'])==len(result['members'])==len(members)==3,'e4c3_parity_members')
    for old,new,authority in zip(expected['members'],result['members'],members):
        require(all(old[k]==new[k]==authority[k]for k in('configuration','seed','epoch','checkpoint_sha256')),
                'e4c3_parity_checkpoint_identity')
        for field in ('logits','scores'):
            require(len(old[field])==len(new[field])==2 and all(math.isclose(a,b,abs_tol=atol,rel_tol=rtol)
                    for a,b in zip(old[field],new[field])),'e4c3_parity_numeric_discrepancy')
    require(math.isclose(expected['ensemble_score'],result['ensemble_score'],abs_tol=atol,rel_tol=rtol),'e4c3_parity_score')
    return {'job_id':job['job_id'],'historical_job_id':job['historical_job_id'],'status':'PASS',
            'tensor_exact':True,'class_exact':True,'atol':atol,'rtol':rtol}
