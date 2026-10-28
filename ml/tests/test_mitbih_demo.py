"""Protected tests: no trained weights, torch, forward or real amplitudes."""
import os
import sys
import json
from pathlib import Path
import tempfile
import subprocess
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
 return dict(schema='mitbih_fcn_demo_go/1.1.0',campaign_id=P['campaign_id'],purpose=P['purpose'],approved=True,revoked=False,author='ARTIFICIAL FIXTURE',issued_at='2026-10-28T11:00:00Z',expires_at='2026-10-28T13:00:00Z',policy_sha256=PH,runtime_sha256=RH,max_forwards=4,windows=[dict(record_id=r,channel=0,start_tick=t,end_tick=t+3600) for r in ('100','203') for t in (0,3600)])
def window():
 return dict(record_id='100',channel=0,start_tick=0,end_tick=3600,generation=1,execution_id='artificial-only',X=[(i%37)/200 for i in range(3600)])
class DemoTests(unittest.TestCase):
 def test_go(self):
  d.validate_grant(grant(),PH,RH,NOW,policy=P,catalog=CAT)
  for k,v in [('approved',False),('revoked',True),('runtime_sha256','0'*64),('policy_sha256','0'*64),('purpose','scientific_freeze'),('campaign_id','issue142-real-c142-fcn42-epoch14-v1'),('expires_at','2026-10-28T12:00:00Z'),('freeze_decision','APPROVED')]:
   g=grant();g[k]=v
   with self.assertRaises(Exception):d.validate_grant(g,PH,RH,NOW,policy=P,catalog=CAT)
 def test_window(self):
  d.validate_window(window(),P,CAT)
  for k,v in [('record_id','101'),('record_id','102'),('record_id','../100'),('channel',1),('start_tick',1),('end_tick',3601),('generation',True),('X',[0]*3600),('X',[float('nan')]*3600),('expected','N')]:
   w=window();w[k]=v
   with self.assertRaises(Exception):d.validate_window(w,P,CAT)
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
   s=d.Session(ROOT,P,'auth',j,predictor,read_authority=lambda root:(P,grant(),'auth'),read_page=lambda *args:page,artificial=True)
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
   s=d.Session(ROOT,P,'auth',j,fail,read_authority=lambda root:(P,grant(),'changed'),read_page=lambda *args:page,artificial=True)
   with self.assertRaises(Exception):s.predict(w)
   self.assertEqual(len([e for e in j.events if e['status']=='RESERVED']),0)
   s.read_authority=lambda root:(P,grant(),'auth')
   with self.assertRaises(Exception):s.predict(w)
   self.assertEqual(j.events[-1]['status'],'STOP')
   with self.assertRaises(Exception):s.predict(w)
   self.assertEqual(len([e for e in j.events if e['status']=='RESERVED']),1);j.close()

