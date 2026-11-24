import test from 'node:test';
import assert from 'node:assert/strict';
import { createSignalObservation } from './signalObservation.js';
import * as observationContract from './signalObservation.js';
import { createEcgIngestion } from './ecgIngestion.js';
import { estimateExperimentalPulse } from './ecgPulse.js';
import { heartRatePresentation as view } from './heartRatePresentation.js';
const rows = (n, offset=0) => Array.from({length:n},(_,i)=>({source:'A0',unit:'ADC_count',device_id:'fixture',session_id:'fixture-session',sample_index:i+offset,time_ms:(i+offset)*5,acquisition_sampling_rate_hz:200,value:500+200*Math.exp(-((((i+offset)%160-60)/4)**2))}));
const signal = (values, ticks=values.map((_,i)=>i*5)) => ({identity:{source_id:'fixture',source_type:'capture_replay'},signal_epoch_id:'one',channel:{channel_id:'A0',name:'A0',unit:'ADC_count'},timebase:{clock_id:'ms',ticks_per_second:1000,timestamp_origin:'source_observed',uniform_period_ticks:null},nominal_sampling_rate_hz:200,representation:'raw',samples:{values,time_ticks:ticks,source_indices:values.map((_,i)=>i)}});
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
test('F04/V02: original FC, filter and analytical windows invariant across batches and visual eviction', () => {
  const input = rows(4400);
  const decay = Math.exp(-1); // Sampling interval and filter time constant are both 5 ms.
  let value = input[0].value;
  const expectedFilter = input.map(row => {
    value = decay * value + (1 - decay) * row.value;
    return { value, time_ms: row.time_ms, sample_index: row.sample_index };
  }).filter(row => row.time_ms >= input.at(-1).time_ms - 20000);

  for (const size of [1, 10, 32, input.length]) {
    const windows = [];
    const ingress = createEcgIngestion({
      sourceType: 'capture_replay', sourceId: 'same-fixture', visualCapacity: 3,
      onWindow: window => windows.push(window)
    });
    for (let i = 0; i < input.length; i += size) {
      ingress.ingestMessage({ type: 'ecg_batch', samples: input.slice(i, i + size) });
    }
    const pulse = estimateExperimentalPulse(ingress.observation.pulseBufferRef.current);
    assert.equal(pulse.pulseBpm, 75);
    assert.equal(pulse.latestRrMs, 800);
    assert.equal(ingress.bufferRef.current.length, 3);

    const filtered = ingress.observation.filteredBufferRef.current;
    assert.equal(filtered.length, expectedFilter.length);
    for (const [i, actual] of filtered.entries()) {
      const expected = expectedFilter[i];
      assert.equal(actual.sample_index, expected.sample_index);
      assert.equal(actual.time_ms, expected.time_ms);
      close(actual.value, expected.value);
    }

    assert.equal(windows.length, 2);
    for (const [i, window] of windows.entries()) {
      const raw = input.slice(i * 2000, (i + 1) * 2000);
      assert.equal(window.start_tick, i * 10000);
      assert.equal(window.end_tick, (i + 1) * 10000);
      assert.equal(window.availability, 'ready');
      assert.equal(window.reason_code, null);
      assert.equal(window.raw_sample_count, raw.length);
      assert.equal(window.prepared_sample_count, raw.length);
      assert.deepEqual(window.X, raw.map(row => row.value));
    }
    assert.equal(input[60].value, 700);
    assert.equal(input[60].time_ms, 300);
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
test('O01: observation never labels an empty, unknown or incompatible clock as recorded',()=>{
 const original=signal(Array.from({length:12},(_,i)=>500+i));
 const variants=[{clock_id:''},{clock_id:'   '},{timestamp_origin:undefined},{timestamp_origin:'unknown'},
  {timestamp_origin:'generated'},{timestamp_origin:'uniform_source_reconstructed'},
  {ticks_per_second:360},{uniform_period_ticks:5}];
 for(const changes of variants){
  const o=createSignalObservation();o.ingest({...original,timebase:{...original.timebase,...changes}});
  assert.equal(o.pulseBufferRef.current.length,0,JSON.stringify(changes));
  assert.equal(o.getState().lastSample.time_source,'unverified',JSON.stringify(changes));
  assert.ok(o.filteredBufferRef.current.every(s=>Number.isNaN(s.value)));
  let calls=0;
  const rejected=observationContract.resolveObservationPulse(o.getState(),{hasRaw:true,estimate:()=>{calls++;}});
  assert.equal(rejected.integrationStatus,'input_unavailable');assert.equal(o.getState().inputIssue,'invalid_clock');
  assert.match(rejected.quality.reason,/Tiempo original no verificable/);assert.equal(calls,0);
 }
});
test('O02: observed ADC at a nonzero index stays original; reference grid is visual-only',()=>{
 const adc=signal(Array.from({length:12},(_,i)=>500+i),Array.from({length:12},(_,i)=>5005+5*i));
 adc.samples.source_indices=adc.samples.values.map((_,i)=>1001+i);
 const copy=structuredClone(adc),o=createSignalObservation();o.ingest(adc);
 assert.equal(o.pulseBufferRef.current[0].time_ms,5005);assert.equal(o.pulseBufferRef.current[0].sample_index,1001);
 assert.equal(o.getState().lastSample.time_source,'recorded');assert.deepEqual(adc,copy);
 const reference={...adc,identity:{source_id:'reference',source_type:'annotated_reference'},
  channel:{channel_id:'MLII',name:'MLII',unit:'mV'},nominal_sampling_rate_hz:360,
  timebase:{clock_id:'source-index',ticks_per_second:360,timestamp_origin:'uniform_source_reconstructed',uniform_period_ticks:1,grid_origin_tick:0},
  samples:{values:Array.from({length:12},(_,i)=>i/10),time_ticks:Array.from({length:12},(_,i)=>100+i),source_indices:Array.from({length:12},(_,i)=>100+i)}};
 o.ingest(reference);assert.equal(o.pulseBufferRef.current.length,0);assert.ok(Number.isFinite(o.filteredBufferRef.current.at(-1).value));
 assert.equal(o.getState().lastSample.time_source,'recorded');
 o.ingest({...reference,timebase:{...reference.timebase,timestamp_origin:'source_observed'}});
 assert.ok(o.filteredBufferRef.current.every(s=>Number.isNaN(s.value)));
});
test('O03: malformed sample arrays invalidate the observation without retaining an old FC context',()=>{
 const good=signal(Array.from({length:12},(_,i)=>500+i));
 const badSamples=[{values:null,time_ticks:[],source_indices:null},
  {values:[500,501],time_ticks:[0],source_indices:[0,1]},
  {values:[500,501],time_ticks:[0,5],source_indices:[0]}];
 for(const samples of badSamples){
  const o=createSignalObservation();o.ingest(good);
  assert.doesNotThrow(()=>o.ingest({...good,samples}));
  assert.equal(o.pulseBufferRef.current.length,0);assert.equal(o.getState().inputIssue,'invalid_samples');
  assert.match(o.getState().filterReason,/no disponible/);
 }
 const o=createSignalObservation();o.ingest({...good,samples:{...good.samples,source_indices:null}});
 assert.equal(o.pulseBufferRef.current.length,12);
});
test('O04: missing or incompatible observation with RAW is an integration error, never empty estimator input',()=>{
 assert.equal(typeof observationContract.resolveObservationPulse,'function');
 let calls=0;const estimate=()=>{calls++;throw new Error('must not estimate absent observation');};
 const current=createSignalObservation().getState();
 for(const snapshot of [undefined,null,{}, {...current,schema:undefined}, {...current,schema:'signal_observation/0.0.0'},
  {...current,pulseBufferRef:{}}, {...current,revision:NaN}, {...current,tracePulseEstimate:undefined}]){
  const p=observationContract.resolveObservationPulse(snapshot,{hasRaw:true,estimate});
  assert.equal(p.integrationStatus,'error');assert.equal(p.pulseBpm,null);assert.equal(p.latestRrMs,null);assert.deepEqual(p.peaks,[]);
  assert.match(p.quality.reason,/Señal recibida.*observación.*Recarga/i);
 }
 assert.equal(calls,0);
 const waiting=observationContract.resolveObservationPulse(null,{hasRaw:false,estimate});
 assert.equal(waiting.integrationStatus,'waiting');assert.match(waiting.quality.reason,/Esperando señal original/);assert.equal(calls,0);
});
test('O05: current observation passes exactly its RAW context to the estimator and preserves input errors',()=>{
 assert.equal(typeof observationContract.resolveObservationPulse,'function');
 const o=createSignalObservation();o.ingest(signal(Array.from({length:12},(_,i)=>500+i)));
 const snapshot=o.getState();assert.equal(snapshot.schema,'signal_observation/2.0.0');
 const result={pulseBpm:null,latestRrMs:null,peaks:[],rrIntervals:[],quality:{sufficient:false}};let calls=0;
 const estimate=input=>{calls++;assert.equal(input,o.pulseBufferRef.current);return result;};
 const traced=observationContract.resolveObservationPulse(snapshot,{hasRaw:true,estimate});
 assert.equal(traced.pulseBpm,result.pulseBpm);assert.equal(traced.latestRrMs,result.latestRrMs);
 assert.deepEqual(traced.peaks,result.peaks);assert.deepEqual(traced.quality,result.quality);
 assert.equal(traced.evidenceSchema,'pulse_evidence/1.0.0');assert.equal(calls,1);
 o.ingest({...signal([500]),samples:{values:[500],time_ticks:[],source_indices:[0]}});
 const rejected=observationContract.resolveObservationPulse(o.getState(),{hasRaw:true,estimate});
 assert.equal(rejected.integrationStatus,'input_unavailable');assert.equal(rejected.pulseBpm,null);assert.match(rejected.quality.reason,/estructura.*original/i);
 assert.equal(calls,1);
});
test('O06: input issue names the failed contract, recovers on valid input and ignores an auxiliary-only delivery',()=>{
 const good=signal(Array.from({length:12},(_,i)=>500+i));
 const cases=[[{...good,channel:{...good.channel,unit:'mV'}},'incompatible_profile',/perfil.*incompatible/i],
  [{...good,representation:'processed'},'incompatible_profile',/perfil.*incompatible/i],
  [{...good,samples:{values:[NaN],time_ticks:[0],source_indices:[0]}},'invalid_sample',/Muestra original inválida/]];
 for(const [bad,code,reason] of cases){
  const o=createSignalObservation();o.ingest(good);o.ingest(bad);
  assert.equal(o.getState().inputIssue,code);assert.equal(o.pulseBufferRef.current.length,0);
  const rejected=observationContract.resolveObservationPulse(o.getState(),{hasRaw:true,estimate:()=>assert.fail('invalid input must not estimate')});
  assert.match(rejected.quality.reason,reason);
  o.ingest(good);assert.equal(o.getState().inputIssue,null);assert.equal(o.pulseBufferRef.current.length,12);
  const before=o.getState(),buffer=o.pulseBufferRef.current;
  o.ingest({...good,samples:{values:[NaN],time_ticks:[60],source_indices:[12]}},{visibleEndTick:60});
  assert.deepEqual(o.getState(),before);assert.equal(o.pulseBufferRef.current,buffer);
 }
});
