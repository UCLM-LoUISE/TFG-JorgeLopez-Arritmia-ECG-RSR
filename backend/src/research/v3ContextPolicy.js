// E4-C2 operational context contracts. Historical policies/guards stay unchanged.
const fs=require('node:fs'),path=require('node:path');
const {canonical,sha256}=require('./artifactRegistry');
const {safeFile}=require('./ownModelExecutor');
const historical=require('./v3TemporalPolicy');
const contract=require('../../../shared/v3ContextProfiles.json');
const CONTRACT_PATH='shared/v3ContextProfiles.json';
const CONTRACT_SHA256=sha256(fs.readFileSync(path.resolve(__dirname,'../../../',CONTRACT_PATH)));
const RUNTIME_REVISION='own-v3-contexts-e4c2/1.0.0';
const PROFILE_KEYS=['context_seconds','stride_seconds','alignment_rule','profile_preparation_ref',
  'profile_preparation_sha256','profile_representation_ref','adapter_revision'];
const RUNTIME_FILES=[CONTRACT_PATH,'shared/v3TemporalPolicies.json','ml/src/rhythm/own_temporal_v3.py',
  'ml/src/rhythm/own_temporal_e4c2.py','ml/src/rhythm/own_preparation_e4c2.py',
  'ml/src/rhythm/own_sessions_e4b.py','ml/src/rhythm/own_sessions_e4c2.py',
  'ml/src/rhythm/own_verification_budget_e4c2.py',
  'ml/src/rhythm/own_worker_e4c2.py','ml/src/rhythm/e4c1_preparation.py','ml/src/rhythm/e4c1_model.py'];
const fail=code=>Object.assign(new Error(code),{code,statusCode:403});
const requireValue=(value,code)=>{if(!value)throw fail(code);};
const hasProfile=value=>PROFILE_KEYS.some(key=>Object.hasOwn(value||{},key));
function policyFor(ref){const policy=contract.policies.find(item=>item.ref===ref);
  requireValue(Boolean(policy),'own_v3_context_profile_invalid');return policy;}
