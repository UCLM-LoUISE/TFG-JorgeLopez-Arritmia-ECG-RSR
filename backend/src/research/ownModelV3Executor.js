// Academic local v3: a new operational identity; historical campaigns are read-only.
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const {randomBytes} = require('node:crypto');
const {isDeepStrictEqual} = require('node:util');
const {safeFile} = require('./ownModelExecutor');
const {canonical,sha256} = require('./artifactRegistry');
const temporal=require('./v3TemporalPolicy');
const contexts=require('./v3ContextPolicy');
const ID='own-nafib-c1-mean3-v3', VERSION='20261030-v3-local', SERVICE='own-nafib-service/3.0.0';
const CAMPAIGN='own-nafib-v3-local-20261030';
const DIRECTORY='ml/models/rhythm_v1/own_nafib_20261030_v3_local';
const DEFAULT_MANIFEST=`${DIRECTORY}/selected.json`;
const SCIENTIFIC_PROTOCOL='ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json';
const SESSION_DIRECTORY='private/own-nafib-v3-local/sessions';
const TAU=0.21533401574318606, TAU_HEX='0x1.b9010a5aaaaaap-3';
const FORMULA='math.fsum([float(s42), float(s43), float(s44)]) / 3.0';
const HASH=/^[a-f0-9]{64}$/, UUID=/^[a-f0-9]{32}$/;
const MEMBER_KEYS=['configuration','seed','epoch','checkpoint_path','checkpoint_sha256'];
const REQUIRED_IMPLEMENTATION=['own_model','own_preparation','own_preparation_v2','own_worker','own_ensemble_v3','own_decision_v2','own_worker_v3','own_sessions_v3','own_export_v3'].map(name=>`ml/src/rhythm/${name}.py`);
const DEVELOPMENT=new Set('100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234 108 116 118 203 209 212 217 233'.split(' '));
const failure=(code,statusCode=403)=>Object.assign(new Error(code),{code,statusCode});
const requireValue=(condition,code)=>{if(!condition)throw failure(code);};
function exists(filename){try{fs.lstatSync(filename);return true;}catch(error){if(error.code==='ENOENT')return false;throw error;}}
function readPinned(root,filename,digest,limit=2*1024*1024){
  requireValue(HASH.test(digest||''),'own_v3_artifact_identity');
  const bytes=safeFile(root,filename,limit);requireValue(sha256(bytes)===digest,'own_v3_artifact_changed');
  try{return JSON.parse(bytes);}catch{throw failure('own_v3_artifact_json');}
}
function selectedArtifactV3(root,manifestPath=DEFAULT_MANIFEST){
  requireValue(manifestPath===DEFAULT_MANIFEST,'own_v3_manifest_path');
  if([SESSION_DIRECTORY,DIRECTORY].some(directory=>exists(path.join(root,directory,'STOP'))))throw failure('own_v3_stopped');
  const bytes=safeFile(root,manifestPath,131072);let m;try{m=JSON.parse(bytes);}catch{throw failure('own_v3_manifest_invalid');}
  requireValue(m?.schema==='own_nafib_selected/3.0.0'&&m.model_id===ID&&m.model_version===VERSION&&m.service_revision===SERVICE&&m.campaign_id===CAMPAIGN&&
    m.authorized===true&&m.experimental===true&&m.clinical_validated===false&&m.test_executed===false&&m.device_efficacy==='NOT_EVALUABLE'&&
    m.scientific_freeze==='FREEZE_BLOCKED'&&m.academic_D02==='PENDING_ACADEMIC_SCOPE_RESOLUTION'&&
    isDeepStrictEqual(m.source_profiles,['mitbih_mlii','device_adc'])&&HASH.test(m.ensemble_sha256||'')&&
    typeof m.preparation?.version==='string'&&HASH.test(m.preparation?.sha256||'')&&
    REQUIRED_IMPLEMENTATION.every(filename=>HASH.test(m.implementation?.[filename]||'')),'own_v3_manifest_invalid');
  for(const[filename,digest]of Object.entries(m.implementation)){
    requireValue(filename.startsWith('ml/src/rhythm/')&&filename.endsWith('.py')&&HASH.test(digest),'own_v3_implementation_identity');
    requireValue(sha256(safeFile(root,filename,2*1024*1024))===digest,'own_v3_implementation_changed');
  }
  const scientific=m.scientific_origin;
  requireValue(scientific?.protocol_path===SCIENTIFIC_PROTOCOL&&scientific.candidate_id==='own-nafib-c1-mean3-fp-v3'&&
    scientific.status==='FP_TARGET_NOT_MET'&&scientific.selected_policy===null,'own_v3_scientific_origin');
  const protocol=readPinned(root,scientific.protocol_path,scientific.protocol_sha256);
  requireValue(protocol.model_id==='own-nafib-c1-mean3-fp-v3'&&protocol.formula===FORMULA&&
    protocol.preparation?.version===m.preparation.version&&protocol.preparation?.sha256===m.preparation.sha256&&
    isDeepStrictEqual(protocol.class_order,['N','AFIB']),'own_v3_scientific_origin');
  requireValue(Array.isArray(m.members)&&m.members.length===3,'own_v3_members_invalid');
  const epochs=[6,5,13];
  for(let i=0;i<3;i++){
    const member=m.members[i],seed=42+i,original=protocol.members?.[i];
    requireValue(member&&Object.keys(member).length===MEMBER_KEYS.length&&member.configuration==='C1'&&member.seed===seed&&member.epoch===epochs[i]&&
      member.checkpoint_path===`ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed${seed}/checkpoint.pt`&&
      HASH.test(member.checkpoint_sha256||'')&&MEMBER_KEYS.every(key=>member[key]===original?.[key]),'own_v3_members_invalid');
    requireValue(sha256(safeFile(root,member.checkpoint_path,32*1024*1024))===member.checkpoint_sha256,'own_v3_checkpoint_changed');
  }
  const ensemble={model_id:ID,model_version:VERSION,service_revision:SERVICE,members:m.members,preparation:m.preparation};
  requireValue(sha256(canonical(ensemble))===m.ensemble_sha256,'own_v3_ensemble_changed');
  const origin=m.checkpoint_origin;
  requireValue(origin?.campaign_id==='own-nafib-20261030-v1'&&HASH.test(origin.config_sha256||'')&&
    ['ml/src/rhythm/own_model.py','ml/src/rhythm/own_preparation.py'].every(name=>origin.implementation?.[name]===m.implementation[name])&&
    sha256(safeFile(root,'ml/configs/rhythm_v1/own_nafib_20261030_v1.json',2*1024*1024))===origin.config_sha256,'own_v3_checkpoint_origin');
  const ref=m.decision_policy;
  requireValue(ref?.path===`${DIRECTORY}/decision-policy.json`&&ref.id==='own-nafib-c1-mean3-v3/local-academic/20261030'&&HASH.test(ref.sha256||''),'own_v3_policy_identity');
  const policy=readPinned(root,ref.path,ref.artifact_sha256,65536);
  requireValue(policy.schema==='own_nafib_runtime_policy/3.0.0'&&policy.policy_id===ref.id&&policy.sha256===ref.sha256&&policy.service_revision===SERVICE&&
    policy.ensemble_sha256===m.ensemble_sha256&&policy.preparation_sha256===m.preparation.sha256&&policy.formula===FORMULA&&
    isDeepStrictEqual(policy.class_order,['N','AFIB'])&&isDeepStrictEqual(policy.member_seeds,[42,43,44])&&
    policy.tau===TAU&&policy.tau_hex===TAU_HEX&&policy.comparison==='>'&&policy.tie==='N','own_v3_policy_invalid');
  // Python also validates canonical policy serialization, member metadata and historical provenance.
  return {manifest:m,manifestHash:sha256(bytes),manifestPath,policy};
}
function normalizeScope(scope,{now=Date.now(),purpose='manual_demo'}={}){
  const allowed=['source_type','source_ref','signal_epoch_id','clock_id','channel_ref','execution_id','start_tick','end_tick','ticks_per_second','record_id','temporal_policy_ref','grid_origin_tick',...contexts.PROFILE_KEYS];
  requireValue(scope&&typeof scope==='object'&&!Array.isArray(scope)&&Object.keys(scope).every(key=>allowed.includes(key)),'own_v3_scope_invalid');
  for(const key of ['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id'])requireValue(typeof scope[key]==='string'&&scope[key].length>0&&scope[key].length<=512&&!scope[key].includes('\0'),'own_v3_scope_invalid');
  requireValue(['annotated_reference','capture_replay','live'].includes(scope.source_type)&&
    ['start_tick','end_tick','ticks_per_second'].every(key=>Number.isSafeInteger(scope[key])&&scope[key]>=0)&&scope.ticks_per_second>0&&scope.ticks_per_second<=1000000&&
    scope.end_tick>scope.start_tick,'own_v3_scope_invalid');
  const seconds=(scope.end_tick-scope.start_tick)/scope.ticks_per_second;
  const profile=temporal.hasTemporalScope(scope)?contexts.policyFor(scope.temporal_policy_ref):null;
  if(contexts.hasProfile(scope)||profile?.context_seconds!==10&&profile)
    requireValue(contexts.PROFILE_KEYS.every(key=>Object.hasOwn(scope,key))&&scope.context_seconds===profile?.context_seconds&&
      scope.stride_seconds===profile?.stride_seconds&&scope.alignment_rule==='end_original_grid'&&
      scope.adapter_revision===contexts.contract.adapter_revision&&HASH.test(scope.profile_preparation_sha256||''),
    'own_v3_context_profile_binding');
  requireValue(seconds>=(profile?.context_seconds||10)&&seconds<=(scope.source_type==='live'?1800:86400),'own_v3_scope_duration');
  if(scope.source_type==='annotated_reference')requireValue(DEVELOPMENT.has(scope.record_id)&&scope.source_ref===`mitbih_original/1.0.0/${scope.record_id}`,'own_reserved_or_excluded_record');
  else requireValue(!Object.hasOwn(scope,'record_id'),'own_v3_scope_invalid');
  const max_windows=temporal.hasTemporalScope(scope)?contexts.eligibleWindows(scope):Math.ceil(seconds/10);
  requireValue(max_windows>0,'own_v3_scope_no_eligible_windows');
  return {...scope,max_windows,expires_at_unix_ms:now+(scope.source_type==='live'?1800:86400)*1000,purpose};
}
function stopFile(root,sessionId){
  requireValue(UUID.test(sessionId||''),'own_v3_session_invalid');
  const base=fs.realpathSync(root);let cursor=base;
  for(const part of `${SESSION_DIRECTORY}/${sessionId}`.split('/')){
    cursor=path.join(cursor,part);const stat=fs.lstatSync(cursor);requireValue(stat.isDirectory()&&!stat.isSymbolicLink(),'own_v3_session_path');
  }
  const target=path.join(cursor,'STOP');
  try {const fd=fs.openSync(target,fs.constants.O_WRONLY|fs.constants.O_CREAT|fs.constants.O_EXCL|fs.constants.O_NOFOLLOW,0o600);
    try{fs.writeSync(fd,'Stopped by local application\n');fs.fsyncSync(fd);}finally{fs.closeSync(fd);}
    const directory=fs.openSync(cursor,'r');try{fs.fsyncSync(directory);}finally{fs.closeSync(directory);}
  } catch(error){if(error.code!=='EEXIST')throw error;const stat=fs.lstatSync(target);requireValue(stat.isFile()&&!stat.isSymbolicLink()&&stat.nlink===1,'own_v3_session_path');}
}
function createOwnModelV3Executor({repoRoot,isolated=false,manifestPath=DEFAULT_MANIFEST,spawnWorker=spawn,
  readArtifact=selectedArtifactV3,now=Date.now,purpose='manual_demo',rpcTimeoutMs=30000}={}){
  requireValue(['manual_demo','verification'].includes(purpose),'own_v3_purpose');
  let child=null,pending=null,loadedHash=null,output='',session=null,starting=false;
  let preparation=null,preparationError=null;
  const residentIdentity=selected=>`${selected.manifestHash}:${selected.runtime?.sha256||'legacy'}`;
  function state(){try{if(isolated)throw failure('own_isolated_fixture_only');return{...readArtifact(repoRoot,manifestPath),runtime:contexts.runtimeIdentity(repoRoot)||temporal.runtimeIdentity(repoRoot)};}catch(error){return{error:error.code||'own_v3_artifact_unavailable'};}}
  function capabilities(){const selected=state(),m=selected.manifest,identity=residentIdentity(selected),loaded=Boolean(m&&child&&loadedHash===identity);
    const identityConflict=Boolean(m&&((preparation&&preparation.manifestHash!==identity)||(loadedHash&&loadedHash!==identity)));
    const temporal_policies=m?(selected.runtime?temporal.contract.policies:[temporal.policyFor(temporal.contract.default_ref)]):[];
    const context_profiles=m&&selected.runtime?.revision===contexts.RUNTIME_REVISION?contexts.contract.policies.map(p=>contexts.profileFor(p.ref,m)):[];
    const sourcePolicies=Object.fromEntries(['annotated_reference','capture_replay','live'].map(source=>[source,
      (m?.source_profiles?.includes(source==='annotated_reference'?'mitbih_mlii':'device_adc')?(context_profiles.length?context_profiles:temporal_policies):[]).map(p=>p.ref)]));
    const preparation_state=!m?'ERROR':loaded?'READY':identityConflict?'ERROR':preparation?'PREPARING':preparationError?'ERROR':'NOT_PREPARED';
    const preparation_error=preparation_state!=='ERROR'?null:!m?selected.error:identityConflict?'own_v3_preparation_identity_conflict':preparationError;
    return{id:ID,version:VERSION,service_revision:SERVICE,kind:'own_experimental',label:'CNN 1D multiescala · ensemble v3',
      hash:m?.ensemble_sha256||sha256('own-v3:unavailable'),ensemble_sha256:m?.ensemble_sha256||null,
      manifest_sha256:selected.manifestHash||null,campaign_id:CAMPAIGN,authorized:Boolean(m),loaded,available:Boolean(m&&loaded),load_allowed:Boolean(m),
      preparation_state,preparation_error,
      temporal_policies:structuredClone(temporal_policies),
      temporal_policy_sources:sourcePolicies,
      ...(context_profiles.length?{context_profiles:structuredClone(context_profiles),context_profile_sources:sourcePolicies,context_profile_inputs:{
        annotated_reference:{name:'MLII',lead:'MLII',unit:'mV',ticks_per_second:360},
        capture_replay:{name:'A0',lead:'unknown',unit:'ADC_count',ticks_per_second:1000},
        live:{name:'A0',lead:'unknown',unit:'ADC_count',ticks_per_second:1000}}}:{}),
      temporal_runtime_revision:selected.runtime?.revision||null,temporal_runtime_sha256:selected.runtime?.sha256||null,
      state:!m?selected.error:pending?'BUSY':!loaded?'EXPLICIT_LOAD_REQUIRED':session?.status==='ACTIVE'?'SESSION_ACTIVE':'SESSION_REQUIRED',
      class_order:['N','AFIB'],source_profiles:m?.source_profiles||[],preparation_ref:m?.preparation?.version||null,preparation_sha256:m?.preparation?.sha256||null,
      decision_policy_id:m?.decision_policy?.id||null,decision_policy_sha256:m?.decision_policy?.sha256||null,decision_tau:selected.policy?.tau??null,
      members:m?.members?.map(({configuration,seed,epoch,checkpoint_sha256})=>({configuration,seed,epoch,checkpoint_sha256}))||[],
      session:session?structuredClone(session):null,clinical:false,device_efficacy:'NOT_EVALUABLE',historical_status:'FP_TARGET_NOT_MET'};}
  function markStopped(){if(session?.session_id){try{stopFile(repoRoot,session.session_id);}catch(error){if(error.code!=='ENOENT')throw error;}session={...session,status:'STOPPED'};}}
  function close(error=failure('own_v3_worker_closed')){try{markStopped();}finally{
    const previous=pending,old=child;pending=null;child=null;loadedHash=null;output='';preparation=null;preparationError=error.code||'own_v3_worker_closed';
    previous?.finish(error);old?.kill('SIGKILL');}}
  function rpc(message,signal){
    if(signal?.aborted)return Promise.reject(failure('own_v3_cancelled'));
    if(pending)return Promise.reject(failure('own_v3_busy',429));
    if(!child)return Promise.reject(failure('own_explicit_load_required'));
    let token;const current=child;
    const promise=new Promise((resolve,reject)=>{
      const abort=()=>{if(child!==current||pending!==token)return;if(message.op==='load'){close();return;}try{markStopped();}catch{close();}};
      const timer=setTimeout(()=>{if(child===current&&pending===token)close(failure('own_v3_worker_timeout',504));},rpcTimeoutMs);
      token={finish(error,result){clearTimeout(timer);signal?.removeEventListener('abort',abort);if(pending===token)pending=null;
        if(signal?.aborted)reject(failure('own_v3_cancelled'));else error?reject(error):resolve(result);}};
      pending=token;signal?.addEventListener('abort',abort,{once:true});
      current.stdin.write(JSON.stringify(message)+'\n',error=>{if(error&&child===current&&pending===token)close();});
    });token.promise=promise;return promise;
  }
  function startWorker(runtime){child=spawnWorker(path.join(repoRoot,'.venv-ritmos/bin/python'),['-B','-m',runtime?.revision===contexts.RUNTIME_REVISION?'rhythm.own_worker_e4c2':runtime?'rhythm.own_worker_e4b':'rhythm.own_worker_v3'],{
    cwd:repoRoot,stdio:['pipe','pipe','pipe'],env:{...process.env,PYTHONPATH:path.join(repoRoot,'ml/src'),PYTHONDONTWRITEBYTECODE:'1',CUDA_VISIBLE_DEVICES:'',OMP_NUM_THREADS:'4',OPENBLAS_NUM_THREADS:'4',MKL_NUM_THREADS:'4'}});
    const current=child;child.stderr.resume();
    for(const emitter of [child,child.stdin])emitter.on('error',error=>{if(child===current)close(failure(error.code==='ENOENT'?'own_v3_environment_unavailable':'own_v3_worker_closed'));});
    child.on('exit',()=>{if(child===current)close();});
    child.stdout.on('data',bytes=>{if(child!==current)return;output+=bytes;if(Buffer.byteLength(output)>1024*1024){close();return;}
      const end=output.indexOf('\n');if(end<0)return;
      try{const reply=JSON.parse(output.slice(0,end));output=output.slice(end+1);if(!pending||typeof reply.ok!=='boolean'){close();return;}
        pending.finish(reply.ok?null:failure(typeof reply.error==='string'?reply.error:'own_v3_worker_error'),reply.result);
      }catch{close();}});
  }
  function unchanged(selection,signal){const after=state();if(signal?.aborted||!after.manifest||residentIdentity(after)!==residentIdentity(selection)){const error=failure(signal?.aborted?'own_v3_cancelled':after.error||'own_v3_authority_changed');close(error);throw error;}}
  // A request cancellation only stops that caller's wait. The resident belongs
  // to the service, so even with no remaining waiters preparation completes or
  // times out. This avoids reloads when tabs close or React remounts.
  function waitForPreparation(promise,signal){
    if(!signal)return promise;
    if(signal.aborted)return Promise.reject(failure('own_v3_cancelled',499));
    return new Promise((resolve,reject)=>{
      const abort=()=>{signal.removeEventListener('abort',abort);reject(failure('own_v3_cancelled',499));};
      signal.addEventListener('abort',abort,{once:true});
      promise.then(value=>{signal.removeEventListener('abort',abort);resolve(value);},error=>{signal.removeEventListener('abort',abort);reject(error);});
    });
  }
  async function load({signal}={}){
    if(signal?.aborted)throw failure('own_v3_cancelled',499);
    const selected=state();if(!selected.manifest)throw failure(selected.error);
    // A running prediction does not invalidate the already confirmed resident.
    // In particular, load never changes or reopens a hot session.
    if(child&&loadedHash===residentIdentity(selected))return capabilities();
    if(preparation){
      requireValue(preparation.manifestHash===residentIdentity(selected),'own_v3_preparation_identity_conflict');
      return waitForPreparation(preparation.promise,signal);
    }
    if(loadedHash&&(session?.status==='ACTIVE'||starting||pending))throw failure('own_v3_preparation_identity_conflict',409);
    if(pending)throw failure('own_v3_busy',429);
    close();preparationError=null;
    const task={manifestHash:residentIdentity(selected),promise:null};preparation=task;
    task.promise=(async()=>{
      let current;
      try{
        startWorker(selected.runtime);current=child;
        const ack=await rpc({op:'load',repo_root:repoRoot,manifest_path:manifestPath,manifest_sha256:selected.manifestHash,
          ...(selected.runtime?{runtime_implementation:selected.runtime.implementation}:{})});
        requireValue(preparation===task&&child===current&&ack?.model_id===ID&&ack.loaded===true&&ack.forwards===0&&ack.members_loaded===3,'own_v3_load_response');
        if(selected.runtime)temporal.verifyRuntimeOutput(ack,selected.runtime);
        unchanged(selected);loadedHash=residentIdentity(selected);preparationError=null;
        return capabilities();
      }catch(error){
        // Older completions must never close a replacement worker or change its
        // preparation state after timeout/close followed by an explicit retry.
        if(preparation===task&&(!current||child===current))close(error);
        throw error;
      }finally{if(preparation===task)preparation=null;}
    })();
    return waitForPreparation(task.promise,signal);
  }
  async function startSession(input,{signal}={}){
    requireValue(!starting,'own_v3_busy');starting=true;
    let session_id;
    try{
      const selected=state();if(!selected.manifest)throw failure(selected.error);
      requireValue(child&&loadedHash===residentIdentity(selected),'own_explicit_load_required');
      const scope=normalizeScope(input,{now:now(),purpose});
      if(temporal.hasTemporalScope(scope))requireValue(Boolean(selected.runtime),'own_v3_temporal_runtime_required');
      if(selected.runtime?.revision===contexts.RUNTIME_REVISION)
        contexts.validateProfile(scope,selected.manifest,{required:true});
      if(contexts.hasProfile(scope)||contexts.policyFor(scope.temporal_policy_ref||temporal.contract.default_ref).context_seconds!==10){
        requireValue(selected.runtime?.revision===contexts.RUNTIME_REVISION,'own_v3_context_runtime_required');
        contexts.validateProfile(scope,selected.manifest,{required:true});
      }
      requireValue(capabilities().temporal_policy_sources[scope.source_type]?.includes(scope.temporal_policy_ref||temporal.contract.default_ref),
        'own_v3_temporal_policy_unsupported');
      // This is an explicit new-session POST. It stops an older session retained
      // after a page refresh; GET/load never reopen or resume that old session.
      if(session?.status==='ACTIVE')await stopSession(session.session_id);
      requireValue(!pending&&child&&loadedHash===residentIdentity(selected),'own_v3_busy');
      if(signal?.aborted)throw failure('own_v3_cancelled');
      session_id=randomBytes(16).toString('hex');
      session={session_id,status:'STARTING',scope,member_forwards:0,operations:0};
      const ack=await rpc({op:'start_session',session_id,scope},signal);
      requireValue(ack?.session_id===session_id&&ack.status==='ACTIVE'&&ack.member_forwards===0&&ack.operations===0&&isDeepStrictEqual(ack.scope,scope),'own_v3_session_response');
      session=structuredClone(ack);unchanged(selected,signal);return structuredClone(session);
    }catch(error){
      // A cancelled start can finish creating its durable directory after the
      // first cancellation check. Write STOP again after its ACK is consumed.
      if(session_id&&session?.session_id===session_id){markStopped();if(child&&!pending)try{await rpc({op:'stop_session',session_id});}catch{close();}}
      throw error;
    }finally{starting=false;}
  }
  async function stopSession(sessionId){
    requireValue(UUID.test(sessionId||'')&&session?.session_id===sessionId,'own_v3_session_mismatch');markStopped();
    const inflight=pending?.promise;if(inflight)await inflight.catch(()=>{});
    if(child){const ack=await rpc({op:'stop_session',session_id:sessionId});requireValue(ack?.session_id===sessionId&&['STOPPED','COMPLETED','CANCELLED'].includes(ack.status),'own_v3_session_response');session=structuredClone(ack);}
    return structuredClone(session);
  }
  async function execute(window,{signal,session_id}={}){
    const selected=state();if(!selected.manifest)throw failure(selected.error);
    requireValue(child&&loadedHash===residentIdentity(selected),'own_explicit_load_required');
    requireValue(UUID.test(session_id||'')&&session?.session_id===session_id&&session.status==='ACTIVE','own_v3_session_required');
    const scope=session.scope;
    contexts.bindTemporalScope(scope,window);
    contexts.validateTemporalWindow(window,{supportedRefs:capabilities().temporal_policy_sources[scope.source_type]});
    contexts.validateProfile(window,selected.manifest,{required:contexts.hasProfile(scope)});
    contexts.validateSource(window);
    requireValue(scope.expires_at_unix_ms>now(),'own_v3_session_expired');
    requireValue(['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id'].every(key=>window[key]===scope[key])&&
      window.identity?.source_type===scope.source_type&&window.timebase?.ticks_per_second===scope.ticks_per_second&&
      window.start_tick>=scope.start_tick&&window.end_tick<=scope.end_tick,'own_v3_session_scope');
    const current=child,result=await rpc({op:'predict',window,session_id,request_id:randomBytes(16).toString('hex')},signal);
    requireValue(child===current&&session?.session_id===session_id&&session.status==='ACTIVE','own_v3_session_stopped');unchanged(selected,signal);
    if(selected.runtime)temporal.verifyRuntimeOutput(result,selected.runtime);
    if(result?.session?.session_id===session_id){
      requireValue(isDeepStrictEqual(result.session.scope,scope),'own_v3_session_response');session=structuredClone(result.session);
    }
    return result;
  }
  return{capabilities,load,startSession,stopSession,execute,close};
}
module.exports={createOwnModelV3Executor,selectedArtifactV3,normalizeScope,stopFile,ID,VERSION,SERVICE,CAMPAIGN,DIRECTORY,DEFAULT_MANIFEST,SESSION_DIRECTORY,SCIENTIFIC_PROTOCOL,FORMULA,TAU,TAU_HEX};
