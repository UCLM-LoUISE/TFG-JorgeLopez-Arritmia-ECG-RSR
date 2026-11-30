import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { createEcgIngestion } from './ecgIngestion.js';
import { parseEcgCsv } from './ecgCsv.js';
import { createExpertSourceReadiness, expertOriginalSourceMetadata, expertSourceDescriptor, expertSourceReadinessPresentation, validateExpertSourceReadiness } from './expertSourceReadiness.js';
const { inspectSourceReadiness } = createRequire(import.meta.url)('../../../backend/src/research/expertSourceAdmission.js');
const source = () => expertSourceDescriptor({ mode:'live', analyticalState:{source_ref:'local-source',signal_epoch_id:'epoch',clock_id:'clock',channel_ref:'A0',execution_id:'e',ticks_per_second:1000,window_policy:{grid_origin_tick:0}},lastSample:{source:'A0',unit:'ADC_count',acquisition_sampling_rate_hz:200,subject_id:'PRIVATE',value:512,time_ms:10}});
const receipt = () => ({schema:'expert_source_readiness/1.0.0',context_seconds:10,stride_seconds:10,model_readiness:'not_checked',inference_executed:false,status:'blocked',blockers:[{code:'adc_calibration_unverified'}]});
test('source descriptor preserves original identities without RAW or participant identifiers',()=>{
 const d=source();assert.equal(d.source_ref,'local-source');assert.equal(d.ticks_per_second,1000);assert.equal(d.nominal_sampling_rate_hz,200);assert.equal(d.channel.lead,null);assert.equal(d.channel.calibration_ref,null);assert.doesNotMatch(JSON.stringify(d),/PRIVATE|subject_id|"value"|time_ms/);
});
test('source descriptor does not invent physical units, sampling, calibration or lead from A0',()=>{
 const d=expertSourceDescriptor({mode:'replay',analyticalState:{},lastSample:{source:'A0'}});assert.equal(d.source_type,'capture_replay');assert.equal(d.channel.unit,null);assert.equal(d.nominal_sampling_rate_hz,null);assert.equal(d.source_ref,null);
});
test('ADC presentation retains all four expert requirements even if server claims compatible',()=>{
 const p=expertSourceReadinessPresentation(source(),{...receipt(),status:'source_compatible',source_compatible:true,blockers:[]},'checked');assert.match(p.message,/ADC/);assert.equal(p.requirements.length,5);assert.match(p.requirements.join(' '),/cuatro expertos/);assert.equal(p.serviceMessage,null);
});
test('empty Directo and CSV have distinct source prompts and no prediction',()=>{
 for(const mode of ['live','replay']){const d=expertSourceDescriptor({mode});const p=expertSourceReadinessPresentation(d);assert.match(p.message,mode==='live'?/Esperando/:/Selecciona/);assert.equal(p.prediction,undefined);}
});
test('unknown admission diagnostics never expose raw server messages or paths',()=>{
 const p=expertSourceReadinessPresentation(source(),{blockers:[{code:'unknown',message:'/home/user/private/password'}]},'checked');assert.doesNotMatch(JSON.stringify(p),/password|private|\/home/);assert.match(p.requirements.at(-1),/rechazado/);
});
test('old backend or invalid response does not imply physical authorization',async()=>{
 for(const invalid of [null,{}, {...receipt(),inference_executed:true},{...receipt(),stride_seconds:5},{...receipt(),blockers:[null]}])assert.throws(()=>validateExpertSourceReadiness(invalid));
 const rows=[];const client=createExpertSourceReadiness({call:async()=>({}),onChange:x=>rows.push(x)});await client.check(source());assert.equal(rows.at(-1).status,'error');assert.match(expertSourceReadinessPresentation(source(),null,'error').serviceMessage,/bloqueada/);
});
test('admission request uses only source-readiness, never prepares or executes models',async()=>{
 const calls=[],rows=[];const client=createExpertSourceReadiness({call:async(...a)=>{calls.push(a);return receipt();},onChange:x=>rows.push(x)});await client.check(source());assert.equal(calls.length,1);assert.equal(calls[0][0],'/source-readiness');assert.deepEqual(JSON.parse(calls[0][1].body),{source:source()});assert.equal(rows.at(-1).status,'checked');
});
test('late readiness for source A is ignored after source B, even when transport ignores abort',async()=>{
 const pending=[],rows=[];const client=createExpertSourceReadiness({call:(_p,o)=>new Promise(resolve=>pending.push({resolve,signal:o.signal})),onChange:x=>rows.push(x)});
 const a=client.check(source());const b=client.check({...source(),source_ref:'source-B'});assert.equal(pending[0].signal.aborted,true);pending[1].resolve(receipt());await b;pending[0].resolve(receipt());await a;assert.equal(rows.at(-1).source.source_ref,'source-B');assert.equal(rows.filter(r=>r.status==='checked').length,1);
});
test('cancelling an admission check aborts the request and suppresses both late success and late failure', async () => {
  for (const outcome of ['success', 'failure']) {
    let finishRequest;
    const updates = [];
    const signals = [];
    const client = createExpertSourceReadiness({
      call: (_path, { signal }) => {
        signals.push(signal);
        return new Promise((resolve, reject) => {
          finishRequest = outcome === 'success' ? () => resolve(receipt()) : () => reject(new Error('admission service unavailable'));
        });
      },
      onChange: update => updates.push(update)
    });
    const descriptor = source();
    const run = client.check(descriptor);
    assert.equal(signals.length, 1);
    assert.equal(signals[0].aborted, false);
    client.cancel();
    assert.equal(signals[0].aborted, true);
    finishRequest();
    await run;
    assert.deepEqual(updates, [{ source: descriptor, status: 'checking', response: null }], outcome);
  }
});
test('MIT-BIH descriptor retains scope and excludes temporal preferences, references and samples',()=>{
 const d=expertSourceDescriptor({source:{source_type:'annotated_reference',source_ref:'mitbih_original/1.0.0/203',start_tick:3600,end_tick:7200,temporal_policy_ref:'v3-preference',reference:'AFIB',samples:[1,2],channel:{name:'MLII',unit:'mV',lead:'MLII',private_note:'no'}}});
 assert.equal(d.start_tick,3600);assert.equal(d.channel.unit,'mV');assert.doesNotMatch(JSON.stringify(d),/AFIB|samples|private_note|v3-preference/);
});

