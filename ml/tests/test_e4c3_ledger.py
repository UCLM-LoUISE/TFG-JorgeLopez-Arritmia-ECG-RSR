"""Artificial journal contracts, including crash recovery; zero trained calls."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from rhythm.e4c3_ledger import CampaignLedger


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'new.sqlite3'
        self.jobs=[{'job_id':f'j{i}','sequence':i,'start_tick':i*1800}for i in range(4)]
        self.ledger=CampaignLedger(self.path,'p'*64,self.jobs,ensemble_limit=4,member_limit=12)
        self.addCleanup(self.ledger.close)

    def complete(self,index=0):
        job=self.jobs[index];self.assertTrue(self.ledger.reserve(job))
        for member in range(3):self.ledger.before_member(job['job_id'],member)
        self.ledger.finish(job['job_id'],{'job_id':job['job_id'],'status':'COMPLETED',
            'predicted_class':'AFIB','members':[{}, {}, {}],'member_forwards':3})

    def test_budget_reserved_before_first_member_and_never_refunded(self):
        self.ledger.reserve(self.jobs[0]);self.assertEqual(self.ledger.state()['reserved_members'],3)
        self.ledger.finish('j0',{'job_id':'j0','status':'FAILED','predicted_class':None,'member_forwards':0})
        self.assertEqual(self.ledger.state()['reserved_members'],3)
        self.assertEqual(self.ledger.state()['member_call_attempts'],0)
        self.assertFalse(self.ledger.reserve(self.jobs[0]))

    def test_resume_keeps_completed_and_counters(self):
        self.complete();second=CampaignLedger(self.path,'p'*64,self.jobs,ensemble_limit=4,member_limit=12)
        self.addCleanup(second.close)
        self.assertFalse(second.reserve(self.jobs[0]));self.assertEqual(second.state()['reserved_ensembles'],1)
        self.assertEqual(second.rows()[0]['predicted_class'],'AFIB')

    def test_interruption_terminal_no_retry_no_refund(self):
        self.ledger.reserve(self.jobs[0]);self.ledger.before_member('j0',0)
        self.assertEqual(self.ledger.recover_interrupted(),1)
        self.assertEqual(self.ledger.rows()[0]['status'],'INTERRUPTED')
        self.assertIsNone(self.ledger.rows()[0]['predicted_class'])
        self.assertFalse(self.ledger.reserve(self.jobs[0]))
        self.assertEqual(self.ledger.state()['reserved_members'],3)
        self.assertEqual(self.ledger.state()['member_call_attempts'],1)

    def test_missing_or_mutated_identity_rejected(self):
        for job in({'job_id':'bad'}, {**self.jobs[0],'start_tick':99}):
            with self.assertRaisesRegex(ValueError,'job_identity'):self.ledger.reserve(job)
        with self.assertRaisesRegex(ValueError,'ledger_identity'):CampaignLedger(self.path,'q'*64,self.jobs,ensemble_limit=4,member_limit=12)

    def test_partial_ensemble_cannot_be_normal(self):
        self.ledger.reserve(self.jobs[0]);self.ledger.before_member('j0',0)
        with self.assertRaisesRegex(ValueError,'partial_ensemble'):self.ledger.finish('j0',
            {'job_id':'j0','status':'COMPLETED','predicted_class':'N','members':[{}],'member_forwards':1})
        with self.assertRaisesRegex(ValueError,'failure_not_N'):self.ledger.finish('j0',
            {'job_id':'j0','status':'FAILED','predicted_class':'N','member_forwards':1})

    def test_no_forward_before_reservation_or_repeat_member(self):
        with self.assertRaises(ValueError):self.ledger.before_member('j0',0)
        self.ledger.reserve(self.jobs[0]);self.ledger.before_member('j0',0)
        for index in(0,2,3,True):
            with self.assertRaises(ValueError):self.ledger.before_member('j0',index)

    def test_frozen_small_cap_stops_without_refund(self):
        path=Path(self.tmp.name)/'bounded.sqlite3';ledger=CampaignLedger(path,'b'*64,self.jobs,ensemble_limit=1,member_limit=3)
        self.addCleanup(ledger.close);ledger.reserve(self.jobs[0])
        with self.assertRaisesRegex(ValueError,'budget_exhausted'):ledger.reserve(self.jobs[1])

    def test_no_concurrent_campaign_execution(self):
        with self.ledger.exclusive_run():
            with self.assertRaises(BlockingIOError):
                with self.ledger.exclusive_run():pass

    def test_export_retains_unattempted_and_no_duplicate(self):
        self.complete();target=Path(self.tmp.name)/'snapshot.jsonl';self.ledger.export(target)
        import json
        rows=[json.loads(line)for line in target.read_text().splitlines()]
        self.assertEqual(len(rows),4);self.assertEqual([r['status']for r in rows],['COMPLETED','PENDING','PENDING','PENDING'])
        self.ledger.export(target);self.assertEqual(len(target.read_text().splitlines()),4)

    def test_limits_cannot_be_raised_and_duplicate_jobs_rejected(self):
        for kwargs in({'ensemble_limit':40001},{'member_limit':120001},{'ensemble_limit':True}):
            with self.assertRaises(ValueError):CampaignLedger(Path(self.tmp.name)/'bad.sqlite3','p',self.jobs,**kwargs)
        with self.assertRaisesRegex(ValueError,'duplicate_jobs'):CampaignLedger(Path(self.tmp.name)/'duplicate.sqlite3','p',[self.jobs[0]]*2)


if __name__=='__main__':unittest.main()
