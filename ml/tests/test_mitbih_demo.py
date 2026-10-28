"""Protected tests: no trained weights, torch, forward or real amplitudes."""
import os
import sys
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
def guard(event,args):
 if event=='import' and args[0].split('.')[0] in ('torch','tensorflow','jax'):raise PermissionError('Models forbidden in fixtures')
 if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
  p=Path(os.fsdecode(args[0])).absolute()
  if (ROOT/'ml/models') in p.parents or (ROOT/'ml/data/raw') in p.parents and p.suffix in ('.dat','.atr'):
   raise PermissionError('Real scientific data forbidden')
sys.addaudithook(guard)
from rhythm import mitbih_demo as d
from rhythm import mitbih_library as library
ROOT=Path(__file__).resolve().parents[2]
P,PH,RH=d.identity(ROOT)
CAT=library.context(ROOT)['catalog']
NOW=1793188800

def grant():
 return dict(schema='mitbih_fcn_demo_go/1.0.0',campaign_id=P['campaign_id'],purpose=P['purpose'],approved=True,revoked=False,author='ARTIFICIAL FIXTURE',issued_at='2026-10-28T11:00:00Z',expires_at='2026-10-28T13:00:00Z',policy_sha256=PH,runtime_sha256=RH)
def window():
 return dict(record_id='100',channel=0,start_tick=0,end_tick=3600,generation=1,execution_id='artificial-only',X=[(i%37)/200 for i in range(3600)])
class DemoTests(unittest.TestCase):
 def test_go(self):
  d.validate_grant(grant(),PH,RH,NOW)
  for k,v in [('approved',False),('revoked',True),('runtime_sha256','0'*64),('policy_sha256','0'*64),('purpose','scientific_freeze'),('campaign_id','issue142-real-c142-fcn42-epoch14-v1'),('expires_at','2026-10-28T12:00:00Z'),('freeze_decision','APPROVED')]:
   g=grant();g[k]=v
   with self.assertRaises(Exception):d.validate_grant(g,PH,RH,NOW)
 def test_window(self):
  d.validate_window(window(),P,CAT)
  for k,v in [('record_id','101'),('record_id','102'),('record_id','../100'),('channel',1),('start_tick',1),('end_tick',3601),('generation',True),('X',[0]*3600),('X',[float('nan')]*3600),('expected','N')]:
   w=window();w[k]=v
   with self.assertRaises(Exception):d.validate_window(w,P,CAT)
 def test_reference(self):
  for labels,ok in [(['(N'],True),(['(AFIB'],True),([None],False),(['N'],False),(['(AFL'],False),(['(N','(AFIB'],False),(['(AFIB','(N'],False)]:
   rows=[dict(start_tick=i*3600//len(labels),end_tick=(i+1)*3600//len(labels),label=v) for i,v in enumerate(labels)]
   self.assertEqual(d.reference_eligible(dict(start_tick=0,end_tick=3600,annotations=rows)),ok)
 def test_journal(self):
  with tempfile.TemporaryDirectory() as temp:
   j=d.Journal(Path(temp)/'campaign','a');j.reserve('w',2)
   with self.assertRaises(Exception):d.Journal(Path(temp)/'campaign','a')
   j.append('COMPLETED','w',{'artificial':True});j.close()
   j=d.Journal(Path(temp)/'campaign','a')
   with self.assertRaises(Exception):j.reserve('w',2)
   j.reserve('v',2);j.append('COMPLETED','v')
   with self.assertRaises(Exception):j.reserve('third',2)
   j.close()
   with self.assertRaises(Exception):d.Journal(Path(temp)/'campaign','other-go')
   (Path(temp)/'campaign/events.jsonl').write_text('')
   with self.assertRaises(Exception):d.Journal(Path(temp)/'campaign','a')
 def test_orphan_reservation_and_stop(self):
  for terminal in ['RESERVED','STOP']:
   with tempfile.TemporaryDirectory() as temp:
    p=Path(temp)/'c';j=d.Journal(p,'a');j.reserve('w',60)
    if terminal=='STOP':j.append('STOP','w')
    j.close()
    with self.assertRaises(Exception):d.Journal(p,'a')
 def test_full_artificial_flow_no_label_in_predictor_and_adverse_result(self):
  w=window();seen=[]
  page={'start_tick':0,'end_tick':3600,'annotations':[{'start_tick':0,'end_tick':3600,'label':'(AFIB'}],'signal':{'samples':{'values':w['X']},'continuity':{'status':'continuous'}}}
  with tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
   j=d.Journal(Path(temp)/'c','auth')
   def predictor(x):
    seen.append(x);return {'predicted_class':'N','scores':[.75,.25],'artificial':True}
   s=d.Session(ROOT,P,'auth',j,predictor,read_authority=lambda root:(P,{},'auth'),read_page=lambda *args:page,artificial=True)
   r=s.predict(w);self.assertEqual(r['predicted_class'],'N');self.assertEqual(seen,[w['X']]);self.assertEqual(r['consumed'],1)
   with self.assertRaises(Exception):s.predict(w)
   self.assertEqual(len(seen),1);j.close()
 def test_permissions_and_symlink(self):
  with tempfile.TemporaryDirectory() as temp:
   p=Path(temp)/'c';p.mkdir(mode=0o755)
   with self.assertRaises(Exception):d.Journal(p,'a')
   p.chmod(0o700);(p/'worker.lock').symlink_to(Path(temp)/'elsewhere')
   with self.assertRaises(Exception):d.Journal(p,'a')
 def test_no_go_blocks_before_predictor(self):
  with self.assertRaises(Exception):d.authority(ROOT)
  with self.assertRaises(Exception):d.FcnPredictor(ROOT,P)

class FailureTests(unittest.TestCase):
 def test_changed_authority_and_failure_stop_without_repeat(self):
  w=window()
  page={'start_tick':0,'end_tick':3600,'annotations':[{'start_tick':0,'end_tick':3600,'label':'(N'}],'signal':{'samples':{'values':w['X']},'continuity':{'status':'continuous'}}}
  with tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
   j=d.Journal(Path(temp)/'c','auth')
   def fail(x):raise RuntimeError('ARTIFICIAL_FAILURE')
   s=d.Session(ROOT,P,'auth',j,fail,read_authority=lambda root:(P,{},'changed'),read_page=lambda *args:page,artificial=True)
   with self.assertRaises(Exception):s.predict(w)
   self.assertEqual(len([e for e in j.events if e['status']=='RESERVED']),0)
   s.read_authority=lambda root:(P,{},'auth')
   with self.assertRaises(Exception):s.predict(w)
   self.assertEqual(j.events[-1]['status'],'STOP')
   with self.assertRaises(Exception):s.predict(w)
   self.assertEqual(len([e for e in j.events if e['status']=='RESERVED']),1);j.close()

if __name__=='__main__':unittest.main()
