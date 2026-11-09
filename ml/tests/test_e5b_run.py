"""Artificial integration; no model checkpoint or archived patient data."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ml.scripts.e5b_run import run_study, summarize, prediction_rows, save_once
from ml.src.rhythm.e5b_data import experiment_sets,repetitions,RECORDS,TAU
from ml.src.rhythm.e5b_ledger import LIMITS
from ml.src.rhythm.e5b_math import CALIBRATOR_PARAMETERS


def fixture():
    keys=['V3']+[f'{f}_{s}' for f in ('C1','C2','FCN') for s in (42,43,44)]+['TCN','TST','SVM','LGBM']
    supports=[{'id':p+'_'+str(j),'record_id':p,'participant':p,'participant_id':'person'+p,
               'truth':'AFIB' if p in ('203','217') else 'N'} for p in RECORDS for j in range(3)]
    native={e:{s['id']:(1.8 if s['truth']=='AFIB' else -1.8) if e=='SVM' else (.8 if s['truth']=='AFIB' else .05) for s in supports} for e in keys}
    # A noninformative expert makes P distinct from U and exercises both ledger namespaces.
    native['TCN']={s['id']:.5 for s in supports}
    cohort={'supports':supports,'native_scores':native,'native_predictions':{e:{s['id']:s['truth'] for s in supports} for e in keys}}
    manifest={'strict_population':False,'experts':{e:{'score_kind':'margin' if e=='SVM' else 'afib_score'} for e in keys},
              'budgets':LIMITS,'wall_seconds':1800,'memory_bytes':2*1024**3,'calibration':CALIBRATOR_PARAMETERS,
              'repetitions':repetitions(),'sets':experiment_sets()}
    return manifest,cohort


class RunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.path=Path(cls.tmp.name)
        cls.manifest,cls.cohort=fixture()
        cls.result=run_study(cls.manifest,cls.cohort,cls.path)
        cls.summary=summarize(cls.manifest,cls.cohort,cls.result['evaluations'],cls.result['ledger'])
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_bounded_counts_and_all_levels(self):
        self.assertEqual(self.summary['budget']['calibrator'],112)
        self.assertEqual(self.summary['budget']['proportional'],32)
        self.assertLessEqual(self.summary['budget']['candidate'],2080)
        self.assertEqual(self.summary['budget']['base_inference'],0)
        self.assertEqual(len(self.summary['methods']),12)
    def test_resume_never_fits_twice(self):
        with patch('ml.src.rhythm.e5b_math.fit_calibrator',side_effect=AssertionError('repeated fit')):
            replay=run_study(self.manifest,self.cohort,self.path)
        self.assertEqual(replay,self.result)
    def test_split_and_nonestimable_exclusions(self):
        for c in self.result['calibrators'].values():
            self.assertNotIn('without_203',c['id']);self.assertNotIn('without_217',c['id'])
        for e in self.result['evaluations']:
            self.assertFalse(set(e['fit_participants'])&set(e['evaluation_participants']))
    def test_principal_denominator_and_folds(self):
        for r in self.summary['methods']:
            self.assertEqual(r['metrics']['n'],24)
            self.assertEqual(r['metrics']['coverage'],1)
            self.assertEqual(len(r['folds']),2)
            self.assertEqual(len(r['leave_one_participant_out']),8)
    def test_joint_selected_using_adjustment_only(self):
        for e in self.result['evaluations']:
            if e['method']!='joint':continue
            rows=self.result['candidates'][e['rep_id']][e['level']]
            picked=next(r for r in rows if r['id']==e['selected_candidate_id'])
            self.assertEqual(e['weights'],picked['weights'])
            self.assertEqual(picked['metrics']['n'],3*len(e['fit_participants']))
    def test_perfect_baseline_does_not_meet_improvement(self):
        self.assertEqual(self.summary['eligible'],[])
    def test_prediction_never_accepts_truth_and_preserves_order(self):
        spec={'blocks':{'a':['a'],'b':['b']},'block_order':['b','a']}
        self.assertEqual(prediction_rows(['x'],{'a':{'x':.1},'b':{'x':.9}},spec,[1,0]),[.9])
        self.assertEqual(prediction_rows(['x'],{'a':{'x':None},'b':{'x':.9}},spec,[1,0]),[None])
    def test_reject_overwrite(self):
        with self.assertRaises(ValueError):save_once(self.path/'evaluations.json',[])
    def test_exhausted_runtime_no_new_jobs(self):
        changed=copy.deepcopy(self.manifest);changed['wall_seconds']=-1
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):run_study(changed,self.cohort,Path(tmp))
    def test_failed_calibrator_marks_ensemble_unavailable(self):
        m,c=fixture();m['repetitions']=m['repetitions'][:1];m['sets']={'A':m['sets']['A']}
        original=__import__('ml.src.rhythm.e5b_math',fromlist=['fit_calibrator']).fit_calibrator
        def fail(scores,labels,kind):
            result=original(scores,labels,kind);return dict(result,status='not_estimable',reason='artificial failure')
        with tempfile.TemporaryDirectory() as tmp, patch('ml.src.rhythm.e5b_math.fit_calibrator',side_effect=fail):
            result=run_study(m,c,Path(tmp))
        self.assertEqual(result['candidates'][m['repetitions'][0]['id']]['A'],[])
        for e in result['evaluations']:
            self.assertEqual(e['status'],'not_estimable');self.assertTrue(all(v is None for v in e['decisions']))

if __name__=='__main__':unittest.main()
