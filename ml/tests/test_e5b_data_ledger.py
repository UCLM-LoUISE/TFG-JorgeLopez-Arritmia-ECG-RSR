"""Artificial fixtures only; no real scores, trained models or signals."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from ml.src.rhythm.e5a_archive import SegmentIdentity
from ml.src.rhythm.e5b_data import native_rows,repetitions,experiment_sets,validate_expert_set
from ml.src.rhythm.e5b_ledger import Ledger,evidence_directory,write_new


class DataTests(unittest.TestCase):
    def setUp(self):
        self.refs={'a':SegmentIdentity('mitbih_original','1.0.0','108','mitdb_subject_108','validation','MLII','mV','clock',0,3600,360,'N'),
                   'b':SegmentIdentity('mitbih_original','1.0.0','203','mitdb_subject_203','validation','MLII','mV','clock',0,3600,360,'AFIB')}
    def test_join_by_identity_despite_order(self):
        s,p=native_rows({'ids':['b','a'],'scores':[.9,.1],'predictions':[1,0]},self.refs,kind='afib_score')
        self.assertEqual(s,{'a':.1,'b':.9});self.assertEqual(p,{'a':'N','b':'AFIB'})
    def test_reject_duplicate_missing_and_foreign_support(self):
        for ids in [['a','a'],['a'],['a','test221']]:
            with self.subTest(ids=ids),self.assertRaises(ValueError):
                native_rows({'ids':ids,'scores':[.2]*len(ids),'predictions':[0]*len(ids)},self.refs,kind='afib_score')
    def test_reject_nonfinite_unavailable_and_out_of_range(self):
        for s in [float('nan'),float('inf'),None,1.2]:
            with self.subTest(score=s),self.assertRaises(ValueError):
                native_rows({'ids':['a','b'],'scores':[s,.5],'predictions':[0,1]},self.refs,kind='afib_score')
    def test_margin_not_probability(self):
        s,_=native_rows({'ids':['a','b'],'scores':[-12,8],'predictions':[0,1]},self.refs,kind='margin')
        self.assertEqual(s['a'],-12)
    def test_fixed_participant_split_and_nonestimable_exclusions(self):
        r=repetitions();self.assertEqual(sum(x['status']=='ready' for x in r),8);self.assertEqual(sum(not x['sensitivity'] for x in r),2)
        for x in r:self.assertFalse(set(x['fit_participants'])&set(x['evaluation_participants']))
        self.assertEqual({x['excluded'] for x in r if x['status']=='not_estimable'},{'203','217'})
    def test_no_checkpoint_double_count(self):
        experts={'V3':{'checkpoint_hashes':['a','b','c']},'C1':{'checkpoint_hashes':['a']}}
        with self.assertRaisesRegex(ValueError,'duplicate'):validate_expert_set(experts,['V3','C1'])
    def test_flat_and_hierarchy_same_leaves(self):
        s=experiment_sets();self.assertEqual(set(s['C_flat']['blocks']),{x for v in s['C_hier']['blocks'].values() for x in v})
        self.assertNotIn('V3',s['C_flat']['blocks'])


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    def ledger(self,limit=2):return Ledger(self.root/'ledger.sqlite','abc',{'calibrator':limit})
    def test_completed_is_reused_without_call(self):
        x=self.ledger();self.assertEqual(x.run('a','calibrator',{},lambda:{'x':1}),{'x':1});x.close()
        x=self.ledger();self.assertEqual(x.run('a','calibrator',{},lambda:self.fail('repeated')),{'x':1});self.assertEqual(len(x.export()),1);x.close()
    def test_failed_is_spent_and_not_retried(self):
        x=self.ledger(1);r=x.run('a','calibrator',{},lambda:1/0);self.assertEqual(r['status'],'not_estimable')
        x.run('a','calibrator',{},lambda:self.fail('retry'))
        with self.assertRaisesRegex(ValueError,'budget'):x.run('b','calibrator',{},lambda:1)
        self.assertEqual(x.export()[0]['status'],'failed');x.close()
    def test_interruption_does_not_reexecute(self):
        x=self.ledger();x.db.execute("INSERT INTO jobs VALUES('a','calibrator','reserved',1,?,NULL,NULL,NULL,'{}')",(__import__('ml.src.rhythm.e5b_data',fromlist=['digest']).digest({}),));x.db.commit()
        r=x.run('a','calibrator',{},lambda:self.fail('retry'));self.assertEqual(r['reason'],'interrupted_reservation');x.close()
    def test_input_or_manifest_change_is_rejected(self):
        x=self.ledger();x.run('a','calibrator',{},lambda:1)
        with self.assertRaisesRegex(ValueError,'input'):x.run('a','calibrator',{'x':2},lambda:1)
        x.close()
        with self.assertRaisesRegex(ValueError,'manifest'):Ledger(self.root/'ledger.sqlite','different',{'calibrator':2})
    def test_new_evidence_only(self):
        p=evidence_directory(self.root,'private/e5b-comite-expertos/test',create=True);write_new(p/'x.json',{})
        with self.assertRaises(FileExistsError):write_new(p/'x.json',{})
        for rel in ['private/e4c3-mitbih-completo/test','/tmp/out','private/e5b-comite-expertos/../x']:
            with self.subTest(path=rel),self.assertRaises(ValueError):evidence_directory(self.root,rel,create=True)
    def test_symlink_rejected(self):
        (self.root/'private').mkdir();(self.root/'private/e5b-comite-expertos').symlink_to(self.root,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'symlink'):evidence_directory(self.root,'private/e5b-comite-expertos/test',create=True)

if __name__=='__main__':unittest.main()
