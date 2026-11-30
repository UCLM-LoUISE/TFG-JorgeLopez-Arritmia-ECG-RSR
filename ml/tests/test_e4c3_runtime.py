"""Initialized artificial networks and generated sinusoids; no trained weights."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rhythm.e4c3_runtime import native_window,OfflinePredictor,compare_parity,NativeSource
from rhythm.own_temporal_e4c2 import prepare_window
from rhythm.own_worker_v3 import make_policy,decide_score
from rhythm.e4c1_model import ExperimentalC1LengthNet
from rhythm.e4c1_preparation import prepare_mitbih
from rhythm.e4c3_cli import run,campaign_directory
from test_e4c3_planning import record,VALIDATION,TRAIN


def job(length=10,end=7200):
    return {'job_id':f'artificial:108:{end}:{length}','record_id':'108','group_id':'mitdb_subject_108',
        'split':'validation','channel_index':0,'channel_name':'MLII','unit':'mV','ticks_per_second':360,
        'start_tick':end-length*360,'end_tick':end,'length_seconds':length,
        'reference':{'label':'AFIB'},'common_reference':'AFIB'}


def signal(task):
    return np.sin(np.arange(task['start_tick'],task['end_tick'])/30)+0.1*np.sin(np.arange(task['start_tick'],task['end_tick'])/8)


def predictor():
    torch.set_num_threads(4)
    obj=OfflinePredictor.__new__(OfflinePredictor);obj.np=np;obj.torch=torch
    obj.models=[];obj.original=[];members=[]
    for seed in(42,43,44):
        torch.manual_seed(seed);model=ExperimentalC1LengthNet()
        obj.models.append(model);obj.original.append({key:value.clone()for key,value in model.state_dict().items()})
        members.append({'configuration':'C1','seed':seed,'epoch':1,'checkpoint_sha256':str(seed)*32})
    obj.manifest={'members':members,'ensemble_sha256':'e'*64};obj.manifest_sha256='m'*64
    obj.policy=make_policy('e'*64,'p'*64)
    return obj


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.networks=predictor()

    def test_all_real_lengths_reach_tensor_and_preserve_amplitudes(self):
        for length in(5,7,10):
            task=job(length);values=signal(task);before=values.copy();calls=[]
            result=self.networks.predict(task,values,calls.append)
            self.assertEqual(result['status'],'COMPLETED',result)
            self.assertEqual(calls,[0,1,2]);self.assertEqual(result['tensor_shape'],[1,length*360,1])
            self.assertTrue(np.array_equal(before,values));self.assertTrue(result['model_state_unchanged'])
            self.assertEqual(len(result['members']),3)
            self.assertEqual(result['decision_certificate']['tau'],0.21533401574318606)

    def test_operational_numerics_exactly_match_immutable_pilot_recipe(self):
        for length in(5,7,10):
            task=job(length);values=signal(task)
            operational=prepare_window(native_window(task,values))
            historical=prepare_mitbih(values,length_seconds=length,window_end_tick=task['end_tick'],
                source_id='mitbih_original/1.0.0/108',signal_epoch_id='mitbih_original/1.0.0/108/epoch/0',
                clock_id='mitbih_original/1.0.0/108/clock/source-index')
            self.assertTrue(np.array_equal(operational.tensor,historical.tensor))
            self.assertEqual(operational.tensor_sha256,historical.tensor_sha256)

    def test_first_5_seconds_and_first_7_second_alignment(self):
        for length,end in((5,1800),(7,3600),(10,3600)):
            task=job(length,end);window=native_window(task,signal(task));prepared=prepare_window(window)
            self.assertEqual(prepared.tensor.shape,(length*360,1))
        with self.assertRaisesRegex(ValueError,'support_grid'):native_window(job(7,2520),np.ones(2520))

    def test_reference_never_enters_predictive_payload(self):
        task=job();window=native_window(task,signal(task))
        for key in('reference','annotations','expected','common_reference','group_id'):
            self.assertNotIn(key,window)
        task['reference']={'label':'N'};task['common_reference']='N'
        self.assertEqual(window,native_window(task,signal(task)))

    def test_reserved_records_cannot_reach_preparation(self):
        task=job();task['record_id']='101';calls=[]
        result=self.networks.predict(task,signal(task),calls.append)
        self.assertEqual(result['status'],'FAILED');self.assertIsNone(result['predicted_class']);self.assertEqual(calls,[])

    def test_incomplete_constant_nonfinite_supports_no_fallback(self):
        task=job()
        for values in(signal(task)[:-1],np.ones(3600),np.full(3600,np.nan)):
            calls=[];result=self.networks.predict(task,values,calls.append)
            self.assertEqual(result['status'],'FAILED');self.assertIsNone(result['predicted_class']);self.assertEqual(calls,[])

    def test_missing_member_forbids_partial_mean(self):
        obj=predictor();obj.models.pop();calls=[]
        result=obj.predict(job(),signal(job()),calls.append)
        self.assertEqual(result['status'],'FAILED');self.assertEqual(calls,[])

    def test_train_mode_or_mutated_buffer_rejected_before_forward(self):
        obj=predictor();obj.models[0].train();calls=[]
        result=obj.predict(job(),signal(job()),calls.append)
        self.assertEqual(result['status'],'FAILED');self.assertEqual(calls,[])
        obj=predictor();first=next(iter(obj.models[0].state_dict().values()))
        first.add_(1);calls=[];result=obj.predict(job(),signal(job()),calls.append)
        self.assertEqual(result['status'],'FAILED');self.assertEqual(calls,[])

    def test_member_exception_is_unavailable_not_two_network_average(self):
        obj=predictor();calls=[]
        with patch.object(obj.models[1],'forward',side_effect=RuntimeError('artificial failure')):
            result=obj.predict(job(),signal(job()),calls.append)
        self.assertEqual(result['status'],'FAILED');self.assertIsNone(result['predicted_class'])
        self.assertEqual(calls,[0,1]);self.assertEqual(result['member_forwards'],2);self.assertEqual(len(result['members']),1)

    def test_durable_callback_failure_prevents_member_call(self):
        calls=[]
        def refused(index):calls.append(index);raise RuntimeError('reservation rejected')
        result=self.networks.predict(job(),signal(job()),refused)
        self.assertEqual(result['status'],'FAILED');self.assertEqual(result['member_forwards'],0);self.assertEqual(calls,[0])

    def test_threshold_and_tie_unchanged(self):
        policy=self.networks.policy;tau=policy['tau']
        self.assertEqual(decide_score(tau,policy)['predicted_class'],'N')
        self.assertEqual(decide_score(float(np.nextafter(tau,1)),policy)['predicted_class'],'AFIB')

    def test_parity_checks_support_identity_all_members_and_scores(self):
        task=job();result=self.networks.predict(task,signal(task),lambda _:None)
        expected={key:deepcopy(result[key])for key in('tensor_sha256','predicted_class','ensemble_score','members')}
        expected['source_sha256']={'dat':'s'*64};task.update(historical_expected=expected,historical_job_id='old')
        self.assertEqual(compare_parity(task,result,{'source_sha256':expected['source_sha256']},self.networks.manifest['members'])['status'],'PASS')
        for key,value in(('tensor_sha256','wrong'),('predicted_class','AFIB'if result['predicted_class']=='N'else'N'),('ensemble_score',0.999)):
            changed=deepcopy(result);changed[key]=value
            with self.assertRaises(ValueError):compare_parity(task,changed,{'source_sha256':expected['source_sha256']},self.networks.manifest['members'])
        changed=deepcopy(result);changed['members'][1]['scores'][0]+=0.001
        with self.assertRaises(ValueError):compare_parity(task,changed,{'source_sha256':expected['source_sha256']},self.networks.manifest['members'])

    def test_cli_never_executes_without_explicit_frozen_authorization(self):
        with tempfile.TemporaryDirectory()as tmp:
            with self.assertRaisesRegex(ValueError,'explicit_frozen_execution'):run(Path(tmp),Path(tmp),execute=False)
            with self.assertRaisesRegex(ValueError,'private_directory'):campaign_directory(Path(tmp),Path(tmp)/'elsewhere')

    def test_WFDB_MLII_by_name_and_single_record_buffer(self):
        from types import SimpleNamespace
        sources=[record(rid,7200)for rid in VALIDATION+TRAIN]
        for source in sources:
            source['channel_index']=1
            source['source_files']={extension:{'path':f"ml/data/raw/mitbih_original/1.0.0/{source['record_id']}.{extension}",
                'sha256':'s'*64}for extension in('hea','dat','atr')}
        header=SimpleNamespace(sig_name=['V1','MLII'],units=['mV','mV'],fs=360,sig_len=7200)
        decoded=SimpleNamespace(p_signal=np.arange(7200,dtype=float)[:,None])
        with tempfile.TemporaryDirectory()as tmp,patch('rhythm.e4c3_runtime.file_sha256',return_value='s'*64),\
                patch('wfdb.rdheader',return_value=header)as readheader,patch('wfdb.rdrecord',return_value=decoded)as read:
            source=NativeSource(tmp,sources);task=job();task['channel_index']=1
            first=source.support(task);second=source.support({**task,'length_seconds':5,'start_tick':5400})
            self.assertEqual(first.shape,(3600,));self.assertEqual(second.shape,(1800,))
            self.assertEqual(read.call_count,1);self.assertEqual(readheader.call_count,1)
            self.assertEqual(read.call_args.kwargs['channels'],[1]);self.assertFalse(source.values.flags.writeable)
            with self.assertRaises(ValueError):source.support({**task,'record_id':'101'})
            self.assertEqual(read.call_count,1)

    def test_full_orchestration_resume_does_not_repeat_completed(self):
        class FakeSource:
            def __init__(self,*args):self.loads=[]
            def support(self,job):return [1,2]
        class FakePredictor:
            calls=[]
            def __init__(self,*args):self.load_seconds=0
            def predict(self,task,values,callback):
                self.calls.append(task['job_id'])
                for index in range(3):callback(index)
                return {'job_id':task['job_id'],'status':'COMPLETED','predicted_class':'N',
                    'members':[{}, {}, {}],'member_forwards':3}
        tasks=[{**job(),'job_id':f'fixture-{i}','sequence':i,'kind':'parity'if i<6 else'common'}for i in range(10)]
        protocol={'jobs':tasks,'records':[record()],'members':[{}, {}, {}],
                  'selected_manifest_sha256':'s'*64,'parity':{'atol':1e-7,'rtol':1e-6}}
        with tempfile.TemporaryDirectory()as tmp,patch('rhythm.e4c3_cli.verify_seal',return_value=(protocol,'p'*64)),\
            patch('rhythm.e4c3_runtime.NativeSource',FakeSource),patch('rhythm.e4c3_runtime.OfflinePredictor',FakePredictor),\
            patch('rhythm.e4c3_runtime.compare_parity',side_effect=lambda task,*a,**k:{'status':'PASS','job_id':task['job_id']}):
            first=run(Path(tmp),Path(tmp),execute=True,max_new_jobs=7)
            self.assertEqual(first['status'],'PARTIAL');self.assertEqual(first['state']['reserved_ensembles'],7)
            second=run(Path(tmp),Path(tmp),execute=True)
            self.assertEqual(second['status'],'COMPLETE');self.assertEqual(second['new_operations_this_process'],3)
            self.assertEqual(second['state']['reserved_ensembles'],10);self.assertEqual(len(FakePredictor.calls),10)
            self.assertEqual(len(set(FakePredictor.calls)),10)
            third=run(Path(tmp),Path(tmp),execute=True)
            self.assertEqual(third['new_operations_this_process'],0);self.assertEqual(len(FakePredictor.calls),10)


if __name__=='__main__':unittest.main()
