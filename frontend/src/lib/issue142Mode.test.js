import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import test from "node:test";
import { transformSync } from "rolldown/utils";
import { OWN_V3_ID, OWN_V3_IDENTITY_FIELDS } from './ownV3Contract.js';

// Execute production App, AppHeader, Replay and inference with an artificial
// CPU scheduler and controlled HTTP. This is not React DOM/browser evidence.
// No real ECG, model or network is used.
const KEY = "__issue142ModeFixture";
const dataModule = (source) => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const reactUrl = dataModule(["useRef", "useState", "useMemo", "useCallback", "useEffect", "useLayoutEffect"]
  .map((name) => `export const ${name} = (...args) => globalThis.${KEY}.current.${name}(...args);`).join("\n") +
  '\nexport function Suspense(){}; export function lazy(){function ArchivedDialogFixture(){} ArchivedDialogFixture.fixtureName="CommitteeArchiveDialog";return ArchivedDialogFixture;}');

async function productionUrl(relativePath, { jsx = false, bindings = {}, sourceText } = {}) {
  const url = new URL(relativePath, import.meta.url);
  let source = sourceText ?? await readFile(url, "utf8");
  source = source.replace(/^import\s+["'][^"']+\.css["'];?\s*$/gm, "");
  if (jsx) {
    const transformed = transformSync(url.pathname, source, {
      lang: "jsx", jsx: { runtime: "classic", pragma: "fixtureJsx", pragmaFrag: "fixtureFragment" }
    });
    assert.deepEqual(transformed.errors, []);
    source = `const fixtureFragment = 'fragment'; const fixtureJsx = (...args) => globalThis.${KEY}.current.jsx(...args);\n${transformed.code}`;
  }
  source = source.replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) => {
    if (specifier === "react") return `from ${JSON.stringify(reactUrl)}`;
    if (bindings[specifier]) return `from ${JSON.stringify(bindings[specifier])}`;
    if (specifier.startsWith(".")) {
      if (specifier.startsWith("./components/")) {
        const name = specifier.split("/").at(-1).replace(/\.jsx$/, '');
        return `from ${JSON.stringify(dataModule(`export function ${name}(){}; ${name}.fixtureName=${JSON.stringify(name)};`))}`;
      }
      return `from ${JSON.stringify(new URL(specifier.endsWith(".js") ? specifier : `${specifier}.js`, url).href)}`;
    }
    throw new Error(`Unexpected production import in capture fixture: ${specifier}`);
  });
  return dataModule(`import.meta.env = {};\n${source}\n//# sourceURL=${url.href}?artificial-capture-fixture`);
}

const captureUrl = await productionUrl("../hooks/useEcgCapture.js");
const replayUrl = await productionUrl("../hooks/useEcgReplay.js");
const referenceUrl = await productionUrl("../hooks/useReferenceReplay.js");
const libraryUrl = await productionUrl("../hooks/useMitbihLibrary.js");
const inferenceUrl = await productionUrl("../hooks/useInferenceService.js");
const expertImplementationUrl = await productionUrl("../hooks/useExpertCriterion.js");
// Observe the real lifecycle independently of whether its product card exists.
// This is test instrumentation, never a hidden operational UI control.
const expertUrl = dataModule(`import {useExpertCriterion as realHook} from ${JSON.stringify(expertImplementationUrl)};
export function useExpertCriterion(){const value=realHook();globalThis.${KEY}.expert=value;return value;}`);
const readinessUrl = await productionUrl("../hooks/useExpertSourceReadiness.js");
const automaticUrl = await productionUrl("../hooks/useAutomaticAnalysis.js");
const webSocketUrl = dataModule(`export const useEcgWebSocket = (options) => { globalThis.${KEY}.liveOptions = options; return globalThis.${KEY}.stream; };`);
const headerUrl = await productionUrl("../components/AppHeader.jsx", { jsx: true, bindings: {
  "./BrandMark": dataModule("export function BrandMark() {}"),
  "./Icons": dataModule("export function Icon() {}")
} });
const { AppHeader } = await import(headerUrl);
AppHeader.fixtureName = "AppHeader";
const { OperationalViewNav } = await import(await productionUrl('../components/OperationalViewNav.jsx', { jsx: true }));
const appBindings = {
  "./hooks/useFcReference": await productionUrl("../hooks/useFcReference.js"),
  "./components/AppHeader": headerUrl,
  "./hooks/useEcgCapture": captureUrl, "./hooks/useEcgReplay": replayUrl,
  "./hooks/useEcgWebSocket": webSocketUrl,
  "./hooks/useReferenceReplay": referenceUrl, "./hooks/useInferenceService": inferenceUrl
  , "./hooks/useMitbihLibrary": libraryUrl
  , "./hooks/useExpertCriterion": expertUrl
  , "./hooks/useExpertSourceReadiness": readinessUrl
  , "./hooks/useAutomaticAnalysis": automaticUrl
};
const appUrl = await productionUrl("../App.jsx", { jsx: true, bindings: appBindings });
const { default: App } = await import(appUrl);
const equalDeps = (a, b) => Array.isArray(a) && Array.isArray(b) && a.length === b.length &&
  a.every((value, index) => Object.is(value, b[index]));

function hookHarness(component) {
  const slots = [];
  let cursor = 0, dirty = false, pendingEffects = [], pendingLayoutEffects = [], mounted = true;
  const instance = {
    value: null, updatesAfterUnmount: 0,
    useRef(initial) { const index = cursor++; slots[index] ||= { current: initial }; return slots[index]; },
    useState(initial) {
      const index = cursor++;
      if (!slots[index]) {
        const slot = { value: typeof initial === "function" ? initial() : initial };
        slot.set = (next) => {
          if (!mounted) { instance.updatesAfterUnmount += 1; return; }
          const value = typeof next === "function" ? next(slot.value) : next;
          if (!Object.is(slot.value, value)) { slot.value = value; dirty = true; }
        };
        slots[index] = slot;
      }
      return [slots[index].value, slots[index].set];
    },
    useMemo(factory, deps) {
      const index = cursor++;
      if (!slots[index] || !equalDeps(slots[index].deps, deps)) slots[index] = { value: factory(), deps: deps?.slice() };
      return slots[index].value;
    },
    useCallback(callback, deps) { return instance.useMemo(() => callback, deps); },
    useEffect(effect, deps) {
      const index = cursor++;
      if (!slots[index] || !equalDeps(slots[index].deps, deps)) {
        const cleanup = slots[index]?.cleanup, slot = { deps: deps?.slice(), cleanup: null };
        slots[index] = slot;
        pendingEffects.push(() => { cleanup?.(); slot.cleanup = effect(); });
      }
    },
    useLayoutEffect(effect, deps) {
      const index = cursor++;
      if (!slots[index] || !equalDeps(slots[index].deps, deps)) {
        const cleanup = slots[index]?.cleanup, slot = { deps: deps?.slice(), cleanup: null };
        slots[index] = slot;
        pendingLayoutEffects.push(() => { cleanup?.(); slot.cleanup = effect(); });
      }
    },
    jsx(type, attributes, ...children) { return { type, attributes, children }; },
    flush() {
      let renders = 0;
      do {
        assert.ok(renders++ < 30, "capture fixture state must settle");
        cursor = 0; dirty = false; pendingEffects = []; pendingLayoutEffects = [];
        globalThis[KEY].current = instance;
        try { instance.value = component(); } finally { globalThis[KEY].current = null; }
        for (const effect of pendingLayoutEffects) effect();
        for (const effect of pendingEffects) effect();
      } while (dirty);
      return instance.value;
    },
    props(name) {
      const found = instance.components(name);
      assert.equal(found.length, 1, `${name} is rendered exactly once`);
      return found[0];
    },
    components(name) {
      const visit = (node) => {
        if (Array.isArray(node)) return node.flatMap(visit);
        if (!node || typeof node !== "object") return [];
        return [...(node.type?.fixtureName === name ? [node.attributes] : []), ...visit(node.children),
          ...visit(node.type?.fixtureName === 'AppHeader' ? node.attributes?.viewNavigation : null)];
      };
      return visit(instance.value);
    },
    componentPosition(name) {
      const positions = [];
      const visit = (node, path = []) => {
        if (Array.isArray(node)) return node.forEach((child, index) => visit(child, [...path, index]));
        if (!node || typeof node !== 'object') return;
        if (node.type?.fixtureName === name) positions.push({ path, type: node.type, key: node.attributes?.key });
        visit(node.children, [...path, 'children']);
        if (node.type?.fixtureName === 'AppHeader') visit(node.attributes?.viewNavigation, [...path, 'viewNavigation']);
      };
      visit(instance.value);
      assert.equal(positions.length, 1, `${name} remains a single component in the React element tree`);
      return positions[0];
    },
    renderHeader() {
      // Render the real HeaderAction components down to their native buttons.
      globalThis[KEY].current = { ...instance, jsx(type, attributes, ...children) {
        if (typeof type === 'function') return type({ ...attributes, children });
        return instance.jsx(type, attributes, ...children);
      } };
      try { return AppHeader(instance.props("AppHeader")); } finally { globalThis[KEY].current = null; }
    },
    clickHeader(label) {
      const header = instance.renderHeader();
      const visit = (node) => {
        if (Array.isArray(node)) return node.flatMap(visit);
        if (!node || typeof node !== "object") return [];
        const matches = node.type === "button" &&
          (node.attributes?.['aria-label'] === label || node.children.includes(label));
        return [...(matches ? [node] : []), ...visit(node.children)];
      };
      const buttons = visit(header);
      assert.equal(buttons.length, 1, `expected one header button for ${label}`);
      const result = buttons[0].attributes.onClick();
      instance.flush();
      return result;
    },
    clickMode(name) {
      return instance.clickHeader(name === 'replay' ? 'Replay' : 'Directo');
    },
    unmount() {
      for (const slot of slots) slot?.cleanup?.();
      mounted = false;
    }
  };
  instance.flush();
  return instance;
}

function deferred() {
  let resolve, reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}
const response = (text, { ok = true } = {}) => ({ ok,
  text: async () => text, json: async () => ({ subjects: [], active_capture: null }) });

const fixtureModel = { id: "fixture-v1", version: "1.0.0", hash: "a".repeat(64), kind: "fixture" };
// Fabricated V3 protocol receipts exercise the real App/client lifecycle only.
// No checkpoint, real ECG or trained inference is involved in these fixtures.
const viewV3Model = { id: OWN_V3_ID, version: '20261030-v3-local', kind: 'own_experimental', hash: 'a'.repeat(64),
  ensemble_sha256: 'a'.repeat(64), manifest_sha256: 'b'.repeat(64), preparation_sha256: 'c'.repeat(64),
  preparation_ref: 'artificial-E7-preparation', decision_policy_id: 'artificial-E7-policy',
  decision_policy_sha256: 'd'.repeat(64), decision_tau: 0.21533401574318606,
  service_revision: 'own-nafib-service/3.0.0', authorized: true, loaded: true, available: true, preparation_state: 'READY',
  members: [42, 43, 44].map((seed, i) => ({ configuration: 'C1', seed, epoch: [6, 5, 13][i], checkpoint_sha256: String(i + 1).repeat(64) })) };
