import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { transformSync } from 'rolldown/utils';
import { resolveEventOverlay, resolveFcSupport } from './eventPresentation.js';
import { selectArrhythmiaOverlays } from './arrhythmiaOverlay.js';
import { normalizeSample } from './ecgStream.js';
import { createFcSnapshot, resolveFcValidity } from './fcVisualRetention.js';

// Independently specified event times. These fixtures test presentation and
// identity linkage, not the physiological accuracy of a detector.
function fixture(period = 800, revision = 1) {
  const peaks = Array.from({ length: 4 }, (_, index) => ({ event_id: `fixture-e${index}`,
    source_key: 'artificial-only', segment_id: 'one', revision, status: 'algorithm_accepted',
    finality: 'provisional', fiducial_kind: 'historical_positive_maximum',
    sample_index: (300 + index * period) / 5, t_event: 300 + index * period,
    time_ms: 300 + index * period, value: 700 }));
  const rrIntervals = peaks.slice(1).map((end, index) => ({ interval_id: `fixture-i${index}`,
    start_event_id: peaks[index].event_id, end_event_id: end.event_id,
    source_key: end.source_key, segment_id: end.segment_id, revision,
    start_time_ms: peaks[index].time_ms, end_time_ms: end.time_ms, interval_ms: period,
    accepted: true, state: 'accepted' }));
  return { peaks, rrIntervals, revision, quality: { sufficient: true },
    pulseBpm: 60000 / period, latestIntervalMs: period, instantaneousBpm: 60000 / period,
    fcSupport: { revision, interval_ids: rrIntervals.map(i => i.interval_id),
      event_ids: peaks.map(e => e.event_id), start_time_ms: peaks[0].time_ms,
      end_time_ms: peaks.at(-1).time_ms, mean_rr_ms: period } };
}

test('event presentation: four exact identities support three 800 ms intervals and 75 lpm', () => {
  const p = fixture(), original = structuredClone(p);
  const overlay = resolveEventOverlay(p.peaks, p.rrIntervals, p.revision);
  assert.equal(overlay.events.length, 4); assert.equal(overlay.intervals.length, 3);
  assert.ok(overlay.intervals.every(i => i.usable && i.provisional && i.interval_ms === 800));
  assert.deepEqual(resolveFcSupport(p).interval_ids, ['fixture-i0', 'fixture-i1', 'fixture-i2']);
  assert.deepEqual(p, original);
});

test('event presentation: missing, ambiguous, cross-source, cross-segment, stale and false-time links never draw', () => {
  const p = fixture();
  for (const patch of [{ start_event_id: 'missing' }, { source_key: 'another' }, { segment_id: 'another' },
    { revision: 0 }, { start_time_ms: 0 }, { end_time_ms: 1000 }, { interval_ms: 801 },
    { state: 'invalid_gap', accepted: false }]) {
    const result = resolveEventOverlay(p.peaks, [{ ...p.rrIntervals[0], ...patch }], 1);
    assert.equal(result.intervals.length, 0, JSON.stringify(patch));
  }
  assert.equal(resolveEventOverlay([...p.peaks, p.peaks[0]], [p.rrIntervals[0]], 1).intervals.length, 0);
  assert.equal(resolveEventOverlay(p.peaks, p.rrIntervals, 2).events.length, 0);
  const skipped = { ...p.rrIntervals[0], end_event_id: p.peaks[2].event_id,
    end_time_ms: p.peaks[2].time_ms, interval_ms: 1600 };
  assert.equal(resolveEventOverlay(p.peaks, [skipped], 1).intervals.length, 0);
});

test('event presentation: an out-of-scope interval remains explicit, never FC support', () => {
  const p = fixture(2300);
  p.rrIntervals = p.rrIntervals.map(i => ({ ...i, accepted: false, state: 'out_of_scope' }));
  const overlay = resolveEventOverlay(p.peaks, p.rrIntervals, 1);
  assert.equal(overlay.intervals.length, 3); assert.ok(overlay.intervals.every(i => !i.usable));
  assert.equal(resolveFcSupport(p), null);
});

test('FC support rejects altered identities, nonconsecutive intervals and mismatched arithmetic', () => {
  for (const patch of [{ mean_rr_ms: 801 }, { event_ids: ['wrong'] }, { interval_ids: ['fixture-i0', 'fixture-i0', 'fixture-i1'] },
    { start_time_ms: 301 }, { end_time_ms: 2701 }, { revision: 2 }]) {
    const p = fixture(); p.fcSupport = { ...p.fcSupport, ...patch };
    assert.equal(resolveFcSupport(p), null, JSON.stringify(patch));
  }
  const p = fixture(); p.pulseBpm = 150; assert.equal(resolveFcSupport(p), null);
});

// Minimal CPU lifecycle/canvas adapter, not browser evidence. The FC hook below
// supplies immediate or explicitly retained snapshots for markup assertions;
// cadence/StrictMode use their dedicated retention suites, not this adapter.
const KEY = '__ecgEventPresentationFixture';
const data = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
const react = data(['useRef', 'useState', 'useEffect', 'useMemo'].map(name =>
  `export const ${name}=(...args)=>globalThis.${KEY}.${name}(...args);`).join('\n'));
