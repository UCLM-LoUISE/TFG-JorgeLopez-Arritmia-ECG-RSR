import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createLibraryReplay, validateCatalog, validatePage, referenceSummary, librarySeekTick } from './mitbihLibrary.js';
import { ApiRequestError, requestResearchJson } from './apiConfig.js';
import { V3_CONTEXT_PROFILES, V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';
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
test('E5-C independent original 10/10 consumer preserves V3 duration, crop, source clock and EOF', async () => {
  const original=[], experts=[];
  const profile=V3_CONTEXT_PROFILES.find(x=>x.context_seconds===7);
  const c=createLibraryReplay({readPage:async q=>page(q), temporalPolicyRef:profile.ref,
    onAnalyticalWindow:w=>original.push(w), onExpertWindow:w=>experts.push(w)});
  await c.load(record(),0,{start_tick:3600,end_tick:12600});const scope=c.getState().expertSource;
  assert.equal(scope.start_tick,3600);assert.equal(scope.end_tick,12600);assert.equal(scope.temporal_policy_ref,V3_DEFAULT_TEMPORAL_REF);
  c.play();for(let i=0;i<25;i++){await c.advance(1000);await flush();}
  assert.equal(c.getState().replayState.status,'finished');
  assert.deepEqual(experts.map(w=>[w.start_tick,w.end_tick,w.X.length]),[[3600,7200,3600],[7200,10800,3600]]);
  assert.ok(original.length>0);assert.ok(original.every(w=>w.X.length===2520));
  assert.ok(experts.every(w=>w.execution_id===scope.execution_id&&w.clock_id===scope.clock_id&&w.source_ref===scope.source_ref));
  assert.ok(experts.every(w=>w.X.every((v,i)=>v===(w.start_tick+i)%17/200)));
  const before=c.getState().expertSource.execution_id;await c.seek(7200);assert.notEqual(c.getState().expertSource.execution_id,before);
  c.setTemporalPolicy(V3_DEFAULT_TEMPORAL_REF);assert.equal(c.getState().expertSource.temporal_policy_ref,V3_DEFAULT_TEMPORAL_REF);c.cancel();
});
test('the library catalog permits display grants only for development records and requires 48 distinct IDs', () => {
  const metadata = {
    ...catalog,
    inference_authorized: false,
    records: catalog.records.map(row => record(row.record_id, {
      authorized: false, annotations_authorized: false, scope: null
    }))
  };
  assert.equal(validateCatalog(metadata).records.length, 48);
  for (const split of ['train', 'validation', 'test', 'excluded']) {
    const granted = structuredClone(metadata);
    const index = granted.records.findIndex(row => row.split === split);
    assert.notEqual(index, -1, split);
    granted.records[index] = record(granted.records[index].record_id);
    if (split === 'train' || split === 'validation') {
      assert.equal(validateCatalog(granted).records[index].authorized, true, split);
    } else {
      assert.throws(() => validateCatalog(granted), /Registro del catálogo incoherente/, split);
    }
  }
  metadata.records[0].record_id = metadata.records[1].record_id;
  assert.throws(() => validateCatalog(metadata), /Catálogo MIT-BIH incoherente/);
});
test('fractional Replay cursor survives cancellation and subsequent library reload without changing source ticks',async()=>{
 const windows=[];const c=createLibraryReplay({readPage:async q=>page(q),onExpertWindow:w=>windows.push(w)});
 await c.load(record('108'),0);c.play();await c.advance(53.7);await flush();
 assert.equal(c.getState().replayState.currentTimeMs,53.7);
 c.pause();c.cancel();assert.doesNotThrow(()=>c.cancel());assert.equal((await c.load(record('203'),0)).status,'loaded');
 assert.equal(c.getState().replayState.currentTimeMs,0);c.play();for(let i=0;i<10;i++){await c.advance(1000);await flush();}
 assert.deepEqual(windows.map(w=>[w.identity.record_id,w.start_tick,w.end_tick]),[['203',0,3600]]);c.cancel();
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

// All amplitudes below are manufactured by page(). No clinical signal, model
// weights or predictions are loaded by these range/clock regression tests.
test('E2 preset loads paused at original ticks, resets speed and finishes at the crop rather than source EOF',async()=>{
  for(const [start,end] of [[3600,18000],[403200,417600],[162000,198000]]){
    const r=record(),grant=structuredClone(r.scope),calls=[],windows=[];
    const range={start_tick:start,end_tick:end,case_id:'clock-fixture',label:'Referencia artificial para prueba'};
    const c=createLibraryReplay({readPage:async q=>{calls.push(q);return page(q,r);},onAnalyticalWindow:w=>windows.push(w)});
    c.setSpeed(2);
    assert.equal((await c.load(r,0,range)).status,'loaded');
    const loaded=c.getState();
    assert.equal(loaded.replayState.status,'paused');assert.equal(loaded.replayState.speed,1);
    assert.equal(loaded.replayState.startTimeMs,start*1000/360);
    assert.equal(loaded.replayState.currentTimeMs,start*1000/360);
    assert.equal(loaded.replayState.durationMs,end*1000/360);
    assert.equal(loaded.replayState.inferenceEndTick,end);
    assert.deepEqual(loaded.playbackRange,{start_tick:start,end_tick:end});
    assert.deepEqual(loaded.demoRange,range);assert.deepEqual(r.scope,grant);
    assert.equal(windows.length,0);assert.equal(loaded.sampleCount,1);
    await c.advance(1000);assert.equal(c.getState().sampleCount,1);
    // Mutating caller-owned input or snapshots cannot extend the playback.
    range.end_tick=650000;loaded.demoRange.end_tick=650000;loaded.playbackRange.end_tick=650000;
    c.play();
    for(let elapsed=0;elapsed<(end-start)/360;elapsed++){await c.advance(1000);await flush();}
    const finished=c.getState();
    assert.equal(finished.replayState.status,'finished');assert.equal(finished.replayState.endReason,'demo_range');
    assert.equal(finished.replayState.currentTimeMs,end*1000/360);
    assert.equal(finished.lastSample.time_ticks,end-1);
    assert.deepEqual(windows.map(w=>[w.start_tick,w.end_tick]),Array.from({length:(end-start)/3600},(_,i)=>[start+i*3600,start+(i+1)*3600]));
    assert.ok(windows.every(w=>w.timebase.grid_origin_tick===0&&w.timebase.ticks_per_second===360));
    assert.ok(calls.every(q=>q.start_tick>=start&&q.start_tick+q.count<=end));
    assert.ok(finished.sampleBufferRef.current.every(s=>s.time_ticks>=start&&s.time_ticks<end));
    const requestCount=calls.length,windowCount=windows.length;
    await c.advance(60000);assert.equal(calls.length,requestCount);assert.equal(windows.length,windowCount);
    assert.deepEqual(r.scope,grant);c.cancel();assert.equal(c.getState().demoRange,null);
  }
});

test('E2 non-aligned crop retains zero-origin complete windows and never pads its head or tail',async()=>{
  const range={start_tick:4100,end_tick:13000},calls=[],windows=[];
  const c=createLibraryReplay({readPage:async q=>{calls.push(q);return page(q);},onAnalyticalWindow:w=>windows.push(w)});
  await c.load(record(),0,range);c.play();
  for(let i=0;i<30;i++){await c.advance(1000);await flush();}
  assert.equal(c.getState().replayState.status,'finished');assert.equal(c.getState().lastSample.time_ticks,12999);
  assert.deepEqual(windows.map(w=>[w.start_tick,w.end_tick]),[[7200,10800]]);
  assert.match(c.getState().reference.label,/Cola incompleta/);
  assert.ok(calls.every(q=>q.start_tick>=4100&&q.start_tick+q.count<=13000));
  assert.ok(windows[0].samples.values.every((v,i)=>v===(7200+i)%17/200));
  c.cancel();
});

test('E2 prefetch does not expose future samples or close a window before playback reaches them',async()=>{
  const windows=[];const c=createLibraryReplay({readPage:async q=>page(q),onAnalyticalWindow:w=>windows.push(w)});
  await c.load(record(),0,{start_tick:3600,end_tick:14400});
  assert.equal(c.getState().sampleCount,1);assert.equal(c.getState().lastSample.time_ticks,3600);assert.equal(windows.length,0);
  c.play();for(let i=0;i<9;i++){await c.advance(1000);await flush();}
  assert.equal(c.getState().lastSample.time_ticks,6840);assert.equal(windows.length,0);
  await c.advance(1000);await flush();
  assert.deepEqual(windows.map(w=>[w.start_tick,w.end_tick]),[[3600,7200]]);
  c.cancel();
});

test('E2 seek, pause, restart and case replacement keep range boundaries and discard obsolete page deliveries',async()=>{
  const calls=[],windows=[],resets=[];let resolveOld,hold=true;
  const c=createLibraryReplay({readPage:q=>{calls.push(q);if(hold){hold=false;return new Promise(resolve=>{resolveOld=()=>resolve(page(q));});}return Promise.resolve(page(q));},
    onAnalyticalWindow:w=>windows.push(w),onReset:reason=>resets.push(reason)});
  const old=c.load(record(),0,{start_tick:3600,end_tick:18000,case_id:'old'});
  await c.load(record(),0,{start_tick:7200,end_tick:19800,case_id:'current'});
  resolveOld();await old;
  assert.equal(c.getState().demoRange.case_id,'current');assert.equal(c.getState().lastSample.time_ticks,7200);
  c.play();for(let i=0;i<5;i++){await c.advance(1000);await flush();}
  c.pause();assert.equal(resets.at(-1),'pause');const paused=c.getState().lastSample.time_ticks;
  await c.advance(1000);assert.equal(c.getState().lastSample.time_ticks,paused);
  c.play();for(let i=0;i<30;i++){await c.advance(1000);await flush();}
  assert.deepEqual(windows.map(w=>[w.start_tick,w.end_tick]),[[10800,14400],[14400,18000]]);
  assert.equal(c.getState().replayState.status,'finished');
  const count=windows.length;
  await c.seek(0);assert.equal(c.getState().lastSample.time_ticks,7200);
  await c.seek(650000);assert.equal(c.getState().lastSample.time_ticks,19799);
  assert.equal(windows.length,count);assert.equal(resets.at(-1),'source_or_seek');
  await c.play();assert.equal(c.getState().replayState.currentTimeMs,20000);assert.equal(c.getState().replayState.status,'playing');
  assert.equal(c.getState().demoRange.case_id,'current');assert.equal(windows.length,count);
  await c.load(record('202'),0);assert.equal(c.getState().demoRange,null);
  assert.deepEqual(c.getState().playbackRange,{start_tick:0,end_tick:650000});
  c.cancel();
});

test('E2 invalid crop cannot extend authorization or alter an already loaded source',async()=>{
  const r=record('201',{scope:{start_tick:7200,end_tick:18000,channels:[0],amplitudes:true}}),calls=[];
  const c=createLibraryReplay({readPage:async q=>{calls.push(q);return page(q,r);}});
  await c.load(r,0,{start_tick:10800,end_tick:14400,case_id:'kept'});
  const before=c.getState(),requestCount=calls.length;
  for(const range of [{start_tick:0,end_tick:14400},{start_tick:10800,end_tick:18001},
    {start_tick:10800,end_tick:10800},{start_tick:10800.5,end_tick:14400},{start_tick:NaN,end_tick:14400}]){
    assert.equal((await c.load(r,0,range)).status,'error');
    assert.equal(c.getState().demoRange.case_id,'kept');assert.equal(c.getState().lastSample,before.lastSample);
  }
  assert.equal(calls.length,requestCount);
  assert.equal((await c.load(r,1,{start_tick:10800,end_tick:14400})).status,'error');
  assert.equal((await c.seek(NaN)).status,'error');assert.equal(calls.length,requestCount);
  await c.load(r,0);assert.equal(c.getState().demoRange,null);assert.equal(c.getState().replayState.startTimeMs,20000);
  c.cancel();
});

test('E2 real library hook keeps crop-relative controls on the original record clock',async()=>{
  // Only React scheduling, HTTP and the timer are fabricated. Exercise the
  // production hook/controller together, without a browser or real signals.
  const key='__e2LibraryHook',moduleUrl=text=>`data:text/javascript;base64,${Buffer.from(text).toString('base64')}`;
  const reactUrl=moduleUrl(['useEffect','useRef','useState'].map(name=>`export const ${name}=(...args)=>globalThis.${key}.${name}(...args);`).join('\n'));
  const hookUrl=new URL('../hooks/useMitbihLibrary.js',import.meta.url);
  const source=(await readFile(hookUrl,'utf8')).replace(/from\s+(["'])([^"']+)\1/g,(_match,_quote,specifier)=>
    `from ${JSON.stringify(specifier==='react'?reactUrl:new URL(specifier,hookUrl).href)}`);
  const {useMitbihLibrary}=await import(moduleUrl(source));
  function LibraryFixture(){return useMitbihLibrary({enabled:true});}
  const saved=new Map(),timers=new Map(),calls=[],slots=[];
  let cursor=0,dirty=false,effects=[],time=0,serial=0,value;
  const set=(name,next)=>{saved.set(name,Object.getOwnPropertyDescriptor(globalThis,name));Object.defineProperty(globalThis,name,{value:next,configurable:true,writable:true});};
  const same=(a,b)=>a?.length===b?.length&&a.every((item,i)=>Object.is(item,b[i]));
  const scheduler={
    useRef(initial){const i=cursor++;return slots[i]||=( {current:initial} );},
    useState(initial){const i=cursor++;if(!slots[i])slots[i]={value:typeof initial==='function'?initial():initial};
      return [slots[i].value,next=>{const result=typeof next==='function'?next(slots[i].value):next;if(result!==slots[i].value){slots[i].value=result;dirty=true;}}];},
    useEffect(effect,deps){const i=cursor++;if(!slots[i]||!same(slots[i].deps,deps)){const previous=slots[i],slot={deps};slots[i]=slot;effects.push(()=>{previous?.cleanup?.();slot.cleanup=effect();});}}
  };
  const render=()=>{let iterations=0;do{assert.ok(++iterations<20);cursor=0;dirty=false;effects=[];value=LibraryFixture();effects.forEach(effect=>effect());}while(dirty);return value;};
  set(key,scheduler);set('performance',{now:()=>time});
  set('setInterval',callback=>{const id=++serial;timers.set(id,callback);return id;});set('clearInterval',id=>timers.delete(id));
  set('fetch',async(url,options)=>{
    if(String(url).endsWith('/api/replay/library/page')){const q=JSON.parse(options.body);calls.push(q);return new Response(JSON.stringify(page(q)),{headers:{'content-type':'application/json'}});}
    assert.ok(String(url).endsWith('/api/inference/demo/capabilities'));
    return new Response(JSON.stringify({available:false,reason:'fixture'}),{headers:{'content-type':'application/json'}});
  });
  try{
    render();await value.load(record(),0,{start_tick:7200,end_tick:19800,case_id:'hook'});render();
    assert.equal(value.demoRange.case_id,'hook');assert.equal(value.replayState.currentTimeMs,20000);assert.equal(value.replayState.status,'paused');
    await value.seekToPercent(50);render();assert.equal(value.replayState.currentTimeMs,37500);
    await value.skipByMs(-100000);render();assert.equal(value.replayState.currentTimeMs,20000);
    await value.skipByMs(100000);render();assert.equal(value.replayState.currentTimeMs,55000);assert.equal(value.replayState.endReason,'demo_range');
    await value.restart();render();assert.equal(value.replayState.currentTimeMs,20000);assert.equal(value.replayState.status,'paused');
    assert.equal(value.demoRange.case_id,'hook');value.play();render();time+=1000;timers.forEach(callback=>callback());await flush();render();
    assert.equal(value.replayState.currentTimeMs,21000);
    assert.ok(calls.every(q=>q.start_tick>=7200&&q.start_tick+q.count<=19800));
  }finally{slots.forEach(slot=>slot.cleanup?.());for(const [name,descriptor] of saved){if(descriptor)Object.defineProperty(globalThis,name,descriptor);else delete globalThis[name];}}
});

function readerRetryClock() {
  const originalSet=globalThis.setTimeout,originalClear=globalThis.clearTimeout,timers=new Map();
  let serial=0;
  globalThis.setTimeout=(callback,delay)=>{const id=++serial;timers.set(id,{callback,delay});return id;};
  globalThis.clearTimeout=id=>timers.delete(id);
  return {timers,
    advance(){assert.equal(timers.size,1);const [id,timer]=timers.entries().next().value;timers.delete(id);timer.callback();return timer.delay;},
    restore(){globalThis.setTimeout=originalSet;globalThis.clearTimeout=originalClear;}
  };
}

for(const code of ['replay_busy','LIBRARY_BUSY']) test(`E2 transient ${code} read retries retain loading and the exact crop request`,async()=>{
  const clock=readerRetryClock(),calls=[];let c;
  try {
    c=createLibraryReplay({readPage:async(q,options)=>{calls.push({q,signal:options.signal});if(calls.length<=2)throw new ApiRequestError(code,'busy',429);return page(q);}});
    const loading=c.load(record(),0,{start_tick:7200,end_tick:18000});await flush();
    assert.equal(c.getState().replayState.status,'loading');assert.equal(calls.length,1);assert.equal(c.getState().sampleCount,0);
    assert.equal(clock.advance(),100);await flush();assert.equal(calls.length,2);assert.equal(c.getState().replayState.status,'loading');
    assert.equal(clock.advance(),200);await loading;
    assert.equal(c.getState().replayState.status,'paused');assert.equal(c.getState().lastSample.time_ticks,7200);
    assert.equal(calls.length,3);assert.equal(c.getState().diagnostics.requests,3);assert.equal(clock.timers.size,0);
    assert.deepEqual(calls[0].q,calls[1].q);assert.deepEqual(calls[0].q,calls[2].q);
    assert.equal(calls[0].signal,calls[2].signal);
  }finally{c?.cancel();clock.restore();}
});

for(const action of ['cancel','pause','seek','source']) test(`E2 ${action} during reader backoff cancels the timer and prevents stale POST`,async()=>{
  const clock=readerRetryClock(),calls=[];let c;
  try {
    c=createLibraryReplay({readPage:async(q,options)=>{calls.push({q,signal:options.signal});if(calls.length===1)throw new ApiRequestError('replay_busy','busy',429);return page(q);}});
    const old=c.load(record(),0,{start_tick:7200,end_tick:18000});await flush();assert.equal(clock.timers.size,1);
    if(action==='cancel')c.cancel();if(action==='pause')c.pause();
    if(action==='seek')await c.seek(14400);
    if(action==='source')await c.load(record('202'),0,{start_tick:3600,end_tick:18000});
    await old;await flush();
    assert.equal(clock.timers.size,0);assert.equal(calls[0].signal.aborted,true);
    assert.equal(calls.length,action==='seek'||action==='source'?2:1);
    if(action==='seek')assert.equal(c.getState().lastSample.time_ticks,14400);
    if(action==='source'){assert.equal(c.getState().record.record_id,'202');assert.equal(c.getState().lastSample.time_ticks,3600);}
    if(action==='cancel')assert.equal(c.getState().replayState.status,'idle');
    if(action==='pause')assert.equal(c.getState().replayState.status,'paused');
  }finally{c?.cancel();clock.restore();}
});

test('E2 persistent reader busy stops after four delays with an actionable error and no further reads',async()=>{
  const clock=readerRetryClock();let calls=0,c;
  try {
    c=createLibraryReplay({readPage:async()=>{calls++;throw new ApiRequestError('replay_busy','busy',429);}});
    const loading=c.load(record(),0,{start_tick:7200,end_tick:18000});await flush();
    for(const delay of [100,200,400,800]){assert.equal(clock.advance(),delay);await flush();}
    await loading;
    assert.equal(calls,5);assert.equal(clock.timers.size,0);
    assert.equal(c.getState().replayState.status,'error');assert.match(c.getState().replayState.error,/sigue ocupado.*vuelve a cargar/);
    assert.equal(c.getState().sampleCount,0);c.play();await c.advance(1000);assert.equal(calls,5);
  }finally{c?.cancel();clock.restore();}
});

test('E2 a permission that expires during reader backoff is rechecked before another POST',async()=>{
  const clock=readerRetryClock();let now=0,calls=0,c;
  try {
    c=createLibraryReplay({now:()=>now,readPage:async()=>{calls++;throw new ApiRequestError('replay_busy','busy',429);}});
    const loading=c.load(record(),0,{start_tick:7200,end_tick:18000});await flush();
    now=Date.parse('2100-01-01');clock.advance();await loading;
    assert.equal(calls,1);assert.equal(clock.timers.size,0);assert.equal(c.getState().record,null);
    assert.equal(c.getState().replayState.status,'error');assert.match(c.getState().replayState.error,/Permiso caducado/);
  }finally{c?.cancel();clock.restore();}
});

test('E2 never retries permission, integrity, network, unrelated HTTP429 or non429 busy errors',async()=>{
  const clock=readerRetryClock();
  try {
    for(const failure of [new ApiRequestError('scope_denied','denied',403),new ApiRequestError('source_changed','integrity',409),
      new ApiRequestError('backend_unavailable','network'),new ApiRequestError('rate_limit','other',429),
      new ApiRequestError('replay_busy','wrong status',500),new Error('busy')]){
      let calls=0;const c=createLibraryReplay({readPage:async()=>{calls++;throw failure;}});
      await c.load(record(),0,{start_tick:7200,end_tick:18000});
      assert.equal(calls,1);assert.equal(clock.timers.size,0);assert.equal(c.getState().replayState.status,'error');c.cancel();
    }
  }finally{clock.restore();}
});
