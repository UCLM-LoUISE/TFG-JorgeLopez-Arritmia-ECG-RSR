import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { transformSync } from 'rolldown/utils';
import { E2_CATALOG_SHA256, MITBIH_DEMO_CASES, resolveDemoCase } from './mitbihDemoCases.js';

// Production JSX with controlled hook scheduling and metadata-only HTTP fixtures.
// No signal, detailed annotation, model, browser geometry or clinical evidence.
const KEY = '__mitbihLibraryDialogFixture';
const dataModule = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
const reactModule = dataModule(['useState', 'useRef', 'useEffect'].map(name =>
  `export const ${name}=(...args)=>globalThis.${KEY}.current.${name}(...args);`).join('\n'));
const componentUrl = new URL('../components/MitbihLibrarySelector.jsx', import.meta.url);
const transformed = transformSync(componentUrl.pathname, await readFile(componentUrl, 'utf8'), {
  lang: 'jsx', jsx: { runtime: 'classic', pragma: 'fixtureJsx', pragmaFrag: 'fixtureFragment' }
});
assert.deepEqual(transformed.errors, []);
const source = transformed.code.replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) => {
  const target = specifier === 'react' ? reactModule : specifier === './AppDialog'
    ? dataModule('export function AppDialog() {}') : specifier === './Icons'
      ? dataModule('export function Icon() {}') : new URL(specifier, componentUrl).href;
  return `from ${JSON.stringify(target)}`;
});
const { MitbihLibrarySelector, clockLabel } = await import(dataModule(
  `const fixtureFragment="fragment";const fixtureJsx=(type,attributes,...children)=>({type,attributes:attributes||{},children});\n${source}\nexport { clockLabel };`));
const catalog = JSON.parse(await readFile(new URL('../../../backend/src/research/mitbihCatalog.json', import.meta.url), 'utf8'));
const payload = () => ({ ...structuredClone(catalog), catalog_sha256: E2_CATALOG_SHA256, inference_authorized: false,
  records: catalog.records.map(row => ({ ...structuredClone(row), authorized: ['train', 'validation'].includes(row.split),
    annotations_authorized: ['train', 'validation'].includes(row.split), inference_authorized: false, source_present: true,
    scope: ['train', 'validation'].includes(row.split) ? { start_tick: 0, end_tick: row.samples_per_channel, channels: [0, 1], amplitudes: true } : null,
    expires_at: null, view_policy: 'mitbih_local_development_view/1.0.0' })) });
const response = value => new Response(JSON.stringify(value), { headers: { 'content-type': 'application/json' } });
const deferred = () => { let resolve, reject; const promise = new Promise((yes, no) => { resolve = yes; reject = no; }); return { promise, resolve, reject }; };
const nodes = node => Array.isArray(node) ? node.flatMap(nodes) : node && typeof node === 'object' ? [node, ...nodes(node.children)] : [];
const text = node => Array.isArray(node) ? node.map(text).join(' ') : node && typeof node === 'object'
  ? text(node.children) : typeof node === 'string' || typeof node === 'number' ? String(node) : '';
const equalDeps = (a, b) => a?.length === b?.length && a?.every((value, i) => Object.is(value, b[i]));