class ReviewTests(unittest.TestCase):
 def session(self, directory, *, predictor=None, read_page=None, go=None):
  w=window();j=d.Journal(directory,'auth')
  default_page={'signal':{'samples':{'values':w['X']},'continuity':{'status':'continuous'}}}
  s=d.Session(ROOT,P,'auth',j,predictor or (lambda x:dict(predicted_class='N',scores=[.75,.25],artificial=True)),
    read_authority=lambda root:(P,go or grant(),'auth'),read_page=read_page or (lambda *a:default_page),artificial=True)
  self.addCleanup(j.close)
  return s,j

 def test_narrow_go_scope(self):
  mutations=[lambda g:g.pop('windows'),lambda g:g.update(max_forwards=60),lambda g:g.update(max_forwards=61),
    lambda g:g.update(max_forwards=True),lambda g:g['windows'].__setitem__(1,g['windows'][0]),
    lambda g:g['windows'][0].update(record_id='101'),lambda g:g['windows'][0].update(channel=1),
    lambda g:g['windows'][0].update(expected='N'),lambda g:g['windows'][0].update(start_tick=1),
    lambda g:g['windows'][0].update(end_tick=7200),lambda g:g['windows'][0].update(start_tick=648000,end_tick=651600),
    lambda g:g.update(schema='mitbih_fcn_demo_go/1.0.0')]
  for change in mutations:
   g=grant();change(g)
   with self.subTest(grant=g),self.assertRaises(Exception):d.validate_grant(g,PH,RH,NOW,policy=P,catalog=CAT)
  g=grant();g.update(max_forwards=1,windows=g['windows'][:1]);d.validate_grant(g,PH,RH,NOW,policy=P,catalog=CAT)

 def test_annotation_absence_or_value_never_conditions_inference(self):
  w=window();calls=[]
  for labels in (None,[None],['(N'],['(AFIB'],['(N','(AFIB'],['(AFL']):
   with self.subTest(labels=labels),tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
    def read_page(root,q,*args):
     self.assertIs(q['annotations'],False)
     return {'annotations':labels,'signal':{'samples':{'values':w['X']},'continuity':{'status':'continuous'}}}
    def predictor(x):
     calls.append(x)
     # Read persisted files at the exact artificial predictor entry.
     rows=[json.loads(line) for line in j.log.read_text().splitlines()]
     self.assertEqual(rows[-1]['status'],'RESERVED')
     self.assertEqual(json.loads(j.anchor.read_text())['head'],rows[-1]['sha256'])
     return dict(predicted_class='N',scores=[.75,.25],artificial=True)
    s,j=self.session(Path(temp)/'c',read_page=read_page,predictor=predictor)
    self.assertEqual(s.predict(w)['predicted_class'],'N');j.close()
  self.assertEqual(calls,[w['X']]*6)

 def test_scope_rejected_before_read_or_reservation(self):
  with tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
   s,j=self.session(Path(temp)/'c',read_page=lambda *a:self.fail('out of GO must not read amplitudes'))
   w=window();w.update(start_tick=7200,end_tick=10800)
   with self.assertRaisesRegex(PermissionError,'WINDOW_OUTSIDE_GO'):s.predict(w)
   self.assertEqual([e['status'] for e in j.events],['CREATED'])

 def test_four_operation_go_consumes_exactly_four_across_restart(self):
  with tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
   p=Path(temp)/'c';s,j=self.session(p);count=[]
   s.predictor=lambda x:count.append(1) or dict(predicted_class='N',scores=[.75,.25],artificial=True)
   for i,support in enumerate(grant()['windows']):
    if i==2:
     j.close();s.journal=j=d.Journal(p,'auth');self.addCleanup(j.close)
    q=window();q.update(support)
    result=s.predict(q);self.assertEqual(result['consumed'],i+1);self.assertEqual(result['max_forwards'],4)
   self.assertEqual(count,[1]*4)
   with self.assertRaisesRegex(PermissionError,'BUDGET_EXHAUSTED'):j.reserve('fifth',4)
   with self.assertRaisesRegex(PermissionError,'WINDOW_ALREADY_CONSUMED'):s.predict(window())
   self.assertEqual(count,[1]*4)

 def test_closed_and_poisoned_journal_never_reserve(self):
  with tempfile.TemporaryDirectory() as temp:
   j=d.Journal(Path(temp)/'c','auth');j.close()
   with self.assertRaisesRegex(PermissionError,'JOURNAL_UNAVAILABLE'):j.reserve('w',4)

 def test_lost_both_files_does_not_reset_budget(self):
  with tempfile.TemporaryDirectory() as temp:
   p=Path(temp)/'c';j=d.Journal(p,'auth');j.reserve('w',4);j.append('COMPLETED','w');j.close()
   (p/'events.jsonl').unlink();(p/'anchor.json').unlink()
   with self.assertRaisesRegex(PermissionError,'STATE_INCOMPLETE'):d.Journal(p,'auth')

 def test_state_machine_and_global_cap(self):
  with tempfile.TemporaryDirectory() as temp:
   p=Path(temp)/'c';j=d.Journal(p,'auth');self.addCleanup(j.close)
   for limit in (0,True,61):
    with self.assertRaisesRegex(PermissionError,'INVALID_BUDGET'):j.reserve('w',limit)
   with self.assertRaisesRegex(PermissionError,'JOURNAL_TRANSITION'):j.append('COMPLETED','w')
   for i in range(60):
    j.reserve(str(i),60);j.append('COMPLETED',str(i))
   j.close();j=d.Journal(p,'auth');self.addCleanup(j.close)
   self.assertEqual(sum(e['status']=='RESERVED' for e in j.events),60)
   with self.assertRaisesRegex(PermissionError,'BUDGET_EXHAUSTED'):j.reserve('sixty-first',60)
   with self.assertRaisesRegex(PermissionError,'WINDOW_ALREADY_CONSUMED'):j.reserve('0',60)

 def test_stop_cannot_be_overwritten(self):
  with tempfile.TemporaryDirectory() as temp:
   j=d.Journal(Path(temp)/'c','auth');self.addCleanup(j.close);j.reserve('w',4);j.append('STOP','w')
   for status in ('COMPLETED','RESERVED','CREATED'):
    with self.assertRaises(PermissionError):j.append(status,'w')

 def fail_write(self, stage):
  if stage=='replace':return patch.object(d.os,'replace',side_effect=OSError('INJECTED_REPLACE'))
  original=d.os.fsync;calls=0
  def fsync(fd):
   nonlocal calls
   calls+=1
   if calls==stage:raise OSError('INJECTED_FSYNC')
   return original(fd)
  return patch.object(d.os,'fsync',side_effect=fsync)

 def test_each_reservation_write_failure_blocks_predictor_and_restart(self):
  for stage in (1,2,'replace',3):
   with self.subTest(stage=stage),tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
    s,j=self.session(Path(temp)/'c',predictor=lambda x:self.fail('must not run after failed reservation'))
    with self.fail_write(stage),self.assertRaises(OSError):s.predict(window())
    self.assertTrue(j.poisoned)
    with self.assertRaisesRegex(PermissionError,'JOURNAL_UNAVAILABLE'):j.reserve('next',4)
    j.close()
    with self.assertRaises(Exception):d.Journal(Path(temp)/'c','auth')

 def test_each_completion_write_failure_never_reexecutes_consumed_window(self):
  for stage in (1,2,'replace',3):
   with self.subTest(stage=stage),tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
    count=[]
    s,j=self.session(Path(temp)/'c',predictor=lambda x:count.append(1) or dict(predicted_class='N',scores=[.75,.25],artificial=True))
    append=j.append
    def commit(status,key,result=None):
     if status=='COMPLETED':
      with self.fail_write(stage):return append(status,key,result)
     return append(status,key,result)
    with patch.object(j,'append',side_effect=commit),self.assertRaises(OSError):s.predict(window())
    self.assertEqual(count,[1]);self.assertTrue(j.poisoned)
    self.assertEqual(j.events[-1]['status'],'RESERVED')
    with self.assertRaises(Exception):s.predict(window())
    self.assertEqual(count,[1]);j.close()
    try:reopened=d.Journal(Path(temp)/'c','auth')
    except Exception:continue  # mismatch/incomplete => fail closed
    try:
     # rename succeeded but directory fsync failed: if durable in this run,
     # the COMPLETED reservation still counts and the same window is refused.
     self.assertEqual(sum(e['status']=='RESERVED' for e in reopened.events),1)
     with self.assertRaisesRegex(PermissionError,'WINDOW_ALREADY_CONSUMED'):reopened.reserve('100:0:0',4)
    finally:reopened.close()

 def child(self, directory, action):
  code="from rhythm.mitbih_demo import Journal; import os,sys; j=Journal(sys.argv[1],'auth'); "+action
  return subprocess.run([sys.executable,'-B','-c',code,str(directory)],env={**os.environ,'PYTHONPATH':str(ROOT/'ml/src')},capture_output=True,text=True,timeout=5)

 def test_second_process_excluded_and_crash_reservation_persisted(self):
  with tempfile.TemporaryDirectory() as temp:
   p=Path(temp)/'c';j=d.Journal(p,'auth')
   other=self.child(p,'j.reserve("other",4)');self.assertNotEqual(other.returncode,0)
   self.assertIn('BlockingIOError',other.stderr);j.close()
   crash=self.child(p,'j.reserve("crash",4); os._exit(23)');self.assertEqual(crash.returncode,23)
   rows=[json.loads(line) for line in (p/'events.jsonl').read_text().splitlines()]
   self.assertEqual(rows[-1]['status'],'RESERVED');self.assertEqual(rows[-1]['key'],'crash')
   with self.assertRaisesRegex(PermissionError,'CAMPAIGN_STOPPED'):d.Journal(p,'auth')

 def test_torn_tail_changed_authority_and_partial_anchor_fail_closed(self):
  for damage in ('tail','anchor','authority','temporary'):
   with self.subTest(damage=damage),tempfile.TemporaryDirectory() as temp:
    p=Path(temp)/'c';j=d.Journal(p,'auth');j.reserve('w',4);j.append('COMPLETED','w');j.close()
    if damage=='tail':
     with (p/'events.jsonl').open('a') as f:f.write('{"sequence":')
    elif damage=='anchor':(p/'anchor.json').unlink()
    elif damage=='temporary':(p/'anchor.new').write_text('interrupted')
    with self.assertRaises(Exception):d.Journal(p,'other' if damage=='authority' else 'auth')

 def test_authority_revoked_after_predictor_stops_without_retry(self):
  with tempfile.TemporaryDirectory() as temp,patch.object(library,'read_authority',return_value=({'catalog':CAT},{},'visual')):
   s,j=self.session(Path(temp)/'c');count=[]
   def predictor(x):
    count.append(1);s.read_authority=lambda root:(P,grant(),'changed')
    return dict(predicted_class='N',scores=[.75,.25],artificial=True)
   s.predictor=predictor
   with self.assertRaisesRegex(PermissionError,'AUTHORITY_CHANGED'):s.predict(window())
   self.assertEqual(j.events[-1]['status'],'STOP');self.assertEqual(count,[1])
   s.read_authority=lambda root:(P,grant(),'auth')
   with self.assertRaises(Exception):s.predict(window())
   self.assertEqual(count,[1])

if __name__=='__main__':unittest.main()