const viewV3Identity = Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map(key => [key, viewV3Model[key]]));
function artificialV3Response(request) {
  const w = request.window, scores = [0.7, 0.3];
  const binding = Object.fromEntries(['execution_id', 'window_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref',
    'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'].map(key => [key, w[key]]));
  const evidence = { status: 'COMPLETED', model_id: viewV3Model.id, model_version: viewV3Model.version, ...viewV3Identity,
    campaign_id: 'own-nafib-v3-local-20261030', session_id: request.session_id, request_id: 'e'.repeat(32),
    operation_id: 'f'.repeat(32), tensor_sha256: '0'.repeat(64), binding,
    preparation_ref: viewV3Model.preparation_ref, preparation: { raw_preserved: true, tensor_sha256: '0'.repeat(64) },
    members: viewV3Model.members.map(member => ({ ...member, tensor_sha256: '0'.repeat(64),
      logits: [Math.log(0.7), Math.log(0.3)], scores })), scores, ensemble_score: 0.3,
    scores_kind: 'complement_and_mean_of_member_AFIB_softmax', predicted_class: 'AFIB',
    decision_certificate: { rule: 'math_fsum_cpu_afib_scores_mean3_strict_gt', member_seeds: [42, 43, 44],
      score: 0.3, tau: viewV3Model.decision_tau, tie: 'N', predicted_class: 'AFIB' },
    member_forwards: 3, route: 'web', class_order: ['N', 'AFIB'], device: 'cpu', precision: 'float32', batch: 1, threads: 4,
    model_state_unchanged: true, clinical_confidence: false };
  return { request_id: request.request_id, generation: request.generation, model_id: viewV3Model.id,
    model_version: viewV3Model.version, model_hash: viewV3Model.hash, session_id: request.session_id, ...viewV3Identity, binding,
    result: { contract_version: w.contract_version, result_id: `artificial-E7-${w.window_id}`,
      execution_id: w.execution_id, window_ref: w.window_id, source_ref: w.source_ref, signal_epoch_id: w.signal_epoch_id,
      clock_id: w.clock_id, channel_ref: w.channel_ref,
      interval: { start_tick: w.start_tick, end_tick: w.end_tick, ticks_per_second: w.timebase.ticks_per_second },
      decision_time: w.decision_time, model_ref: `${viewV3Model.id}/${viewV3Model.version}/sha256:${viewV3Model.hash}`,
      status: 'available', reason_code: null, technical_label: null, result_kind: 'model', predicted_class: 'AFIB', scores,
      session_id: request.session_id, ...viewV3Identity, preparation_ref: viewV3Model.preparation_ref,
      representation_ref: 'own_sequence/derived360Hz/3600/float32', clinical_confidence: false,
      detail_code: 'own_v3_experimental_inference', execution_evidence: evidence } };
}
function referencePayload() {
  const source = "issue142-mode-artificial:201", total = 9000;
  const signal = { contract_version: "ecg_signal_inference/1.0.0", fragment_id: `${source}:whole`,
    identity: { source_type: "annotated_reference", source_id: source, capture_id: null, device_session_id: null,
      record_id: "201", subject_id: null, group_id: "fixture-only", device_id: null, firmware_build_id: null },
    signal_epoch_id: `${source}:epoch`, channel: { channel_id: "MLII", name: "MLII", lead: "MLII", unit: "mV", calibration_ref: "artificial" },
    nominal_sampling_rate_hz: 360, timebase: { clock_id: `${source}:clock`, ticks_per_second: 360,
      timestamp_origin: "uniform_source_reconstructed", resolution_ticks: 1, grid_origin_tick: 0, uniform_period_ticks: 1 },
    representation: "raw", processing_ref: null, raw_ref: `${source}:raw`,
    continuity: { policy_ref: "reference_uniform_v1", status: "continuous", events: [] },
    provenance: { adapter_ref: "cpu-artificial-fixture", origin_ref: source, dataset_id: "fixture-only", dataset_version: "1", artifact_hashes: {}, identity_mapping: {} },
    samples: { values: Array.from({ length: total }, (_, i) => (i % 17) / 17 - 0.5),
      time_ticks: Array.from({ length: total }, (_, i) => i), source_indices: Array.from({ length: total }, (_, i) => i) } };
  return { kind: "reference", manifest: { artificial: true, clinical_data: false, label: "Mode regression artificial" },
    fragments: [{ signal, reader_state: { data_complete_until_tick: total, end_of_source: true } }],
    annotations: { source_id: source, record_id: "201", signal_epoch_id: signal.signal_epoch_id,
      clock_id: signal.timebase.clock_id, annotation_type: "rhythm", annotation_set_id: `${source}:labels`,
      intervals: [{ start_tick: 0, end_tick: 3600, label: "N" }, { start_tick: 3600, end_tick: total, label: "AFIB" }] } };
}

function inferenceResponse(request) {
  const window = request.window;
  const fields = ["execution_id", "window_id", "source_ref", "signal_epoch_id", "clock_id", "channel_ref", "start_tick", "end_tick", "window_policy_ref", "temporal_policy_ref"];
  const ready = window.availability === "ready";
  return { request_id: request.request_id, generation: request.generation, model_id: fixtureModel.id,
    model_version: fixtureModel.version, model_hash: fixtureModel.hash,
    binding: Object.fromEntries(fields.map((key) => [key, window[key]])),
    result: { contract_version: "ecg_signal_inference/1.0.0", result_id: `fixture:${request.request_id}`,
      execution_id: window.execution_id, window_ref: window.window_id, source_ref: window.source_ref,
      signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id,
      interval: { start_tick: window.start_tick, end_tick: window.end_tick }, decision_time: window.decision_time,
      model_ref: `${fixtureModel.id}/${fixtureModel.version}/sha256:${fixtureModel.hash}`,
      status: ready ? "available" : "unavailable", reason_code: window.reason_code,
      predicted_class: ready ? "FIXTURE_A" : null, technical_label: ready ? "FIXTURE_A" : null, scores: null } };
}

// Only canonical catalog metadata is read. The following amplitudes, labels,
// permissions and expert responses are manufactured inside this CPU fixture.
const libraryCatalog = JSON.parse(await readFile(new URL('../../../backend/src/research/mitbihCatalog.json', import.meta.url), 'utf8'));
function libraryRecord(id = '203') {
  return { ...structuredClone(libraryCatalog.records.find(item => item.record_id === id)),
    authorized: true, annotations_authorized: true, inference_authorized: false,
    scope: { start_tick: 0, end_tick: 650000, channels: [0, 1], amplitudes: true }, expires_at: '2099-01-01T00:00:00Z' };
}
function artificialLibraryPage(query) {
  const record = libraryRecord(query.record_id), start = query.start_tick, end = start + query.count;
  const source = `mitbih_original/1.0.0/${record.record_id}`;
  // artificial:false is required by the production library transport contract;
  // it does not claim these manufactured unit-test samples are real ECG.
  return { kind: 'library_page', artificial: false, inference_authorized: false,
    start_tick: start, end_tick: end, scope: record.scope, source_end_tick: 650000, expires_at: record.expires_at,
    end_of_page: true, end_of_scope: end === record.scope.end_tick, end_of_source: end === 650000,
    signal: { identity: { source_type: 'annotated_reference', source_id: source, record_id: record.record_id, group_id: record.group_id },
      signal_epoch_id: `${source}/epoch/0`, split: record.split,
      channel: { ...record.channels[query.channel], lead: record.channels[query.channel].name, channel_id: record.channels[query.channel].name },
      nominal_sampling_rate_hz: 360, representation: 'raw',
      timebase: { clock_id: `${source}/clock/source-index`, timestamp_origin: 'uniform_source_reconstructed', ticks_per_second: 360, uniform_period_ticks: 1, grid_origin_tick: 0 },
      samples: { values: Array.from({ length: query.count }, (_, index) => (start + index) % 17 / 200),
        time_ticks: Array.from({ length: query.count }, (_, index) => start + index),
        source_indices: Array.from({ length: query.count }, (_, index) => start + index) } },
    annotations: query.annotations ? [{ start_tick: start, end_tick: end, label: '(N' }] : null };
}
const artificialExpertPolicy = { id: 'app-artificial-policy', sha256: 'a'.repeat(64), context_seconds: 10, stride_seconds: 10,
  members: [{ id: 'app-fixture-one', weight: 0.75 }, { id: 'app-fixture-two', weight: 0.25 }] };
function artificialExpertResponse(request, session) {
  const keys = ['window_id', 'execution_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'];
  const binding = Object.fromEntries(keys.map(key => [key, request.window[key]]));
  return { request_id: request.request_id, generation: request.generation, session_id: session.session_id, binding,
    result: { result_id: request.request_id, session_id: session.session_id, policy_id: artificialExpertPolicy.id,
      policy_sha256: artificialExpertPolicy.sha256, binding, status: 'available', decision: 'N',
      interval: { start_tick: binding.start_tick, end_tick: binding.end_tick, ticks_per_second: 360 },
      experts: artificialExpertPolicy.members.map(member => ({ ...member, vote: 'N', native_score: 0.2,
        contribution_N: member.weight, contribution_AFIB: 0, status: 'available' })),
      vote_mass: { N: 1, AFIB: 0 }, agreement: { N: 2, AFIB: 0, unavailable: 0 }, disagreement: false,
      execution: { kind: 'real', receipt_ref: 'ARTIFICIAL-APP-HTTP-NO-INFERENCE', checkpoint_forwards: 0 } } };
}

