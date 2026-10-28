"""Artificial WFDB CPU fixtures only; no actual amplitudes, model or test access."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
def guard(event, args):
    if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0])).absolute()
        if (ROOT / 'ml/data/raw') in path.parents and path.suffix in ('.dat', '.atr') or (ROOT / 'ml/data/processed') in path.parents or (ROOT / 'ml/models') in path.parents:
            raise PermissionError('Real scientific data forbidden in library fixtures')
    if event == 'import' and args[0].split('.')[0] in ('torch','tensorflow','jax'):
        raise PermissionError('Models forbidden')
sys.addaudithook(guard)
from rhythm import mitbih_library as lib
from rhythm import mitbih_replay as replay
from rhythm.web_replay_bridge import build_fixture

class LibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import numpy as np
        import wfdb
        cls.tmp = tempfile.TemporaryDirectory(prefix='library-wfdb-artificial-')
        cls.root = Path(cls.tmp.name)
        cls.raw = cls.root / 'raw'; cls.raw.mkdir()
        # Includes signed extrema, the -2048 missing-value sentinel, and two
        # different channel sequences. Never generated from clinical data.
        n = 650000
        digital = np.column_stack(((np.arange(n) % 4096 - 2048), ((np.arange(n) * 3) % 4095 - 2047))).astype('int16')
        packed = (digital.astype('int32') & 4095).astype('uint16')
        output = np.empty((n, 3),dtype='uint8')
        output[:,0]=packed[:,0]&255; output[:,1]=(packed[:,0]>>8)|((packed[:,1]>>8)<<4);output[:,2]=packed[:,1]&255
        (cls.raw/'201.dat').write_bytes(output.tobytes())
        (cls.raw/'201.hea').write_text('201 2 360 650000\n201.dat 212 200 12 1024 -2048 0 0 MLII\n201.dat 212 200 12 1024 -2047 0 0 V1\n# PRIVATE COMMENT MUST NOT LEAVE THE READER\n')
        wfdb.wrann('201','atr',sample=np.array([3,10,3600,7200,10800]),symbol=['N','+','+','+','+'],aux_note=['','(N','(AFIB','(VT','(N'],write_dir=str(cls.raw))
        cls.record={'record_id':'201','split':'train','group_id':'mitdb_subject_201_202','samples_per_channel':n,'fs_hz':360,
                    'channels':[{'index':0,'name':'MLII','unit':'mV','gain':200,'baseline':1024,'format':212},{'index':1,'name':'V1','unit':'mV','gain':200,'baseline':1024,'format':212}],
                    'source_sha256':{ext:hashlib.sha256((cls.raw/f'201.{ext}').read_bytes()).hexdigest() for ext in ['hea','dat','atr']}}
        cls.catalog={'raw_relative_path':'raw','records':[cls.record]}
        cls.grant={'catalog_sha256':'f'*64,'expires_at':'2099-01-01T00:00:00Z','records':[{'record_id':'201','split':'train','channels':[0,1],'start_tick':0,'end_tick':n,'amplitudes':True,'annotations':True}]}
        cls.digital=digital
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def request(self, start=0,count=3600,channel=0,annotations=True):
        return {'record_id':'201','channel':channel,'start_tick':start,'count':count,'annotations':annotations}
    def page(self,**kw): return lib.read_page(self.root,self.request(**kw),self.catalog,self.grant)
    def test_signed212_calibration_nulls_channels_and_original_times(self):
        for channel in [0,1]:
            page=self.page(channel=channel,count=7200)
            expected=[None if v == -2048 else (int(v)-1024)/200 for v in self.digital[:7200,channel]]
            self.assertEqual(page['signal']['samples']['values'],expected)
            self.assertEqual(page['signal']['samples']['time_ticks'],list(range(7200)))
            self.assertNotIn('PRIVATE COMMENT',json.dumps(page))
            self.assertFalse(page['inference_authorized'])
    def test_far_seek_and_tail_are_bounded_and_not_eof_at_fragment(self):
        for start,count in [(0,3600),(21600,3600),(324000,7200),(648000,2000)]:
            p=self.page(start=start,count=count)
            self.assertEqual(len(p['signal']['samples']['values']),count)
            self.assertEqual(p['end_of_source'],start+count==650000)
        g=copy.deepcopy(self.grant);g['records'][0]['end_tick']=7200
        p=lib.read_page(self.root,self.request(count=7200),self.catalog,g)
        self.assertTrue(p['end_of_scope']);self.assertFalse(p['end_of_source'])
    def test_annotations_are_rhythms_unknown_prefix_and_never_in_signal(self):
        p=self.page(count=7200)
        self.assertEqual(p['annotations'],[{'start_tick':0,'end_tick':10,'label':None},{'start_tick':10,'end_tick':3600,'label':'(N'},{'start_tick':3600,'end_tick':7200,'label':'(AFIB'}])
        self.assertNotIn('annotations',p['signal']);self.assertNotIn('(AFIB',json.dumps(p['signal']))
        self.assertIsNone(self.page(annotations=False)['annotations'])
        self.assertEqual(self.page(start=7200)['annotations'][0]['label'],'(VT')
    def test_no_annotation_open_without_independent_permission(self):
        original=lib.read_checked
        def protected(root,relative,*args):
            self.assertFalse(relative.endswith('.atr'));return original(root,relative,*args)
        with patch.object(lib,'read_checked',side_effect=protected): self.page(annotations=False)
    def test_exact_equivalence_to_original125_materialized_adapter(self):
        import numpy as np
        with tempfile.TemporaryDirectory(prefix='library-adapter-equivalence-') as d:
            authority=build_fixture(d);root=Path(d);manifest_path=root/replay.BUILD_MANIFEST
            manifest=json.loads(manifest_path.read_text());values=self.page(count=7200,annotations=False)['signal']['samples']['values']
            digital=self.digital[:7200,0]
            independent=np.where(digital == -2048,float('nan'),(digital.astype('float64')-1024)/200)
            vector=np.concatenate([independent,np.zeros(1800)]).astype('<f8')
            target=root/replay.SIGNAL_BASE/'signals/201.npy';np.save(target,vector,allow_pickle=False)
            manifest['artifacts']['signals/201.npy']=lib.digest(target.read_bytes());manifest_path.write_text(json.dumps(manifest))
            a=replay._Authority(root,lib.digest(manifest_path.read_bytes()),authority.namespace,authority.records)
            reader=replay.MitBihReplayAdapter.__new__(replay.MitBihReplayAdapter);reader._initialize('201','train',a)
            got=[]
            for _ in range(2):got.extend(reader.read_chunk(3600)['signal']['samples']['values'])
            self.assertEqual(got,values)
    def test_rejections_precede_file_open(self):
        for change in [{'record_id':'101'},{'channel':True},{'channel':2},{'count':7201},{'start_tick':-1},{'start_tick':649999}]:
            with self.subTest(change=change),patch.object(lib,'read_checked',side_effect=AssertionError('Opened before guard')):
                with self.assertRaises(PermissionError):lib.read_page(self.root,{**self.request(),**change},self.catalog,self.grant)
    def test_isolated_gate_before_context(self):
        with patch.dict(os.environ,{'ECG_ISOLATED_TEST':'true'}),patch.object(lib,'context',side_effect=AssertionError('Metadata before isolation')):
            with self.assertRaisesRegex(PermissionError,'ISOLATED'):lib.dispatch(self.request())
    def test_symlink_hash_and_json_integrity(self):
        with self.assertRaises(PermissionError):lib.strict_json('{"a":1,"a":2}')
        with self.assertRaises(PermissionError):lib.safe_path(self.root,'../outside')
        bad=copy.deepcopy(self.catalog);bad['records'][0]['source_sha256']['hea']='0'*64
        with self.assertRaisesRegex(PermissionError,'SOURCE_CHANGED'):lib.read_page(self.root,self.request(),bad,self.grant)
        (self.raw/'alias').symlink_to(self.raw/'201.dat')
        with self.assertRaises(PermissionError):lib.read_checked(self.root,'raw/alias',2000000)

if __name__=='__main__':unittest.main()
