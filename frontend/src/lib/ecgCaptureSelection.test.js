import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transformSync } from "rolldown/utils";
import { deriveEmptyContextDisplay } from "./ecgUiPolicy.js";

// Execute the production App/capture/Replay bodies with fabricated API and
// platform bindings. This scheduler is deliberately not a browser/React DOM
// E2E assertion. No real API, ECG, model or network is used.
const KEY = "__issue141CaptureSelectionFixture";
const dataModule = (source) => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const reactUrl = dataModule(["useRef", "useState", "useMemo", "useCallback", "useEffect", "useLayoutEffect"]
  .map((name) => `export const ${name} = (...args) => globalThis.${KEY}.current.${name}(...args);`).join("\n") +
  '\nexport function Suspense(){}; export function lazy(){function ArchivedDialogFixture(){} ArchivedDialogFixture.fixtureName="CommitteeArchiveDialog";return ArchivedDialogFixture;}');

async function productionUrl(relativePath, { jsx = false, bindings = {} } = {}) {
  const url = new URL(relativePath, import.meta.url);
  let source = await readFile(url, "utf8");
  source = source.replace(/^import\s+["'][^"']+\.css["'];?\s*$/gm, "");
  if (jsx) {
    const transformed = transformSync(url.pathname, source, {
      lang: "jsx", jsx: { runtime: "classic", pragma: "fixtureJsx" }
    });
    assert.deepEqual(transformed.errors, []);
    source = `const fixtureJsx = (...args) => globalThis.${KEY}.current.jsx(...args);\n${transformed.code}`;
  }
  source = source.replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) => {
    if (specifier === "react") return `from ${JSON.stringify(reactUrl)}`;
    if (bindings[specifier]) return `from ${JSON.stringify(bindings[specifier])}`;
    if (specifier.startsWith(".")) {
      if (specifier.startsWith("./components/")) {
        const name = specifier.split("/").at(-1);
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
const expertUrl = await productionUrl("../hooks/useExpertCriterion.js");
const readinessUrl = await productionUrl("../hooks/useExpertSourceReadiness.js");
const automaticUrl = await productionUrl("../hooks/useAutomaticAnalysis.js");
const webSocketUrl = dataModule(`export const useEcgWebSocket = () => globalThis.${KEY}.stream;`);
const appUrl = await productionUrl("../App.jsx", { jsx: true, bindings: {
  "./hooks/useFcReference": await productionUrl("../hooks/useFcReference.js"),
  "./hooks/useEcgCapture": captureUrl, "./hooks/useEcgReplay": replayUrl,
  "./hooks/useEcgWebSocket": webSocketUrl,
  "./hooks/useReferenceReplay": referenceUrl, "./hooks/useInferenceService": inferenceUrl,
  "./hooks/useMitbihLibrary": libraryUrl, "./hooks/useExpertCriterion": expertUrl,
  "./hooks/useExpertSourceReadiness": readinessUrl,
  "./hooks/useAutomaticAnalysis": automaticUrl
} });
const { default: App } = await import(appUrl);
const { useEcgCapture } = await import(captureUrl);
const { CaptureControls } = await import(await productionUrl("../components/CaptureControls.jsx", { jsx: true }));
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
      const visit = (node) => {
        if (Array.isArray(node)) return node.flatMap(visit);
        if (!node || typeof node !== "object") return [];
        return [...(node.type?.fixtureName === name ? [node.attributes] : []), ...visit(node.children)];
      };
      const found = visit(instance.value);
      assert.equal(found.length, 1, `${name} is rendered exactly once`);
      return found[0];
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

function platform({ delayedDigest = false } = {}) {
  const saved = new Map(), requests = [], digests = [], timers = new Map();
  let nextTimer = 1;
  const set = (name, value) => {
    saved.set(name, Object.getOwnPropertyDescriptor(globalThis, name));
    Object.defineProperty(globalThis, name, { value, writable: true, configurable: true });
  };
  const window = {
    setInterval: () => nextTimer++, clearInterval() {},
    setTimeout(callback) { const id = nextTimer++; timers.set(id, callback); return id; },
    clearTimeout(id) { timers.delete(id); },
    requestAnimationFrame: () => nextTimer++, cancelAnimationFrame() {},
    addEventListener() {}, removeEventListener() {}
  };
  set("window", window);
  set("document", {
    documentElement: { classList: { toggle() {}, remove() {} } },
    querySelector: () => null, addEventListener() {}, removeEventListener() {}, fullscreenElement: null
  });
  set("fetch", (url) => {
    if (url.endsWith('/api/research/expert-criterion/source-readiness')) return Promise.resolve(new Response(JSON.stringify({schema:'expert_source_readiness/1.0.0',context_seconds:10,stride_seconds:10,model_readiness:'not_checked',inference_executed:false,status:'blocked',blockers:[{code:'adc_calibration_unverified'}]}), {headers:{'Content-Type':'application/json'}}));
    if (url.endsWith("/api/inference/equivalence/status")) return Promise.resolve({ ok: true, status: 200, json: async () => ({ activated: false, descriptor: null, campaign: { status: "NOT_PREPARED" }, sources: [] }) });
    if (url.endsWith("/api/inference/capabilities")) return Promise.resolve({ ok: true, status: 200,
      json: async () => ({ contract_version: "ecg_signal_inference/1.0.0", service_version: "issue142/1.0.0", status: "operational",
        models: [{ id: "fixture-v1", version: "1.0.0", hash: "a".repeat(64), kind: "fixture" }] }) });
    if (url.endsWith("/api/captures")) return Promise.resolve(response(""));
    assert.match(url, /^http:\/\/localhost:4000\/api\/captures\/subjects\//);
    const pending = deferred(); requests.push({ url, ...pending }); return pending.promise;
  });
  if (delayedDigest) set("crypto", { subtle: { digest() {
    const pending = deferred(); digests.push(pending); return pending.promise;
  } } });
  set(KEY, { current: null, stream: {
    sampleBufferRef: { current: [] }, sampleCount: 0, lastSample: null,
    monitorStats: { receivedCount: 0, lastReceivedAt: null }, connection: {}, clearSamples() {}
  } });
  return { requests, digests,
    pending(sessionId) { return requests.find((request) => request.url.endsWith(`/sessions/${sessionId}/csv`)); },
    restore() {
      for (const [name, descriptor] of saved) {
        if (descriptor) Object.defineProperty(globalThis, name, descriptor);
        else delete globalThis[name];
      }
    }
  };
}

async function settle(harness) {
  // Await production fetch/text/digest continuations; flush only this CPU scheduler.
  for (let i = 0; i < 12; i += 1) await Promise.resolve();
  harness.flush();
}
const csv = "value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n400,0,0,A0,unknown,200\n401,5,1,A0,unknown,200\n402,10,2,A0,unknown,200";
const session = (sessionId) => ({ subjectId: "FABRICATED", sessionId });
function loadSaved(harness, sessionId) { return harness.props("CaptureControls").onLoadSavedCapture(session(sessionId)); }
function mode(harness, name) { harness.props("AppHeader").onModeChange(name); harness.flush(); }

test("App keeps the latest saved selection when B resolves before A", async () => {
  const fake = platform(); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const a = loadSaved(app, "A"), b = loadSaved(app, "B");
    fake.pending("B").resolve(response(csv)); await b; app.flush();
    assert.equal(app.props("DataSourceControls").replayState.fileName, "FABRICATED_B_samples.csv");
    fake.pending("A").resolve(response(csv)); await a; app.flush();
    assert.equal(app.props("DataSourceControls").replayState.fileName, "FABRICATED_B_samples.csv");
    assert.match(app.props("CaptureControls").captureState.lastAction, /\/B$/);
  } finally { app.unmount(); fake.restore(); }
});

test("App ignores a pending capture after a later mode selection", async () => {
  const fake = platform(); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const pending = loadSaved(app, "OLD"); app.flush();
    mode(app, "live");
    fake.pending("OLD").resolve(response(csv)); await pending; app.flush();
    assert.equal(app.props("AppHeader").mode, "live");
    assert.equal(app.props("CaptureControls").captureState.lastAction, null);
    assert.equal(app.props("CaptureControls").captureState.loading, false);
  } finally { app.unmount(); fake.restore(); }
});

test("App local CSV supersedes an earlier pending capture fetch", async () => {
  const fake = platform(); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const pending = loadSaved(app, "OLD"); app.flush();
    await app.props("DataSourceControls").onLoadCsv({ name: "NEW_LOCAL.csv", size: csv.length, text: async () => csv });
    app.flush();
    fake.pending("OLD").resolve(response(csv)); await pending; app.flush();
    assert.equal(app.props("DataSourceControls").replayState.fileName, "NEW_LOCAL.csv");
    assert.equal(app.props("CaptureControls").captureState.lastAction, null);
  } finally { app.unmount(); fake.restore(); }
});

test("capture hook ignores stale success and stale error while the latest load remains pending", async () => {
  const fake = platform(); const capture = hookHarness(useEcgCapture);
  try {
    await settle(capture);
    const a = capture.value.loadSessionCsv(session("A"));
    const b = capture.value.loadSessionCsv(session("B")); capture.flush();
    fake.pending("A").reject(new Error("FABRICATED_OBSOLETE_ERROR")); await a; capture.flush();
    assert.equal(capture.value.captureState.loading, true);
    assert.equal(capture.value.captureState.error, null);
    assert.equal(capture.value.captureState.lastAction, null);
    fake.pending("B").resolve(response(csv)); const downloaded = await b; capture.flush();
    assert.equal(capture.value.captureState.lastAction, null);
    assert.equal(capture.value.captureState.loading, true);
    assert.equal(capture.value.completeSessionLoad(downloaded.requestId, { status: "loaded" }), true);
    capture.flush();
    assert.match(capture.value.captureState.lastAction, /\/B$/);
  } finally { capture.unmount(); fake.restore(); }
});

test("App and capture hook publish no state after unmount with a pending API load", async () => {
  const fake = platform(); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const pending = loadSaved(app, "OLD"); app.flush(); app.unmount();
    fake.pending("OLD").resolve(response(csv)); await pending;
    assert.equal(app.updatesAfterUnmount, 0);
  } finally { fake.restore(); }
});

