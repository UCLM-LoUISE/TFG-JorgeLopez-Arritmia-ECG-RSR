// Coordinator regressions use manufactured bytes/outputs; no ECG or trained weights.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { createEquivalenceCoordinator } = require('../src/research/equivalenceCoordinator');
const { createFcnExecutor, PROFILE, inputHash } = require('../src/research/fcnExecutor');
const { sha256, TEMPORAL_POLICY } = require('../src/research/artifactRegistry');
function write(root, name, value) {
  fs.mkdirSync(path.dirname(path.join(root, name)), { recursive: true, mode: 0o700 });
  const bytes = Buffer.isBuffer(value) ? value : Buffer.from(JSON.stringify(value));
  fs.writeFileSync(path.join(root, name), bytes, { mode: 0o600 }); return sha256(bytes);
}
function setup(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-coordinator-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const dir = 'private/artificial', X = Array.from({length:3600}, (_, i) => (i % 32) / 32);
  const tensor = Buffer.alloc(14400); X.forEach((x, i) => tensor.writeFloatLE(x, 4*i));
  const recipe = {seed:42, fixture_only:true};
  const manifest = { schema:'issue142_fcn_operational/1.0.0', kind:'fixture', approved:true, model_id:'manufactured-fcn', model_version:'artificial-only',
    profile:PROFILE, checkpoint_epoch:14, temporal_policy_ref:TEMPORAL_POLICY, recipe_path:`${dir}/recipe.json`, recipe_sha256:write(root,`${dir}/recipe.json`,recipe),
    paths:{checkpoint:`${dir}/weights`,transform:`${dir}/transform`,executed_config:`${dir}/executed`}, hashes:{},
    source_payloads_path:`${dir}/sources.json`, source_payloads_sha256:write(root,`${dir}/sources.json`,[{artificial:true},{artificial:true}]) };
  for(const key of Object.keys(manifest.paths)) manifest.hashes[key]=write(root,manifest.paths[key], key==='executed_config'?{design:recipe,batch:16}:Buffer.from('FABRICATED'));
  const grant={schema:'issue142_bounded_inference/1.0.0',approved:true,operation:'bounded_fcn_equivalence',author:'FIXTURE ONLY',authorization_id:'coordinator-artificial',
    model_id:manifest.model_id,model_version:manifest.model_version,manifest_sha256:write(root,`${dir}/manifest.json`,manifest),max_forwards:8,routes:['offline','web'],
    tolerances:{atol:0,rtol:0},created_at:new Date(Date.now()-1000).toISOString(),expires_at:new Date(Date.now()+3600000).toISOString(),
    windows:['100','203'].flatMap(record_id=>[0,3600].map(start_tick=>({window_id:`fixture/${record_id}/${start_tick}`,record_id,split:record_id==='100'?'train':'validation',
      source_ref:`fixture/${record_id}`,clock_id:`fixture/${record_id}/clock`,signal_epoch_id:`fixture/${record_id}/epoch`,start_tick,end_tick:start_tick+3600,x_sha256:inputHash(X),tensor_sha256:sha256(tensor)}))) };
  const config={schema:'issue142_fcn_executor_config/1.0.0',manifest_path:`${dir}/manifest.json`,manifest_sha256:grant.manifest_sha256,
    authorization_path:`${dir}/authorization.json`,authorization_sha256:write(root,`${dir}/authorization.json`,grant),state_dir:`${dir}/state`};
  write(root,`${dir}/config.json`,config);
  const windows=grant.windows.map(w=>({...w,X:X.slice(),shape:PROFILE.shape,dtype:'float64',tensor_dtype:'float32',
    time_ticks:Array.from({length:3600},(_,i)=>w.start_tick+i),source_indices:Array.from({length:3600},(_,i)=>w.start_tick+i)}));
  let loads=0, forwards=0, reads=0, mutate=null, delayed=null;
  const factory=options=>createFcnExecutor({...options,workerFactory:()=>{let alive=true;return {get alive(){return alive;},close(){alive=false;},async call(r){
    if(r.op==='load'){loads++;return {loaded:true,forwards:0};}
    forwards++; fs.writeFileSync(path.join(root,config.state_dir,`forward-${r.key}.claim`),r.token,{mode:0o600,flag:'wx'});
    const result={status:'COMPLETED',model_id:manifest.model_id,model_version:manifest.model_version,checkpoint_sha256:manifest.hashes.checkpoint,
      binding:r.binding,tensor_sha256:r.binding.tensor_sha256,route:r.route,class_order:['N','AFIB'],predicted_class:'N',scores:[.5,.5],logits:[0,0],device:'cpu',precision:'float32',batch:1,threads:4,batchnorm_unchanged:true};
    return delayed?delayed(result):result;
  }}}});
  const options={repoRoot:root,artificialDirectory:dir,realExecutor:{capabilities:()=>({authorized:false}),close(){}},executorFactory:factory,
    inputs:async request=>{assert.equal(request.mode,'offline');reads++;const prepared={windows:structuredClone(windows)};if(mutate)mutate(prepared);return prepared;},
    developmentSource:()=>{throw Error('NO_REAL_ECG');}};
  let coordinator=createEquivalenceCoordinator(options);
  t.after(()=>coordinator.close());
  return {root,dir,grant,config,windows,get coordinator(){return coordinator;},counts:()=>({loads,forwards,reads}),
    web:i=>({...windows[i],model_id:manifest.model_id,profile:PROFILE}),
    load:()=>coordinator.executorFor(manifest.model_id).load(),
    changeInputs(fn){mutate=fn;},delay(fn){delayed=fn;},
    revoke(){grant.revoked=true;config.authorization_sha256=write(root,config.authorization_path,grant);write(root,`${dir}/config.json`,config);},
    restart(){coordinator.close();coordinator=createEquivalenceCoordinator(options);},
    state:()=>JSON.parse(fs.readFileSync(path.join(root,config.state_dir,'state.json')))};
}
test('catalog and activation load no weights or forwards; explicit load remains necessary',async t=>{
  const f=setup(t);f.coordinator.models();f.coordinator.snapshot();assert.deepEqual(f.counts(),{loads:0,forwards:0,reads:0});
  await assert.rejects(f.coordinator.executeWeb(f.web(0)),/activation_required/);
  const start=await f.coordinator.start({mode:'artificial'});assert.equal(start.activated,true);assert.equal(start.sources.length,2);
  assert.deepEqual(f.counts(),{loads:0,forwards:0,reads:1});
  await assert.rejects(f.coordinator.offline({}),/explicit_load_required/);await f.load();
  assert.deepEqual(f.counts(),{loads:1,forwards:0,reads:1});
});
for(const first of ['offline','web'])test(`independent inputs and four pairs complete in ${first}-first order, maximum eight`,async t=>{
  const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();
  const web=async()=>{for(let i=0;i<4;i++)await f.coordinator.executeWeb(f.web(i));};
  if(first==='offline')await f.coordinator.offline({});else await web();
  let status=f.coordinator.snapshot().campaign;assert.equal(status.status,'PENDING');assert.equal(status.completed_pairs,0);assert.equal(status.forwards_reserved,4);
  if(first==='offline')await web();else await f.coordinator.offline({});
  status=f.coordinator.snapshot().campaign;assert.equal(status.status,'COMPLETED');assert.equal(status.completed_pairs,4);assert.equal(f.counts().forwards,8);
  await web();await f.coordinator.offline({});assert.equal(f.counts().forwards,8);assert.ok(f.counts().reads>=3);
});
test('restart restores conserved half-pair only after explicit activation, never regenerates budget',async t=>{
  const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();await f.coordinator.executeWeb(f.web(0));f.restart();
  assert.equal(f.coordinator.snapshot().activated,false);await assert.rejects(f.coordinator.executeWeb(f.web(0)),/activation_required/);
  await f.coordinator.start({mode:'artificial'});const cached=await f.coordinator.executeWeb(f.web(0));
  assert.equal(cached.reused,true);assert.equal(f.counts().forwards,1);assert.equal(f.coordinator.snapshot().campaign.completed_pairs,0);
});
test('new offline input corruption after first consumption stops before further forwards',async t=>{
  const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();await f.coordinator.executeWeb(f.web(0));
  f.changeInputs(p=>{p.windows[1].X[0]+=1;});await assert.rejects(f.coordinator.offline({}),/input_identity_mismatch/);
  assert.equal(f.state().stopped,true);assert.equal(f.counts().forwards,1);
  await assert.rejects(f.coordinator.executeWeb(f.web(1)));assert.equal(f.counts().forwards,1);
});
test('web input or tick corruption stops before forward, never substitutes offline output',async t=>{
  for(const key of ['X','time_ticks','source_indices']){
    const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();await f.coordinator.offline({});
    const w=f.web(0);w[key]=w[key].slice();w[key][0]+=1;
    await assert.rejects(f.coordinator.executeWeb(w),/input_mismatch/);assert.equal(f.counts().forwards,4);assert.equal(f.state().stopped,true);
  }
});
test('cancellation before first reservation consumes zero; after consumption stops durably',async t=>{
  const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();
  const cancelled=new AbortController();cancelled.abort();await assert.rejects(f.coordinator.executeWeb(f.web(0),{signal:cancelled.signal}),/cancelled/);
  assert.equal(f.counts().forwards,0);await f.coordinator.executeWeb(f.web(0));
  await assert.rejects(f.coordinator.executeWeb(f.web(1),{signal:cancelled.signal}),/cancelled/);
  assert.equal(f.state().stopped,true);assert.equal(f.counts().forwards,1);
});
test('busy malformed web client leaves legitimate first operation intact',async t=>{
  const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();let resolve;
  f.delay(result=>new Promise(r=>{resolve=()=>r(result);}));const running=f.coordinator.executeWeb(f.web(0));
  const bad=f.web(1);bad.X=[0];await assert.rejects(f.coordinator.executeWeb(bad),/busy/);resolve();await running;
  assert.equal(f.state().stopped,false);assert.equal(f.counts().forwards,1);
});
test('repeated preparation with invalid input preserves earlier evidence and stops campaign',async t=>{
  const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();await f.coordinator.executeWeb(f.web(0));
  f.changeInputs(p=>{p.windows.pop();});await assert.rejects(f.coordinator.start({mode:'artificial'}),/inputs_incomplete/);
  assert.equal(f.state().stopped,true);assert.equal(f.counts().forwards,1);
});
test('revocation blocks active campaign and does not renew fixture permission on restart',async t=>{
  const f=setup(t);await f.coordinator.start({mode:'artificial'});await f.load();await f.coordinator.executeWeb(f.web(0));f.revoke();
  await assert.rejects(f.coordinator.executeWeb(f.web(1)),/authorization_invalid/);assert.equal(f.coordinator.snapshot().campaign.status,'BLOCKED');
  const before=fs.readFileSync(path.join(f.root,f.config.authorization_path),'utf8');f.restart();await assert.rejects(f.coordinator.start({mode:'artificial'}),/not_authorized/);
  assert.equal(fs.readFileSync(path.join(f.root,f.config.authorization_path),'utf8'),before);assert.equal(f.counts().forwards,1);
});
test('browser cannot supply config paths or custom campaign scope to activation',async t=>{
  const f=setup(t);for(const request of [{mode:'artificial',path:'private/other'},{mode:'artificial',max_forwards:80},{mode:'test'}])
    await assert.rejects(f.coordinator.start(request),/invalid_comparison_request/);
  assert.deepEqual(f.counts(),{loads:0,forwards:0,reads:0});
});
