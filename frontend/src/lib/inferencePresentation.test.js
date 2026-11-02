import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { transformSync } from "rolldown/utils";
import { sha256Hex } from "./analyticalIdentity.js";
import { OWN_V3_ID } from "./ownV3Contract.js";
import { arrhythmiaEntryKey } from './arrhythmiaOverlay.js';
import { analysisPresentation, expectedPresentation, formatOriginalInterval, intervalPresentation,
  modelPresentation, ownBudgetPresentation, originalEofNote, servicePresentation, sourcePresentation,
  technicalClipboardText, technicalMetadata } from "./inferencePresentation.js";

// Pure projections plus production components rendered on CPU through React
// server rendering. This neither runs a model nor asserts browser interaction.
const models = [
  { id: "fixture-v1", kind: "fixture", authorized: true, label: "Motor técnico de ejemplo", version: "1.0.0", hash: "a".repeat(64) },
  { id: "fcn-wang-seed42", kind: "real", authorized: false, label: "FCN-Wang · modelo real", version: "issue123_fcn_screening_01", hash: "b".repeat(64) }
];
const source = "issue142-artificial-reference-v1/201";
const window = { source_ref: source, signal_epoch_id: `${source}/epoch/0`, clock_id: `${source}/clock/source-index`,
  execution_id: "fixture-execution", window_id: "canonical-window-with-full-identity", start_tick: 3600, end_tick: 7200,
  ticks_per_second: 360, availability: "ready", reason_code: null, temporal_policy_ref: "full-policy-value", window_policy_ref: "full-materialized-policy" };
const example = { kind: "reference", manifest: { artificial: true, clinical_data: false },
  fragments: [{ signal: { identity: { source_id: source } } }] };
function entry(overrides = {}) { return { window: { ...window }, model_id: models[0].id,
  expected: { expected_label: "AFIB", eligible: true, reason: null }, result: { status: "available", predicted_class: "FIXTURE_A", technical_label: "FIXTURE_A", reason_code: null, detail_code: null }, ...overrides }; }
function context(overrides = {}) {
  return { mode: "replay", sourceKind: "reference", referenceProfile: true, example, sampleCount: 100,
    replayState: { loadedCount: 9000 }, analyticalState: { ...window, total_samples_received: 7200 },
    inference: { modelId: models[0].id, serviceState: { status: "ready", capabilities: { models } },
      state: { results: [entry()], generation: 2, pending: 0, inFlight: 0, dropped: 0, discardedHistory: 0 } }, ...overrides };
}
function freeze(value) {
  if (value && typeof value === "object") { Object.values(value).forEach(freeze); Object.freeze(value); }
  return value;
}
async function componentUrl(relativePath) {
  const url = new URL(relativePath, import.meta.url);
  const dialogUrl = relativePath.endsWith("InferencePanel.jsx") ? await componentUrl("../components/AppDialog.jsx") : null;
  const iconsUrl = relativePath.endsWith("AppDialog.jsx") ? await componentUrl("../components/Icons.jsx") : null;
  let code = (await readFile(url, "utf8")).replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) =>
    `from ${JSON.stringify(specifier === "react" ? new URL("../../node_modules/react/index.js", import.meta.url).href : specifier === "./AppDialog" ? dialogUrl : specifier === "./Icons" ? iconsUrl : new URL(specifier, url).href)}`);
  const transformed = transformSync(url.pathname, code, { lang: "jsx", jsx: { runtime: "classic", pragma: "React.createElement", pragmaFrag: "React.Fragment" } });
  assert.deepEqual(transformed.errors, []);
  code = `import React from ${JSON.stringify(new URL("../../node_modules/react/index.js", import.meta.url).href)};\n${transformed.code}`;
  return `data:text/javascript;base64,${Buffer.from(code).toString("base64")}`;
}
const component = async path => import(await componentUrl(path));
const { InferencePanel } = await component("../components/InferencePanel.jsx");

