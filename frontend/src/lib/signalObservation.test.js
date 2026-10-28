import test from 'node:test';
import assert from 'node:assert/strict';
import { createSignalObservation } from './signalObservation.js';
import { createEcgIngestion } from './ecgIngestion.js';
import { estimateExperimentalPulse } from './ecgPulse.js';
import { heartRatePresentation as view } from './heartRatePresentation.js';
const rows = (n, offset=0) => Array.from({length:n},(_,i)=>({source:'A0',unit:'ADC_count',device_id:'fixture',session_id:'fixture-session',sample_index:i+offset,time_ms:(i+offset)*5,acquisition_sampling_rate_hz:200,value:500+200*Math.exp(-((((i+offset)%160-60)/4)**2))}));
const signal = (values, ticks=values.map((_,i)=>i*5)) => ({identity:{source_id:'fixture',source_type:'capture_replay'},signal_epoch_id:'one',channel:{channel_id:'A0',name:'A0',unit:'ADC_count'},timebase:{clock_id:'ms',ticks_per_second:1000},nominal_sampling_rate_hz:200,representation:'raw',samples:{values,time_ticks:ticks,source_indices:values.map((_,i)=>i)}});
const close=(a,b)=>assert.ok(Math.abs(a-b)<=1e-10,`numeric difference: ${a-b}`);
test('C01/C02: exact contextual boundaries, invalids and no profile',()=>{
 const values=[24.9,25,25.1,59.9,60,60.1,99.9,100,100.1,199.9,200,200.1,210];
 const tones=['red','cyan','cyan','cyan','green','green','green','green','orange','orange','orange','red','red'];
 values.forEach((v,i)=>assert.equal(view(v,{profile:true}).tone,tones[i]));
 for(const v of [null,undefined,0,-1,NaN,Infinity,-Infinity,'72'])assert.equal(view(v,{profile:true}).value,'—');
 assert.equal(view(72).tone,'neutral');assert.equal(view(72).value,'72');
 assert.equal(view(72,{profile:true,usable:false}).value,'—');assert.equal(view(200.1,{profile:true}).value,'200,1');
 assert.equal(view(200.01,{profile:true}).value,'>200');
});
test('V01: independent exponential reference, constant/step/impulse/sine and measured deformation',()=>{
 const profiles={constant:Array(1000).fill(500),step:Array.from({length:1000},(_,i)=>i<100?0:1),impulse:Array.from({length:1000},(_,i)=>i===100?1:0),sine:Array.from({length:1000},(_,i)=>Math.sin(2*Math.PI*50*i/200)),gaussian:rows(1000).map(r=>r.value)};
 const measurements={};
 for(const [name,values] of Object.entries(profiles)){
  const o=createSignalObservation();o.ingest(signal(values));const out=o.filteredBufferRef.current;
  let y=values[0];for(let i=1;i<values.length;i++){y=Math.exp(-1)*y+(1-Math.exp(-1))*values[i];if(i>=5)close(out[i].value,y);else assert.ok(Number.isNaN(out[i].value));}
  if(name==='step')assert.ok(1-out[105].value<.01);
  if(name==='sine'){const rms=a=>Math.sqrt(a.reduce((s,v)=>s+v*v,0)/a.length);measurements.sine50_ratio=rms(out.slice(50).map(s=>s.value))/rms(values.slice(50));assert.ok(measurements.sine50_ratio<.7);}
  if(['impulse','gaussian'].includes(name)){const a=values.slice(20,150),b=out.slice(20,150).map(s=>s.value);measurements[name]={raw_max:Math.max(...a),filtered_max:Math.max(...b),delay_ms:(b.indexOf(Math.max(...b))-a.indexOf(Math.max(...a)))*5};}
 }
 console.log('V01 measurements',JSON.stringify(measurements));
});
test('V01/V04: irregular clock, gaps, duplicates, invalids, profile and auxiliary exclusion',()=>{
 const o=createSignalObservation();const s=signal([1,2,3,4,5,6,7,8,9],[0,4,11,16,21,30,35,40,45]);o.ingest(s);assert.ok(Number.isFinite(o.filteredBufferRef.current.at(-1).value));
 for(const tick of [45,100,NaN]){o.ingest({...s,samples:{values:[NaN],time_ticks:[tick],source_indices:[9]}});assert.equal(o.pulseBufferRef.current.length,0);assert.ok(Number.isNaN(o.filteredBufferRef.current.at(-1).value));}
 o.reset();o.ingest(signal(Array(20).fill(500)),{visibleEndTick:50});assert.equal(o.filteredBufferRef.current.length,10);assert.equal(o.pulseBufferRef.current.at(-1).time_ms,45);
 o.reset();o.ingest({...signal([500,501]),channel:{name:'unknown',unit:'mV'}});assert.match(o.getState().filterReason,/no disponible/);assert.equal(o.pulseBufferRef.current.length,0);
});
test('F04/V02: original FC, filter and analytical windows invariant across batches and visual eviction',()=>{
 const input=rows(4400);let baseline;
 for(const size of [1,10,32,4400]){
  const windows=[];const ingress=createEcgIngestion({sourceType:'capture_replay',sourceId:'same-fixture',visualCapacity:3,onWindow:w=>windows.push([w.start_tick,w.end_tick,w.availability,w.reason_code,w.sample_count])});
  for(let i=0;i<input.length;i+=size)ingress.ingestMessage({type:'ecg_batch',samples:input.slice(i,i+size)});
  const pulse=estimateExperimentalPulse(ingress.observation.pulseBufferRef.current);
  assert.equal(pulse.pulseBpm,75);assert.equal(pulse.latestRrMs,800);assert.equal(ingress.bufferRef.current.length,3);
  const actual={pulse:pulse.pulseBpm,rr:pulse.latestRrMs,windows};if(!baseline)baseline=actual;else assert.deepEqual(actual,baseline);
  assert.equal(input[60].value,700);assert.equal(input[60].time_ms,300);
 }
});
test('V03/F04: clear preserves causal states, reset does not, future never changes emitted prefix',()=>{
 const o=createSignalObservation(), s=signal(rows(100).map(r=>r.value));o.ingest(s);const before=o.filteredBufferRef.current.map(s=>s.value);const pulse=o.pulseBufferRef.current;
 o.clearVisual();assert.equal(o.filteredBufferRef.current.length,0);assert.equal(o.pulseBufferRef.current,pulse);
 const next=signal([600],[500]);next.samples.source_indices=[100];o.ingest(next);assert.ok(Number.isFinite(o.filteredBufferRef.current[0].value));assert.equal(before.length,100);
 o.reset();o.ingest(next);assert.ok(Number.isNaN(o.filteredBufferRef.current[0].value));
});
test('R01: 10 minutes in bounded batches, no growing retained history',()=>{
 const o=createSignalObservation();let max=0;
 for(let start=0;start<120000;start+=100){const r=rows(100,start),s=signal(r.map(x=>x.value),r.map(x=>x.time_ms));s.samples.source_indices=r.map(x=>x.sample_index);o.ingest(s);max=Math.max(max,o.getState().retainedVisual);assert.ok(o.getState().retainedPulse<=2001);assert.ok(o.getState().retainedVisual<=4001);}
 assert.equal(max,4001);assert.equal(estimateExperimentalPulse(o.pulseBufferRef.current).pulseBpm,75);
});
test('V01/V04: finite gap, duplicate and clock/epoch transitions reset instead of joining; future leaves prefix unchanged',()=>{
 const o=createSignalObservation(), original=signal(rows(100).map(r=>r.value));o.ingest(original);
 const prefix=o.filteredBufferRef.current.map(s=>s.value);
 const next={...original,samples:{values:[600],time_ticks:[500],source_indices:[100]}};o.ingest(next);
 assert.equal(o.filteredBufferRef.current.length,101);
 prefix.forEach((v,i)=>assert.ok(Object.is(v,o.filteredBufferRef.current[i].value)));
 for(const [tick,index] of [[500,101],[700,102],[705,105]]){
  o.ingest({...original,samples:{values:[600],time_ticks:[tick],source_indices:[index]}});
  assert.ok(Number.isNaN(o.filteredBufferRef.current.at(-1).value));assert.equal(o.pulseBufferRef.current.length,1);
 }
 const key=o.getState().sourceKey;
 o.ingest({...next,signal_epoch_id:'new-epoch'});assert.notEqual(o.getState().sourceKey,key);assert.equal(o.filteredBufferRef.current.length,1);
 o.ingest({...next,timebase:{...next.timebase,clock_id:'different-clock'}});assert.equal(o.filteredBufferRef.current.length,1);
 const noClock={...next,timebase:{ticks_per_second:1000}};o.ingest(noClock);assert.equal(o.pulseBufferRef.current.length,0);assert.match(o.getState().filterReason,/no disponible/);
});
