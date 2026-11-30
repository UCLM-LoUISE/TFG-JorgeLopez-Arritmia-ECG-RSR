import test from 'node:test';
import assert from 'node:assert/strict';
import { createAutomaticAnalysis, automaticAnalysisPhase, originalSourceAdvancing } from './automaticAnalysis.js';

const input = (extra = {}) => ({ eligible: true, ready: true, advancing: true, sourceKey: 'MITBIH/203', runKey: '203/epoch1/run1', ...extra });
function fixture() {
  const calls = [], policy = createAutomaticAnalysis();
  const actions = Object.fromEntries(['prepare', 'start', 'stop'].map(name => [name, async () => { calls.push(name); return true; }]));
  return { policy, actions, calls, evaluate: value => policy.evaluate(input(value), actions) };
}
test('auto: una fuente no elegible bloquea la preparación hasta ser admitida', async () => {
  const f = fixture();
  const unprepared = { prepare: true, ready: false };
  await f.evaluate({ ...unprepared, eligible: false });
  assert.deepEqual(f.calls, []);
  await f.evaluate({ ...unprepared, eligible: true });
  assert.deepEqual(f.calls, ['prepare']);
});
for (const [name, change] of Object.entries({ 'modelo preparado con fuente no elegible': { eligible: false },
  'registro seleccionado en pausa': { advancing: false },
  'modelo aún no preparado': { ready: false }, 'EOF': { finished: true },
  'STOP pendiente': { blocked: true }, 'error': { error: true }, 'ya activa': { active: true } })) {
  test(`auto: ${name} no crea sesión ni clasifica`, async () => { const f = fixture(); await f.evaluate(change); assert.deepEqual(f.calls, []); });
}
test('auto: preparación separada, selección sin avanzar y un único START al reproducir', async () => {
  const f = fixture(); await f.evaluate({ prepare: true, ready: false, advancing: false });
  await f.evaluate({ prepare: true, ready: false, advancing: false });
  assert.deepEqual(f.calls, ['prepare']); await f.evaluate({ advancing: false });
  await f.evaluate({}); await f.evaluate({}); assert.deepEqual(f.calls, ['prepare', 'start']);
});
test('auto: STOP fija latch antes de esperar la red; muestras, refresco, reconexión y otra fuente no lo anulan', async () => {
  const f = fixture(); await f.evaluate({}); let release;
  const stopping = f.policy.stop({ stop: () => new Promise(resolve => { release = resolve; }) });
  assert.equal(f.policy.snapshot().manualSuspended, true);
  for (const runKey of ['203/epoch1/run1', '203/epoch1/run2', '100/epoch2/run1', 'CSV/run1', 'Directo/reconnect']) await f.evaluate({ runKey });
  assert.deepEqual(f.calls, ['start']); release(); await stopping;
  await f.evaluate({ runKey: 'Directo/reconnect' }); assert.deepEqual(f.calls, ['start']);
  f.policy.resume(); await f.evaluate({ runKey: 'Directo/reconnect' }); assert.deepEqual(f.calls, ['start', 'start']);
});
test('auto: pausa y nuevo productor permiten nueva sesión; STOP pendiente bloquea el rearme', async () => {
  const f = fixture(); await f.evaluate({}); await f.evaluate({ advancing: false });
  await f.evaluate({ blocked: true, runKey: '203/epoch1/run2' }); assert.deepEqual(f.calls, ['start']);
  await f.evaluate({ runKey: '203/epoch1/run2' }); assert.deepEqual(f.calls, ['start', 'start']);
});
test('auto: START asíncrono único pese a renders y suspensión durante la respuesta', async () => {
  const f = fixture(); let release; f.actions.start = () => { f.calls.push('start'); return new Promise(resolve => { release = resolve; }); };
  const start = f.evaluate({}); await f.evaluate({}); await f.policy.stop(f.actions); release(true); await start;
  await f.evaluate({ runKey: 'new' }); assert.deepEqual(f.calls, ['start', 'stop']); assert.equal(f.policy.snapshot().manualSuspended, true);
});
test('auto: error de preparación no produce tormenta de reintentos', async () => {
  const f = fixture(); f.actions.prepare = async () => { f.calls.push('prepare'); return false; };
  await f.evaluate({ prepare: true, ready: false }); await f.evaluate({ prepare: true, ready: false });
  await f.evaluate({}); assert.deepEqual(f.calls, ['prepare']); assert.equal(f.policy.snapshot().fault, true);
});
test('auto: prioridad de STOP no queda oculta por suspensión, EOF o fuente incompatible', () => {
  assert.equal(automaticAnalysisPhase({ stopPending: true, finished: true }, { manualSuspended: true }), 'stopping');
  assert.equal(automaticAnalysisPhase({ stopUnconfirmed: true }, { manualSuspended: true }), 'stop_unconfirmed');
  assert.equal(automaticAnalysisPhase({ eligible: false }, { manualSuspended: true }), 'stopped');
});
test('auto: Directo acepta la recepción ISO productiva y rechaza reloj ausente, antiguo o desconectado', () => {
  const value = { mode: 'live', connected: true, hasOriginalInput: true, now: 1800000000000, receivedAt: new Date(1799999999999).toISOString() };
  assert.equal(originalSourceAdvancing(value), true);
  assert.equal(originalSourceAdvancing({ ...value, receivedAt: 1799999999999 }), true);
  for (const extra of [{ connected: false }, { hasOriginalInput: false }, { receivedAt: null },
    { receivedAt: 'invalid' }, { receivedAt: new Date(1799999990000).toISOString() }]) {
    assert.equal(Boolean(originalSourceAdvancing({ ...value, ...extra })), false);
  }
  assert.equal(originalSourceAdvancing({ mode: 'replay', replayStatus: 'paused' }), false);
  assert.equal(originalSourceAdvancing({ mode: 'replay', replayStatus: 'playing' }), true);
});

