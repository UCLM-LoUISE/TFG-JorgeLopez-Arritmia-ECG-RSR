const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const a = require('./libraryAuthority');
const catalog = require('./mitbihCatalog.json');
const POLICY_PATH = 'backend/src/research/mitbihDemoPolicy.json';
const GRANT_PATH = 'private/mitbih-demo/authorization.json';
const fail = code => Object.assign(new Error(code), {code, statusCode:403});
function identity(root) {
  const bytes = a.readChecked(root, POLICY_PATH, 20000), policy = a.strictJson(bytes.toString());
  return {policy, policyHash:a.digest(bytes), runtime:a.digest(policy.runtime_files.map(p=>a.digest(a.readChecked(root,p,300000))).join(':'))};
}
function validateGrant(g, {policyHash, runtime, policy}, now=Date.now()) {
  const keys='schema campaign_id purpose approved revoked author issued_at expires_at policy_sha256 runtime_sha256 max_forwards windows'.split(' ');
  if (!g || Object.keys(g).sort().join()!==keys.sort().join() || g.schema!=='mitbih_fcn_demo_go/1.1.0' ||
      g.campaign_id!=='mitbih-demo-fcn42-epoch14-v1' || g.purpose!=='local_software_demonstration_only' || g.approved!==true || g.revoked!==false ||
      typeof g.author!=='string' || !g.author.trim() || g.author.length>200 || g.policy_sha256!==policyHash || g.runtime_sha256!==runtime) throw fail('INVALID_GO');
  for (const s of [g.issued_at,g.expires_at]) if(typeof s!=='string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(s) || !Number.isFinite(Date.parse(s)) || new Date(s).toISOString().replace('.000Z','Z')!==s) throw fail('INVALID_GO');
  const start=Date.parse(g.issued_at),end=Date.parse(g.expires_at);
  if(end<=start || end-start>86400000 || now<start || now>=end) throw fail('GO_EXPIRED_OR_NOT_YET_VALID');
  if(!Number.isInteger(g.max_forwards) || g.max_forwards<1 || g.max_forwards>Math.min(60,policy.max_forwards) ||
     !Array.isArray(g.windows) || g.windows.length!==g.max_forwards)throw fail('INVALID_GO_SCOPE');
  const seen=new Set();
  for(const w of g.windows){
    if(!w || Object.keys(w).sort().join()!=='channel,end_tick,record_id,start_tick')throw fail('INVALID_GO_SCOPE');
    const record=catalog.records.find(r=>r.record_id===w.record_id), key=`${w.record_id}:${w.channel}:${w.start_tick}`;
    if(!record || !['train','validation'].includes(record.split) || !policy.records.includes(w.record_id) ||
       !Number.isInteger(w.channel) || !record.channels.some(c=>c.index===w.channel&&c.name==='MLII') ||
       !Number.isInteger(w.start_tick) || !Number.isInteger(w.end_tick) || w.start_tick%3600!==0 ||
       w.start_tick<policy.start_tick || w.end_tick>policy.end_tick || w.end_tick-w.start_tick!==3600 || seen.has(key))throw fail('INVALID_GO_SCOPE');
    seen.add(key);
  }
  return g;
}
function authority(root, isolated=false) {
  if(isolated) throw fail('ISOLATED_FIXTURE_ONLY');
  const id=identity(root),bytes=a.readChecked(root,GRANT_PATH,12000,true);
  return {...id, grant:validateGrant(a.strictJson(bytes.toString()),id), hash:a.digest(bytes)};
}
function createDemo({repoRoot, isolated=false}={}) {
  let child=null,pending=null,loaded=null,output='',closing=null;
  const stop=async()=>{
    loaded=null;
    if (!child) return closing;
    const old=child;child=null;
    closing=new Promise(resolve=>{old.once('close',resolve);old.kill('SIGKILL');});
    if(pending){pending.reject(fail('DEMO_CANCELLED'));pending=null;}
    await closing;closing=null;
  };
  function rpc(message,signal) {
    if(pending) return Promise.reject(fail('DEMO_BUSY'));
    if(signal?.aborted) return Promise.reject(fail('DEMO_CANCELLED'));
    return new Promise((resolve,reject)=>{
      const abort=()=>{void stop();};
      const timer=setTimeout(abort,30000);
      const memory=setInterval(()=>{try { const text=fs.readFileSync(`/proc/${child.pid}/status`,'utf8');
        const rss=Number(text.match(/^VmRSS:\s+(\d+)/m)?.[1])*1024;
        if(rss>1073741824)void stop();
      } catch { /* exit handled by close */ }},100);
      const clear=()=>{clearTimeout(timer);clearInterval(memory);signal?.removeEventListener('abort',abort);};
      pending={resolve:r=>{clear();resolve(r);},reject:e=>{clear();reject(e);}};
      signal?.addEventListener('abort',abort,{once:true});
      child.stdin.write(JSON.stringify(message)+'\n');
    });
  }
  function capabilities() {
    try { const auth=authority(repoRoot,isolated);return {available:true,loaded:loaded===auth.hash,campaign_id:auth.policy.campaign_id,
      max_forwards:auth.grant.max_forwards,global_max_forwards:auth.policy.max_forwards,windows:auth.grant.windows,
      expires_at:auth.grant.expires_at,records:auth.policy.records,policy_sha256:auth.policyHash,runtime_sha256:auth.runtime}; }
    catch(e){return {available:false,loaded:false,reason:e.code==='ENOENT'?'GO_PENDING':e.code||'INVALID_GO',max_forwards:60};}
  }
  async function load({signal}={}) {
    const auth=authority(repoRoot,isolated);
    if(pending || closing)throw fail('DEMO_BUSY');
    if(child){if(loaded===auth.hash)return {loaded:true};await stop();}
    output='';
    child=spawn(path.join(repoRoot,'.venv-ritmos/bin/python'),['-B','-m','rhythm.mitbih_demo'],{cwd:repoRoot,
      env:{...process.env,PYTHONPATH:path.join(repoRoot,'ml/src'),PYTHONDONTWRITEBYTECODE:'1',CUDA_VISIBLE_DEVICES:'',OMP_NUM_THREADS:'4',OPENBLAS_NUM_THREADS:'1',MKL_NUM_THREADS:'4'},stdio:['pipe','pipe','pipe']});
    const workerProcess=child;
    workerProcess.stdout.on('data',bytes=>{
      output+=bytes;
      if(Buffer.byteLength(output)>256000){void stop();return;}
      const index=output.indexOf('\n');if(index<0)return;
      const line=output.slice(0,index);output=output.slice(index+1);
      const call=pending;pending=null;
      try {const parsed=a.strictJson(line);if(parsed.ok)call?.resolve(parsed.result);else call?.reject(fail(parsed.code||'DEMO_REJECTED'));}
      catch{call?.reject(fail('INVALID_WORKER_RESPONSE'));void stop();}
    });
    workerProcess.stderr.resume();
    const exited=()=>{if(child===workerProcess){child=null;loaded=null;if(pending){pending.reject(fail('DEMO_WORKER_STOPPED'));pending=null;}}};
    workerProcess.on('error',exited);workerProcess.on('close',exited);workerProcess.stdin.on('error',exited);
    try{const result=await rpc({op:'load'},signal);if(authority(repoRoot,isolated).hash!==auth.hash)throw fail('AUTHORITY_CHANGED');loaded=auth.hash;return result;}
    catch(e){await stop();throw e;}
  }
  async function predict(window,{signal}={}) {
    const auth=authority(repoRoot,isolated);
    if(!child||loaded!==auth.hash)throw fail('EXPLICIT_ACTIVATION_REQUIRED');
    if(pending)throw fail('DEMO_BUSY');
    try {const result=await rpc({op:'predict',window},signal);
      if(authority(repoRoot,isolated).hash!==auth.hash || result.artificial!==false || result.status!=='COMPLETED' ||
        result.checkpoint_sha256!==auth.policy.artifacts.checkpoint.sha256 || JSON.stringify(result.binding)!==JSON.stringify(Object.fromEntries(Object.entries(window).filter(([k])=>k!=='X'))))throw fail('RESULT_BINDING_MISMATCH');
      return result;
    }catch(e){await stop();throw e;}
  }
  return {capabilities,load,predict,stop,close:stop};
}
module.exports={identity,validateGrant,authority,createDemo,POLICY_PATH,GRANT_PATH};
