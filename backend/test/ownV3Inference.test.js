// Artificial identities/weights and fake subprocesses only. No trained network loads.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {EventEmitter}=require('node:events');
const {sha256,canonical}=require('../src/research/artifactRegistry');
const {createResearchService}=require('../src/research/researchService');
const v3=require('../src/research/ownModelV3Executor');
const {validateV3Output,fsumScores}=require('../src/research/ownV3InferenceValidation');
const repoRoot=path.resolve(__dirname,'../..');
const sessionId='3'.repeat(32);
const model={id:v3.ID,version:v3.VERSION,service_revision:v3.SERVICE,kind:'own_experimental',label:'ARTIFICIAL V3',
  authorized:true,loaded:true,available:true,hash:'a'.repeat(64),ensemble_sha256:'a'.repeat(64),manifest_sha256:'b'.repeat(64),
  campaign_id:v3.CAMPAIGN,preparation_ref:'ARTIFICIAL',preparation_sha256:'c'.repeat(64),decision_policy_id:'ARTIFICIAL V3',
  decision_policy_sha256:'d'.repeat(64),decision_tau:v3.TAU,members:[42,43,44].map((seed,i)=>({configuration:'C1',seed,epoch:[6,5,13][i],checkpoint_sha256:String(i+1).repeat(64)}))};
async function windowFixture(){const{createEcgIngestion}=await import('../../frontend/src/lib/ecgIngestion.js');
  return createEcgIngestion({sourceId:'fabricated-source'}).ingestMessage({type:'ecg_batch',device_id:'FABRICATED',session_id:'fixture',samples:Array.from({length:2001},(_,i)=>({
    sample_index:i,time_ms:i*5,value:500+30*Math.sin(i/10),source:'A0',lead:'unknown',acquisition_sampling_rate_hz:200}))}).windows[0];}
function request(window){return{request_id:'artificial-web-request',generation:1,model_id:v3.ID,session_id:sessionId,
  ...Object.fromEntries(['decision_policy_id','decision_policy_sha256','service_revision','preparation_sha256','manifest_sha256','ensemble_sha256'].map(key=>[key,model[key]])),window};}
function output(window){const tensor='e'.repeat(64),binding=Object.fromEntries(['execution_id','window_id','source_ref','signal_epoch_id','clock_id','channel_ref',
  'start_tick','end_tick','window_policy_ref','temporal_policy_ref'].map(key=>[key,window[key]]));
  return{status:'COMPLETED',model_id:v3.ID,model_version:v3.VERSION,service_revision:v3.SERVICE,campaign_id:v3.CAMPAIGN,
    ensemble_sha256:model.hash,manifest_sha256:model.manifest_sha256,decision_policy_id:model.decision_policy_id,decision_policy_sha256:model.decision_policy_sha256,
    preparation_ref:model.preparation_ref,preparation_sha256:model.preparation_sha256,session_id:sessionId,request_id:'4'.repeat(32),operation_id:'5'.repeat(32),binding,
    tensor_sha256:tensor,preparation:{tensor_sha256:tensor,raw_preserved:true},route:'web',device:'cpu',precision:'float32',batch:1,threads:4,
    model_state_unchanged:true,clinical_confidence:false,class_order:['N','AFIB'],member_forwards:3,
    members:model.members.map(m=>({...m,tensor_sha256:tensor,logits:[Math.log(3),0],scores:[.75,.25]})),ensemble_score:.25,scores:[.75,.25],predicted_class:'AFIB',
    decision_certificate:{rule:'math_fsum_cpu_afib_scores_mean3_strict_gt',member_seeds:[42,43,44],score:.25,tau:v3.TAU,tie:'N',predicted_class:'AFIB'}};}
function scope(window){return{source_type:window.identity.source_type,...Object.fromEntries(['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id','start_tick','end_tick'].map(key=>[key,window[key]])),ticks_per_second:window.timebase.ticks_per_second};}
function fakeExecutor(window,{makeOutput=()=>output(window)}={}){let calls=0;return{capabilities:()=>model,close(){},load:async()=>{},
  execute:async(w,options)=>{calls++;assert.equal(w.expected,undefined);assert.equal(w.annotations,undefined);assert.equal(options.session_id,sessionId);return makeOutput(w);},
  startSession:async s=>({session_id:sessionId,status:'ACTIVE',scope:s,member_forwards:0,operations:0}),stopSession:async()=>({session_id:sessionId,status:'STOPPED'}),get calls(){return calls;}};}

