const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const {EventEmitter} = require('node:events');
const {createResearchService} = require('../src/research/researchService');
const {createOwnModelExecutor,selectedArtifact,DEFAULT_MANIFEST,ID,VERSION,CAMPAIGN} = require('../src/research/ownModelExecutor');
const {sha256} = require('../src/research/artifactRegistry');
const repoRoot=path.resolve(__dirname,'../..');
const fixture={id:ID,version:VERSION,kind:'own_experimental',hash:'a'.repeat(64),authorized:true,loaded:true,
  preparation_ref:'fabricated-own-preparation',preparation_sha256:'b'.repeat(64),campaign_id:CAMPAIGN,manifest_sha256:'c'.repeat(64)};
async function windowFixture() {
  const {createEcgIngestion}=await import('../../frontend/src/lib/ecgIngestion.js');
  const pipeline=createEcgIngestion({sourceId:'fabricated-source'});
  return pipeline.ingestMessage({type:'ecg_batch',device_id:'FABRICATED',session_id:'fixture',samples:Array.from({length:2001},(_,i)=>({
    sample_index:i,time_ms:i*5,value:500+30*Math.sin(i/10),source:'A0',lead:'unknown',acquisition_sampling_rate_hz:200}))}).windows[0];
}
const request=w=>({request_id:'own-fixture-request',generation:1,model_id:ID,window:w});
function completedFixture(w,model=fixture){
  const binding=Object.fromEntries(['execution_id','window_id','source_ref','signal_epoch_id','clock_id','channel_ref',
    'start_tick','end_tick','window_policy_ref','temporal_policy_ref'].map(key=>[key,w[key]]));
  return {status:'COMPLETED',predicted_class:'N',scores:[.75,.25],logits:[Math.log(3),0],class_order:['N','AFIB'],
    model_id:model.id,model_version:model.version,checkpoint_sha256:model.hash,manifest_sha256:model.manifest_sha256,
    campaign_id:model.campaign_id,tensor_sha256:'e'.repeat(64),operation_id:'d'.repeat(32),binding,
    preparation_ref:model.preparation_ref,preparation_sha256:model.preparation_sha256,
    preparation:{tensor_sha256:'e'.repeat(64),raw_preserved:true},route:'web',device:'cpu',precision:'float32',batch:1,threads:4,
    model_state_unchanged:true,clinical_confidence:false};
}
test('own model remains disabled without selected artifact and never creates Python process at construction',()=>{
  const executor=createOwnModelExecutor({repoRoot,isolated:true});
  assert.equal(executor.capabilities().authorized,false);assert.equal(executor.capabilities().loaded,false);executor.close();
});
test('own variable-count ADC reaches only new injected executor, reference excluded, old FCN remains blocked',async()=>{
  let calls=0,seen;
  const service=createResearchService({repoRoot,isolated:true,ownExecutor:{capabilities:()=>fixture,load:async()=>{},close:()=>{},
    execute:async w=>{calls++;seen=w;return completedFixture(w);}}});
  const w=await windowFixture(),before=JSON.stringify(w);
  const output=await service.infer(request(w));assert.equal(output.result.status,'available');assert.equal(calls,1);
  assert.equal(seen.annotations,undefined);assert.equal(seen.expected,undefined);assert.deepEqual(seen.X,w.X);assert.equal(JSON.stringify(w),before);
  const old=await service.infer({...request(w),model_id:'fcn-wang-seed42'});
  assert.equal(old.result.status,'unavailable');assert.equal(calls,1);service.close();
});
test('own service rejects raw/sample mismatch, insufficient closure and reserved record before executor',async()=>{
  let calls=0;
  const service=createResearchService({repoRoot,isolated:true,ownExecutor:{capabilities:()=>fixture,close:()=>{},execute:async()=>{calls++;}}});
  const original=await windowFixture();
  for(const change of [w=>w.samples.values[0]+=1,w=>w.decision_time--,w=>w.samples.source_indices.pop(),
    w=>{w.identity.source_type='annotated_reference';w.identity.record_id='101';}]){
    const w=structuredClone(original);change(w);await assert.rejects(service.infer(request(w)));
  }
  assert.equal(calls,0);service.close();
});
test('own preparation refusal remains unavailable, never N, and load is explicit',async()=>{
  let loaded=false,calls=0;
  const service=createResearchService({repoRoot,isolated:true,ownExecutor:{capabilities:()=>({...fixture,loaded}),close:()=>{},
    load:async()=>{loaded=true;},execute:async()=>{calls++;return {status:'UNAVAILABLE',reason:'saturation',forward_executed:false};}}});
  const w=await windowFixture();assert.equal((await service.infer(request(w))).result.detail_code,'own_explicit_load_required');assert.equal(calls,0);
  await assert.rejects(service.loadModel({model_id:ID,path:'bad'}));await service.loadModel({model_id:ID});
  const out=await service.infer(request(w));assert.equal(out.result.predicted_class,null);assert.equal(out.result.status,'unavailable');assert.equal(calls,1);service.close();
});
function artifactFixture(root) {
  const protocolPath='ml/configs/rhythm_v1/own_nafib_20261030_v1.json';
  const protocol=JSON.stringify({schema:'own_nafib_campaign/1.0.0',campaign_id:CAMPAIGN,model_id:ID,model_version:VERSION,
    data:{test_access:false,partitions:['train','validation']},selection:{representative_seed:42},budget:{max_fits:11},preparation:{name:'fixture-only'}});
  const files={'ml/src/rhythm/own_model.py':'ARTIFICIAL MODEL SOURCE', 'ml/src/rhythm/own_preparation.py':'ARTIFICIAL PREPARATION SOURCE',
    'ml/src/rhythm/own_worker.py':'ARTIFICIAL WORKER SOURCE',[protocolPath]:protocol,
    'ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed42/checkpoint.pt':'NOT A TORCH CHECKPOINT; ARTIFICIAL HASH FIXTURE'};
  for(const [name,bytes] of Object.entries(files)){const filename=path.join(root,name);fs.mkdirSync(path.dirname(filename),{recursive:true});fs.writeFileSync(filename,bytes);}
  const manifest={schema:'own_nafib_selected/1.0.0',campaign_id:CAMPAIGN,model_id:ID,model_version:VERSION,configuration:'C1',seed:42,
    checkpoint_epoch:2,authorized:true,experimental:true,clinical_validated:false,test_executed:false,device_efficacy:'NOT_EVALUABLE',
    scientific_freeze:'FREEZE_BLOCKED',academic_D02:'PENDING_ACADEMIC_SCOPE_RESOLUTION',
    source_profiles:['mitbih_mlii','device_adc'],protocol_path:protocolPath,protocol_sha256:sha256(protocol),
    preparation:{version:'fixture-only',sha256:'d'.repeat(64)},checkpoint_path:Object.keys(files).at(-1),checkpoint_sha256:sha256(Object.values(files).at(-1)),
    implementation:Object.fromEntries(Object.entries(files).filter(([name])=>name.endsWith('.py')).map(([name,bytes])=>[name,sha256(bytes)]))};
  fs.writeFileSync(path.join(root,DEFAULT_MANIFEST),JSON.stringify(manifest));return manifest;
}
test('own selected artifact accepts only new representative seed42, original implementation/protocol bytes and no symlinks',t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-artificial-manifest-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const manifest=artifactFixture(root);assert.equal(selectedArtifact(root).manifest.model_id,ID);
  for(const change of [m=>m.seed=43,m=>m.campaign_id='issue142-real-c142-fcn42-epoch14-v1',m=>m.test_executed=true,
    m=>m.checkpoint_path='ml/models/rhythm_v1/issue123_fcn_v1/checkpoint.pt',m=>m.clinical_validated=true,
    m=>m.scientific_freeze='APPROVED',m=>m.academic_D02='RESOLVED']){
    const m=structuredClone(manifest);change(m);fs.writeFileSync(path.join(root,DEFAULT_MANIFEST),JSON.stringify(m));assert.throws(()=>selectedArtifact(root));
  }
  fs.writeFileSync(path.join(root,DEFAULT_MANIFEST),JSON.stringify(manifest));fs.writeFileSync(path.join(root,manifest.protocol_path),'changed');
  assert.throws(()=>selectedArtifact(root),/own_protocol_changed/);
});