function platform({ holdInference = false, holdExample = false, fixedClock = false, developmentPayload = null, holdDevelopment = false, controlledTimers = false, capturePayload = null, comparisonFixture = null, libraryFixture = false, holdExpertStop = false, holdExpertStart = false, holdExpertWindow = false, v3Fixture = false, holdV3Start = false, holdV3Stop = false } = {}) {
  const saved = new Map(), rafs = new Map(), requests = [], exampleRequests = [], captureRequests = [], developmentRequests = [];
  const pageListeners = new Map();
  let timer = 0, now = 0;
  const timers = new Map(), intervals = new Map(), comparisonRequests = [], httpRequests = [], expertRequests = [], v3Requests = [];
  let expertSession = null;
  let comparisonActive = false, comparisonLoaded = false;
  const set = (name, value) => {
    saved.set(name, Object.getOwnPropertyDescriptor(globalThis, name));
    Object.defineProperty(globalThis, name, { value, writable: true, configurable: true });
  };
  set('addEventListener', (name, listener) => {
    if (!pageListeners.has(name)) pageListeners.set(name, new Set());
    pageListeners.get(name).add(listener);
  });
  set('removeEventListener', (name, listener) => pageListeners.get(name)?.delete(listener));
  set("performance", { now: () => now });
  if (fixedClock) {
    const OriginalDate = Date;
    set("Date", class extends OriginalDate {
      constructor(...args) { super(...(args.length ? args : [1800000000000 + now])); }
      static now() { return 1800000000000 + now; }
    });
  }
  if (controlledTimers) {
    set("setTimeout", (callback, delay) => { const id = ++timer; timers.set(id, { callback, due: now + delay }); return id; });
    set("clearTimeout", id => timers.delete(id));
  }
  if (libraryFixture) {
    set('setInterval', callback => { const id = ++timer; intervals.set(id, callback); return id; });
    set('clearInterval', id => intervals.delete(id));
  }
  set("window", { setInterval: () => ++timer, clearInterval() {}, setTimeout, clearTimeout,
    requestAnimationFrame(callback) { const id = ++timer; rafs.set(id, callback); return id; },
    cancelAnimationFrame(id) { rafs.delete(id); }, addEventListener() {}, removeEventListener() {} });
  set("document", { documentElement: { classList: { toggle() {}, remove() {} } },
    querySelector: () => null, addEventListener() {}, removeEventListener() {}, fullscreenElement: null });
  const json = (value) => ({ ok: true, status: 200, json: async () => value,
    body: { getReader() { let read = false; return {
      async read() { if (read) return { done: true }; read = true; return { done: false, value: new TextEncoder().encode(JSON.stringify(value)) }; },
      async cancel() {}, releaseLock() {}
    }; } } });
  const waitForResponse = (pending, signal) => {
    signal?.addEventListener("abort", () => pending.reject(Object.assign(new Error("Artificial request aborted"), { name: "AbortError" })), { once: true });
    return pending.promise;
  };
  set("fetch", (url, options = {}) => {
    httpRequests.push({url,method:options.method || 'GET'});
    if (url.endsWith('/api/research/expert-criterion/source-readiness')) return Promise.resolve(json({schema:'expert_source_readiness/1.0.0',context_seconds:10,stride_seconds:10,model_readiness:'not_checked',inference_executed:false,status:'blocked',blockers:[{code:'adc_calibration_unverified'}]}));
    if (libraryFixture && url.endsWith('/api/replay/library/page')) return Promise.resolve(json(artificialLibraryPage(JSON.parse(options.body))));
    if (libraryFixture && url.endsWith('/api/inference/demo/capabilities')) return Promise.resolve(json({ available: false, reason: 'ARTIFICIAL CPU fixture; no model' }));
    if (libraryFixture && url.includes('/api/research/expert-criterion/')) {
      const route = url.split('/api/research/expert-criterion')[1], body = options.body ? JSON.parse(options.body) : null;
      const item = { route, method: options.method || 'GET', body, keepalive: options.keepalive }; expertRequests.push(item);
      if (route === '/prepare') return Promise.resolve(json({ state: 'READY', policy: artificialExpertPolicy }));
      if (route === '/sessions') {
        expertSession = { session_id: `artificial-app-${expertRequests.length}`, status: 'ACTIVE', scope: body.scope };
        if (holdExpertStart) {
          const pending = deferred(); Object.assign(item, pending, { started: { state: 'ACTIVE', session: expertSession, policy: artificialExpertPolicy } });
          return pending.promise;
        }
        return Promise.resolve(json({ state: 'ACTIVE', session: expertSession, policy: artificialExpertPolicy }));
      }
      if (route.endsWith('/windows')) {
        const result = artificialExpertResponse(body, expertSession);
        if (holdExpertWindow) { const pending = deferred(); Object.assign(item, pending, { result }); return pending.promise; }
        return Promise.resolve(json(result));
      }
      const stopped = { session: { session_id: route.split('/')[2], status: options.method === 'DELETE' ? 'STOPPED' : 'COMPLETED' } };
      if (holdExpertStop && options.method === 'DELETE') {
        const pending = deferred(); Object.assign(item, pending, { stopped }); return pending.promise;
      }
      return Promise.resolve(json(stopped));
    }
    if (url.endsWith("/api/inference/capabilities")) return Promise.resolve(json({ contract_version: "ecg_signal_inference/1.0.0",
      // These historical integration cases deliberately use the simulator;
      // production defaults to V3, whose cold-start behavior has its own tests.
      service_version: "issue142/1.0.0", status: "operational", default_model_id: v3Fixture ? viewV3Model.id : fixtureModel.id,
      models: [v3Fixture ? viewV3Model : fixtureModel, ...(comparisonActive ? [{ ...comparisonFixture.model, loaded: comparisonLoaded, available: comparisonLoaded }] : [])] }));
    if (v3Fixture && /\/api\/inference\/session\/(start|stop)$/.test(url)) {
      const body = JSON.parse(options.body), item = { url, body }; v3Requests.push(item);
      const start = url.endsWith('/start');
      const result = start ? { model: viewV3Model, session: { session_id: String(v3Requests.length).padStart(32, '0'), status: 'ACTIVE',
        scope: { ...body.scope, max_windows: Math.ceil((body.scope.end_tick - body.scope.start_tick) / body.scope.ticks_per_second / 10),
          expires_at_unix_ms: Date.now() + 86400000, purpose: 'manual_demo' }, member_forwards: 0 } }
        : { session: { session_id: body.session_id, status: 'STOPPED' } };
      if (start ? holdV3Start : holdV3Stop) { const pending = deferred(); Object.assign(item, pending, { result }); return pending.promise; }
      return Promise.resolve(json(result));
    }
    if (url.endsWith("/api/inference/equivalence/status")) return Promise.resolve(json(comparisonActive
      ? { ...comparisonFixture, sources: [], activated: true } : { activated: false, descriptor: null, campaign: { status: "NOT_PREPARED" }, sources: [] }));
    if (comparisonFixture && url.endsWith("/api/inference/equivalence/start")) {
      comparisonActive = true; comparisonRequests.push({ path: url, body: JSON.parse(options.body) });
      return Promise.resolve(json({ ...comparisonFixture, activated: true }));
    }
    if (comparisonFixture && url.endsWith("/api/inference/model/load")) {
      comparisonLoaded = true; comparisonRequests.push({ path: url, body: JSON.parse(options.body) });
      return Promise.resolve(json({ ...comparisonFixture, activated: true }));
    }
    if (url.endsWith("/api/captures")) return Promise.resolve(response(""));
    if (url.includes("/api/replay/examples/")) {
      if (!holdExample) return Promise.resolve(json(capturePayload && url.endsWith("/artificial-capture") ? capturePayload : referencePayload()));
      const pending = deferred(); exampleRequests.push({ ...pending, signal: options.signal }); return waitForResponse(pending, options.signal);
    }
    if (url.includes("/api/replay/development/")) {
      const record = url.split("/").at(-1);
      if (!holdDevelopment) return Promise.resolve(json(developmentPayload(record)));
      const pending = deferred(); developmentRequests.push({ ...pending, record, signal: options.signal });
      return waitForResponse(pending, options.signal);
    }
    if (url.endsWith("/api/inference/windows")) {
      const request = JSON.parse(options.body), pending = deferred();
      const item = { ...pending, request, signal: options.signal }; requests.push(item);
      if (!holdInference) pending.resolve(json(v3Fixture ? artificialV3Response(request) : inferenceResponse(request)));
      return waitForResponse(pending, options.signal);
    }
    assert.match(url, /\/api\/captures\/subjects\//);
    const pending = deferred(); captureRequests.push({ ...pending, signal: options.signal }); return waitForResponse(pending, options.signal);
  });
  set(KEY, { current: null, liveOptions: null, stream: { sampleBufferRef: { current: [] }, sampleCount: 2,
    lastSample: null, analyticalState: {}, monitorStats: { receivedCount: 2, lastReceivedAt: null }, connection: {}, clearSamples() {} } });
  return { requests, exampleRequests, captureRequests, developmentRequests, comparisonRequests, httpRequests, expertRequests, v3Requests, json, timers,
    resourceCounts: () => ({ frames: rafs.size, intervals: intervals.size, pagehide: pageListeners.get('pagehide')?.size || 0,
      pageshow: pageListeners.get('pageshow')?.size || 0 }),
    pageEvent(name) { for (const listener of [...(pageListeners.get(name) || [])]) listener({ type: name }); },
    pageListenerCount(name) { return pageListeners.get(name)?.size || 0; },
    expire() { for (const [id, item] of [...timers]) if (item.due <= now) { timers.delete(id); item.callback(); } },
    frame(milliseconds) { now += milliseconds; const callbacks = [...rafs.values()]; rafs.clear(); for (const callback of callbacks) callback(now); for (const callback of [...intervals.values()]) callback(); },
    restore() { for (const [name, descriptor] of saved) {
      if (descriptor) Object.defineProperty(globalThis, name, descriptor); else delete globalThis[name];
    } }
  };
}

async function settle(app) {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
  app.flush();
}
const inference = (app) => app.props("InferencePanel").inference;
const transport = (app) => app.props("DataSourceControls");
async function readyReference(app) {
  await settle(app); app.clickMode("replay");
  app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
  await app.props("ReplaySourceControls").onLoadExample("reference-mode-fixture"); await settle(app);
  assert.equal(transport(app).replayState.status, "ready");
}
const expertPanel = app => app.props('ExpertCriterionPanel');
const expertState = () => globalThis[KEY].expert;
function assertNoDeviceCommittee(app) {
  assert.equal(app.components('ExpertCriterionPanel').length, 0);
  assert.equal(app.props('TechnicalPanel').expertCriterion, null);
  assert.deepEqual(app.props('InferencePanel').criterionRows, []);
  assert.equal(globalThis[KEY].liveOptions.onExpertWindow, undefined);
}
async function readyLibrary(app, id = '203', channel = 0) {
  await settle(app); app.clickMode('replay');
  app.props('ReplaySourceControls').onSourceChange('reference'); await settle(app);
  assert.equal((await app.props('ReplaySourceControls').onLoadLibrary(libraryRecord(id), channel)).status, 'loaded');
  await settle(app);
  assert.equal(expertPanel(app).visibleSourceRef, `mitbih_original/1.0.0/${id}`);
  assert.equal(transport(app).replayState.currentTimeMs, 0);
}
async function oneExpertResult(fake, app) {
  await settle(app); await settle(app);
  assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, 0);
  transport(app).onPlay(); app.flush(); await settle(app); await settle(app);
  for (let second = 0; second < 10; second++) { advance(fake, app, 1000); await settle(app); }
  assert.equal(expertPanel(app).criterion.rows.length, 1);
  assert.equal(expertPanel(app).criterion.rows[0].result.decision, 'N');
  assert.equal(expertPanel(app).criterion.rows[0].result.execution.checkpoint_forwards, 0);
}
test('E5 final pagehide closes the exact committee session with a small keepalive STOP only', async () => {
  const fake = platform({ libraryFixture: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); await oneExpertResult(fake, app);
    const id = expertPanel(app).criterion.session.session_id;
    const replay = transport(app).replayState.status;
    fake.pageEvent('pagehide'); await settle(app); await settle(app);
    const stops = fake.expertRequests.filter(item => item.method === 'DELETE');
    assert.equal(stops.length, 1); assert.equal(stops[0].route, `/sessions/${id}`);
    assert.deepEqual(stops[0].body, { reason: 'closed' }); assert.equal(stops[0].keepalive, true);
    assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, 1,
      'the departing document cannot auto-start a replacement session');
    assert.equal(transport(app).replayState.status, replay, 'committee STOP does not pause the transport');
    assert.ok(fake.expertRequests.filter(item => item.method !== 'DELETE').every(item => item.keepalive === false),
      'signal windows and model preparation must not outlive the page');
  } finally { app.unmount(); fake.restore(); }
});
test('E5 final repeated pagehide and unmount share pending exact-ID STOP and retire the listener', async () => {
  const fake = platform({ libraryFixture: true, holdExpertStop: true }), app = hookHarness(App);
  let unmounted = false;
  try {
    await readyLibrary(app); await oneExpertResult(fake, app);
    fake.pageEvent('pagehide'); await settle(app);
    const stop = fake.expertRequests.find(item => item.method === 'DELETE'); assert.ok(stop);
    fake.pageEvent('pagehide'); app.unmount(); unmounted = true;
    assert.equal(fake.pageListenerCount('pagehide'), 0);
    stop.resolve(fake.json(stop.stopped)); for (let i = 0; i < 30; i++) await Promise.resolve();
    assert.equal(fake.expertRequests.filter(item => item.method === 'DELETE').length, 1);
    assert.equal(app.updatesAfterUnmount, 0);
  } finally { if (!unmounted) app.unmount(); fake.restore(); }
});
test('E5 final pagehide without an admitted committee session sends no expert requests', async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await settle(app); fake.pageEvent('pagehide'); await settle(app);
    assert.equal(fake.expertRequests.length, 0); assertNoDeviceCommittee(app);
  } finally { app.unmount(); fake.restore(); }
});
test('E5-C correction App null-to-null mode changes retire context; repeated active mode and capture tab are no-ops', async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await settle(app);
    const original = expertState();
    assertNoDeviceCommittee(app);
    app.clickMode('live'); await settle(app);
    assert.equal(expertState().resetGeneration, original.resetGeneration);
    app.clickMode('replay'); await settle(app);
    const replay = expertState();
    assertNoDeviceCommittee(app);
    assert.ok(replay.resetGeneration > original.resetGeneration);
    app.clickMode('replay'); app.props('ReplaySourceControls').onSourceChange('capture'); await settle(app);
    assert.equal(expertState().resetGeneration, replay.resetGeneration);
    app.clickMode('live'); await settle(app);
    assertNoDeviceCommittee(app);
    assert.ok(expertState().resetGeneration > replay.resetGeneration);
    assert.equal(fake.httpRequests.some(item => item.url.includes('/expert-criterion/')), false);
  } finally { app.unmount(); fake.restore(); }
});
test('E5-C correction App 203 to 108 and channel replacement reset the actual committee and compatibility', async () => {
  const fake = platform({ libraryFixture: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); assert.equal(expertPanel(app).sourceCompatible, true);
    await oneExpertResult(fake, app);
    const original = expertPanel(app), calls = fake.expertRequests.length;
    app.clickMode('replay'); app.props('ReplaySourceControls').onSourceChange('reference'); await settle(app);
    assert.deepEqual(expertPanel(app).criterion, original.criterion);
    assert.equal(fake.expertRequests.length, calls, 'same-tab selections do not even stop the session');
    assert.equal((await app.props('ReplaySourceControls').onLoadLibrary(libraryRecord('108'), 0)).status, 'loaded'); await settle(app);
    const replacement = expertPanel(app);
    assert.equal(replacement.sourceCompatible, true); assert.equal(replacement.visibleSourceIdentity.record_id, '108');
    assert.notEqual(replacement.visibleSourceKey, original.visibleSourceKey);
    assert.ok(replacement.criterion.resetGeneration > original.criterion.resetGeneration);
    assert.deepEqual(replacement.criterion.rows, []); assert.equal(replacement.criterion.session, null);
    assert.equal(fake.expertRequests.filter(item => item.method === 'DELETE').length, 1);
    assert.equal((await app.props('ReplaySourceControls').onLoadLibrary(libraryRecord('108'), 1)).status, 'loaded'); await settle(app);
    assert.equal(expertPanel(app).sourceCompatible, false);
    assert.notEqual(expertPanel(app).visibleSourceKey, replacement.visibleSourceKey);
    assert.ok(expertPanel(app).criterion.resetGeneration > replacement.criterion.resetGeneration);
    assert.equal(await expertPanel(app).onStart(), false); await settle(app);
    assert.equal(fake.expertRequests.filter(item => item.route === '/prepare').length, 2, 'only the two eligible selected records prepare models');
    assert.equal(fake.expertRequests.filter(item => item.route.endsWith('/windows')).length, 1, 'all source changes remain manual');
  } finally { app.unmount(); fake.restore(); }
});
test('E5-C correction App pause preserves source history despite producer execution change; seek and restart retire it', async () => {
  const fake = platform({ libraryFixture: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); await oneExpertResult(fake, app);
    const original = expertPanel(app);
    transport(app).onPause(); await settle(app);
    const paused = expertPanel(app);
    assert.equal(transport(app).replayState.status, 'paused');
    assert.notEqual(paused.visibleSourceIdentity.execution_id, original.visibleSourceIdentity.execution_id);
    assert.equal(paused.visibleSourceKey, original.visibleSourceKey);
    assert.equal(paused.criterion.resetGeneration, original.criterion.resetGeneration);
    assert.deepEqual(paused.criterion.rows, original.criterion.rows);
    assert.ok(['STOPPED', 'PREPARING', 'READY'].includes(paused.criterion.state));
    transport(app).onSeek(1); await settle(app);
    const sought = expertPanel(app);
    assert.ok(sought.criterion.resetGeneration > paused.criterion.resetGeneration);
    assert.deepEqual(sought.criterion.rows, []); assert.equal(sought.criterion.session, null);
    assert.ok(transport(app).replayState.currentTimeMs > 10000);
    transport(app).onRestart(); await settle(app);
    assert.ok(expertPanel(app).criterion.resetGeneration > sought.criterion.resetGeneration);
    assert.equal(transport(app).replayState.currentTimeMs, 0);
    assert.deepEqual(expertPanel(app).criterion.rows, []);
    assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, 1);
    assert.equal(fake.expertRequests.filter(item => item.route.endsWith('/windows')).length, 1);
  } finally { app.unmount(); fake.restore(); }
});
for (const target of ['capture', 'live']) test(`E5-D decision B MIT-BIH to ${target} unmounts the card before STOP; return waits for new playback`, async () => {
  const fake = platform({ libraryFixture: true, holdExpertStop: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); await oneExpertResult(fake, app);
    const old = expertPanel(app);
    if (target === 'capture') app.props('ReplaySourceControls').onSourceChange('capture');
    else app.clickMode('live');
    app.flush();
    assertNoDeviceCommittee(app);
    const changed = expertState();
    assert.equal(changed.state, 'STOPPING');
    assert.equal(changed.session, null); assert.deepEqual(changed.rows, []);
    assert.equal(changed.policy, null);
    assert.ok(changed.resetGeneration > old.criterion.resetGeneration);
    await readyLibrary(app);
    assert.equal(expertPanel(app).sourceCompatible, true);
    assert.deepEqual(expertPanel(app).criterion.rows, []); assert.equal(expertPanel(app).criterion.state, 'STOPPING');
    assert.equal(await expertPanel(app).onStart(), false);
    const stops = fake.expertRequests.filter(item => item.method === 'DELETE'); assert.equal(stops.length, 1);
    stops[0].resolve(fake.json(stops[0].stopped)); await settle(app);
    assert.ok(['STOPPED', 'PREPARING', 'READY'].includes(expertPanel(app).criterion.state));
    assert.deepEqual(expertPanel(app).criterion.rows, []);
    assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, 1, 'returning never restarts the old or a new committee');
    assert.equal(fake.expertRequests.filter(item => item.route.endsWith('/windows')).length, 1);
    transport(app).onPlay(); await settle(app); await settle(app);
    assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, 2);
    assert.notEqual(expertPanel(app).criterion.session.session_id, old.criterion.session.session_id);
    assert.deepEqual(expertPanel(app).criterion.rows, []);
  } finally { app.unmount(); fake.restore(); }
});
for (const target of ['capture', 'live']) test(`E5-D decision B manual STOP survives MIT-BIH → ${target} → MIT-BIH`, async () => {
  const fake = platform({ libraryFixture: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); await oneExpertResult(fake, app);
    await expertPanel(app).automation.stop(); await settle(app);
    const starts = fake.expertRequests.filter(item => item.route === '/sessions').length;
    if (target === 'capture') app.props('ReplaySourceControls').onSourceChange('capture');
    else app.clickMode('live');
    await settle(app); assertNoDeviceCommittee(app);
    await readyLibrary(app); transport(app).onPlay(); await settle(app); await settle(app);
    assert.equal(expertPanel(app).automation.manualSuspended, true);
    assert.deepEqual(expertPanel(app).criterion.rows, []);
    assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, starts);
    expertPanel(app).automation.resume(); await settle(app); await settle(app); await settle(app);
    assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, starts + 1);
  } finally { app.unmount(); fake.restore(); }
});
test('E5-D decision B CSV playback through EOF cannot prepare the committee or expose hidden dialogs', async () => {
  const fake = platform(), app = hookHarness(App);
  const csv = 'value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n' +
    Array.from({length: 4401}, (_, i) => `${450 + i % 41},${i * 5},${i},A0,unknown,200`).join('\n');
  try {
    await settle(app); app.clickMode('replay'); await settle(app);
    await transport(app).onLoadCsv({name:'ARTIFICIAL-decision-B.csv',text:async()=>csv});await settle(app);
    transport(app).onPlay();await settle(app);
    advance(fake,app,23000);await settle(app);
    assert.equal(transport(app).replayState.status,'finished');
    assertNoDeviceCommittee(app);
    assert.equal(fake.httpRequests.filter(item=>item.url.includes('/expert-criterion/')).length,0);
    assert.equal(app.props('StatusPanel').libraryActive,false);
    assert.ok(inference(app));
  } finally { app.unmount();fake.restore(); }
});
test('automatic App prepares selected MIT-BIH without START; play, pause, manual latch and source replacement', async () => {
  const fake = platform({ libraryFixture: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); await settle(app); await settle(app);
    assert.equal(expertPanel(app).criterion.state, 'READY');
    assert.equal(fake.expertRequests.filter(x => x.route === '/sessions').length, 0);
    await oneExpertResult(fake, app);
    transport(app).onPause(); await settle(app); await settle(app);
    const old = fake.expertRequests.filter(x => x.route === '/sessions').length;
    transport(app).onPlay(); await settle(app); await settle(app);
    assert.equal(fake.expertRequests.filter(x => x.route === '/sessions').length, old + 1);
    await expertPanel(app).automation.stop(); await settle(app);
    assert.equal(expertPanel(app).automation.manualSuspended, true);
    transport(app).onPause(); await settle(app); transport(app).onPlay(); await settle(app);
    for (let i = 0; i < 5; i++) { advance(fake, app, 1000); await settle(app); }
    assert.equal(fake.expertRequests.filter(x => x.route === '/sessions').length, old + 1);
    await app.props('ReplaySourceControls').onLoadLibrary(libraryRecord('108'), 0); await settle(app);
    transport(app).onPlay(); await settle(app); await settle(app);
    assert.equal(expertPanel(app).automation.manualSuspended, true);
    assert.equal(fake.expertRequests.filter(x => x.route === '/sessions').length, old + 1);
    expertPanel(app).automation.resume(); await settle(app); await settle(app); await settle(app);
    assert.equal(fake.expertRequests.filter(x => x.route === '/sessions').length, old + 2);
  } finally { app.unmount(); fake.restore(); }
});
test('E5-C correction App replacing CSV and seeking/restarting capture reset context even with null committee source', async () => {
  const fake = platform(), app = hookHarness(App);
  const csv = 'value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n400,0,0,A0,unknown,200\n401,5,1,A0,unknown,200\n402,10,2,A0,unknown,200';
  try {
    await settle(app); app.clickMode('replay'); await settle(app);
    let generation = expertState().resetGeneration;
    await transport(app).onLoadCsv(null); await settle(app);
    assert.equal(expertState().resetGeneration, generation, 'cancelled picker is not a source change');
    for (const name of ['artificial-first.csv', 'artificial-second.csv']) {
      await transport(app).onLoadCsv({ name, text: async () => csv }); await settle(app);
      assert.equal(transport(app).replayState.status, 'ready'); assert.equal(transport(app).replayState.fileName, name);
      assertNoDeviceCommittee(app);
      assert.ok(expertState().resetGeneration > generation); generation = expertState().resetGeneration;
    }
    transport(app).onSeek(50); await settle(app);
    assert.ok(expertState().resetGeneration > generation); generation = expertState().resetGeneration;
    transport(app).onRestart(); await settle(app);
    assert.ok(expertState().resetGeneration > generation);
    assert.equal(fake.httpRequests.some(item => item.url.includes('/expert-criterion/')), false);
    assertNoDeviceCommittee(app);
  } finally { app.unmount(); fake.restore(); }
});
test('E5-C UX production source choice scopes FC visibility to the MIT-BIH library and resets on source/mode change', async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await settle(app);
    assert.equal(app.props('StatusPanel').libraryActive, false);
    app.clickMode('replay'); await settle(app);
    assert.equal(app.props('StatusPanel').libraryActive, false);
    app.props('ReplaySourceControls').onSourceChange('reference'); await settle(app);
    assert.equal(app.props('StatusPanel').libraryActive, false, 'reference examples are not library records');
    // Deliberately unavailable fixture: entering the library does not invent FC
    // even when the selected record cannot load. The browser also checks a real archived source.
    await app.props('ReplaySourceControls').onLoadLibrary({ authorized: false }, 0); await settle(app);
    assert.equal(app.props('StatusPanel').libraryActive, true);
    app.props('ReplaySourceControls').onSourceChange('capture'); await settle(app);
    assert.equal(app.props('StatusPanel').libraryActive, false);
    app.clickMode('live'); await settle(app);
    assert.equal(app.props('StatusPanel').libraryActive, false);
    assertNoDeviceCommittee(app);
    assert.equal(fake.httpRequests.filter(x => /expert-criterion.*(?:prepare|sessions)/.test(x.url)).length, 0);
  } finally { app.unmount(); fake.restore(); }
});
for (const mode of ['live','replay']) test(`E5-D decision B ${mode} has no committee card, callback or HTTP; V3 and FC remain`, async()=>{
  const fake=platform(),app=hookHarness(App);
  try{
    await settle(app);if(mode==='replay'){app.clickMode('replay');await settle(app);}
    const before=JSON.stringify({state:inference(app).state,transport:mode==='replay'?transport(app).replayState:null,fc:app.props('StatusPanel').pulseEstimate});
    const calls=fake.httpRequests.length;
    assertNoDeviceCommittee(app);await settle(app);
    assert.ok(['IDLE','STOPPED'].includes(expertState().state));
    assert.equal(fake.httpRequests.length,calls);
    assert.equal(JSON.stringify({state:inference(app).state,transport:mode==='replay'?transport(app).replayState:null,fc:app.props('StatusPanel').pulseEstimate}),before);
    assert.equal(app.props('InferencePanel').onOpenCommitteeArchive,undefined);
    assert.equal(typeof app.props('TechnicalPanel').onOpenCommitteeArchive,'function');
  }finally{app.unmount();fake.restore();}
});
function advance(fake, app, milliseconds) { fake.frame(milliseconds); app.flush(); }

