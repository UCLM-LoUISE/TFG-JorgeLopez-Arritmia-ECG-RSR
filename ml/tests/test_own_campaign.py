"""Manufactured ledger/metrics fixtures only; no data, models or CUDA."""
import json
import pathlib
import sys
import tempfile
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'src/rhythm'))
from own_campaign import CampaignLedger, metrics, control_indices, atomic_bytes

class CampaignTests(unittest.TestCase):
    def test_counts_keep_missing_predictions_and_zero_division(self):
        rows=[{'target_class':0},{'target_class':0},{'target_class':1},{'target_class':1}]
        m=metrics(rows,[0,None,0,1])
        self.assertEqual(m['confusion_matrix'],[[1,0,1],[1,1,0]])
        self.assertAlmostEqual(m['macro_f1'],(2/4+2/3)/2)
        self.assertEqual(m['coverage'],.75)
        self.assertEqual(metrics([{'target_class':1}],[None])['macro_f1'],0)

    def test_budget_consumes_failed_runs_no_reuse_and_stop(self):
        with tempfile.TemporaryDirectory() as d:
            ledger=CampaignLedger(d,'a'*64,['C1_seed42','C1_seed43'])
            with ledger.lock():
                ledger.initialize();ledger.reserve('C1_seed42')
                with self.assertRaises(PermissionError):ledger.reserve('C1_seed43')
                ledger.finish('C1_seed42','FAILED',{'manufactured':True})
                with self.assertRaises(PermissionError):ledger.reserve('C1_seed42')
                pathlib.Path(d,'STOP').touch()
                with self.assertRaises(InterruptedError):ledger.reserve('C1_seed43')
                self.assertTrue(ledger.state()['attempts']['C1_seed42']['consumed'])

    def test_identity_and_concurrent_holder_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            one=CampaignLedger(d,'a'*64,['C1_seed42']);two=CampaignLedger(d,'b'*64,['C1_seed42'])
            with one.lock():
                one.initialize()
                with self.assertRaises(BlockingIOError):
                    with two.lock():pass
                with self.assertRaises(PermissionError):two.state()
                with self.assertRaises(FileExistsError):one.initialize()

    def test_atomic_existing_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            target=pathlib.Path(d,'object')
            atomic_bytes(target,b'first')
            with self.assertRaises(FileExistsError):atomic_bytes(target,b'second')
            self.assertEqual(target.read_bytes(),b'first')
            self.assertEqual([p.name for p in pathlib.Path(d).iterdir()],['object'])

    def test_subject_control_whole_group_disjoint_no_201_202_split(self):
        afib=['mitdb_subject_'+s for s in ['201_202','203','210','217','222']]
        rows=[{'group_id':g,'record_id':g} for g in afib]+[{'group_id':'normal'+str(i),'record_id':str(i)} for i in range(30)]
        rows.append({'group_id':afib[0],'record_id':'202'})
        evaluated=[]
        for group in afib:
            train,test=control_indices(rows,{'controls':{'afib_groups':afib}},group)
            self.assertFalse({rows[i]['group_id'] for i in train}&{rows[i]['group_id'] for i in test})
            self.assertEqual(len({rows[i]['group_id'] for i in test}),7)
            evaluated.extend(test)
        self.assertEqual(sorted(evaluated),list(range(len(rows))))

if __name__=='__main__':unittest.main()