test('v3 service sends RAW once, strips reference and preserves own combined-score identity without logits',async()=>{
  const w=await windowFixture(),own=fakeExecutor(w),service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});
  w.expected={class:'N'};w.annotations=[];const before=JSON.stringify(w);
  try{const result=await service.infer(request(w));assert.equal(result.result.status,'available');assert.equal(result.result.predicted_class,'AFIB');
    assert.equal(result.result.session_id,sessionId);assert.equal(result.result.execution_evidence.logits,undefined);assert.equal(result.model_hash,model.ensemble_sha256);assert.equal(own.calls,1);
    assert.equal(JSON.stringify(w),before);
    const started=await service.startSession({model_id:v3.ID,scope:scope(w)});assert.equal(started.session.session_id,sessionId);
    assert.equal((await service.stopSession({model_id:v3.ID,session_id:sessionId,reason:'pause'})).session.status,'STOPPED');
  }finally{service.close();}
});
test('v3 request identity, missing session, test source and RAW mismatch reject before any member',async()=>{
  const w=await windowFixture(),own=fakeExecutor(w),service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});
  try{for(const key of ['session_id','decision_policy_id','decision_policy_sha256','service_revision','preparation_sha256','manifest_sha256','ensemble_sha256']){
    const r=request(w);delete r[key];await assert.rejects(service.infer(r));}
    for(const change of [x=>x.X[0]++,x=>{x.identity.source_type='annotated_reference';x.identity.record_id='101';},x=>x.decision_time--]){
      const copy=structuredClone(w);change(copy);await assert.rejects(service.infer(request(copy)));}
    assert.equal(own.calls,0);
  }finally{service.close();}
});
test('v3 rejects malformed/member/partial/identity/tensor/state corruption and never falls back to N',async()=>{
  const w=await windowFixture();
  for(const modify of [r=>r.status='FAILED',r=>r.members.pop(),r=>r.members.reverse(),r=>r.logits=[0,1],r=>r.checkpoint_sha256=model.hash,
    r=>r.members[0].scores=[NaN,.25],r=>r.members[1].checkpoint_sha256='f'.repeat(64),r=>r.members[2].tensor_sha256='f'.repeat(64),
    r=>r.ensemble_score=.3,r=>r.member_forwards=2,r=>r.decision_certificate.score=.4,r=>r.decision_certificate.predicted_class='N',
    r=>r.decision_certificate.tau=.2153,r=>r.binding.end_tick++,r=>r.model_state_unchanged=false,r=>r.session_id='6'.repeat(32),r=>r.manifest_sha256='0'.repeat(64)]){
    const bad=output(w);modify(bad);assert.throws(()=>validateV3Output(bad,model,w,sessionId),/own_v3_worker_output_invalid/);
  }
  const unavailable={...output(w),status:'UNAVAILABLE',reason:'member_failed',predicted_class:null,scores:null,ensemble_score:null,member_forwards:1};
  assert.equal(validateV3Output(unavailable,model,w,sessionId).status,'UNAVAILABLE');
  unavailable.predicted_class='N';assert.throws(()=>validateV3Output(unavailable,model,w,sessionId));
});
test('positive binary64 score sum rounds once, including subnormal and one-ULP examples',()=>{
  assert.equal(fsumScores([1,2**-53,2**-53]),1+2**-52);
  assert.equal(fsumScores([1,2**-53,0]),1);
  assert.equal(fsumScores([Number.MIN_VALUE,Number.MIN_VALUE,Number.MIN_VALUE]),3*Number.MIN_VALUE);
  assert.equal(fsumScores([0,0,0]),0);
  for(const scores of [[.1,.2],[NaN,.1,.2],[Infinity,0,0],[-1,0,0],[2,0,0]])assert.throws(()=>fsumScores(scores));
});
test('scope derives per-source limits, permits full recording/new session and rejects reserved/unbounded input',async()=>{
  const w=await windowFixture(),s=scope(w),now=1000;
  const normal=v3.normalizeScope({...s,source_type:'capture_replay',end_tick:30*60*1000},{now});
  assert.equal(normal.max_windows,180);assert.equal(normal.expires_at_unix_ms,now+86400000);
  const live=v3.normalizeScope({...s,end_tick:s.start_tick+1800*s.ticks_per_second},{now});assert.equal(live.max_windows,180);
  for(const change of [x=>x.end_tick=Infinity,x=>x.max_windows=999,x=>x.end_tick=x.start_tick+1801*x.ticks_per_second,
    x=>x.record_id=null,x=>{x.source_type='annotated_reference';x.record_id='101';}]){const bad=structuredClone(s);change(bad);assert.throws(()=>v3.normalizeScope(bad));}
});
function write(root,name,bytes){const file=path.join(root,name);fs.mkdirSync(path.dirname(file),{recursive:true});fs.writeFileSync(file,bytes);return sha256(bytes);}
function artifact(root){
  const implementation=Object.fromEntries(['own_model','own_preparation','own_preparation_v2','own_worker','own_ensemble_v3','own_decision_v2','own_worker_v3','own_sessions_v3','own_export_v3'].map(n=>{
    const name=`ml/src/rhythm/${n}.py`;return[name,write(root,name,'ARTIFICIAL '+n)];}));
  const members=[42,43,44].map((seed,i)=>{const checkpoint_path=`ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed${seed}/checkpoint.pt`;
    return{configuration:'C1',seed,epoch:[6,5,13][i],checkpoint_path,checkpoint_sha256:write(root,checkpoint_path,'ARTIFICIAL NOT TORCH '+seed)};});
  const preparation={version:'ARTIFICIAL',sha256:'e'.repeat(64)},ensemble={model_id:v3.ID,model_version:v3.VERSION,service_revision:v3.SERVICE,members,preparation};
  const ensemble_sha256=sha256(canonical(ensemble)),policy={schema:'own_nafib_runtime_policy/3.0.0',policy_id:'own-nafib-c1-mean3-v3/local-academic/20261030',sha256:'a'.repeat(64),
    service_revision:v3.SERVICE,ensemble_sha256,preparation_sha256:preparation.sha256,formula:v3.FORMULA,class_order:['N','AFIB'],member_seeds:[42,43,44],tau:v3.TAU,tau_hex:v3.TAU_HEX,comparison:'>',tie:'N'};
  const policyPath=`${v3.DIRECTORY}/decision-policy.json`,policyHash=write(root,policyPath,JSON.stringify(policy));
  const protocol={model_id:'own-nafib-c1-mean3-fp-v3',formula:v3.FORMULA,preparation,class_order:['N','AFIB'],members};
  const manifest={schema:'own_nafib_selected/3.0.0',...ensemble,campaign_id:v3.CAMPAIGN,ensemble_sha256,authorized:true,experimental:true,clinical_validated:false,
    test_executed:false,device_efficacy:'NOT_EVALUABLE',scientific_freeze:'FREEZE_BLOCKED',academic_D02:'PENDING_ACADEMIC_SCOPE_RESOLUTION',source_profiles:['mitbih_mlii','device_adc'],implementation,
    scientific_origin:{protocol_path:v3.SCIENTIFIC_PROTOCOL,protocol_sha256:write(root,v3.SCIENTIFIC_PROTOCOL,JSON.stringify(protocol)),candidate_id:'own-nafib-c1-mean3-fp-v3',status:'FP_TARGET_NOT_MET',selected_policy:null},
    checkpoint_origin:{campaign_id:'own-nafib-20261030-v1',config_sha256:write(root,'ml/configs/rhythm_v1/own_nafib_20261030_v1.json','ARTIFICIAL ORIGINAL CONFIG'),implementation:Object.fromEntries(['own_model','own_preparation'].map(n=>[`ml/src/rhythm/${n}.py`,implementation[`ml/src/rhythm/${n}.py`]]))},
    decision_policy:{path:policyPath,id:policy.policy_id,sha256:policy.sha256,artifact_sha256:policyHash}};
  write(root,v3.DEFAULT_MANIFEST,JSON.stringify(manifest));return manifest;
}
function fakeWorker(root){const child=new EventEmitter();child.stdout=new EventEmitter();child.stdin=new EventEmitter();child.stderr={resume(){}};child.writes=[];child.callbacks=[];child.killed=false;
  child.stdin.write=(data,callback)=>{const input=JSON.parse(data);child.writes.push(input);child.callbacks.push(callback);if(input.op==='start_session')fs.mkdirSync(path.join(root,v3.SESSION_DIRECTORY,input.session_id),{recursive:true});};
  child.kill=()=>{child.killed=true;};child.answer=result=>child.stdout.emit('data',JSON.stringify({ok:true,result})+'\n');return child;}
async function load(executor,workers){const loading=executor.load();workers.at(-1).answer({model_id:v3.ID,loaded:true,forwards:0,members_loaded:3});await loading;}
async function start(executor,worker,s){const promise=executor.startSession(s),input=worker.writes.at(-1);worker.answer({session_id:input.session_id,status:'ACTIVE',scope:input.scope,member_forwards:0,operations:0});return promise;}
test('v3 artifact rejects scientific promotion, reordered/missing member, rounded cutoff, altered bytes',t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v3-artificial-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));const original=artifact(root);
  assert.equal(v3.selectedArtifactV3(root).manifest.members.length,3);
  for(const change of [m=>m.members.reverse(),m=>m.members.pop(),m=>m.scientific_origin.status='PASS',m=>m.scientific_origin.selected_policy={},m=>m.scientific_freeze='APPROVED',m=>m.test_executed=true]){
    const m=structuredClone(original);change(m);write(root,v3.DEFAULT_MANIFEST,JSON.stringify(m));assert.throws(()=>v3.selectedArtifactV3(root));}
  write(root,v3.DEFAULT_MANIFEST,JSON.stringify(original));write(root,original.members[0].checkpoint_path,'MUTATED');assert.throws(()=>v3.selectedArtifactV3(root),/own_v3_checkpoint_changed/);
});
test('v3 load and capabilities do not classify; STOP during member preserves session, discards late result and allows new session',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v3-artificial-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifact(root);
  const workers=[],executor=v3.createOwnModelV3Executor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker(root);workers.push(child);return child;}});t.after(()=>executor.close());
  assert.equal(executor.capabilities().loaded,false);assert.equal(workers.length,0);await load(executor,workers);assert.deepEqual(workers[0].writes.map(r=>r.op),['load']);
  const w=await windowFixture(),first=await start(executor,workers[0],scope(w)),abort=new AbortController();
  const cancelled=assert.rejects(executor.execute(w,{session_id:first.session_id,signal:abort.signal}),/own_v3_cancelled/);abort.abort();
  assert.equal(fs.existsSync(path.join(root,v3.SESSION_DIRECTORY,first.session_id,'STOP')),true);
  workers[0].answer(output(w));await cancelled;assert.equal(executor.capabilities().session.status,'STOPPED');
  const next=await start(executor,workers[0],scope(w));assert.notEqual(next.session_id,first.session_id);assert.equal(fs.existsSync(path.join(root,v3.SESSION_DIRECTORY,first.session_id,'STOP')),true);
  assert.equal(workers[0].writes.filter(r=>r.op==='predict').length,1);
});
test('v3 rejects false load ACK and STOP created during load, with no inference',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v3-artificial-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifact(root);
  const workers=[],executor=v3.createOwnModelV3Executor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker(root);workers.push(child);return child;}});t.after(()=>executor.close());
  const bad=assert.rejects(executor.load(),/own_v3_load_response/);workers[0].answer({loaded:true,forwards:0,members_loaded:2});await bad;
  const revoked=assert.rejects(executor.load(),/own_v3_stopped/);write(root,`${v3.SESSION_DIRECTORY}/STOP`,'ARTIFICIAL STOP');workers[1].answer({model_id:v3.ID,loaded:true,forwards:0,members_loaded:3});await revoked;
  assert.equal(workers[1].killed,true);assert.equal(workers.reduce((n,w)=>n+w.writes.filter(r=>r.op==='predict').length,0),0);
});