test('auto: stale preparation from A cannot poison the newly selected source B', async () => {
  const f = fixture(); let release;
  f.actions.prepare = () => { f.calls.push('prepare-A'); return new Promise(resolve => { release = resolve; }); };
  const old = f.evaluate({ prepare: true, ready: false, advancing: false });
  await f.evaluate({ prepare: true, ready: false, sourceKey: 'MITBIH/100', runKey: '100/run1' });
  release(false); await old;
  assert.equal(f.policy.snapshot().fault, false);
  f.actions.prepare = async () => { f.calls.push('prepare-B'); return true; };
  await f.evaluate({ prepare: true, ready: false, sourceKey: 'MITBIH/100', runKey: '100/run1' });
  await f.evaluate({ sourceKey: 'MITBIH/100', runKey: '100/run1' });
  assert.deepEqual(f.calls, ['prepare-A', 'prepare-B', 'start']);
});
test('auto: START invalidated by seek cannot mark the new producer as failed', async () => {
  const f = fixture(); let release;
  f.actions.start = () => { f.calls.push('start-old'); return new Promise(resolve => { release = resolve; }); };
  const old = f.evaluate({});
  await f.evaluate({ runKey: '203/epoch2/seek', blocked: true });
  release(false); await old;
  assert.equal(f.policy.snapshot().fault, false);
  f.actions.start = async () => { f.calls.push('start-new'); return true; };
  await f.evaluate({ runKey: '203/epoch2/seek', blocked: true });
  assert.deepEqual(f.calls, ['start-old']);
  await f.evaluate({ runKey: '203/epoch2/seek' });
  assert.deepEqual(f.calls, ['start-old', 'start-new']);
});
test('auto: explicit stop and resume keep the old operation serialized without restoring its failure', async () => {
  const f = fixture(); let release;
  f.actions.start = () => { f.calls.push('start-old'); return new Promise(resolve => { release = resolve; }); };
  const old = f.evaluate({});
  await f.policy.stop(f.actions); f.policy.resume();
  await f.evaluate({}); assert.deepEqual(f.calls, ['start-old', 'stop']);
  release(false); await old;
  assert.equal(f.policy.snapshot().fault, false); assert.equal(f.policy.snapshot().manualSuspended, false);
  f.actions.start = async () => { f.calls.push('start-new'); return true; };
  await f.evaluate({}); assert.deepEqual(f.calls, ['start-old', 'stop', 'start-new']);
});
test('auto: rapid A to B to A source selection does not reuse a cancelled preparation attempt', async () => {
  const f = fixture(); let release;
  f.actions.prepare = () => { f.calls.push('prepare-old-A'); return new Promise(resolve => { release = resolve; }); };
  const old = f.evaluate({ prepare: true, ready: false, advancing: false });
  await f.evaluate({ prepare: true, ready: false, sourceKey: 'MITBIH/100', runKey: '100/run1' });
  await f.evaluate({ prepare: true, ready: false, advancing: false });
  release(false); await old; assert.equal(f.policy.snapshot().fault, false);
  f.actions.prepare = async () => { f.calls.push('prepare-new-A'); return true; };
  await f.evaluate({ prepare: true, ready: false, advancing: false });
  await f.evaluate({}); assert.deepEqual(f.calls, ['prepare-old-A', 'prepare-new-A', 'start']);
});