test("App mode change also invalidates the saved selection during its CSV hash", async () => {
  const fake = platform({ delayedDigest: true }); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const pending = loadSaved(app, "HASH");
    fake.pending("HASH").resolve(response(csv)); await settle(app);
    assert.equal(fake.digests.length, 1);
    mode(app, "live");
    fake.digests[0].resolve(new Uint8Array(32).buffer); await pending; app.flush();
    assert.equal(app.props("AppHeader").mode, "live");
    assert.equal(app.props("CaptureControls").captureState.lastAction, null);
    mode(app, "replay");
    const replay = app.props("DataSourceControls").replayState;
    // A requested name may remain as metadata. It must never become loaded
    // support or a successful state after this selection was invalidated.
    assert.equal(replay.status, "idle");
    assert.equal(replay.loadedCount, 0);
    assert.equal(replay.previewSample, null);
  } finally { app.unmount(); fake.restore(); }
});

test("capture hook preserves the current API error when an older request later succeeds", async () => {
  const fake = platform(); const capture = hookHarness(useEcgCapture);
  try {
    await settle(capture);
    const a = capture.value.loadSessionCsv(session("A"));
    const b = capture.value.loadSessionCsv(session("B"));
    fake.pending("B").reject(new Error("FABRICATED_CURRENT_ERROR"));
    assert.equal(await b, null); capture.flush();
    assert.equal(capture.value.captureState.error, "FABRICATED_CURRENT_ERROR");
    assert.equal(capture.value.captureState.loading, false);
    fake.pending("A").resolve(response(csv));
    assert.equal(await a, null); capture.flush();
    assert.equal(capture.value.captureState.error, "FABRICATED_CURRENT_ERROR");
    assert.equal(capture.value.captureState.lastAction, null);
  } finally { capture.unmount(); fake.restore(); }
});