test('explicit new v3 session stops the previous ACTIVE session without reusing or erasing it',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v3-artificial-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifact(root);
  const workers=[],executor=v3.createOwnModelV3Executor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker(root);workers.push(child);return child;}});t.after(()=>executor.close());
  await load(executor,workers);const w=await windowFixture(),first=await start(executor,workers[0],scope(w));
  const next=executor.startSession(scope(w));assert.equal(workers[0].writes.at(-1).op,'stop_session');
  workers[0].answer({...first,status:'STOPPED'});await new Promise(resolve=>setImmediate(resolve));
  const message=workers[0].writes.at(-1);assert.equal(message.op,'start_session');assert.notEqual(message.session_id,first.session_id);
  workers[0].answer({session_id:message.session_id,status:'ACTIVE',scope:message.scope,member_forwards:0,operations:0});
  const second=await next;assert.equal(executor.capabilities().session.session_id,second.session_id);
  assert.equal(fs.existsSync(path.join(root,v3.SESSION_DIRECTORY,first.session_id,'STOP')),true);
  assert.equal(workers[0].writes.filter(r=>r.op==='predict').length,0);
});
test('cancel during session creation stops its eventual durable session and never classifies',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v3-artificial-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifact(root);
  const workers=[],executor=v3.createOwnModelV3Executor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker(root);workers.push(child);return child;}});t.after(()=>executor.close());
  await load(executor,workers);const w=await windowFixture(),abort=new AbortController();
  const cancelled=assert.rejects(executor.startSession(scope(w),{signal:abort.signal}),/own_v3_cancelled/);
  const message=workers[0].writes.at(-1);abort.abort();workers[0].answer({session_id:message.session_id,status:'ACTIVE',scope:message.scope,member_forwards:0,operations:0});
  await new Promise(resolve=>setImmediate(resolve));assert.equal(workers[0].writes.at(-1).op,'stop_session');
  workers[0].answer({session_id:message.session_id,status:'STOPPED',scope:message.scope,member_forwards:0,operations:0});await cancelled;
  assert.equal(executor.capabilities().session.status,'STOPPED');assert.equal(fs.existsSync(path.join(root,v3.SESSION_DIRECTORY,message.session_id,'STOP')),true);
  assert.equal(workers[0].writes.filter(r=>r.op==='predict').length,0);
});