function fixture({ metadata = () => response(payload()), load = async () => ({ status: 'loaded' }),
  loadDemo = async () => ({ status: 'loaded' }) } = {}) {
  const calls = [], loads = [], demos = [], slots = [];
  let cancelled = 0, cursor = 0, dirty = false, effects = [], mounted = true;
  const previousFetch = globalThis.fetch;
  globalThis.fetch = async (url, options) => {
    const path = new URL(url).pathname;
    assert.equal(path, '/api/replay/library/catalog', 'dialog only reads catalog metadata');
    calls.push({ path, signal: options.signal }); return metadata(calls.length);
  };
  const props = { demoCases: MITBIH_DEMO_CASES, loading: false,
    onLoad: (...args) => { loads.push(args); return load(...args); },
    onLoadDemoCase: id => { demos.push(id); return loadDemo(id); }, onCancel: () => { cancelled++; } };
  const h = { props, calls, loads, demos, tree: null, writesAfterUnmount: 0,
    get cancelled() { return cancelled; },
    useRef(initial) { const i = cursor++; slots[i] ||= { current: initial }; return slots[i]; },
    useState(initial) {
      const i = cursor++;
      if (!slots[i]) {
        const slot = { value: typeof initial === 'function' ? initial() : initial };
        slot.set = next => {
          if (!mounted) { h.writesAfterUnmount++; return; }
          const value = typeof next === 'function' ? next(slot.value) : next;
          if (!Object.is(value, slot.value)) { slot.value = value; dirty = true; }
        };
        slots[i] = slot;
      }
      return [slots[i].value, slots[i].set];
    },
    useEffect(effect, deps) {
      const i = cursor++;
      if (!slots[i] || !equalDeps(slots[i].deps, deps)) {
        const old = slots[i], slot = { deps, cleanup: null }; slots[i] = slot;
        effects.push(() => { old?.cleanup?.(); slot.cleanup = effect(); });
      }
    },
    flush() {
      if (!mounted) return;
      let limit = 30;
      do {
        assert.ok(limit-- > 0, 'dialog scheduling settles');
        cursor = 0; dirty = false; effects = []; globalThis[KEY] = { current: h };
        h.tree = MitbihLibrarySelector(props); effects.forEach(effect => effect());
      } while (dirty);
    },
    button(label) {
      const matches = nodes(h.tree).filter(node => node.type === 'button' &&
        (text(node).trim() === label || node.attributes['aria-label'] === label));
      assert.equal(matches.length, 1, `unique button: ${label}`); return matches[0];
    },
    click(label) { const b = h.button(label); assert.ok(!b.attributes.disabled, `enabled: ${label}`); const result = b.attributes.onClick(); h.flush(); return result; },
    viewButton(label) {
      const matches = nodes(h.tree).filter(node => node.type === 'button' && text(node).trim().startsWith(label));
      assert.equal(matches.length, 1, `unique view: ${label}`); return matches[0];
    },
    view(label) { const b = h.viewButton(label); assert.ok(!b.attributes.disabled, `enabled view: ${label}`); b.attributes.onClick(); h.flush(); },
    search(query) {
      const input = nodes(h.tree).find(node => node.type === 'input' && node.attributes.type === 'search');
      assert.ok(input && !input.attributes.disabled); input.attributes.onChange({ target: { value: query } }); h.flush();
    },
    radio(value) {
      const matches = nodes(h.tree).filter(node => node.type === 'input' && node.attributes.type === 'radio' && node.attributes.value === value);
      assert.equal(matches.length, 1, `unique selection: ${value}`); return matches[0];
    },
    choose(value) { const row = h.radio(value); assert.ok(!row.attributes.disabled, `available: ${value}`); row.attributes.onChange({ target: { value } }); h.flush(); },
    chooseChannel(value) {
      const select = nodes(h.tree).find(node => node.type === 'select'); assert.ok(select && !select.attributes.disabled);
      select.attributes.onChange({ target: { value: String(value) } }); h.flush();
    },
    dialog() { return nodes(h.tree).find(node => node.type?.name === 'AppDialog').attributes; },
    close() { h.dialog().onClose(); h.flush(); },
    unmount() { if (!mounted) return; slots.forEach(slot => slot?.cleanup?.()); mounted = false; },
    dispose() { h.unmount(); globalThis.fetch = previousFetch; delete globalThis[KEY]; }
  };
  h.flush(); return h;
}
async function settle(h) { for (let i = 0; i < 30; i++) { await Promise.resolve(); h.flush(); } }
async function open(h) { h.click('Elegir registro (48)'); await settle(h); }
async function openDemos(h) { await open(h); h.view('Demostraciones'); }

