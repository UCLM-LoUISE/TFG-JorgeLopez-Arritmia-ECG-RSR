import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createLibraryReplay, validateCatalog, validatePage, referenceSummary, librarySeekTick } from './mitbihLibrary.js';
import { requestResearchJson } from './apiConfig.js';
const catalog = JSON.parse(await readFile(new URL('../../../backend/src/research/mitbihCatalog.json', import.meta.url), 'utf8'));
const record = (id = '201', changes = {}) => ({ ...structuredClone(catalog.records.find(r => r.record_id === id)), authorized: true, annotations_authorized: true, inference_authorized: false,
  scope: { start_tick: 0, end_tick: 650000, channels: [0,1], amplitudes: true }, expires_at: '2099-01-01T00:00:00Z', ...changes });
function page(q, r = record(q.record_id)) {
  const { start_tick: start, count, channel } = q, end = start + count, source = `mitbih_original/1.0.0/${r.record_id}`;
  return { kind:'library_page',artificial:false,inference_authorized:false,start_tick:start,end_tick:end,scope:r.scope,source_end_tick:650000,
    expires_at:r.expires_at,end_of_page:true,end_of_scope:end===r.scope.end_tick,end_of_source:end===650000,
    signal:{identity:{source_type:'annotated_reference',source_id:source,record_id:r.record_id,group_id:r.group_id},signal_epoch_id:source+'/epoch/0',split:r.split,
      channel:{...r.channels[channel],lead:r.channels[channel].name,channel_id:r.channels[channel].name},nominal_sampling_rate_hz:360,
      representation:'raw',timebase:{clock_id:source+'/clock/source-index',timestamp_origin:'uniform_source_reconstructed',ticks_per_second:360,uniform_period_ticks:1,grid_origin_tick:0},
      samples:{values:Array.from({length:count},(_,i)=>(start+i)%17/200),time_ticks:Array.from({length:count},(_,i)=>start+i),source_indices:Array.from({length:count},(_,i)=>start+i)}},
    annotations:q.annotations?[{start_tick:start,end_tick:end,label:'(N'}]:null };
}
const flush = async () => { for(let i=0;i<20;i++)await Promise.resolve(); };
test('48 metadata rows validate and protected sources cannot be promoted', () => {
  const c = { ...catalog, inference_authorized:false, records:catalog.records.map(r => record(r.record_id,{authorized:false,scope:null})) };
  assert.equal(validateCatalog(c).records.length,48);
  c.records[0].record_id=c.records[1].record_id;assert.throws(()=>validateCatalog(c));
});
test('seek at 0/1/15/30 min is O(one bounded read), original ticks and no prefix reconstruction', async () => {
  const calls=[];const c=createLibraryReplay({readPage:async q=>{calls.push(q);return page(q);}});
  assert.equal((await c.load(record(),0)).status,'loaded');
  for(const tick of [0,21600,324000,648000]) {
    const before=calls.length;await c.seek(tick);assert.equal(calls.length-before,1);
    assert.ok(calls.at(-1).count<=7200);assert.equal(c.getState().lastSample.time_ticks,tick);
    assert.ok(c.getState().diagnostics.retained<=7200);assert.equal(c.getState().replayState.currentTimeMs,tick/360*1000);
  }
  await c.seek(650000);assert.equal(c.getState().replayState.status,'finished');assert.match(c.getState().reference.label,/Cola incompleta/);c.cancel();
});
test('continuous play retains RAW and one contiguous prefetch without unbounded cache', async () => {
  const calls=[];const c=createLibraryReplay({readPage:async q=>{calls.push(q);return page(q);}});await c.load(record(),0);c.play();
  for(let i=0;i<80;i++){await c.advance(1000);await flush();}
  const s=c.getState();assert.ok(s.replayState.currentTimeMs>=79000);assert.ok(s.diagnostics.cachePages<=2);assert.equal(s.diagnostics.maxRetained,7200);
  for(let i=1;i<s.sampleBufferRef.current.length;i++)assert.equal(s.sampleBufferRef.current[i].sample_index,s.sampleBufferRef.current[i-1].sample_index+1);
  assert.ok(calls.length<15);c.cancel();
});
test('late page after seek, pause, source/channel replacement and unmount is discarded', async () => {
  for(const action of ['seek','pause','cancel','source','channel']) {
    let resolve, first=true;const c=createLibraryReplay({readPage:q=>{if(first){first=false;return new Promise(r=>{resolve=()=>r(page(q));});}return Promise.resolve(page(q));}});
    const old=c.load(record(),0);
    if(action==='seek')await c.seek(324000);
    if(action==='pause')c.pause();if(action==='cancel')c.cancel();
    if(action==='source')await c.load(record('202'),0);if(action==='channel')await c.load(record(),1);
    resolve();await old;
    const s=c.getState();assert.equal(s.lastSample?.sample_index??null,action==='seek'?324000:action==='pause'||action==='cancel'?null:0);
    if(action==='source')assert.equal(s.record.record_id,'202');if(action==='channel')assert.equal(s.lastSample.channel_name,'V1');c.cancel();
  }
});
test('failure and expiry retire amplitudes/reference; no automatic retry', async () => {
  let now=0;const c=createLibraryReplay({now:()=>now,readPage:async q=>page(q)});await c.load(record(),0);
  now=Date.parse('2100-01-01');c.checkExpiry();assert.equal(c.getState().sampleCount,0);assert.equal(c.getState().record,null);assert.match(c.getState().replayState.error,/caducado/);
  const broken=createLibraryReplay({readPage:async()=>{throw Error('Source changed');}});await broken.load(record(),0);broken.play();
  assert.equal(broken.getState().diagnostics.requests,1);assert.equal(broken.getState().replayState.status,'error');broken.cancel();
});
test('duplicate seek while a page is pending shares the operation', async () => {
  const resolves=[],calls=[];const c=createLibraryReplay({readPage:q=>{calls.push(q);return new Promise(r=>{resolves.push(()=>r(page(q)));});}});
  const load=c.load(record(),0);const a=c.seek(324000),b=c.seek(324000);assert.equal(a,b);assert.equal(calls.length,2);
  resolves[1]();await a;resolves[0]();await load;assert.equal(c.getState().lastSample.time_ticks,324000);c.cancel();
});
test('play reaches the exclusive source and permission ends without padding', async () => {
  for(const end of [7200,650000]) {
    const r=record('201',{scope:{start_tick:0,end_tick:end,channels:[0],amplitudes:true}});
    const c=createLibraryReplay({readPage:async q=>page(q,r)});await c.load(r,0);await c.seek(end-1);c.play();
    await c.advance(10);assert.equal(c.getState().replayState.status,'finished');
    assert.equal(c.getState().lastSample.sample_index,end-1);assert.equal(c.getState().replayState.fragmentLimited,end<650000);c.cancel();
  }
});
test('wrong record/channel/clock/annotation permission and request extent are rejected', () => {
  const q={record_id:'201',channel:0,start_tick:0,count:3600,annotations:true};
  for(const change of [p=>p.signal.identity.record_id='202',p=>p.signal.channel.index=1,p=>p.signal.timebase.grid_origin_tick=1,p=>p.end_of_source=true,p=>p.signal.samples.values[0]=Infinity,p=>p.annotations[0].start_tick=5,p=>p.inference_authorized=true]) {
    const p=page(q);change(p);assert.throws(()=>validatePage(p,record(),0,0,3600));
  }
  assert.throws(()=>validatePage(page(q),record('201',{annotations_authorized:false}),0,0,3600));
});
test('rhythm purity distinguishes unknown, other, mixed, pure and incomplete', () => {
  assert.equal(referenceSummary(null,0,3600,650000).eligible,false);
  assert.match(referenceSummary([{start_tick:0,end_tick:10,label:null},{start_tick:10,end_tick:3600,label:'(N'}],0,3600,650000).label,/desconocida/);
  assert.equal(referenceSummary([{start_tick:0,end_tick:3600,label:'(AFIB'}],0,3600,650000).label,'AFIB');
  assert.match(referenceSummary([{start_tick:0,end_tick:100,label:'(N'},{start_tick:100,end_tick:3600,label:'(AFIB'}],0,3600,650000).label,/mixta/);
  assert.match(referenceSummary([{start_tick:0,end_tick:3600,label:'(VT'}],0,3600,650000).label,/distinto/);
});
test('RAW and references remain identical across filter reads, channel changes use declared names', async () => {
  const c=createLibraryReplay({readPage:async q=>page(q)});await c.load(record(),1);await c.seek(5000);
  const s=c.getState(),raw=JSON.stringify(s.sampleBufferRef.current),reference=JSON.stringify(s.reference),requests=s.diagnostics.requests;
  assert.ok(s.observation.filteredBufferRef.current.length>0);assert.equal(s.lastSample.channel_name,'V1');
  for(let i=0;i<100;i++)c.getState().observation.filteredBufferRef.current.at(-1);
  assert.equal(JSON.stringify(c.getState().sampleBufferRef.current),raw);assert.equal(JSON.stringify(c.getState().reference),reference);assert.equal(c.getState().diagnostics.requests,requests);c.cancel();
});
test('browser HTTP reader enforces byte cap before JSON parsing', async () => {
  await assert.rejects(requestResearchJson('/page',{maxResponseBytes:16,fetchImpl:async()=>new Response('x'.repeat(17))}),e=>e.code==='response_limit');
  assert.deepEqual(await requestResearchJson('/page',{maxResponseBytes:16,fetchImpl:async()=>new Response('{"x":1}')}),{x:1});
});


