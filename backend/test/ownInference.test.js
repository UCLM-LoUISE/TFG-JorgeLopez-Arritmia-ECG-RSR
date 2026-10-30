const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os');
const {EventEmitter} = require('node:events');
const {createResearchService} = require('../src/research/researchService');
const {createOwnModelExecutor,selectedArtifact,DEFAULT_MANIFEST,ID,VERSION,CAMPAIGN} = require('../src/research/ownModelExecutor');
const {sha256} = require('../src/research/artifactRegistry');
const repoRoot=path.resolve(__dirname,'../..');
const fixture={id:ID,version:VERSION,kind:'own_experimental',hash:'a'.repeat(64),authorized:true,loaded:true,
  preparation_ref:'fabricated-own-preparation',preparation_sha256:'b'.repeat(64)};
async function windowFixture() {
  const {createEcgIngestion}=await import('../../frontend/src/lib/ecgIngestion.js');
  const pipeline=createEcgIngestion({sourceId:'fabricated-source'});
  return pipeline.ingestMessage({type:'ecg_batch',device_id:'FABRICATED',session_id:'fixture',samples:Array.from({length:2001},(_,i)=>({
    sample_index:i,time_ms:i*5,value:500+30*Math.sin(i/10),source:'A0',lead:'unknown',acquisition_sampling_rate_hz:200}))}).windows[0];
}
const request=w=>({request_id:'own-fixture-request',generation:1,model_id:ID,window:w});
test('own model remains disabled without selected artifact and never creates Python process at construction',()=>{
  const executor=createOwnModelExecutor({repoRoot,isolated:true});
  assert.equal(executor.capabilities().authorized,false);assert.equal(executor.capabilities().loaded,false);executor.close();
});
test('own variable-count ADC reaches only new injected executor, reference excluded, old FCN remains blocked',async()=>{
  let calls=0,seen;
  const service=createResearchService({repoRoot,isolated:true,ownExecutor:{capabilities:()=>fixture,load:async()=>{},close:()=>{},
    execute:async w=>{calls++;seen=w;return {status:'COMPLETED',predicted_class:'N',scores:[.6,.4]};}}});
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