function changeOperationalView(app, view) {
  app.props('OperationalViewNav').onViewChange(view); app.flush();
  assert.equal(app.props('OperationalViewNav').view, view);
  assert.equal(app.value.attributes['data-operational-view'], view);
}
function operationalSnapshot(app) {
  const status = app.props('StatusPanel'), monitor = app.props('EcgMonitor');
  const criterion = expertState(), panel = app.components('InferencePanel')[0], service = app.props('TechnicalPanel').inference;
  return structuredClone({ replay: app.components('DataSourceControls')[0]?.replayState,
    inference: service.state, temporalPolicyRef: service.temporalPolicyRef,
    analytical: app.props('TechnicalPanel').analyticalState, peaks: monitor.peaks, intervals: monitor.intervals,
    pulseEstimate: status.pulseEstimate, presentationContext: status.presentationContext,
    sampleCount: monitor.sampleCount, lastSample: monitor.lastSample, frozen: monitor.visualizationPaused,
    source: [app.props('AppHeader').mode, app.components('ReplaySourceControls')[0]?.sourceKind],
    criterion: { state: criterion.state, session: criterion.session, rows: criterion.rows,
      resetGeneration: criterion.resetGeneration, busy: criterion.busy },
    automatic: panel?.automation ? { manualSuspended: panel.automation.manualSuspended, phase: panel.automation.phase } : null });
}
function assertViewCyclePreservesOperation(app, fake) {
  const before = operationalSnapshot(app), buffer = app.props('EcgMonitor').sampleBufferRef;
  const samples = structuredClone(buffer.current), requests = fake.httpRequests.length, resources = fake.resourceCounts();
  const names = ['EcgMonitor', 'StatusPanel', app.components('InferencePanel').length ? 'InferencePanel' : 'LibraryRhythmPanel',
    ...(app.components('ExpertCriterionPanel').length ? ['ExpertCriterionPanel'] : [])];
  const positions = names.map(name => app.componentPosition(name));
  for (const view of ['focus', 'review', 'monitor', 'review', 'focus', 'monitor']) {
    changeOperationalView(app, view);
    assert.deepEqual(operationalSnapshot(app), before, `${view} preserves the operational snapshot`);
    assert.equal(app.props('EcgMonitor').sampleBufferRef, buffer, 'the original buffer ref remains mounted');
    assert.deepEqual(buffer.current, samples, 'layout cannot edit, filter or evict RAW samples');
    assert.deepEqual(names.map(name => app.componentPosition(name)), positions,
      'component types, keys and parent paths stay stable (CPU element-tree evidence, not React DOM)');
    assert.equal(fake.httpRequests.length, requests, 'a view change performs no operational HTTP');
    assert.deepEqual(fake.resourceCounts(), resources, 'a view change creates no additional producer timer or listener');
  }
}

test('E7 view navigation has exactly three named buttons, current state, keyboard wrap and modifier protection', () => {
  const fake = platform(), app = hookHarness(App);
  try {
    let selected = 'monitor'; const changed = [], focused = [];
    const render = () => {
      globalThis[KEY].current = { jsx: (type, attributes, ...children) => ({ type, attributes, children }) };
      const tree = OperationalViewNav({ view: selected, onViewChange: view => { selected = view; changed.push(view); } });
      const nodes = node => Array.isArray(node) ? node.flatMap(nodes)
        : node && typeof node === 'object' ? [node, ...nodes(node.children)] : [];
      return nodes(tree).filter(node => node.type === 'button');
    };
    assert.deepEqual(render().map(node => [node.attributes['data-view-id'], node.children[1].children[0]]),
      [['monitor', 'Monitor'], ['focus', 'Panorámica'], ['review', 'Revisión']]);
    for (const [key, expected] of [['ArrowLeft', 'review'], ['ArrowRight', 'monitor'], ['End', 'review'], ['Home', 'monitor'], ['ArrowRight', 'focus']]) {
      const active = render().filter(node => node.attributes['aria-pressed']); assert.equal(active.length, 1);
      let prevented = false;
      active[0].attributes.onKeyDown({ key, preventDefault() { prevented = true; }, currentTarget: { parentElement: {
        querySelector(selector) { return { focus: () => focused.push(selector) }; }
      } } });
      assert.equal(selected, expected); assert.equal(prevented, true);
      assert.equal(focused.at(-1), `[data-view-id="${expected}"]`);
    }
    const count = changed.length;
    for (const properties of [{ key: 'Tab' }, { key: 'ArrowLeft', ctrlKey: true }, { key: 'Home', metaKey: true }, { key: 'End', altKey: true }])
      render()[1].attributes.onKeyDown({ ...properties, preventDefault() { assert.fail('modified navigation must not be trapped'); } });
    assert.equal(changed.length, count);
    render()[2].attributes.onClick(); assert.equal(selected, 'review');
  } finally { app.unmount(); fake.restore(); }
});