// Real ingestion/parser with artificial ADC rows; no files, weights, or inference.
// The visual samples deliberately lack unit/timebase, as in normal acquisition.
function producer(mode, { missingTime = false } = {}) {
 const rows=Array.from({length:2001},(_,i)=>({value:500+i%20,sample_index:i,time_ms:missingTime?null:i*5,
  source:'A0',lead:'unknown',acquisition_sampling_rate_hz:200}));
 const bufferRef={current:[]},windows=[];let metadata=null;
 const ingestion=createEcgIngestion({sourceType:mode==='live'?'live':'capture_replay',sourceId:'ARTIFICIAL-ADMISSION',
  bufferRef,visualCapacity:3,onWindow:window=>{windows.push(window);metadata=expertOriginalSourceMetadata(window)||metadata;}});
 if(mode==='live')ingestion.ingestMessage({type:'ecg_batch',device_id:'FIXTURE',session_id:'FIXTURE',samples:rows});
 else {
  const parsed=parseEcgCsv('value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n'+rows.map(row=>
   `${row.value},${row.time_ms??''},${row.sample_index},${row.source},${row.lead},${row.acquisition_sampling_rate_hz}`).join('\n'));
  ingestion.loadReplay(parsed,{sourceId:'ARTIFICIAL-CSV-ADMISSION'});
  ingestion.deliverReplayThrough(parsed.samples.length);
  ingestion.finishReplay();
 }
 return {ingestion,bufferRef,windows,get metadata(){return metadata;},descriptor:()=>expertSourceDescriptor({mode,
  analyticalState:ingestion.getState(),lastSample:bufferRef.current.at(-1),originalMetadata:metadata})};
}
const physicalBlockers=['adc_calibration_unverified','lead_unverified','polarity_unverified','device_sampling_unverified','expert_domain_policy_missing'];
for(const mode of ['live','replay'])test(`${mode} production metadata removes false unit/clock blockers while retaining all physical requirements`,()=>{
 const fixture=producer(mode),descriptor=fixture.descriptor(),window=fixture.windows[0];
 assert.equal(fixture.bufferRef.current.at(-1).unit,undefined);
 assert.equal(descriptor.channel.unit,'ADC_count');assert.deepEqual(descriptor.timebase,window.timebase);
 assert.deepEqual(descriptor.channel,window.channel);assert.equal(descriptor.timebase.timestamp_origin,'source_observed');
 assert.equal(fixture.bufferRef.current.length,3,'metadata never derives from retained canvas support');
 const result=inspectSourceReadiness(descriptor);
 assert.deepEqual(result.blockers.map(b=>b.code),physicalBlockers);
 assert.equal(result.source_compatible,false);assert.equal(result.inference_executed,false);assert.equal(result.model_readiness,'not_checked');
 assert.doesNotMatch(JSON.stringify(fixture.metadata),/samples|annotations|subject_id|raw_ref|"X"/);
 if(mode==='replay')assert.equal(fixture.windows.at(-1).availability,'not_ready','EOF tail does not erase already observed source metadata');
 window.channel.unit='MUTATED';window.timebase.timestamp_origin='MUTATED';
 assert.equal(fixture.metadata.channel.unit,'ADC_count');assert.equal(fixture.metadata.timebase.timestamp_origin,'source_observed','snapshot is independent of mutable envelope');
});
for(const mode of ['live','replay'])test(`${mode} missing original time remains blocked even when visualization can generate timestamps`,()=>{
 const fixture=producer(mode,{missingTime:true});
 assert.equal(fixture.metadata,null);assert.equal(fixture.windows.length,0);
 const descriptor=fixture.descriptor(),result=inspectSourceReadiness(descriptor);
 assert.equal(descriptor.timebase,undefined);assert.ok(result.blockers.some(b=>b.code==='original_clock_unverified'));
 assert.equal(result.source_compatible,false);assert.equal(result.inference_executed,false);
 if(mode==='replay')assert.equal(fixture.bufferRef.current.at(-1).time_source,'generated');
});
test('metadata from a previous source, epoch, clock, channel, execution or mode cannot qualify the current source',()=>{
 const fixture=producer('live'),analyticalState=fixture.ingestion.getState();
 for(const key of ['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id']){
  const descriptor=expertSourceDescriptor({mode:'live',analyticalState:{...analyticalState,[key]:`${analyticalState[key]}-changed`},
   lastSample:fixture.bufferRef.current.at(-1),originalMetadata:fixture.metadata});
  assert.equal(descriptor.timebase,undefined,key);assert.equal(descriptor.channel.unit,null,key);
 }
 assert.equal(expertSourceDescriptor({mode:'replay',analyticalState,originalMetadata:fixture.metadata}).timebase,undefined);
});
test('prepared, invalid or mismatched producer envelopes do not establish original metadata',()=>{
 const fixture=producer('live'),window=fixture.windows[0];
 for(const update of [{availability:'not_ready'},{technical_quality:{status:'fail'}},{preparation_ref:'model-preparation'},
  {representation_ref:'visual-filter'},{clock_id:'other-clock'},{channel_ref:'other-channel'},
  {identity:{...window.identity,source_id:'other-source'}},{identity:{...window.identity,source_type:'annotated_reference'}}]){
  assert.equal(expertOriginalSourceMetadata({...window,...update}),null);
 }
 assert.equal(expertOriginalSourceMetadata(null),null);
});
