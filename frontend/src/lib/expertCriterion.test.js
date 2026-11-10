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
  const start=client.start(source(),0);await flush();const stopped=client.stop();hold.resolve({policy});await start;await stopped;
  assert.equal(calls.length,1);assert.equal(client.getState().state,'STOPPED');
});
test('E5-C late session creation is explicitly stopped after cancellation', async () => {
  const hold=deferred();const{client,calls}=fixture({call:item=>item.route==='/sessions'?hold.promise:undefined});
  const start=client.start(source(),0);await flush();const stopped=client.stop();
  hold.resolve({state:'ACTIVE',session:{session_id:'late-session',scope:source()},policy});await start;await stopped;
  assert.ok(calls.some(x=>x.route==='/sessions/late-session'&&x.options.method==='DELETE'));assert.equal(client.getState().session,null);
});
test('E5-C unavailable models and network timeout surface errors without replacement predictions', async () => {
  for(const route of ['/prepare','/sessions','/windows']){
    const{client}=fixture({call:item=>item.route.endsWith(route)?Promise.reject(Error('artificial unavailable')):undefined});
    await client.start(source(),0);client.submit(windowAt());await flush();
    assert.equal(client.getState().state,route === '/sessions' ? 'STOP_UNCONFIRMED' : 'ERROR');assert.ok(client.getState().rows.every(x=>!x.result));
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

test('E5-C UX cancelled preparation blocks another START until its request settles', async () => {
  const hold = deferred(); let preparing = true;
  const { client, calls } = fixture({ call: item => item.route === '/prepare' && preparing ? hold.promise : undefined });
  const first = client.start(source(), 0); await flush(); const stopping = client.stop();
  assert.equal(client.getState().state, 'STOPPING');
  assert.equal(calls[0].options.signal.aborted, true);
  assert.equal(await client.start(source(), 0), false);
  assert.equal(calls.length, 1);
  preparing = false; hold.resolve({ policy }); await first; assert.equal(await stopping, true);
  assert.equal(client.getState().state, 'STOPPED');
  assert.equal(await client.start(source(), 0), true);
});

test('E5-C UX late creation and DELETE acknowledgement serialize STOP before another START', async () => {
  const creation = deferred(), deletion = deferred(); let holdCreation = true;
  const { client, calls } = fixture({ call: item => {
    if (item.route === '/sessions' && holdCreation) return creation.promise;
    if (item.route === '/sessions/OLD' && item.options.method === 'DELETE') return deletion.promise;
  } });
  const first = client.start(source(), 0); await flush();
  const createCall = calls.find(item => item.route === '/sessions');
  const stopping = client.stop(), duplicateStop = client.stop();
  assert.equal(client.getState().state, 'STOPPING');
  assert.equal(createCall.options.signal.aborted, false, 'keep the session identity response');
  assert.equal(await client.start({ ...source(), execution_id: 'NEW-source-generation' }, 0), false);
  creation.resolve({ state: 'ACTIVE', session: { session_id: 'OLD', scope: source() }, policy });
  await first; await flush();
  assert.equal(client.getState().state, 'STOPPING');
  assert.equal(client.getState().session.session_id, 'OLD');
  assert.equal(await client.start(source(), 0), false);
  assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
  assert.equal(calls.filter(item => item.route === '/sessions').length, 1);
  deletion.resolve({ session: { session_id: 'OLD', status: 'STOPPED' } });
  assert.equal(await stopping, true); assert.equal(await duplicateStop, true);
  assert.equal(client.getState().session, null); assert.equal(client.getState().state, 'STOPPED');
  holdCreation = false;
  assert.equal(await client.start({ ...source(), execution_id: 'NEW-source-generation' }, 0), true);
  assert.equal(client.getState().session.scope.execution_id, 'NEW-source-generation');
});

test('E5-C UX failed late-session STOP retains OLD identity for retry and cannot overwrite NEW', async () => {
  const creation = deferred(); let holdCreation = true, failDelete = true;
  const { client, calls } = fixture({ call: item => {
    if (item.route === '/sessions' && holdCreation) return creation.promise;
    if (item.route === '/sessions/OLD' && item.options.method === 'DELETE' && failDelete) return Promise.reject(Error('artificial STOP failure'));
  } });
  const first = client.start(source(), 0); await flush(); const stopping = client.stop();
  assert.equal(await client.start(source(), 0), false);
  creation.resolve({ state: 'ACTIVE', session: { session_id: 'OLD', scope: source() }, policy });
  await first; assert.equal(await stopping, false);
  assert.equal(client.getState().state, 'STOP_UNCONFIRMED');
  assert.equal(client.getState().session.session_id, 'OLD');
  assert.equal(await client.start({ ...source(), execution_id: 'NEW' }, 0), false);
  assert.equal(calls.filter(item => item.route === '/sessions').length, 1);
  failDelete = false; assert.equal(await client.stop(), true);
  holdCreation = false; assert.equal(await client.start({ ...source(), execution_id: 'NEW' }, 0), true);
  assert.equal(client.getState().session.scope.execution_id, 'NEW');
  assert.deepEqual(client.getState().rows, []);
});

test('E5-C UX unknown cancelled creation identity stays fail-closed across STOP retries', async () => {
  for (const rejected of [false, true]) {
    const creation = deferred(); const { client, calls } = fixture({ call: item => item.route === '/sessions' ? creation.promise : undefined });
    const first = client.start(source(), 0); await flush(); const stopping = client.stop();
    if (rejected) creation.reject(Error('artificial response lost')); else creation.resolve({ state: 'ACTIVE', session: {}, policy });
    await first; assert.equal(await stopping, false);
    assert.equal(client.getState().state, 'STOP_UNCONFIRMED'); assert.equal(client.getState().session, null);
    for (let i = 0; i < 2; i++) {
      assert.equal(await client.stop(), false);
      assert.equal(await client.start(source(), 0), false);
      assert.equal(client.getState().state, 'STOP_UNCONFIRMED');
    }
    assert.equal(calls.filter(item => item.route === '/sessions').length, 1);
    assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 0, 'never guess a session ID');
  }
});

test('E5-C UX cancellation of a later START preserves accepted history without submitting late windows', async () => {
  const creation = deferred(); let deferCreation = false;
  const { client, calls } = fixture({ call: item => item.route === '/sessions' && deferCreation ? creation.promise : undefined });
  await client.start(source(), 0); client.submit(windowAt()); await flush(); await client.stop();
  const history = client.getState().rows;
  deferCreation = true; const nextSource = { ...source(), execution_id: 'OTHER-generation' };
  const first = client.start(nextSource, 0); await flush(); const stopping = client.stop('source_changed');
  creation.resolve({ state: 'ACTIVE', session: { session_id: 'CANCELLED', scope: nextSource }, policy });
  await first; await stopping;
  assert.equal(client.getState().state, 'STOPPED'); assert.equal(client.getState().session, null);
  assert.deepEqual(client.getState().rows, history);
  assert.equal(client.submit(windowAt(3600)), false);
  assert.equal(calls.filter(item => item.route.endsWith('/windows')).length, 1);
});

test('E5-C UX lost, timed-out or malformed START identity is fail-closed without a prior STOP', async () => {
  for (const reply of [() => Promise.reject(Error('artificial network lost')),
    () => Promise.reject(Error('artificial request timeout')), () => ({ state: 'ACTIVE', session: {}, policy })]) {
    const { client, calls } = fixture({ call: item => item.route === '/sessions' ? reply() : undefined });
    assert.equal(await client.start(source(), 0), false);
    assert.equal(client.getState().state, 'STOP_UNCONFIRMED'); assert.equal(client.getState().session, null);
    assert.equal(client.submit(windowAt()), false);
    assert.equal(await client.start({ ...source(), execution_id: 'OTHER-generation' }, 0), false);
    assert.equal(await client.stop(), false);
    assert.equal(await client.start(source(), 0), false);
    assert.equal(calls.filter(item => item.route === '/sessions').length, 1);
    assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 0);
    assert.equal(calls.filter(item => item.route.endsWith('/windows')).length, 0);
    assert.deepEqual(client.getState().rows, []);
  }
});

function afibResponse(request, session) {
  const result = response(request, session);
  result.result.decision = 'AFIB';
  result.result.experts = result.result.experts.map(expert => ({ ...expert, vote: 'AFIB', native_score: .8,
    contribution_N: 0, contribution_AFIB: expert.weight }));
  result.result.vote_mass = { N: 0, AFIB: 1 };
  result.result.agreement = { N: 0, AFIB: 2, unavailable: 0 };
  return result;
}

for (const target of ['Capturas/CSV', 'Directo']) test(`E5-C correction A/B source reset to ${target} removes AFIB before STOP acknowledgement`, async () => {
  const deletion = deferred();
  const { client, calls, session } = fixture({ call: (item, current) => {
    if (item.route.endsWith('/windows')) return afibResponse(item.body, current);
    if (item.options.method === 'DELETE') return deletion.promise;
  } });
  await client.start(source(), 0); client.submit(windowAt()); await flush();
  const originalId = session().session_id;
  assert.equal(client.getState().rows[0].result.decision, 'AFIB');
  const stopped = client.resetSource();
  assert.equal(client.getState().state, 'STOPPING');
  assert.deepEqual(client.getState().rows, []);
  assert.equal(client.getState().policy, null);
  assert.equal(client.getState().session, null, 'old service identity is internal, not current ECG metadata');
  assert.equal(client.getState().resetGeneration, 1);
  assert.equal(client.submit(windowAt(3600)), false);
  assert.equal(await client.start(source(), 0), false);
  await flush();
  assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
  assert.equal(calls.at(-1).route, `/sessions/${originalId}`);
  deletion.resolve({ session: { session_id: originalId, status: 'STOPPED' } });
  assert.equal(await stopped, true);
  assert.equal(client.getState().state, 'STOPPED');
  assert.deepEqual(client.getState().rows, []);
  assert.equal(calls.filter(item => item.route.endsWith('/windows')).length, 1);
});

test('E5-C correction C returning to MIT-BIH needs manual START and does not restore decisions', async () => {
  const { client, calls } = fixture();
  await client.start(source(), 0); client.submit(windowAt()); await flush();
  await client.resetSource();
  await client.resetSource(); // Return from an incompatible source; no implicit model loading.
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
  assert.equal(calls.filter(item => item.route === '/sessions').length, 1);
  assert.equal(client.submit(windowAt()), false);
  assert.equal(await client.start(source(), 0), true);
  assert.deepEqual(client.getState().rows, []);
  assert.equal(client.submit(windowAt()), true, 'new session owns its own support deduplication');
  await flush();
  assert.equal(client.getState().rows.length, 1);
  assert.equal(calls.filter(item => item.route === '/sessions').length, 2);
});

test('E5-C correction D old inference cannot restore rows or policy during a source STOP', async () => {
  const prediction = deferred(), deletion = deferred(); let held = false;
  const { client, calls, session } = fixture({ call: item => {
    if (item.route.endsWith('/windows') && held) return prediction.promise;
    if (item.options.method === 'DELETE') return deletion.promise;
  } });
  await client.start(source(), 0); client.submit(windowAt()); await flush();
  held = true; client.submit(windowAt(3600));
  const pending = calls.at(-1), oldSession = session();
  const stopped = client.resetSource();
  assert.equal(pending.options.signal.aborted, true);
  prediction.resolve(afibResponse(pending.body, oldSession)); await flush();
  assert.equal(client.getState().state, 'STOPPING');
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
  deletion.resolve({ session: { session_id: oldSession.session_id, status: 'STOPPED' } });
  assert.equal(await stopped, true);
  assert.deepEqual(client.getState().rows, []);
});

for (const phase of ['PREPARING', 'STARTING']) test(`E5-C correction E reset during ${phase} clears UI and serializes remote cancellation`, async () => {
  const pending = deferred(), deletion = deferred();
  const route = phase === 'PREPARING' ? '/prepare' : '/sessions';
  const { client, calls } = fixture({ call: item => {
    if (item.route === route) return pending.promise;
    if (item.options.method === 'DELETE') return deletion.promise;
  } });
  const started = client.start(source(), 0); await flush();
  assert.equal(client.getState().state, phase);
  const stopped = client.resetSource();
  assert.equal(client.getState().state, 'STOPPING');
  assert.equal(client.getState().session, null); assert.equal(client.getState().policy, null);
  assert.equal(await client.start(source(), 0), false);
  pending.resolve(phase === 'PREPARING' ? { policy } : { state: 'ACTIVE', session: { session_id: 'LATE-203', scope: source() }, policy });
  assert.equal(await started, false); await flush();
  if (phase === 'STARTING') {
    assert.equal(client.getState().state, 'STOPPING');
    assert.equal(client.getState().session, null);
    assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
    assert.equal(calls.at(-1).route, '/sessions/LATE-203');
    deletion.resolve({ session: { session_id: 'LATE-203', status: 'STOPPED' } });
  }
  assert.equal(await stopped, true);
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
  assert.equal(calls.filter(item => item.route.endsWith('/windows')).length, 0);
  if (phase === 'PREPARING') assert.equal(calls.filter(item => item.route === '/sessions').length, 0);
});

test('E5-C correction F failed source STOP keeps only the cancellation identity and never restores AFIB', async () => {
  let fail = true;
  const { client, calls, session } = fixture({ call: (item, current) => {
    if (item.route.endsWith('/windows')) return afibResponse(item.body, current);
    if (item.options.method === 'DELETE' && fail) return Promise.reject(Error('artificial STOP failure'));
  } });
  await client.start(source(), 0); client.submit(windowAt()); await flush();
  const originalId = session().session_id;
  assert.equal(await client.resetSource(), false);
  assert.equal(client.getState().state, 'STOP_UNCONFIRMED');
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
  assert.equal(client.getState().session, null);
  assert.equal(await client.start(source(), 0), false);
  fail = false; assert.equal(await client.stop(), true);
  assert.deepEqual(calls.filter(item => item.options.method === 'DELETE').map(item => item.route),
    [`/sessions/${originalId}`, `/sessions/${originalId}`]);
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
});

test('E5-C correction G rapid MIT-BIH CSV Directo MIT-BIH transitions share one pending STOP', async () => {
  const creation = deferred(), deletion = deferred();
  const { client, calls } = fixture({ call: item => {
    if (item.route === '/sessions') return creation.promise;
    if (item.options.method === 'DELETE') return deletion.promise;
  } });
  const started = client.start(source(), 0); await flush();
  const stops = [client.resetSource(), client.resetSource(), client.resetSource()];
  creation.resolve({ state: 'ACTIVE', session: { session_id: 'ONLY-OLD', scope: source() }, policy });
  assert.equal(await started, false); await flush();
  stops.push(client.resetSource());
  assert.equal(await client.start(source(), 0), false);
  assert.equal(client.getState().resetGeneration, 4);
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
  assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
  assert.equal(calls.filter(item => item.route === '/sessions').length, 1);
  deletion.resolve({ session: { session_id: 'ONLY-OLD', status: 'STOPPED' } });
  assert.deepEqual(await Promise.all(stops), [true, true, true, true]);
  assert.equal(client.getState().state, 'STOPPED');
});

test('E5-C correction explicit incompatible-source events invalidate even when expert keys both are null', async () => {
  const { client, calls } = fixture();
  assert.equal(expertSourceKey(null), null);
  await client.resetSource(); // Capturas/CSV -> Directo: neither source has an expert scope.
  const first = client.getState().resetGeneration;
  await client.resetSource(); // Directo -> Capturas/CSV.
  assert.equal(client.getState().resetGeneration, first + 1);
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
  assert.equal(calls.length, 0);
});

test('E5-C correction pause preserves same-source history while seek and restart reset it', async () => {
  for (const reason of ['seek', 'restart']) {
    const { client } = fixture();
    await client.start(source(), 0); client.submit(windowAt()); await flush();
    const accepted = client.getState().rows, knownPolicy = client.getState().policy;
    await client.stop('stop');
    assert.deepEqual(client.getState().rows, accepted);
    assert.equal(client.getState().policy, knownPolicy); assert.equal(client.getState().resetGeneration, 0);
    await client.resetSource(reason);
    assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
    assert.equal(client.getState().resetGeneration, 1);
  }
});

test('E5-C correction source reset during unknown START identity remains fail-closed with empty operational history', async () => {
  const pending = deferred();
  const { client, calls } = fixture({ call: item => item.route === '/sessions' ? pending.promise : undefined });
  const started = client.start(source(), 0); await flush();
  const stopped = client.resetSource(); pending.reject(Error('artificial lost session response'));
  assert.equal(await started, false); assert.equal(await stopped, false);
  await client.resetSource();
  assert.equal(client.getState().state, 'STOP_UNCONFIRMED');
  assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
  assert.equal(client.getState().session, null); assert.equal(await client.start(source(), 0), false);
  assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 0);
  assert.equal(calls.filter(item => item.route === '/sessions').length, 1);
});