// E1 preparation lifecycle: fake workers and artificial files, never real weights.
function preparationFixture(t,options={}){
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v3-preparation-artificial-'));
  const manifest=artifact(root),workers=[];
  const executor=v3.createOwnModelV3Executor({repoRoot:root,...options,spawnWorker:()=>{const child=fakeWorker(root);workers.push(child);return child;}});
  t.after(()=>{executor.close();fs.rmSync(root,{recursive:true,force:true});});
  return{root,manifest,workers,executor};
}
const readyAck=()=>({model_id:v3.ID,loaded:true,forwards:0,members_loaded:3});
test('E1 shared cold load exposes PREPARING, isolates a cancelled caller and reuses the verified resident',async t=>{
  const{executor,workers}=preparationFixture(t),abort=new AbortController();
  assert.equal(executor.capabilities().preparation_state,'NOT_PREPARED');assert.equal(workers.length,0);
  const first=assert.rejects(executor.load({signal:abort.signal}),/own_v3_cancelled/),second=executor.load();
  assert.equal(executor.capabilities().preparation_state,'PREPARING');assert.equal(executor.capabilities().loaded,false);
  assert.equal(workers.length,1);assert.equal(workers[0].writes.length,1);
  abort.abort();await first;assert.equal(workers[0].killed,false);
  workers[0].answer(readyAck());assert.equal((await second).preparation_state,'READY');
  assert.equal((await executor.load()).preparation_state,'READY');assert.equal(executor.capabilities().session,null);
  assert.deepEqual(workers[0].writes.map(row=>row.op),['load']);assert.equal(workers.length,1);
});
test('E1 preparation with no remaining waiters completes without another load, classification or session',async t=>{
  const{executor,workers}=preparationFixture(t),abort=new AbortController();
  const abandoned=assert.rejects(executor.load({signal:abort.signal}),/own_v3_cancelled/);abort.abort();await abandoned;
  assert.equal(executor.capabilities().preparation_state,'PREPARING');assert.equal(workers[0].killed,false);
  workers[0].answer(readyAck());await new Promise(resolve=>setImmediate(resolve));
  assert.equal(executor.capabilities().preparation_state,'READY');await executor.load();
  assert.deepEqual(workers[0].writes.map(row=>row.op),['load']);assert.equal(executor.capabilities().session,null);
});
test('E1 cancellation before preparation starts neither loads a worker nor changes availability',async t=>{
  const{executor,workers}=preparationFixture(t),abort=new AbortController();abort.abort();
  await assert.rejects(executor.load({signal:abort.signal}),/own_v3_cancelled/);
  assert.equal(workers.length,0);assert.equal(executor.capabilities().preparation_state,'NOT_PREPARED');
});
test('E1 false model identity, partial members and load forwards reject READY and permit an explicit retry',async t=>{
  const{executor,workers}=preparationFixture(t);
  for(const ack of [{...readyAck(),model_id:'different-model'}, {...readyAck(),model_id:undefined}, {...readyAck(),members_loaded:2}, {...readyAck(),forwards:1}]){
    const rejected=assert.rejects(executor.load(),/own_v3_load_response/);workers.at(-1).answer(ack);await rejected;
    const state=executor.capabilities();assert.equal(state.loaded,false);assert.equal(state.preparation_state,'ERROR');
    assert.equal(state.preparation_error,'own_v3_load_response');assert.equal(workers.at(-1).killed,true);
  }
  const retry=executor.load();workers.at(-1).answer(readyAck());assert.equal((await retry).preparation_state,'READY');
  assert.equal(executor.capabilities().preparation_error,null);assert.equal(workers.flatMap(w=>w.writes).some(w=>w.op!=='load'),false);
});
test('E1 worker timeout rejects all load waiters, accepts retry and ignores dead generation callbacks',async t=>{
  const{executor,workers}=preparationFixture(t,{rpcTimeoutMs:25});
  const first=assert.rejects(executor.load(),/own_v3_worker_timeout/),second=assert.rejects(executor.load(),/own_v3_worker_timeout/);
  await Promise.all([first,second]);assert.equal(workers.length,1);assert.equal(workers[0].killed,true);
  assert.equal(executor.capabilities().preparation_state,'ERROR');assert.equal(executor.capabilities().preparation_error,'own_v3_worker_timeout');
  const retry=executor.load(),current=workers[1];
  workers[0].answer(readyAck());workers[0].emit('exit',0);workers[0].emit('error',new Error('old-worker'));workers[0].callbacks[0](new Error('old-write'));
  assert.equal(current.killed,false);assert.equal(executor.capabilities().preparation_state,'PREPARING');
  current.answer(readyAck());assert.equal((await retry).preparation_state,'READY');
});
test('E1 immediate close/retry prevents the old rejected preparation from closing its replacement',async t=>{
  const{executor,workers}=preparationFixture(t);
  const first=assert.rejects(executor.load(),/own_v3_worker_closed/);executor.close();
  const retry=executor.load();workers[0].answer(readyAck());await first;
  assert.equal(workers[1].killed,false);assert.equal(executor.capabilities().preparation_state,'PREPARING');
  workers[1].answer(readyAck());await retry;assert.equal(executor.capabilities().preparation_state,'READY');
});
test('E1 worker exit invalidates readiness and remains recoverable without a classification',async t=>{
  const{executor,workers}=preparationFixture(t);await load(executor,workers);workers[0].emit('exit',1);
  assert.equal(executor.capabilities().loaded,false);assert.equal(executor.capabilities().preparation_state,'ERROR');
  const retry=executor.load();workers[1].answer(readyAck());await retry;
  assert.equal(executor.capabilities().preparation_state,'READY');assert.equal(workers.flatMap(w=>w.writes).some(w=>w.op!=='load'),false);
});
test('E1 recovery between windows prepares the resident without reviving its stopped session or removing durable STOP',async t=>{
  const{executor,workers,root}=preparationFixture(t);await load(executor,workers);
  const w=await windowFixture(),active=await start(executor,workers[0],scope(w));
  // Only fabricated RPC output: establish a completed window, then lose the
  // fake worker while the session is ACTIVE and no request is in flight.
  const completed={...active,member_forwards:3,operations:1};
  const prediction=executor.execute(w,{session_id:active.session_id});
  workers[0].answer({...output(w),session:completed});await prediction;
  assert.equal(executor.capabilities().state,'SESSION_ACTIVE');
  workers[0].emit('exit',1);
  const stopped={...completed,status:'STOPPED'},lost=executor.capabilities();
  assert.equal(lost.loaded,false);assert.equal(lost.preparation_state,'ERROR');
  assert.equal(lost.preparation_error,'own_v3_worker_closed');assert.deepEqual(lost.session,stopped);
  const stopPath=path.join(root,v3.SESSION_DIRECTORY,active.session_id,'STOP');
  const durableStop=fs.readFileSync(stopPath,'utf8'),stopInode=fs.statSync(stopPath).ino;
  assert.equal(durableStop,'Stopped by local application\n');
  const retry=executor.load();
  assert.equal(executor.capabilities().preparation_state,'PREPARING');
  assert.deepEqual(executor.capabilities().session,stopped);
  workers[1].answer(readyAck());const recovered=await retry;
  assert.equal(recovered.loaded,true);assert.equal(recovered.preparation_state,'READY');
  assert.equal(recovered.state,'SESSION_REQUIRED');assert.deepEqual(recovered.session,stopped);
  assert.deepEqual((await executor.load()).session,stopped);
  assert.equal(fs.readFileSync(stopPath,'utf8'),durableStop);assert.equal(fs.statSync(stopPath).ino,stopInode);
  assert.equal(workers.length,2);
  assert.deepEqual(workers.map(worker=>worker.writes.map(message=>message.op)),[['load','start_session','predict'],['load']]);
});
test('E1 hot preparation during prediction preserves the active session and its existing counters',async t=>{
  const{executor,workers}=preparationFixture(t);await load(executor,workers);
  const w=await windowFixture(),active=await start(executor,workers[0],scope(w));
  const prediction=executor.execute(w,{session_id:active.session_id});
  assert.equal(executor.capabilities().state,'BUSY');assert.equal(executor.capabilities().preparation_state,'READY');
  const reused=await Promise.all([executor.load(),executor.load()]);assert.equal(workers.length,1);
  assert.equal(reused.every(c=>c.preparation_state==='READY'&&c.session.session_id===active.session_id&&c.session.status==='ACTIVE'),true);
  workers[0].answer({...output(w),session:{...active,member_forwards:3,operations:1}});await prediction;
  const after=await executor.load();assert.equal(after.session.member_forwards,3);assert.equal(after.session.operations,1);
  assert.deepEqual(workers[0].writes.map(r=>r.op),['load','start_session','predict']);
});
test('E1 changed manifest cannot share an old preparation or become READY through its late ACK',async t=>{
  const{executor,workers,root,manifest}=preparationFixture(t);
  const first=assert.rejects(executor.load(),/own_v3_authority_changed/);
  write(root,v3.DEFAULT_MANIFEST,JSON.stringify({...manifest,artificial_revision:2}));
  assert.equal(executor.capabilities().preparation_state,'ERROR');assert.equal(executor.capabilities().loaded,false);
  await assert.rejects(executor.load(),/own_v3_preparation_identity_conflict/);assert.equal(workers.length,1);
  workers[0].answer(readyAck());await first;assert.equal(workers[0].killed,true);
  const retry=executor.load();workers[1].answer(readyAck());await retry;
  assert.equal(executor.capabilities().preparation_state,'READY');assert.equal(workers[1].writes[0].manifest_sha256,executor.capabilities().manifest_sha256);
});
test('E1 changed package during a session reports a conflict without silently replacing or stopping it',async t=>{
  const{executor,workers,root,manifest}=preparationFixture(t);await load(executor,workers);
  const w=await windowFixture(),active=await start(executor,workers[0],scope(w));
  write(root,v3.DEFAULT_MANIFEST,JSON.stringify({...manifest,artificial_revision:2}));
  const state=executor.capabilities();assert.equal(state.loaded,false);assert.equal(state.preparation_state,'ERROR');
  await assert.rejects(executor.load(),/own_v3_preparation_identity_conflict/);assert.equal(workers.length,1);
  assert.equal(workers[0].killed,false);assert.equal(executor.capabilities().session.status,'ACTIVE');
  assert.equal(fs.existsSync(path.join(root,v3.SESSION_DIRECTORY,active.session_id,'STOP')),false);
  const stopped=executor.stopSession(active.session_id);workers[0].answer({...active,status:'STOPPED'});await stopped;
  const retry=executor.load();workers[1].answer(readyAck());await retry;assert.equal(executor.capabilities().preparation_state,'READY');
  assert.equal(executor.capabilities().session.session_id,active.session_id);assert.equal(executor.capabilities().session.status,'STOPPED');
});
test('E1 missing weights fail before spawning and an explicit retry after restoration can prepare',async t=>{
  const{executor,workers,root,manifest}=preparationFixture(t),file=path.join(root,manifest.members[0].checkpoint_path),bytes=fs.readFileSync(file);
  fs.unlinkSync(file);assert.equal(executor.capabilities().preparation_state,'ERROR');
  await assert.rejects(executor.load());assert.equal(workers.length,0);assert.equal(executor.capabilities().loaded,false);
  fs.writeFileSync(file,bytes);const retry=executor.load();workers[0].answer(readyAck());await retry;
  assert.equal(executor.capabilities().preparation_state,'READY');assert.deepEqual(workers[0].writes.map(r=>r.op),['load']);
});
test('E1 service capabilities declares the operational initial model without automatically loading it',()=>{
  let loads=0;const own={...fakeExecutor(),load:async()=>{loads++;}};
  const service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});
  try{assert.equal(service.capabilities().default_model_id,v3.ID);assert.equal(loads,0);}finally{service.close();}
});
test('E1 missing Python environment and worker rejection keep ERROR without poisoning a subsequent retry',async t=>{
  const{executor,workers}=preparationFixture(t);
  const missing=assert.rejects(executor.load(),/own_v3_environment_unavailable/);
  workers[0].emit('error',Object.assign(new Error('missing artificial Python'),{code:'ENOENT'}));await missing;
  assert.equal(executor.capabilities().preparation_error,'own_v3_environment_unavailable');
  const failed=assert.rejects(executor.load(),/own_v3_checkpoint_changed/);
  workers[1].stdout.emit('data',JSON.stringify({ok:false,error:'own_v3_checkpoint_changed'})+'\n');await failed;
  assert.equal(executor.capabilities().preparation_error,'own_v3_checkpoint_changed');assert.equal(workers[1].killed,true);
  const retry=executor.load();workers[2].answer(readyAck());await retry;
  assert.equal(executor.capabilities().preparation_state,'READY');assert.deepEqual(workers.flatMap(w=>w.writes).map(w=>w.op),['load','load','load']);
});