function fakeWorker() {
  const child=new EventEmitter();child.stdout=new EventEmitter();child.stdin=new EventEmitter();
  child.stderr={resume(){}};child.writes=[];child.writeCallbacks=[];child.killed=false;
  child.stdin.write=(data,callback)=>{child.writes.push(JSON.parse(data));child.writeCallbacks.push(callback);};
  child.kill=()=>{child.killed=true;};
  child.answer=result=>child.stdout.emit('data',JSON.stringify({ok:true,result})+'\n');
  return child;
}
test('cancelled own worker cannot resolve new load; stdin EPIPE is handled and reload stays explicit',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-artificial-rpc-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifactFixture(root);
  const workers=[],executor=createOwnModelExecutor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker();workers.push(child);return child;}});
  t.after(()=>executor.close());
  const firstLoad=executor.load();workers[0].answer({loaded:true,forwards:0});await firstLoad;
  const abort=new AbortController(),cancelled=assert.rejects(executor.execute({fixture:true},{signal:abort.signal}),/own_worker_closed/);
  abort.abort();await cancelled;assert.equal(executor.capabilities().loaded,false);assert.equal(workers[0].killed,true);
  let resolved=false;const nextLoad=executor.load().then(value=>{resolved=true;return value;});
  workers[0].answer({status:'COMPLETED',predicted_class:'N'});
  workers[0].stdin.emit('error',Error('old artificial EPIPE'));
  workers[0].writeCallbacks[1](Error('delayed old write EPIPE'));
  await new Promise(resolve=>setImmediate(resolve));assert.equal(resolved,false,'Old stdout cannot finish the new worker RPC');
  workers[1].answer({loaded:true,forwards:0});await nextLoad;assert.equal(executor.capabilities().loaded,true);
  const failed=assert.rejects(executor.execute({fixture:true}),/own_worker_closed/);
  workers[1].stdin.emit('error',Error('current artificial EPIPE'));await failed;assert.equal(executor.capabilities().loaded,false);
});
test('own load rejects a prediction-shaped ACK and STOP after worker response revokes delivery',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-artificial-stop-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifactFixture(root);
  const workers=[],executor=createOwnModelExecutor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker();workers.push(child);return child;}});
  t.after(()=>executor.close());
  const invalid=assert.rejects(executor.load(),/own_invalid_load_response/);workers[0].answer({status:'COMPLETED'});await invalid;
  const load=executor.load();workers[1].answer({loaded:true,forwards:0});await load;
  const revoked=assert.rejects(executor.execute({fixture:true}),/own_campaign_stopped/);
  const stop=path.join(root,'ml/reports/rhythm_v1/own_nafib_20261030_v1/STOP');fs.mkdirSync(path.dirname(stop),{recursive:true});fs.writeFileSync(stop,'artificial STOP');
  workers[1].answer({status:'COMPLETED',predicted_class:'N'});await revoked;assert.equal(executor.capabilities().loaded,false);
});
test('old cancelled load rejection cannot close an immediately started replacement worker',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-artificial-load-race-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifactFixture(root);
  const workers=[],executor=createOwnModelExecutor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker();workers.push(child);return child;}});
  t.after(()=>executor.close());const abort=new AbortController();
  const cancelled=assert.rejects(executor.load({signal:abort.signal}),/own_worker_closed/);abort.abort();
  const replacement=executor.load();await cancelled;
  assert.equal(workers[1].killed,false);workers[1].answer({loaded:true,forwards:0});await replacement;
  assert.equal(executor.capabilities().loaded,true);
});