test('la recuperación de la recepción se presenta en Monitor, Panorámica y Revisión', async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await settle(app);
    const stream = globalThis[KEY].stream;
    stream.sampleCount = 20;
    stream.connection = { websocketConnected: true, mqttConnected: true };
    stream.monitorStats = { bufferCount: 20, receivedCount: 20, lastReceivedAt: Date.now(), liveBacklog: true };
    app.flush();
    for (const view of ['monitor', 'focus', 'review']) {
      changeOperationalView(app, view);
      assert.equal(app.props('AppHeader').runtimeState.shortLabel, 'RECUPERANDO');
      assert.equal(app.props('LiveSourceBar').runtimeState.label, 'Recuperando el directo');
    }
    stream.monitorStats = { ...stream.monitorStats, liveBacklog: false };
    app.flush();
    assert.equal(app.props('AppHeader').runtimeState.shortLabel, 'DIRECTO');
  } finally { app.unmount(); fake.restore(); }
});

test('E7 header renders one view switch immediately before Directo/Replay and preserves its actions', async () => {
  const fake = platform(), app = hookHarness(App);
  const children = node => (node?.children || []).flat(Infinity).filter(child => child && typeof child === 'object');
  const nodes = node => [node, ...children(node).flatMap(nodes)];
  try {
    await settle(app);
    const screen = { async requestFullscreen() { document.fullscreenElement = screen; } };
    app.value.attributes.ref.current = screen;
    document.exitFullscreen = async () => { document.fullscreenElement = null; };
    for (const view of ['monitor', 'focus', 'review']) {
      changeOperationalView(app, view);
      const slot = app.props('AppHeader').viewNavigation;
      assert.equal(slot?.type?.fixtureName, 'OperationalViewNav', 'the navigation is passed through the header slot');
      const header = app.renderHeader(), all = nodes(header);
      assert.equal(all.filter(node => node.type?.fixtureName === 'OperationalViewNav').length, 1,
        'the real header renders the slot exactly once');
      const source = all.filter(node => node.attributes?.['aria-label'] === 'Fuente de datos');
      assert.equal(source.length, 1, 'the original source group stays distinct from the visual preference');
      assert.ok(all.some(node => {
        const siblings = children(node), index = siblings.indexOf(slot);
        return index >= 0 && siblings[index + 1] === source[0];
      }), 'view navigation immediately precedes the source group in the header DOM order');
      assert.equal(app.props('AppHeader').mode, 'live', 'choosing a view does not switch the source');
      assert.equal(children(source[0]).filter(node => node.type === 'button' && node.attributes['aria-pressed']).length, 1);
      assert.equal(app.props('AppDialog').open, false);
      app.clickHeader('Capturas');
      assert.equal(app.props('AppDialog').open, true);
      assert.equal(app.props('TechnicalPanel').open, false);
      app.props('AppDialog').onClose(); app.flush();

      app.clickHeader('Información técnica');
      assert.equal(app.props('TechnicalPanel').open, true);
      assert.equal(app.props('AppDialog').open, false);
      app.props('TechnicalPanel').onClose(); app.flush();

      await app.clickHeader('Pantalla completa');
      assert.equal(document.fullscreenElement, screen);
      assert.match(app.value.attributes.className, /\bpresentation-mode\b/);
      await app.clickHeader('Salir de pantalla completa');
      assert.equal(document.fullscreenElement, null);
      assert.doesNotMatch(app.value.attributes.className, /\bpresentation-mode\b/);

      app.clickHeader('Modo claro');
      assert.match(app.value.attributes.className, /\blight-theme\b/);
      app.clickHeader('Modo oscuro');
      assert.match(app.value.attributes.className, /\bdark-theme\b/);
    }
    assertViewCyclePreservesOperation(app, fake);
    app.clickMode('replay'); await settle(app);
    assert.equal(app.props('AppHeader').mode, 'replay', 'the real Replay control still changes the source explicitly');
    assert.equal(app.props('OperationalViewNav').view, 'monitor', 'changing source does not choose another layout');
  } finally { app.unmount(); fake.restore(); }
});

for (const state of ['playing', 'paused', 'finished']) test(`E7 all views preserve ${state} Replay, results, source, components and original clock`, async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, state === 'finished' ? 25000 : 12000);
    await settle(app);
    if (state === 'paused') { transport(app).onPause(); await settle(app); }
    transport(app).onSpeedChange(2); app.flush();
    assert.ok(inference(app).state.results.length > 0);
    const position = transport(app).replayState.currentTimeMs;
    assertViewCyclePreservesOperation(app, fake);
    advance(fake, app, 100); await settle(app);
    assert.equal(transport(app).replayState.currentTimeMs, state === 'playing' ? position + 200 : position);
    assert.equal(transport(app).replayState.speed, 2);
  } finally { app.unmount(); fake.restore(); }
});

test('E7 layout changes retain pending model responses; a genuine source change still invalidates them', async () => {
  const fake = platform({ holdInference: true }), app = hookHarness(App);
  try {
    await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, 12000);
    const first = fake.requests[0]; assert.equal(inference(app).state.inFlight, 1);
    assertViewCyclePreservesOperation(app, fake); assert.equal(first.signal.aborted, false);
    first.resolve(fake.json(inferenceResponse(first.request))); await settle(app);
    assert.equal(inference(app).state.results.length, 1);
    assert.equal(inference(app).state.results[0].result.window_ref, first.request.window.window_id);
    advance(fake, app, 9000); await settle(app);
    const late = fake.requests[1]; assert.ok(late); assertViewCyclePreservesOperation(app, fake);
    app.clickMode('live'); await settle(app); assert.equal(late.signal.aborted, true);
    changeOperationalView(app, 'review');
    late.resolve(fake.json(inferenceResponse(late.request))); await settle(app);
    assert.equal(inference(app).state.results.length, 0); assertNoDeviceCommittee(app);
  } finally { app.unmount(); fake.restore(); }
});

test('E7 V3 START and STOP promises retain exact session identity and manual suspension across all views', async () => {
  const fake = platform({ libraryFixture: true, v3Fixture: true, holdV3Start: true, holdV3Stop: true, holdInference: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); transport(app).onPlay(); app.flush(); await settle(app);
    for (let i = 0; i < 12; i++) { advance(fake, app, 1000); await settle(app); }
    assert.equal(inference(app).state.v3Session.status, 'STARTING');
    assert.equal(fake.v3Requests.length, 1); assert.equal(fake.requests.length, 0);
    assertViewCyclePreservesOperation(app, fake);
    const start = fake.v3Requests[0]; start.resolve(fake.json(start.result)); await settle(app); await settle(app);
    assert.equal(fake.requests.length, 1); assert.equal(inference(app).state.v3Session.status, 'ACTIVE');
    assertViewCyclePreservesOperation(app, fake);
    const pending = fake.requests[0]; pending.resolve(fake.json(artificialV3Response(pending.request)));
    await settle(app); await settle(app);
    assert.equal(inference(app).state.results[0].result.predicted_class, 'AFIB');
    const history = structuredClone(inference(app).state.results), id = inference(app).state.v3Session.session.session_id;
    void app.props('InferencePanel').automation.stop(); await settle(app);
    assert.equal(inference(app).state.v3StopPending, true);
    assert.equal(fake.v3Requests.length, 2); assert.equal(fake.v3Requests[1].body.session_id, id);
    assertViewCyclePreservesOperation(app, fake);
    fake.v3Requests[1].resolve(fake.json(fake.v3Requests[1].result)); await settle(app); await settle(app);
    assert.equal(inference(app).state.v3StopPending, false);
    assert.equal(app.props('InferencePanel').automation.manualSuspended, true);
    assertViewCyclePreservesOperation(app, fake);
    advance(fake, app, 1000); await settle(app);
    assert.equal(fake.v3Requests.filter(item => item.url.endsWith('/start')).length, 1);
    assert.deepEqual(inference(app).state.results, history);
    app.props('InferencePanel').automation.resume(); await settle(app);
    for (let i = 0; i < 18; i++) { advance(fake, app, 1000); await settle(app); }
    const starts = fake.v3Requests.filter(item => item.url.endsWith('/start'));
    assert.equal(starts.length, 2, 'only explicit resume may admit one new session');
    assertViewCyclePreservesOperation(app, fake);
    starts[1].resolve(fake.json(starts[1].result)); await settle(app); await settle(app);
    assert.equal(fake.requests.length, 2);
    fake.requests[1].resolve(fake.json(artificialV3Response(fake.requests[1].request))); await settle(app); await settle(app);
    void app.props('InferencePanel').automation.stop(); await settle(app);
    const lastStop = fake.v3Requests.at(-1); lastStop.resolve(fake.json(lastStop.result)); await settle(app); await settle(app);
  } finally { app.unmount(); fake.restore(); }
});

test('E7 committee START, pending window, STOP and explicit resume are independent of presentation', async () => {
  const fake = platform({ libraryFixture: true, holdExpertStart: true, holdExpertStop: true, holdExpertWindow: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); transport(app).onPlay(); await settle(app); await settle(app);
    assert.equal(expertState().state, 'STARTING'); assertViewCyclePreservesOperation(app, fake);
    const start = fake.expertRequests.find(item => item.route === '/sessions'); start.resolve(fake.json(start.started));
    await settle(app); await settle(app);
    for (let i = 0; i < 10; i++) { advance(fake, app, 1000); await settle(app); }
    const window = fake.expertRequests.find(item => item.route.endsWith('/windows')); assert.ok(window);
    assert.equal(expertState().busy, true); assertViewCyclePreservesOperation(app, fake);
    window.resolve(fake.json(window.result)); await settle(app); await settle(app);
    const rows = structuredClone(expertState().rows), id = expertState().session.session_id;
    assert.equal(rows.length, 1); assertViewCyclePreservesOperation(app, fake);
    const stopping = expertPanel(app).automation.stop(); await settle(app);
    assert.equal(expertState().state, 'STOPPING'); assertViewCyclePreservesOperation(app, fake);
    const stop = fake.expertRequests.find(item => item.method === 'DELETE');
    assert.equal(stop.route, `/sessions/${id}`); stop.resolve(fake.json(stop.stopped)); await stopping; await settle(app);
    assert.equal(expertPanel(app).automation.manualSuspended, true);
    assert.deepEqual(expertState().rows, rows); assertViewCyclePreservesOperation(app, fake);
    advance(fake, app, 1000); await settle(app);
    assert.equal(fake.expertRequests.filter(item => item.route === '/sessions').length, 1);
    expertPanel(app).automation.resume(); await settle(app); await settle(app);
    const starts = fake.expertRequests.filter(item => item.route === '/sessions'); assert.equal(starts.length, 2);
    starts[1].resolve(fake.json(starts[1].started)); await settle(app); await settle(app);
    assert.equal(expertState().session.session_id, starts[1].started.session.session_id);
    const finalStop = expertPanel(app).automation.stop(); await settle(app);
    const lastStop = fake.expertRequests.filter(item => item.method === 'DELETE').at(-1);
    lastStop.resolve(fake.json(lastStop.stopped)); await finalStop; await settle(app);
  } finally { app.unmount(); fake.restore(); }
});

test('E7 a source seek still retires history while subsequent view changes preserve its new epoch', async () => {
  const fake = platform({ libraryFixture: true }), app = hookHarness(App);
  try {
    await readyLibrary(app); await oneExpertResult(fake, app); assertViewCyclePreservesOperation(app, fake);
    const old = expertState().resetGeneration;
    transport(app).onSeek(10); await settle(app); await settle(app);
    assert.ok(expertState().resetGeneration > old); assert.equal(expertState().rows.length, 0);
    assertViewCyclePreservesOperation(app, fake);
    transport(app).onRestart(); await settle(app); await settle(app);
    assert.equal(transport(app).replayState.currentTimeMs, 0); assertViewCyclePreservesOperation(app, fake);
  } finally { app.unmount(); fake.restore(); }
});

for (const state of ["playing", "paused", "finished"]) {
  test(`#142 App/Header keeps replay ${state} results, generation and transport on active-mode click`, async () => {
    const fake = platform(), app = hookHarness(App);
    try {
      await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, state === "finished" ? 25000 : 12000);
      await settle(app);
      if (state === "paused") { transport(app).onPause(); app.flush(); }
      const before = { replay: transport(app).replayState, inference: inference(app).state };
      assert.ok(before.inference.results.length >= 1);
      app.clickMode("replay");
      assert.deepEqual(inference(app).state, before.inference);
      assert.deepEqual(transport(app).replayState, before.replay);
      advance(fake, app, 16); await settle(app);
      assert.equal(transport(app).replayState.currentTimeMs, state === "playing" ? 12016 : before.replay.currentTimeMs);
      assert.equal(inference(app).state.generation, before.inference.generation);
    } finally { app.unmount(); fake.restore(); }
  });
}

