"""Artificial exact-support receipt audit; no raw ECG, real weights or inference."""
from contextlib import redirect_stdout
from copy import deepcopy
import importlib.util
import io
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('independent_e4c3_pilot', Path(__file__).resolve().parents[1]/'scripts/e4c3_audit_pilot.py')
A = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(A)


def sample(record='108',length=5,end=3600):
    members=[dict(configuration='C1',seed=s,epoch=1,checkpoint_sha256='artificial-'+str(s)) for s in (42,43,44)]
    start=end-length*360;source=f'fixture/{record}'
    metadata=dict(output_shape=[length*360,1],output_dtype='float32',tensor_sha256=f'artificial-{record}-{length}-{end}',
                  normalization_mean=0.,normalization_std=1.,start_tick=start,end_tick=end,raw_sample_count=length*360,
                  raw_channel='MLII',raw_unit='mV',filter_state_reset=True,left_context_used=False,right_hold_points=0)
    row=dict(record_id=record,group_id='mitdb_subject_'+record,split='validation',channel_name='MLII',channel=0,channel_index=0,unit='mV',
             start_tick=start,end_tick=end,length_seconds=length,ticks_per_second=360,
             source_sha256={'hea':'artificial-h','dat':'artificial-d','atr':'artificial-a'},source_ref=source,
             tensor_sha256=metadata['tensor_sha256'],clock_id=source+'/clock',signal_epoch_id=source+'/epoch',
             reference=dict(label='N',disposition='pure_binary',annotation_labels=['(N'],label_ticks={'(N':length*360},
                            covered_ticks=length*360,duration_ticks=length*360),status='COMPLETED',
             members=[dict(m,logits=[1.,0.],scores=[.9,.1]) for m in members],ensemble_score=math.fsum([.1]*3)/3,
             predicted_class='N',preparation=metadata,job_id=f'artificial:{record}:{length}:{end}',
             kind='common',job_kind='pilot_mitbih',source_kind='mitbih')
    rec={key:deepcopy(row[key]) for key in ('record_id','group_id','split','channel_name','channel_index',
         'unit','ticks_per_second','source_sha256','source_ref','clock_id','signal_epoch_id')}
    return row,members,rec


