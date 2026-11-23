import test from 'node:test';import assert from 'node:assert/strict';
import {createDemoWindows,createDemoController,demoComparison} from './mitbihDemo.js';
const signal=(start=0,count=3600)=>({identity:{record_id:'100'},channel:{index:0,name:'MLII',unit:'mV'},timebase:{grid_origin_tick:0,ticks_per_second:360},samples:{values:Array.from({length:count},(_,i)=>i%17/10),time_ticks:Array.from({length:count},(_,i)=>start+i),source_indices:Array.from({length:count},(_,i)=>start+i)}});
const ref=()=>({label:'AFIB',eligible:true});const flush=async()=>{for(let i=0;i<30;i++)await Promise.resolve();};
test('complete original windows independent of chunking; partial seek never shifts grid',()=>{
 for(const batch of [1,10,32,3600,7200]){const rows=[],b=createDemoWindows(w=>rows.push(w));b.reset();const s=signal(0,7200);for(let i=0;i<7200;i+=batch)b.feed(s,i,Math.min(i+batch,7200),ref);assert.deepEqual(rows.map(w=>[w.start_tick,w.end_tick,w.X.length]),[[0,3600,3600],[3600,7200,3600]]);assert.equal(b.retained(),0);}
 const rows=[],b=createDemoWindows(w=>rows.push(w));b.reset(1800);b.feed(signal(0,7200),0,7200,ref);assert.equal(rows.length,1);assert.equal(rows[0].start_tick,3600);
});
test('invalid/null/constant/channel never technically eligible',()=>{
 for(const change of [s=>s.samples.values[1]=null,s=>s.samples.values.fill(0),s=>s.channel.name='V1']){const rows=[],b=createDemoWindows(w=>rows.push(w)),s=signal();change(s);b.feed(s,0,3600,ref);assert.equal(rows[0].eligible,false);assert.equal(rows[0].X,null);}
});
test('same X executes identically for binary, absent, unknown, mixed and other references',async()=>{
 const requests=[], predictions=[];
 const references=[{label:'N',eligible:true},{label:'AFIB',eligible:true},{label:'Referencia no disponible',eligible:false},
   {label:'Referencia desconocida',eligible:false},{label:'Ventana mixta',eligible:false},{label:'Ritmo distinto de N/AFIB · (AFL',eligible:false}];
 for(const reference of references){
   const c=createDemoController({executionId:'same-artificial-input',call:async(route,o)=>{
     if(route!=='/windows')return {};
     const q=JSON.parse(o.body),binding={...q};delete binding.X;requests.push(q);
     return {status:'COMPLETED',artificial:false,predicted_class:'N',binding,consumed:1,max_forwards:4};
   }});
   await c.activate();let w;createDemoWindows(row=>w=row).feed(signal(),0,3600,()=>reference);
   assert.equal(w.eligible,true);assert.equal(w.reason,null);assert.equal(w.reference,reference);
   c.window(w);await flush();const row=c.getState().rows[0];assert.equal(row.result.predicted_class,'N');
   predictions.push(demoComparison(row.result,row.reference));
 }
 assert.equal(requests.length,6);for(const q of requests)assert.deepEqual(q,requests[0]);
 assert.deepEqual(predictions,['Coincidencia','Discrepancia',...Array(4).fill('Sin comparación binaria')]);
});
test('explicit activation, projected X only, adverse result and stale cancellation',async()=>{
 const requests=[];let resolve;const c=createDemoController({executionId:'fixture',call:async(route,o)=>{if(route==='/activate')return {};if(route==='/windows'){requests.push(JSON.parse(o.body));return new Promise(r=>resolve=r);}return {};}});
 let w;createDemoWindows(x=>w=x).feed(signal(),0,3600,ref);
 c.window(w);assert.equal(requests.length,0);await c.activate();c.window(w);assert.equal(requests.length,1);
 assert.ok(!('reference'in requests[0]));assert.ok(!('expected'in requests[0]));const binding={...requests[0]};delete binding.X;
 resolve({status:'COMPLETED',artificial:false,predicted_class:'N',binding,consumed:1,max_forwards:60});await flush();assert.equal(c.getState().rows[0].reference.label,'AFIB');assert.equal(c.getState().rows[0].result.predicted_class,'N');
 c.window({...w,start_tick:3600,end_tick:7200});c.cancel();resolve({status:'COMPLETED',artificial:false,predicted_class:'AFIB',binding});await flush();assert.equal(c.getState().rows.length,1);
});
test('bounded queue shows saturation; artificial/incorrect response is rejected',async()=>{
 let resolve;const c=createDemoController({executionId:'fixture',call:async route=>route==='/windows'?new Promise(r=>resolve=r):{}});await c.activate();let w;createDemoWindows(x=>w=x).feed(signal(),0,3600,ref);
 for(let i=0;i<4;i++)c.window({...w,start_tick:i*3600,end_tick:(i+1)*3600});assert.equal(c.getState().queued,2);assert.match(c.getState().rows[0].reason,/cola/);
 resolve({status:'COMPLETED',artificial:true,predicted_class:'N'});await flush();assert.equal(c.getState().active,false);assert.equal(c.getState().rows.filter(r=>r.result).length,0);
});
test('FCN shows only the current analysis while completed campaign windows remain deduplicated', async () => {
  const requests = [];
  let finishPending;
  const demo = createDemoController({ executionId: 'session-history-test', call: async (route, options) => {
    if (route !== '/windows') return {};
    const request = JSON.parse(options.body);
    requests.push(request);
    const binding = { ...request };
    delete binding.X;
    const result = { status: 'COMPLETED', artificial: false, predicted_class: 'N',
      binding, consumed: requests.length, max_forwards: 60 };
    if (request.start_tick === 7200) return new Promise(resolve => { finishPending = () => resolve(result); });
    return result;
  } });
  let first;
  createDemoWindows(window => { first = window; }).feed(signal(), 0, 3600, ref);
  await demo.activate();
  demo.window(first);
  await flush();
  demo.cancel(); // Pausing or stopping keeps accepted rows available.
  assert.deepEqual(demo.getState().rows.map(row => row.result.consumed), [1]);

  await demo.activate(); // Even the same record and channel can start a different session.
  assert.deepEqual(demo.getState().rows, []);
  demo.window(first);
  assert.equal(requests.length, 1);
  assert.deepEqual(demo.getState().rows, []);
  assert.match(demo.getState().status, /ya evaluada/);
  demo.window({ ...first, start_tick: 3600, end_tick: 7200 });
  await flush();
  assert.deepEqual(demo.getState().rows.map(row => row.start_tick), [3600]);
  demo.window({ ...first, start_tick: 7200, end_tick: 10800 });
  await flush();

  demo.resetSource();
  assert.equal(demo.getState().active, false);
  assert.deepEqual(demo.getState().rows, []);
  await demo.activate();
  demo.window({ ...first, record_id: '203' });
  await flush();
  finishPending(); // A reply from the old source arrives after the new session has a result.
  await flush();
  assert.deepEqual(demo.getState().rows.map(row => [row.record_id, row.result.consumed]), [['203', 4]]);
  demo.resetSource();
  assert.deepEqual(demo.getState().rows, []);
});
test('N to AFIB and AFIB to N are separate original windows; predictions are not reference copies',async()=>{
 const c=createDemoController({executionId:'independent-artificial-fixture',call:async(route,o)=>{
   if(route!=='/windows')return {};
   const q=JSON.parse(o.body),binding={...q};delete binding.X;
   return {status:'COMPLETED',artificial:false,predicted_class:q.X[0]<1?'N':'AFIB',binding,consumed:q.start_tick/3600+1,max_forwards:60};
 }});
 await c.activate();const b=createDemoWindows(w=>c.window(w));
 for(let i=0;i<3;i++){const s=signal(i*3600);s.samples.values=s.samples.values.map(v=>v+(i===2?2:0));b.feed(s,i*3600,(i+1)*3600,()=>({label:i===1?'AFIB':'N',eligible:true}));await flush();}
 assert.deepEqual(c.getState().rows.map(r=>[r.reference.label,r.result.predicted_class]),[['N','N'],['AFIB','N'],['N','AFIB']]);
 c.cancel();
});