test("#142 App/Header preserves a pending prediction and its original binding on active Replay click", async () => {
  const fake = platform({ holdInference: true }), app = hookHarness(App);
  try {
    await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, 12000);
    assert.equal(fake.requests.length, 1); assert.equal(inference(app).state.inFlight, 1);
    const before = inference(app).state, pending = fake.requests[0];
    app.clickMode("replay");
    assert.equal(pending.signal.aborted, false); assert.deepEqual(inference(app).state, before);
    pending.resolve(fake.json(inferenceResponse(pending.request))); await settle(app);
    assert.equal(inference(app).state.results.length, 1);
    assert.equal(inference(app).state.results[0].result.execution_id, pending.request.window.execution_id);
    assert.equal(inference(app).state.generation, before.generation);
  } finally { app.unmount(); fake.restore(); }
});

test('E5-B archive dialog opening and closing preserves Replay, pending inference and original source binding', async () => {
  const fake = platform({ holdInference: true }), app = hookHarness(App);
  try {
    await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, 12000);
    fake.requests[0].resolve(fake.json(inferenceResponse(fake.requests[0].request))); await settle(app);
    advance(fake, app, 9000); await settle(app);
    const before = structuredClone(inference(app).state), replayBefore = structuredClone(transport(app).replayState), pending = fake.requests[1];
    const stop = inference(app).stopOwnSession, callsBefore = fake.httpRequests.length;
    assert.equal(before.results.length,1,'a retained operational result exists before opening');
    assert.equal(app.props('CommitteeArchiveDialog').open, false);
    app.props('TechnicalPanel').onOpenCommitteeArchive(); app.flush();
    assert.equal(app.props('CommitteeArchiveDialog').open, true);
    assert.deepEqual(inference(app).state, before); assert.deepEqual(transport(app).replayState, replayBefore);
    assert.equal(pending.signal.aborted, false); assert.equal(fake.requests.length, 2);
    assert.equal(fake.httpRequests.length,callsBefore,'opening makes no model load, start or other operational HTTP request');
    assert.equal(inference(app).stopOwnSession,stop,'the operational STOP callback is retained');
    app.props('CommitteeArchiveDialog').onClose(); app.flush();
    assert.equal(app.props('CommitteeArchiveDialog').open, false);
    assert.deepEqual(inference(app).state, before); assert.deepEqual(transport(app).replayState, replayBefore);
    assert.equal(pending.signal.aborted, false); assert.equal(fake.requests.length, 2);
    assert.equal(fake.httpRequests.length,callsBefore,'closing makes no operational HTTP request');
    assert.deepEqual(inference(app).state.results,before.results,'retained history is unchanged');
    inference(app).stopOwnSession('author_stop'); app.flush();
    assert.equal(pending.signal.aborted,true,'explicit STOP remains callable after closing');
    assert.equal(inference(app).state.v3Session.status,'STOPPED');
    assert.deepEqual(inference(app).state.results,before.results,'explicit STOP preserves accepted history');
  } finally { app.unmount(); fake.restore(); }
});

test("#142 App/Header active Replay click preserves a pending artificial example load", async () => {
  const fake = platform({ holdExample: true }), app = hookHarness(App);
  try {
    await settle(app); app.clickMode("replay");
    app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
    const loading = app.props("ReplaySourceControls").onLoadExample("reference-mode-fixture"); app.flush();
    assert.equal(app.props("ReplaySourceControls").loading, true);
    app.clickMode("replay");
    assert.equal(fake.exampleRequests[0].signal.aborted, false);
    assert.equal(app.props("ReplaySourceControls").loading, true);
    fake.exampleRequests[0].resolve(fake.json(referencePayload())); await loading; await settle(app);
    assert.equal(transport(app).replayState.status, "ready");
  } finally { app.unmount(); fake.restore(); }
});

test("#142 App/Header active Directo click retains results, generation and visual pause", async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await settle(app);
    // An ordinary live source remains locally unavailable, through the actual client.
    const { createAnalyticalConsumer } = await import("./analyticalConsumer.js");
    const windows = [], consumer = createAnalyticalConsumer({ onWindow: (window) => windows.push(window) });
    consumer.ingest(referencePayload().fragments[0]);
    globalThis[KEY].liveOptions.onWindow(windows[0]); app.flush();
    app.props("EcgToolbar").onToggleVisualization(); app.flush();
    const before = inference(app).state;
    assert.equal(before.results.length, 1); assert.equal(app.props("EcgToolbar").visualizationPaused, true);
    app.clickMode("live");
    assert.deepEqual(inference(app).state, before);
    assert.equal(app.props("EcgToolbar").visualizationPaused, true);
  } finally { app.unmount(); fake.restore(); }
});

test("#142 App/Header a real mode change invalidates pending inference and pauses Replay", async () => {
  const fake = platform({ holdInference: true }), app = hookHarness(App);
  try {
    await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, 12000);
    const pending = fake.requests[0], generation = inference(app).state.generation;
    app.clickMode("live");
    assert.equal(pending.signal.aborted, true); assert.ok(inference(app).state.generation > generation);
    assert.equal(inference(app).state.results.length, 0);
    pending.resolve(fake.json(inferenceResponse(pending.request))); await settle(app);
    assert.equal(inference(app).state.results.length, 0);
    advance(fake, app, 1000); app.clickMode("replay");
    assert.equal(transport(app).replayState.status, "paused");
    assert.equal(transport(app).replayState.currentTimeMs, 12000);
    assert.equal(inference(app).state.results.some((result) => result.result?.execution_id === pending.request.window.execution_id), false);
  } finally { app.unmount(); fake.restore(); }
});

test("#142 App/Header active Replay click preserves a pending saved-capture CSV load", async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await settle(app); app.clickMode("replay");
    const loading = app.props("CaptureControls").onLoadSavedCapture({ subjectId: "ARTIFICIAL", sessionId: "mode-only" }); app.flush();
    const pending = fake.captureRequests[0];
    assert.equal(app.props("CaptureControls").captureState.loading, true);
    app.clickMode("replay");
    assert.equal(app.props("CaptureControls").captureState.loading, true);
    pending.resolve(response("value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n400,0,0,A0,unknown,200\n401,5,1,A0,unknown,200\n402,10,2,A0,unknown,200"));
    await loading; await settle(app);
    assert.equal(transport(app).replayState.status, "ready");
    assert.equal(transport(app).replayState.fileName, "ARTIFICIAL_mode-only_samples.csv");
    assert.match(app.props("CaptureControls").captureState.lastAction, /mode-only$/);
  } finally { app.unmount(); fake.restore(); }
});

test("#142 explicit Restart remains destructive while an active Replay click does not reset", async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, 12000); await settle(app);
    const before = inference(app).state;
    app.clickMode("replay");
    assert.deepEqual(inference(app).state, before);
    transport(app).onRestart(); app.flush();
    assert.equal(transport(app).replayState.currentTimeMs, 0);
    assert.equal(transport(app).replayState.status, "ready");
    assert.equal(inference(app).state.results.length, 0);
    assert.ok(inference(app).state.generation > before.generation);
  } finally { app.unmount(); fake.restore(); }
});

test("#142 presentation controls and clear-view preserve numerical input, bindings and results", async () => {
  const fake = platform(), app = hookHarness(App);
  try {
    await readyReference(app); transport(app).onPlay(); app.flush(); advance(fake, app, 12000); await settle(app);
    transport(app).onPause(); app.flush();
    const original = structuredClone({ request: fake.requests[0].request, state: inference(app).state,
      analytical: app.props("InferencePanel").analyticalState, replay: transport(app).replayState });
    assert.equal(fake.requests.length, 1);
    for (const seconds of [5, 8, 10, 20]) { app.props("EcgToolbar").onWindowChange(seconds); app.flush(); }
    for (const scale of ["full", "auto"]) { app.props("EcgToolbar").onScaleModeChange(scale); app.flush(); }
    app.props("EcgToolbar").onToggleGrid(); app.flush();
    app.props("AppHeader").onToggleColorMode(); app.flush();
    app.props("AppHeader").onOpenTechnical(); app.flush();
    app.props("TechnicalPanel").onClose(); app.flush();
    assert.deepEqual(fake.requests[0].request, original.request);
    assert.deepEqual(inference(app).state, original.state);
    assert.deepEqual(app.props("InferencePanel").analyticalState, original.analytical);
    assert.deepEqual(transport(app).replayState, original.replay);
    app.props("EcgToolbar").onClear(); app.flush();
    assert.equal(app.props("EcgMonitor").sampleBufferRef.current.length, 0);
    assert.deepEqual(inference(app).state, original.state);
    assert.deepEqual(app.props("InferencePanel").analyticalState, original.analytical);
    assert.deepEqual(transport(app).replayState, original.replay);
    assert.equal(fake.requests.length, 1, "presentation must not resubmit a window");
    // The next analytical interval still contains exactly the original values.
    transport(app).onPlay(); app.flush(); advance(fake, app, 1000); await settle(app);
    assert.deepEqual(fake.requests[0].request, original.request);
    assert.equal(inference(app).state.generation, original.state.generation);
  } finally { app.unmount(); fake.restore(); }
});

async function numericalReplayTrace(Component) {
  const fake = platform({ fixedClock: true }), app = hookHarness(Component);
  try {
    await readyReference(app);
    transport(app).onPlay(); app.flush(); advance(fake, app, 12000); await settle(app);
    transport(app).onPause(); app.flush();
    const beforeDecoration = structuredClone({ requests: fake.requests.map(item => item.request),
      state: inference(app).state, analytical: app.props("InferencePanel").analyticalState, replay: transport(app).replayState });
    for (const seconds of [5, 8, 10, 20]) { app.props("EcgToolbar").onWindowChange(seconds); app.flush(); }
    for (const scale of ["full", "auto"]) { app.props("EcgToolbar").onScaleModeChange(scale); app.flush(); }
    app.props("EcgToolbar").onToggleGrid(); app.flush();
    app.props("AppHeader").onToggleColorMode(); app.flush();
    await app.props("AppHeader").onTogglePresentation(); app.flush();
    await app.props("AppHeader").onTogglePresentation(); app.flush();
    app.props("AppHeader").onOpenTechnical(); app.flush();
    app.props("TechnicalPanel").onClose(); app.flush();
    app.props("EcgToolbar").onClear(); app.flush();
    assert.equal(app.props("EcgMonitor").sampleBufferRef.current.length, 0);
    assert.deepEqual({ requests: fake.requests.map(item => item.request), state: inference(app).state,
      analytical: app.props("InferencePanel").analyticalState, replay: transport(app).replayState }, beforeDecoration);
    transport(app).onPlay(); app.flush(); advance(fake, app, 13000); await settle(app);
    const atEof = structuredClone({ state: inference(app).state, analytical: app.props("InferencePanel").analyticalState });
    assert.equal(transport(app).replayState.status, "finished");
    assert.equal(atEof.state.results.length, 3);
    transport(app).onSeek(50); app.flush(); await settle(app);
    const afterSeek = structuredClone({ state: inference(app).state, analytical: app.props("InferencePanel").analyticalState });
    app.clickMode("replay");
    assert.deepEqual(inference(app).state, afterSeek.state);
    transport(app).onSeek(100); app.flush(); await settle(app);
    return structuredClone({ beforeDecoration, atEof, afterSeek, finalState: inference(app).state,
      finalAnalytical: app.props("InferencePanel").analyticalState, requests: fake.requests.map(item => item.request) });
  } finally { app.unmount(); fake.restore(); }
}

test("#142 hierarchy visual changes preserve exact original X ticks indices IDs and availability through EOF and seek", async () => {
  const trace = await numericalReplayTrace(App);
  assert.ok(trace.requests.length > 4);
  for (const { window } of trace.requests) {
    assert.equal(window.source_ref, "issue142-mode-artificial:201");
    assert.equal(window.start_tick % 3600, 0);
    assert.equal(window.end_tick - window.start_tick, 3600);
    assert.deepEqual(window.samples.time_ticks, window.samples.source_indices);
    if (window.availability === "ready") {
      assert.equal(window.X.length, 3600);
      assert.deepEqual(window.X, window.samples.values);
      window.X.forEach((value, index) => assert.equal(value, ((window.start_tick + index) % 17) / 17 - 0.5));
    } else {
      assert.equal(window.reason_code, "insufficient_data");
      assert.equal(window.X, null);
      assert.equal(window.end_tick, 10800);
    }
  }
});