test('E5-C correction source change shares a DELETE already pending after an invalid inference response', async () => {
  const deletion = deferred();
  const { client, calls, session } = fixture({ call: item => {
    if (item.route.endsWith('/windows')) return {};
    if (item.options.method === 'DELETE') return deletion.promise;
  } });
  await client.start(source(), 0); client.submit(windowAt()); await flush();
  assert.equal(client.getState().state, 'ERROR');
  assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
  const stopped = client.resetSource(); await flush();
  assert.equal(client.getState().state, 'STOPPING'); assert.deepEqual(client.getState().rows, []);
  assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
  deletion.resolve({ session: { session_id: session().session_id, status: 'STOPPED' } });
  assert.equal(await stopped, true); assert.equal(client.getState().state, 'STOPPED');
  assert.deepEqual(client.getState().rows, []);
});

test('E5-C correction source reset reuses invalid START cleanup acknowledgement or failure without duplicate DELETE', async () => {
  for (const failed of [false, true]) {
    const deletion = deferred(); let holdDelete = true;
    const { client, calls } = fixture({ call: item => {
      if (item.route === '/sessions') return { state: 'ACTIVE', session: { session_id: 'INVALID-START', scope: item.body.scope }, policy: { ...policy, sha256: 'b'.repeat(64) } };
      if (item.options.method === 'DELETE' && holdDelete) return deletion.promise;
    } });
    const started = client.start(source(), 0); await flush();
    assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
    const stopped = client.resetSource();
    if (failed) deletion.reject(Error('artificial DELETE lost'));
    else deletion.resolve({ session: { session_id: 'INVALID-START', status: 'STOPPED' } });
    assert.equal(await started, false); assert.equal(await stopped, !failed);
    assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
    assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
    if (failed) {
      assert.equal(client.getState().state, 'STOP_UNCONFIRMED');
      assert.equal(await client.start(source(), 0), false);
      holdDelete = false; assert.equal(await client.stop(), true);
      assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 2, 'only the explicit retry creates a second DELETE');
    }
  }
});

