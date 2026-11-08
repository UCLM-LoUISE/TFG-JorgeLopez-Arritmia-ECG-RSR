// V3 has member logits and a combined score, never invented ensemble logits.
const {isDeepStrictEqual}=require('node:util');
const {ID,VERSION,SERVICE,CAMPAIGN,TAU}=require('./ownModelV3Executor');
const {contract}=require('./v3TemporalPolicy');
const contexts=require('./v3ContextPolicy');
const HASH=/^[a-f0-9]{64}$/,UUID=/^[a-f0-9]{32}$/;
const BINDING=['execution_id','window_id','source_ref','signal_epoch_id','clock_id','channel_ref','start_tick','end_tick','window_policy_ref','temporal_policy_ref'];
const invalid=()=>Object.assign(new Error('own_v3_worker_output_invalid'),{code:'own_v3_worker_output_invalid',statusCode:502});
const pair=v=>Array.isArray(v)&&v.length===2&&v.every(Number.isFinite);
// Exact positive binary64 sum followed by one IEEE rounding, matching math.fsum
// for the three bounded nonnegative scores. This verifies evidence, not a cutoff.
function fsumScores(values){
  if(!Array.isArray(values)||values.length!==3||values.some(v=>!Number.isFinite(v)||v<0||v>1))throw invalid();
  const buffer=new ArrayBuffer(8),view=new DataView(buffer);
  const parts=values.map(value=>{view.setFloat64(0,value);const bits=view.getBigUint64(0),exponent=Number((bits>>52n)&2047n),fraction=bits&((1n<<52n)-1n);
    return{mantissa:exponent?fraction+(1n<<52n):fraction,power:exponent?exponent-1075:-1074};});
  const power=Math.min(...parts.map(p=>p.power));let sum=parts.reduce((total,p)=>total+(p.mantissa<<BigInt(p.power-power)),0n);
  if(sum===0n)return 0;
  const shift=Math.max(0,sum.toString(2).length-53);
  if(shift){const remainder=sum&((1n<<BigInt(shift))-1n),half=1n<<BigInt(shift-1);sum>>=BigInt(shift);if(remainder>half||(remainder===half&&(sum&1n)))sum++;}
  return Number(sum)*2**(power+shift);
}
function validateV3Output(output,model,window,sessionId){
  if(!output||typeof output!=='object'||Array.isArray(output))throw invalid();
  const profile=contexts.profileFor(window.temporal_policy_ref,model),withContext=contexts.hasProfile(window);
  const identity=output.model_id===ID&&output.model_id===model.id&&output.model_version===VERSION&&output.service_revision===SERVICE&&
    output.campaign_id===CAMPAIGN&&output.ensemble_sha256===model.hash&&output.manifest_sha256===model.manifest_sha256&&
    output.decision_policy_id===model.decision_policy_id&&output.decision_policy_sha256===model.decision_policy_sha256&&
    output.preparation_ref===profile.profile_preparation_ref&&output.preparation_sha256===model.preparation_sha256&&output.session_id===sessionId;
  if(!identity||Object.hasOwn(output,'logits')||Object.hasOwn(output,'checkpoint_sha256'))throw invalid();
  if(withContext&&contexts.PROFILE_KEYS.some(key=>output[key]!==window[key]))throw invalid();
  if((model.temporal_runtime_revision||window.temporal_policy_ref!==contract.default_ref)&&
    (output.temporal_policy_ref!==window.temporal_policy_ref||output.temporal_runtime_revision!==model.temporal_runtime_revision||
      output.temporal_runtime_sha256!==model.temporal_runtime_sha256))throw invalid();
  if(output.status==='UNAVAILABLE'){
    if(typeof output.reason!=='string'||!/^[a-z][a-z0-9_]{0,100}$/.test(output.reason)||output.predicted_class!=null||output.scores!=null||output.ensemble_score!=null||
      !Number.isInteger(output.member_forwards)||output.member_forwards<0||output.member_forwards>3)throw invalid();
    return output;
  }
  if(output.status!=='COMPLETED'||!['N','AFIB'].includes(output.predicted_class)||!pair(output.scores)||output.scores.some(v=>v<0||v>1)||
    output.member_forwards!==3||!Number.isFinite(output.ensemble_score)||output.scores[1]!==output.ensemble_score||output.scores[0]!==1-output.ensemble_score||
    !isDeepStrictEqual(output.class_order,['N','AFIB'])||!HASH.test(output.tensor_sha256||'')||!UUID.test(output.operation_id||'')||!UUID.test(output.request_id||'')||
    !output.binding||BINDING.some(key=>output.binding[key]!==window[key])||output.preparation?.tensor_sha256!==output.tensor_sha256||output.preparation?.raw_preserved!==true||
    output.route!=='web'||output.device!=='cpu'||output.precision!=='float32'||output.batch!==1||output.threads!==4||output.model_state_unchanged!==true||output.clinical_confidence!==false||
    !Array.isArray(output.members)||output.members.length!==3||!Array.isArray(model.members)||model.members.length!==3)throw invalid();
  if(withContext&&(output.representation_ref!==profile.profile_representation_ref||
    !isDeepStrictEqual(output.tensor_shape,[1,profile.context_seconds*360,1])||
    contexts.PROFILE_KEYS.some(key=>output.binding[key]!==window[key])||
    !isDeepStrictEqual(output.preparation?.output_shape,[profile.context_seconds*360,1])||
    output.preparation?.preparation_sha256!==profile.profile_preparation_sha256||
    output.preparation?.start_tick!==window.start_tick||output.preparation?.end_tick!==window.end_tick))throw invalid();
  for(let i=0;i<3;i++){
    const member=output.members[i],expected=model.members[i];
    if(!member||['configuration','seed','epoch','checkpoint_sha256'].some(key=>member[key]!==expected[key])||member.tensor_sha256!==output.tensor_sha256||
      !pair(member.logits)||!pair(member.scores)||member.scores.some(v=>v<0||v>1)||Math.abs(member.scores[0]+member.scores[1]-1)>1e-6)throw invalid();
    const maximum=Math.max(...member.logits),n=Math.exp(member.logits[0]-maximum),a=Math.exp(member.logits[1]-maximum);
    if(Math.abs(member.scores[1]-a/(n+a))>1e-6)throw invalid();
  }
  const mean=fsumScores(output.members.map(member=>member.scores[1]))/3;
  const decision=output.decision_certificate;
  if(mean!==output.ensemble_score||!decision||decision.rule!=='math_fsum_cpu_afib_scores_mean3_strict_gt'||!isDeepStrictEqual(decision.member_seeds,[42,43,44])||
    decision.score!==mean||decision.tau!==TAU||decision.tau!==model.decision_tau||decision.tie!=='N'||decision.predicted_class!==output.predicted_class||
    output.predicted_class!==(mean>TAU?'AFIB':'N'))throw invalid();
  return output;
}
module.exports={validateV3Output,fsumScores};