test('available, all and demonstrations are exclusive views with one list and no initial selection', async () => {
  const h = fixture();
  try {
    await open(h);
    const ids = () => nodes(h.tree).filter(node => node.type === 'input' && node.attributes.type === 'radio').map(node => node.attributes.value);
    const listCount = () => nodes(h.tree).filter(node => String(node.attributes.className || '').split(' ').includes('library-table')).length;
    for (const [view, count, prefix] of [['Disponibles', 36, 'record:'], ['Todos', 48, 'record:'], ['Demostraciones', 3, 'demo:']]) {
      if (view !== 'Disponibles') h.view(view);
      assert.equal(h.viewButton(view).attributes['aria-pressed'], true);
      assert.equal(ids().length, count); assert.ok(ids().every(id => id.startsWith(prefix))); assert.equal(listCount(), 1);
      assert.ok(!nodes(h.tree).some(node => node.type === 'input' && node.attributes.type === 'radio' && node.attributes.checked));
      if (view === 'Todos') {
        for (const record of payload().records.filter(row => ['test', 'excluded'].includes(row.split))) {
          assert.equal(h.radio(`record:${record.record_id}`).attributes.disabled, true);
        }
      }
    }
    assert.equal(h.calls.length, 1); assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []); assert.equal(h.cancelled, 0);
  } finally { h.dispose(); }
});

test('each view change clears the provisional selection and requires a new explicit choice without changing the active source', async () => {
  const h = fixture();
  try {
    await open(h); h.choose('record:210');
    for (const [view, choice] of [['Demostraciones', 'demo:B'], ['Todos', 'record:210'], ['Disponibles', 'record:100']]) {
      h.view(view);
      assert.ok(!nodes(h.tree).some(node => node.type === 'input' && node.attributes.type === 'radio' && node.attributes.checked));
      const action = nodes(h.tree).find(node => node.type === 'button' && /^Abrir (tramo|registro)$/.test(text(node).trim()));
      assert.ok(action?.attributes.disabled); await action.attributes.onClick(); h.flush();
      assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []); assert.equal(h.cancelled, 0);
      h.choose(choice);
    }
    assert.equal(h.calls.length, 1);
  } finally { h.dispose(); }
});

test('demonstration search matches record, name, channel, annotated rhythm and interval', async () => {
  const h = fixture();
  try {
    await openDemos(h);
    for (const [query, expected] of [['210', ['demo:B']], ['Caso mixto', ['demo:C']], ['MLII', ['demo:A', 'demo:B', 'demo:C']],
      ['nodal', ['demo:C']], ['18:40', ['demo:B']], ['00:10', ['demo:A']]]) {
      h.search(query);
      const actual = nodes(h.tree).filter(node => node.type === 'input' && node.attributes.type === 'radio').map(node => node.attributes.value);
      assert.deepEqual(actual, expected, `search ${query}`);
    }
    assert.equal(h.calls.length, 1); assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []);
  } finally { h.dispose(); }
});

for (const kind of ['record', 'demo']) test(`${kind} hidden by search cannot open or regain a stale selection when the query is cleared`, async () => {
  const h = fixture();
  try {
    if (kind === 'demo') await openDemos(h); else await open(h);
    h.choose(kind === 'demo' ? 'demo:B' : 'record:210'); h.search('100');
    const action = nodes(h.tree).find(node => node.type === 'button' && /^Abrir (tramo|registro)$/.test(text(node).trim()));
    assert.ok(action?.attributes.disabled); await action.attributes.onClick(); h.flush();
    h.search('');
    assert.ok(!nodes(h.tree).some(node => node.type === 'input' && node.attributes.type === 'radio' && node.attributes.checked));
    assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []); assert.equal(h.cancelled, 0);
  } finally { h.dispose(); }
});

test('clock labels carry rounded centiseconds into the next minute without altering the input ticks', () => {
  const cases = [[59.999 * 360, '01:00'], [119.999 * 360, '02:00'], [21599, '01:00'], [43199, '02:00'], [650000, '30:05,56']];
  const before = structuredClone(cases);
  for (const [tick, expected] of cases) assert.equal(clockLabel(tick), expected);
  assert.deepEqual(cases, before);
});