test('E5-C correction repeated source changes after a failed STOP never retry DELETE before the manual action', async () => {
  let failed = true;
  const { client, calls, session } = fixture({ call: (item, current) => {
    if (item.route.endsWith('/windows')) return afibResponse(item.body, current);
    if (item.options.method === 'DELETE' && failed) return Promise.reject(Error('artificial STOP failure'));
  } });
  await client.start(source(), 0); client.submit(windowAt()); await flush();
  const originalId = session().session_id;
  assert.equal(await client.resetSource(), false); // MIT-BIH -> Directo, first automatic cancellation fails.
  const originalMessage = client.getState().message;
  for (let i = 0; i < 4; i++) { // Directo -> Replay/CSV -> MIT-BIH -> Directo -> MIT-BIH.
    assert.equal(await client.resetSource(), false);
    assert.equal(client.getState().state, 'STOP_UNCONFIRMED');
    assert.equal(client.getState().message, originalMessage);
    assert.deepEqual(client.getState().rows, []); assert.equal(client.getState().policy, null);
    assert.equal(client.getState().session, null);
    assert.equal(await client.start(source(), 0), false);
  }
  assert.equal(calls.filter(item => item.options.method === 'DELETE').length, 1);
  assert.equal(client.getState().resetGeneration, 5);
  failed = false;
  assert.equal(await client.stop(), true, 'only the explicit action retries the private original identity');
  assert.deepEqual(calls.filter(item => item.options.method === 'DELETE').map(item => item.route),
    [`/sessions/${originalId}`, `/sessions/${originalId}`]);
  assert.equal(client.getState().state, 'STOPPED'); assert.deepEqual(client.getState().rows, []);
  assert.equal(await client.start(source(), 0), true);
});

