"""E4-C2 fixtures and initialized networks only; no archived ECG/trained weights."""
from copy import deepcopy
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rhythm import e4c1_preparation as pilot
from rhythm.own_temporal_e4c2 import (read_contract, resolve_policy, profile_binding, first_end,
    eligible_windows, prepare_window, validate_window, PROFILE_KEYS)
from rhythm.own_temporal_v3 import eligible_windows as old_count, prepare_window as old_prepare
from rhythm.own_preparation_e4c2 import profile_metadata
from rhythm.own_sessions_e4c2 import Sessions, validate_scope
from rhythm.own_sessions_v3 import now_ms, DIRECTORY
from rhythm.own_worker_e4c2 import OwnResidentE4C2, RUNTIME_FILES
from rhythm.own_worker_v3 import SELECTED
from rhythm.own_worker import sha
from rhythm.own_verification_budget_e4c2 import VerificationBudget
from test_own_worker_v3 import fixture_root
from test_own_worker_v2 import valid_window
from test_own_temporal_e4b import cadence_window
from test_own_decision_v2 import rehash

ROOT = Path(__file__).resolve().parents[2]
POLICIES = read_contract()['policies']


def context_window(length=7, stride=5, adc=False, end_seconds=10, origin=0):
    frequency = 1000 if adc else 360
    end = origin + end_seconds * frequency
    start = end - length * frequency
    window = valid_window(adc, start)
    policy = next(p for p in POLICIES if (p['context_seconds'], p['stride_seconds']) == (length, stride))
    window.update(temporal_policy_ref=policy['ref'], end_tick=end, decision_time=end, **profile_binding(policy['ref']))
    window['timebase']['grid_origin_tick'] = origin
    window['window_policy'].update(temporal_policy_ref=policy['ref'], duration_ticks=length * frequency,
        stride_ticks=stride * frequency, grid_origin_tick=origin,
        first_decision_tick=first_end(origin, frequency, origin, policy['ref']))
    for key in ('values', 'time_ticks', 'source_indices'):
        window['samples'][key] = window['samples'][key][:length * (200 if adc else 360)]
    window['X'] = window['samples']['values'].copy()
    rehash(window)
    return window


def context_scope(window, *, end_seconds=30):
    frequency = window['timebase']['ticks_per_second']
    origin = window['timebase']['grid_origin_tick']
    scope = {key: window[key] for key in ('source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id')}
    scope.update(source_type=window['identity']['source_type'], start_tick=window['start_tick'],
        end_tick=origin + end_seconds * frequency, ticks_per_second=frequency,
        expires_at_unix_ms=now_ms() + 60000, purpose='verification',
        temporal_policy_ref=window['temporal_policy_ref'], grid_origin_tick=origin,
        **profile_binding(window['temporal_policy_ref']))
    if scope['source_type'] == 'annotated_reference':
        scope['record_id'] = window['identity']['record_id']
    scope['max_windows'] = eligible_windows(scope['start_tick'], scope['end_tick'], frequency, origin, scope['temporal_policy_ref'])
    return scope