test('view, search, close and unmount retire the previous opening callback synchronously', async () => {
  for (const kind of ['record', 'demo']) for (const action of ['view', 'search', 'close', 'unmount']) {
    const h = fixture();
    try {
      if (kind === 'demo') await openDemos(h); else await open(h);
      h.choose(kind === 'demo' ? 'demo:B' : 'record:210');
      const oldOpen = h.button(kind === 'demo' ? 'Abrir tramo' : 'Abrir registro').attributes.onClick;
      if (action === 'view') h.viewButton(kind === 'demo' ? 'Disponibles' : 'Demostraciones').attributes.onClick();
      if (action === 'search') nodes(h.tree).find(node => node.type === 'input' && node.attributes.type === 'search').attributes.onChange({ target: { value: '100' } });
      if (action === 'close') h.dialog().onClose();
      if (action === 'unmount') h.unmount();
      // Deliberately do not flush React updates between these two handlers.
      await oldOpen();
      assert.deepEqual(h.loads, [], `${kind}/${action} cannot open an obsolete record`);
      assert.deepEqual(h.demos, [], `${kind}/${action} cannot open an obsolete crop`);
      assert.equal(h.cancelled, 0);
      h.flush(); await settle(h);
      assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []);
      assert.equal(h.writesAfterUnmount, 0);
    } finally { h.dispose(); }
  }
});

test('demonstration rows explain exact annotated references inside the dialog without opening a source', async () => {
  const h = fixture();
  try {
    assert.deepEqual(h.calls, []); await openDemos(h);
    assert.match(text(h.tree), /Tramos de demostración/);
    assert.match(text(h.tree), /Referencia anotada/);
    assert.match(text(h.tree), /00:10–00:50/); assert.match(text(h.tree), /18:40–19:20/); assert.match(text(h.tree), /07:30–09:10/);
    assert.match(text(h.tree), /N → AFIB → (?:nodal|NOD) → N/);
    assert.match(text(h.tree), /referencia.*(?:predicción|resultado)|(?:predicción|resultado).*referencia/i);
    for (const item of MITBIH_DEMO_CASES) {
      assert.ok(h.radio(`demo:${item.id}`)); h.choose(`demo:${item.id}`);
      assert.match(text(h.tree), /Tramo de demostración/);
    }
    assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []); assert.equal(h.cancelled, 0);
    assert.equal(h.calls.length, 1);
    assert.ok(!nodes(h.tree).some(node => node.type === 'button' && /^Caso /.test(text(node).trim())));
  } finally { h.dispose(); }
});

for (const [id, recordId, start, end] of [['A', '100', 3600, 18000], ['B', '210', 403200, 417600], ['C', '201', 162000, 198000]]) {
  test(`confirming demonstration ${id} delegates only its canonical ID and exact E2 crop`, async () => {
    const h = fixture();
    try {
      await openDemos(h); h.choose(`demo:${id}`); await h.click('Abrir tramo'); await settle(h);
      assert.deepEqual(h.demos, [id]); assert.deepEqual(h.loads, []);
      const selected = resolveDemoCase(payload(), h.demos[0]);
      assert.equal(selected.record.record_id, recordId); assert.equal(selected.channel, 0);
      assert.deepEqual([selected.range.start_tick, selected.range.end_tick], [start, end]);
      assert.deepEqual(Object.keys(selected).sort(), ['channel', 'range', 'record']);
      assert.equal(h.dialog().open, false); assert.equal(h.cancelled, 0); assert.equal(h.calls.length, 1);
    } finally { h.dispose(); }
  });
  test(`normal selection of ${recordId} after demonstration ${id} opens the complete record without an implicit crop`, async () => {
    const h = fixture();
    try {
      await openDemos(h); h.choose(`demo:${id}`); h.view('Disponibles');
      assert.equal(h.button('Abrir registro').attributes.disabled, true);
      assert.ok(!nodes(h.tree).some(node => node.type === 'input' && node.attributes.value === `demo:${id}`));
      h.choose(`record:${recordId}`);
      assert.match(text(h.tree), /Registro completo/);
      h.chooseChannel(1); await h.click('Abrir registro'); await settle(h);
      assert.deepEqual(h.demos, []); assert.equal(h.loads.length, 1);
      const args = h.loads[0]; assert.equal(args.length, 2); assert.equal(args[0].record_id, recordId); assert.equal(args[1], 1);
      assert.deepEqual(args[0].scope, { start_tick: 0, end_tick: 650000, channels: [0, 1], amplitudes: true });
      assert.equal(h.dialog().open, false);
    } finally { h.dispose(); }
  });
}

