import test from 'node:test';
import assert from 'node:assert/strict';
import { createExpertCriterion, expertScope, expertSourceKey, expertRequestWindow, validateExpertResponse } from './expertCriterion.js';
import { ownLibraryWindow } from './ownModelWindow.js';
import { V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';

// All values and model outputs below are ARTIFICIAL. No weights or models load.
const source = () => ({ source_type: 'annotated_reference', source_ref: 'mitbih_original/1.0.0/203', record_id: '203',
  signal_epoch_id: 'epoch-artificial', execution_id: 'expert-library-2', clock_id: 'clock-artificial',
  channel_ref: 'MLII', channel: { channel_id: 'MLII', name: 'MLII', lead: 'MLII', unit: 'mV', index: 0 },
  ticks_per_second: 360, grid_origin_tick: 0, start_tick: 0, end_tick: 36000, temporal_policy_ref: V3_DEFAULT_TEMPORAL_REF });
const policy = { id: 'artificial-policy', sha256: 'a'.repeat(64), context_seconds: 10, stride_seconds: 10,
  members: [{ id: 'fixture-one', weight: .75 }, { id: 'fixture-two', weight: .25 }] };
function windowAt(start = 0) {
  const scope = source();
  return { ...ownLibraryWindow({ start_tick: start, end_tick: start + 3600, record_id: scope.record_id, generation: 2,
    eligible: true, X: Array.from({ length: 3600 }, (_, i) => i % 7), temporal_policy_ref: V3_DEFAULT_TEMPORAL_REF }, {
    identity: { source_type: scope.source_type, source_id: scope.source_ref, record_id: scope.record_id },
    signal_epoch_id: scope.signal_epoch_id, channel: scope.channel, split: 'validation',
    raw_ref: 'ARTIFICIAL', provenance: {}, timebase: { clock_id: scope.clock_id, ticks_per_second: 360, grid_origin_tick: 0 }
  }, [{ start_tick: start, end_tick: start + 3600, label: '(AFIB' }]), execution_id: scope.execution_id };
}
const flush = async () => { for (let i = 0; i < 30; i++) await Promise.resolve(); };
const deferred = () => { let resolve, reject; const promise = new Promise((a,b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; };
function response(request, session) {
  const binding = Object.fromEntries(['window_id','execution_id','source_ref','signal_epoch_id','clock_id','channel_ref','start_tick','end_tick','window_policy_ref','temporal_policy_ref'].map(k => [k, request.window[k]]));
  return { request_id: request.request_id, generation: request.generation, session_id: session.session_id, binding,
    result: { result_id: request.request_id, session_id: session.session_id, policy_id: policy.id, policy_sha256: policy.sha256,
      binding, interval: { start_tick: binding.start_tick, end_tick: binding.end_tick, ticks_per_second: 360 }, status: 'available', decision: 'N',
      experts: policy.members.map(x => ({ ...x, label: x.id, vote: 'N', native_score: .2, contribution_N: x.weight, contribution_AFIB: 0, status: 'available' })),
      vote_mass: { N: 1, AFIB: 0 }, agreement: { N: 2, AFIB: 0, unavailable: 0 }, disagreement: false,
      execution: { kind: 'real', receipt_ref: 'ARTIFICIAL-HTTP-RECEIPT', checkpoint_forwards: 0 } } };
}
function fixture(overrides = {}) {
  let session, count = 0; const calls = [];
  const client = createExpertCriterion({ requestId: () => `artificial-${++count}`, call: async (route, options) => {
    const body = options?.body ? JSON.parse(options.body) : null; const item = { route, options, body }; calls.push(item);
    if (overrides.call) { const override = overrides.call(item, session); if (override !== undefined) return override; }
    if (route === '/prepare') return { state: 'READY', policy };
    if (route === '/sessions') { session = { session_id: `session-${count}`, status: 'ACTIVE', scope: body.scope }; return { state: 'ACTIVE', session, policy }; }
    if (route.endsWith('/windows')) return response(body, session);
    return { session: { session_id: route.split('/')[2], status: options.method === 'DELETE' ? 'STOPPED' : 'COMPLETED' } };
  } });
  return { client, calls, session: () => session };
}

test('E5-C never contacts model service for Directo/ADC/unknown source', async () => {
  for (const candidate of [null, { ...source(), source_type: 'live' }, { ...source(), channel: { ...source().channel, unit: 'ADC_count' } }, { ...source(), channel: { ...source().channel, name: 'V1' } }]) {
    const { client, calls } = fixture(); assert.equal(await client.start(candidate, 0), false);
    assert.equal(client.getState().state, 'INCOMPATIBLE'); assert.equal(calls.length, 0);
  }
});
test('E5-C scope follows original grid and crop, not visual width or a virtual prefix', () => {
  assert.deepEqual(expertScope({ ...source(), start_tick: 162000, end_tick: 198000 }, 162001).start_tick, 165600);
  assert.throws(() => expertScope({ ...source(), end_tick: 3700 }, 3599.1), /No queda/);
  assert.equal(expertSourceKey(source()), expertSourceKey({ ...source(), start_tick: 100 }));
  assert.notEqual(expertSourceKey(source()), expertSourceKey({ ...source(), clock_id: 'other' }));
});
test('E5-C first click prepares then starts, does not predict until a complete window arrives', async () => {
  const { client, calls } = fixture(); assert.equal(await client.start(source(), 0), true);
  assert.deepEqual(calls.map(x => x.route), ['/prepare', '/sessions']); assert.equal(client.getState().state, 'ACTIVE');
  assert.equal(Object.hasOwn(calls[0].body.scope, 'temporal_policy_ref'), false);
  assert.equal(await client.start(source(), 0), false); assert.equal(calls.length, 2);
  client.submit(windowAt()); await flush(); assert.equal(client.getState().rows.length, 1);
  assert.equal(client.getState().rows[0].result.decision, 'N');
});
test('E5-C labels never enter HTTP; local reference remains independent from prediction', async () => {
  const { client, calls } = fixture(); await client.start(source(), 0);
  const window = { ...windowAt(), expected: 'AFIB', reference: { label: 'AFIB' } };
  assert.ok(!('annotations' in expertRequestWindow(window)));
  client.submit(window); await flush();
  const request = calls.find(x => x.route.endsWith('/windows')).body;
  for (const key of ['annotations', 'expected', 'reference']) assert.equal(Object.hasOwn(request.window,key),false);
  assert.equal(client.getState().rows[0].reference.intervals[0].label, '(AFIB');
  assert.equal(client.getState().rows[0].result.decision, 'N');
});
test('E5-C rejects mismatched source/clock/session execution/policy/interval before HTTP', async () => {
  const { client, calls } = fixture(); await client.start(source(), 0);
  for (const changed of [{source_ref:'other'}, {signal_epoch_id:'other'}, {clock_id:'other'}, {channel_ref:'V1'}, {execution_id:'old'},
    {temporal_policy_ref:'other'}, {start_tick:1}, {end_tick:3601}, {start_tick:36000,end_tick:39600}]) {
    assert.equal(client.submit({ ...windowAt(), ...changed }), false);
  }
  assert.equal(calls.length, 2);
});
test('E5-C duplicate support runs once and malformed window is unavailable, never N', async () => {
  const { client, calls } = fixture(); await client.start(source(), 0);
  client.submit(windowAt()); client.submit(windowAt()); await flush();
  client.submit({ ...windowAt(3600), X: null, availability: 'not_ready' }); await flush();
  assert.equal(calls.filter(x=>x.route.endsWith('/windows')).length,1);
  assert.equal(client.getState().rows[1].status,'unavailable');assert.equal(client.getState().rows[1].result,undefined);
});
test('E5-C bounded queue records omitted supports without creating fake decisions', async () => {
  const hold = deferred(); const {client,calls}=fixture({call: item=>item.route.endsWith('/windows') ? hold.promise : undefined});
  await client.start(source(),0); client.submit(windowAt());client.submit(windowAt(3600));client.submit(windowAt(7200));
  assert.equal(client.getState().queued,1);assert.equal(client.getState().rows.length,1);assert.match(client.getState().rows[0].error,/límite de cola/);
  assert.equal(calls.filter(x=>x.route.endsWith('/windows')).length,1);await client.stop();hold.resolve({});await flush();assert.equal(client.getState().rows.length,1);
});
test('E5-C EOF drains both complete supports before closing; no padded tail', async () => {
  const holds=[]; const {client,calls,session}=fixture({call:item=>{if(item.route.endsWith('/windows')){const d=deferred();holds.push({d,item});return d.promise;}}});
  await client.start(source(),0);client.submit(windowAt());client.submit(windowAt(3600));client.finish();
  assert.equal(client.getState().state,'DRAINING');assert.equal(calls.some(x=>x.route.endsWith('/eof')),false);
  holds[0].d.resolve(response(holds[0].item.body,session()));await flush();
  assert.equal(calls.some(x=>x.route.endsWith('/eof')),false);
  holds[1].d.resolve(response(holds[1].item.body,session()));await flush();
  assert.equal(client.getState().state,'FINISHED');assert.equal(client.getState().rows.length,2);
  assert.equal(calls.filter(x=>x.route.endsWith('/eof')).length,1);
});
for (const reason of ['stop','source_changed','seek']) test(`E5-C ${reason} cancels pending and discards late result while preserving history`, async () => {
  const hold=deferred();let held=false;const{client,calls,session}=fixture({call:item=>item.route.endsWith('/windows')&&held?hold.promise:undefined});
  await client.start(source(),0);client.submit(windowAt());await flush();held=true;client.submit(windowAt(3600));
  const request=calls.at(-1);await client.stop(reason);assert.equal(request.options.signal.aborted,true);
  hold.resolve(response(request.body,session()));await flush();assert.equal(client.getState().rows.length,1);assert.equal(client.getState().state,'STOPPED');
});
test('E5-C cancelled preparation never creates session or submits a model window', async () => {
  const hold=deferred();const{client,calls}=fixture({call:item=>item.route==='/prepare'?hold.promise:undefined});
  const start=client.start(source(),0);await flush();await client.stop();hold.resolve({policy});await start;
  assert.equal(calls.length,1);assert.equal(client.getState().state,'STOPPED');
});
test('E5-C late session creation is explicitly stopped after cancellation', async () => {
  const hold=deferred();const{client,calls}=fixture({call:item=>item.route==='/sessions'?hold.promise:undefined});
  const start=client.start(source(),0);await flush();await client.stop();
  hold.resolve({state:'ACTIVE',session:{session_id:'late-session',scope:source()},policy});await start;
  assert.ok(calls.some(x=>x.route==='/sessions/late-session'&&x.options.method==='DELETE'));assert.equal(client.getState().session,null);
});
test('E5-C unavailable models and network timeout surface errors without replacement predictions', async () => {
  for(const route of ['/prepare','/sessions','/windows']){
    const{client}=fixture({call:item=>item.route.endsWith(route)?Promise.reject(Error('artificial unavailable')):undefined});
    await client.start(source(),0);client.submit(windowAt());await flush();
    assert.equal(client.getState().state,'ERROR');assert.ok(client.getState().rows.every(x=>!x.result));
  }
});
test('E5-C failed STOP cannot silently admit another session', async()=>{
  let fails=true;const{client,calls}=fixture({call:item=>item.options.method==='DELETE'&&fails?Promise.reject(Error('offline')):undefined});
  await client.start(source(),0);assert.equal(await client.stop(),false);assert.equal(client.getState().state,'STOP_UNCONFIRMED');
  const count=calls.length;assert.equal(await client.start(source(),0),false);assert.equal(calls.length,count);
  fails=false;assert.equal(await client.stop(),true);assert.equal(client.getState().state,'STOPPED');
});
test('E5-C response identity, real receipt, policy and expert weights are mandatory',()=>{
  const session={session_id:'session',scope:source()},request={request_id:'request',generation:4,window:windowAt()};
  const good=response(request,session);assert.equal(validateExpertResponse(good,request,session,policy),true);
  for(const mutate of [x=>x.session_id='other',x=>x.generation++,x=>x.binding={...x.binding,clock_id:'other'},x=>x.result.policy_sha256='b'.repeat(64),
    x=>x.result.execution.kind='archived',x=>x.result.execution.receipt_ref=null,x=>x.result.experts[0].weight=.5,x=>x.result.interval.end_tick++,x=>x.result.decision='A']){
    const broken=structuredClone(good);mutate(broken);assert.equal(validateExpertResponse(broken,request,session,policy),false);
  }
});
test('E5-C StrictMode effect remount remains usable without implicit preparation',async()=>{
  const{client,calls}=fixture();client.dispose();client.mount();assert.equal(calls.length,0);
  assert.equal(await client.start(source(),0),true);assert.equal(calls.length,2);
});
test('E5-C session rejects a changed fixed policy and confirms cancellation',async()=>{
 const{client,calls}=fixture({call:item=>item.route==='/sessions'?{state:'ACTIVE',session:{session_id:'wrong-policy',scope:item.body.scope},policy:{...policy,sha256:'b'.repeat(64)}}:undefined});
 assert.equal(await client.start(source(),0),false);assert.equal(client.getState().state,'ERROR');assert.equal(client.getState().session,null);
 assert.ok(calls.some(x=>x.options.method==='DELETE'));
});
test('E5-C EOF and STOP require the original session and acknowledged terminal state',async()=>{
 for(const action of ['eof','stop']){
  const{client}=fixture({call:item=>item.route.endsWith('/eof')||item.options.method==='DELETE'?{session:{session_id:'wrong-session',status:'COMPLETED'}}:undefined});
  await client.start(source(),0);if(action==='eof'){client.finish();await flush();assert.equal(client.getState().state,'STOP_UNCONFIRMED');}
  else{assert.equal(await client.stop(),false);assert.equal(client.getState().state,'STOP_UNCONFIRMED');}
 }
});
test('E5-C EOF during deferred preparation or session creation finishes without waiting for nonexistent future samples',async()=>{
 for(const route of ['/prepare','/sessions']){
  const hold=deferred();let pendingScope;
  const{client,calls}=fixture({call:item=>{if(item.route===route){pendingScope=item.body.scope;return hold.promise;}}});
  const started=client.start(source(),0);await flush();client.finish();
  hold.resolve(route==='/prepare'?{policy}:{state:'ACTIVE',session:{session_id:'eof-during-start',scope:pendingScope},policy});
  await started;await flush();assert.equal(client.getState().state,'FINISHED');assert.equal(client.getState().session,null);
  assert.equal(calls.filter(x=>x.route.endsWith('/windows')).length,0);assert.equal(calls.filter(x=>x.route.endsWith('/eof')).length,1);
  assert.match(client.getState().message,/No hubo segmentos aceptados/);
 }
});