// E4-B timing extends the runtime, never the trained preparation or decision.
const temporal=require('../src/research/v3TemporalPolicy');
const overlapRef=temporal.contract.policies.find(p=>p.stride_seconds===5).ref;
function withRuntime(t){const fixture=preparationFixture(t);
  for(const name of temporal.RUNTIME_FILES)write(fixture.root,name,name==='shared/v3TemporalPolicies.json'?fs.readFileSync(path.join(repoRoot,name)):'ARTIFICIAL TEMPORAL CODE '+name);
  fixture.runtime=temporal.runtimeIdentity(fixture.root);return fixture;}
function runtimeEvidence(runtime){return{temporal_runtime_revision:runtime.revision,temporal_runtime_sha256:runtime.sha256,temporal_contract_sha256:runtime.contract_sha256};}
async function loadRuntime(fixture){const loading=fixture.executor.load();fixture.workers.at(-1).answer({...readyAck(),...runtimeEvidence(fixture.runtime)});return loading;}
function cadenceWindow(window,ref=overlapRef,start=window.start_tick){const w=structuredClone(window),offset=start-w.start_tick;
  w.start_tick=start;w.end_tick+=offset;w.decision_time=w.end_tick;w.temporal_policy_ref=ref;
  w.samples.time_ticks=w.samples.time_ticks.map(t=>t+offset);
  w.window_policy.temporal_policy_ref=ref;w.window_policy.stride_ticks=temporal.policyFor(ref).stride_seconds*w.timebase.ticks_per_second;
  const{ref:_ref,sha256:_hash,...content}=w.window_policy,hash=sha256(canonical(content));
  w.window_policy.sha256=hash;w.window_policy.ref=`${content.window_policy_id}/${content.revision}/sha256:${hash}`;
  w.window_policy_ref=w.window_policy.ref;w.window_id+=':'+ref+':'+start;return w;}
function timingScope(window,end=window.end_tick,ref=overlapRef){return{...scope(window),end_tick:end,temporal_policy_ref:ref,grid_origin_tick:window.timebase.grid_origin_tick};}

