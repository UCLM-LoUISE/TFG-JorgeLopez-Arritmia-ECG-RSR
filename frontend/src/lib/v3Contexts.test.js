import test from 'node:test';
import assert from 'node:assert/strict';
import { createDemoWindows } from './mitbihDemo.js';
import { ownLibraryWindow } from './ownModelWindow.js';
import { createAnalyticalConsumer } from './analyticalConsumer.js';
import { alignExpected, projectWindow } from './inferenceClient.js';
import { validV3TemporalWindow } from './ownV3Contract.js';
import { V3_CONTEXT_PROFILES, V3_TEMPORAL_POLICIES, V3_DEFAULT_TEMPORAL_REF,
  eligibleTemporalWindows, temporalPolicyAllowed } from './v3TemporalPolicy.js';

// Manufactured amplitudes, original-clock fixtures. No weights or real data.
function source(device=false, origin=0) {
  return {contract_version:'ecg_signal_inference/1.0.0',fragment_id:'fabricated',
    identity:{source_type:device?'capture_replay':'annotated_reference',source_id:'artificial-context',
      capture_id:device?'fabricated':null,record_id:device?null:'100',device_session_id:null,subject_id:null,group_id:null,device_id:null,firmware_build_id:null},
    signal_epoch_id:'artificial-epoch',split:'train',raw_ref:'fabricated-amplitudes',representation:'raw',processing_ref:null,
    channel:{channel_id:device?'A0':'MLII',name:device?'A0':'MLII',unit:device?'ADC_count':'mV',lead:device?null:'MLII',calibration_ref:device?null:'fixture',index:0},
    nominal_sampling_rate_hz:device?200:360,
    timebase:{clock_id:'fabricated-clock',ticks_per_second:device?1000:360,grid_origin_tick:origin,
      uniform_period_ticks:device?null:1,resolution_ticks:1,timestamp_origin:device?'source_observed':'uniform_source_reconstructed'},
    provenance:{adapter_ref:'fixture',origin_ref:'fixture',dataset_id:null,dataset_version:null,artifact_hashes:{},identity_mapping:{}},
    continuity:{policy_ref:device?'device_observed_200_v1':'reference_uniform_v1',status:'continuous',events:[]}};
}
function fragment(s, first, end, step=1) {
  const times=Array.from({length:Math.ceil((end-first)/step)},(_,i)=>first+i*step);
  return {...s,samples:{time_ticks:times,source_indices:times.map(t=>s.timebase.uniform_period_ticks===1?t:(t-s.timebase.grid_origin_tick)/step),
    values:times.map(t=>s.channel.unit==='mV'?Math.sin(t/30):500+20*Math.sin(t/30))}};
}
function grid(profile,a,b,f=360,o=0){return eligibleTemporalWindows({temporal_policy_ref:profile.ref,start_tick:a,end_tick:b,ticks_per_second:f,grid_origin_tick:o});}