test('v2 audit: FAILED and malformed own worker payloads cannot become available',async()=>{
  const w=await windowFixture();
  for(const payload of [{status:'FAILED',predicted_class:'N'},null,{}, {status:'COMPLETED',predicted_class:'OTHER',scores:[.6,.4]},
    {status:'COMPLETED',predicted_class:'N',scores:[NaN,.4]}, {status:'COMPLETED',predicted_class:'N',scores:[.6,.4],logits:[1,2,3]}]) {
    const service=createResearchService({repoRoot,isolated:true,ownExecutor:{capabilities:()=>fixture,load:async()=>{},close:()=>{},execute:async()=>payload}});
    try {await assert.rejects(service.infer(request(w)),/own_worker_output_invalid/);}finally{service.close();}
  }
});
test('v2 audit: policy sampling clock must agree with timebase even when its hash is valid',async()=>{
  let calls=0;
  const service=createResearchService({repoRoot,isolated:true,ownExecutor:{capabilities:()=>fixture,close:()=>{},execute:async()=>{calls++;return {status:'UNAVAILABLE',reason:'artificial'};}}});
  const w=await windowFixture(),{canonical}=require('../src/research/artifactRegistry');
  const {sha256:_hash,ref:_ref,...policy}=w.window_policy;policy.ticks_per_second=360;
  const digest=sha256(canonical(policy)),ref=`${policy.window_policy_id}/${policy.revision}/sha256:${digest}`;
  w.window_policy={...policy,sha256:digest,ref};w.window_policy_ref=ref;
  try{await assert.rejects(service.infer(request(w)),/own_raw_projection_mismatch/);assert.equal(calls,0);}finally{service.close();}
});
test('v2 audit: STOP appearing during load revokes a valid worker ACK and releases its process',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-artificial-load-stop-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifactFixture(root);
  const workers=[],executor=createOwnModelExecutor({repoRoot:root,spawnWorker:()=>{const child=fakeWorker();workers.push(child);return child;}});
  t.after(()=>executor.close());
  const promise=executor.load(),rejected=assert.rejects(promise,/own_campaign_stopped/);
  const stop=path.join(root,'ml/reports/rhythm_v1/own_nafib_20261030_v1/STOP');fs.mkdirSync(path.dirname(stop),{recursive:true});fs.writeFileSync(stop,'artificial STOP');
  workers[0].answer({loaded:true,forwards:0});await rejected;
  assert.equal(workers[0].killed,true);assert.equal(executor.capabilities().loaded,false);
});