for (const action of ['close', 'cancel', 'unmount']) test(`provisional selection followed by ${action} has no source, transport or session callback`, async () => {
  const h = fixture();
  try {
    await openDemos(h); h.choose('demo:B');
    if (action === 'close') h.close(); if (action === 'cancel') h.click('Cancelar'); if (action === 'unmount') h.unmount();
    await settle(h);
    assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []); assert.equal(h.cancelled, 0); assert.equal(h.writesAfterUnmount, 0);
    if (action !== 'unmount') {
      await open(h); assert.equal(h.radio('record:100').attributes.checked, false);
      assert.ok(!nodes(h.tree).some(node => node.type === 'input' && node.attributes.type === 'radio' && node.attributes.checked));
      assert.equal(h.button('Abrir registro').attributes.disabled, true);
    }
  } finally { h.dispose(); }
});

test('ordinary selection identifies a restricted authorized interval and preserves its exact scope on confirmation', async () => {
  const partial = payload(), record = partial.records.find(row => row.record_id === '100');
  record.scope = { start_tick: 3600, end_tick: 18000, channels: [0], amplitudes: true };
  const h = fixture({ metadata: () => response(partial) });
  try {
    await open(h); h.choose('record:100');
    const footer = nodes(h.tree).find(node => node.attributes.className === 'library-selection');
    assert.match(text(footer), /Intervalo autorizado/); assert.match(text(footer), /00:10–00:50/);
    assert.doesNotMatch(text(footer), /Registro completo|Tramo de demostración/);
    await h.click('Abrir registro'); await settle(h);
    assert.equal(h.loads.length, 1); assert.equal(h.loads[0].length, 2);
    assert.deepEqual(h.loads[0][0], record); assert.equal(h.loads[0][1], 0);
    assert.deepEqual(h.demos, []); assert.equal(h.dialog().open, false);
  } finally { h.dispose(); }
});

for (const kind of ['record', 'demo']) for (const action of ['close', 'unmount']) {
  test(`${kind} loading rejects duplicate activation and ${action} retires late completion`, async () => {
    const pending = deferred(), h = fixture({ load: () => pending.promise, loadDemo: () => pending.promise });
    try {
      if (kind === 'demo') await openDemos(h); else await open(h);
      h.choose(kind === 'demo' ? 'demo:B' : 'record:210');
      const callback = h.button(kind === 'demo' ? 'Abrir tramo' : 'Abrir registro').attributes.onClick;
      const first = callback(); callback(); h.flush();
      assert.equal(h.loads.length + h.demos.length, 1);
      if (action === 'close') { h.close(); await open(h); } else h.unmount();
      assert.equal(h.cancelled, 1);
      pending.resolve({ status: 'loaded' }); await first; await settle(h);
      if (action === 'close') assert.equal(h.dialog().open, true, 'old load cannot close a new dialog');
      assert.equal(h.writesAfterUnmount, 0);
    } finally { h.dispose(); }
  });
}

test('closing while the catalog is pending aborts metadata and rejects a late response', async () => {
  const old = deferred(), h = fixture({ metadata: n => n === 1 ? old.promise : response(payload()) });
  try {
    h.click('Elegir registro (48)'); await settle(h); h.close();
    assert.equal(h.calls[0].signal.aborted, true);
    const poisoned = payload(); poisoned.records[0].status = 'OBSOLETE_CATALOG';
    old.resolve(response(poisoned)); await settle(h);
    assert.doesNotMatch(text(h.tree), /OBSOLETE_CATALOG/);
    await open(h); assert.equal(h.radio('record:100').attributes.disabled, false);
    assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []);
  } finally { h.dispose(); }
});

