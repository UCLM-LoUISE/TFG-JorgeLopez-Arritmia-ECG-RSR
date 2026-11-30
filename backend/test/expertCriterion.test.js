const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { EventEmitter } = require('node:events');
const { PassThrough, Writable } = require('node:stream');
const { normalizeScope, projectWindow, validateOutput, fail } = require('../src/research/expertCriterionContract');
const { createExpertCriterionService, createJournal } = require('../src/research/expertCriterionService');
const { createExpertCriterionExecutor, readPolicy } = require('../src/research/expertCriterionExecutor');
const F = require('./fixtures/expertCriterionFixture');
const sessionId = '1'.repeat(32), admitted = () => normalizeScope(F.scope(), F.access());
const request = (start = 0, id = `request-${start}`) => ({ request_id: id, generation: 1, window: F.windowAt(start) });
function service(options = {}) {
  const executor = options.executor || F.fakeExecutor(), journal = options.journal || F.journal();
  return { executor, journal, api: createExpertCriterionService({ repoRoot: '/tmp', accessReader: F.access, executor, journal, ...options }) };
}
function deferred() { let resolve; return { promise: new Promise(r => { resolve = r; }), resolve: x => resolve(x) }; }
const code = expected => e => e.code === expected;
test('native 10/10 admission preserves raw support and strips all nested label sidecars', () => {
  const w = F.windowAt(); w.identity.target = 'N'; w.channel.reference = 'AFIB'; w.samples.annotations = ['N']; w.provenance = { label: 'N' };
  const p = projectWindow(w, admitted());
  assert.deepEqual(p.X, w.X); assert.equal(p.end_tick - p.start_tick, 3600);
  assert.equal(p.annotations, undefined); assert.equal(p.provenance, undefined); assert.equal(p.identity.target, undefined); assert.equal(p.channel.reference, undefined); assert.equal(p.samples.annotations, undefined);
});
for (const [name, change] of [
  ['ADC source', s => { s.source_type = 'capture_replay'; }], ['direct source', s => { s.source_type = 'live'; }], ['wrong unit', s => { s.channel.unit = 'ADC_count'; }],
  ['wrong lead', s => { s.channel.lead = 'V5'; }], ['wrong sampling rate', s => { s.ticks_per_second = 1000; }], ['test record', s => { s.record_id = '101'; }],
  ['hidden weights', s => { s.weights = [1]; }], ['negative bound', s => { s.start_tick = -1; }], ['incomplete scope', s => { s.end_tick = 3599; }],
  ['past support', s => { s.end_tick = 14401; }], ['wrong epoch', s => { s.signal_epoch_id = 'another'; }], ['unknown channel index', s => { s.channel.index = 1; }],
]) test(`scope rejects ${name} before any weight loading`, async () => {
  const s = F.scope(); change(s); const x = service(); await assert.rejects(x.api.prepare(s)); assert.equal(x.executor.loads.length, 0); assert.equal(x.executor.calls.length, 0);
});
for (const [name, change] of [
  ['wrong execution', w => { w.execution_id = 'old'; }], ['wrong record', w => { w.identity.record_id = '101'; }], ['wrong group', w => { w.identity.group_id = 'wrong'; }],
  ['wrong split', w => { w.split = 'test'; }], ['unknown window identity', w => { w.window_id = 'another'; }], ['5-second input', w => { w.end_tick = 1800; }],
  ['wrong cadence', w => { w.window_policy.stride_ticks = 1800; }], ['future time', w => { w.decision_time++; }], ['window hash changed', w => { w.window_policy.sha256 = 'f'.repeat(64); }],
  ['gap event', w => { w.continuity_events = [{}]; }], ['not ready', w => { w.availability = 'not_ready'; }], ['NaN', w => { w.X[0] = NaN; }],
  ['support amplitude mismatch', w => { w.samples.values[0]++; }], ['repeated tick', w => { w.samples.time_ticks[1] = 0; }], ['wrong source index', w => { w.samples.source_indices[1]++; }],
  ['already prepared', w => { w.preparation_ref = 'normalized'; }], ['partial support', w => { w.X.pop(); }], ['preparation count', w => { w.prepared_sample_count = 1800; }],
]) test(`window rejects ${name} without submitting to models`, () => { const w = F.windowAt(); change(w); assert.throws(() => projectWindow(w, admitted())); });
test('weighted majority is independently checked and can disagree with count majority', () => {
  const p = F.policy([0.6,0.15,0.15,0.1]), w = F.windowAt(), o = F.output(w, sessionId, p, ['AFIB','N','N','N']);
  validateOutput(o, p, w, sessionId); assert.equal(o.result.predicted_class, 'AFIB'); assert.equal(o.opinions.N, 3); assert.equal(o.disagreement, true);
});
test('exact vote tie stays inconclusive', () => { const p = F.policy([0.5,0.2,0.2,0.1]), w = F.windowAt(), o = F.output(w, sessionId, p, ['AFIB','N','N','N']); validateOutput(o, p, w, sessionId); assert.equal(o.result.status, 'inconclusive'); });
test('missing even zero-weight expert never becomes an affirmative prediction', () => {
  const p = F.policy([0.6,0.2,0.2,0]), w = F.windowAt(), o = F.output(w, sessionId, p, ['AFIB','AFIB','N',null]);
  validateOutput(o, p, w, sessionId); assert.equal(o.result.status, 'unavailable'); o.result.status = 'available'; o.result.predicted_class = 'AFIB'; assert.throws(() => validateOutput(o, p, w, sessionId));
});
for (const [name, change] of [
  ['session', o => { o.session_id = '2'.repeat(32); }], ['policy', o => { o.policy_sha256 = 'f'.repeat(64); }], ['binding', o => { o.binding.start_tick = 3600; }],
  ['expert identity', o => { o.experts[0].id = 'C1_42'; }], ['weight', o => { o.experts[0].weight = 1; }], ['checkpoint', o => { o.experts[0].checkpoint_sha256s = ['f'.repeat(64)]; }],
  ['preparation', o => { o.experts[1].preparation_sha256 = 'f'.repeat(64); }], ['vote inconsistent', o => { o.experts[0].vote = 'AFIB'; }], ['nonfinite score', o => { o.experts[1].native_score = Infinity; }],
  ['native logits', o => { o.experts[1].native_logits = [0, 5]; }], ['mass', o => { o.result.afib_mass = 1; }], ['consensus', o => { o.opinions.N = 2; }],
  ['receipt missing', o => { delete o.execution_receipt; }], ['invented cost', o => { o.execution_receipt.checkpoint_forwards = 7; }], ['timing', o => { o.timings.total_ms = -1; }],
]) test(`result rejects corrupted ${name}`, () => { const p = F.policy(), w = F.windowAt(), o = F.output(w, sessionId, p); change(o); assert.throws(() => validateOutput(o, p, w, sessionId)); });
test('prepare/start load once with no execution, click alone does not predict', async () => {
  const x = service(); await x.api.prepare(F.scope()); const started = await x.api.start(F.scope()); assert.equal(started.session.status, 'ACTIVE');
  assert.equal(x.executor.loads.length, 1); assert.equal(x.executor.calls.length, 0); assert.equal(started.policy.members.length, 4);
  await assert.rejects(x.api.start(F.scope()), code('expert_session_active')); x.api.close();
});
test('complete window, authenticated idempotent reuse and history retain actual receipt', async () => {
  const x = service(), { session } = await x.api.start(F.scope()); const a = await x.api.submit(session.session_id, request());
  const b = await x.api.submit(session.session_id, request(0, 'retry')); assert.equal(a.result.decision, 'N'); assert.equal(b.reused, true); assert.equal(x.executor.calls.length, 1);
  assert.deepEqual(a.binding, a.result.binding); assert.equal(x.executor.calls[0].window.annotations, undefined); assert.equal(x.api.history(session.session_id).results.length, 1);
  assert.equal(b.result.execution.receipt_ref, a.result.execution.receipt_ref); x.api.close();
});
test('idempotency rejects changed support and request-id collision', async () => {
  const x = service(), { session } = await x.api.start(F.scope()); await x.api.submit(session.session_id, request());
  const b = request(); b.window.X[0] += 1; b.window.samples.values[0] += 1;
  assert.throws(() => x.api.submit(session.session_id, b), code('expert_duplicate_support_changed'));
  assert.throws(() => x.api.submit(session.session_id, request(3600, 'request-0')), code('expert_request_identity_conflict')); x.api.close();
});
test('cached request aliases remain bound to their original support', async () => {
  const x = service(), { session } = await x.api.start(F.scope());
  await x.api.submit(session.session_id, request()); await x.api.submit(session.session_id, request(0, 'cached-alias'));
  assert.throws(() => x.api.submit(session.session_id, request(3600, 'cached-alias')), code('expert_request_identity_conflict'));
  assert.equal(x.executor.calls.length, 1); x.api.close();
});
test('pending request aliases remain bound before and after completion', async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const x = service({ executor }), { session } = await x.api.start(F.scope());
  const first = x.api.submit(session.session_id, request()), alias = x.api.submit(session.session_id, request(0, 'pending-alias'));
  assert.throws(() => x.api.submit(session.session_id, request(3600, 'pending-alias')), code('expert_request_identity_conflict'));
  wait.resolve(); await Promise.all([first, alias]);
  assert.throws(() => x.api.submit(session.session_id, request(3600, 'pending-alias')), code('expert_request_identity_conflict'));
  assert.equal(executor.calls.length, 1); x.api.close();
});
test('one running plus one queued, duplicate pending reuses; third support is backpressured', async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const x = service({ executor }), { session } = await x.api.start(F.scope());
  const a = x.api.submit(session.session_id, request()), duplicate = x.api.submit(session.session_id, request(0, 'duplicate')), b = x.api.submit(session.session_id, request(3600));
  assert.throws(() => x.api.submit(session.session_id, request(7200)), code('expert_queue_full'));
  assert.equal(executor.calls.length, 1); wait.resolve(); const [ra, rd] = await Promise.all([a, duplicate, b]); assert.equal(rd.reused, true); assert.equal(ra.result.result_id, rd.result.result_id); assert.equal(executor.calls.length, 2); x.api.close();
});
test('STOP cancels queued work, marks durable stop and refuses late active result', async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const x = service({ executor }), { session } = await x.api.start(F.scope());
  const a = x.api.submit(session.session_id, request()), b = x.api.submit(session.session_id, request(3600));
  const rejectedA = assert.rejects(a, code('expert_cancelled')), rejectedB = assert.rejects(b, code('expert_cancelled'));
  x.api.stop(session.session_id, 'seek'); wait.resolve(); await Promise.all([rejectedA, rejectedB]);
  assert.equal(executor.calls.length, 1); assert.equal(x.journal.stopped.length, 1); assert.equal(x.api.history(session.session_id).results.length, 0);
  assert.equal(x.api.history(session.session_id).session.status, 'STOPPED'); x.api.close();
});
for (const failure of ['stop', 'audit']) test(`STOP ${failure} failure always aborts, closes worker and requires durable retry`, async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const journal = F.journal(), originalStop = journal.stop, originalAppend = journal.append;
  let broken = true, closes = 0; const close = executor.close; executor.close = () => { closes++; close(); };
  journal.stop = id => { if (broken && failure === 'stop') throw new Error('artificial disk full'); originalStop(id); };
  journal.append = (id, event) => { if (broken && failure === 'audit' && event.type === 'stopped') throw new Error('artificial disk full'); originalAppend(id, event); };
  const x = service({ executor, journal }), { session } = await x.api.start(F.scope());
  const a = x.api.submit(session.session_id, request()), b = x.api.submit(session.session_id, request(3600)), eof = x.api.eof(session.session_id);
  const rejectedA = assert.rejects(a, code('expert_cancelled')), rejectedB = assert.rejects(b, code('expert_cancelled'));
  const rejectedEof = assert.rejects(eof, code('expert_stop_persistence_failed'));
  assert.throws(() => x.api.stop(session.session_id), code('expert_stop_persistence_failed'));
  assert.equal(executor.calls[0].opts.signal.aborted, true); assert.equal(closes, 1);
  assert.equal(x.api.history(session.session_id).session.status, 'STOP_FAILED');
  assert.throws(() => x.api.stop(session.session_id), code('expert_stop_persistence_failed'));
  await assert.rejects(x.api.prepare(F.scope()), code('expert_busy')); await assert.rejects(x.api.start(F.scope()), code('expert_session_active'));
  wait.resolve(); await Promise.all([rejectedA, rejectedB, rejectedEof]);
  assert.equal(executor.calls.length, 1); assert.equal(x.api.history(session.session_id).results.length, 0);
  broken = false; assert.equal(x.api.stop(session.session_id).session.status, 'STOPPED');
  assert.ok(journal.stopped.length >= 1); await x.api.start(F.scope()); x.api.close();
});
test('close still closes worker when STOP persistence fails', async () => {
  const journal = F.journal(); journal.stop = () => { throw new Error('artificial disk full'); };
  const x = service({ journal }); await x.api.start(F.scope());
  assert.throws(() => x.api.close(), code('expert_stop_persistence_failed'));
  assert.equal(x.executor.capabilities().loaded, false); assert.equal(x.api.capabilities().state, 'CLOSED');
});
test('normal EOF drains both accepted complete windows and refuses new supports', async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const x = service({ executor }), { session } = await x.api.start(F.scope());
  const a = x.api.submit(session.session_id, request()), b = x.api.submit(session.session_id, request(3600)), ended = x.api.eof(session.session_id);
  assert.throws(() => x.api.submit(session.session_id, request(7200)), code('expert_eof_closed'));
  wait.resolve(); await Promise.all([a, b]); assert.equal((await ended).session.status, 'COMPLETED'); assert.equal(executor.calls.length, 2); x.api.close();
});
for (const withPending of [false, true]) test(`EOF completion persistence failure is explicit and settles waiters (pending=${withPending})`, async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const journal = F.journal(), append = journal.append; let broken = true;
  journal.append = (id, event) => { if (broken && event.type === 'eof_completed') throw new Error('artificial disk full'); append(id, event); };
  const x = service({ executor, journal }), { session } = await x.api.start(F.scope());
  const pending = withPending ? x.api.submit(session.session_id, request()) : Promise.resolve();
  const ended = assert.rejects(x.api.eof(session.session_id), code('expert_journal_failed'));
  wait.resolve(); await Promise.all([pending, ended]);
  assert.equal(x.api.history(session.session_id).session.status, 'STOP_FAILED'); assert.equal(executor.capabilities().loaded, false);
  assert.throws(() => x.api.eof(session.session_id), code('expert_session_inactive'));
  await assert.rejects(x.api.start(F.scope()), code('expert_session_active'));
  broken = false; assert.equal(x.api.stop(session.session_id).session.status, 'STOPPED'); x.api.close();
});
test('EOF admission persistence failure cancels queued work instead of continuing silently', async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const journal = F.journal(), append = journal.append;
  journal.append = (id, event) => { if (event.type === 'eof') throw new Error('artificial disk full'); append(id, event); };
  const x = service({ executor, journal }), { session } = await x.api.start(F.scope());
  const a = x.api.submit(session.session_id, request()), b = x.api.submit(session.session_id, request(3600));
  const rejected = [assert.rejects(a, code('expert_cancelled')), assert.rejects(b, code('expert_cancelled'))];
  assert.throws(() => x.api.eof(session.session_id), code('expert_journal_failed'));
  assert.equal(executor.calls[0].opts.signal.aborted, true); wait.resolve(); await Promise.all(rejected);
  assert.equal(executor.calls.length, 1); assert.equal(x.api.history(session.session_id).session.status, 'STOPPED'); x.api.close();
});
test('failed error audit cancels its successor without double cleanup or a hidden running job', async () => {
  const wait = deferred(), executor = F.fakeExecutor({ run: async () => { await wait.promise; throw fail('expert_worker_error', 503); } });
  const journal = F.journal(), append = journal.append; let broken = true;
  journal.append = (id, event) => { if (broken && ['error','stopped'].includes(event.type)) throw new Error('artificial disk full'); append(id, event); };
  const x = service({ executor, journal }), { session } = await x.api.start(F.scope());
  const first = x.api.submit(session.session_id, request()), second = x.api.submit(session.session_id, request(3600));
  const a = assert.rejects(first, code('expert_journal_failed')), b = assert.rejects(second, code('expert_cancelled'));
  wait.resolve(); await Promise.all([a, b]);
  assert.equal(executor.calls.length, 1); assert.equal(x.api.history(session.session_id).session.pending, 0);
  assert.equal(x.api.history(session.session_id).session.status, 'STOP_FAILED');
  await assert.rejects(x.api.start(F.scope()), code('expert_session_active'));
  broken = false; x.api.stop(session.session_id); await x.api.start(F.scope()); x.api.close();
});
test('missing trailing support never runs and new source/session cannot accept old identity', async () => {
  const x = service(), { session } = await x.api.start(F.scope()); const bad = request(); bad.window.end_tick = 2000;
  assert.throws(() => x.api.submit(session.session_id, bad)); assert.equal(x.executor.calls.length, 0); x.api.stop(session.session_id, 'source_changed');
  const newer = await x.api.start(F.scope({ execution_id: 'expert-library-2' })); assert.throws(() => x.api.submit(newer.session.session_id, request()), code('expert_session_scope'));
  assert.throws(() => x.api.submit(session.session_id, request()), code('expert_session_inactive')); x.api.close();
});
test('revocation before admission or after execution prevents publication', async () => {
  let allowed = true; const wait = deferred(), executor = F.fakeExecutor({ run: async (w, o, p) => { await wait.promise; return F.output(w, o.session_id, p); } });
  const x = service({ executor, accessReader: () => ({ ...F.access(), authorized: allowed }) }), { session } = await x.api.start(F.scope());
  const run = x.api.submit(session.session_id, request()); const rejected = assert.rejects(run, code('expert_source_not_authorized'));
  allowed = false; wait.resolve(); await rejected; assert.equal(x.api.history(session.session_id).results.length, 0);
  assert.throws(() => x.api.submit(session.session_id, request(3600)), code('expert_source_not_authorized')); x.api.close();
});
test('failed attempt cannot silently rerun; no fabricated result without receipt', async () => {
  const executor = F.fakeExecutor({ run: async () => { throw fail('expert_worker_timeout', 504); } }); const x = service({ executor }), { session } = await x.api.start(F.scope());
  await assert.rejects(x.api.submit(session.session_id, request()), code('expert_worker_timeout'));
  assert.throws(() => x.api.submit(session.session_id, request()), code('expert_attempt_already_used')); assert.equal(x.api.history(session.session_id).results.length, 0); x.api.close();
});
test('partial real attempt is shown unavailable with original receipt and no renormalization', async () => {
  const executor = F.fakeExecutor({ run: async (w, o, p) => F.output(w, o.session_id, p, ['AFIB','N',null,null]) }); const x = service({ executor }), { session } = await x.api.start(F.scope());
  const r = await x.api.submit(session.session_id, request()); assert.equal(r.result.status, 'unavailable'); assert.equal(r.result.decision, null);
  assert.equal(r.result.vote_mass.AFIB, 0.34); assert.equal(r.result.vote_mass.N, 0.28); assert.equal(r.result.execution.kind, 'real'); x.api.close();
});
test('session journal is private and rejects symlink redirection', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'e5c-journal-')); try {
    const j = createJournal(dir); j.create(sessionId, { artificial: true }); j.append(sessionId, { type: 'test' }); j.stop(sessionId);
    assert.equal(fs.statSync(path.join(dir, j.stopPath(sessionId))).mode & 0o777, 0o600);
    const stop = path.join(dir, j.stopPath(sessionId)); fs.unlinkSync(stop); fs.symlinkSync('/tmp/e5c-no-write', stop); assert.throws(() => j.stop(sessionId));
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
function fakeSpawn(respond) {
  const messages = [], children = [];
  function spawn(command, args, options) {
    const child = new EventEmitter(); child.stdout = new PassThrough(); child.stderr = new PassThrough(); child.killed = false; child.options = options;
    child.stdin = new Writable({ write(chunk, encoding, callback) { const request = JSON.parse(chunk); messages.push(request);
      queueMicrotask(() => { const value = respond(request, child); if (value !== undefined) child.stdout.write(JSON.stringify(value) + '\n'); }); callback(); } });
    child.kill = () => { child.killed = true; }; children.push(child); return child;
  }
  return { spawn, messages, children };
}
const loaded = p => ({ ok: true, result: { loaded: true, forwards: 0, policy_id: p.id, policy_sha256: p.sha256, members_loaded: 6 } });
test('resident RPC loads six checkpoints once, no forward/warmup, then real-envelope transport', async () => {
  const p = F.policy(), f = fakeSpawn(r => r.op === 'load' ? loaded(p) : { ok: true, result: F.output(r.window, r.session_id, p) });
  const e = createExpertCriterionExecutor({ repoRoot: '/tmp', policyReader: () => p, spawnWorker: f.spawn });
  await Promise.all([e.load(), e.load()]); assert.equal(f.messages.length, 1); assert.equal(f.messages[0].op, 'load'); assert.equal(e.capabilities().loaded, true);
  assert.equal(f.children[0].options.env.OMP_NUM_THREADS, '2'); assert.equal(f.children[0].options.env.OPENBLAS_NUM_THREADS, '2'); assert.equal(f.children[0].options.env.MKL_NUM_THREADS, '2');
  const result = await e.execute(F.windowAt(), { session_id: sessionId, request_id: 'request', stop_path: '/tmp/STOP' }); assert.equal(result.result.predicted_class, 'N');
  assert.equal(f.messages.length, 2); e.close(); assert.equal(f.children[0].killed, true);
});
test('isolated service never spawns a trained-model worker', async () => {
  const f = fakeSpawn(() => loaded(F.policy())), e = createExpertCriterionExecutor({ repoRoot: '/tmp', isolated: true, policyReader: F.policy, spawnWorker: f.spawn });
  await assert.rejects(e.load(), code('expert_isolated_models_disabled')); assert.equal(f.children.length, 0);
});
test('load response with hidden warmup is rejected', async () => {
  const p = F.policy(), f = fakeSpawn(() => { const x = loaded(p); x.result.forwards = 1; return x; }), e = createExpertCriterionExecutor({ repoRoot: '/tmp', policyReader: () => p, spawnWorker: f.spawn });
  await assert.rejects(e.load(), code('expert_load_identity')); assert.equal(e.capabilities().loaded, false);
});
test('RPC timeout resets resident, while policy mutation blocks execute before a new forward', async () => {
  let p = F.policy(); const f = fakeSpawn(r => r.op === 'load' ? loaded(p) : undefined), e = createExpertCriterionExecutor({ repoRoot: '/tmp', policyReader: () => p, spawnWorker: f.spawn, rpcTimeoutMs: 15 });
  await e.load(); await assert.rejects(e.execute(F.windowAt(), { session_id: sessionId, request_id: 'x' }), code('expert_worker_timeout')); assert.equal(e.capabilities().loaded, false);
  await e.load(); p = { ...p, sha256: 'f'.repeat(64) };
  await assert.rejects(e.execute(F.windowAt(), { session_id: sessionId, request_id: 'y' }), code('expert_not_prepared')); assert.equal(f.messages.filter(x => x.op === 'predict').length, 1); e.close();
});
test('pinned private policy missing or altered fails closed without a model load', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'e5c-policy-')); try { assert.throws(() => readPolicy(dir)); } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
test('public policy preserves frozen weight provenance without recalculating metrics', async () => {
  const p = F.policy(); p.weight_fit = { cohort: 'P', participants: ['artificial'], independent_test: false };
  p.members[0].fit_metrics = { macro_f1: 0.71, sensitivity_AFIB: 0.61 }; p.members[0].reliability = 0.4331;
  const x = service({ executor: F.fakeExecutor({ p }) }), result = await x.api.prepare(F.scope());
  assert.deepEqual(result.policy.weight_fit, p.weight_fit); assert.deepEqual(result.policy.members[0].fit_metrics, p.members[0].fit_metrics);
  assert.equal(result.policy.members[0].reliability, p.members[0].reliability); assert.equal(x.executor.calls.length, 0); x.api.close();
});