test('E4-B exact eligible budgets preserve legacy ceil and original zero grid for all E2 ranges',()=>{
  const base={source_type:'annotated_reference',source_ref:'mitbih_original/1.0.0/100',record_id:'100',signal_epoch_id:'epoch',clock_id:'clock',channel_ref:'MLII',execution_id:'run',ticks_per_second:360};
  for(const[start,end,count10,count5]of[[10,50,4,7],[1120,1160,4,7],[450,550,10,19],[11,51,3,6],[0,25,2,4]]){
    for(const[ref,count]of[[temporal.contract.default_ref,count10],[overlapRef,count5]]){
      const normalized=v3.normalizeScope({...base,start_tick:start*360,end_tick:end*360,temporal_policy_ref:ref,grid_origin_tick:0});
      assert.equal(normalized.max_windows,count);assert.equal(normalized.grid_origin_tick,0);assert.equal(normalized.temporal_policy_ref,ref);
    }
  }
  assert.equal(v3.normalizeScope({...base,start_tick:11*360,end_tick:51*360}).max_windows,4);
});
test('E4-B scope rejects partial, unsupported, reanchored and empty timing contracts',()=>{
  const base={source_type:'annotated_reference',source_ref:'mitbih_original/1.0.0/100',record_id:'100',signal_epoch_id:'epoch',clock_id:'clock',channel_ref:'MLII',execution_id:'run',ticks_per_second:360,start_tick:360,end_tick:3960,temporal_policy_ref:overlapRef,grid_origin_tick:0};
  for(const modify of [s=>delete s.temporal_policy_ref,s=>delete s.grid_origin_tick,s=>s.temporal_policy_ref='unsupported',s=>s.grid_origin_tick=360,s=>s.grid_origin_tick=-1,s=>s.ticks_per_second=1000]){
    const s=structuredClone(base);modify(s);assert.throws(()=>v3.normalizeScope(s));
  }
  assert.throws(()=>v3.normalizeScope(base),/own_v3_scope_no_eligible_windows/);
});
test('E4-B live keeps 1800 second scope and exact overlapping budget instead of doubling a historic quota',async()=>{
  const w=await windowFixture(),s={...timingScope(w,1800000),source_type:'live'};
  assert.equal(v3.normalizeScope(s).max_windows,359);
  assert.equal(v3.normalizeScope({...s,start_tick:1000}).max_windows,358);
  assert.throws(()=>v3.normalizeScope({...s,end_tick:1800001}),/own_v3_scope_duration/);
});
test('E4-B capabilities acknowledge per-source timing only with the complete checked runtime',async t=>{
  const fixture=withRuntime(t),{executor,workers,runtime}=fixture;
  const capabilities=executor.capabilities();assert.deepEqual(capabilities.temporal_policies,temporal.contract.policies);
  for(const type of ['annotated_reference','capture_replay','live'])assert.deepEqual(capabilities.temporal_policy_sources[type],temporal.contract.policies.map(p=>p.ref));
  await loadRuntime(fixture);const message=workers[0].writes[0];
  assert.deepEqual(message.runtime_implementation,runtime.implementation);assert.equal(executor.capabilities().loaded,true);
  assert.deepEqual(workers[0].writes.map(r=>r.op),['load']);
});
test('E4-B legacy installations keep 10/10 and reject an overlapping session without spawning a replacement',async t=>{
  const fixture=preparationFixture(t),{executor,workers}=fixture;await load(executor,workers);
  assert.equal(executor.capabilities().temporal_runtime_revision,null);assert.deepEqual(executor.capabilities().temporal_policies,[temporal.policyFor(temporal.contract.default_ref)]);
  const w=await windowFixture();await assert.rejects(executor.startSession(timingScope(w,30000)),/own_v3_temporal_runtime_required/);
  assert.deepEqual(workers[0].writes.map(r=>r.op),['load']);
});
test('E4-B incomplete or false runtime ACK cannot publish READY or classify',async t=>{
  const fixture=withRuntime(t),{executor,workers,runtime}=fixture;
  for(const change of [r=>delete r.temporal_runtime_sha256,r=>r.temporal_contract_sha256='0'.repeat(64),r=>r.temporal_runtime_revision='wrong']){
    const loading=assert.rejects(executor.load(),/own_v3_temporal_runtime_response/),ack={...readyAck(),...runtimeEvidence(runtime)};change(ack);workers.at(-1).answer(ack);await loading;
    assert.equal(executor.capabilities().loaded,false);
  }
  assert.equal(workers.flatMap(w=>w.writes).some(w=>w.op==='predict'),false);
});
test('E4-B temporal runtime changes invalidate readiness and preserve E1 stopped-session recovery',async t=>{
  const fixture=withRuntime(t),{executor,workers,root}=fixture;await loadRuntime(fixture);
  const w=await windowFixture(),active=await start(executor,workers[0],timingScope(w,30000));
  const stopPath=path.join(root,v3.SESSION_DIRECTORY,active.session_id,'STOP');
  workers[0].emit('exit',1);assert.equal(fs.existsSync(stopPath),true);
  write(root,temporal.RUNTIME_FILES[0],'ARTIFICIAL NEW TEMPORAL VERSION');fixture.runtime=temporal.runtimeIdentity(root);
  await loadRuntime(fixture);assert.equal(executor.capabilities().session.status,'STOPPED');
  assert.equal(executor.capabilities().session.scope.temporal_policy_ref,overlapRef);assert.equal(fs.existsSync(stopPath),true);
  assert.equal(workers.flatMap(w=>w.writes).some(w=>w.op==='predict'),false);
});
test('E4-B binds the accepted cadence and origin before dispatch and preserves that scope on reply',async t=>{
  const fixture=withRuntime(t),{executor,workers,runtime}=fixture;await loadRuntime(fixture);
  const w=cadenceWindow(await windowFixture(),overlapRef,5000),active=await start(executor,workers[0],timingScope(w,30000));
  await assert.rejects(executor.execute(cadenceWindow(w,temporal.contract.default_ref,10000),{session_id:active.session_id}),/own_v3_session_temporal_policy/);
  const badOrigin=structuredClone(w);badOrigin.timebase.grid_origin_tick=5000;
  await assert.rejects(executor.execute(badOrigin,{session_id:active.session_id}),/own_v3_session_temporal_policy/);
  const prediction=executor.execute(w,{session_id:active.session_id});
  workers[0].answer({...output(w),temporal_policy_ref:overlapRef,...runtimeEvidence(runtime),session:{...active,member_forwards:3,operations:1}});
  const completed=await prediction;assert.equal(completed.temporal_policy_ref,overlapRef);assert.equal(executor.capabilities().session.scope.max_windows,4);
  assert.equal(workers[0].writes.filter(r=>r.op==='predict').length,1);
});
test('E4-B a worker cannot mutate the accepted scope through its response',async t=>{
  const fixture=withRuntime(t),{executor,workers,runtime}=fixture;await loadRuntime(fixture);
  const w=cadenceWindow(await windowFixture()),active=await start(executor,workers[0],timingScope(w,30000));
  const prediction=assert.rejects(executor.execute(w,{session_id:active.session_id}),/own_v3_session_response/);
  workers[0].answer({...output(w),temporal_policy_ref:overlapRef,...runtimeEvidence(runtime),session:{...active,scope:{...active.scope,temporal_policy_ref:temporal.contract.default_ref}}});await prediction;
  assert.equal(executor.capabilities().session.scope.temporal_policy_ref,overlapRef);
});
test('E4-B API accepts overlapping RAW and returns the applied temporal identity without exposing reference to the predictor',async()=>{
  const w=cadenceWindow(await windowFixture(),overlapRef,5000),own=fakeExecutor(w),runtimeHash='8'.repeat(64);
  const m={...model,temporal_runtime_revision:temporal.RUNTIME_REVISION,temporal_runtime_sha256:runtimeHash,temporal_policies:temporal.contract.policies,
    temporal_policy_sources:{[w.identity.source_type]:temporal.contract.policies.map(p=>p.ref)}};
  own.capabilities=()=>m;own.execute=async(input)=>{assert.equal(input.expected,undefined);assert.equal(input.annotations,undefined);
    return{...output(input),temporal_policy_ref:overlapRef,temporal_runtime_revision:temporal.RUNTIME_REVISION,temporal_runtime_sha256:runtimeHash};};
  const service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});w.expected={label:'N'};
  try{const response=await service.infer(request(w));assert.equal(response.temporal_policy_ref,overlapRef);assert.equal(response.result.temporal_policy_ref,overlapRef);assert.equal(response.result.predicted_class,'AFIB');}
  finally{service.close();}
});
test('E4-B API rejects unsupported cadence, inconsistent hashes and manipulated raw/window contracts before dispatch',async()=>{
  const w=cadenceWindow(await windowFixture(),overlapRef,5000),own=fakeExecutor(w);
  own.capabilities=()=>({...model,temporal_policy_sources:{[w.identity.source_type]:[temporal.contract.default_ref,overlapRef]}});
  const service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});
  try{for(const change of [x=>x.window_policy.stride_ticks=10000,x=>x.window_policy.duration_ticks=5000,x=>x.temporal_policy_ref='arbitrary',x=>x.window_policy.grid_origin_tick=5000,x=>x.decision_time--]){
      const bad=structuredClone(w);change(bad);await assert.rejects(service.infer(request(bad)));}
    const contradictory={...request(w),temporal_policy_ref:temporal.contract.default_ref};await assert.rejects(service.infer(contradictory));
    assert.equal(own.calls,0);
  }finally{service.close();}
});
test('E4-B unavailable input still validates timing and never becomes N',async()=>{
  const w=cadenceWindow(await windowFixture()),own=fakeExecutor(w);own.capabilities=()=>({...model,temporal_policy_sources:{[w.identity.source_type]:[temporal.contract.default_ref,overlapRef]}});
  const service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});w.availability='not_ready';w.reason_code='gap';
  try{const result=await service.infer(request(w));assert.equal(result.result.status,'unavailable');assert.equal(result.result.predicted_class,null);assert.equal(result.result.temporal_policy_ref,overlapRef);assert.equal(own.calls,0);
    w.window_policy.stride_ticks=10000;await assert.rejects(service.infer(request(w)));assert.equal(own.calls,0);
  }finally{service.close();}
});

// E4-C2: deterministic RAW fixtures and subprocess doubles, never trained forwards.
const contexts=require('../src/research/v3ContextPolicy');
const shortRefs=contexts.contract.policies.filter(p=>p.context_seconds!==10).map(p=>p.ref);
function withContexts(t){const fixture=withRuntime(t);
  for(const name of contexts.RUNTIME_FILES)write(fixture.root,name,name.startsWith('shared/')?fs.readFileSync(path.join(repoRoot,name)):'ARTIFICIAL CONTEXT CODE '+name);
  fixture.runtime=contexts.runtimeIdentity(fixture.root);return fixture;}
