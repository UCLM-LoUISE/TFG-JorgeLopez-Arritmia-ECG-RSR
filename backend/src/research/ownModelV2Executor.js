// Prospective v2 authority. Frozen v1 artifacts remain valid on their own route.
const fs=require('node:fs');
const path=require('node:path');
const {isDeepStrictEqual}=require('node:util');
const {createOwnModelExecutor,safeFile}=require('./ownModelExecutor');
const {sha256}=require('./artifactRegistry');
const ID='own-nafib-multiscale-v2', VERSION='20261030-v2', CAMPAIGN='own-nafib-20261030-v2';
const SERVICE='own-nafib-service/2.0.0';
const DIRECTORY='ml/models/rhythm_v1/own_nafib_20261030_v2';
const DEFAULT_MANIFEST=`${DIRECTORY}/selected.json`;
const PROTOCOL='ml/configs/rhythm_v1/own_nafib_20261030_v2.json';
const PREREGISTRATION='private/modelo-propio-v2-20261030/decision-preregistration.json';
const BUDGET_DIRECTORY='private/modelo-propio-v2-20261030/evaluation-budget';
const HASH=/^[a-f0-9]{64}$/;
const fail=code=>Object.assign(new Error(code),{code,statusCode:403});

function selectedArtifactV2(root,manifestPath=DEFAULT_MANIFEST) {
  if(['ml/reports/rhythm_v1/own_nafib_20261030_v2/STOP','private/modelo-propio-v2-20261030/evaluation-budget/STOP']
    .some(relative=>{try{fs.lstatSync(path.join(root,relative));return true;}catch(error){if(error.code==='ENOENT')return false;throw error;}}))throw fail('own_campaign_stopped');
  if(manifestPath!==DEFAULT_MANIFEST)throw fail('own_v2_manifest_path');
  const bytes=safeFile(root,manifestPath,65536),m=JSON.parse(bytes);
  const checkpoints=['ml/models/rhythm_v1/own_nafib_20261030_v1/C1_seed42/checkpoint.pt',
    `${DIRECTORY}/R1_seed42/checkpoint.pt`,`${DIRECTORY}/R2_seed42/checkpoint.pt`];
  const required=['ml/src/rhythm/own_model.py','ml/src/rhythm/own_preparation.py',
    'ml/src/rhythm/own_worker.py','ml/src/rhythm/own_preparation_v2.py','ml/src/rhythm/own_decision_v2.py','ml/src/rhythm/own_worker_v2.py','ml/src/rhythm/own_budget_v2.py'];
  if(m.schema!=='own_nafib_selected/2.0.0'||m.model_id!==ID||m.model_version!==VERSION||m.campaign_id!==CAMPAIGN||
    m.service_revision!==SERVICE||m.configuration!=='C1'||m.seed!==42||!Number.isSafeInteger(m.checkpoint_epoch)||m.checkpoint_epoch<1||
    m.authorized!==true||m.experimental!==true||m.clinical_validated!==false||m.test_executed!==false||m.device_efficacy!=='NOT_EVALUABLE'||
    m.scientific_freeze!=='FREEZE_BLOCKED'||m.academic_D02!=='PENDING_ACADEMIC_SCOPE_RESOLUTION'||
    JSON.stringify(m.source_profiles)!=='["mitbih_mlii","device_adc"]'||!checkpoints.includes(m.checkpoint_path)||
    !HASH.test(m.checkpoint_sha256||'')||!HASH.test(m.protocol_sha256||'')||!HASH.test(m.preparation?.sha256||'')||!HASH.test(m.preregistration_sha256||'')||
    typeof m.preparation?.version!=='string'||m.protocol_path!==PROTOCOL||m.preregistration_path!==PREREGISTRATION||
    !required.every(filename=>HASH.test(m.implementation?.[filename]||'')))throw fail('own_v2_manifest_invalid');
  for(const [filename,digest]of Object.entries(m.implementation))
    if(!filename.startsWith('ml/src/rhythm/')||!filename.endsWith('.py')||!HASH.test(digest)||sha256(safeFile(root,filename,2*1024*1024))!==digest)throw fail('own_implementation_changed');
  if(sha256(safeFile(root,PREREGISTRATION,2*1024*1024))!==m.preregistration_sha256)throw fail('own_preregistration_changed');
  const protocolBytes=safeFile(root,PROTOCOL,2*1024*1024);
  if(sha256(protocolBytes)!==m.protocol_sha256)throw fail('own_protocol_changed');
  const protocol=JSON.parse(protocolBytes);
  if(protocol.schema!=='own_nafib_campaign/2.0.0'||protocol.campaign_id!==CAMPAIGN||protocol.model_id!==ID||
    protocol.model_version!==VERSION||protocol.service_revision!==SERVICE||protocol.data?.test_access!==false||JSON.stringify(protocol.data?.partitions)!=='["train","validation"]'||
    JSON.stringify(protocol.data?.class_order)!=='["N","AFIB"]'||
    protocol.baseline?.representative_seed!==42||protocol.budget?.max_fits!==6||
    protocol.preparation?.name!==m.preparation.version||protocol.preparation?.sha256!==m.preparation.sha256)throw fail('own_protocol_changed');
  if(sha256(safeFile(root,m.checkpoint_path,32*1024*1024))!==m.checkpoint_sha256)throw fail('own_checkpoint_changed');
  const origin=m.checkpoint_origin, fromV1=m.checkpoint_path===checkpoints[0];
  if(!origin || origin.campaign_id!==(fromV1?'own-nafib-20261030-v1':CAMPAIGN) || origin.configuration!=='C1' ||
    origin.seed!==42 || origin.epoch!==m.checkpoint_epoch || !HASH.test(origin.config_sha256||'') ||
    ['ml/src/rhythm/own_model.py','ml/src/rhythm/own_preparation.py'].some(filename=>origin.implementation?.[filename]!==m.implementation[filename]))
    throw fail('own_checkpoint_origin_invalid');
  if(fromV1 && (m.checkpoint_sha256!==protocol.baseline?.checkpoint_sha256 || m.checkpoint_epoch!==protocol.baseline?.checkpoint_epoch ||
    origin.config_sha256!==sha256(safeFile(root,'ml/configs/rhythm_v1/own_nafib_20261030_v1.json',2*1024*1024))))throw fail('own_checkpoint_origin_invalid');
  const ref=m.decision_policy;
  if(ref?.path!==`${DIRECTORY}/decision-policy.json`||typeof ref.id!=='string'||!ref.id||
    !HASH.test(ref.sha256||'')||!HASH.test(ref.artifact_sha256||''))throw fail('own_decision_policy_identity');
  const policyBytes=safeFile(root,ref.path,65536);
  if(sha256(policyBytes)!==ref.artifact_sha256)throw fail('own_decision_policy_changed');
  const policy=JSON.parse(policyBytes);
  // Python alone owns canonical float serialization and the actual decision.
  // Byte hash pins the entire artifact here; Python rechecks its logical hash.
  if(policy.schema!=='own_nafib_decision_policy/2.0.0'||policy.policy_id!==ref.id||policy.sha256!==ref.sha256||
    policy.checkpoint_sha256!==m.checkpoint_sha256||policy.preparation_sha256!==m.preparation.sha256||
    policy.service_revision!==SERVICE||JSON.stringify(policy.class_order)!=='["N","AFIB"]'||
    policy.margin_definition!=='float64(logit_AFIB)-float64(logit_N)'||policy.precision!=='IEEE754_binary64'||
    policy.comparison!=='>'||policy.tie!=='N'||!Number.isFinite(policy.delta)||typeof policy.delta_hex!=='string')throw fail('own_decision_policy_invalid');
  return {manifest:m,manifestHash:sha256(bytes),manifestPath,policy,protocol};
}