const v2=require('../src/research/ownModelV2Executor');
const v2Model={...fixture,id:v2.ID,version:v2.VERSION,campaign_id:v2.CAMPAIGN,service_revision:v2.SERVICE,
  decision_policy_id:'own-artificial-decision-v2',decision_policy_sha256:'f'.repeat(64),decision_delta:-2};
const v2Request=w=>({...request(w),model_id:v2Model.id,decision_policy_id:v2Model.decision_policy_id,
  decision_policy_sha256:v2Model.decision_policy_sha256,service_revision:v2Model.service_revision,
  preparation_sha256:v2Model.preparation_sha256});
function v2Completed(w){
  const result=completedFixture(w,v2Model),margin=result.logits[1]-result.logits[0];
  return {...result,predicted_class:'AFIB',decision_policy_id:v2Model.decision_policy_id,
    decision_policy_sha256:v2Model.decision_policy_sha256,service_revision:v2Model.service_revision,
    decision_margin:margin,decision_certificate:{rule:'float64_logit_margin_strict_gt',margin,delta:-2,tie:'N',predicted_class:'AFIB'}};
}
test('v2 certificate carries the common Python decision even when it differs from v1 argmax',async()=>{
  const w=await windowFixture();let seen;
  const service=createResearchService({repoRoot,isolated:true,ownV2Executor:{capabilities:()=>v2Model,close:()=>{},execute:async window=>{seen=window;return v2Completed(window);}}});
  const out=await service.infer(v2Request(w));
  assert.equal(out.result.status,'available');assert.equal(out.result.predicted_class,'AFIB');
  assert.ok(out.result.execution_evidence.logits[0]>out.result.execution_evidence.logits[1]);
  assert.equal(out.decision_policy_sha256,v2Model.decision_policy_sha256);assert.equal(out.result.service_revision,v2.SERVICE);
  assert.equal(seen.expected,undefined);assert.equal(seen.annotations,undefined);assert.deepEqual(seen.X,w.X);service.close();
});
test('v2 rejects request or output decision identities, certificate mismatch, FAILED and malformed proof',async()=>{
  const w=await windowFixture();let output,calls=0;
  const service=createResearchService({repoRoot,isolated:true,ownV2Executor:{capabilities:()=>v2Model,close:()=>{},execute:async()=>{calls++;return output;}}});
  for(const key of ['decision_policy_id','decision_policy_sha256','service_revision','preparation_sha256'])
    await assert.rejects(service.infer({...v2Request(w),[key]:'different'}),/own_decision_identity_mismatch/);
  assert.equal(calls,0);
  for(const change of [r=>r.status='FAILED',r=>r.binding.end_tick++,r=>r.model_id=ID,r=>r.campaign_id=CAMPAIGN,
    r=>r.decision_policy_sha256='0'.repeat(64),r=>r.service_revision='old',r=>r.decision_certificate.delta=0,
    r=>r.decision_certificate.predicted_class='N',r=>r.decision_margin=NaN,r=>r.logits=[0],r=>r.scores=[.9,.1],
    r=>r.model_state_unchanged=false,r=>r.preparation.raw_preserved=false,r=>r.manifest_sha256='0'.repeat(64)]) {
    output=v2Completed(w);change(output);await assert.rejects(service.infer(v2Request(w)),/own_worker_output_invalid/);
  }
  service.close();
});
function artifactV2Fixture(root){
  const old=artifactFixture(root),protocolPath='ml/configs/rhythm_v1/own_nafib_20261030_v2.json';
  const preregistrationPath='private/modelo-propio-v2-20261030/decision-preregistration.json';
  fs.mkdirSync(path.dirname(path.join(root,preregistrationPath)),{recursive:true});fs.writeFileSync(path.join(root,preregistrationPath),'ARTIFICIAL PREREGISTRATION');
  const files={'ml/src/rhythm/own_preparation_v2.py':'ARTIFICIAL V2 GUARD','ml/src/rhythm/own_decision_v2.py':'ARTIFICIAL POLICY',
    'ml/src/rhythm/own_worker_v2.py':'ARTIFICIAL V2 WORKER','ml/src/rhythm/own_budget_v2.py':'ARTIFICIAL V2 BUDGET'};
  for(const [name,bytes]of Object.entries(files))fs.writeFileSync(path.join(root,name),bytes);
  const protocol=JSON.stringify({schema:'own_nafib_campaign/2.0.0',campaign_id:v2.CAMPAIGN,model_id:v2.ID,model_version:v2.VERSION,service_revision:v2.SERVICE,
    data:{test_access:false,partitions:['train','validation'],class_order:['N','AFIB']},baseline:{representative_seed:42,checkpoint_sha256:old.checkpoint_sha256,
      checkpoint_epoch:old.checkpoint_epoch},budget:{max_fits:6,max_evaluation_forwards:6,
        evaluation_stages:{baseline_cpu:1,gpu_reconstruction_if_missing:1,candidate_offline:1,validation_service:1,archived_device:1,browser:1}},
    preparation:{name:'fixture-only',sha256:old.preparation.sha256}});
  fs.writeFileSync(path.join(root,protocolPath),protocol);
  const policy={schema:'own_nafib_decision_policy/2.0.0',policy_id:v2Model.decision_policy_id,sha256:v2Model.decision_policy_sha256,
    checkpoint_sha256:old.checkpoint_sha256,preparation_sha256:old.preparation.sha256,service_revision:v2.SERVICE,
    class_order:['N','AFIB'],margin_definition:'float64(logit_AFIB)-float64(logit_N)',precision:'IEEE754_binary64',comparison:'>',tie:'N',delta:-2,delta_hex:'-0x1.0000000000000p+1'};
  const policyPath='ml/models/rhythm_v1/own_nafib_20261030_v2/decision-policy.json',policyBytes=JSON.stringify(policy);
  fs.mkdirSync(path.dirname(path.join(root,policyPath)),{recursive:true});fs.writeFileSync(path.join(root,policyPath),policyBytes);
  const manifest={...old,schema:'own_nafib_selected/2.0.0',campaign_id:v2.CAMPAIGN,model_id:v2.ID,model_version:v2.VERSION,
    service_revision:v2.SERVICE,protocol_path:protocolPath,protocol_sha256:sha256(protocol),
    preregistration_path:preregistrationPath,preregistration_sha256:sha256('ARTIFICIAL PREREGISTRATION'),
    checkpoint_origin:{campaign_id:CAMPAIGN,configuration:'C1',seed:42,epoch:old.checkpoint_epoch,config_sha256:old.protocol_sha256,
      implementation:Object.fromEntries(Object.entries(old.implementation).filter(([filename])=>!filename.endsWith('own_worker.py')))},
    implementation:{...old.implementation,...Object.fromEntries(Object.entries(files).map(([name,bytes])=>[name,sha256(bytes)]))},
    decision_policy:{path:policyPath,id:policy.policy_id,sha256:policy.sha256,artifact_sha256:sha256(policyBytes)}};
  fs.writeFileSync(path.join(root,v2.DEFAULT_MANIFEST),JSON.stringify(manifest));
  const directory=path.join(root,'private/modelo-propio-v2-20261030/evaluation-budget');fs.mkdirSync(directory,{recursive:true});
  const identity={campaign_id:v2.CAMPAIGN,preregistration_sha256:manifest.preregistration_sha256,purpose:'evaluation'};
  const caps=JSON.parse(protocol).budget.evaluation_stages;
  fs.writeFileSync(path.join(directory,'INITIALIZED'),JSON.stringify(identity)+'\n');
  fs.writeFileSync(path.join(directory,'state.json'),JSON.stringify({schema:'own_nafib_durable_budget/2.0.0',identity,stage_caps:caps,
    max_total:6,allowed_ids:null,consumed_total:0,consumed_by_stage:Object.fromEntries(Object.keys(caps).map(stage=>[stage,0])),reservations:{}}));
  return manifest;
}
test('v2 authority is separate from sealed v1; policy bytes, origin checkpoint, STOP and service identity are enforced',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v2-artificial-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));
  const manifest=artifactV2Fixture(root);assert.equal(v2.selectedArtifactV2(root).policy.delta,-2);assert.equal(selectedArtifact(root).manifest.model_id,ID);
  for(const change of [m=>m.service_revision='old',m=>m.schema='own_nafib_selected/1.0.0',m=>m.campaign_id=CAMPAIGN,
    m=>m.scientific_freeze='APPROVED',m=>m.academic_D02='RESOLVED',m=>m.decision_policy.sha256='0'.repeat(64),
    m=>m.checkpoint_path='ml/models/rhythm_v1/issue123_fcn_v1/checkpoint.pt',m=>m.test_executed=true]) {
    const m=structuredClone(manifest);change(m);fs.writeFileSync(path.join(root,v2.DEFAULT_MANIFEST),JSON.stringify(m));assert.throws(()=>v2.selectedArtifactV2(root));
  }
  fs.writeFileSync(path.join(root,v2.DEFAULT_MANIFEST),JSON.stringify(manifest));
  const workers=[],executor=v2.createOwnModelV2Executor({repoRoot:root,stage:'browser',spawnWorker:()=>{const child=fakeWorker();workers.push(child);return child;}});
  t.after(()=>executor.close());const loaded=executor.load();assert.equal(workers[0].writes[0].stage,'browser');workers[0].answer({loaded:true,forwards:0});await loaded;
  assert.equal(executor.capabilities().decision_policy_sha256,manifest.decision_policy.sha256);
  fs.appendFileSync(path.join(root,manifest.decision_policy.path),' ');
  assert.throws(()=>v2.selectedArtifactV2(root),/own_decision_policy_changed/);assert.equal(selectedArtifact(root).manifest.model_id,ID);
  const stop=path.join(root,'private/modelo-propio-v2-20261030/evaluation-budget/STOP');fs.mkdirSync(path.dirname(stop),{recursive:true});fs.writeFileSync(stop,'ARTIFICIAL STOP');
  assert.throws(()=>v2.selectedArtifactV2(root),/own_campaign_stopped/);assert.equal(selectedArtifact(root).manifest.model_id,ID);
});