test("#142 hierarchy Directo visual freeze preserves incoming ADC and analytical progression at a nonzero clock origin", async () => {
  const fake = platform({ fixedClock: true }), app = hookHarness(App);
  const { createEcgIngestion } = await import("./ecgIngestion.js");
  let ingress;
  try {
    await settle(app);
    const stream = globalThis[KEY].stream, windows = [];
    stream.sampleBufferRef.current = [];
    ingress = createEcgIngestion({ sourceId: "artificial-live-hierarchy", bufferRef: stream.sampleBufferRef,
      onWindow(window) { windows.push(window); globalThis[KEY].liveOptions.onWindow(window); } });
    let received = 0;
    function feed(start, end) {
      const samples = Array.from({ length: end - start }, (_, offset) => {
        const index = start + offset;
        return { type: "ecg_sample", value: 450 + index % 17, sample_index: index, time_ms: 27000 + index * 5,
          source: "A0", lead: "unknown", acquisition_sampling_rate_hz: 200 };
      });
      const result = ingress.ingestMessage({ type: "ecg_batch", device_id: "ARTIFICIAL-HIERARCHY", session_id: "artificial-nonzero-origin", samples });
      received += samples.length;
      stream.sampleCount = received;
      stream.lastSample = stream.sampleBufferRef.current.at(-1);
      stream.analyticalState = result.analysis;
      stream.monitorStats = { receivedCount: received, bufferCount: stream.sampleBufferRef.current.length, lastReceivedAt: Date.now() };
      stream.connection = { websocketConnected: true, mqttConnected: true };
      app.flush();
    }
    feed(0, 1001);
    const before = structuredClone({ visible: app.props("StatusPanel").lastSample,
      pulse: app.props("StatusPanel").pulseEstimate, generation: inference(app).state.generation });
    app.props("EcgToolbar").onToggleVisualization(); app.flush();
    assert.equal(app.props("EcgMonitor").visualizationPaused, true);
    feed(1001, 4201);
    assert.equal(app.props("EcgMonitor").sampleBufferRef.current.length, 4201);
    assert.equal(app.props("StatusPanel").lastSample.sample_index, 4200, "auxiliary ADC remains current while the trace is frozen");
    assert.notDeepEqual(app.props("StatusPanel").lastSample, before.visible);
    assert.deepEqual(app.props("StatusPanel").pulseEstimate, before.pulse);
    assert.equal(app.props("InferencePanel").analyticalState.total_samples_received, 4201);
    assert.equal(inference(app).state.generation, before.generation);
    assert.equal(windows.length, 2); assert.equal(inference(app).state.results.length, 2);
    assert.equal(fake.requests.length, 0, "live ADC is not sent to a model");
    for (const [ordinal, window] of windows.entries()) {
      assert.equal(window.start_tick, 27000 + ordinal * 10000);
      assert.equal(window.end_tick, 37000 + ordinal * 10000);
      assert.equal(window.availability, "ready"); assert.equal(window.expected, null);
      assert.deepEqual(window.samples.time_ticks, Array.from({ length: 2000 }, (_, index) => window.start_tick + index * 5));
      assert.deepEqual(window.samples.source_indices, Array.from({ length: 2000 }, (_, index) => ordinal * 2000 + index));
      assert.deepEqual(window.X, Array.from({ length: 2000 }, (_, index) => 450 + (ordinal * 2000 + index) % 17));
    }
    app.props("EcgToolbar").onToggleVisualization(); app.flush();
    assert.equal(app.props("EcgMonitor").visualizationPaused, false);
    assert.equal(app.props("StatusPanel").lastSample.time_ms, 48000);
    assert.equal(inference(app).state.generation, before.generation);
    assert.equal(fake.requests.length, 0);
  } finally { ingress?.dispose(); app.unmount(); fake.restore(); }
});

// Optional reproducible baseline comparison: normal tests need neither Git
// history nor an evidence output directory. Running this file with the explicit
// ref below executes both App sources in memory against identical producers.
// ISSUE142_BASELINE_REF=3433d21559c6b012482744877923f8e0191e6ad6 node frontend/src/lib/issue142Mode.test.js
if (process.env.ISSUE142_BASELINE_REF) {
  test("#142 hierarchy baseline App versus working App have byte-identical numerical requests and analytical states", async () => {
    const baselineRef = process.env.ISSUE142_BASELINE_REF;
    assert.match(baselineRef, /^[a-f0-9]{40}$/);
    const root = new URL("../../..", import.meta.url).pathname;
    const gitSource = relative => execFileSync("git", ["show", `${baselineRef}:${relative}`], { cwd: root, encoding: "utf8", maxBuffer: 4 * 1024 * 1024 });
    const digest = value => createHash("sha256").update(typeof value === "string" ? value : JSON.stringify(value)).digest("hex");
    const producers = ["hooks/useEcgCapture.js", "hooks/useEcgReplay.js", "hooks/useReferenceReplay.js", "hooks/useInferenceService.js",
      "lib/referenceReplay.js", "lib/ecgIngestion.js", "lib/analyticalConsumer.js", "lib/inferenceClient.js", "lib/ecgCsv.js", "lib/ecgPulse.js"];
    const producerHashes = {};
    for (const file of producers) {
      const relative = `frontend/src/${file}`, current = await readFile(new URL(`../${file}`, import.meta.url), "utf8");
      assert.equal(current, gitSource(relative), `${relative}: this comparison assumes unchanged producers`);
      producerHashes[relative] = digest(current);
    }
    const baselineSource = gitSource("frontend/src/App.jsx");
    const baselineUrl = await productionUrl("../App.jsx", { jsx: true, bindings: appBindings, sourceText: baselineSource });
    const { default: BaselineApp } = await import(baselineUrl);
    const before = await numericalReplayTrace(BaselineApp), after = await numericalReplayTrace(App);
    assert.deepEqual(after, before);
    const path = "/tmp/issue142-hierarchy-review/numerical-before-after.json";
    await mkdir("/tmp/issue142-hierarchy-review", { recursive: true });
    const report = { baseline_ref: baselineRef, evidence: "Artificial CPU App/hook harness; HTTP replies and scheduler simulated; not browser or real inference",
      result: "PASS", before_app_sha256: digest(baselineSource), after_app_sha256: digest(await readFile(new URL("../App.jsx", import.meta.url), "utf8")),
      unchanged_producer_hashes: producerHashes, fixed_epoch_ms: 1800000000000, fixture: "issue142-mode-artificial:201",
      compared: ["full requests", "X", "ticks", "source indices", "window IDs", "availability", "results", "analytical states", "Replay state"],
      request_count: after.requests.length, before_trace_sha256: digest(before), after_trace_sha256: digest(after),
      windows: after.requests.map(request => ({ request_id: request.request_id, execution_id: request.window.execution_id,
        window_id_sha256: digest(request.window.window_id), start_tick: request.window.start_tick, end_tick: request.window.end_tick,
        availability: request.window.availability, reason_code: request.window.reason_code, samples: request.window.samples.values.length,
        X_sha256: digest(request.window.X), ticks_sha256: digest(request.window.samples.time_ticks), indices_sha256: digest(request.window.samples.source_indices) })) };
    await writeFile(path, `${JSON.stringify(report, null, 2)}\n`);
  });
}


function developmentFixture(record = "100") {
  const payload = referencePayload();
  const source = `ARTIFICIAL-DEVELOPMENT-CONTRACT:${record}`;
  const signal = payload.fragments[0].signal;
  signal.identity = { ...signal.identity, source_id: source, record_id: record };
  signal.signal_epoch_id = `${source}:epoch`; signal.timebase.clock_id = `${source}:clock`;
  signal.samples = Object.fromEntries(Object.entries(signal.samples).map(([key, values]) => [key, values.slice(0, 7201)]));
  payload.fragments[0].reader_state = { data_complete_until_tick: 7201, source_end_tick: 650000, end_of_source: false };
  payload.annotations = { ...payload.annotations, source_id: source, record_id: record,
    signal_epoch_id: signal.signal_epoch_id, clock_id: signal.timebase.clock_id };
  payload.manifest = { artificial: false, clinical_data: true, expires_at: "2100-01-01T00:00:00Z", split: record === "100" ? "train" : "validation", label: `Contract fixture ${record}` };
  payload.visible_scope = { start_tick: 0, end_tick: 7200, ticks_per_second: 360 };
  payload.auxiliary_scope = { start_tick: 7200, end_tick: 7201, purpose: "causal_boundary" };
  return payload;
}
const developmentRecord = record_id => ({ record_id, split: record_id === "100" ? "train" : "validation", start_tick: 0, end_tick: 7200 });

test("#142 App retains real-source metadata, replaces 100 with 203, and never submits a real source to the selected simulator", async () => {
  const fake = platform({ developmentPayload: developmentFixture }), app = hookHarness(App);
  try {
    await settle(app); app.clickMode("replay"); app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
    for (const record of ["100", "203"]) {
      await app.props("ReplaySourceControls").onLoadDevelopment(developmentRecord(record)); await settle(app);
      assert.equal(app.props("ReplaySourceControls").example.manifest.artificial, false);
      assert.equal(app.props("ReplaySourceControls").example.fragments[0].signal.identity.record_id, record);
      assert.equal(inference(app).state.results.length, 0);
      assert.equal(inference(app).modelId, fixtureModel.id, "loading must not change selected engine");
      transport(app).onPlay(); app.flush(); advance(fake, app, 20000); await settle(app);
      assert.equal(transport(app).replayState.durationMs, 20000);
      assert.equal(transport(app).replayState.playedCount, 7200);
      assert.equal(transport(app).replayState.fragmentLimited, true);
      assert.equal(inference(app).state.results.length, 2);
      assert.ok(inference(app).state.results.every(entry => entry.binding.source_ref.endsWith(record)));
      assert.ok(inference(app).state.results.every(entry => entry.result.predicted_class === null));
      assert.equal(fake.requests.length, 0);
      assert.match(app.props("TechnicalPanel").runtimeState.label, /Fragmento autorizado finalizado/);
    }
  } finally { app.unmount(); fake.restore(); }
});

for (const change of ["new-record", "mode", "unmount"]) test(`#142 stale real load is discarded after ${change} without relabelling or fallback`, async () => {
  const fake = platform({ holdDevelopment: true }), app = hookHarness(App);
  let unmounted = false;
  try {
    await settle(app); app.clickMode("replay"); app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
    const first = app.props("ReplaySourceControls").onLoadDevelopment(developmentRecord("100")); app.flush();
    let second;
    if (change === "new-record") { second = app.props("ReplaySourceControls").onLoadDevelopment(developmentRecord("203")); app.flush(); }
    if (change === "mode") app.clickMode("live");
    if (change === "unmount") { app.unmount(); unmounted = true; }
    assert.equal(fake.developmentRequests[0].signal.aborted, true);
    fake.developmentRequests[0].resolve(fake.json(developmentFixture("100")));
    assert.equal((await first).status, "stale");
    if (second) {
      fake.developmentRequests[1].resolve(fake.json(developmentFixture("203")));
      assert.equal((await second).status, "loaded"); await settle(app);
      assert.equal(app.props("ReplaySourceControls").example.fragments[0].signal.identity.record_id, "203");
    }
    assert.equal(fake.exampleRequests.length, 0); assert.equal(fake.requests.length, 0);
  } finally { if (!unmounted) app.unmount(); fake.restore(); }
});

test("#142 malformed HTTP200 real payload yields error without successful load, sample fallback or retained old metadata", async () => {
  const fake = platform({ developmentPayload: () => ({ kind: "reference", fragments: [] }) }), app = hookHarness(App);
  try {
    await settle(app); app.clickMode("replay"); app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
    const outcome = await app.props("ReplaySourceControls").onLoadDevelopment(developmentRecord("100")); await settle(app);
    assert.equal(outcome.status, "error"); assert.equal(transport(app).replayState.status, "error");
    assert.equal(transport(app).replayState.loadedCount, 0); assert.equal(app.props("ReplaySourceControls").example, null);
    assert.equal(fake.requests.length, 0); assert.equal(fake.exampleRequests.length, 0);
  } finally { app.unmount(); fake.restore(); }
});


// Adversarial lifecycle regression: original source/grant metadata below are
// fabricated. This executes App, both Replay hooks and the shared client.
const artificialCapture = () => ({ kind: "capture", manifest: { artificial: true, clinical_data: false, label: "Artificial capture" },
  csv: "value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n" +
    Array.from({ length: 4401 }, (_, i) => `${400 + i % 100},${i * 5},${i},A0,unknown,200`).join("\n") });