// Read-only admission/UI snapshot. Python's locked reserve-before-forward remains
// authoritative; this function never creates, repairs or replenishes a ledger.
function budgetSnapshot(root,selection,stage){
  try {
    const read=(name,limit)=>{
      const relative=`${BUDGET_DIRECTORY}/${name}`;
      const bytes=safeFile(root,relative,limit);
      if(fs.lstatSync(path.join(root,relative)).nlink!==1)throw Error('linked budget file');
      return JSON.parse(bytes);
    };
    const identity={campaign_id:CAMPAIGN,preregistration_sha256:selection.manifest.preregistration_sha256,purpose:'evaluation'};
    const caps=selection.protocol.budget.evaluation_stages,total=selection.protocol.budget.max_evaluation_forwards;
    const object=value=>value!==null&&typeof value==='object'&&!Array.isArray(value);
    if(!object(caps)||!Number.isSafeInteger(total)||total<1||!Object.hasOwn(caps,stage)||
      Object.values(caps).some(limit=>!Number.isSafeInteger(limit)||limit<1)||
      Object.values(caps).reduce((sum,value)=>sum+value,0)!==total)throw Error('budget protocol');
    if(!isDeepStrictEqual(read('INITIALIZED',65536),identity))throw Error('budget marker');
    const state=read('state.json',128*1024*1024);
    if(state.schema!=='own_nafib_durable_budget/2.0.0'||!isDeepStrictEqual(state.identity,identity)||
      !isDeepStrictEqual(state.stage_caps,caps)||state.max_total!==total||state.allowed_ids!==null||
      !object(state.reservations))throw Error('budget identity');
    const counts=Object.fromEntries(Object.keys(caps).map(key=>[key,0]));let running=0;
    const rows=Object.entries(state.reservations);
    for(const[key,row]of rows){
      if(!key||!object(row)||row.key!==key||!Object.hasOwn(caps,row.stage)||
        !['RUNNING','COMPLETED','FAILED','STOPPED','CANCELLED'].includes(row.status))throw Error('budget reservation');
      counts[row.stage]++;if(row.status==='RUNNING')running++;
    }
    if(running>1||rows.length>total||state.consumed_total!==rows.length||
      !isDeepStrictEqual(state.consumed_by_stage,counts)||Object.keys(caps).some(key=>counts[key]>caps[key]))throw Error('budget counters');
    const stages=Object.fromEntries(Object.keys(caps).map(key=>[key,{limit:caps[key],consumed:counts[key],remaining:caps[key]-counts[key]}]));
    return {stage,...stages[stage],total_limit:total,total_consumed:rows.length,total_remaining:total-rows.length,
      running,stages,scope:stage==='validation_service'?'normal_service_conservative':'dedicated_stage'};
  }catch(error){throw fail(error.code==='ENOENT'?'OWN_V2_BUDGET_MISSING':'OWN_V2_BUDGET_INVALID');}
}
function budgetBlocker(budget){
  if(budget.running)return 'OWN_V2_BUDGET_BUSY';
  return budget.remaining===0||budget.total_remaining===0?'OWN_V2_BUDGET_EXHAUSTED':null;
}
function createOwnModelV2Executor({manifestPath=process.env.OWN_NAFIB_V2_MANIFEST||DEFAULT_MANIFEST,stage='validation_service',...options}={}) {
  if(!['validation_service','archived_device','browser'].includes(stage))throw fail('own_evaluation_stage_invalid');
  let selection;
  const base=createOwnModelExecutor({...options,manifestPath,profile:{id:ID,version:VERSION,campaign:CAMPAIGN,
    label:'Modelo propio N/AFIB v2 · experimental',serviceRevision:SERVICE,
    workerModule:'rhythm.own_worker_v2',readArtifact:(...args)=>{selection=selectedArtifactV2(...args);return selection;},loadMetadata:{stage}}});
  function capabilities(){
    const result=base.capabilities();if(!result.authorized)return {...result,load_allowed:false};
    try{
      const budget=budgetSnapshot(options.repoRoot,selection,stage),reason=budgetBlocker(budget);
      return {...result,budget,load_allowed:!reason,available:result.available&&!reason,...(reason?{state:reason}:{})};
    }catch(error){return {...result,available:false,load_allowed:false,state:error.code,budget:null};}
  }
  function admit(window){
    const current=capabilities();
    if(current.authorized&&current.load_allowed===false)throw fail(current.state);
    // The normal app closes conservatively when its validation allocation is
    // exhausted. A dedicated archived/browser executor retains its own balance.
    if(current.authorized&&window&&stage==='validation_service'&&['live','capture_replay'].includes(window.identity?.source_type)){
      const adc={...current.budget,...current.budget.stages.archived_device};
      const reason=budgetBlocker(adc);if(reason)throw fail(reason);
    }
  }
  return {capabilities,close:base.close,
    async load(options){admit();await base.load(options);return capabilities();},
    async execute(window,options){admit(window);return base.execute(window,options);}};
}
module.exports={createOwnModelV2Executor,selectedArtifactV2,budgetSnapshot,ID,VERSION,CAMPAIGN,SERVICE,DEFAULT_MANIFEST};
