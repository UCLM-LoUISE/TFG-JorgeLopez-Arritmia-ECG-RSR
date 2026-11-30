// Operational timing is independent of the unchanged model/preparation identity.
const contract=require('../../../shared/v3TemporalPolicies.json');
const {canonical,sha256}=require('./artifactRegistry');
const {safeFile}=require('./ownModelExecutor');
const CONTRACT_SHA256=sha256(require('node:fs').readFileSync(require('node:path').resolve(__dirname,'../../../shared/v3TemporalPolicies.json')));
const RUNTIME_REVISION='own-v3-cadence-e4b/1.0.0';
const RUNTIME_FILES=['ml/src/rhythm/own_temporal_v3.py','ml/src/rhythm/own_sessions_e4b.py',
  'ml/src/rhythm/own_worker_e4b.py','shared/v3TemporalPolicies.json'];
const failure=code=>Object.assign(new Error(code),{code,statusCode:403});
const requireValue=(value,code)=>{if(!value)throw failure(code);};
function policyFor(ref){const policy=contract.policies.find(item=>item.ref===ref);
  requireValue(policy&&policy.context_seconds===10&&[5,10].includes(policy.stride_seconds),'own_v3_temporal_policy_invalid');return policy;}
function runtimeIdentity(root){
  // An older installation without this complete extension keeps its historical
  // 10/10 worker. Partial installations are never advertised as 10/5 capable.
  let implementation;
  try{implementation=Object.fromEntries(RUNTIME_FILES.map(filename=>[filename,sha256(safeFile(root,filename,1024*1024))]));}
  catch(error){if(error.code==='ENOENT')return null;throw error;}
  requireValue(implementation['shared/v3TemporalPolicies.json']===CONTRACT_SHA256,
    'own_v3_temporal_contract_changed');
  return{implementation,revision:RUNTIME_REVISION,sha256:sha256(canonical(implementation)),
    contract_sha256:implementation['shared/v3TemporalPolicies.json']};
}
function hasTemporalScope(scope){return Object.hasOwn(scope,'temporal_policy_ref')||Object.hasOwn(scope,'grid_origin_tick');}
function eligibleWindows(scope){
  const policy=policyFor(scope.temporal_policy_ref),frequency=scope.ticks_per_second,origin=scope.grid_origin_tick;
  requireValue(Object.hasOwn(scope,'temporal_policy_ref')&&Number.isSafeInteger(origin)&&origin>=0&&origin<=scope.start_tick,'own_v3_temporal_scope_invalid');
  requireValue(scope.source_type==='annotated_reference'?origin===0&&frequency===360:frequency===1000,'own_v3_temporal_scope_invalid');
  const stride=BigInt(policy.stride_seconds*frequency),context=BigInt(policy.context_seconds*frequency);
  const start=BigInt(scope.start_tick),grid=BigInt(origin),end=BigInt(scope.end_tick);
  const first=grid+((start-grid+stride-1n)/stride)*stride,last=end-context;
  return last<first?0:Number((last-first)/stride+1n);
}
function validateTemporalWindow(window,{supportedRefs=contract.policies.map(p=>p.ref)}={}){
  const policy=policyFor(window.temporal_policy_ref),content=window.window_policy,timebase=window.timebase;
  requireValue(supportedRefs.includes(policy.ref),'own_v3_temporal_policy_unsupported');
  requireValue(content&&timebase&&content.temporal_policy_ref===policy.ref&&Number.isSafeInteger(timebase.ticks_per_second)&&timebase.ticks_per_second>0,
    'own_v3_temporal_window_invalid');
  const frequency=timebase.ticks_per_second,duration=policy.context_seconds*frequency,stride=policy.stride_seconds*frequency,origin=content.grid_origin_tick;
  requireValue(Number.isSafeInteger(origin)&&origin>=0&&origin===timebase.grid_origin_tick&&window.start_tick>=origin&&
    content.ticks_per_second===frequency&&content.duration_ticks===duration&&content.stride_ticks===stride&&
    content.first_decision_tick===origin+duration&&window.end_tick-window.start_tick===duration&&
    (window.start_tick-origin)%stride===0&&window.decision_time===window.end_tick&&
    content.context_before_ticks===0&&content.context_after_ticks===0&&content.warmup_ticks===0,
    'own_v3_temporal_window_invalid');
  if(window.identity?.source_type==='annotated_reference')requireValue(origin===0&&frequency===360,'own_v3_temporal_window_invalid');
  return policy;
}
function bindTemporalScope(scope,window){
  const ref=hasTemporalScope(scope)?scope.temporal_policy_ref:contract.default_ref;
  requireValue(window.temporal_policy_ref===ref&&(!hasTemporalScope(scope)||window.timebase?.grid_origin_tick===scope.grid_origin_tick),
    'own_v3_session_temporal_policy');
}
function verifyRuntimeOutput(output,runtime){
  requireValue(output&&output.temporal_runtime_revision===runtime.revision&&output.temporal_runtime_sha256===runtime.sha256&&
    output.temporal_contract_sha256===runtime.contract_sha256,'own_v3_temporal_runtime_response');
}
module.exports={contract,policyFor,runtimeIdentity,hasTemporalScope,eligibleWindows,validateTemporalWindow,bindTemporalScope,
  verifyRuntimeOutput,RUNTIME_REVISION,RUNTIME_FILES};
