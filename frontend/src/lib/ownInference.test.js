import test from 'node:test';
import assert from 'node:assert/strict';
import {createEcgIngestion} from './ecgIngestion.js';
import {createInferenceClient,projectWindow,validateInferenceResponse,windowBinding,alignExpected} from './inferenceClient.js';
import {createDemoWindows} from './mitbihDemo.js';
import {ownLibraryWindow} from './ownModelWindow.js';
const model={id:'own-nafib-multiscale-v1',version:'20261030-v1',kind:'own_experimental',hash:'a'.repeat(64),
  manifest_sha256:'b'.repeat(64),authorized:true,loaded:true,preparation_ref:'own/fixture',preparation_sha256:'c'.repeat(64)};
const rows=Array.from({length:4201},(_,i)=>({sample_index:i,time_ms:i*5+(i?i%3:0),value:500+Math.sin(i/9)*70,
  source:'A0',lead:'unknown',acquisition_sampling_rate_hz:200}));
function adcWindows(input=rows,batch=32) {
  const windows=[], pipeline=createEcgIngestion({sourceId:'own-artificial',onWindow:w=>windows.push(w),visualCapacity:7});
  for(let i=0;i<input.length;i+=batch)pipeline.ingestMessage({type:'ecg_batch',device_id:'FABRICATED',session_id:'fixture',samples:input.slice(i,i+batch)});
  return {windows,pipeline};
}
const flush=()=>new Promise(resolve=>setImmediate(resolve));
function response(request) {
  const w=request.window,binding=windowBinding(w),scores=[.75,.25],logits=[Math.log(3),0];
  return {request_id:request.request_id,generation:request.generation,model_id:model.id,model_version:model.version,model_hash:model.hash,binding,
    result:{contract_version:w.contract_version,result_id:'own-fixture-result',execution_id:w.execution_id,window_ref:w.window_id,
      source_ref:w.source_ref,signal_epoch_id:w.signal_epoch_id,clock_id:w.clock_id,channel_ref:w.channel_ref,
      interval:{start_tick:w.start_tick,end_tick:w.end_tick,ticks_per_second:w.timebase.ticks_per_second},decision_time:w.decision_time,
      model_ref:`${model.id}/${model.version}/sha256:${model.hash}`,status:'available',reason_code:null,detail_code:'own_experimental_inference',
      predicted_class:'N',scores,technical_label:null,result_kind:'model',clinical_confidence:false,preparation_ref:model.preparation_ref,
      representation_ref:'own_sequence/derived360Hz/3600/float32',execution_evidence:{status:'COMPLETED',model_id:model.id,model_version:model.version,
        checkpoint_sha256:model.hash,manifest_sha256:model.manifest_sha256,campaign_id:'own-nafib-20261030-v1',operation_id:'d'.repeat(32),
        tensor_sha256:'e'.repeat(64),class_order:['N','AFIB'],scores,logits,predicted_class:'N',binding,preparation_ref:model.preparation_ref,
        preparation_sha256:model.preparation_sha256,preparation:{tensor_sha256:'e'.repeat(64),raw_preserved:true},route:'web',device:'cpu',precision:'float32',
        threads:4,batch:1,model_state_unchanged:true,clinical_confidence:false}}};
}