test('refresh prevents opening on stale availability and revoked permissions disable demonstrations', async () => {
  const next = deferred(), h = fixture({ metadata: n => n === 1 ? response(payload()) : next.promise });
  try {
    await openDemos(h); h.choose('demo:A'); h.click('Actualizar catálogo');
    assert.ok(!nodes(h.tree).some(node => node.type === 'button' && /^Abrir (tramo|registro)$/.test(text(node).trim()) && !node.attributes.disabled));
    const revoked = payload(); revoked.records.find(row => row.record_id === '100').annotations_authorized = false;
    next.resolve(response(revoked)); await settle(h);
    assert.equal(h.radio('demo:A').attributes.disabled, true); assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []);
  } finally { h.dispose(); }
});

test('catalog hash mismatch blocks demonstrations while ordinary authorized records remain available', async () => {
  const changed = payload(); changed.catalog_sha256 = '0'.repeat(64);
  const h = fixture({ metadata: () => response(changed) });
  try {
    await openDemos(h);
    for (const item of MITBIH_DEMO_CASES) assert.equal(h.radio(`demo:${item.id}`).attributes.disabled, true);
    h.view('Disponibles'); h.choose('record:100');
    assert.equal(h.radio('record:100').attributes.disabled, false);
    await h.click('Abrir registro'); await settle(h);
    assert.equal(h.loads.length, 1); assert.deepEqual(h.demos, []);
  } finally { h.dispose(); }
});

test('parent loading blocks selection and confirmation; demo failure stays in the dialog without fallback', async () => {
  const h = fixture({ loadDemo: async () => ({ status: 'error', error: 'La demostración ya no está disponible.' }) });
  try {
    h.props.loading = true; h.flush(); await open(h);
    assert.equal(h.button('Abrir registro').attributes.disabled, true);
    assert.equal(h.radio('record:100').attributes.disabled, true);
    await h.button('Abrir registro').attributes.onClick();
    assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []);
    h.props.loading = false; h.flush(); h.view('Demostraciones');
    h.props.loading = true; h.flush();
    for (const item of MITBIH_DEMO_CASES) assert.equal(h.radio(`demo:${item.id}`).attributes.disabled, true);
    h.props.loading = false; h.flush(); h.choose('demo:C'); await h.click('Abrir tramo'); await settle(h);
    assert.equal(h.dialog().open, true); assert.match(text(h.tree), /La demostración ya no está disponible/);
    assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, ['C']);
  } finally { h.dispose(); }
});

test('failed catalog refresh cannot reuse earlier availability to open a record or demonstration', async () => {
  const next = deferred(), h = fixture({ metadata: n => n === 1 ? response(payload()) : next.promise });
  try {
    await openDemos(h); h.choose('demo:B'); h.click('Actualizar catálogo');
    next.reject(new Error('Artificial catalog transport failure')); await settle(h);
    assert.equal(h.button('Abrir tramo').attributes.disabled, true);
    for (const item of MITBIH_DEMO_CASES) assert.equal(h.radio(`demo:${item.id}`).attributes.disabled, true);
    await h.button('Abrir tramo').attributes.onClick();
    assert.deepEqual(h.loads, []); assert.deepEqual(h.demos, []); assert.equal(h.cancelled, 0);
  } finally { h.dispose(); }
});