test('v2 abstention is identity bound and never supplies a class; client cannot choose a budget stage',async()=>{
  const w=await windowFixture();let output={status:'UNAVAILABLE',reason:'near_constant',forward_executed:false,
    model_id:v2Model.id,model_version:v2Model.version,decision_policy_id:v2Model.decision_policy_id,
    decision_policy_sha256:v2Model.decision_policy_sha256,service_revision:v2Model.service_revision};
  const service=createResearchService({repoRoot,isolated:true,ownV2Executor:{capabilities:()=>v2Model,close:()=>{},execute:async()=>output}});
  const out=await service.infer(v2Request(w));assert.equal(out.result.status,'unavailable');assert.equal(out.result.predicted_class,null);
  assert.equal(out.result.scores,null);assert.equal(out.decision_policy_sha256,v2Model.decision_policy_sha256);
  output={...output,decision_policy_sha256:'0'.repeat(64)};
  await assert.rejects(service.infer(v2Request(w)),/own_worker_output_invalid/);
  await assert.rejects(service.loadModel({model_id:v2.ID,stage:'browser'}),/invalid_model_load_request/);
  assert.throws(()=>v2.createOwnModelV2Executor({repoRoot,stage:'baseline_cpu'}),/own_evaluation_stage_invalid/);
  service.close();
});

