"""#127 B0: corrupciones semánticas fabricadas, sin lector/modelo/predictor."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/rhythm'))
import classical_g2_integral_validation as validator
from classical_g2_data import make_classical_cost_template
from cost_protocol import make_cost_policy, measurement, validate_cost_record
from evaluation_guards import digest_json


def fixture(family='svm'):
    rows=[{'window_id':f'fabricated-{i:03d}','group_id':f'fabricated-group-{i%2}',
           'split':'validation'} for i in range(100)]
    policy=make_cost_policy(rows,'a'*64)
    historical={'pair_selection':policy['sampling_algorithm'],'batch_size':1,'warmups':10,
                'pair_ids':policy['selected_window_ids'],'pair_ids_sha256':policy['selected_window_ids_sha256'],
                'measurement_pairs':100}
    policy=make_cost_policy(rows,'a'*64,historical_policy=historical)
    metadata={'contract':{'cost_policy':policy,'evaluation_identity':{'preparation_ref':'fixture-preparation'}},
              'indices':{'validation':rows},'manifest':{'g2_ref':'fixture-G2'}}
    policy,record=make_classical_cost_template(metadata,family)
    method={'schema':'issue127_integral_cost_method/1.0.0','status':'DRAFT_NOT_EXECUTED',
            'family':family,'policy_sha256':policy['policy_sha256'],'window_ids':policy['selected_window_ids'],
            'warmup_ids':policy['warmup_window_ids'],'batch_size':1,'input_length':3600,
            'preparation_ref':'fixture-preparation','g2_ref':'fixture-G2',
            'g2_equivalence':{'rtol':0.,'atol':0.,'precheck_windows':100,
                              'policy':'reject before predictor; never overwrite official G2'}}
    method['method_hash']=digest_json(method)
    record['environment'].update(hardware_id='fabricated-host',cpu_model='fabricated CPU',logical_cpus=4,
        ram_bytes=16*1024**3,gpu_count=0,cuda_available=False,python_version='fixture-1.0',
        libraries={'fixture':'1.0'},determinism={'fixture':True})
    inventory=[{'path':'fixture/model.joblib','sha256':'b'*64,'format':'joblib','role':'model',
                'size_bytes':measurement(200,unit='bytes',source='explicit_integral_deployment_inventory')},
               {'path':'fixture/recipe.json','sha256':'c'*64,'format':'JSON','role':'recipe',
                'size_bytes':measurement(50,unit='bytes',source='explicit_integral_deployment_inventory')}]
    def observation(identifier,phase,i):
        return {'window_id':identifier,'phase':phase,'prediction_status':'PREDICTION_AVAILABLE',
                'reason':None,'elapsed_seconds':1.+i*.001,
                'timings':dict(zip(validator.STAGES,(.1,.2,.3))),
                'prediction':0,'score':-1. if family=='svm' else .25}
    warmups=[observation(identifier,'warmup',i) for i,identifier in enumerate(policy['warmup_window_ids'])]
    observations=[observation(identifier,'measurement',i) for i,identifier in enumerate(policy['selected_window_ids'])]
    samples=[row['elapsed_seconds'] for row in observations]
    record['status']='MEASURED'
    record['latency_batch1'].update(status='MEASURED',samples_seconds=samples,
        warmups_completed=measurement(10,unit='count',source='integral_completed_warmups'),
        median_seconds=measurement(float(np.median(samples)),unit='seconds',source='integral_100_latencies'),
        p95_seconds=measurement(float(np.percentile(samples,95,method='linear')),unit='seconds',source='integral_100_latencies'))
    for key in validator.STAGES:
        record['timings'][key]=measurement(float(sum(row['timings'][key] for row in observations)),
                                          unit='seconds',source='integral_observation_stages')
    record['timings']['full_inference_wall_seconds']=measurement(float(sum(samples)),unit='seconds',source='independent_integral_clock')
    record['timings']['fit_wall_seconds']=measurement(.25,unit='seconds',source='previously_observed_same_fit')
    record['resources']['process_peak_RSS_bytes']=measurement(1000,unit='bytes',source='Linux getrusage process peak; separate from supervisor sampled RSS')
    for key,size in (('model_only_size_bytes',200),('deployment_artifacts_size_bytes',250)):
        record['resources'][key]=measurement(size,unit='bytes',source='unique_integral_deployment_inventory')
    record['artifacts']=deepcopy(inventory);record['artifact_manifest_status']='MEASURED'
    record['prediction_outcomes']['status']='RECORDED'
    record['prediction_outcomes']['rows']=[{key:row[key] for key in ('window_id','prediction_status','reason')} for row in observations]
    record['prediction_outcomes']['counts'].update(PREDICTION_AVAILABLE=100,NOT_MEASURED=0)
    validate_cost_record(record,policy)
    value={'schema':'issue127_integral_cost_observations/1.0.0','method':deepcopy(method),'record':record,
           'data_access_seconds':measurement(.75,unit='seconds',source='hash_decode_resident_validation_amplitudes'),
           'g2_equivalence':'EXACT_MATCH_100_PREFROZEN_IDS','warmups':warmups,'measurements':observations,
           'deployment_scope':validator.DEPLOYMENT_SCOPE,'model_provenance':validator.MODEL_PROVENANCE}
    return value,metadata,method,inventory


class IntegralValidationTests(unittest.TestCase):
    _DEFAULT=object()

    def setUp(self):
        self.value,self.metadata,self.method,self.inventory=fixture()

    def validate(self,value=_DEFAULT,**kwargs):
        return validator.validate_integral_costs(self.value if value is self._DEFAULT else value,self.metadata,'svm',
            method=self.method,inventory=self.inventory,**kwargs)

    def test_both_families_validate_complete_without_io_or_mutation(self):
        for family in ('svm','lightgbm'):
            value,metadata,method,inventory=fixture(family);before=digest_json([value,metadata,method,inventory])
            with patch('builtins.open',side_effect=AssertionError('E/S prohibida')):
                result=validator.validate_integral_costs(value,metadata,family,method=method,inventory=inventory,require_complete=True)
            self.assertTrue(result['complete'])
            self.assertEqual(result['measurements'],100);self.assertEqual(result['warmups'],10)
            self.assertEqual(before,digest_json([value,metadata,method,inventory]))

    def test_truncated_or_extended_top_level_rejected(self):
        for key in self.value:
            value=deepcopy(self.value);value.pop(key)
            with self.subTest(missing=key),self.assertRaises(ValueError):self.validate(value)
        value=deepcopy(self.value);value['unknown']='MEASURED'
        with self.assertRaises(ValueError):self.validate(value)
        for value in (None,[],42,'JSON truncated'):
            with self.subTest(root=value),self.assertRaises(ValueError):self.validate(value)

    def test_rehashed_wrong_method_family_ids_or_recipe_rejected(self):
        for key,new in (('family','lightgbm'),('input_length',1800),('batch_size',True),
                        ('preparation_ref','wrong'),('g2_ref','wrong'),('status','MEASURED')):
            value=deepcopy(self.value);value['method'][key]=new
            value['method']['method_hash']=digest_json({k:v for k,v in value['method'].items() if k!='method_hash'})
            with self.subTest(key=key),self.assertRaises(ValueError):self.validate(value)
        value=deepcopy(self.value);value['method']['window_ids'].reverse()
        with self.assertRaises(ValueError):self.validate(value)

    def test_warmup_count_order_and_no_calls_after_failure(self):
        for mutate in (lambda v:v['warmups'].pop(),lambda v:v['warmups'].reverse(),
                       lambda v:v['warmups'].append(deepcopy(v['warmups'][0])),
                       lambda v:v['warmups'][0].update(prediction_status='NOT_MEASURED')):
            value=deepcopy(self.value);mutate(value)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):self.validate(value)

    def test_measurement_population_preserves_exact_100_ids_and_order(self):
        for mutate in (lambda v:v['measurements'].pop(),lambda v:v['measurements'].reverse(),
                       lambda v:v['measurements'][0].update(window_id='ghost'),
                       lambda v:v['record']['latency_batch1']['window_ids'].reverse()):
            value=deepcopy(self.value);mutate(value)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):self.validate(value)

    def test_negative_nonfinite_bool_and_impossible_stages_rejected(self):
        for bad in (-1.,float('nan'),float('inf'),True,10**10000):
            value=deepcopy(self.value);value['measurements'][0]['elapsed_seconds']=bad
            with self.subTest(bad_type=type(bad).__name__),self.assertRaises(ValueError):self.validate(value)
        value=deepcopy(self.value);value['measurements'][0]['timings']['model_wall_seconds']=100.
        with self.assertRaisesRegex(ValueError,'fases exceden'):self.validate(value)

    def test_score_class_semantics_and_unavailable_forgery_rejected(self):
        for mutate in (lambda v:v['measurements'][0].update(prediction=1),
                       lambda v:v['measurements'][0].update(score=True),
                       lambda v:v['measurements'][0].update(prediction_status='UNAVAILABLE'),
                       lambda v:v['measurements'][0].update(reason='hidden failure')):
            value=deepcopy(self.value);mutate(value)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):self.validate(value)
        value,metadata,method,inventory=fixture('lightgbm');value['measurements'][0]['score']=1.2
        with self.assertRaises(ValueError):validator.validate_integral_costs(value,metadata,'lightgbm',method=method,inventory=inventory)

    def test_summary_phase_units_source_or_outcomes_tampering_rejected(self):
        mutations=[lambda v:v['record']['latency_batch1']['median_seconds'].update(value=42.),
                   lambda v:v['record']['latency_batch1']['p95_seconds'].update(value=42.),
                   lambda v:v['record']['timings']['full_inference_wall_seconds'].update(value=42.),
                   lambda v:v['record']['timings']['g2_extraction_wall_seconds'].update(value=42.),
                   lambda v:v['record']['timings']['model_wall_seconds'].update(source='fabricated aggregate'),
                   lambda v:v['record']['resources']['model_only_size_bytes'].update(unit='seconds'),
                   lambda v:v['data_access_seconds'].update(unit='milliseconds'),
                   lambda v:v['record']['prediction_outcomes']['counts'].update(PREDICTION_AVAILABLE=99)]
        for mutate in mutations:
            value=deepcopy(self.value);mutate(value)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):self.validate(value)

    def test_inventory_hash_size_and_membership_require_external_authority(self):
        for mutate in (lambda v:v['record']['artifacts'].pop(),
                       lambda v:v['record']['artifacts'][0].update(sha256='f'*64),
                       lambda v:v['record']['artifacts'][0]['size_bytes'].update(value=199),
                       lambda v:v['record']['artifacts'].append(deepcopy(v['record']['artifacts'][0]))):
            value=deepcopy(self.value);mutate(value)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):self.validate(value)

    def test_same_worker_fit_size_and_rss_match_secondary_evidence(self):
        secondary={'record':deepcopy(self.value['record'])}
        self.assertTrue(self.validate(model_only_costs=secondary,require_complete=True)['complete'])
        for mutate in (lambda v:v['record']['timings']['fit_wall_seconds'].update(value=.5),
                       lambda v:v['record']['resources']['model_only_size_bytes'].update(value=201),
                       lambda v:v['record']['resources']['process_peak_RSS_bytes'].update(value=1001)):
            value=deepcopy(secondary);mutate(value)
            with self.subTest(mutate=mutate),self.assertRaises(ValueError):self.validate(model_only_costs=value)

    def test_failure_partial_is_valid_but_never_completed_or_retried(self):
        value=deepcopy(self.value)
        fail={'window_id':value['measurements'][1]['window_id'],'phase':'measurement',
              'prediction_status':'FAILURE','reason':'fixture failure','elapsed_seconds':.4,'timings':None}
        value['measurements'][1]=fail
        for i in range(2,100):
            value['measurements'][i]={'window_id':value['measurements'][i]['window_id'],'phase':'measurement',
                'prediction_status':'NOT_MEASURED','reason':None,'elapsed_seconds':None,'timings':None}
        _,record=make_classical_cost_template(self.metadata,'svm')
        record['status']='PARTIALLY_MEASURED';record['environment']=deepcopy(self.value['record']['environment'])
        record['timings']['fit_wall_seconds']=deepcopy(self.value['record']['timings']['fit_wall_seconds'])
        record['resources']=deepcopy(self.value['record']['resources'])
        record['artifacts']=deepcopy(self.inventory);record['artifact_manifest_status']='MEASURED'
        outcomes=record['prediction_outcomes'];outcomes['rows']=[{k:r[k] for k in ('window_id','prediction_status','reason')} for r in value['measurements']]
        outcomes['status']='PARTIALLY_RECORDED';outcomes['counts'].update(PREDICTION_AVAILABLE=1,FAILURE=1,NOT_MEASURED=98)
        value['record']=record
        self.assertFalse(self.validate(value)['complete'])
        with self.assertRaisesRegex(ValueError,'COMPLETED'):self.validate(value,require_complete=True)
        value['measurements'][2]=deepcopy(self.value['measurements'][2])
        with self.assertRaisesRegex(ValueError,'posterior'):self.validate(value)

    def test_measured_zero_is_not_missing_and_no_false_global_partial(self):
        value=deepcopy(self.value)
        for row in value['warmups']+value['measurements']:
            row['elapsed_seconds']=0.;row['timings']={key:0. for key in validator.STAGES}
        for key in (*validator.STAGES,'full_inference_wall_seconds'):
            value['record']['timings'][key]['value']=0.
        latency=value['record']['latency_batch1'];latency['samples_seconds']=[0.]*100
        latency['median_seconds']['value']=latency['p95_seconds']['value']=0.
        self.assertTrue(self.validate(value,require_complete=True)['complete'])
        value['record']['status']='PARTIALLY_MEASURED'
        with self.assertRaises(ValueError):self.validate(value)


if __name__=='__main__':
    unittest.main()