// Execute the actual App callback with spies, without mounting acquisition hooks.
// This checks the dialog/application boundary; it does not manufacture a second
// implementation of the selection or its stale-response logic.
const appSource = await readFile(new URL('../App.jsx', import.meta.url), 'utf8');
const callbackStart = appSource.indexOf('  async function handleLoadDemoCase(caseId) {');
const callbackEnd = appSource.indexOf('\n  async function togglePresentationMode()', callbackStart);
assert.ok(callbackStart >= 0 && callbackEnd > callbackStart, 'App callback extraction has explicit boundaries');
const callbackSource = appSource.slice(callbackStart, callbackEnd);
function appFixture({ mode = 'replay', sourceKind = 'reference', catalogResult = async () => payload(),
  loadResult = async () => ({ status: 'loaded' }) } = {}) {
  const calls = [], loads = [], writes = [], mounted = { current: true }, generation = { current: 0 }, abort = { current: null };
  const dependencies = { dataSourceMode: mode, replaySource: sourceKind, mountedRef: mounted,
    selectionRequestIdRef: generation, exampleAbortRef: abort,
    resetExpertSource: reason => { calls.push(['expertReset', reason]); return Promise.resolve(true); },
    invalidatePendingSelection: () => { calls.push('invalidate'); return ++generation.current; },
    referenceStream: { pause: () => calls.push('pause') }, inference: { reset: (...args) => calls.push(['reset', ...args]) },
    setLoadedExamples: () => writes.push('examples'), setReferenceOrigin: value => writes.push(['origin', value]),
    setVisualizationPaused: value => writes.push(['visualPause', value]), setVisualFilter: value => writes.push(['filter', value]),
    setExampleLoading: value => writes.push(['loading', value]), resolveDemoCase,
    requestResearchJson: (route, options) => { assert.equal(route, '/api/replay/library/catalog'); calls.push(['catalog', options.signal]); return catalogResult(); },
    libraryStream: { load: (...args) => { loads.push(args); return loadResult(...args); } } };
  const callback = new Function(...Object.keys(dependencies), `${callbackSource}\nreturn handleLoadDemoCase;`)(...Object.values(dependencies));
  return { callback, calls, loads, writes, mounted, generation, abort };
}

for (const item of MITBIH_DEMO_CASES) test(`App confirms ${item.id} through the original cropped load and returns its outcome to the dialog`, async () => {
  const expectedOutcome = { status: 'loaded' }, h = appFixture({ loadResult: async () => expectedOutcome });
  assert.equal(await h.callback(item.id), expectedOutcome);
  assert.equal(h.loads.length, 1);
  const [record, channel, range] = h.loads[0];
  assert.equal(record.record_id, item.record_id); assert.equal(channel, 0);
  assert.deepEqual(range, resolveDemoCase(payload(), item.id).range);
  assert.equal(h.calls.filter(call => call === 'pause').length, 1);
  assert.equal(h.calls.filter(call => Array.isArray(call) && call[0] === 'reset').length, 1);
  assert.deepEqual(h.calls[0], ['expertReset', 'source_changed'], 'a confirmed demo retires committee context before loading');
  assert.equal(h.calls.filter(call => Array.isArray(call) && call[0] === 'expertReset').length, 1);
  assert.deepEqual(h.writes.at(-1), ['loading', false]);
});

test('App refuses a demo on inactive sources and surfaces unavailable reads as an error outcome', async () => {
  for (const options of [{ mode: 'live' }, { sourceKind: 'capture' }]) {
    const h = appFixture(options); assert.deepEqual(await h.callback('A'), { status: 'stale' });
    assert.deepEqual(h.calls, []); assert.deepEqual(h.loads, []); assert.deepEqual(h.writes, []);
  }
  const denied = payload(); denied.records.find(row => row.record_id === '100').authorized = false;
  const h = appFixture({ catalogResult: async () => denied });
  const outcome = await h.callback('A'); assert.equal(outcome.status, 'error'); assert.match(outcome.error, /necesita la señal MLII/);
  assert.deepEqual(h.loads, []); assert.deepEqual(h.writes.at(-1), ['loading', false]);
});

for (const phase of ['catalog', 'load']) test(`App returns stale after cancellation during ${phase}, without late success or writes`, async () => {
  const pending = deferred(), h = appFixture(phase === 'catalog' ? { catalogResult: () => pending.promise } : { loadResult: () => pending.promise });
  const result = h.callback('B');
  for (let i = 0; i < 5; i++) await Promise.resolve();
  h.generation.current++; h.abort.current.abort();
  const before = h.writes.length;
  pending.resolve(phase === 'catalog' ? payload() : { status: 'loaded' });
  assert.deepEqual(await result, { status: 'stale' }); assert.equal(h.writes.length, before);
  assert.equal(h.loads.length, phase === 'catalog' ? 0 : 1);
});

test('App returns a structured error from a failed cropped load instead of reporting success', async () => {
  const h = appFixture({ loadResult: async () => { throw new Error('Artificial page failure'); } });
  assert.deepEqual(await h.callback('C'), { status: 'error', error: 'Artificial page failure' });
  assert.deepEqual(h.writes.at(-1), ['loading', false]);
});