test('own ADC antecedent is original and invariant to batches, never successor; RAW stays unchanged',()=>{
  const runs=[1,10,32,rows.length].map(batch=>adcWindows(rows,batch).windows);
  for(const run of runs.slice(1))assert.deepEqual(run,runs[0]);
  const [first,second]=runs[0];assert.equal(first.availability,'ready');assert.equal(second.availability,'ready');
  assert.equal(first.own_preparation_context.antecedent,null);
  const previous=second.own_preparation_context.antecedent;
  assert.equal(previous.tick,first.samples.time_ticks.at(-1));assert.equal(previous.value,first.X.at(-1));
  assert.ok(previous.tick<second.start_tick);assert.ok(second.samples.time_ticks[0]>second.start_tick);
  const index=rows.findIndex(r=>r.time_ms>=first.end_tick),changed=rows.map(r=>({...r}));changed[index].value=999;
  assert.deepEqual(adcWindows(changed).windows[0],first);
  const {pipeline}=adcWindows(rows);pipeline.beginExecution({reason:'source_changed'});
  const reset=pipeline.ingestMessage({type:'ecg_batch',device_id:'OTHER',session_id:'other',samples:rows.slice(0,2001)}).windows[0];
  assert.equal(reset.own_preparation_context.antecedent,null);
});
test('own model source projection excludes reference; ADC unknown reference still invokes independent model',async()=>{
  const w=adcWindows().windows[0],calls=[];
  const client=createInferenceClient({request:async(_path,options)=>{const r=JSON.parse(options.body);calls.push(r);return response(r);}});
  client.configure(model);client.submitWindow(w);await flush();
  assert.equal(calls.length,1);assert.equal(calls[0].window.annotations,undefined);assert.equal(calls[0].window.expected,undefined);
  assert.deepEqual(calls[0].window.X,w.X);assert.equal(client.getState().results[0].result.status,'available');
  assert.equal(client.getState().results[0].expected.expected_label,null);client.dispose();
});
test('own inference requires explicit load and rejects stale response after seek/model/source reset',async()=>{
  const w=adcWindows().windows[0];let calls=0,complete;
  const client=createInferenceClient({request:async(_path,options)=>{calls++;const r=JSON.parse(options.body);return new Promise(resolve=>{complete=()=>resolve(response(r));});}});
  client.configure({...model,loaded:false});client.submitWindow(w);await flush();assert.equal(calls,0);
  client.reset();client.configure(model);client.submitWindow(w);await flush();assert.equal(calls,1);
  client.reset('seek');complete();await flush();assert.equal(client.getState().results.length,0);client.dispose();
});
test('own response proof binds all temporal identities and preparation/hash independently of old C142',()=>{
  const request={request_id:'r',generation:1,model_id:model.id,window:projectWindow(adcWindows().windows[0])},good=response(request);
  assert.equal(validateInferenceResponse(good,request,model),true);
  for(const change of [r=>r.result.execution_evidence.binding.clock_id='other',r=>r.result.execution_evidence.preparation_sha256='f'.repeat(64),
    r=>r.result.execution_evidence.campaign_id='issue142-real-c142-fcn42-epoch14-v1',r=>r.result.execution_evidence.model_state_unchanged=false,
    r=>r.result.scores=[.9,.1],r=>r.result.execution_evidence.manifest_sha256='f'.repeat(64)]) {
    const bad=structuredClone(good);change(bad);assert.equal(validateInferenceResponse(bad,request,model),false);
  }
});
test('own unavailable resident refreshes capabilities without loading weights or retrying a window',async()=>{
  const windows=adcWindows().windows;let calls=0,refreshes=0;
  const client=createInferenceClient({onModelStateChange:()=>{refreshes++;},request:async(_path,options)=>{
    calls++;const r=JSON.parse(options.body),out=response(r);out.result={...out.result,status:'unavailable',predicted_class:null,scores:null,
      execution_evidence:null,reason_code:'inference_error',detail_code:'own_explicit_load_required'};return out;
  }});
  client.configure(model);client.submitWindow(windows[0]);await flush();assert.equal(calls,1);assert.equal(refreshes,1);
  client.configure({...model,loaded:false});client.submitWindow(windows[1]);await flush();assert.equal(calls,1);
  assert.equal(client.getState().results.at(-1).result.detail_code,'own_explicit_load_required');client.dispose();
});
test('own incomplete or discontinuous intervals remain visible without sending them for inference',async()=>{
  let calls=0;const client=createInferenceClient({request:async()=>{calls++;throw Error('must not run');}});
  client.configure(model);const w={...adcWindows().windows[0],availability:'not_ready',reason_code:'gap',X:null};
  client.submitWindow(w);await flush();assert.equal(calls,0);assert.equal(client.getState().results[0].result.reason_code,'gap');client.dispose();
});
test('library projection keeps unknown/transition/outside-domain reference independent and seek aligned',()=>{
  const source='mitbih_original/1.0.0/203',signal={identity:{source_type:'annotated_reference',source_id:source,record_id:'203'},
    signal_epoch_id:source+'/epoch/0',channel:{channel_id:'MLII',name:'MLII',lead:'MLII',unit:'mV',index:0},
    timebase:{clock_id:source+'/clock/source-index',ticks_per_second:360,grid_origin_tick:0,uniform_period_ticks:1},
    samples:{values:Array.from({length:10800},(_,i)=>Math.sin(i/20)),time_ticks:Array.from({length:10800},(_,i)=>i),source_indices:Array.from({length:10800},(_,i)=>i)}};
  for(const [intervals,expectedReason] of [[[{start_tick:3600,end_tick:7200,label:null}],'reference_unknown'],
    [[{start_tick:3600,end_tick:7200,label:'(VT'}],'outside_target'],
    [[{start_tick:3600,end_tick:4000,label:'(N'},{start_tick:4000,end_tick:7200,label:'(AFIB'}],'reference_transition']]) {
    const output=[],consumer=createDemoWindows((row,s)=>output.push(ownLibraryWindow(row,s,intervals)));
    consumer.reset(1);consumer.feed(signal,0,7200,()=>({eligible:false,label:'unknown'}));
    assert.equal(output.length,1);assert.equal(output[0].start_tick,3600);assert.equal(output[0].availability,'ready');
    assert.equal(alignExpected(output[0],output[0].annotations).reason,expectedReason);
    assert.deepEqual(output[0].X,signal.samples.values.slice(3600,7200));
  }
});