class ContextContractTests(unittest.TestCase):
    def test_exact_four_pairs_and_unchanged_historical_references(self):
        self.assertEqual([(p['context_seconds'], p['stride_seconds']) for p in POLICIES], [(10,10),(10,5),(7,5),(5,5)])
        self.assertEqual(read_contract()['default_ref'], POLICIES[0]['ref'])
        for value in ('arbitrary', '', None):
            with self.assertRaises(ValueError): resolve_policy(value)

    def test_first_real_supports_and_grid_budget(self):
        for policy, first, count in zip(POLICIES, (10,10,10,5), (3,5,5,6)):
            self.assertEqual(first_end(0,1000,0,policy['ref']), first * 1000)
            self.assertEqual(eligible_windows(0,30000,1000,0,policy['ref']),count)
        w=context_window()
        self.assertEqual((w['start_tick'],w['end_tick']),(1080,3600))
        validate_window(w)

    def test_historical_budget_parity_for_offsets_crops_and_nonzero_origins(self):
        for policy in POLICIES[:2]:
            for origin in (0, 123, 987654):
                for start in (origin, origin+1, origin+13330):
                    for duration in (1,4999,5000,9999,10000,23457,100000):
                        end=start+duration
                        self.assertEqual(eligible_windows(start,end,1000,origin,policy['ref']),
                            old_count(start,end,1000,origin,policy['ref']))

    def test_safe_integer_time_and_false_profiles_fail(self):
        for args in ((0,2**53,1000,0), (0,20000,True,0), (0,20000,1000,1), (-1,20000,1000,0)):
            with self.assertRaises(ValueError): eligible_windows(*args,POLICIES[2]['ref'])
        for changes in ({'context_seconds': True}, {'context_seconds': 6}, {'stride_seconds':10},
                        {'alignment_rule':'start'}, {'profile_preparation_sha256':'0'*64}, {'adapter_revision':'other'}):
            w=context_window(); w.update(changes)
            with self.assertRaises(ValueError): validate_window(w)

    def test_missing_profile_fields_reject_before_preparation(self):
        for key in PROFILE_KEYS:
            w=context_window(); del w[key]
            with self.assertRaises(ValueError): prepare_window(w)

    def test_short_first_five_second_support_is_available_without_ten_second_wait(self):
        for adc in (False, True):
            w=context_window(5, adc=adc, end_seconds=5)
            result=prepare_window(w)
            self.assertEqual(result.tensor.shape,(1800,1))
            self.assertEqual(result.metadata['start_tick'],0)
            with self.assertRaises(ValueError): pilot.support(5,w['end_tick'],w['timebase']['ticks_per_second'])

    def test_short_preparation_matches_pilot_exactly_for_common_supports(self):
        for length in (5,7):
            for adc in (False,True):
                w=context_window(length,adc=adc,end_seconds=15)
                before=deepcopy(w); result=prepare_window(w)
                if adc:
                    expected=pilot.prepare_adc(w['X'], w['samples']['time_ticks'], w['samples']['source_indices'],
                        length_seconds=length,window_end_tick=w['end_tick'],grid_origin_tick=0,
                        source_id=w['source_ref'],signal_epoch_id=w['signal_epoch_id'],clock_id=w['clock_id'],
                        data_complete_until_tick=w['end_tick'])
                else:
                    expected=pilot.prepare_mitbih(w['X'],length_seconds=length,window_end_tick=w['end_tick'])
                self.assertEqual(result.tensor.tobytes(),expected.tensor.tobytes())
                self.assertEqual(result.tensor_sha256,expected.tensor_sha256)
                self.assertEqual(w,before)
                self.assertFalse(result.tensor.flags.writeable)
                self.assertEqual(result.metadata['preparation_sha256'],profile_metadata(length)['profile_preparation_sha256'])

    def test_ten_second_preparation_is_unchanged_for_both_cadences_and_sources(self):
        for stride in (5,10):
            for adc in (False,True):
                w=context_window(10,stride,adc,end_seconds=20)
                result=prepare_window(w); expected=old_prepare(w)
                self.assertEqual(result.tensor.tobytes(),expected.tensor.tobytes())
                self.assertEqual(result.metadata,expected.metadata)

    def test_original_clock_nonzero_adc_origin_is_preserved(self):
        w=context_window(7,adc=True,origin=14723)
        result=prepare_window(w)
        self.assertEqual(result.metadata['start_tick'],17723)
        self.assertEqual(result.metadata['grid_origin_tick'],14723)

    def test_no_invented_duration_wrong_indices_labels_or_visual_data(self):
        changes=(lambda w:w.update(end_tick=w['end_tick']+1),
            lambda w:w['samples']['source_indices'].__setitem__(3,99),
            lambda w:w.update(expected='N'),lambda w:w.update(annotations=[]),
            lambda w:w.update(representation_ref='already_prepared'),lambda w:w['channel'].update(lead='V5'))
        for change in changes:
            w=context_window();change(w)
            with self.assertRaises((ValueError,PermissionError)):prepare_window(w)

    def test_adc_gaps_saturation_nonfinite_constant_and_foreign_antecedent_fail(self):
        for kind in ('gap','saturation','nan','constant','antecedent'):
            w=context_window(5,adc=True)
            if kind=='gap':w['samples']['source_indices'][9]+=1
            if kind=='saturation':w['samples']['values']=[1023]*len(w['X'])
            if kind=='nan':w['samples']['values'][9]=float('nan')
            if kind=='constant':w['samples']['values']=[500]*len(w['X'])
            if kind=='antecedent':w['samples']['time_ticks'][0]+=1
            w['X']=w['samples']['values'].copy()
            with self.assertRaises(ValueError):prepare_window(w)

    def test_adc_future_successor_amplitude_cannot_influence_tensor(self):
        w=context_window(7,adc=True);before=prepare_window(w)
        for value in (0,1023,1e10):
            changed=deepcopy(w)
            changed['samples']['values'].append(value)
            changed['samples']['time_ticks'].append(w['end_tick'])
            changed['samples']['source_indices'].append(w['samples']['source_indices'][-1]+1)
            changed['X']=changed['samples']['values'].copy()
            self.assertEqual(prepare_window(changed).tensor_sha256,before.tensor_sha256)

    def test_javascript_adc_antecedent_source_ref_and_channel_are_bound(self):
        w=context_window(7,adc=True,end_seconds=15)
        w['samples']['time_ticks']=[tick+2 for tick in w['samples']['time_ticks']]
        w['own_preparation_context']={'profile':'own_nafib_observed_context/1.0.0','antecedent':{
            'source_ref':w['source_ref'],'signal_epoch_id':w['signal_epoch_id'],
            'clock_id':w['clock_id'],'channel_ref':w['channel_ref'],'time_tick':w['start_tick']-3,
            'source_index':w['samples']['source_indices'][0]-1,'value':501}}
        result=prepare_window(w)
        self.assertTrue(result.metadata['left_context_used'])
        self.assertEqual(result.metadata['output_shape'],[2520,1])
        for key in ('source_ref','clock_id','signal_epoch_id','channel_ref'):
            changed=deepcopy(w);changed['own_preparation_context']['antecedent'][key]='foreign'
            with self.assertRaises(ValueError):prepare_window(changed)

    def test_scope_finite_budget_source_exclusions_and_profile_binding(self):
        scope=context_scope(context_window())
        validate_scope(scope)
        for changes in ({'max_windows':scope['max_windows']+1},{'context_seconds':5},
                        {'record_id':'101'},{'extra':'unexpected'}, {'expires_at_unix_ms':now_ms()-1}):
            with self.assertRaises((ValueError,PermissionError)):validate_scope({**scope,**changes})


class ContextWorkerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='e4c2-artificial-');self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.manifest,self.manifest_hash=fixture_root(self.root)
        self.implementation={}
        for relative in RUNTIME_FILES:
            target=self.root/relative;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((ROOT/relative).read_bytes());self.implementation[relative]=sha(target.read_bytes())

    def resident(self):
        return OwnResidentE4C2(self.root,SELECTED,self.manifest_hash,runtime_implementation=self.implementation)

    def start(self,resident,w):
        sid=uuid.uuid4().hex;resident.start_session(sid,context_scope(w));return sid

    def predict(self,resident,w,sid=None):
        return resident.predict(w,sid or self.start(resident,w),uuid.uuid4().hex)

    def test_preload_and_session_start_have_zero_forwards_and_immutable_weights(self):
        from rhythm.own_model import OwnRhythmNet
        from rhythm.e4c1_model import ExperimentalC1LengthNet
        before=(self.root/SELECTED).read_bytes()
        with patch.object(OwnRhythmNet,'forward',side_effect=AssertionError('no warmup')),patch.object(ExperimentalC1LengthNet,'forward',side_effect=AssertionError('no warmup')):
            r=self.resident();sid=self.start(r,context_window())
        self.assertEqual(r.sessions.state(sid)['member_forwards'],0)
        self.assertEqual((self.root/SELECTED).read_bytes(),before)
        self.assertEqual(r.policy['tau'],0.21533401574318606)

    def test_all_four_profiles_reach_actual_tensor_and_three_unchanged_members(self):
        r=self.resident()
        for length,stride in ((10,10),(10,5),(7,5),(5,5)):
            for adc in (False,True):
                w=context_window(length,stride,adc)
                result=self.predict(r,w)
                self.assertEqual(result['status'],'COMPLETED',result)
                self.assertEqual(result['tensor_shape'],[1,length*360,1])
                self.assertEqual(result['member_forwards'],3)
                self.assertEqual(result['context_seconds'],length)
                self.assertEqual(result['preparation_ref'],profile_metadata(length)['profile_preparation_ref'])
                self.assertTrue(result['model_state_unchanged'])
                self.assertEqual(result['session']['scope']['stride_seconds'],stride)

    def test_profile_change_in_same_session_rejected_before_forward(self):
        r=self.resident();w=context_window(7);sid=self.start(r,w)
        result=self.predict(r,context_window(5),sid)
        self.assertEqual(result['member_forwards'],0)
        self.assertEqual(result['status'],'UNAVAILABLE')

    def test_same_support_duplicate_does_not_run_again(self):
        r=self.resident();w=context_window();sid=self.start(r,w)
        self.assertEqual(self.predict(r,w,sid)['status'],'COMPLETED')
        w['window_id']='different-display-id'
        result=self.predict(r,w,sid)
        self.assertEqual(result['member_forwards'],0)
        self.assertIn('duplicate',result['reason'])

    def test_member_failure_preserves_reservations_never_emits_n(self):
        r=self.resident();w=context_window();sid=self.start(r,w)
        with patch.object(r.models[1],'forward',side_effect=ValueError('artificial_failure')):
            result=self.predict(r,w,sid)
        self.assertEqual(result['member_forwards'],2)
        self.assertEqual(result['session']['member_forwards'],2)
        self.assertNotIn('predicted_class',result)

    def test_stop_between_members_cancels_without_publishing_class(self):
        r=self.resident();w=context_window();sid=self.start(r,w);forward=r.models[0].forward
        def stopped(tensor):
            out=forward(tensor);(self.root/DIRECTORY/sid/'STOP').write_text('fixture stop');return out
        with patch.object(r.models[0],'forward',side_effect=stopped):result=self.predict(r,w,sid)
        self.assertEqual(result['member_forwards'],1)
        self.assertNotIn('predicted_class',result)

    def test_restart_cannot_resume_old_runtime_session_or_reset_counts(self):
        r=self.resident();w=context_window();sid=self.start(r,w)
        self.assertEqual(self.predict(r,w,sid)['status'],'COMPLETED')
        other=self.resident();result=self.predict(other,w,sid)
        self.assertEqual(result['member_forwards'],0)
        self.assertEqual(other.sessions.state(sid)['member_forwards'],3)

    def test_stopped_short_result_retains_actual_profile_identity(self):
        r=self.resident();w=context_window();sid=self.start(r,w);r.stop_session(sid)
        result=self.predict(r,w,sid)
        self.assertEqual(result['status'],'UNAVAILABLE')
        self.assertEqual(result['member_forwards'],0)
        for key,value in profile_binding(w['temporal_policy_ref']).items():
            self.assertEqual(result[key],value)
        self.assertEqual(result['preparation_ref'],w['profile_preparation_ref'])

    def test_runtime_tampering_fails_before_trained_or_artificial_forward(self):
        r=self.resident();w=context_window();sid=self.start(r,w)
        (self.root/'ml/src/rhythm/own_temporal_e4c2.py').write_text('tampered')
        result=self.predict(r,w,sid)
        self.assertEqual(result['member_forwards'],0)
        self.assertEqual(result['status'],'UNAVAILABLE')

    def test_guard_missing_manifest_member_cannot_renormalize_two_networks(self):
        r=self.resident();w=context_window();r.models.pop()
        result=self.predict(r,w)
        self.assertEqual(result['status'],'UNAVAILABLE')
        self.assertEqual(result['member_forwards'],0)
        self.assertNotIn('predicted_class',result)

    def test_new_sessions_require_complete_confirmed_profile_even_at_ten_seconds(self):
        r=self.resident();scope=context_scope(context_window(10,10))
        for key in PROFILE_KEYS:
            wrong=dict(scope);del wrong[key]
            with self.assertRaises(ValueError):r.start_session(uuid.uuid4().hex,wrong)

    def test_artificial_ten_second_logits_match_historical_model_exactly(self):
        from rhythm.own_model import OwnRhythmNet
        r=self.resident();w=context_window(10,10);result=self.predict(r,w)
        tensor=torch.tensor(prepare_window(w).tensor.copy()[None])
        for model,member in zip(r.models,result['members']):
            old=OwnRhythmNet('C1');old.load_state_dict(model.state_dict(),strict=True)
            old.eval().requires_grad_(False)
            with torch.inference_mode():logits=old(tensor)
            self.assertEqual(logits[0].tolist(),member['logits'])

    def test_optional_technical_budget_counts_worker_members_and_failures(self):
        path=self.root/'verification.sqlite3'
        with patch.dict(os.environ,{'E4C2_VERIFICATION_LEDGER':str(path),'E4C2_VERIFICATION_PROTOCOL_SHA256':'a'*64}):
            r=self.resident();w=context_window()
            with patch.object(r.models[1],'forward',side_effect=ValueError('artificial_failure')):
                result=self.predict(r,w)
        self.assertEqual(result['member_forwards'],2)
        with sqlite3.connect(path) as db:
            self.assertEqual(db.execute('SELECT reserved_members,invoked_members,status FROM attempts').fetchall(),[(3,2,'FAILED')])


class VerificationBudgetTests(unittest.TestCase):
    def test_cap_is_persistent_shared_and_never_refunded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'verification.sqlite3';b=VerificationBudget(path,'a'*64)
            for index in range(200):
                operation=f'fixture-{index}';b.reserve(operation,{'artificial':True})
                b.invoking_member(operation);b.finish(operation,'FAILED')
            reopened=VerificationBudget(path,'a'*64)
            with self.assertRaises(ValueError):reopened.reserve('over-budget',{})
            with sqlite3.connect(path) as db:
                self.assertEqual(db.execute('SELECT COUNT(*),SUM(reserved_members),SUM(invoked_members) FROM attempts').fetchone(),(200,600,200))
            with self.assertRaises(ValueError):VerificationBudget(path,'b'*64)

    def test_duplicate_and_fourth_member_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=VerificationBudget(Path(tmp)/'budget.sqlite3','a'*64);b.reserve('once',{})
            with self.assertRaises(ValueError):b.reserve('once',{})
            for _ in range(3):b.invoking_member('once')
            with self.assertRaises(ValueError):b.invoking_member('once')
            b.finish('once','COMPLETED')
            with self.assertRaises(ValueError):b.finish('once','FAILED')


if __name__=='__main__':unittest.main()