function contextWindow(original,ref){
  const w=structuredClone(original),p=contexts.policyFor(ref),f=w.timebase.ticks_per_second,o=w.timebase.grid_origin_tick;
  const end=o+Math.ceil(p.context_seconds/p.stride_seconds)*p.stride_seconds*f,start=end-p.context_seconds*f;
  const selected=w.samples.time_ticks.map((tick,i)=>({tick,i})).filter(({tick})=>tick>=start&&tick<end).map(({i})=>i);
  for(const field of ['time_ticks','source_indices','values'])w.samples[field]=selected.map(i=>original.samples[field][i]);
  w.X=[...w.samples.values];w.raw_sample_count=w.X.length;w.start_tick=start;w.end_tick=end;w.decision_time=end;
  w.temporal_policy_ref=ref;Object.assign(w,contexts.profileBinding(ref,model));
  Object.assign(w.window_policy,{duration_ticks:p.context_seconds*f,stride_ticks:p.stride_seconds*f,first_decision_tick:end,temporal_policy_ref:ref});
  const{ref:_ref,sha256:_hash,...content}=w.window_policy,hash=sha256(canonical(content));
  w.window_policy.sha256=hash;w.window_policy.ref=`${content.window_policy_id}/${content.revision}/sha256:${hash}`;
  w.window_policy_ref=w.window_policy.ref;w.window_id+=':'+ref;return w;
}
function contextRequest(w){return{...request(w),...Object.fromEntries(contexts.PROFILE_KEYS.map(k=>[k,w[k]]))};}
function contextModel(w){return{...model,temporal_runtime_revision:contexts.RUNTIME_REVISION,temporal_runtime_sha256:'8'.repeat(64),
  context_profiles:contexts.contract.policies.map(p=>contexts.profileFor(p.ref,model)),
  temporal_policy_sources:{[w.identity.source_type]:contexts.contract.policies.map(p=>p.ref)}};}
function contextOutput(w){const result=output(w),profile=contexts.profileFor(w.temporal_policy_ref,model);
  Object.assign(result,contexts.profileBinding(w.temporal_policy_ref,model),{
    preparation_ref:profile.profile_preparation_ref,representation_ref:profile.profile_representation_ref,
    tensor_shape:[1,profile.context_seconds*360,1],temporal_policy_ref:w.temporal_policy_ref,temporal_runtime_revision:contexts.RUNTIME_REVISION,temporal_runtime_sha256:'8'.repeat(64)});
  Object.assign(result.binding,contexts.profileBinding(w.temporal_policy_ref,model));
  Object.assign(result.preparation,{output_shape:[profile.context_seconds*360,1],preparation_sha256:profile.profile_preparation_sha256,
    start_tick:w.start_tick,end_tick:w.end_tick});return result;}
function contextScope(w,end=w.end_tick){return{...timingScope(w,end,w.temporal_policy_ref),...Object.fromEntries(contexts.PROFILE_KEYS.map(k=>[k,w[k]]))};}

test('E4-C2 declares exactly four explicit profiles and preserves both historical temporal identities',()=>{
  assert.deepEqual(contexts.contract.policies.map(p=>[p.context_seconds,p.stride_seconds]),[[10,10],[10,5],[7,5],[5,5]]);
  assert.deepEqual(contexts.contract.policies.slice(0,2).map(({alignment_rule:_alignment,...p})=>p),temporal.contract.policies);
  for(const value of [null,'5/10','7/10','arbitrary'])assert.throws(()=>contexts.policyFor(value));
  const ids=contexts.contract.policies.map(p=>contexts.profileFor(p.ref,model));
  assert.equal(ids[0].profile_preparation_sha256,model.preparation_sha256);
  assert.equal(ids[1].profile_preparation_sha256,ids[0].profile_preparation_sha256);
  assert.equal(new Set(ids.map(p=>p.profile_preparation_sha256)).size,3);
  assert.equal(new Set(ids.map(p=>p.profile_representation_ref)).size,3);
});
test('E4-C2 end-grid exact budgets match historical grids for nonzero origins and arbitrary allowed cuts',()=>{
  for(const frequency of [360,1000])for(const origin of frequency===360?[0]:[0,137000])for(let offset=0;offset<15000;offset+=237){
    const s={source_type:frequency===360?'annotated_reference':'capture_replay',ticks_per_second:frequency,
      start_tick:origin+offset,end_tick:origin+offset+40000,grid_origin_tick:origin};
    for(const p of temporal.contract.policies){s.temporal_policy_ref=p.ref;assert.equal(contexts.eligibleWindows(s),temporal.eligibleWindows(s));}
    for(const p of contexts.contract.policies){s.temporal_policy_ref=p.ref;let count=0;
      for(let end=origin+p.stride_seconds*frequency;end<=s.end_tick;end+=p.stride_seconds*frequency)
        if(end-p.context_seconds*frequency>=s.start_tick)count++;
      assert.equal(contexts.eligibleWindows(s),count);
    }
  }
});
test('E4-C2 scopes allow initial five-second support, end-align seven seconds and keep exact finite limits',async()=>{
  const original=await windowFixture(),five=contextWindow(original,shortRefs[1]),seven=contextWindow(original,shortRefs[0]);
  assert.equal(v3.normalizeScope(contextScope(five)).max_windows,1);
  assert.equal(v3.normalizeScope({...contextScope(seven),start_tick:0}).max_windows,1);
  assert.equal(v3.normalizeScope({...contextScope(five,1800000),source_type:'live'}).max_windows,360);
  assert.throws(()=>v3.normalizeScope(contextScope(seven,9999)),/own_v3_scope_duration/);
  assert.throws(()=>v3.normalizeScope({...contextScope(five),max_windows:10000}));
  for(const key of contexts.PROFILE_KEYS){const bad=contextScope(five);delete bad[key];assert.throws(()=>v3.normalizeScope(bad));}
  for(const key of ['context_seconds','stride_seconds','alignment_rule','adapter_revision']){
    const bad=contextScope(five);bad[key]='tampered';assert.throws(()=>v3.normalizeScope(bad));}
});
test('E4-C2 short supports end on the original five-second grid without using the old start alignment',async()=>{
  const original=await windowFixture();
  for(const ref of shortRefs){const w=contextWindow(original,ref);contexts.validateTemporalWindow(w);
    if(w.context_seconds===7){assert.equal(w.start_tick,3000);assert.equal(w.end_tick,10000);assert.notEqual(w.start_tick%5000,0);}
    else{assert.equal(w.start_tick,0);assert.equal(w.end_tick,5000);}
    for(const change of [x=>x.start_tick=0,x=>x.end_tick++,x=>x.window_policy.first_decision_tick=7000,x=>x.timebase.grid_origin_tick=1]){
      const bad=structuredClone(w);change(bad);if(JSON.stringify(bad)!==JSON.stringify(w))assert.throws(()=>contexts.validateTemporalWindow(bad));}
  }
});
test('E4-C2 capabilities advertise verified profile identities and checked input constraints; preload executes no predictions',async t=>{
  const fixture=withContexts(t),{executor,workers,runtime}=fixture;
  assert.equal(executor.capabilities().context_profiles.length,4);
  assert.equal(executor.capabilities().context_profile_inputs.annotated_reference.name,'MLII');
  assert.equal(executor.capabilities().context_profile_inputs.live.unit,'ADC_count');
  await loadRuntime(fixture);
  assert.deepEqual(workers[0].writes[0].runtime_implementation,runtime.implementation);
  assert.equal(executor.capabilities().temporal_runtime_revision,contexts.RUNTIME_REVISION);
  assert.deepEqual(workers[0].writes.map(r=>r.op),['load']);
});
test('E4-C2 sessions bind complete profile identity, reject changed metadata before RPC and confirm no history rewrite',async t=>{
  const fixture=withContexts(t),{executor,workers,runtime}=fixture;await loadRuntime(fixture);
  const w=contextWindow(await windowFixture(),shortRefs[0]);
  // The artificial manifest has its own preparation identity; use its capability.
  Object.assign(w,contexts.profileBinding(w.temporal_policy_ref,executor.capabilities()));
  const input=contextScope(w,30000),active=await start(executor,workers[0],input),before=JSON.stringify(active);
  for(const key of contexts.PROFILE_KEYS){const changed=structuredClone(w);changed[key]='tampered';
    await assert.rejects(executor.execute(changed,{session_id:active.session_id}),/own_v3_session_context_profile/);}
  const prediction=executor.execute(w,{session_id:active.session_id});
  workers[0].answer({...contextOutput(w),...runtimeEvidence(runtime),session:{...active,operations:1,member_forwards:3}});await prediction;
  assert.equal(JSON.stringify(active),before);assert.equal(workers[0].writes.filter(r=>r.op==='predict').length,1);
  assert.equal(executor.capabilities().session.scope.context_seconds,7);
});
test('E4-C2 a mismatched preparation or unavailable runtime rejects session start before creating a journal',async t=>{
  const fixture=withRuntime(t),{executor,workers}=fixture;await loadRuntime(fixture);
  const w=contextWindow(await windowFixture(),shortRefs[1]);
  await assert.rejects(executor.startSession(contextScope(w)),/own_v3_context_runtime_required/);
  assert.deepEqual(workers[0].writes.map(r=>r.op),['load']);
});
test('E4-C2 API accepts each real support size and returns its own preparation and interval with annotations stripped',async()=>{
  for(const p of contexts.contract.policies){const w=contextWindow(await windowFixture(),p.ref);let calls=0;
    const own={...fakeExecutor(w),capabilities:()=>contextModel(w),execute:async input=>{calls++;assert.equal(input.expected,undefined);assert.equal(input.annotations,undefined);return contextOutput(input);}};
    const service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});w.expected={label:'AFIB'};w.annotations=[{label:'AFIB'}];
    try{const r=await service.infer(contextRequest(w));assert.equal(r.result.status,'available');assert.equal(calls,1);
      assert.equal(r.result.context_seconds,p.context_seconds);assert.equal(r.result.preparation_sha256,model.preparation_sha256);
      assert.equal(r.result.preparation_ref,w.profile_preparation_ref);assert.equal(r.result.representation_ref,w.profile_representation_ref);
      assert.deepEqual(r.result.interval,{start_tick:w.start_tick,end_tick:w.end_tick,ticks_per_second:1000});
    }finally{service.close();}
  }
});
test('E4-C2 API rejects changed, partial and unsupported profiles and source channels before predictor dispatch',async()=>{
  const w=contextWindow(await windowFixture(),shortRefs[0]);let calls=0;
  const m=contextModel(w),own={...fakeExecutor(w),capabilities:()=>m,execute:async()=>{calls++;throw Error('should not dispatch');}};
  const service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});
  try{
    for(const key of contexts.PROFILE_KEYS){const bad=contextRequest(structuredClone(w));delete bad.window[key];await assert.rejects(service.infer(bad));
      const badRequest=contextRequest(structuredClone(w));delete badRequest[key];await assert.rejects(service.infer(badRequest));}
    for(const change of [x=>x.window.channel.name='V5',x=>x.window.channel.unit='mV',x=>x.window.profile_preparation_sha256='0'.repeat(64),
      x=>x.window.X[0]++,x=>x.window.window_policy.first_decision_tick=7000]){const bad=contextRequest(structuredClone(w));change(bad);await assert.rejects(service.infer(bad));}
    m.temporal_policy_sources[w.identity.source_type]=[temporal.contract.default_ref];await assert.rejects(service.infer(contextRequest(w)));
    assert.equal(calls,0);
  }finally{service.close();}
});
test('E4-C2 response verification refuses cross-length cache evidence, incorrect tensors and missing members',async()=>{
  const w=contextWindow(await windowFixture(),shortRefs[1]),m=contextModel(w);validateV3Output(contextOutput(w),m,w,sessionId);
  for(const change of [r=>r.context_seconds=7,r=>r.profile_preparation_sha256='0'.repeat(64),r=>r.representation_ref='own_sequence/derived360Hz/3600/float32',
    r=>r.preparation.output_shape=[2520,1],r=>r.tensor_shape=[1,3600,1],r=>r.binding.context_seconds=7,
    r=>{r.predicted_class='N';r.decision_certificate.predicted_class='N';},
    r=>r.preparation.start_tick++,r=>r.members.pop(),r=>r.preparation_ref=model.preparation_ref]){
    const bad=contextOutput(w);change(bad);assert.throws(()=>validateV3Output(bad,m,w,sessionId),/own_v3_worker_output_invalid/);}
});