class PilotAuditTest(unittest.TestCase):
    def setUp(self):
        self.row,self.members,self.record=sample()

    def altered(self,change):
        value=deepcopy(self.row);change(value)
        return A.compare(self.row,value,self.members,self.record)

    def test_identical_receipts_pass(self):
        result=A.compare(self.row,deepcopy(self.row),self.members,self.record)
        self.assertEqual(result['status'],'PASS');self.assertEqual(result['errors'],[])
        self.assertEqual(result['maximum_member_logit_difference'],0)

    def test_tensor_hash_mismatch(self):
        result=self.altered(lambda x:x.update(tensor_sha256='wrong'))
        self.assertEqual(result['status'],'FAIL');self.assertIn('tensor_sha256',result['errors'])

    def test_source_file_mismatch(self):
        result=self.altered(lambda x:x['source_sha256'].update(dat='other'))
        self.assertIn('source_sha256',result['errors'])

    def test_checkpoint_mismatch_even_with_same_output(self):
        result=self.altered(lambda x:x['members'][1].update(checkpoint_sha256='other'))
        self.assertIn('member1.checkpoint_sha256',result['errors'])

    def test_logits_mismatch_even_with_same_class(self):
        result=self.altered(lambda x:x['members'][2].update(logits=[3.,-2.]))
        self.assertIn('member2.logits',result['errors'])
        self.assertGreater(result['maximum_member_logit_difference'],0)

    def test_failed_output_never_certified(self):
        result=self.altered(lambda x:x.update(status='FAILED',predicted_class=None))
        self.assertIn('COMPLETED',result['errors']);self.assertEqual(result['status'],'FAIL')

    def test_changed_reference_is_detected(self):
        result=self.altered(lambda x:x['reference'].update(label='AFIB'))
        self.assertIn('reference',result['errors'])

    def test_missing_redundant_aliases_resolve_against_verified_record(self):
        current=deepcopy(self.row);del current['channel'];del current['source_ref']
        result=A.compare(self.row,current,self.members,self.record)
        self.assertEqual(result['status'],'PASS')
        self.assertFalse(result['metadata_resolution']['current_source_ref_alias_present'])
        self.assertEqual(result['metadata_resolution']['source_ref_resolution'],'authority_after_record_group_source_hash_checks')

    def test_present_but_divergent_alias_is_not_overridden(self):
        result=self.altered(lambda x:x.update(channel=1,source_ref='wrong-record'))
        self.assertIn('current.channel_alias',result['errors'])
        self.assertIn('current.source_ref_alias',result['errors'])

    def test_wrong_record_authority_blocks_alias_resolution(self):
        current=deepcopy(self.row);del current['channel'];del current['source_ref']
        authority=deepcopy(self.record);authority['source_sha256']['dat']='different'
        result=A.compare(self.row,current,self.members,authority)
        self.assertIn('authority.source_sha256',result['errors'])

    def test_known_historical_none_marker_is_explicit_semantic_difference(self):
        old=deepcopy(self.row);current=deepcopy(self.row);record=deepcopy(self.record)
        old['reference']=dict(label=None,disposition='mixed',annotation_labels=['None','(N'],
                              label_ticks={'None':23,'(N':1777},covered_ticks=1800,duration_ticks=1800)
        current['reference']=dict(label=None,disposition='uncovered',annotation_labels=['(N'],
                                  label_ticks={'(N':1777},covered_ticks=1777,duration_ticks=1800)
        record['rhythm_intervals']=[dict(start_tick=1800,end_tick=1823,label=None),
                                   dict(start_tick=1823,end_tick=3600,label='(N')]
        result=A.compare(old,current,self.members,record)
        self.assertEqual(result['status'],'PASS')
        note=result['reference_comparison']
        self.assertFalse(note['raw_reference_same']);self.assertTrue(note['semantic_reference_same'])
        self.assertEqual(note['historical_unknown_ticks'],23);self.assertTrue(note['binary_pure_membership_unchanged'])

    def test_unknown_marker_cannot_hide_real_reference_discrepancy(self):
        old=deepcopy(self.row);current=deepcopy(self.row);record=deepcopy(self.record)
        old['reference']=dict(label=None,disposition='mixed',annotation_labels=['None','(N'],
                              label_ticks={'None':23,'(N':1777},covered_ticks=1800,duration_ticks=1800)
        current['reference']=dict(label=None,disposition='uncovered',annotation_labels=['(N'],
                                  label_ticks={'(N':1777},covered_ticks=1777,duration_ticks=1800)
        record['rhythm_intervals']=[dict(start_tick=1800,end_tick=3600,label='(N')]
        result=A.compare(old,current,self.members,record)
        self.assertEqual(result['status'],'FAIL');self.assertIn('reference',result['errors'])
        self.assertFalse(result['reference_comparison']['original_unknown_time_verified'])

    def test_paired_cohort_uses_all_three_reference_lengths(self):
        rows=[sample('108',L,3600)[0] for L in (5,7,10)]
        self.assertEqual(A.paired_instant_ids(rows),['mitbih:108:3600'])
        rows[2]['reference']['disposition']='uncovered';rows[2]['reference']['label']=None
        self.assertEqual(A.paired_instant_ids(rows),[])

    def exercise_cli(self,mutate=None):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);campaign=root/'private/e4c3-mitbih-completo';campaign.mkdir(parents=True)
            historical=root/'private/e4c1-longitudes/analysis/pilot-results.jsonl';historical.parent.mkdir(parents=True)
            rows=[];records=[]
            for rid in '108 116 118 203 209 212 217 233'.split():
                for end in range(3600,21600,1800):
                    for length in (5,7,10):
                        r,members,record=sample(rid,length,end);rows.append(r)
                records.append(record)
            self.assertEqual(len(rows),240)
            historical.write_text(''.join(json.dumps(r)+'\n' for r in rows))
            current=deepcopy(rows)
            # Exercise the nonredundant job representation; source identity still
            # resolves only through the frozen record after all identity checks.
            for item in current:
                del item['channel'];del item['source_ref']
            if mutate:mutate(current)
            (campaign/'results.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in current))
            (campaign/'protocol.json').write_text(json.dumps({'historical_file_sha256':A.sha(historical),'members':members,'records':records}))
            output=campaign/'new-receipt.json'
            argv=['auditor','--root',str(root),'--campaign',str(campaign),'--output',str(output)]
            before={str(p):A.sha(p) for p in (historical,campaign/'results.jsonl',campaign/'protocol.json')}
            with patch('sys.argv',argv),redirect_stdout(io.StringIO()):
                try:A.main()
                except SystemExit as exc:code=exc.code
            after={p:A.sha(p) for p in before}
            self.assertEqual(before,after)
            return code,json.loads(output.read_text())

    def test_cli_matches_all_240_exact_keys_without_inference(self):
        code,receipt=self.exercise_cli()
        self.assertEqual(code,0);self.assertEqual(receipt['supports'],240)
        self.assertEqual(receipt['passed'],240);self.assertEqual(receipt['trained_forwards'],0)
        self.assertFalse(receipt['checkpoint_deserialization']);self.assertFalse(receipt['raw_amplitudes_decoded'])

    def test_cli_missing_support_is_explicit_failure(self):
        code,receipt=self.exercise_cli(lambda x:x.pop())
        self.assertEqual(code,1);self.assertEqual(receipt['supports'],240);self.assertEqual(receipt['passed'],239)
        self.assertEqual(receipt['comparisons'][-1]['errors'],['missing_exact_support'])

    def test_cli_duplicate_current_key_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Duplicate current'):
            self.exercise_cli(lambda x:x.append(deepcopy(x[0])))


if __name__=='__main__':
    unittest.main()