test('E4-C2 adds only 7/5 and 5/5, initial remains historical10/10; old service cannot grant short contexts',()=>{
  assert.deepEqual(V3_CONTEXT_PROFILES.map(p=>[p.context_seconds,p.stride_seconds]),[[10,10],[10,5],[7,5],[5,5]]);
  assert.equal(V3_CONTEXT_PROFILES[0].ref,V3_DEFAULT_TEMPORAL_REF);
  for(const p of V3_CONTEXT_PROFILES.slice(2))assert.equal(temporalPolicyAllowed({temporal_policies:V3_TEMPORAL_POLICIES},'annotated_reference',p.ref),false);
});
for(const p of V3_TEMPORAL_POLICIES) test(`E4-C2 end alignment equals original start alignment for ${p.stride_seconds}s stride`,()=>{
  for(const f of [360,1000])for(const o of [0,371,402058])for(const a of [o,o+1,o+4999,o+14235])for(const span of [0,4999,10000,30000]) {
    const D=10*f,H=p.stride_seconds*f,b=a+span,first=o+Math.ceil((a-o)/H)*H,g=grid(p,a,b,f,o);
    assert.deepEqual(g,{first_start_tick:first,first_end_tick:first+D,context_ticks:D,stride_ticks:H,count:Math.max(0,Math.floor((b-first-D)/H)+1)});
  }
});
for(const p of V3_CONTEXT_PROFILES)for(const a of [0,11*360,450*360])test(`E4-C2 library ${p.context_seconds}/${p.stride_seconds} crop ${a} sends real length and final-aligned supports`,()=>{
  const rows=[],s=source(),b=a+30*360,producer=createDemoWindows((r,original)=>rows.push(ownLibraryWindow(r,original,null)),{temporalPolicyRef:p.ref});
  producer.reset(a);
  for(let first=a;first<b;first+=997){const end=Math.min(first+997,b);producer.feed(fragment(s,first,end),first,end,()=>({eligible:false}));}
  const g=grid(p,a,b);
  assert.equal(rows.length,g.count);
  rows.forEach((w,i)=>{assert.deepEqual([w.start_tick,w.end_tick],[g.first_start_tick+i*g.stride_ticks,g.first_end_tick+i*g.stride_ticks]);
    assert.equal(w.X.length,p.context_seconds*360);assert.equal(w.samples.time_ticks.at(-1),w.end_tick-1);
    assert.equal(validV3TemporalWindow(w,p.ref),true);assert.equal(w.X.at(-1),Math.sin((w.end_tick-1)/30));});
});
for(const p of V3_CONTEXT_PROFILES)for(const device of [false,true])test(`E4-C2 consumer ${p.context_seconds}/${p.stride_seconds} ${device?'ADC':'native'} excludes future sample and keeps source immutable`,()=>{
  const origin=device?371:0,s=source(device,origin),f=s.timebase.ticks_per_second;
  const consumer=createAnalyticalConsumer({temporalPolicyRef:p.ref}),input=fragment(s,origin,origin+20*f+1,device?5:1),before=structuredClone(input);
  const rows=consumer.ingest({signal:input}).windows,g=grid(p,origin,origin+20*f,f,origin);
  assert.equal(rows.length,g.count);assert.deepEqual(input,before);
  rows.forEach((w,i)=>{assert.equal(w.availability,'ready');assert.equal(w.end_tick,g.first_end_tick+i*g.stride_ticks);
    assert.equal(w.end_tick-w.start_tick,p.context_seconds*f);assert.ok(w.samples.time_ticks.every(t=>t>=w.start_tick&&t<w.end_tick));
    assert.equal(w.X.length,p.context_seconds*(device?200:360));assert.equal(validV3TemporalWindow(w,p.ref),true);
    assert.equal(projectWindow({...w,expected:{expected_label:'AFIB'},annotations:{secret:'N'}}).annotations,undefined);});
  if(p.context_seconds===5)assert.equal(rows[0].end_tick,origin+5*f);
  if(p.context_seconds===7)assert.deepEqual([rows[0].start_tick,rows[0].end_tick],[origin+3*f,origin+10*f]);
});
test('E4-C2 annotations align each own support; long mixed and short pure remain distinct, never predictor input',()=>{
  const s=source(),ann={source_id:s.identity.source_id,signal_epoch_id:s.signal_epoch_id,clock_id:s.timebase.clock_id,
    record_id:'100',annotation_type:'rhythm',annotation_set_id:'fabricated-reference',intervals:[{start_tick:0,end_tick:1080,label:'(N'},{start_tick:1080,end_tick:3600,label:'(AFIB'}]};
  const w={identity:s.identity,source_ref:s.identity.source_id,signal_epoch_id:s.signal_epoch_id,clock_id:s.timebase.clock_id,availability:'ready',start_tick:0,end_tick:3600};
  assert.equal(alignExpected(w,ann).reason,'reference_transition');
  assert.equal(alignExpected({...w,start_tick:1080},ann).expected_label,'AFIB');
  assert.equal(alignExpected({...w,identity:{...s.identity,source_type:'capture_replay'}},ann).reason,'no_reference');
});