test('accepted AFIB history retains original bounds, score order and location reason without capabilities', () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', class_order: ['N', 'AFIB'], version: 'test-v3' };
  const item = entry({ model_id: model.id, model_version: model.version,
    window: { ...window, channel_ref: 'MLII' }, expected: { expected_label: 'N', eligible: true },
    result: { status: 'available', result_kind: 'model', predicted_class: 'AFIB', scores: [.70, .30] } });
  const ctx = context({ example: null, overlaySelection: { entries: [{ key: arrhythmiaEntryKey(item), candidate: true,
    located: false, reason: 'No se puede situar: falta el reloj original.', reasonCode: 'missing_metadata' }] } });
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } }, state: { results: [item] } };
  const before = JSON.stringify(item);
  let html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const card = html.match(/<li[^>]*class="interval-result"[\s\S]*?<\/li>/)?.[0];
  assert.ok(card);
  assert.match(card, /Posible AFIB/); assert.match(card, /10,00–20,00 s/);
  assert.match(card, /Score AFIB/); assert.match(card, /0,3 · no es una probabilidad clínica calibrada/);
  assert.match(card, /No se puede situar/); assert.match(card, /MLII/);
  ctx.inference.serviceState = { status: 'backend_unavailable', capabilities: null };
  html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Resultado conservado · modelo no disponible/);
  assert.match(html, /Salida aceptada<\/dt><dd>AFIB/); assert.match(html, /No se puede situar/);
  assert.equal(JSON.stringify(item), before);
});

test('v2 exhausted budget is explicit in the real panel, preserving loaded identity and reserved stage balances',()=>{
  const model={id:'own-nafib-multiscale-v2',kind:'own_experimental',authorized:true,loaded:true,available:false,
    load_allowed:false,state:'OWN_V2_BUDGET_EXHAUSTED',label:'Modelo propio v2',budget:{stage:'validation_service',
      consumed:1154,limit:1154,remaining:0,scope:'normal_service_conservative',stages:{archived_device:{remaining:12},browser:{remaining:8}}}};
  const ctx=context();ctx.inference={...ctx.inference,modelId:model.id,serviceState:{status:'ready',capabilities:{models:[model]}},state:{results:[]}};
  const original=JSON.stringify(model),html=renderToStaticMarkup(React.createElement(InferencePanel,ctx));
  assert.match(html,/Cupo v2 agotado/);assert.match(html,/Último saldo confirmado/);assert.match(html,/1154\/1154 operaciones consumidas; 0 disponibles/);
  assert.match(html,/no utiliza los cupos reservados/);assert.equal(JSON.stringify(model),original);
  assert.match(ownBudgetPresentation({...model,budget:{stage:'browser',consumed:4,limit:8,remaining:4,scope:'dedicated_stage'}}),/4\/8 operaciones consumidas; 4 disponibles/);
  for(const state of ['OWN_V2_BUDGET_MISSING','OWN_V2_BUDGET_INVALID','OWN_V2_BUDGET_BUSY'])
    assert.match(ownBudgetPresentation({state}),/bloquead|reservada/);
});
const { InferenceTechnicalDetails } = await component("../components/InferenceTechnicalDetails.jsx");