test("App saved selection supersedes a local file whose text is still pending", async () => {
  const fake = platform(); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const text = deferred();
    const local = app.props("DataSourceControls").onLoadCsv({ name: "OLD_LOCAL.csv", size: csv.length, text: () => text.promise });
    const saved = loadSaved(app, "CURRENT");
    fake.pending("CURRENT").resolve(response(csv)); await saved; app.flush();
    assert.equal(app.props("DataSourceControls").replayState.fileName, "FABRICATED_CURRENT_samples.csv");
    text.resolve(csv); await local; app.flush();
    assert.equal(app.props("DataSourceControls").replayState.fileName, "FABRICATED_CURRENT_samples.csv");
    assert.equal(app.props("DataSourceControls").replayState.loadedCount, 3);
  } finally { app.unmount(); fake.restore(); }
});

test("HTTP 200 with invalid CSV preserves the current mode and reports validation failure without success", async () => {
  const fake = platform(); const app = hookHarness(App);
  try {
    await settle(app);
    const pending = loadSaved(app, "INVALID");
    fake.pending("INVALID").resolve(response("bad_not_csv")); await pending; app.flush();
    const state = app.props("CaptureControls").captureState;
    const replay = app.props("StatusPanel").replayState;
    assert.deepEqual({ mode: app.props("AppHeader").mode, success: state.lastAction,
      loading: state.loading, captureError: state.error, replayStatus: replay.status, replayError: replay.error }, {
      mode: "live", success: null, loading: false,
      captureError: "El CSV debe incluir al menos la columna obligatoria value.",
      replayStatus: "error", replayError: "El CSV debe incluir al menos la columna obligatoria value."
    });
  } finally { app.unmount(); fake.restore(); }
});