function fixtureBudget(root,mutate){
  const filename=path.join(root,'private/modelo-propio-v2-20261030/evaluation-budget/state.json');
  const state=JSON.parse(fs.readFileSync(filename));mutate(state);fs.writeFileSync(filename,JSON.stringify(state));return state;
}
function reserveFixture(state,stage,status='COMPLETED'){
  const key=`artificial-${stage}`;state.reservations[key]={key,stage,status};
  state.consumed_total++;state.consumed_by_stage[stage]++;
}
test('v2 exhausted normal-service budget is explicit and never borrows dedicated archived/browser allowances',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v2-budget-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifactV2Fixture(root);
  fixtureBudget(root,state=>reserveFixture(state,'validation_service'));
  let calls=0;const executor=v2.createOwnModelV2Executor({repoRoot:root,spawnWorker:()=>{calls++;throw Error('must not spawn');}});
  t.after(()=>executor.close());const before=fs.readFileSync(path.join(root,'private/modelo-propio-v2-20261030/evaluation-budget/state.json'));
  const cap=executor.capabilities();assert.equal(cap.authorized,true);assert.equal(cap.available,false);assert.equal(cap.load_allowed,false);
  assert.equal(cap.state,'OWN_V2_BUDGET_EXHAUSTED');assert.equal(cap.budget.remaining,0);assert.equal(cap.budget.consumed,1);
  assert.equal(cap.budget.stages.archived_device.remaining,1);assert.equal(cap.budget.stages.browser.remaining,1);
  await assert.rejects(executor.load(),/OWN_V2_BUDGET_EXHAUSTED/);await assert.rejects(executor.execute({identity:{source_type:'capture_replay'}}),/OWN_V2_BUDGET_EXHAUSTED/);
  assert.equal(calls,0);assert.deepEqual(fs.readFileSync(path.join(root,'private/modelo-propio-v2-20261030/evaluation-budget/state.json')),before);
  for(const stage of ['archived_device','browser']){
    const child=fakeWorker(),dedicated=v2.createOwnModelV2Executor({repoRoot:root,stage,spawnWorker:()=>child});t.after(()=>dedicated.close());
    assert.equal(dedicated.capabilities().load_allowed,true);assert.equal(dedicated.capabilities().budget.stage,stage);
    const loaded=dedicated.load();assert.equal(child.writes[0].stage,stage);child.answer({loaded:true,forwards:0});await loaded;
    const predicted=dedicated.execute({identity:{source_type:'capture_replay'}});child.answer({status:'COMPLETED',artificial:true});
    assert.equal((await predicted).status,'COMPLETED');
  }
});
test('v2 budget refuses missing, malformed, mismatched, linked and inconsistent ledgers without initialization',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v2-budget-invalid-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifactV2Fixture(root);
  const filename=path.join(root,'private/modelo-propio-v2-20261030/evaluation-budget/state.json'),original=fs.readFileSync(filename);
  const marker=path.join(path.dirname(filename),'INITIALIZED'),markerBytes=fs.readFileSync(marker);
  let calls=0;const executor=v2.createOwnModelV2Executor({repoRoot:root,spawnWorker:()=>{calls++;throw Error('must not spawn');}});t.after(()=>executor.close());
  fs.unlinkSync(filename);assert.equal(executor.capabilities().state,'OWN_V2_BUDGET_MISSING');await assert.rejects(executor.load(),/OWN_V2_BUDGET_MISSING/);assert.equal(fs.existsSync(filename),false);
  fs.writeFileSync(filename,'not json');assert.equal(executor.capabilities().state,'OWN_V2_BUDGET_INVALID');
  for(const mutate of [s=>s.identity.campaign_id=CAMPAIGN,s=>s.identity.preregistration_sha256='0'.repeat(64),s=>s.stage_caps.browser++,
    s=>s.consumed_total++,s=>s.consumed_by_stage.browser++,s=>s.allowed_ids=[],s=>{reserveFixture(s,'browser','INVALID');},
    s=>{reserveFixture(s,'browser','RUNNING');reserveFixture(s,'archived_device','RUNNING');}]){
    fs.writeFileSync(filename,original);fixtureBudget(root,mutate);assert.equal(executor.capabilities().state,'OWN_V2_BUDGET_INVALID');
    await assert.rejects(executor.execute({}),/OWN_V2_BUDGET_INVALID/);
  }
  fs.writeFileSync(filename,original);fs.linkSync(filename,filename+'.linked');assert.equal(executor.capabilities().state,'OWN_V2_BUDGET_INVALID');fs.unlinkSync(filename+'.linked');
  fs.unlinkSync(marker);assert.equal(executor.capabilities().state,'OWN_V2_BUDGET_MISSING');assert.equal(fs.existsSync(marker),false);
  fs.writeFileSync(marker,JSON.stringify({}));assert.equal(executor.capabilities().state,'OWN_V2_BUDGET_INVALID');fs.writeFileSync(marker,markerBytes);
  assert.equal(calls,0);
});
test('v2 last reserved forward completes without post-RPC exhaustion rejection; subsequent work stays blocked',async t=>{
  const root=fs.mkdtempSync(path.join(os.tmpdir(),'own-v2-budget-last-'));t.after(()=>fs.rmSync(root,{recursive:true,force:true}));artifactV2Fixture(root);
  const child=fakeWorker(),executor=v2.createOwnModelV2Executor({repoRoot:root,stage:'browser',spawnWorker:()=>child});t.after(()=>executor.close());
  const load=executor.load();child.answer({loaded:true,forwards:0});await load;
  const prediction=executor.execute({identity:{source_type:'annotated_reference'}});
  fixtureBudget(root,state=>reserveFixture(state,'browser','RUNNING'));
  assert.equal(executor.capabilities().state,'OWN_V2_BUDGET_BUSY');assert.equal(executor.capabilities().loaded,true);
  await assert.rejects(executor.load(),/OWN_V2_BUDGET_BUSY/);await assert.rejects(executor.execute({}),/OWN_V2_BUDGET_BUSY/);
  fixtureBudget(root,state=>{state.reservations['artificial-browser'].status='COMPLETED';});
  child.answer({status:'COMPLETED',artificial:true});assert.equal((await prediction).status,'COMPLETED');
  const cap=executor.capabilities();assert.equal(cap.loaded,true);assert.equal(cap.available,false);assert.equal(cap.state,'OWN_V2_BUDGET_EXHAUSTED');
  await assert.rejects(executor.execute({}),/OWN_V2_BUDGET_EXHAUSTED/);assert.equal(child.writes.length,2);
});
test('v2 service exposes budget exhaustion as unavailable with no class and no executor call',async()=>{
  let calls=0;const service=createResearchService({repoRoot,isolated:true,ownV2Executor:{
    capabilities:()=>({...v2Model,load_allowed:false,state:'OWN_V2_BUDGET_EXHAUSTED'}),close(){},execute:async()=>{calls++;}}});
  const result=await service.infer(v2Request(await windowFixture()));assert.equal(result.result.status,'unavailable');
  assert.equal(result.result.predicted_class,null);assert.equal(result.result.detail_code,'OWN_V2_BUDGET_EXHAUSTED');assert.equal(calls,0);service.close();
});