function profileFor(ref,model){
  const policy=policyFor(ref),length=policy.context_seconds;
  const base=model.preparation||{version:model.preparation_ref,sha256:model.preparation_sha256};
  const short=length!==10;
  return{...policy,profile_preparation_ref:short?`own_v3_grid360_lowpass40_support_zscore_${length}s/1.0.0`:base.version,
    profile_preparation_sha256:short?sha256(canonical({adapter_revision:contract.adapter_revision,
      context_seconds:length,historical_preparation_sha256:base.sha256,recipe:'derived360Hz_lowpass40_order2_support_zscore'})):base.sha256,
    profile_representation_ref:`own_sequence/derived360Hz/${length*360}/float32`,adapter_revision:contract.adapter_revision};
}
function profileBinding(ref,model){const profile=profileFor(ref,model);return Object.fromEntries(PROFILE_KEYS.map(key=>[key,profile[key]]));}
function validateProfile(value,model,{required=false}={}){
  const profile=profileFor(value.temporal_policy_ref,model);
  if(required||hasProfile(value)||profile.context_seconds!==10)
    requireValue(PROFILE_KEYS.every(key=>value[key]===profile[key]),'own_v3_context_profile_binding');
  return profile;
}
function runtimeIdentity(root){
  let implementation;
  try{implementation=Object.fromEntries(RUNTIME_FILES.map(name=>[name,sha256(safeFile(root,name,1024*1024))]));}
  catch(error){if(error.code==='ENOENT')return null;throw error;}
  requireValue(implementation[CONTRACT_PATH]===CONTRACT_SHA256,'own_v3_context_contract_changed');
  const legacy=historical.runtimeIdentity(root);
  requireValue(legacy&&implementation['shared/v3TemporalPolicies.json']===legacy.contract_sha256,'own_v3_temporal_contract_changed');
  return{implementation,revision:RUNTIME_REVISION,sha256:sha256(canonical(implementation)),contract_sha256:implementation[CONTRACT_PATH]};
}
function eligibleWindows(scope){
  const p=policyFor(scope.temporal_policy_ref),frequency=scope.ticks_per_second,origin=scope.grid_origin_tick;
  requireValue(['start_tick','end_tick','ticks_per_second','grid_origin_tick'].every(key=>Number.isSafeInteger(scope[key]))&&
    frequency>0&&origin>=0&&origin<=scope.start_tick&&scope.end_tick>scope.start_tick,'own_v3_temporal_scope_invalid');
  requireValue(scope.source_type==='annotated_reference'?origin===0&&frequency===360:frequency===1000,'own_v3_temporal_scope_invalid');
  const h=BigInt(p.stride_seconds*frequency),d=BigInt(p.context_seconds*frequency),o=BigInt(origin);
  const first=o+((BigInt(scope.start_tick)+d-o+h-1n)/h)*h,end=BigInt(scope.end_tick);
  return first>end?0:Number((end-first)/h+1n);
}
function validateTemporalWindow(window,{supportedRefs=contract.policies.map(p=>p.ref)}={}){
  const p=policyFor(window.temporal_policy_ref);
  if(p.context_seconds===10)return historical.validateTemporalWindow(window,{supportedRefs});
  requireValue(supportedRefs.includes(p.ref),'own_v3_temporal_policy_unsupported');
  const content=window.window_policy,timebase=window.timebase,frequency=timebase?.ticks_per_second,origin=timebase?.grid_origin_tick;
  const duration=p.context_seconds*frequency,stride=p.stride_seconds*frequency;
  requireValue(content&&Number.isSafeInteger(frequency)&&frequency>0&&Number.isSafeInteger(origin)&&origin>=0&&
    ['start_tick','end_tick','decision_time'].every(key=>Number.isSafeInteger(window[key]))&&window.start_tick>=origin&&
    content.temporal_policy_ref===p.ref&&content.grid_origin_tick===origin&&content.ticks_per_second===frequency&&
    content.duration_ticks===duration&&content.stride_ticks===stride&&content.first_decision_tick===origin+Math.ceil(duration/stride)*stride&&
    window.end_tick-window.start_tick===duration&&(window.end_tick-origin)%stride===0&&window.decision_time===window.end_tick&&
    content.context_before_ticks===0&&content.context_after_ticks===0&&content.warmup_ticks===0,'own_v3_temporal_window_invalid');
  requireValue(window.identity?.source_type==='annotated_reference'?origin===0&&frequency===360:frequency===1000,
    'own_v3_temporal_window_invalid');
  return p;
}
function bindTemporalScope(scope,window){
  historical.bindTemporalScope(scope,window);
  if(hasProfile(scope))requireValue(PROFILE_KEYS.every(key=>window[key]===scope[key]),'own_v3_session_context_profile');
  else requireValue(policyFor(window.temporal_policy_ref).context_seconds===10&&!hasProfile(window),'own_v3_session_context_profile');
}
function validateSource(window){
  const native=window.identity?.source_type==='annotated_reference',channel=window.channel,timebase=window.timebase;
  requireValue(native?(channel?.name==='MLII'&&channel?.lead==='MLII'&&channel?.unit==='mV'&&timebase?.ticks_per_second===360):
    (['capture_replay','live'].includes(window.identity?.source_type)&&channel?.name==='A0'&&channel?.unit==='ADC_count'&&channel?.lead==='unknown'&&timebase?.ticks_per_second===1000),
    'own_v3_context_source_unsupported');
}
module.exports={contract,PROFILE_KEYS,RUNTIME_REVISION,RUNTIME_FILES,policyFor,profileFor,profileBinding,
  hasProfile,validateProfile,runtimeIdentity,eligibleWindows,validateTemporalWindow,bindTemporalScope,validateSource};