test("v3 separates operating instructions from preserved evaluation limits without starting analysis", () => {
  const model = { id: OWN_V3_ID, kind: 'own_experimental', authorized: true,
    loaded: true, available: true, decision_policy_id: 'fixture-policy-only',
    decision_policy_sha256: 'c'.repeat(64), service_revision: 'fixture-service-only' };
  const ctx = context({ referenceProfile: false });
  const calls = [];
  ctx.inference = { ...ctx.inference, modelId: model.id,
    serviceState: { status: 'ready', capabilities: { models: [model] } },
    state: { results: [], v3Session: { status: 'IDLE' } },
    loadOwnModel: () => calls.push('load'), stopOwnSession: () => calls.push('stop') };
  ctx.onStartOwnSession = () => calls.push('start');
  const before = JSON.stringify(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const details = html.match(/<details class="inference-analysis-note"><summary>Modelo y límites<\/summary>[\s\S]*?<\/details>/)?.[0];
  assert.ok(details);
  assert.match(details, /28 ventanas anotadas como N/);
  assert.match(details, /20 falsos positivos/);
  assert.match(details, /no constituyen una evaluación independiente de test/);
  assert.match(details, /probabilidad clínica calibrada/);
  assert.match(details, /fixture-policy-only/);
  const operating = html.replace(details, '');
  assert.match(operating, /Modelo preparado/);
  assert.match(operating, /Clasificación experimental N\/AFIB/);
  assert.doesNotMatch(operating, /fixture-policy-only|20 falsos positivos/);
  assert.deepEqual(calls, []);
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 conserved real comparison is explicitly named without claiming a new analysis", () => {
  const item = entry({ model_id: models[1].id, result: { status: "available", predicted_class: "N", detail_code: "conserved_comparison_result" } });
  assert.equal(intervalPresentation(item, { models }).heading, "Resultado conservado de la comprobación");
  item.result.detail_code = "authorized_bounded_comparison";
  assert.equal(intervalPresentation(item, { models }).heading, "Resultado experimental");
});

 test("#142 UX service availability is separate from selected-model permission", () => {
  assert.deepEqual(servicePresentation({ status: "ready" }), { key: "ready", label: "Servicio de análisis disponible", retry: false });
  assert.equal(servicePresentation({ status: "loading" }).label, "Comprobando disponibilidad…");
  for (const status of ["backend_unavailable", "network_error", "timeout"]) assert.equal(servicePresentation({ status }).key, "disconnected");
  for (const status of ["invalid_response", "route_unavailable", "incompatible_service"]) assert.equal(servicePresentation({ status }).key, "error");
  assert.equal(servicePresentation().key, "unchecked");
});

test("#142 UX model authorization comes from capability, never kind", () => {
  assert.equal(modelPresentation({ kind: "real", authorized: true }).permission, "enabled");
  assert.equal(modelPresentation({ kind: "fixture", authorized: false }).permission, "blocked");
  assert.equal(modelPresentation({ kind: "real" }).permission, "unchecked");
  assert.equal(modelPresentation({ kind: "fixture" }).permission, "unchecked");
});

test("#142 UX artificial source with blocked FCN never claims simulator output or switches model", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  const before = JSON.stringify(ctx); freeze(ctx);
  const view = analysisPresentation(ctx);
  assert.match(view.note, /Datos de ejemplo · modelo real no habilitado/);
  assert.doesNotMatch(view.note, /Salida artificial/);
  assert.equal(view.simulatorId, "fixture-v1");
  assert.equal(JSON.stringify(ctx), before);
  assert.equal(analysisPresentation(context()).note, "Prueba de integración: resultados A/B técnicos, sin clasificación clínica.");
});

test("#142 UX explicit simulator action requires recognized reference and enabled capability", () => {
  for (const change of [
    { example: null }, { mode: "live", example: null }, { referenceProfile: false },
    { example: { ...example, manifest: { artificial: true, clinical_data: true } } },
    { example: { ...example, fragments: [] } }
  ]) {
    const ctx = context(change); ctx.inference.modelId = models[1].id;
    assert.equal(analysisPresentation(ctx).simulatorId, null);
  }
  const ctx = context(); ctx.inference.modelId = models[1].id;
  ctx.inference.serviceState.capabilities = { models: [{ ...models[0], authorized: false }, models[1]] };
  assert.equal(analysisPresentation(ctx).simulatorId, null);
});

test("#142 UX no-source and live states do not request Replay in Directo", () => {
  const live = context({ mode: "live", example: null, sampleCount: 0, analyticalState: {} });
  assert.equal(analysisPresentation(live).interval, "Esperando señal del dispositivo");
  assert.equal(sourcePresentation(live).key, "none");
  const empty = context({ example: null, replayState: { loadedCount: 0 } });
  assert.match(analysisPresentation(empty).interval, /Selecciona una captura o una referencia/);
  assert.match(analysisPresentation(empty).interval, /Seleccionar CSV/);
  const capture = context({ referenceProfile: false, example: null });
  assert.match(analysisPresentation(capture).note, /Clasificación no habilitada para estas capturas/);
  assert.equal(sourcePresentation(capture).key, "capture");
});

test("#142 UX pending requests and invalid clock remain explicit", () => {
  const ctx = context(); ctx.inference.state.pending = 1;
  assert.equal(analysisPresentation(ctx).interval, "Esperando el resultado de un intervalo disponible");
  ctx.analyticalState.reason_code = "invalid_data";
  assert.match(analysisPresentation(ctx).interval, /No se puede verificar el tiempo original/);
  ctx.inference.serviceState.status = "loading";
  assert.doesNotMatch(analysisPresentation(ctx).note, /denegado|bloqueado|no habilitado/);
});

