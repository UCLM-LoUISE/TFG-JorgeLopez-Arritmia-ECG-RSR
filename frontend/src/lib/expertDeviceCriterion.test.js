import assert from 'node:assert/strict';
import test from 'node:test';
import { deviceSourceWithAdmission, deviceScope, deviceWindowMatches } from './expertDeviceCriterion.js';
import { createExpertCriterion, expertSourceKey, expertRequestWindow, validateExpertResponse } from './expertCriterion.js';
import { expertInterval, expertTechnicalExport } from './expertCriterionPresentation.js';
import { createEcgIngestion } from './ecgIngestion.js';
// Artificial control-plane fixtures. No physiology, registered real profile or checkpoints.
const admission = { state:'research_admitted', physical_profile_id:'TEST-ONLY', physical_profile_sha256:'a'.repeat(64),
  hardware_id:'fixture-hardware',hardware_revision:'fixture-revision',firmware_id:'fixture-fw',registry_sha256:'b'.repeat(64),
  policy_id:'e5d-fixture',policy_sha256:'c'.repeat(64) };
const policy = {id:admission.policy_id,sha256:admission.policy_sha256,context_seconds:10,stride_seconds:10,
 members:[{id:'V3',weight:.3414446023156539},{id:'C2_42',weight:.2877652276579832},{id:'FCN_42',weight:.13728699366926667},{id:'TCN',weight:.23350317635709628}]};
