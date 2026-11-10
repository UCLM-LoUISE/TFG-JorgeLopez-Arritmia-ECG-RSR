import { ANALYTICAL_CONTRACT_VERSION, TEMPORAL_POLICY_REF } from './analyticalConsumer.js';
import { canonicalJson, sha256Hex } from './analyticalIdentity.js';
import { temporalPolicy } from './v3TemporalPolicy.js';

// Bridge the existing bounded library window builder to the SAME inference
// client. The original source index is the clock; seek never creates a prefix.
// No annotation is used to decide technical eligibility or to produce X.
export function ownLibraryWindow(row, signal, intervals, comparisonProvenance = null) {
  const temporalRef = row.temporal_policy_ref ?? TEMPORAL_POLICY_REF;
  const temporal = temporalPolicy(temporalRef);
  if (!temporal) throw new TypeError('Unsupported temporal policy');
  const duration = temporal.context_seconds * 360, stride = temporal.stride_seconds * 360;
  const policy = {window_policy_id:`own-library/${signal.identity.source_id}/${signal.channel.channel_id}`,
    revision:'1.0.0', temporal_policy_ref:temporalRef, clock_id:signal.timebase.clock_id,
    signal_epoch_id:signal.signal_epoch_id, ticks_per_second:360, duration_ticks:duration,stride_ticks:stride,
    grid_origin_tick:0,first_decision_tick:Math.ceil(duration/stride)*stride,purpose:'application',quality_policy_ref:'own_library_native_support/1.0.0',
    context_before_ticks:0,context_after_ticks:0,warmup_ticks:0};
  const hash=sha256Hex(canonicalJson(policy)), ref=`${policy.window_policy_id}/${policy.revision}/sha256:${hash}`;
  const indices=Array.from({length:duration},(_,i)=>row.start_tick+i);
  const values=row.X ? row.X.slice():null;
  return {contract_version:ANALYTICAL_CONTRACT_VERSION,
    window_id:`own-library-window:${canonicalJson([signal.identity.source_id,signal.signal_epoch_id,signal.channel.channel_id,row.start_tick,row.end_tick])}`,
    execution_id:`own-library-${row.generation}`,source_ref:signal.identity.source_id,identity:{...signal.identity},split:signal.split,
    signal_epoch_id:signal.signal_epoch_id,clock_id:signal.timebase.clock_id,channel_ref:signal.channel.channel_id,
    channel:{...signal.channel},timebase:{...signal.timebase},start_tick:row.start_tick,end_tick:row.end_tick,
    decision_time:row.end_tick,window_policy_ref:ref,window_policy:{...policy,sha256:hash,ref},temporal_policy_ref:temporalRef,
    availability:row.eligible?'ready':'not_ready',reason_code:row.eligible?null:'incompatible_input',
    technical_quality:{status:row.eligible?'pass':'fail',policy_ref:policy.quality_policy_ref},
    raw_sample_count:duration,prepared_sample_count:row.eligible?duration:null,X:values,
    samples:{values:values?.slice()||[],source_indices:indices,time_ticks:indices.slice()},
    preparation_ref:null,representation_ref:null,continuity_events:[],raw_ref:signal.raw_ref,provenance:signal.provenance,
    annotations: intervals || comparisonProvenance ? {source_id:signal.identity.source_id,record_id:row.record_id,signal_epoch_id:signal.signal_epoch_id,
      clock_id:signal.timebase.clock_id,annotation_type:'rhythm',annotation_set_id:`${signal.identity.source_id}/atr`,
      intervals:intervals ? intervals.map(r=>({...r})) : null,
      ...(comparisonProvenance ? { comparison_provenance: comparisonProvenance } : {})} : null};
}
