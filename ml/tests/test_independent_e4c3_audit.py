"""Artificial checks for the independent auditor: no data, model or campaign imports."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location('independent_e4c3_audit', Path(__file__).resolve().parents[1]/'scripts/e4c3_audit_results.py')
A = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(A)


def ref(a, b, label):
    return {'start_tick':a,'end_tick':b,'label':label}


def row(length, end, prediction, reference='N', record='108', status='COMPLETED', score=.1):
    return {'record_id':record,'group_id':'mitdb_subject_'+record,'split':'validation',
            'kind':'initial5' if end == 5 else 'common','length_seconds':length,
            'start_tick':end-length,'end_tick':end,'instant_id':f'mitbih:{record}:{end}',
            'job_id':f'{record}:{length}:{end}','status':status,'predicted_class':prediction,
            'ensemble_score':score,'reference':{'label':reference,'disposition':'pure_binary' if reference else 'mixed',
            'annotation_labels':['(N'] if reference == 'N' else ['(AFIB']}}


class IndependentAuditTest(unittest.TestCase):
    def test_unknown_and_nonbinary_never_become_normal(self):
        self.assertEqual(A.reference([ref(0,10,'(P')],0,10)['disposition'],'nonbinary')
        self.assertIsNone(A.reference([ref(0,10,'(P')],0,10)['label'])
        self.assertEqual(A.reference([ref(1,10,'(N')],0,10)['disposition'],'uncovered')
        self.assertEqual(A.reference([ref(0,3,'(N'),ref(3,10,'(AFIB')],0,10)['disposition'],'mixed')

    def test_reference_half_open_boundary(self):
        runs = [ref(0,5,'(N'),ref(5,10,'(AFIB')]
        self.assertEqual(A.reference(runs,0,5)['label'],'N')
        self.assertEqual(A.reference(runs,5,10)['label'],'AFIB')
        with self.assertRaises(ValueError):
            A.reference([ref(0,6,'(N'),ref(5,10,'(AFIB')],0,10)

    def test_absence_separate_from_false_negative(self):
        m = A.metrics([[8,2,1],[3,6,2]])
        self.assertEqual(m['FN'],3)
        self.assertEqual(m['unavailable'],3)
        self.assertEqual(m['coverage'],19/22)
        self.assertEqual(m['operational']['by_class']['N']['f1'],16/22)
        self.assertEqual(m['operational']['by_class']['AFIB']['f1'],12/19)
        self.assertEqual(m['conditional_on_response']['sensitivity_afib'],6/9)
        self.assertEqual(m['operational']['sensitivity_afib'],6/11)

    def test_mono_class_macro_always_nonestimable(self):
        m = A.metrics([[9,1,0],[0,0,0]])
        self.assertEqual(m['operational']['by_class']['AFIB']['f1'],0)
        self.assertIsNone(m['operational']['macro_f1'])
        self.assertEqual(m['operational']['missing_reference_classes'],['AFIB'])
        m = A.metrics([[1,0,0],[0,0,4]])
        self.assertIsNotNone(m['operational']['macro_f1'])
        self.assertIsNone(m['conditional_on_response']['macro_f1'])

    def test_failed_answer_retained_as_unavailable(self):
        items = [row(10,10,'N'),row(10,15,'N','AFIB',status='FAILED')]
        m = A.population(items)
        self.assertEqual(m['matrix'],[[1,0,0],[0,0,1]])
        self.assertEqual(m['coverage'],.5)

    def test_ranking_ties(self):
        items = [row(5,10,'N','N',score=.1),row(5,15,'N','AFIB',score=.1),
                 row(5,20,'AFIB','N',score=.9),row(5,25,'AFIB','AFIB',score=.9)]
        m = A.ranking(items)
        self.assertEqual(m['roc_auc'],.5)
        self.assertEqual(m['average_precision'],.5)

    def test_participant_weight_not_mean_of_f1(self):
        items = [row(10,t,'N','N','108') for t in (10,15,20)] + [row(10,10,'N','AFIB','203')]
        m = A.weighted_population(items,['mitdb_subject_108','mitdb_subject_203','missing'])
        self.assertEqual(m['matrix'],[[.5,0,0],[.5,0,0]])
        self.assertEqual(m['participant_weights']['mitdb_subject_108']['weight_per_support'],1/6)
        self.assertEqual(m['groups_without_eligible_support'],['missing'])

    def test_paired_comparison_counts_corrections_and_new_errors(self):
        paired = {10:[row(10,10,'N','N'),row(10,15,'N','AFIB')],
                  5:[row(5,10,'AFIB','N'),row(5,15,'AFIB','AFIB')],
                  7:[row(7,10,'N','N'),row(7,15,'AFIB','AFIB')]}
        result = A.compare_lengths(paired)
        self.assertEqual(result['5']['counts'],{'both_correct':0,'corrected_error':1,'new_error':1,'both_incorrect':0})
        self.assertEqual(result['7']['counts']['corrected_error'],1)

    def test_no_retrospective_episode_detection(self):
        record = {'record_id':'108','group_id':'mitdb_subject_108','split':'validation',
                  'ticks_per_second':1,'end_tick':30,'annotation_intervals':[ref(0,3,'(N'),ref(3,9,'(AFIB'),ref(9,30,'(N')]}
        rows = [row(L,t,'AFIB' if t <= 10 else 'N') for L in (5,7,10) for t in (10,15,20,25,30)]
        rows.append(row(5,5,'AFIB'))
        result = A.independent_temporal([record],rows)
        ten = result['profiles']['10/5']['by_record'][0]['afib_episodes'][0]
        five = result['profiles']['5/5']['by_record'][0]['afib_episodes'][0]
        self.assertTrue(ten['without_afib_response_during'])
        self.assertTrue(ten['response_only_after_episode_in_fixed_horizon'])
        self.assertFalse(ten['any_published_afib_state_during'])
        self.assertEqual(five['first_response_delay_seconds'],2)
        self.assertEqual(result['profiles']['10/5']['pooled']['new_false_activations'],1)

    def test_unavailable_breaks_published_state_and_carry_is_not_new_activation(self):
        record = {'record_id':'108','group_id':'mitdb_subject_108','split':'validation',
                  'ticks_per_second':1,'end_tick':30,'annotation_intervals':[ref(0,5,'(N'),ref(5,12,'(AFIB'),ref(12,30,'(N')]}
        rows = [row(L,t,'AFIB',status='FAILED' if t == 15 else 'COMPLETED') for L in (5,7,10) for t in (10,15,20,25,30)]
        rows.append(row(5,5,'N'))
        normal = A.independent_temporal([record],rows)['profiles']['10/5']['by_record'][0]['normal_reference']
        self.assertEqual(normal['carried_AFIB_entries'],[{'tick':12,'previous_reference':'(AFIB'}])
        self.assertEqual(normal['new_false_activations'],1)
        self.assertEqual(normal['activation_events'][0]['tick'],20)
        self.assertEqual(normal['unavailable_seconds'],10)  # first 5 s N + missing output [15,20)

    def test_closed_endpoint_does_not_extend_beyond_eof(self):
        record = {'record_id':'108','group_id':'mitdb_subject_108','split':'validation',
                  'ticks_per_second':1,'end_tick':20,'annotation_intervals':[ref(0,20,'(N')]}
        rows = [row(L,t,'N' if t < 20 else 'AFIB') for L in (5,7,10) for t in (10,15,20)]
        r = A.independent_temporal([record],rows)['profiles']['10/5']['by_record'][0]
        self.assertEqual(r['normal_reference']['published_AFIB_seconds'],0)
        self.assertEqual(r['normal_reference']['new_false_activations'],0)

    def test_subset_comparator_detects_missing_and_changed_counts(self):
        audit = A.Audit()
        audit.equal({'a':3,'extra':'allowed'}, {'a':2,'b':4})
        self.assertEqual(len(audit.errors),2)


if __name__ == '__main__':
    unittest.main()