test('pause identifies a transport stop separately from source/seek resets and never reemits closed windows', async () => {
  const resets = [], windows = [];
  const c = createLibraryReplay({readPage:async q=>page(q), onReset:reason=>resets.push(reason),
    onAnalyticalWindow:window=>windows.push(window)});
  await c.load(record(),0);c.play();
  for(let i=0;i<21;i++){await c.advance(1000);await flush();}
  assert.deepEqual(windows.map(w=>w.start_tick),[0,3600]);
  const completed = structuredClone(windows);
  c.pause();assert.equal(resets.at(-1),'pause');
  await c.advance(1000);assert.deepEqual(windows,completed);
  c.play();for(let i=0;i<20;i++){await c.advance(1000);await flush();}
  assert.deepEqual(windows.map(w=>w.start_tick),[0,3600,10800]);
  assert.deepEqual(windows.slice(0,2),completed);
  await c.seek(0);assert.equal(resets.at(-1),'source_or_seek');
  c.cancel();assert.equal(resets.at(-1),'source_or_seek');
});

test('presentation context retains accepted-window identity on pause and retires it on seek/source change', async () => {
  const windows = [], calls = [];
  const c = createLibraryReplay({readPage:async q=>{ calls.push(q); return page(q); },
    onAnalyticalWindow:window=>windows.push(window)});
  await c.load(record(),0);
  assert.equal(c.getState().presentationContext, null);
  c.play();
  for(let i=0;i<11;i++){await c.advance(1000);await flush();}
  const context = c.getState().presentationContext, window = windows.at(-1);
  assert.ok(window);
  for(const field of ['source_ref','signal_epoch_id','clock_id','channel_ref','execution_id','window_policy_ref','temporal_policy_ref']) {
    assert.equal(context[field],window[field]);
  }
  assert.equal(context.ticks_per_second,360);
  const original = structuredClone(context), raw = structuredClone(c.getState().sampleBufferRef.current);
  context.channel_ref='caller-change';
  assert.deepEqual(c.getState().presentationContext,original);
  const requestCount=calls.length, windowCount=windows.length;
  c.pause();
  assert.deepEqual(c.getState().presentationContext,original);
  assert.deepEqual(c.getState().sampleBufferRef.current,raw);
  assert.equal(calls.length,requestCount);assert.equal(windows.length,windowCount);
  c.clearVisual();assert.equal(c.getState().sampleCount,0);
  assert.deepEqual(c.getState().presentationContext,original);
  await c.seek(0);assert.equal(c.getState().presentationContext,null);
  await c.load(record('202'),1);assert.equal(c.getState().presentationContext,null);
  c.cancel();assert.equal(c.getState().presentationContext,null);
});

test('percentage seek uses the authorized interval origin and never requests its forbidden prefix',async()=>{
  const r=record('201',{scope:{start_tick:7200,end_tick:14400,channels:[0],amplitudes:true}}),calls=[];
  const c=createLibraryReplay({readPage:async q=>{calls.push(q);return page(q,r);}});
  await c.load(r,0);
  assert.equal(c.getState().replayState.startTimeMs,20000);
  assert.equal(c.getState().replayState.currentTimeMs,20000);
  for(const [percent,tick] of [[0,7200],[25,9000],[50,10800],[100,14400],[-5,7200],[120,14400]]){
    assert.equal(librarySeekTick(percent,r.scope),tick);
    await c.seek(librarySeekTick(percent,r.scope));
  }
  assert.equal(librarySeekTick(NaN,r.scope),null);assert.equal(librarySeekTick(50,null),null);
  assert.ok(calls.every(q=>q.start_tick>=7200 && q.start_tick+q.count<=14400));
  c.cancel();
});