test('automatic criterion preparation loads only once and never creates a session or prediction', async () => {
  const { client, calls } = fixture();
  assert.equal(await client.prepare(source(), 0), true);
  assert.equal(client.getState().state, 'READY');
  assert.equal(client.getState().session, null);
  assert.equal(await client.prepare(source(), 0), true);
  assert.equal(client.submit(windowAt()), false);
  assert.deepEqual(calls.map(x => x.route), ['/prepare']);
  assert.equal(client.getState().rows.length, 0);
});
test('automatic criterion preparation rejects ADC and absent identities before any HTTP', async () => {
  for (const value of [null, { ...source(), source_type: 'live' }, { ...source(), execution_id: null },
    { ...source(), channel: { ...source().channel, unit: 'ADC_count' } }]) {
    const { client, calls } = fixture();
    assert.equal(await client.prepare(value, 0), false); assert.equal(calls.length, 0);
    assert.equal(client.getState().state, 'INCOMPATIBLE');
  }
});
test('prepared criterion START recomputes the frontier and does not repeat preparation', async () => {
  const { client, calls } = fixture(); await client.prepare(source(), 0);
  assert.equal(await client.start(source(), 3601), true);
  assert.deepEqual(calls.map(x => x.route), ['/prepare', '/sessions']);
  assert.equal(calls[1].body.scope.start_tick, 7200);
  assert.equal(client.submit(windowAt(0)), false); assert.equal(client.submit(windowAt(3600)), false);
  assert.equal(client.submit(windowAt(7200)), true); await flush();
  assert.equal(client.getState().rows.length, 1);
});
test('pending standalone preparation excludes duplicated prepares and START', async () => {
  const hold = deferred(); const { client, calls } = fixture({ call: item => item.route === '/prepare' ? hold.promise : undefined });
  const loading = client.prepare(source(), 0); await flush();
  assert.equal(await client.prepare(source(), 0), false); assert.equal(await client.start(source(), 0), false);
  assert.equal(calls.length, 1); hold.resolve({ policy }); assert.equal(await loading, true);
});
test('manual STOP during standalone preparation cannot be undone by its late response', async () => {
  const hold = deferred(); const { client, calls } = fixture({ call: item => item.route === '/prepare' ? hold.promise : undefined });
  const loading = client.prepare(source(), 0); await flush();
  assert.equal(await client.stop(), true); assert.equal(calls[0].options.signal.aborted, true);
  hold.resolve({ policy }); assert.equal(await loading, false);
  assert.equal(client.getState().state, 'STOPPED'); assert.equal(client.getState().session, null);
  assert.deepEqual(calls.map(x => x.route), ['/prepare']);
});
test('source change rejects stale preparation without restoring its policy or readiness', async () => {
  const hold = deferred(); const { client, calls } = fixture({ call: item => item.route === '/prepare' ? hold.promise : undefined });
  const loading = client.prepare(source(), 0); await flush(); await client.resetSource('source_changed');
  hold.resolve({ policy }); assert.equal(await loading, false);
  assert.equal(client.getState().policy, null); assert.equal(client.getState().state, 'STOPPED');
  assert.equal(calls.length, 1);
});
test('failed standalone preparation requires explicit retry and never falls back to START', async () => {
  let failure = true; const { client, calls } = fixture({ call: item => item.route === '/prepare' && failure ? Promise.reject(Error('fixture preparation failed')) : undefined });
  assert.equal(await client.prepare(source(), 0), false); assert.equal(client.getState().state, 'ERROR');
  assert.equal(await client.prepare(source(), 0), false); assert.equal(calls.length, 1);
  failure = false; assert.equal(await client.prepare(source(), 0, { retry: true }), true);
  assert.equal(client.getState().state, 'READY'); assert.deepEqual(calls.map(x => x.route), ['/prepare', '/prepare']);
});
test('malformed preparation policy never becomes ready', async () => {
  const { client } = fixture({ call: item => item.route === '/prepare' ? { policy: { ...policy, stride_seconds: 5 } } : undefined });
  assert.equal(await client.prepare(source(), 0), false); assert.equal(client.getState().state, 'ERROR');
  assert.equal(client.getState().session, null);
});
test('standalone preparation cannot bypass pending or unconfirmed STOP', async () => {
  const hold = deferred(); const { client, calls } = fixture({ call: item => item.options.method === 'DELETE' ? hold.promise : undefined });
  await client.prepare(source(), 0); await client.start(source(), 0);
  const stopping = client.stop(); await flush(); const count = calls.length;
  assert.equal(await client.prepare(source(), 0), false); assert.equal(calls.length, count);
  hold.reject(Error('fixture no acknowledgement')); assert.equal(await stopping, false);
  assert.equal(await client.prepare(source(), 0, { retry: true }), false); assert.equal(calls.length, count);
});
test('EOF during standalone preparation completes without creating an empty session', async () => {
  const hold = deferred(); const { client, calls } = fixture({ call: item => item.route === '/prepare' ? hold.promise : undefined });
  const loading = client.prepare(source(), 0); await flush(); client.finish(); hold.resolve({ policy }); await loading;
  assert.equal(client.getState().state, 'FINISHED'); assert.equal(client.getState().session, null);
  assert.deepEqual(calls.map(x => x.route), ['/prepare']);
});