test("#142 UX original time rejects missing clock scale, strings, infinities and invalid ticks", () => {
  assert.equal(formatOriginalInterval(window), "10,00–20,00 s");
  for (const patch of [{ ticks_per_second: undefined }, { ticks_per_second: null }, { ticks_per_second: 0 },
    { ticks_per_second: "360" }, { ticks_per_second: Infinity }, { start_tick: NaN }, { start_tick: -1 },
    { end_tick: 3600 }, { end_tick: 7200.5 }]) {
    assert.equal(formatOriginalInterval({ ...window, ...patch }), "Tiempo original no verificable");
  }
});

test("#142 UX expected remains annotation; fictitious labels never become simulator classes", () => {
  const view = intervalPresentation(entry(), { example, models });
  assert.equal(view.expected.text, "AFIB — etiqueta ficticia");
  assert.equal(view.output, "Resultado de prueba A");
  assert.equal(view.outputLabel, "Salida del simulador");
  const b = entry({ result: { status: "available", predicted_class: "FIXTURE_B", technical_label: "FIXTURE_B" } });
  assert.equal(intervalPresentation(b, { example, models }).output, "Resultado de prueba B");
  assert.equal(expectedPresentation({ expected_label: "N" }, false).text, "N · ritmo normal anotado");
  assert.equal(expectedPresentation({ expected_label: "AFIB" }, false).text, "AFIB · fibrilación auricular");
  assert.equal(expectedPresentation(null, false).text, "Sin anotación de referencia");
});

test("#142 UX annotation missing, incomplete, transition and wrong identity remain distinct", () => {
  const reasons = ["no_reference", "incomplete_reference", "incomplete_or_overlapping_reference", "transition_or_outside_target", "reference_identity_mismatch"];
  const texts = reasons.map(reason => expectedPresentation({ expected_label: null, reason }, false).text);
  assert.equal(new Set(texts).size, 5);
  assert.ok(texts.every(text => !/sin arritmia|ritmo normal/i.test(text)));
});

test("#142 UX model blocked, gap, timeout, queue and response mismatch retain availability", () => {
  for (const [reason, detail, expected] of [
    ["inference_error", "model_not_authorized", /modelo pendiente de habilitación/],
    ["gap", "input_not_ready", /faltan datos/],
    ["inference_error", "timeout", /Tiempo de respuesta agotado/],
    ["inference_error", "queue_full", /Cola llena/],
    ["inference_error", "response_identity_mismatch", /Respuesta descartada/]
  ]) {
    const view = intervalPresentation(entry({ model_id: models[1].id, result: { status: "unavailable", reason_code: reason, detail_code: detail } }), { models, example });
    assert.match(view.output, expected); assert.equal(view.kind, "unavailable");
    assert.equal(view.expected.text, "AFIB — etiqueta ficticia");
  }
});

test("#142 UX EOF explanation requires identical original source epoch clock execution and scale", () => {
  const tail = { ...window, start_tick: 7200, end_tick: 10800 };
  const state = { ...window, data_complete_until_tick: 9000, end_of_source: true, window_policy: { ticks_per_second: 360 } };
  assert.equal(originalEofNote(tail, state), "El registro termina a 25,00 s");
  for (const patch of [{ source_ref: "other" }, { signal_epoch_id: "other" }, { clock_id: "other" },
    { execution_id: "other" }, { end_of_source: false }, { window_policy: { ticks_per_second: 1000 } },
    { data_complete_until_tick: 10800 }, { data_complete_until_tick: 7199 }, { data_complete_until_tick: null }]) {
    assert.equal(originalEofNote(tail, { ...state, ...patch }), null);
  }
  assert.equal(originalEofNote({ ...tail, ticks_per_second: undefined }, state), null);
  assert.equal(originalEofNote(tail, { durationMs: 25000, loadedCount: 9000 }), null);
});

