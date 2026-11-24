import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transformSync } from "rolldown/utils";
import { MITBIH_DEMO_CASES } from './mitbihDemoCases.js';

// Production JSX and HTTP helpers, controlled React scheduling and metadata HTTP.
// These CPU fixtures do not read signal samples or provide browser/clinical evidence.
const KEY = "__issue142CatalogFixture";
const dataModule = source => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const reactModule = dataModule(["useState", "useRef", "useEffect"].map(name =>
  `export const ${name} = (...args) => globalThis.${KEY}.current.${name}(...args);`).join("\n"));
const url = new URL("../components/ReplaySourceControls.jsx", import.meta.url);
const transformed = transformSync(url.pathname, await readFile(url, "utf8"), {
  lang: "jsx", jsx: { runtime: "classic", pragma: "fixtureJsx", pragmaFrag: "fixtureFragment" }
});
assert.deepEqual(transformed.errors, []);
let source = transformed.code.replace(/from ["']react["']/g, `from ${JSON.stringify(reactModule)}`)
  .replace(/from ["']\.\/MitbihLibrarySelector["']/g, `from ${JSON.stringify(dataModule("export function MitbihLibrarySelector() {}"))}`)
  .replace(/from ["']\.\/AppDialog["']/g, `from ${JSON.stringify(dataModule("export function AppDialog() {}"))}`)
  .replace(/from ["']\.\.\/lib\/heartRatePresentation.js["']/g, `from ${JSON.stringify(new URL("./heartRatePresentation.js", import.meta.url).href)}`)
  .replace(/from ["']\.\.\/lib\/apiConfig["']/g, `from ${JSON.stringify(new URL("./apiConfig.js", import.meta.url).href)}`);
source = `const fixtureFragment="fragment"; const fixtureJsx=(type,attributes,...children)=>({type,attributes:attributes||{},children});\n${source}`;
const { ReplaySourceControls } = await import(dataModule(source));
const equalDeps = (a, b) => a?.length === b?.length && a?.every((value, i) => Object.is(value, b[i]));
const nodes = node => Array.isArray(node) ? node.flatMap(nodes) : node && typeof node === "object"
  ? [node, ...nodes(node.children)] : [];
const text = node => Array.isArray(node) ? node.map(text).join(" ") : node && typeof node === "object"
  ? text(node.children) : typeof node === "string" || typeof node === "number" ? String(node) : "";
const deferred = () => { let resolve, reject; const promise = new Promise((yes, no) => { resolve = yes; reject = no; }); return { promise, resolve, reject }; };
const response = (payload, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => structuredClone(payload) });
const example = (id, kind = "reference") => ({ id, kind, label: `Ejemplo ${id}`, description: "Señal artificial para probar la interfaz." });
const list = [example("a"), example("b"), example("adc", "capture")];
const record = (record_id = "201", start_tick = 0) => ({ record_id, split: "train", start_tick, end_tick: 9000 });
const development = (authorized = false, records = []) => ({ kind: "development", authorized, records, blockers: [],
  configuration: { authorization: "PRIVATE_CONFIG_MUST_NOT_RENDER" }, message: "RAW_MESSAGE_MUST_NOT_RENDER" });

function fixture({ kind = "reference", examples = () => response({ examples: list }),
  real = () => response(development()), load = async () => ({ status: "loaded" }), loadReal = load } = {}) {
  const calls = [], loads = [], realLoads = [];
  let cancelled = 0;
  const previousFetch = globalThis.fetch;
  globalThis.fetch = async (requestUrl, options) => {
    const path = new URL(requestUrl).pathname;
    calls.push({ path, signal: options.signal });
    if (path === "/api/replay/examples") return examples(calls.filter(call => call.path === path).length);
    if (path === "/api/replay/development/catalog") return real(calls.filter(call => call.path === path).length);
    throw new Error(`Unexpected request for samples/inference: ${path}`);
  };
  const props = { sourceKind: kind, loading: false, onLoadExample: id => { loads.push(id); return load(id); },
    onLoadDevelopment: value => { realLoads.push(value); return loadReal(value); },
    onCancelPendingLoad: () => { cancelled += 1; }, onSourceChange: next => { props.sourceKind = next; } };
  const slots = [];
  let cursor = 0, dirty = false, effects = [], mounted = true;
  const harness = {
    tree: null, updatesAfterUnmount: 0, calls, loads, realLoads, props,
    get cancelled() { return cancelled; },
    useRef(initial) { const index = cursor++; slots[index] ||= { current: initial }; return slots[index]; },
    useState(initial) {
      const index = cursor++;
      if (!slots[index]) {
        const slot = { value: typeof initial === "function" ? initial() : initial };
        slot.set = value => {
          if (!mounted) { harness.updatesAfterUnmount += 1; return; }
          const next = typeof value === "function" ? value(slot.value) : value;
          if (!Object.is(next, slot.value)) { slot.value = next; dirty = true; }
        };
        slots[index] = slot;
      }
      return [slots[index].value, slots[index].set];
    },
    useEffect(effect, deps) {
      const index = cursor++;
      if (!slots[index] || !equalDeps(slots[index].deps, deps)) {
        const cleanup = slots[index]?.cleanup, slot = { deps, cleanup: null };
        slots[index] = slot;
        effects.push(() => { cleanup?.(); slot.cleanup = effect(); });
      }
    },
    flush() {
      if (!mounted) return;
      let limit = 30;
      do {
        assert.ok(limit-- > 0, "catalog renders settle");
        cursor = 0; dirty = false; effects = [];
        globalThis[KEY] = { current: harness };
        harness.tree = ReplaySourceControls(props);
        for (const effect of effects) effect();
      } while (dirty);
    },
    button(label) {
      const matching = nodes(harness.tree).filter(node => node.type === "button" && text(node).trim() === label);
      assert.equal(matching.length, 1, `unique button ${label}`); return matching[0];
    },
    click(label) { const button = harness.button(label); assert.ok(!button.attributes.disabled, `${label} enabled`); const outcome = button.attributes.onClick(); harness.flush(); return outcome; },
    selectors() { return nodes(harness.tree).filter(node => node.type === "select"); },
    choose(id, index = 0) { const select = harness.selectors()[index]; assert.ok(!select.attributes.disabled); select.attributes.onChange({ target: { value: id } }); harness.flush(); },
    dialog() { return nodes(harness.tree).find(node => node.type?.name === "AppDialog").attributes; },
    close() { harness.dialog().onClose(); harness.flush(); },
    unmount() { if (!mounted) return; for (const slot of slots) slot?.cleanup?.(); mounted = false; },
    dispose() { harness.unmount(); globalThis.fetch = previousFetch; delete globalThis[KEY]; }
  };
  harness.flush();
  return harness;
}
async function settle(harness) { for (let i = 0; i < 20; i += 1) { await Promise.resolve(); harness.flush(); } }
async function open(harness) { harness.click("Probar con datos de ejemplo"); await settle(harness); }
async function openReal(harness) { harness.click("Registros reales de desarrollo"); await settle(harness); }

// HTTP responses below contain metadata only; loading callbacks are explicit spies.
test("catalog refresh preserves selected example, playback context and metadata-only requests", async () => {
  const h = fixture();
  try {
    assert.equal(h.calls.length, 0);
    assert.equal(h.button("Registros reales de desarrollo").attributes.disabled, undefined);
    await open(h); h.choose("b");
    h.click("Actualizar lista"); await settle(h);
    assert.equal(h.selectors()[0].attributes.value, "b");
    assert.deepEqual(h.calls.map(call => call.path), ["/api/replay/examples", "/api/replay/development/catalog", "/api/replay/examples", "/api/replay/development/catalog"]);
    assert.deepEqual(h.loads, []); assert.deepEqual(h.realLoads, []); assert.equal(h.cancelled, 0);
    assert.match(text(h.tree), /no modifica la reproducción/);
    assert.equal(nodes(h.tree).some(node => node.type === "pre"), false);
    assert.doesNotMatch(text(h.tree), /PRIVATE_CONFIG|RAW_MESSAGE|authorized|record_id/);
  } finally { h.dispose(); }
});

test("disappearing example clears selection and never silently selects or loads its replacement", async () => {
  const h = fixture({ examples: n => response({ examples: n === 1 ? list : [example("c")] }) });
  try {
    await open(h); h.choose("b"); h.click("Actualizar lista"); await settle(h);
    assert.equal(h.selectors()[0].attributes.value, "");
    assert.match(text(h.tree), /ya no está disponible/); assert.equal(h.button("Cargar ejemplo").attributes.disabled, true);
    h.click("Actualizar lista"); await settle(h);
    assert.equal(h.selectors()[0].attributes.value, ""); assert.deepEqual(h.loads, []);
    h.choose("c"); await h.click("Cargar ejemplo"); await settle(h);
    assert.deepEqual(h.loads, ["c"]); assert.equal(h.dialog().open, false);
  } finally { h.dispose(); }
});

test("development HTTP failure leaves valid examples loadable without fabricating permission denial", async () => {
  const h = fixture({ real: () => response({ authorized: false }, 403) });
  try {
    await openReal(h);
    assert.match(text(h.tree), /No se ha podido comprobar/);
    assert.doesNotMatch(text(h.tree), /no habilitados en este entorno/);
    assert.equal(h.button("Reintentar").attributes.disabled, false);
    await open(h);
    assert.equal(h.button("Cargar ejemplo").attributes.disabled, false);
    await h.click("Cargar ejemplo"); await settle(h); assert.deepEqual(h.loads, ["a"]);
  } finally { h.dispose(); }
});

for (const [label, badResponse] of [
  ["HTTP", () => response({ examples: list }, 500)],
  ["JSON", () => ({ ok: true, status: 200, json: async () => { throw new SyntaxError("bad JSON"); } })],
  ["schema", () => response({ examples: [{ id: "a", kind: "reference", label: { unsafe: true } }] })],
  ["duplicate identities", () => response({ examples: [example("a"), example("a")] })]
]) test(`examples ${label} error blocks its load and exposes retry`, async () => {
  const h = fixture({ examples: badResponse });
  try {
    await open(h); assert.equal(h.button("Cargar ejemplo").attributes.disabled, true);
    assert.equal(h.button("Reintentar").attributes.disabled, false);
    assert.match(text(h.tree), /formato esperado|No se pudo consultar/); assert.deepEqual(h.loads, []);
  } finally { h.dispose(); }
});

test("malformed development metadata cannot enable real loading; valid retry restores a separate state", async () => {
  const h = fixture({ real: n => response(n === 1 ? { kind: "development", authorized: "true", records: [record()] } : development()) });
  try {
    await openReal(h);
    assert.match(text(h.tree), /no tiene el formato esperado/); assert.equal(h.selectors().length, 0);
    h.click("Reintentar"); await settle(h);
    assert.match(text(h.tree), /no habilitados en este entorno/); assert.doesNotMatch(text(h.tree), /no tiene el formato esperado/);
  } finally { h.dispose(); }
});

test("development JSON failure preserves verified artificial choices and never displays permission denial", async () => {
  const h = fixture({ real: () => ({ ok: true, status: 200, json: async () => { throw new SyntaxError("invalid JSON"); } }) });
  try {
    await openReal(h);
    assert.match(text(h.tree), /registros reales no tiene el formato esperado/);
    assert.doesNotMatch(text(h.tree), /no habilitados en este entorno/);
    await open(h);
    assert.equal(h.selectors()[0].attributes.value, "a");
    assert.equal(h.button("Cargar ejemplo").attributes.disabled, false);
    assert.equal(h.selectors().length, 1);
  } finally { h.dispose(); }
});

test("artificial catalogue failure does not disable a separately validated record catalogue", async () => {
  const h = fixture({ examples: () => response({}, 500), real: () => response(development(true, [record()])) });
  try {
    await open(h);
    assert.equal(h.button("Cargar ejemplo").attributes.disabled, true);
    await openReal(h);
    assert.equal(h.button("Cargar registro").attributes.disabled, false);
    // Metadata authorization is exercised with a spy, never a real record read.
    await h.click("Cargar registro"); await settle(h);
    assert.deepEqual(h.realLoads, [record()]); assert.deepEqual(h.loads, []);
  } finally { h.dispose(); }
});

test("authorized record selection persists across refresh; changed interval requires a new explicit selection", async () => {
  const h = fixture({ real: n => response(development(true, n < 3 ? [record(), record("202")] : [record("202", 3600)])) });
  try {
    await openReal(h); h.choose("train:202:0:9000", 0);
    h.click("Actualizar lista"); await settle(h); assert.equal(h.selectors()[0].attributes.value, "train:202:0:9000");
    h.click("Actualizar lista"); await settle(h); assert.equal(h.selectors()[0].attributes.value, "");
    assert.equal(h.button("Cargar registro").attributes.disabled, true);
    assert.deepEqual(h.realLoads, []);
  } finally { h.dispose(); }
});

test("revocation metadata removes loading controls and does not imply that a network error revoked permission", async () => {
  const h = fixture({ real: n => response(n === 1 ? development(true, [record()]) : development()) });
  try {
    await openReal(h); assert.equal(h.selectors().length, 1);
    h.click("Actualizar lista"); await settle(h);
    assert.equal(h.selectors().length, 0); assert.match(text(h.tree), /no habilitados en este entorno/);
    assert.deepEqual(h.realLoads, []);
  } finally { h.dispose(); }
});

for (const action of ["close", "source", "unmount"]) test(`old metadata is invalidated on ${action}`, async () => {
  const old = deferred();
  const h = fixture({ examples: n => n === 1 ? old.promise : response([example("fresh", "capture")]) });
  try {
    h.click("Probar con datos de ejemplo"); await settle(h);
    if (action === "close") h.close();
    if (action === "source") { h.props.sourceKind = "capture"; h.flush(); await settle(h); }
    if (action === "unmount") h.unmount();
    assert.equal(h.calls[0].signal.aborted, true);
    old.resolve(response([example("OBSOLETE")])); await settle(h);
    assert.doesNotMatch(text(h.tree), /Ejemplo OBSOLETE/);
    if (action === "source") assert.equal(h.selectors()[0].attributes.value, "fresh");
    assert.equal(h.updatesAfterUnmount, 0); assert.deepEqual(h.loads, []);
  } finally { h.dispose(); }
});

for (const action of ["close", "source", "unmount"]) test(`pending example load is cancelled on ${action}; double click and late resolution have no effect`, async () => {
  const pending = deferred(), h = fixture({ load: () => pending.promise });
  try {
    await open(h);
    const callback = h.button("Cargar ejemplo").attributes.onClick;
    const first = callback(); callback(); h.flush();
    assert.deepEqual(h.loads, ["a"]);
    assert.equal(h.button("Cargando ejemplo…").attributes.disabled, false, "loading keeps its focusable activator");
    assert.equal(h.button("Cargando ejemplo…").attributes["aria-disabled"], true, "duplicate action is semantically disabled and guarded");
    if (action === "close") { h.close(); h.click("Probar con datos de ejemplo"); await settle(h); }
    if (action === "source") { h.props.sourceKind = "capture"; h.flush(); await settle(h); }
    if (action === "unmount") h.unmount();
    assert.equal(h.cancelled, 1);
    pending.resolve({ status: "loaded" }); await first; await settle(h);
    if (action !== "unmount") assert.equal(h.dialog().open, true, "old success cannot close the current dialog");
    assert.equal(h.updatesAfterUnmount, 0);
  } finally { h.dispose(); }
});

test("pending authorized-reference load shares cancellation and stale guards without issuing a second load", async () => {
  const pending = deferred(), h = fixture({ real: () => response(development(true, [record()])), loadReal: () => pending.promise });
  try {
    await openReal(h);
    const callback = h.button("Cargar registro").attributes.onClick;
    const first = callback(); callback(); h.flush();
    assert.deepEqual(h.realLoads, [record()]); assert.deepEqual(h.loads, []);
    h.close(); h.click("Probar con datos de ejemplo"); await settle(h);
    pending.resolve({ status: "error", error: "OLD_ERROR" }); await first; await settle(h);
    assert.equal(h.cancelled, 1); assert.doesNotMatch(text(h.tree), /OLD_ERROR|No se pudo cargar/);
    assert.equal(h.dialog().open, true);
  } finally { h.dispose(); }
});

test("loading rejection is distinct from catalog errors and does not create a successful selection", async () => {
  const h = fixture({ load: async () => { throw new Error("private internal diagnostics"); } });
  try {
    await open(h); await h.click("Cargar ejemplo"); await settle(h);
    assert.equal(h.dialog().open, true); assert.match(text(h.tree), /No se pudo cargar la selección/);
    assert.doesNotMatch(text(h.tree), /private internal diagnostics/);
    assert.equal(h.button("Actualizar lista").attributes.disabled, false);
    assert.equal(h.button("Cargar ejemplo").attributes.disabled, false);
  } finally { h.dispose(); }
});

test("real development is a principal MIT-BIH action with explicit profile, bounded support and expiry; examples remain separate", async () => {
  const realRecord = { record_id: "100", split: "train", start_tick: 0, end_tick: 7200 };
  const h = fixture({ real: () => response({ ...development(true, [realRecord]), expires_at: "2026-10-27T12:00:00Z" }) });
  try {
    assert.equal(h.calls.length, 0);
    await openReal(h);
    assert.equal(h.dialog().title, "Registros reales de desarrollo");
    assert.equal(nodes(h.tree).some(node => node.type === "button" && text(node).trim() === "Cargar ejemplo"), false);
    assert.match(text(h.tree), /Origen MIT-BIH · MLII · mV · 360 Hz/);
    assert.match(text(h.tree), /Fragmento autorizado:.*0–20 s/);
    assert.match(text(h.tree), /no es el final del registro/);
    assert.match(text(h.tree), /Al caducar se rechazan nuevas cargas/);
    await h.click("Cargar registro"); await settle(h);
    assert.deepEqual(h.realLoads, [realRecord]); assert.deepEqual(h.loads, []);
    assert.equal(h.dialog().open, false);
    await open(h);
    assert.equal(h.dialog().title, "Datos de ejemplo");
    assert.match(text(h.tree), /Señales artificiales/);
    assert.equal(nodes(h.tree).some(node => node.type === "button" && text(node).trim() === "Cargar registro"), false);
  } finally { h.dispose(); }
});

test("real source notice never claims artificial data and a real loading denial remains visible without a fallback", async () => {
  const h = fixture({ real: () => response(development(true, [{ record_id: "203", split: "validation", start_tick: 0, end_tick: 7200 }])),
    loadReal: async () => ({ status: "error", error: "Permiso de lectura caducado; autoriza una nueva sesión." }) });
  try {
    h.props.example = { manifest: { artificial: false, split: "validation" }, fragments: [{ signal: { identity: { record_id: "203" } } }] };
    h.flush();
    assert.match(text(h.tree), /MIT-BIH original ·\s*203/); assert.match(text(h.tree), /Fragmento autorizado: 0–20 s/);
    assert.doesNotMatch(text(h.tree), /Datos artificiales · prueba de integración/);
    await openReal(h); await h.click("Cargar registro"); await settle(h);
    assert.equal(h.dialog().open, true); assert.match(text(h.tree), /Permiso de lectura caducado/);
    assert.deepEqual(h.loads, []); assert.equal(h.realLoads.length, 1);
  } finally { h.dispose(); }
});

test('the library forwards record and demo selections separately without a duplicate toolbar action', async t => {
  const h = fixture();
  const loadRecord = t.mock.fn(async () => ({ status: 'loaded' }));
  const loadDemo = t.mock.fn(async () => ({ status: 'loaded' }));
  try {
    h.props.demoCases = MITBIH_DEMO_CASES;
    h.props.onLoadLibrary = loadRecord;
    h.props.onLoadDemoCase = loadDemo;
    h.flush(); await settle(h);
    assert.equal(loadRecord.mock.callCount(), 0);
    assert.equal(loadDemo.mock.callCount(), 0);
    assert.deepEqual(h.calls, []);
    assert.deepEqual(h.loads, []); assert.deepEqual(h.realLoads, []);
    assert.ok(!nodes(h.tree).some(node => node.attributes.role === 'group' && node.attributes['aria-label'] === 'Casos con referencia anotada'));
    assert.ok(!nodes(h.tree).some(node => node.type === 'button' && MITBIH_DEMO_CASES.some(item => item.name === text(node).trim())));
    assert.doesNotMatch(text(h.tree), /Demostraciones/);
    const library = nodes(h.tree).find(node => node.type?.name === 'MitbihLibrarySelector');
    assert.ok(library);
    assert.equal(library.attributes.demoCases, MITBIH_DEMO_CASES);
    assert.equal(library.attributes.onCancel, h.props.onCancelPendingLoad);
    const selectedRecord = record();
    assert.deepEqual(await library.attributes.onLoad(selectedRecord, 1), { status: 'loaded' });
    assert.deepEqual(loadRecord.mock.calls.map(call => call.arguments), [[selectedRecord, 1]]);
    assert.equal(loadDemo.mock.callCount(), 0);
    const demoId = MITBIH_DEMO_CASES[0].id;
    assert.deepEqual(await library.attributes.onLoadDemoCase(demoId), { status: 'loaded' });
    assert.deepEqual(loadDemo.mock.calls.map(call => call.arguments), [[demoId]]);
    assert.equal(loadRecord.mock.callCount(), 1);
    assert.deepEqual(h.calls, []); assert.deepEqual(h.loads, []); assert.deepEqual(h.realLoads, []);
  } finally { h.dispose(); }
});

test('E2 parent loading reaches the library and source switch unmounts it without invoking a demonstration', () => {
  const h = fixture(), selected = [];
  try {
    h.props.demoCases = MITBIH_DEMO_CASES;
    h.props.onLoadDemoCase = id => { selected.push(id); };
    h.props.loading = true; h.props.demoError = 'El catálogo ha cambiado.'; h.flush();
    assert.equal(nodes(h.tree).find(node => node.type?.name === 'MitbihLibrarySelector').attributes.loading, true);
    assert.ok(!nodes(h.tree).some(node => node.type === 'button' && /^Caso /.test(text(node))));
    h.props.sourceKind = 'capture'; h.flush();
    assert.ok(!nodes(h.tree).some(node => node.type === 'button' && /^Caso /.test(text(node))));
    assert.ok(!nodes(h.tree).some(node => node.type?.name === 'MitbihLibrarySelector'));
    assert.doesNotMatch(text(h.tree), /El catálogo ha cambiado/);
    assert.deepEqual(selected, []); assert.deepEqual(h.calls, []);
  } finally { h.dispose(); }
});