function inputs() {
 const output=[],ingress=createEcgIngestion({onExpertWindow:w=>output.push(w)});
 ingress.ingestMessage({type:'ecg_batch',device_id:'fixture-hardware',session_id:'session-physical',firmware_build_id:'fixture-fw',
  samples:Array.from({length:6001},(_,i)=>({value:450+i%41,time_ms:i*5,sample_index:i,source:'A0',acquisition_sampling_rate_hz:200}))});
 const source=deviceSourceWithAdmission({...ingress.getExpertSource(),end_tick:40000},admission);
 return {source,output};
}
const flush=async()=>{for(let i=0;i<40;i++)await Promise.resolve();};
const deferred=()=>{let resolve,reject;const promise=new Promise((a,b)=>{resolve=a;reject=b;});return {promise,resolve,reject};};
function fixture(override) {
 let session;const calls=[];
 function result(request) {
  const w=request.window,binding=Object.fromEntries(['window_id','execution_id','source_ref','signal_epoch_id','clock_id','channel_ref','start_tick','end_tick','window_policy_ref','temporal_policy_ref'].map(k=>[k,w[k]]));
  return {request_id:request.request_id,generation:request.generation,session_id:session.session_id,binding,
   result:{binding,session_id:session.session_id,policy_id:policy.id,policy_sha256:policy.sha256,status:'available',decision:'AFIB',
    interval:{start_tick:w.start_tick,end_tick:w.end_tick,ticks_per_second:1000},experts:policy.members.map(x=>({...x,vote:'AFIB'})),execution:{kind:'real',receipt_ref:'ARTIFICIAL-TRANSPORT-ONLY'}}};
 }
 const client=createExpertCriterion({requestId:()=>String(calls.length),call:async(route,options)=>{
  const body=JSON.parse(options.body||'{}'), item={route,body};calls.push(item);
  const custom=override?.(item,result);if(custom!==undefined)return custom;
  if(route==='/prepare')return {policy};
  if(route==='/sessions'){session={session_id:'fixture-session',scope:body.scope};return {state:'ACTIVE',session,policy};}
  if(route.endsWith('/windows'))return result(body);
  return {session:{session_id:session.session_id,status:route.endsWith('/eof')?'COMPLETED':'STOPPED'}};
 }});return {client,calls,result};
}
test('unregistered device scope never prepares or creates a model session',async()=>{
 const {source}=inputs();delete source.physical_profile_sha256;
 const {client,calls}=fixture();assert.equal(await client.start(source,0),false);assert.equal(calls.length,0);
});
test('incomplete or unapproved admission cannot enable the client route',()=>{
 const {source}=inputs();for(const changed of [{state:'calibration_pending'},{registry_sha256:'invalid'},{hardware_revision:null},{policy_sha256:null}])
 assert.equal(deviceSourceWithAdmission(source,{...admission,...changed}),null);
});
test('device scope uses original millisecond grid and rounds up prospectively',()=>{
 const {source}=inputs();assert.equal(deviceScope(source,10001).start_tick,20000);
 assert.throws(()=>deviceScope(source,39000),/No queda/);
 assert.notEqual(expertSourceKey(source),expertSourceKey({...source,registry_sha256:'d'.repeat(64)}));
});
test('10-second windows and physical identity are independently checked before submission',()=>{
 const {source,output}=inputs(),scope=deviceScope(source,0),w=output[0];assert.equal(deviceWindowMatches(w,scope),true);
 for(const changed of [{end_tick:5000},{source_ref:'other'},{device_identity:{...w.device_identity,firmware_build_id:'other'}},
 {timebase:{...w.timebase,ticks_per_second:360}},{execution_id:'old'}])assert.equal(deviceWindowMatches({...w,...changed},scope),false);
});
test('admitted artificial device transport uses the same prepare/start/predict/EOF lifecycle',async()=>{
 const {source,output}=inputs(),{client,calls}=fixture();assert.equal(await client.prepare(source,0),true);assert.equal(calls.length,1);
 assert.equal(await client.start(source,0),true);client.submit(output[0]);await flush();client.submit(output[1]);client.finish();await flush();
 assert.equal(client.getState().rows.length,2);assert.equal(client.getState().state,'FINISHED');
 assert.equal(client.getState().rows[0].ticks_per_second,1000);assert.equal(client.getState().rows[0].source_type,'live');
 assert.equal(calls.filter(x=>x.route==='/prepare').length,1);assert.equal(calls.filter(x=>x.route.endsWith('/windows')).length,2);
});
test('device results cannot relabel millisecond intervals as MIT-BIH ticks',()=>{
 const {output}=inputs(),w=output[0],request={request_id:'x',generation:1,window:w}, session={session_id:'s'};
 const binding=Object.fromEntries(['window_id','execution_id','source_ref','signal_epoch_id','clock_id','channel_ref','start_tick','end_tick','window_policy_ref','temporal_policy_ref'].map(k=>[k,w[k]]));
 const response={...request,session_id:'s',binding,result:{session_id:'s',policy_id:policy.id,policy_sha256:policy.sha256,binding,status:'available',decision:'N',interval:{start_tick:0,end_tick:10000,ticks_per_second:360},experts:policy.members,execution:{kind:'real',receipt_ref:'fixture'}}};
 assert.equal(validateExpertResponse(response,request,session,policy),false);
});
test('STOP rejects a late device response and preserves no stale decision after source reset',async()=>{
 const hold=deferred(),{source,output}=inputs(),{client,result}=fixture(item=>item.route.endsWith('/windows')?hold.promise:undefined);
 await client.start(source,0);client.submit(output[0]);const stop=client.resetSource('source_changed');await stop;
 hold.resolve(result({window:output[0],request_id:'ignored',generation:1}));await flush();assert.equal(client.getState().rows.length,0);
 assert.equal(client.getState().state,'STOPPED');assert.equal(client.submit(output[1]),false);
});
test('bounded device queue records omissions and never manufactures normal votes',async()=>{
 const hold=deferred(),{source,output}=inputs(),{client}=fixture(item=>item.route.endsWith('/windows')?hold.promise:undefined);
 await client.start(source,0);output.forEach(w=>client.submit(w));assert.equal(client.getState().queued,1);
 assert.equal(client.getState().rows.length,1);assert.equal(client.getState().rows[0].status,'unavailable');assert.equal(client.getState().rows[0].result,undefined);
 await client.stop();hold.resolve({});await flush();
});
test('device presentation preserves original units and does not invent MIT-BIH references',()=>{
 const row={source_type:'live',ticks_per_second:1000,binding:{start_tick:10000,end_tick:20000},policy};
 assert.equal(expertInterval(row),'10–20 s');const data=expertTechnicalExport(row);assert.equal(data.source.dataset,'Dispositivo ECG');
 assert.equal(data.binding.ticks_per_second,1000);assert.ok(data.limitations.includes('Referencia clínica independiente: no disponible.'));
});
test('annotations never enter any device prediction request',()=>{
 const {output}=inputs();const request=expertRequestWindow({...output[0],annotations:{label:'N'},expected:'N',reference:'N'});
 for(const key of ['annotations','expected','reference'])assert.equal(Object.hasOwn(request,key),false);
 assert.deepEqual(request.samples,output[0].samples);assert.deepEqual(request.right_context,output[0].right_context);
});