test("#142 UX incomplete 20–30 s keeps contract interval with separate observed EOF", () => {
  const tail = entry({ window: { ...window, start_tick: 7200, end_tick: 10800 },
    expected: { expected_label: null, reason: "incomplete_reference" },
    result: { status: "unavailable", reason_code: "insufficient_data", detail_code: "input_not_ready" } });
  const view = intervalPresentation(tail, { example, models,
    analyticalState: { ...window, end_of_source: true, data_complete_until_tick: 9000, window_policy: { ticks_per_second: 360 } } });
  assert.equal(view.interval, "20,00–30,00 s"); assert.equal(view.heading, "Intervalo incompleto");
  assert.equal(view.eof, "El registro termina a 25,00 s"); assert.equal(tail.window.end_tick, 10800);
});

test("#142 UX technical sheet exports bounded safe whitelist, no X paths personal IDs or canonical blobs", () => {
  const ctx = context(); const e = ctx.inference.state.results[0];
  e.window.source_ref = "private-person-123:/home/someone/private.csv";
  e.window.window_id = `window:${JSON.stringify({ personal_id: "private-person-123", X: Array(100).fill(99), path: "/home/someone/private.csv" })}`;
  e.X = [1, 2, 3]; e.token = "secret-token"; e.env = "private-env";
  const rows = technicalMetadata(ctx.inference, ctx.analyticalState);
  const text = technicalClipboardText(rows);
  assert.match(text, /source_fingerprint: sha256:[a-f0-9]{64}/);
  assert.match(text, /model_hash: b|model_hash: a/);
  assert.doesNotMatch(text, /private-person|private.csv|someone|secret-token|private-env|personal_id|\bX\b/);
  assert.equal(rows.find(row => row.key === "window_fingerprint").value, `sha256:${sha256Hex(e.window.window_id)}`);
  assert.ok(text.length <= 4096);
  assert.doesNotMatch(technicalClipboardText([...rows, { key: "secret", value: "secret-token" }]), /secret-token/);
});

test("#142 UX projection cannot mutate signal amplitudes support identity or result order", () => {
  const ctx = context(); ctx.inference.state.results.push(entry({ window: { ...window, start_tick: 0, end_tick: 3600 }, X: [1, 2, 3] }));
  const before = JSON.stringify(ctx); freeze(ctx);
  analysisPresentation(ctx);
  ctx.inference.state.results.forEach(item => intervalPresentation(item, { example, analyticalState: ctx.analyticalState, models }));
  technicalClipboardText(technicalMetadata(ctx.inference, ctx.analyticalState));
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 UX production panel contains readable technical result and no raw JSON or internal issue codes", () => {
  const ctx = context(); const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Resultado de prueba A/); assert.match(html, /AFIB — etiqueta ficticia/);
  assert.doesNotMatch(html, /<pre|JSON|PENDING_SPECIFIC_GO|FREEZE_BLOCKED/);
  assert.doesNotMatch(html, /Predicción: AFIB/);
});

test("#142 UX production panel shows one last arrival and keeps every previous retained interval", () => {
  const ctx = context();
  ctx.inference.state.results = Array.from({ length: 5 }, (_, i) => entry({ window: { ...window, window_id: `window-${i}`, start_tick: i * 3600, end_tick: (i + 1) * 3600 } }));
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [visible, history] = [html.split('<dialog')[0], html.split('<dialog class="app-dialog history-dialog"')[1]];
  assert.equal((visible.match(/class="rhythm-result"/g) || []).length, 1);
  assert.equal((history.match(/class="interval-result"/g) || []).length, 5);
  assert.match(visible, /data-window-id="window-4"/);
  assert.match(history, /Historial de intervalos/);
  assert.match(html, /Por orden de llegada/); assert.equal(JSON.stringify(ctx), before);
});

test("#142 UX selecting explicit simulator invokes model change once; rendering invokes nothing", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  const calls = []; ctx.inference.setModelId = value => calls.push(value); ctx.inference.refresh = () => calls.push("refresh");
  let tree;
  function Capture() { tree = InferencePanel(ctx); return null; }
  renderToStaticMarkup(React.createElement(Capture));
  function visit(node) { if (!node || typeof node !== "object") return null;
    if (node.type === "button" && node.props.children === "Usar simulador con este ejemplo") return node;
    for (const child of React.Children.toArray(node.props?.children)) { const found = visit(child); if (found) return found; }
    return null;
  }
  const button = visit(tree); assert.ok(button); assert.deepEqual(calls, []);
  button.props.onClick(); assert.deepEqual(calls, ["fixture-v1"]);
});

