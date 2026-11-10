"""Receipt and population regressions using artificial report inputs only."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from ml.scripts.e5c_report import load_report_inputs, sha
from rhythm.e5c_committee import digest


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'protocol.json').write_text('{}')
        self.policy={'weights':{'toy':1},'fit_participants':['fit'],
                     'scientific_protocol_sha256':sha(self.root/'protocol.json')}
        comparison={'weights':{'toy':1},'fit_participants':['fit'],'evaluation_participants':['eval'],
                    'metrics':{'n':5,'classes':{'N':3,'AFIB':2}},
                    'individuals':{'toy':{'n':5,'classes':{'N':3,'AFIB':2}}}}
        self.results={'protocol_sha256':sha(self.root/'protocol.json'),'policy_sha256_canonical':digest(self.policy),
                      'comparisons':{'P_to_Q':copy.deepcopy(comparison),'Q_to_P':copy.deepcopy(comparison)}}

    def write(self):
        (self.root/'policy.json').write_text(json.dumps(self.policy))
        (self.root/'results.json').write_text(json.dumps(self.results))

    def test_valid_receipts_return_original_values(self):
        self.write(); _,policy,results=load_report_inputs(self.root)
        self.assertEqual(policy,self.policy);self.assertEqual(results,self.results)

    def test_changed_provenance_is_rejected(self):
        self.write();(self.root/'protocol.json').write_text('{"changed":true}')
        with self.assertRaisesRegex(ValueError,'provenance'):load_report_inputs(self.root)

    def test_different_weights_cannot_be_labelled_operational(self):
        self.results['comparisons']['P_to_Q']['weights']={'different':1};self.write()
        with self.assertRaisesRegex(ValueError,'operational_policy'):load_report_inputs(self.root)

    def test_different_comparator_population_is_rejected(self):
        self.results['comparisons']['P_to_Q']['individuals']['toy']['classes']={'N':2,'AFIB':3};self.write()
        with self.assertRaisesRegex(ValueError,'population'):load_report_inputs(self.root)

    def test_participant_leak_is_rejected(self):
        self.results['comparisons']['Q_to_P']['evaluation_participants']=['fit'];self.write()
        with self.assertRaisesRegex(ValueError,'population'):load_report_inputs(self.root)


if __name__=='__main__':unittest.main()