test('E4-C2 new runtime refuses incomplete session metadata and a substituted preparation before start RPC',async t=>{
  const fixture=withContexts(t),{executor,workers}=fixture;await loadRuntime(fixture);
  const w=contextWindow(await windowFixture(),contexts.contract.default_ref);
  Object.assign(w,contexts.profileBinding(w.temporal_policy_ref,executor.capabilities()));
  const s=contextScope(w,30000);
  for(const key of contexts.PROFILE_KEYS){const bad={...s};delete bad[key];await assert.rejects(executor.startSession(bad));}
  await assert.rejects(executor.startSession({...s,profile_preparation_sha256:'0'.repeat(64)}),/own_v3_context_profile_binding/);
  await assert.rejects(executor.startSession(timingScope(w,30000)),/own_v3_context_profile_binding/);
  assert.deepEqual(workers[0].writes.map(r=>r.op),['load']);assert.equal(executor.capabilities().session,null);
});
test('E4-C2 native MLII projections preserve 1800/2520/3600 original samples through API and enforce channel compatibility',async()=>{
  const {ownLibraryWindow}=await import('../../frontend/src/lib/ownModelWindow.js');
  const signal={identity:{source_type:'annotated_reference',source_id:'mitbih_original/1.0.0/100',record_id:'100'},
    signal_epoch_id:'native-record-100',channel:{channel_id:'MLII',name:'MLII',lead:'MLII',unit:'mV',index:0},
    timebase:{ticks_per_second:360,grid_origin_tick:0,clock_id:'native360',uniform_period_ticks:1,resolution_ticks:1,timestamp_origin:'uniform_source_reconstructed'},split:'train'};
  for(const policy of contexts.contract.policies){const duration=policy.context_seconds*360,end=Math.ceil(policy.context_seconds/policy.stride_seconds)*policy.stride_seconds*360;
    const w=ownLibraryWindow({record_id:'100',channel:0,start_tick:end-duration,end_tick:end,generation:1,
      temporal_policy_ref:policy.ref,eligible:true,X:Array.from({length:duration},(_,i)=>Math.sin(i/30))},signal);
    Object.assign(w,contexts.profileBinding(policy.ref,model));let count=0;
    const own={...fakeExecutor(w),capabilities:()=>contextModel(w),execute:async input=>{count++;assert.equal(input.X.length,duration);return contextOutput(input);}};
    const service=createResearchService({repoRoot,isolated:true,ownV3Executor:own});
    try{const response=await service.infer(contextRequest(w));assert.equal(response.result.status,'available');assert.equal(count,1);
      const bad=contextRequest(structuredClone(w));bad.window.channel.name='V1';await assert.rejects(service.infer(bad));assert.equal(count,1);
    }finally{service.close();}
  }
});