test("#142 UX technical component exposes complete fingerprint metadata and abbreviates only visible value", () => {
  const ctx = context();
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferenceTechnicalDetails, ctx));
  assert.match(html, /data-technical-field="source_fingerprint"/);
  assert.ok(html.includes(`data-technical-value="sha256:${sha256Hex(source)}"`));
  assert.match(html, /Copiar ficha técnica/); assert.doesNotMatch(html, /<pre|canonical-window-with-full-identity/);
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 UX display source cache follows changed provenance CSV and reference identities", () => {
  const payload = { kind: "capture", csv: "value,time_ms\n1,0\n2,5\n", manifest: { artificial: true, clinical_data: false } };
  const ctx = context({ example: payload, referenceProfile: false });
  assert.equal(sourcePresentation(ctx).artificial, true);
  const firstSource = `local-csv-text:sha256:${sha256Hex(payload.csv)}`;
  const captured = entry({ window: { ...window, source_ref: firstSource } });
  assert.equal(intervalPresentation(captured, { example: payload, models }).expected.label, "Referencia de prueba");
  payload.csv += "3,10\n";
  assert.equal(intervalPresentation(captured, { example: payload, models }).expected.label, "Referencia anotada");
  payload.manifest.clinical_data = true;
  assert.equal(sourcePresentation(ctx).artificial, false);
  const changed = structuredClone(example);
  assert.equal(intervalPresentation(entry(), { example: changed, models }).expected.label, "Referencia de prueba");
  changed.fragments[0].signal.identity.source_id = "other-original-source";
  assert.equal(intervalPresentation(entry(), { example: changed, models }).expected.label, "Referencia anotada");
});

test("#142 hierarchy Replay ready with zero played samples is prepared, never accumulating", () => {
  for (const referenceProfile of [false, true]) {
    const ctx = context({ referenceProfile, sampleCount: 0, replayState: { status: "ready", loadedCount: 5000, playedCount: 0, currentTimeMs: 0 },
      analyticalState: { reason_code: "reset", total_samples_received: 0 } });
    ctx.inference.state.results = [];
    assert.equal(analysisPresentation(ctx).interval, `${referenceProfile ? "Referencia" : "Captura"} preparada. Pulsa Reproducir`);
    const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
    assert.doesNotMatch(html, /Acumulando|Reuniendo muestras/);
  }
});

test("#142 hierarchy Replay loading playing paused finished have explicit distinct summaries", () => {
  const ctx = context({ replayState: { status: "loading", loadedCount: 0 }, analyticalState: { reason_code: "warming_up" } });
  ctx.inference.state.results = [];
  assert.equal(analysisPresentation(ctx).interval, "Preparando captura o referencia");
  ctx.replayState = { status: "playing", loadedCount: 5000, playedCount: 100 };
  assert.equal(analysisPresentation(ctx).interval, "Reuniendo muestras para el primer intervalo de 10 s");
  ctx.replayState.status = "paused";
  assert.equal(analysisPresentation(ctx).interval, "Reproducción pausada. Intervalo todavía incompleto");
  ctx.replayState.status = "finished";
  assert.equal(analysisPresentation(ctx).interval, "Reproducción finalizada");
  ctx.analyticalState.reason_code = "insufficient_data";
  assert.equal(analysisPresentation(ctx).interval, "Reproducción finalizada", "terminal state alone is not an incomplete tail");
  ctx.analyticalState.last_window = { availability: "not_ready", reason_code: "insufficient_data" };
  assert.equal(analysisPresentation(ctx).interval, "Reproducción finalizada. El intervalo final está incompleto");
});

