"""Artificial metadata only. No raw signals, checkpoints or trained forwards."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from rhythm.e4c3_planning import VALIDATION,TRAIN,make_plan,validate_records,support_reference,add_historical_parity


def record(rid='108',end=650000):
    return {'record_id':rid,'group_id':'mitdb_subject_'+('201_202'if rid in('201','202')else rid),
        'split':'validation'if rid in VALIDATION else'train','channel_index':0,'channel_name':'MLII','unit':'mV',
        'ticks_per_second':360,'start_tick':0,'end_tick':end,
        'rhythm_intervals':[{'start_tick':0,'end_tick':end,'label':'(N'}]}


class PlanningTests(unittest.TestCase):
    def test_exact_full_scope_counts_and_non_random_order(self):
        plan=make_plan({'records':[record(rid)for rid in reversed(VALIDATION+TRAIN)]})
        self.assertEqual(len(plan['jobs']),38916)
        self.assertEqual(plan['counts'],{'train_common':30240,'train_initial5':28,'validation_common':8640,'validation_initial5':8})
        self.assertEqual(len({job['job_id']for job in plan['jobs']}),38916)
        self.assertEqual([row['record_id']for row in plan['records']],list(VALIDATION+TRAIN))
        self.assertEqual(len({row['group_id']for row in plan['records']}),35)
        self.assertEqual([job['length_seconds']for job in plan['jobs'][:9]],[5,7,10,7,10,5,10,5,7])

    def test_population_is_exact_and_test_never_admitted(self):
        for rid in('101','102','104','107','111','114','999'):
            with self.subTest(rid=rid),self.assertRaises(ValueError):validate_records([record(rid)],full=False)
        with self.assertRaisesRegex(ValueError,'exact_authorized'):make_plan({'records':[record()]})
        with self.assertRaisesRegex(ValueError,'duplicate_record'):validate_records([record(),record()],full=False)

    def test_same_participant_201_202(self):
        records=[record('201'),record('202')]
        self.assertEqual({r['group_id']for r in validate_records(records,full=False)},{'mitdb_subject_201_202'})
        for value in('mitdb_subject_201','mitdb_subject_202','arbitrary'):
            wrong=deepcopy(records);wrong[1]['group_id']=value
            with self.assertRaisesRegex(ValueError,'participant_identity'):validate_records(wrong,full=False)

    def test_partition_channel_units_frequency_and_identity_are_fixed(self):
        for changes in({'split':'train'},{'group_id':'mitdb_subject_116'},{'channel_name':'V1'},
                        {'unit':'ADC_count'},{'ticks_per_second':250},{'channel_index':-1},
                        {'channel_index':True},{'start_tick':1}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):validate_records([{**record(),**changes}],full=False)

    def test_nonzero_MLII_channel_is_supported(self):
        source=record();source['channel_index']=1
        self.assertEqual(make_plan({'records':[source]},full=False)['jobs'][0]['channel_index'],1)

    def test_exact_initial_final_tail_and_half_open_windows(self):
        plan=make_plan({'records':[record()]},full=False)
        common=[j for j in plan['jobs']if j['kind']=='common']
        self.assertEqual((common[0]['start_tick'],common[0]['end_tick']),(1800,3600))
        self.assertEqual(max(j['end_tick']for j in common),649800)
        self.assertEqual(650000-max(j['end_tick']for j in common),200)
        short7=next(j for j in common if j['length_seconds']==7)
        self.assertEqual((short7['start_tick'],short7['end_tick']),(1080,3600))
        initial=plan['jobs'][-1]
        self.assertEqual((initial['kind'],initial['start_tick'],initial['end_tick'],initial['common_reference']),('initial5',0,1800,None))

    def test_short_records_never_pad_incomplete_support(self):
        for end,n in((1,0),(1799,0),(1800,1),(3599,1),(3600,4),(5399,4),(5400,7)):
            self.assertEqual(len(make_plan({'records':[record(end=end)]},full=False)['jobs']),n)

    def test_rhythm_N_is_distinct_from_beat_N(self):
        source=record();source['rhythm_intervals'][0]['label']='N'
        with self.assertRaisesRegex(ValueError,'not_beat'):validate_records([source],full=False)

    def test_mixed_other_and_unknown_not_recoded_normal(self):
        intervals=[dict(start_tick=3,end_tick=8,label='(N'),dict(start_tick=8,end_tick=10,label='(AFIB'),
                   dict(start_tick=10,end_tick=15,label='(NOD')]
        expected={(3,8):('N','pure_binary'),(8,10):('AFIB','pure_binary'),(3,10):(None,'mixed'),
                  (10,15):(None,'nonbinary'),(0,3):(None,'uncovered'),(0,8):(None,'uncovered')}
        for support,(label,disposition)in expected.items():
            result=support_reference(intervals,*support)
            self.assertEqual((result['label'],result['disposition']),(label,disposition))
        self.assertEqual(support_reference([dict(start_tick=0,end_tick=5,label=None)],0,5)['covered_ticks'],0)

    def test_overlapping_unsorted_and_outside_annotations_rejected(self):
        for intervals in([
            dict(start_tick=0,end_tick=7,label='(N'),dict(start_tick=6,end_tick=10,label='(AFIB')],
            [dict(start_tick=0,end_tick=650001,label='(N')],
            [dict(start_tick=-1,end_tick=10,label='(N')]):
            source=record();source['rhythm_intervals']=intervals
            with self.assertRaises(ValueError):validate_records([source],full=False)

    def test_cohort_membership_uses_only_annotation(self):
        source=record(end=7200);source['rhythm_intervals']=[dict(start_tick=0,end_tick=2500,label='(N'),dict(start_tick=2500,end_tick=7200,label='(AFIB')]
        plan=make_plan({'records':[source]},full=False)
        first=[j for j in plan['jobs']if j['kind']=='common'and j['end_tick']==3600]
        self.assertTrue(all(j['common_reference']is None for j in first))
        last=[j for j in plan['jobs']if j['kind']=='common'and j['end_tick']==7200]
        self.assertTrue(all(j['common_reference']=='AFIB'for j in last))
        self.assertFalse(plan['annotations_choose_windows'])

    def test_parity_prefixed_not_part_of_main_population(self):
        a,b=record('108',7200),record('203',7200);b['rhythm_intervals'][0]['label']='(AFIB'
        plan=make_plan({'records':[a,b]},full=False)
        old=[]
        for job in plan['jobs']:
            if job['kind']=='common':old.append({**job,'status':'COMPLETED','tensor_sha256':'a'*64,
                'predicted_class':'N','ensemble_score':0.1,'members':[],'source_sha256':{},'preparation':{}})
        merged=add_historical_parity(plan,old)
        self.assertEqual([j['kind']for j in merged['jobs'][:6]],['parity']*6)
        self.assertEqual(merged['budget']['planned_ensembles'],len(plan['jobs'])+6)
        old[0]['start_tick']+=1
        with self.assertRaisesRegex(ValueError,'historical_identity'):add_historical_parity(plan,old)


if __name__=='__main__':unittest.main()