test("an HTTP 200 invalid capture cannot leave a prepared acquisition context in Replay", async () => {
  const fake = platform(); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const pending = loadSaved(app, "REJECTED_CONTEXT");
    fake.pending("REJECTED_CONTEXT").resolve(response("bad_not_csv")); await pending; app.flush();
    const props = app.props("StatusPanel");
    assert.equal(props.dataSourceMode, "replay");
    assert.equal(props.replayState.status, "error");
    assert.equal(props.replayState.loadedCount, 0);
    assert.equal(props.replayState.previewSample, null);
    assert.equal(app.props("CaptureControls").captureState.lastAction, null);
    const display = deriveEmptyContextDisplay({ dataSourceMode: props.dataSourceMode,
      fileName: props.replayState.fileName, replayStatus: props.replayState.status });
    assert.equal(display.title, "FABRICATED_REJECTED_CONTEXT_samples.csv");
    assert.equal(display.heading, "Captura no disponible");
    assert.notEqual(display.heading, "Captura preparada");
  } finally { app.unmount(); fake.restore(); }
});

test("a downloaded capture is confirmed only after its current CSV validation and hash complete", async () => {
  const fake = platform({ delayedDigest: true }); const app = hookHarness(App);
  try {
    await settle(app);
    const pending = loadSaved(app, "VALIDATING");
    fake.pending("VALIDATING").resolve(response(csv)); await settle(app);
    assert.equal(fake.digests.length, 1);
    assert.deepEqual({ mode: app.props("AppHeader").mode,
      loading: app.props("CaptureControls").captureState.loading,
      success: app.props("CaptureControls").captureState.lastAction }, {
      mode: "live", loading: true, success: null
    });
    fake.digests[0].resolve(new Uint8Array(32).buffer); await pending; app.flush();
    assert.equal(app.props("AppHeader").mode, "replay");
    assert.equal(app.props("DataSourceControls").replayState.status, "ready");
    assert.match(app.props("CaptureControls").captureState.lastAction, /\/VALIDATING$/);
  } finally { app.unmount(); fake.restore(); }
});