test("#142 hierarchy data and load errors precede generic playback or pending messages", () => {
  const ctx = context({ replayState: { status: "playing", loadedCount: 5000 }, analyticalState: { reason_code: "invalid_data" } });
  ctx.inference.state.results = [];
  ctx.inference.state.pending = 1;
  assert.match(analysisPresentation(ctx).interval, /No se puede verificar el tiempo original/);
  ctx.analyticalState.reason_code = "gap";
  assert.match(analysisPresentation(ctx).interval, /faltan datos/);
  ctx.replayState.status = "error"; ctx.replayState.error = "CSV no válido";
  assert.match(analysisPresentation(ctx).interval, /No se pudo preparar/);
  assert.doesNotMatch(analysisPresentation(ctx).interval, /Pulsa Reproducir|Reuniendo muestras/);
});

test("#142 hierarchy old results remain visible with a current invalid clock or paused state", () => {
  const ctx = context({ replayState: { status: "paused", loadedCount: 9000 }, analyticalState: { pending_sample_count: 0 } });
  let html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Reproducción pausada/); assert.doesNotMatch(html, /Intervalo todavía incompleto/);
  assert.match(html, /Resultado de prueba A/);
  ctx.analyticalState.pending_sample_count = 32;
  html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /Intervalo todavía incompleto/);
  ctx.analyticalState.reason_code = "invalid_data";
  html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.match(html, /No se puede verificar el tiempo original/); assert.match(html, /Resultado de prueba A/);
});

test("#142 hierarchy selected name and permission stay outside closed configuration and option text", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main, configuration] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.match(main, /class="inference-model-name">FCN-Wang/);
  assert.match(main, /class="rhythm-state">Pendiente de habilitación/);
  assert.match(configuration, /Configurar análisis/);
  const options = [...configuration.matchAll(/<option[^>]*>(.*?)<\/option>/g)].map(match => match[1]);
  assert.deepEqual(options, ["Simulador de integración", "FCN-Wang"]);
  assert.doesNotMatch(html, /<dialog[^>]*\bopen(?:>|=| )/);
  const before = JSON.stringify(ctx); freeze(ctx);
  renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 hierarchy missing capabilities keep known selected name without granting authorization", () => {
  const ctx = context(); ctx.inference.modelId = models[1].id;
  ctx.inference.serviceState = { status: "backend_unavailable", capabilities: null };
  const view = analysisPresentation(ctx);
  assert.equal(view.model.name, "FCN-Wang"); assert.equal(view.model.permission, "unchecked");
  assert.equal(view.model.permissionLabel, "Permiso sin comprobar");
  assert.equal(view.simulatorId, null);
  assert.match(renderToStaticMarkup(React.createElement(InferencePanel, ctx)), /No se puede conectar/);
});

test("#142 hierarchy latest means arrival, all previous reasons bindings and nonzero times retained", () => {
  const ctx = context();
  const details = ["queue_full", "timeout", "response_identity_mismatch"];
  ctx.inference.state.results = details.map((detail_code, index) => entry({
    window: { ...window, window_id: `original-${index}`, start_tick: (50 - index * 10) * 1000,
      end_tick: (60 - index * 10) * 1000, ticks_per_second: 1000 },
    result: { status: "unavailable", reason_code: "inference_error", detail_code }
  }));
  const before = JSON.stringify(ctx); freeze(ctx);
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [latest, history] = [html.split('<dialog')[0], html.split('<dialog class="app-dialog history-dialog"')[1]];
  assert.match(latest, /30,00–40,00 s/); assert.match(latest, /original-2/);
  assert.doesNotMatch(latest, /original-0|original-1/);
  assert.match(history, /40,00–50,00 s/); assert.match(history, /50,00–60,00 s/);
  assert.match(history, /Tiempo de respuesta agotado/); assert.match(history, /Cola llena/);
  assert.match(latest, /Respuesta descartada/);
  assert.equal(JSON.stringify(ctx), before);
});

test("#142 hierarchy long unknown model name remains complete outside the select and distinct from permission", () => {
  const label = "Modelo experimental de integración con nombre descriptivo largo";
  const ctx = context(); ctx.inference.modelId = "long-model";
  ctx.inference.serviceState.capabilities = { models: [{ id: "long-model", kind: "real", authorized: false, label }] };
  const html = renderToStaticMarkup(React.createElement(InferencePanel, ctx));
  const [main] = html.split('<dialog class="app-dialog analysis-dialog"');
  assert.ok(main.includes(label)); assert.match(main, /Pendiente de habilitación/);
  assert.doesNotMatch(main, /long-model/);
});