function expiringDevelopment(record) {
  const value = developmentFixture(record);
  value.manifest.expires_at = new Date(1800000015000).toISOString();
  return value;
}
async function readyDevelopment(app) {
  await settle(app); app.clickMode("replay"); app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
  await app.props("ReplaySourceControls").onLoadDevelopment(developmentRecord("100")); await settle(app);
}
for (const active of ["capture", "live"]) test(`#142 inactive reference expiry preserves ${active} source, pending request and retained results`, async () => {
  const fake = platform({ fixedClock: true, controlledTimers: true, developmentPayload: expiringDevelopment,
    capturePayload: artificialCapture(), holdInference: true }), app = hookHarness(App);
  try {
    await readyDevelopment(app);
    if (active === "capture") {
      app.props("ReplaySourceControls").onSourceChange("capture"); app.flush();
      await app.props("ReplaySourceControls").onLoadExample("artificial-capture"); await settle(app);
      transport(app).onPlay(); app.flush(); advance(fake, app, 12000); await settle(app);
      assert.equal(fake.requests.length, 1);
    } else { app.clickMode("live"); advance(fake, app, 12000); }
    const before = structuredClone(inference(app).state);
    const source = app.props("InferencePanel").example;
    advance(fake, app, 3000); fake.expire(); await settle(app);
    assert.deepEqual(inference(app).state, before, "hidden reference does not reset or relabel current client");
    assert.deepEqual(app.props("InferencePanel").example, source);
    if (active === "capture") {
      assert.equal(fake.requests[0].signal.aborted, false);
      fake.requests[0].resolve(fake.json(inferenceResponse(fake.requests[0].request))); await settle(app);
      assert.equal(inference(app).state.results.length, 1);
      advance(fake, app, 6000); await settle(app);
      assert.equal(fake.requests.length, 2, "second artificial capture interval retains its registered source proof");
      assert.equal(inference(app).state.results[0].result.status, "available");
    } else assert.equal(fake.requests.length, 0);
    app.clickMode("replay"); app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
    assert.equal(transport(app).replayState.loadedCount, 0);
    assert.equal(app.props("ReplaySourceControls").example, null);
    assert.match(transport(app).replayState.error, /caducado/);
  } finally { app.unmount(); fake.restore(); }
});
for (const status of ["playing", "paused"]) test(`#142 active ${status} reference expiry removes source context and cancels work exactly once`, async () => {
  const fake = platform({ fixedClock: true, controlledTimers: true, developmentPayload: expiringDevelopment }), app = hookHarness(App);
  try {
    await readyDevelopment(app); transport(app).onPlay(); app.flush(); advance(fake, app, 12000); await settle(app);
    if (status === "paused") { transport(app).onPause(); app.flush(); }
    const before = inference(app).state.generation;
    advance(fake, app, 3000); fake.expire(); await settle(app);
    assert.equal(transport(app).replayState.loadedCount, 0); assert.equal(app.props("InferencePanel").example, null);
    assert.equal(inference(app).state.results.length, 0); assert.ok(inference(app).state.generation > before);
    assert.equal(fake.requests.length, 0);
    const after = inference(app).state.generation;
    fake.expire(); await settle(app); assert.equal(inference(app).state.generation, after);
    transport(app).onPlay(); app.flush(); assert.equal(transport(app).replayState.status, "error");
  } finally { app.unmount(); fake.restore(); }
});
test("#142 expiry timer is retired on replacement download and unmount", async () => {
  const fake = platform({ fixedClock: true, controlledTimers: true, developmentPayload: expiringDevelopment, holdExample: true }), app = hookHarness(App);
  let unmounted = false;
  try {
    await readyDevelopment(app); advance(fake, app, 14000);
    const load = app.props("ReplaySourceControls").onLoadExample("reference-mode-fixture"); app.flush();
    assert.equal([...fake.timers.values()].some(item => item.due === 15000), false);
    advance(fake, app, 1000); fake.expire(); await settle(app);
    assert.equal(fake.exampleRequests[0].signal.aborted, false, "old grant does not cancel replacement load");
    assert.equal(app.props("ReplaySourceControls").loading, true);
    app.unmount(); unmounted = true;
    fake.exampleRequests[0].resolve(fake.json(referencePayload())); assert.equal((await load).status, "stale");
    fake.expire(); assert.equal(app.updatesAfterUnmount, 0); assert.equal(fake.requests.length, 0);
  } finally { if (!unmounted) app.unmount(); fake.restore(); }
});
for (const target of ["live", "capture"]) test(`#142 App supplies only active metadata after reference -> ${target} and preserves valid reference on return`, async () => {
  const fake = platform({ developmentPayload: developmentFixture }), app = hookHarness(App);
  try {
    await readyDevelopment(app); transport(app).onPlay(); app.flush(); advance(fake, app, 11000); await settle(app);
    const original = structuredClone(transport(app).replayState);
    if (target === "live") app.clickMode("live");
    else { app.props("ReplaySourceControls").onSourceChange("capture"); app.flush(); }
    for (const name of ["TechnicalPanel", "InferencePanel"]) {
      const props = app.props(name);
      assert.equal(props.example, null); assert.equal(props.referenceProfile, false);
      assert.equal(props.replayState.visibleScope, undefined); assert.equal(props.replayState.auxiliaryScope, undefined);
      assert.equal(props.replayState.fragmentLimited, undefined);
    }
    app.clickMode("replay"); app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
    assert.equal(transport(app).replayState.loadedCount, original.loadedCount);
    assert.equal(transport(app).replayState.currentTimeMs, original.currentTimeMs);
    assert.deepEqual(app.props("TechnicalPanel").replayState.visibleScope, original.visibleScope);
    assert.equal(app.props("TechnicalPanel").example.fragments[0].signal.identity.record_id, "100");
  } finally { app.unmount(); fake.restore(); }
});


test("#142 App comparison preparation and explicit load never forward; campaign sources survive observational status refresh", async () => {
  const fixture = { descriptor: { schema: "issue142_campaign_descriptor/1.0.0", kind: "fixture", authorization_sha256: "9".repeat(64), manifest_sha256: "7".repeat(64) },
    model: { id: "manufactured-fcn", version: "fixture-only", hash: "8".repeat(64), kind: "fixture_fcn", authorized: true },
    campaign: { status: "PENDING", forwards_reserved: 0 }, sources: [referencePayload()] };
  const fake = platform({ comparisonFixture: fixture }), app = hookHarness(App);
  try {
    await settle(app); assert.equal(fake.comparisonRequests.length, 0); assert.equal(fake.requests.length, 0);
    app.clickMode("replay"); app.props("ReplaySourceControls").onSourceChange("reference"); app.flush();
    await inference(app).prepareComparison("artificial"); await settle(app);
    assert.equal(fake.comparisonRequests.length, 1); assert.deepEqual(fake.comparisonRequests[0].body, { mode: "artificial" });
    assert.equal(inference(app).modelId, fixture.model.id); assert.equal(inference(app).comparison.sources.length, 1);
    await inference(app).refresh(); await settle(app); assert.equal(inference(app).comparison.sources.length, 1);
    const outcome = await app.props("InferencePanel").onLoadComparisonSource(inference(app).comparison.sources[0]); await settle(app);
    assert.equal(outcome.status, "loaded"); assert.equal(transport(app).replayState.loadedCount, 9000);
    assert.equal(fake.requests.length, 0); assert.equal(fake.comparisonRequests.length, 1, "opening source does not load weights");
    await inference(app).loadComparisonModel(); await settle(app);
    assert.equal(fake.comparisonRequests.length, 2); assert.deepEqual(fake.comparisonRequests[1].body, { model_id: fixture.model.id });
    assert.equal(fake.requests.length, 0); assert.equal(inference(app).comparison.sources.length, 1);
  } finally { app.unmount(); fake.restore(); }
});

test('#143 F01/F03/V02/V03: productive App controls preserve original FC, RR and analytical identity', async () => {
  const csv = 'value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n' +
    Array.from({ length: 5000 }, (_, i) => `${500+200*Math.exp(-(((i%160-60)/4)**2))},${i*5},${i},A0,unknown,200`).join('\n');
  const fake = platform({ fixedClock: true, capturePayload: { ...artificialCapture(), csv } }), app = hookHarness(App);
  try {
    await settle(app); app.clickMode('replay');
    await app.props('ReplaySourceControls').onLoadExample('artificial-capture'); await settle(app);
    transport(app).onPlay(); app.flush(); advance(fake, app, 12000); await settle(app);
    transport(app).onPause(); app.flush();
    const reading = () => app.props('StatusPanel').pulseEstimate;
    assert.equal(reading().pulseBpm,75); assert.equal(reading().latestRrMs,800);
    const presentationContext = () => app.props('StatusPanel').presentationContext;
    const initialFcContext = presentationContext();
    const state = JSON.stringify(inference(app).state), requests = fake.requests.length;
    const raw = app.props('EcgMonitor').sampleBufferRef.current;
    const range = { lower: 80, upper: 110 };
    app.props('StatusPanel').onSaveFcReference(range); app.flush();
    assertViewCyclePreservesOperation(app, fake);
    assertNoDeviceCommittee(app);
    for(const seconds of [5,8,10,20]) {
      app.props('EcgToolbar').onWindowChange(seconds); app.flush();
      app.props('EcgToolbar').onScaleModeChange('full'); app.flush();
      app.props('AppHeader').onToggleColorMode(); app.flush();
      app.props('EcgToolbar').onToggleFilter(); app.flush();
      assert.equal(reading().pulseBpm,75); assert.equal(reading().latestRrMs,800);
      assert.deepEqual(app.props('StatusPanel').fcReference, range);
      assert.equal(presentationContext(), initialFcContext, 'E3 decoration cannot reset retention');
      assert.equal(JSON.stringify(inference(app).state),state); assert.equal(fake.requests.length,requests);
    }
    assert.equal(app.props('EcgMonitor').sampleBufferRef.current,raw, 'OFF returns identical RAW array');
    app.props('EcgToolbar').onClear(); app.flush(); assert.equal(reading().pulseBpm,75);
    assert.equal(presentationContext(), initialFcContext, 'clear is visual only');
    app.props('EcgToolbar').onToggleFilter(); app.flush(); assert.equal(app.props('EcgMonitor').sampleBufferRef.current.length,0);
    assert.equal(reading().pulseBpm,75);assert.equal(JSON.stringify(inference(app).state),state);
    for(const speed of [.5,1,2]) {transport(app).onSpeedChange(speed); app.flush();assert.equal(reading().pulseBpm,75);
      assert.equal(presentationContext(), initialFcContext);}
    transport(app).onSeek(60); await settle(app); assert.equal(reading().pulseBpm,75);
    assert.notEqual(presentationContext(), initialFcContext, 'same file and FC, new seek execution');
    transport(app).onSeek(10); await settle(app); assert.equal(reading().pulseBpm,null);
    transport(app).onSeek(100); await settle(app); assert.equal(reading().pulseBpm,75);
    assert.deepEqual(app.props('StatusPanel').fcReference, range);
    const eofFcContext = presentationContext();
    transport(app).onRestart(); app.flush(); assert.equal(reading().pulseBpm,null);
    assert.deepEqual(app.props('StatusPanel').fcReference, range);
    assert.notEqual(presentationContext(), eofFcContext, 'restart cannot retain the previous execution');
  } finally { app.unmount(); fake.restore(); }
});

test('#143 F02: productive Directo FC remains current while only the trace is frozen', async () => {
  const fake = platform({ fixedClock: true }), app = hookHarness(App);
  const { createEcgIngestion } = await import('./ecgIngestion.js');
  let ingress;
  try {
    await settle(app);
    const stream = globalThis[KEY].stream;
    ingress = createEcgIngestion({ sourceId: 'artificial-freeze-fc', bufferRef: stream.sampleBufferRef });
    stream.analyticalIngestionRef = { current: ingress };
    function feed(start, end, period, session = 'same-session') {
      for (let k=start;k<end;k+=100) {
        const samples=Array.from({length:Math.min(100,end-k)},(_,j)=>{
          const i=k+j;return {source:'A0',lead:'unknown',acquisition_sampling_rate_hz:200,
            sample_index:i,time_ms:i*5,value:500+200*Math.exp(-(((i%period-60)/4)**2))};
        });
        ingress.ingestMessage({type:'ecg_batch',device_id:'ARTIFICIAL-FC',session_id:session,samples});
      }
      stream.sampleCount=end;stream.lastSample=stream.sampleBufferRef.current.at(-1);
      stream.monitorStats={receivedCount:end,lastReceivedAt:Date.now()};
      stream.connection={websocketConnected:true,mqttConnected:true};app.flush();
    }
    feed(0,2400,160);
    assert.equal(app.props('StatusPanel').pulseEstimate.pulseBpm,75);
    const saveInOriginalSession = app.props('StatusPanel').onSaveFcReference;
    const range = { lower: 70, upper: 110 };
    saveInOriginalSession(range); app.flush();
    assertViewCyclePreservesOperation(app, fake);
    assertNoDeviceCommittee(app);
    const fcContext = app.props('StatusPanel').presentationContext;
    app.props('EcgToolbar').onToggleVisualization();app.flush();
    assert.equal(app.props('EcgMonitor').visualizationPaused,true);
    feed(2400,5000,200);
    assert.equal(app.props('EcgMonitor').visualizationPaused,true);
    assert.equal(app.props('StatusPanel').pulseEstimate.pulseBpm,60);
    assert.equal(app.props('StatusPanel').pulseEstimate.latestRrMs,1000);
    assert.equal(app.props('StatusPanel').lastSample.sample_index,4999);
    assert.equal(app.props('StatusPanel').presentationContext,fcContext, 'freezing only the trace preserves FC context');
    assert.deepEqual(app.props('StatusPanel').fcReference, range);
    assertViewCyclePreservesOperation(app, fake);
    assert.equal(fake.requests.length,0);
    feed(0,2400,160,'next-session');
    assert.deepEqual(app.props('StatusPanel').fcReference, { lower: 60, upper: 100 });
    saveInOriginalSession(range); app.flush();
    assert.deepEqual(app.props('StatusPanel').fcReference, { lower: 60, upper: 100 });
  } finally { ingress?.dispose();app.unmount();fake.restore(); }
});