test("a current CSV hash failure preserves the mode and produces only the validation error", async () => {
  const fake = platform({ delayedDigest: true }); const app = hookHarness(App);
  try {
    await settle(app);
    const pending = loadSaved(app, "HASH_ERROR");
    fake.pending("HASH_ERROR").resolve(response(csv)); await settle(app);
    assert.equal(fake.digests.length, 1);
    fake.digests[0].reject(new Error("FABRICATED_HASH_ERROR")); await pending; app.flush();
    assert.equal(app.props("AppHeader").mode, "live");
    assert.equal(app.props("CaptureControls").captureState.lastAction, null);
    assert.equal(app.props("CaptureControls").captureState.error, "FABRICATED_HASH_ERROR");
    assert.equal(app.props("StatusPanel").replayState.status, "error");
    assert.equal(app.props("StatusPanel").replayState.error, "FABRICATED_HASH_ERROR");
  } finally { app.unmount(); fake.restore(); }
});

test("an obsolete saved hash error cannot replace a newer local CSV or publish an error", async () => {
  const fake = platform({ delayedDigest: true }); const app = hookHarness(App);
  try {
    await settle(app); mode(app, "replay");
    const old = loadSaved(app, "OBSOLETE_HASH");
    fake.pending("OBSOLETE_HASH").resolve(response(csv)); await settle(app);
    const local = app.props("DataSourceControls").onLoadCsv({ name: "CURRENT_LOCAL.csv", size: csv.length, text: async () => csv });
    await settle(app); assert.equal(fake.digests.length, 2);
    fake.digests[1].resolve(new Uint8Array(32).buffer); await local; app.flush();
    fake.digests[0].reject(new Error("FABRICATED_OBSOLETE_HASH_ERROR")); await old; app.flush();
    const replay = app.props("DataSourceControls").replayState;
    assert.equal(replay.fileName, "CURRENT_LOCAL.csv");
    assert.equal(replay.status, "ready");
    assert.equal(replay.error, null);
    assert.equal(app.props("CaptureControls").captureState.error, null);
    assert.equal(app.props("CaptureControls").captureState.lastAction, null);
  } finally { app.unmount(); fake.restore(); }
});

test("unmount during capture CSV validation suppresses the eventual hash result and confirmation", async () => {
  const fake = platform({ delayedDigest: true }); const app = hookHarness(App);
  try {
    await settle(app);
    const pending = loadSaved(app, "UNMOUNT_HASH");
    fake.pending("UNMOUNT_HASH").resolve(response(csv)); await settle(app);
    assert.equal(fake.digests.length, 1); app.unmount();
    fake.digests[0].resolve(new Uint8Array(32).buffer); await pending;
    assert.equal(app.updatesAfterUnmount, 0);
  } finally { fake.restore(); }
});

test("CaptureControls preserves the actual parser error in both Directo and Replay", () => {
  const fake = platform();
  try {
    const error = "El CSV debe incluir al menos la columna obligatoria value.";
    for (const mode of ["live", "replay"]) {
      const controls = hookHarness(() => CaptureControls({ mode,
        captureState: { loading: false, error, activeCapture: null, sessions: [], lastAction: null }
      }));
      try {
        const alerts = [];
        const collect = (node) => {
          if (Array.isArray(node)) { node.forEach(collect); return; }
          if (!node || typeof node !== "object") return;
          if (node.type === "p" && node.attributes?.role === "alert") alerts.push(node);
          collect(node.children);
        };
        collect(controls.value);
        assert.equal(alerts.length, 1);
        assert.deepEqual(alerts[0].children, [error]);
        assert.equal(JSON.stringify(alerts).includes("Biblioteca local no disponible"), false);
      } finally { controls.unmount(); }
    }
  } finally { fake.restore(); }
});