const retention = data(`export const useFcVisualRetention=(...args)=>globalThis.${KEY}.useFcVisualRetention(...args);`);
async function loadComponent(relative) {
  const url = new URL(relative, import.meta.url);
  let source = await readFile(url, 'utf8');
  source = source.replace(/import \{ AppDialog \} from [^;]+;/, 'const AppDialog = () => null;');
  source = source.replace(/import \{ FcReferenceDialog \} from [^;]+;/, 'const FcReferenceDialog = () => null;');
  source = source.replace(/import \{ FcSoundControl \} from [^;]+;/, 'const FcSoundControl = () => null;');
  source = transformSync(url.pathname, source, { lang: 'jsx', jsx: { runtime: 'classic', pragma: 'fixtureJsx', pragmaFrag: 'fixtureFragment' } }).code;
  source = source.replace(/from\s+(["'])([^"']+)\1/g, (_, quote, specifier) =>
    `from ${JSON.stringify(specifier === 'react' ? react : specifier === '../hooks/useFcVisualRetention.js' ? retention
      : new URL(specifier.endsWith('.js') ? specifier : `${specifier}.js`, url).href)}`);
  return import(data(`const fixtureFragment='fragment'; const fixtureJsx=(...args)=>globalThis.${KEY}.jsx(...args);\n${source}`));
}
const { EcgMonitor } = await loadComponent('../components/EcgMonitor.jsx');
const { StatusPanel } = await loadComponent('../components/StatusPanel.jsx');

function environment() {
  const descriptors = new Map(); let next = 1; const frames = new Map(), resizes = new Set();
  const listeners = new Map(); let createdObservers = 0, disconnectedObservers = 0;
  const set = (key, value) => { descriptors.set(key, Object.getOwnPropertyDescriptor(globalThis, key));
    Object.defineProperty(globalThis, key, { configurable: true, writable: true, value }); };
  set(KEY, null);
  set('window', { devicePixelRatio: 1, requestAnimationFrame(callback) { const id = next++; frames.set(id, callback); return id; },
    cancelAnimationFrame(id) { frames.delete(id); },
    addEventListener(name, listener) { if (!listeners.has(name)) listeners.set(name, new Set()); listeners.get(name).add(listener); },
    removeEventListener(name, listener) { listeners.get(name)?.delete(listener); },
    getComputedStyle: () => ({ getPropertyValue: () => '' }) });
  set('ResizeObserver', class {
    constructor(callback) { this.callback = callback; createdObservers++; }
    observe() { resizes.add(this.callback); }
    disconnect() { resizes.delete(this.callback); disconnectedObservers++; }
  });
  return { frame() { const current = [...frames.values()]; frames.clear(); current.forEach(cb => cb(0)); },
    resize() { resizes.forEach(callback => callback()); },
    resources() { return { frames: frames.size, observers: resizes.size, resizeListeners: listeners.get('resize')?.size || 0,
      createdObservers, disconnectedObservers }; },
    restore() { for (const [key, descriptor] of descriptors) { if (descriptor) Object.defineProperty(globalThis, key, descriptor); else delete globalThis[key]; } } };
}
function harness(Component, initial, canvas = null, options = {}) {
  let props = initial, cursor = 0, dirty = false, effects = []; const slots = [];
  const instance = {
    useRef(value) { const i = cursor++; return slots[i] ||= { current: value }; },
    useState(value) { const i = cursor++; if (!slots[i]) slots[i] = { value };
      return [slots[i].value, next => { const value = typeof next === 'function' ? next(slots[i].value) : next;
        if (value !== slots[i].value) { slots[i].value = value; dirty = true; } }]; },
    useEffect(effect, deps) { const i = cursor++, previous = slots[i];
      if (!previous || deps.some((dep, index) => dep !== previous.deps[index])) {
        slots[i] = { deps, cleanup: previous?.cleanup }; effects.push(() => { slots[i].cleanup?.(); slots[i].cleanup = effect(); });
      } },
    useMemo(factory, deps) { const i = cursor++, previous = slots[i];
      if (!previous || deps.some((dep, index) => dep !== previous.deps[index]))
        slots[i] = { deps, value: factory() };
      return slots[i].value; },
    useFcVisualRetention(input, _period, checkedAt) {
      const snapshot = Object.hasOwn(options, 'retainedSnapshot') ? options.retainedSnapshot : input.snapshot;
      return { snapshot: resolveFcValidity(input, checkedAt).valid && snapshot?.contextKey === input.contextKey
        ? snapshot : null, checkedAt };
    },
    jsx(type, attributes, ...children) { if (type === 'canvas') attributes.ref.current = canvas; return { type, attributes, children }; },
    render(next = {}) { props = { ...props, ...next }; let guard = 0;
      do { assert.ok(guard++ < 20); cursor = 0; dirty = false; effects = []; globalThis[KEY] = instance;
        instance.value = Component(props); effects.forEach(effect => effect()); } while (dirty);
      return instance.value; },
    unmount() { slots.forEach(slot => slot?.cleanup?.()); }
  };
  instance.render(); return instance;
}
function canvasFixture() {
  const calls = [];
  const context = new Proxy({}, { get(target, key) { return target[key] ||= (...args) => { calls.push([key, ...args]); }; } });
  return { calls, width: 0, height: 0, style: {}, parentElement: { clientWidth: 900, clientHeight: 380 }, getContext: () => context };
}
const textOf = node => node === null || node === undefined || typeof node === 'boolean' ? '' : Array.isArray(node)
  ? node.map(textOf).join(' ') : typeof node === 'object' ? textOf(node.children) : String(node);
const nodesOf = (node, predicate) => !node || typeof node !== 'object' ? [] : Array.isArray(node)
  ? node.flatMap(child => nodesOf(child, predicate)) : [...(predicate(node) ? [node] : []), ...nodesOf(node.children, predicate)];

// Fabricated ACCEPTED evidence for renderer integration only. This is not a
// real prediction, an accuracy measurement or a route around the HTTP contract.
function arrhythmiaFixture(ticks = 1000, startSeconds = 10) {
  const context = { source_ref: 'artificial-render-source', signal_epoch_id: 'artificial-render-epoch',
    clock_id: 'artificial-render-clock', channel_ref: ticks === 1000 ? 'A0' : 'MLII',
    execution_id: 'artificial-render-execution', ticks_per_second: ticks,
    window_policy_ref: 'artificial-window-policy', temporal_policy_ref: 'artificial-temporal-policy' };
  const model = { id: 'artificial-render-model-identity', version: 'fixture', hash: 'a'.repeat(64), kind: 'own_experimental' };
  const binding = { ...context, window_id: `artificial-render-window-${startSeconds}`,
    start_tick: startSeconds * ticks, end_tick: (startSeconds + 10) * ticks };
  delete binding.ticks_per_second;
  const entry = { binding, window: { ...binding, ticks_per_second: ticks, availability: 'ready' },
    model_id: model.id, model_version: model.version, model_hash: model.hash,
    session_id: 'artificial-render-session',
    result: { ...binding, status: 'available', predicted_class: 'AFIB', scores: [0.7, 0.3], result_kind: 'model',
      session_id: 'artificial-render-session', window_ref: binding.window_id,
      interval: { start_tick: binding.start_tick, end_tick: binding.end_tick, ticks_per_second: ticks },
      model_ref: `${model.id}/${model.version}/sha256:${model.hash}` } };
  const selection = selectArrhythmiaOverlays({ results: [entry], context, model });
  assert.equal(selection.intervals.length, 1);
  return { context, model, entry, selection: { ...selection, contextKey: JSON.stringify(context) } };
}
function arrhythmiaSamples(endMs = 22000, ticks = 1000) {
  const period = ticks === 1000 ? 5 : 1000 / 360;
  return Array.from({ length: Math.round(endMs / period) + 1 }, (_, i) => ({
    value: 500 + i % 7, time_ms: i * 1000 / (ticks === 1000 ? 200 : 360),
    source_time_ms: i * 1000 / (ticks === 1000 ? 200 : 360),
    time_ticks: ticks === 1000 ? i * 5 : i, sample_index: i,
    time_source: 'recorded', source: ticks === 1000 ? 'A0' : 'MLII',
    device_id: 'artificial-render-source', session_id: 'artificial-render-epoch'
  }));
}
const afibLabels = canvas => canvas.calls.filter(call => call[0] === 'fillText' && String(call[1]).includes('Posible AFIB'));
const afibButtons = ui => nodesOf(ui.value, node => node.type === 'button' && textOf(node).includes('Posible AFIB'));
const afibRects = canvas => canvas.calls.filter(call => call[0] === 'fillRect' && call[1] > 0 && call[4] > 60);
const visibleIdentity = ({contextKey,keys,partialKeys}) => ({contextKey,keys,partialKeys});

test('production AFIB canvas locates a late [10,20) result on [14,22) and reports only visible identities', () => {
  const env = environment(), canvas = canvasFixture(), f = arrhythmiaFixture(), visible = []; let ui;
  const ref = { current: arrhythmiaSamples() }, original = structuredClone(ref.current);
  try {
    ui = harness(EcgMonitor, { sampleBufferRef: ref, sampleCount: ref.current.length, lastSample: ref.current.at(-1),
      dataSourceMode: 'replay', scaleMode: 'full', showGrid: false, windowSeconds: 8,
      overlaySelection: { ...f.selection, intervals: [] }, onVisibleCandidatesChange: value => visible.push(value) }, canvas);
    env.frame();ui.render();
    assert.equal(afibLabels(canvas).length,0);
    assert.deepEqual(visibleIdentity(visible.at(-1)), { contextKey:f.selection.contextKey, keys:[], partialKeys:[] });
    assert.deepEqual(visible.at(-1).coverage,[]);assert.equal(visible.at(-1).windowSeconds,8);
    const originalAxes = canvas.calls.filter(call => call[0] === 'fillText');
    canvas.calls.length=0;
    ui.render({ overlaySelection: f.selection });env.frame();ui.render();
    const [rect] = afibRects(canvas);
    assert.ok(rect);assert.equal(rect[1],56);assert.equal(rect[3],618);
    assert.equal(rect[2],10);assert.equal(rect[4],340);
    assert.equal(afibLabels(canvas).length,0);assert.equal(afibButtons(ui).length,0);
    assert.deepEqual(canvas.calls.filter(call => call[0] === 'fillText'),originalAxes);
    assert.deepEqual(visibleIdentity(visible.at(-1)),{ contextKey:f.selection.contextKey,
      keys:[f.selection.intervals[0].key],partialKeys:[f.selection.intervals[0].key] });
    const notifications = visible.length;
    ui.render({ overlaySelection:{...f.selection} });env.frame();ui.render();
    assert.equal(visible.length,notifications,'identical visible keys do not trigger a parent update');
    assert.deepEqual(ref.current,original);
    // Playback moves on; a late result cannot paint the current right edge.
    canvas.calls.length=0;ref.current=arrhythmiaSamples(38000);
    ui.render({sampleCount:ref.current.length,lastSample:ref.current.at(-1)});env.frame();ui.render();
    assert.equal(afibLabels(canvas).length,0);assert.equal(afibRects(canvas).length,0);assert.equal(afibButtons(ui).length,0);
    assert.deepEqual(visibleIdentity(visible.at(-1)),{ contextKey:f.selection.contextKey, keys:[],partialKeys:[] });
    assert.deepEqual(visible.at(-1).coverage,[]);
    assert.equal(f.selection.intervals[0].startMs,10000);
  } finally {ui?.unmount();env.restore();}
});

test('production AFIB canvas preserves accepted evidence through Replay pause, STOP and EOF', () => {
  const env = environment(), canvas = canvasFixture(), f = arrhythmiaFixture(),visible=[]; let ui;
  const ref = {current:arrhythmiaSamples()};
  try {
    ui=harness(EcgMonitor,{sampleBufferRef:ref,sampleCount:ref.current.length,lastSample:ref.current.at(-1),
      dataSourceMode:'replay',scaleMode:'full',showGrid:false,windowSeconds:8,overlaySelection:f.selection,
      onVisibleCandidatesChange:value=>visible.push(value)},canvas);
    env.frame();ui.render();
    for(const status of ['paused','finished']) {
      canvas.calls.length=0;
      // Retained current results remain eligible with no ACTIVE session.
      const stopped=selectArrhythmiaOverlays({results:[f.entry],context:f.context,model:f.model,session:null});
      ui.render({replayState:{status},overlaySelection:{...stopped,contextKey:f.selection.contextKey}});env.frame();ui.render();
      assert.equal(afibRects(canvas)[0][3],618);assert.deepEqual(visible.at(-1).keys,[f.selection.intervals[0].key]);
    }
    // A new session clears the current result collection, even at the same time.
    canvas.calls.length=0;ui.render({overlaySelection:{...f.selection,intervals:[]}});env.frame();ui.render();
    assert.equal(afibRects(canvas).length,0);assert.equal(afibButtons(ui).length,0);
    assert.deepEqual(visible.at(-1).keys,[]);
  } finally {ui?.unmount();env.restore();}
});

test('production frozen AFIB viewport accepts late same-context evidence and rejects new-context marks', () => {
  const env=environment(),canvas=canvasFixture(),f=arrhythmiaFixture(),visible=[];let ui;
  const ref={current:arrhythmiaSamples()};
  try {
    ui=harness(EcgMonitor,{sampleBufferRef:ref,sampleCount:ref.current.length,lastSample:ref.current.at(-1),
      dataSourceMode:'live',visualizationPaused:true,scaleMode:'full',showGrid:false,windowSeconds:8,
      overlaySelection:{...f.selection,intervals:[]},onVisibleCandidatesChange:value=>visible.push(value)},canvas);
    env.frame();ui.render();canvas.calls.length=0;
    ref.current=arrhythmiaSamples(38000);
    ui.render({sampleCount:ref.current.length,lastSample:ref.current.at(-1),overlaySelection:f.selection});env.frame();ui.render();
    assert.equal(afibRects(canvas)[0][1],56);assert.equal(afibRects(canvas)[0][3],618);
    assert.deepEqual(visible.at(-1).keys,[f.selection.intervals[0].key]);
    canvas.calls.length=0;
    ui.render({overlaySelection:{...f.selection,contextKey:'different-execution'}});env.frame();ui.render();
    assert.equal(afibRects(canvas).length,0);assert.equal(afibButtons(ui).length,0);
    assert.deepEqual(visibleIdentity(visible.at(-1)),{contextKey:'different-execution',keys:[],partialKeys:[]});
    assert.deepEqual(visible.at(-1).coverage,[]);
    ui.render({overlaySelection:f.selection});env.frame();ui.render();assert.deepEqual(visible.at(-1).keys,[f.selection.intervals[0].key]);
    canvas.calls.length=0;ref.current=[];
    ui.render({sampleCount:0,lastSample:null});env.frame();ui.render();
    assert.equal(afibRects(canvas).length,0);assert.equal(afibButtons(ui).length,0);
    assert.deepEqual(visibleIdentity(visible.at(-1)),{contextKey:f.selection.contextKey,keys:[],partialKeys:[]});
    assert.deepEqual(visible.at(-1).coverage,[]);
  } finally {ui?.unmount();env.restore();}
});

test('Directo holds the last painted trace during batch recovery and resumes at the live edge', () => {
  const env = environment(), canvas = canvasFixture(), ref = { current: arrhythmiaSamples(22000) };
  const candidate = arrhythmiaFixture();
  let ui;
  const advanceBuffer = end => {
    const next = arrhythmiaSamples(end).slice(ref.current.length);
    for (const row of next) ref.current.push({ ...row, value: 800 });
    return { sampleCount: ref.current.length, lastSample: ref.current.at(-1) };
  };
  const axis = () => canvas.calls.filter(call => call[0] === 'fillText').map(call => call[1]);
  const path = () => canvas.calls.filter(call => ['moveTo', 'lineTo'].includes(call[0]));
  try {
    ui = harness(EcgMonitor, { dataSourceMode: 'live', sampleBufferRef: ref, sampleCount: ref.current.length,
      lastSample: ref.current.at(-1), showGrid: false, showPeakMarkers: false, scaleMode: 'full',
      overlaySelection: { ...candidate.selection, intervals: [] } }, canvas);
    env.frame();
    const before = path();
    assert.ok(axis().includes('ahora'));
    canvas.calls.length = 0;
    const delayed = advanceBuffer(26500);
    env.frame();
    assert.equal(canvas.calls.length, 0, 'a pending frame before the batch props commit cannot paint late data');
    ui.render({ ...delayed, liveBacklog: true, overlaySelection: candidate.selection });
    env.frame();
    assert.deepEqual(path(), before, 'first late receipt must not advance the displayed waveform');
    assert.equal(afibRects(canvas).length, 0, 'new overlapping results do not alter the recovery snapshot');
    assert.ok(axis().includes('fin de la vista'));
    assert.match(textOf(ui.value), /Trazado retenido/);
    canvas.calls.length = 0;
    ui.render(advanceBuffer(30000)); env.frame();
    assert.equal(canvas.calls.length, 0, 'the next batch does not start a drawing loop');
    ui.render({ colorMode: 'light' }); env.resize(); env.frame();
    assert.deepEqual(path(), before, 'theme and layout redraw the same historical samples');
    canvas.calls.length = 0;
    ui.render({ liveBacklog: false }); env.frame();
    assert.ok(axis().includes('ahora'));
    assert.doesNotMatch(textOf(ui.value), /Trazado retenido/);
    assert.ok(path().length > 100);
    assert.ok(path().filter(call => call[0] === 'lineTo' && call[2] < 100).length > 100,
      'the first frame after recovery already contains the high-amplitude newest samples');
    assert.equal(ref.current.length, 6001);
    assert.equal(ref.current.at(-1).time_ms, 30000);
  } finally { ui?.unmount(); env.restore(); }
});

test('manual freeze outlasts recovery, and a delayed first batch from another session stays hidden', () => {
  const env = environment(), canvas = canvasFixture(), ref = { current: arrhythmiaSamples(22000) };
  let ui;
  const sampleProps = () => ({ sampleCount: ref.current.length, lastSample: ref.current.at(-1) });
  const labels = () => canvas.calls.filter(call => call[0] === 'fillText').map(call => call[1]);
  try {
    ui = harness(EcgMonitor, { dataSourceMode: 'live', sampleBufferRef: ref, ...sampleProps() }, canvas);
    env.frame();
    ui.render({ liveBacklog: true }); env.frame();
    ui.render({ visualizationPaused: true, liveBacklog: false, colorMode: 'light' });
    canvas.calls.length = 0; env.frame();
    assert.ok(labels().includes('fin de la vista'));
    assert.match(textOf(ui.value), /Trazado y eventos históricos/);
    ui.render({ visualizationPaused: false }); env.frame();
    ref.current = arrhythmiaSamples(1000).map(row => ({ ...row, session_id: 'other-session' }));
    canvas.calls.length = 0;
    ui.render({ ...sampleProps(), liveBacklog: true, runtimeState: { label: 'Recuperando el directo' } }); env.frame();
    assert.match(textOf(ui.value), /Recuperando el directo/);
    assert.equal(labels().length, 0, 'neither a previous session nor an undrawn late batch becomes the retained trace');
    ui.render({ dataSourceMode: 'replay' }); env.frame();
    assert.ok(labels().includes('1.0 s'), 'Replay uses the recording clock even with a backlog flag');
    assert.doesNotMatch(textOf(ui.value), /Trazado retenido/);
  } finally { ui?.unmount(); env.restore(); }
});

test('production normalized MQTT rows support exact AFIB placement without invented source-time fields',()=>{
  const env=environment(),canvas=canvasFixture(),f=arrhythmiaFixture(),visible=[];let ui;
  const samples=arrhythmiaSamples().map(sample=>normalizeSample({time_ms:sample.time_ms,value:sample.value,
    sample_index:sample.sample_index,device_id:sample.device_id,session_id:sample.session_id,source:'A0',
    acquisition_sampling_rate_hz:200}));
  assert.ok(samples.every(sample=>sample.mode==='live' && sample.source_time_ms===undefined && sample.time_ticks===undefined));
  try {
    ui=harness(EcgMonitor,{sampleBufferRef:{current:samples},sampleCount:samples.length,lastSample:samples.at(-1),
      dataSourceMode:'live',visualizationPaused:true,scaleMode:'full',showGrid:false,windowSeconds:8,
      overlaySelection:f.selection,onVisibleCandidatesChange:value=>visible.push(value)},canvas);
    env.frame();ui.render();
    assert.equal(afibRects(canvas)[0][1],56);assert.equal(afibRects(canvas)[0][3],618);
    assert.deepEqual(visible.at(-1).keys,[f.selection.intervals[0].key]);
  } finally {ui?.unmount();env.restore();}
});

for(const ticks of [360,1000]) test(`production AFIB geometry follows ${ticks} ticks/s across theme, filter, resize and visible duration`,()=>{
  const env=environment(),canvas=canvasFixture(),f=arrhythmiaFixture(ticks),visible=[];let ui;
  const ref={current:arrhythmiaSamples(22000,ticks)},original=structuredClone(ref.current);
  try {
    ui=harness(EcgMonitor,{sampleBufferRef:ref,sampleCount:ref.current.length,lastSample:ref.current.at(-1),
      dataSourceMode:'replay',scaleMode:'full',showGrid:false,windowSeconds:8,overlaySelection:f.selection,
      onVisibleCandidatesChange:value=>visible.push(value)},canvas);
    env.frame();ui.render();
    assert.equal(afibRects(canvas)[0][3],618);
    canvas.calls.length=0;ui.render({colorMode:'light'});env.frame();ui.render();
    assert.equal(afibRects(canvas)[0][3],618);
    // Derived amplitudes retain exact time/sample correspondence and metadata.
    const filtered={current:ref.current.map(sample=>({...sample,value:sample.value/2}))};
    canvas.calls.length=0;ui.render({visualFilter:true,sampleBufferRef:filtered});env.frame();ui.render();
    assert.equal(afibRects(canvas)[0][3],618);
    canvas.calls.length=0;canvas.parentElement.clientWidth=1000;window.devicePixelRatio=2;env.resize();env.frame();ui.render();
    assert.equal(canvas.width,2000);assert.equal(afibRects(canvas)[0][1],56);assert.equal(afibRects(canvas)[0][3],693);
    canvas.calls.length=0;ui.render({windowSeconds:20});env.frame();ui.render();
    assert.equal(afibRects(canvas)[0][1],56+8/20*924);assert.equal(afibRects(canvas)[0][3],462);
    assert.equal(f.selection.intervals[0].startMs,10000);assert.equal(f.selection.intervals[0].endMs,20000);
    assert.deepEqual(visibleIdentity(visible.at(-1)),{contextKey:f.selection.contextKey,keys:[f.selection.intervals[0].key],partialKeys:[]});
    assert.equal(afibLabels(canvas).length,0);assert.equal(afibButtons(ui).length,0);
    assert.deepEqual(ref.current,original);
  } finally {ui?.unmount();env.restore();}
});

test('production canvas reports exact original coverage for 5, 8, 10 and 20 second views without changing analysis bounds',()=>{
  const env=environment(),canvas=canvasFixture(),f=arrhythmiaFixture(),visible=[];let ui;
  const ref={current:arrhythmiaSamples()},before=JSON.stringify(f.entry);
  try{
    ui=harness(EcgMonitor,{sampleBufferRef:ref,sampleCount:ref.current.length,lastSample:ref.current.at(-1),
      dataSourceMode:'replay',scaleMode:'full',showGrid:false,windowSeconds:8,overlaySelection:f.selection,
      onVisibleCandidatesChange:value=>visible.push(value)},canvas);
    for(const [windowSeconds,visibleStartMs,visibleDurationMs] of [[5,17000,3000],[8,14000,6000],[10,12000,8000],[20,10000,10000]]){
      canvas.calls.length=0;ui.render({windowSeconds});env.frame();ui.render();
      const current=visible.at(-1),key=f.selection.intervals[0].key;
      assert.equal(current.windowSeconds,windowSeconds);assert.equal(current.contextKey,f.selection.contextKey);
      assert.deepEqual(current.keys,[key]);assert.deepEqual(current.partialKeys,windowSeconds===20?[]:[key]);
      assert.deepEqual(current.coverage,[{key,startMs:10000,endMs:20000,visibleDurationMs,
        fragments:[{startMs:visibleStartMs,endMs:20000}]}]);
      const rect=afibRects(canvas)[0];assert.equal(rect[2],10);assert.equal(rect[4],340);
      assert.equal(rect[3],visibleDurationMs/(windowSeconds*1000)*824);
      assert.equal(afibButtons(ui).length,0);assert.equal(afibLabels(canvas).length,0);
    }
    assert.equal(JSON.stringify(f.entry),before);
  }finally{ui?.unmount();env.restore();}
});

test('production canvas keeps three intersecting analyses in a 20 second view and two across a 5 second boundary',()=>{
  const env=environment(),canvas=canvasFixture(),visible=[];let ui;
  const fixtures=[20,0,10].map(start=>arrhythmiaFixture(1000,start)),f=fixtures[0];
  const selection=selectArrhythmiaOverlays({results:fixtures.map(item=>item.entry),context:f.context,model:f.model});
  const ref={current:arrhythmiaSamples()};
  try{
    ui=harness(EcgMonitor,{sampleBufferRef:ref,sampleCount:ref.current.length,lastSample:ref.current.at(-1),
      dataSourceMode:'replay',scaleMode:'full',showGrid:false,windowSeconds:20,overlaySelection:selection,
      onVisibleCandidatesChange:value=>visible.push(value)},canvas);
    env.frame();ui.render();
    assert.equal(visible.at(-1).keys.length,3);assert.equal(afibRects(canvas).length,1,'adjacent supports use one tint while retaining three inspection identities');
    const coverage=visible.at(-1).coverage.slice().sort((a,b)=>a.startMs-b.startMs);
    assert.deepEqual(coverage.map(item=>[item.startMs,item.endMs,item.visibleDurationMs,item.fragments]),[
      [0,10000,8000,[{startMs:2000,endMs:10000}]],
      [10000,20000,10000,[{startMs:10000,endMs:20000}]],
      [20000,30000,2000,[{startMs:20000,endMs:22000}]]]);
    ref.current=arrhythmiaSamples(12000);canvas.calls.length=0;
    ui.render({windowSeconds:5,sampleCount:ref.current.length,lastSample:ref.current.at(-1)});env.frame();ui.render();
    assert.equal(visible.at(-1).keys.length,2);assert.equal(afibRects(canvas).length,1,'the shared tint does not duplicate temporal coverage');
    assert.deepEqual(visible.at(-1).coverage.slice().sort((a,b)=>a.startMs-b.startMs)
      .map(item=>[item.startMs,item.endMs,item.visibleDurationMs]),[[0,10000,3000],[10000,20000,2000]]);
  }finally{ui?.unmount();env.restore();}
});

test('production canvas coverage preserves two real support runs and never fills their internal gap',()=>{
  const env=environment(),canvas=canvasFixture(),f=arrhythmiaFixture(),visible=[];let ui;
  const ref={current:arrhythmiaSamples().filter(sample=>sample.time_ms<=15000||sample.time_ms>=17000)};
  const original=structuredClone(ref.current),key=f.selection.intervals[0].key;
  try{
    ui=harness(EcgMonitor,{sampleBufferRef:ref,sampleCount:ref.current.length,lastSample:ref.current.at(-1),
      dataSourceMode:'replay',scaleMode:'full',showGrid:false,windowSeconds:8,overlaySelection:f.selection,
      onVisibleCandidatesChange:value=>visible.push(value)},canvas);
    env.frame();ui.render();
    assert.deepEqual(visible.at(-1).keys,[key]);assert.deepEqual(visible.at(-1).partialKeys,[key]);
    assert.deepEqual(visible.at(-1).coverage,[{key,startMs:10000,endMs:20000,visibleDurationMs:4000,
      fragments:[{startMs:14000,endMs:15000},{startMs:17000,endMs:20000}]}]);
    const rects=afibRects(canvas);assert.equal(rects.length,2);
    assert.deepEqual(rects.map(rect=>[rect[1],rect[3]]),[[56,103],[365,309]]);
    assert.deepEqual(ref.current,original);
  }finally{ui?.unmount();env.restore();}
});

test('production canvas draws 800 ms brackets at the exact linked event times', () => {
  const env = environment(), p = fixture(), canvas = canvasFixture(); let ui;
  const samples = Array.from({ length: 601 }, (_, i) => ({ time_ms: i * 5, sample_index: i, value: 500 }));
  try {
    ui = harness(EcgMonitor, { sampleBufferRef: { current: samples }, sampleCount: samples.length, lastSample: samples.at(-1),
      dataSourceMode: 'replay', scaleMode: 'full', showGrid: false, windowSeconds: 5,
      peaks: p.peaks, intervals: p.rrIntervals, eventRevision: 1 }, canvas);
    env.frame();
    const durations = canvas.calls.filter(call => call[0] === 'fillText' && call[1] === '800 ms');
    assert.equal(durations.length, 3);
    const expectedMidpoint = 56 + ((300 + 1100) / 2 - (3000 - 5000)) / 5000 * 824;
    assert.equal(durations[0][2], expectedMidpoint);
    assert.ok(canvas.calls.some(call => call[0] === 'fillText' && call[1] === 'E1'));
    assert.match(textOf(ui.value), /provisionales/);
    canvas.calls.length = 0;
    ui.render({ intervals: [{ ...p.rrIntervals[0], start_event_id: 'absent' }] }); env.frame();
    assert.equal(canvas.calls.filter(call => call[0] === 'fillText' && call[1] === '800 ms').length, 0);
  } finally { ui?.unmount(); env.restore(); }
});

for (const mode of ['replay', 'frozen-live']) test(`clear ${mode}: old events stay hidden when samples resume and new intervals keep their original times`, () => {
  const env = environment(), p = fixture(), canvas = canvasFixture(); let ui;
  const samples = Array.from({ length: 601 }, (_, i) => ({ time_ms: i * 5, sample_index: i, value: 500 }));
  const ref = { current: samples }, original = structuredClone(p);
  const eventLabels = () => canvas.calls.filter(call => call[0] === 'fillText' && /^(E\d+|\d+ ms)/.test(call[1]));
  try {
    ui = harness(EcgMonitor, { sampleBufferRef: ref, sampleCount: samples.length, lastSample: samples.at(-1),
      dataSourceMode: mode === 'replay' ? 'replay' : 'live', visualizationPaused: mode === 'frozen-live',
      scaleMode: 'full', showGrid: false, windowSeconds: 8,
      peaks: p.peaks, intervals: p.rrIntervals, eventRevision: 1 }, canvas);
    env.frame();
    assert.equal(eventLabels().length, 7);

    // Limpiar vista empties the draw buffer and releases a frozen live view.
    // FC evidence remains intact, including peaks preceding the clear.
    ref.current = []; canvas.calls.length = 0;
    ui.render({ sampleCount: 0, lastSample: null, visualizationPaused: false }); env.frame();
    assert.equal(eventLabels().length, 0);
    for (const status of ['paused', 'finished']) {
      canvas.calls.length = 0;
      ui.render({ replayState: { status }, colorMode: 'light', windowSeconds: 20 }); env.frame();
      assert.equal(eventLabels().length, 0);
    }

    // Same analytical evidence, but only samples after the visual clear.
    ref.current = Array.from({ length: 20 }, (_, i) => ({ time_ms: 3005 + i * 5, sample_index: 601 + i, value: 500 }));
    canvas.calls.length = 0;
    ui.render({ sampleCount: ref.current.length, lastSample: ref.current.at(-1), windowSeconds: 8 }); env.frame();
    assert.deepEqual(eventLabels().map(call => call[1]), []);

    // The first new event is visible, but its link to a cleared event is not.
    const newPeak = { ...p.peaks.at(-1), event_id: 'fixture-e4', time_ms: 3500, t_event: 3500, sample_index: 700 };
    const newInterval = { ...p.rrIntervals.at(-1), interval_id: 'fixture-i3', start_event_id: 'fixture-e3',
      end_event_id: 'fixture-e4', start_time_ms: 2700, end_time_ms: 3500 };
    ref.current = Array.from({ length: 160 }, (_, i) => ({ time_ms: 3005 + i * 5, sample_index: 601 + i, value: 500 }));
    canvas.calls.length = 0;
    ui.render({ sampleCount: ref.current.length, lastSample: ref.current.at(-1),
      peaks: [...p.peaks, newPeak], intervals: [...p.rrIntervals, newInterval] }); env.frame();
    assert.deepEqual(eventLabels().map(call => call[1]), ['E5']);

    // Two new events now support a full interval after the clear.
    const nextPeak = { ...newPeak, event_id: 'fixture-e5', time_ms: 4300, t_event: 4300, sample_index: 860 };
    const nextInterval = { ...newInterval, interval_id: 'fixture-i4', start_event_id: 'fixture-e4',
      end_event_id: 'fixture-e5', start_time_ms: 3500, end_time_ms: 4300 };
    ref.current = Array.from({ length: 320 }, (_, i) => ({ time_ms: 3005 + i * 5, sample_index: 601 + i, value: 500 }));
    canvas.calls.length = 0;
    ui.render({ sampleCount: ref.current.length, lastSample: ref.current.at(-1),
      peaks: [...p.peaks, newPeak, nextPeak], intervals: [...p.rrIntervals, newInterval, nextInterval] }); env.frame();
    assert.deepEqual(eventLabels().map(call => call[1]), ['800 ms', 'E5', 'E6']);

    // A repaint must not bring discarded overlays back.
    canvas.calls.length = 0;
    ui.render({ colorMode: 'dark', windowSeconds: 20 }); env.resize(); env.frame();
    assert.deepEqual(eventLabels().filter(call => /^E\d+/.test(call[1])).map(call => call[1]), ['E5', 'E6']);
    assert.deepEqual(p, original);
    assert.equal(resolveFcSupport(p).mean_rr_ms, 800);
  } finally { ui?.unmount(); env.restore(); }
});

test('production frozen canvas retains historical intervals while new event snapshots arrive', () => {
  const env = environment(), p = fixture(), canvas = canvasFixture(); let ui;
  const ref = { current: Array.from({ length: 601 }, (_, i) => ({ time_ms: i * 5, sample_index: i, value: 500 })) };
  try {
    ui = harness(EcgMonitor, { sampleBufferRef: ref, sampleCount: 601, lastSample: ref.current.at(-1), dataSourceMode: 'live',
      visualizationPaused: true, scaleMode: 'full', showGrid: false, windowSeconds: 5,
      peaks: p.peaks, intervals: p.rrIntervals, eventRevision: 1 }, canvas);
    env.frame(); canvas.calls.length = 0;
    const newer = fixture(600, 2);
    ui.render({ peaks: newer.peaks, intervals: newer.rrIntervals, eventRevision: 2 }); env.frame();
    assert.equal(canvas.calls.length, 0);
    ui.render({ colorMode: 'light' }); env.frame();
    assert.equal(canvas.calls.filter(call => call[0] === 'fillText' && call[1] === '800 ms').length, 3);
    assert.equal(canvas.calls.filter(call => call[0] === 'fillText' && call[1] === '600 ms').length, 0);
    assert.match(textOf(ui.value), /históricos/);
  } finally { ui?.unmount(); env.restore(); }
});

for (const mode of ['replay', 'frozen-live']) test(`E7 ${mode} layout resize keeps one renderer and exact original event support`, () => {
  const env = environment(), canvas = canvasFixture(), p = fixture(); let ui;
  const ref = { current: Array.from({ length: 601 }, (_, i) => ({ time_ms: i * 5, sample_index: i, value: 500 })) };
  const original = structuredClone({ samples: ref.current, peaks: p.peaks, intervals: p.rrIntervals });
  try {
    ui = harness(EcgMonitor, { sampleBufferRef: ref, sampleCount: ref.current.length, lastSample: ref.current.at(-1),
      dataSourceMode: mode === 'replay' ? 'replay' : 'live', visualizationPaused: mode === 'frozen-live',
      scaleMode: 'full', showGrid: false, windowSeconds: 5, peaks: p.peaks, intervals: p.rrIntervals, eventRevision: 1 }, canvas);
    env.frame();
    const originalLabels = canvas.calls.filter(call => call[0] === 'fillText').map(call => call[1]);
    assert.equal(originalLabels.filter(label => label === '800 ms').length, 3);
    // Container sizes represent operational layouts, fullscreen, narrow mode
    // and browser-DPR changes. Real CSS/reflow is checked separately in Chrome.
    for (const [width, height, dpr] of [[900, 380, 1], [1500, 300, 1], [620, 480, 1], [360, 360, 2], [900, 380, 1]]) {
      canvas.calls.length = 0;
      canvas.parentElement.clientWidth = width; canvas.parentElement.clientHeight = height; window.devicePixelRatio = dpr;
      env.resize(); env.resize(); env.resize();
      assert.deepEqual(env.resources(), { frames: 1, observers: 1, resizeListeners: 1, createdObservers: 1, disconnectedObservers: 0 },
        'repeated layout notifications coalesce into one frame without resubscribing');
      env.frame(); ui.render();
      assert.equal(nodesOf(ui.value, node => node.type === 'canvas').length, 1);
      assert.equal(nodesOf(ui.value, node => node.type === 'canvas')[0].attributes.ref.current, canvas);
      assert.equal(canvas.width, width * dpr); assert.equal(canvas.height, height * dpr);
      assert.deepEqual(canvas.calls.filter(call => call[0] === 'fillText').map(call => call[1]), originalLabels,
        'resizing cannot change the original time axis, ADC bounds or linked event intervals');
      const intervals = canvas.calls.filter(call => call[0] === 'fillText' && call[1] === '800 ms');
      assert.equal(intervals.length, 3);
      const left = width < 520 ? 42 : 56, plotWidth = width - (width < 520 ? 58 : 76);
      assert.equal(intervals[0][2], left + ((300 + 1100) / 2 - (3000 - 5000)) / 5000 * plotWidth);
      assert.deepEqual({ samples: ref.current, peaks: p.peaks, intervals: p.rrIntervals }, original);
    }
    ui.unmount(); ui = null;
    assert.deepEqual(env.resources(), { frames: 0, observers: 0, resizeListeners: 0, createdObservers: 1, disconnectedObservers: 1 });
  } finally { ui?.unmount(); env.restore(); }
});

test('production canvas labels out-of-scope brackets and hides all overlays when disabled', () => {
  const env = environment(), p = fixture(2300), canvas = canvasFixture(); let ui;
  const samples = Array.from({ length: 1601 }, (_, i) => ({ time_ms: i * 5, sample_index: i, value: 500 }));
  p.rrIntervals = p.rrIntervals.map(interval => ({ ...interval, accepted: false, state: 'out_of_scope' }));
  const original = structuredClone(p);
  try {
    ui = harness(EcgMonitor, { sampleBufferRef: { current: samples }, sampleCount: samples.length, lastSample: samples.at(-1),
      dataSourceMode: 'replay', scaleMode: 'full', showGrid: false, windowSeconds: 8,
      peaks: p.peaks, intervals: p.rrIntervals, eventRevision: 1 }, canvas);
    env.frame();
    assert.equal(canvas.calls.filter(call => call[0] === 'fillText' && call[1] === '2300 ms · fuera de alcance').length, 3);
    assert.ok(canvas.calls.some(call => call[0] === 'setLineDash' && JSON.stringify(call[1]) === '[4,4]'));
    canvas.calls.length = 0; ui.render({ showPeakMarkers: false }); env.frame();
    assert.equal(canvas.calls.filter(call => call[0] === 'fillText' && /^(E\d+|2300 ms)/.test(call[1])).length, 0);
    assert.deepEqual(p, original);
  } finally { ui?.unmount(); env.restore(); }
});

test('production card exposes the exact IDs used by 75 lpm and distinguishes instantaneous FC', () => {
  const env = environment(); let ui;
  try {
    const p = fixture();
    ui = harness(StatusPanel, { pulseEstimate: p, connection: { websocketConnected: true, mqttConnected: true },
      monitorStats: { lastReceivedAt: '2026-10-28T12:00:00Z' }, now: Date.parse('2026-10-28T12:00:00Z'),
      lastSample: { value: 500, time_source: 'recorded' } });
    const linked = nodesOf(ui.value, node => node.attributes?.['data-interval-id']);
    assert.deepEqual(linked.map(node => node.attributes['data-interval-id']), p.fcSupport.interval_ids);
    assert.deepEqual(linked.map(node => node.attributes['data-start-event-id']), p.peaks.slice(0, 3).map(e => e.event_id));
    assert.match(textOf(ui.value), /FC de ese intervalo:.*75/);
    assert.match(textOf(ui.value), /R no identificada/);
    ui.render({ pulseEstimate: { ...p, pulseBpm: null, fcSupport: null, latestIntervalMs: 800, instantaneousBpm: 75 } });
    assert.match(textOf(ui.value), /cuatro eventos consecutivos.*tres intervalos válidos/);
    assert.match(textOf(ui.value), /Último intervalo recibido.*800/);
    assert.equal(nodesOf(ui.value, node => node.attributes?.['data-interval-id']).length, 0);
    ui.render({ pulseEstimate: { ...p, pulseBpm: null, latestIntervalMs: null, instantaneousBpm: null,
      fcSupport: null, availability: { state: 'no_recent_event', reason: 'Último evento no reciente' } } });
    assert.match(textOf(ui.value), /No hay eventos recientes/);
    assert.doesNotMatch(textOf(ui.value), /hacen falta cuatro|Faltan eventos consecutivos/);
    assert.equal(nodesOf(ui.value, node => node.attributes?.['data-interval-id']).length, 0);
    ui.render({ pulseEstimate: { ...p, pulseBpm: null, fcSupport: null,
      availability: { state: 'out_of_scope', reason: 'Fixture: out of scope' } } });
    assert.match(textOf(ui.value), /fuera del rango del estimador/);
    assert.doesNotMatch(textOf(ui.value), /hacen falta cuatro|No hay eventos recientes/);
    ui.render({ pulseEstimate: { ...p, pulseBpm: null, fcSupport: null,
      availability: { state: 'collecting_intervals', reason: 'Fixture: collecting' } } });
    assert.match(textOf(ui.value), /Faltan eventos consecutivos/);
    assert.doesNotMatch(textOf(ui.value), /fuera del rango|No hay eventos recientes/);
  } finally { ui?.unmount(); env.restore(); }
});

test('production card hides stale/current disconnected evidence but labels Replay as historical', () => {
  const env = environment(); let ui;
  try {
    const props = { pulseEstimate: fixture(), connection: { websocketConnected: true, mqttConnected: true },
      monitorStats: { lastReceivedAt: '2026-10-28T12:00:00Z' }, now: Date.parse('2026-10-28T12:01:00Z'),
      lastSample: { value: 500, time_source: 'recorded' } };
    ui = harness(StatusPanel, props);
    assert.match(textOf(ui.value), /Lectura no reciente/);
    assert.equal(nodesOf(ui.value, node => node.attributes?.['data-interval-id']).length, 0);
    ui.render({ dataSourceMode: 'replay', replayState: { status: 'paused' } });
    assert.match(textOf(ui.value), /Reproducción pausada/);
    assert.match(textOf(ui.value), /Los tiempos corresponden a la grabación/);
    assert.equal(nodesOf(ui.value, node => node.attributes?.['data-interval-id']).length, 3);
  } finally { ui?.unmount(); env.restore(); }
});

test('Replay withdraws the FC readout and disables audio evaluation inside a recorded gap', () => {
  const env = environment(); let ui;
  const previewSample = { time_ms: 100 };
  const pulse = { ...fixture(), availability: { state: 'available' } };
  const at = (currentTimeMs, lastSamplePositionMs = 2600) => ({ status: 'playing', previewSample, currentTimeMs, lastSamplePositionMs });
  const byClass = name => nodesOf(ui.value, node => node.attributes?.className === name)[0];
  const audio = () => nodesOf(ui.value, node => Object.hasOwn(node.attributes || {}, 'monitoring'))[0].attributes;
  try {
    ui = harness(StatusPanel, { dataSourceMode: 'replay', replayState: at(2615), onSaveFcReference() {},
      pulseEstimate: pulse, lastSample: { value: 500, time_ms: 2700, time_source: 'recorded', acquisition_sampling_rate_hz: 200 },
      connection: {}, monitorStats: {} });
    assert.match(textOf(byClass('fc-reading')), /75/);
    assert.equal(audio().monitoring, true);
    // Only the cursor advances; revision, accepted events and ADC stay identical.
    ui.render({ replayState: at(2616) });
    assert.match(textOf(byClass('fc-reading')), /—/);
    assert.match(textOf(byClass('fc-latest')), /—/);
    assert.match(textOf(byClass('fc-state')), /sin muestras en la grabación/);
    assert.equal(nodesOf(ui.value, n => n.attributes?.['data-interval-id']).length, 0);
    assert.equal(audio().monitoring, false);
    ui.render({ replayState: at(3100) });
    assert.equal(audio().monitoring, false);
    // Resumed acquisition of rows alone cannot supply fresh accepted intervals.
    ui.render({ replayState: at(3100, 3100), lastSample: { value: 500, time_ms: 3200, time_source: 'recorded' },
      pulseEstimate: { pulseBpm: null, quality: { sufficient: true }, availability: { state: 'collecting_intervals' } } });
    assert.equal(audio().monitoring, false);
    assert.match(textOf(byClass('fc-reading')), /—/);
  } finally { ui?.unmount(); env.restore(); }
});

test('E3 retained main, colour and support stay together while latest FC and interval remain independent', () => {
  const env = environment(); let ui;
  const heldEstimate = fixture(800, 1), latestEstimate = fixture(400, 2);
  const before = structuredClone({ heldEstimate, latestEstimate });
  const props = { dataSourceMode: 'replay', presentationContext: 'artificial-ADC-context',
    pulseEstimate: latestEstimate, connection: { websocketConnected: true, mqttConnected: true },
    monitorStats: { lastReceivedAt: '2026-10-28T12:00:00Z' }, now: Date.parse('2026-10-28T12:00:00Z'),
    lastSample: { value: 500, time_ms: 3000, time_source: 'recorded' } };
  const held = createFcSnapshot({ ...props, contextKey: props.presentationContext, pulseEstimate: heldEstimate });
  const byClass = name => nodesOf(ui.value, node => node.attributes?.className?.split(' ').includes(name));
  try {
    ui = harness(StatusPanel, props, null, { retainedSnapshot: held });
    assert.match(textOf(byClass('fc-reading')[0]), /^75\s+lpm$/);
    assert.match(textOf(byClass('fc-latest')[0]), /Última estimación:.*150.*lpm/);
    assert.match(textOf(byClass('fc-state')[0]), /Dentro de referencia/);
    assert.equal(byClass('fc-green').length, 1);
    assert.equal(byClass('fc-orange').length, 0);
    assert.deepEqual(byClass('fc-legend-cell').filter(node => node.attributes['data-active'])
      .map(node => node.attributes['data-tone']), ['green']);
    const supportText = textOf(byClass('fc-support')[0]);
    assert.match(supportText, /cifra principal usa la media de estos tres intervalos:.*800/);
    assert.match(supportText, /revisión.*1/);
    assert.match(supportText, /Último intervalo recibido.*400.*FC de ese intervalo:.*150/);
    const supportedIntervals = nodesOf(byClass('fc-support-intervals')[0], node => node.type === 'strong');
    assert.equal(supportedIntervals.length, 3);
    supportedIntervals.forEach(node => assert.match(textOf(node), /^800\s+ms$/));
    assert.match(textOf(byClass('paired-metrics')[0]), /Último intervalo.*400/);
    assert.deepEqual({ heldEstimate, latestEstimate }, before);

    ui.render({ pulseEstimate: { ...latestEstimate, quality: { sufficient: false, reason: 'Calidad insuficiente' } } });
    assert.match(textOf(byClass('fc-reading')[0]), /—/);
    assert.equal(byClass('fc-support-intervals').length, 0);
    assert.deepEqual(byClass('fc-legend-cell').filter(node => node.attributes['data-active'])
      .map(node => node.attributes['data-tone']), ['neutral']);
  } finally { ui?.unmount(); env.restore(); }
});
