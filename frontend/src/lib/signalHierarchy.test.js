import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transformSync } from "rolldown/utils";
import { buildMonitorStats, INITIAL_MONITOR_STATS, LIVE_PLAYOUT_DELAY_MS } from "./ecgStream.js";
import { parseEcgCsv } from "./ecgCsv.js";
import { FC_COLOR_LEGEND } from "./heartRatePresentation.js";

// Productive JSX/pure presentation, artificial hook/platform doubles. Browser
// geometry/focus evidence is collected separately by the Chrome checks.
const KEY = "__issue142SignalHierarchy";
const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString("base64")}`;
const reactUrl = moduleUrl(`
export const useId=()=>"hierarchy-fixture-file";
export const useState=initial=>[globalThis.${KEY}.initialStates?.length ? globalThis.${KEY}.initialStates.shift() : initial,()=>{}];
export const useRef=initial=>({current:initial});
export const useEffect=effect=>globalThis.${KEY}.effects.push(effect);
export const useMemo=factory=>factory();
`);
// Static markup checks use an immediate, validity-aware snapshot. They do not
// provide cadence/lifecycle evidence; the dedicated retention suites do that.
const retentionUrl = moduleUrl(`
import {resolveFcValidity} from ${JSON.stringify(new URL('./fcVisualRetention.js', import.meta.url).href)};
export function useFcVisualRetention(input, _period, checkedAt){
  globalThis.${KEY}.retentionPeriods.push(_period);
  return {snapshot:resolveFcValidity(input,checkedAt).valid ? input.snapshot : null,checkedAt};
}`);
const elementModule = moduleUrl(`export function AppDialog(props){return {type:"dialog",attributes:props,children:props.children};}
export function FcReferenceDialog(){return null;}
export function FcSoundControl(props){globalThis.${KEY}.soundProps=props;return null;}
export function InferenceTechnicalDetails(){return {type:"section",attributes:{className:"inference-technical-details"},children:["Inference metadata preserved"]};}
export function ExpertTechnicalDetails(){return {type:"section",attributes:{className:"expert-technical-details"},children:["Expert metadata preserved"]};}
export function Icon(){return null;}`);
async function component(name) {
  const url = new URL(`../components/${name}.jsx`, import.meta.url);
  const result = transformSync(url.pathname, await readFile(url, "utf8"), {
    lang: "jsx", jsx: { runtime: "classic", pragma: "fixtureJsx", pragmaFrag: "fixtureFragment" }
  });
  assert.deepEqual(result.errors, []);
  const source = result.code.replace(/from\s+(["'])([^"']+)\1/g, (_match, _quote, specifier) => {
    if (specifier === "react") return `from ${JSON.stringify(reactUrl)}`;
    if (specifier === "../hooks/useFcVisualRetention.js") return `from ${JSON.stringify(retentionUrl)}`;
    if (["./AppDialog", "./FcReferenceDialog", "./FcSoundControl", "./InferenceTechnicalDetails", "./ExpertCriterionDetails.jsx", "./Icons"].includes(specifier)) return `from ${JSON.stringify(elementModule)}`;
    return `from ${JSON.stringify(new URL(specifier.endsWith(".js") ? specifier : `${specifier}.js`, url).href)}`;
  });
  return (await import(moduleUrl(`const fixtureFragment="fragment"; const fixtureJsx=(...args)=>globalThis.${KEY}.jsx(...args);\n${source}`)))[name];
}
const StatusPanel = await component("StatusPanel");
const DataSourceControls = await component("DataSourceControls");
const TechnicalPanel = await component("TechnicalPanel");
const nodes = tree => Array.isArray(tree) ? tree.flatMap(nodes) : tree && typeof tree === "object" ? [tree, ...nodes(tree.children)] : [];
const text = tree => Array.isArray(tree) ? tree.map(text).join(" ") : tree && typeof tree === "object" ? text(tree.children)
  : typeof tree === "string" || typeof tree === "number" ? String(tree) : "";
const visibleText = tree => Array.isArray(tree) ? tree.map(visibleText).join(" ") : tree && typeof tree === "object"
  ? tree.type === "details" && !tree.attributes.open ? visibleText(tree.children.filter(child => child?.type === "summary")) : visibleText(tree.children)
  : typeof tree === "string" || typeof tree === "number" ? String(tree) : "";
const byClass = (tree, name) => nodes(tree).filter(node => node.attributes?.className?.split(" ").includes(name));
const replay = overrides => ({ status: "ready", loadedCount: 4000, playedCount: 0, totalRows: 4001, ignoredRows: 1,
  currentTimeMs: 0, durationMs: 20000, speed: 1, loading: false, fileName: "ARTIFICIAL_LONG_CAPTURE_NAME_1234567890.csv",
  fileSize: 123456, headers: ["sample_index", "time_ms", "value", "session_id"], recognizedFields: ["sample_index", "time_ms", "value", "session_id"],
  warnings: ["1 filas se ignoraron porque value no era numérico."], previewSample: { session_id: "ARTIFICIAL_SESSION", sample_index: 0, time_ms: 9000, time_source: "recorded", value: 500 }, ...overrides });
const stats = overrides => ({ ...INITIAL_MONITOR_STATS, ...overrides });
const connection = { websocketConnected: true, mqttConnected: true, reconnectAttempt: 0, error: null };
const inferenceChild = { type: "section", attributes: { className: "test-inference" }, children: ["Interval inference"] };
function render(Component, props, initialStates = []) {
  const fixture = { effects: [], focus: [], retentionPeriods: [], initialStates: [...initialStates], jsx(type, attributes = {}, ...children) {
    const actual = { ...(attributes || {}), children };
    if (typeof type === "function") return type(actual);
    if (actual.ref && typeof actual.ref === "object") actual.ref.current = {
      focus: options => fixture.focus.push({ action: "focus", id: actual.id, options }),
      scrollIntoView: options => fixture.focus.push({ action: "scroll", id: actual.id, options })
    };
    return { type, attributes: actual, children };
  } };
  globalThis[KEY] = fixture;
  const tree = Component(props);
  delete globalThis[KEY];
  return { tree, ...fixture };
}
const statusProps = overrides => ({ dataSourceMode: "live", connection, monitorStats: stats(), lastSample: null,
  pulseEstimate: null, replayState: replay(), now: 10000, children: inferenceChild, ...overrides });
const technicalProps = overrides => ({ open: true, mode: "replay", runtimeState: { tone: "standby", label: "Preparado", description: "Artificial fixture" },
  connection, monitorStats: stats(), replayState: replay(), analyticalState: { windows_emitted: 0, retained_samples: 0 },
  scaleMode: "full", windowSeconds: 10, visualizationPaused: false, wsUrl: "ws://localhost:4000/ws/ecg", apiUrl: "http://localhost:4000", ...overrides });

test("technical summary separates the active source from optional diagnostics", () => {
  const library = { record: { record_id: "203", channels: [{ name: "V1" }], scope: { start_tick: 3600, end_tick: 7200 } },
    channel: 0, diagnostics: { requests: 1, cachePages: 1, retained: 3600 } };
  const scenarios = [
    { props: { mode: "live", lastSample: { session_id: "LIVE-SESSION", source: "A0", time_ms: 125 } },
      active: ["LIVE-SESSION", "ADC"], inactive: ["ARTIFICIAL_LONG_CAPTURE", "MLII"] },
    { props: { replayState: replay({ warnings: [] }) },
      active: ["ARTIFICIAL_LONG_CAPTURE_NAME_1234567890.csv", "ADC"], inactive: ["LIVE-SESSION", "MLII"] },
    { props: { library, referenceProfile: true, sourceKind: "reference",
      replayState: replay({ fileName: "MIT-BIH original · 203 · V1", warnings: [] }) },
      active: ["203", "V1", "mV"], inactive: ["ARTIFICIAL_LONG_CAPTURE", "MLII", "ADC"] }
  ];
  for (const { props, active, inactive } of scenarios) {
    const { tree } = render(TechnicalPanel, technicalProps({ ...props, inference: {}, expertCriterion: props.library ? { rows: [] } : null,
      analyticalState: { clock_id: "INTERNAL-CLOCK" }, onOpenCommitteeArchive() {} }));
    const visible = visibleText(tree);
    assert.match(visible, /Preparado/);
    assert.match(visible, /Señal/);
    for (const word of active) assert.ok(visible.includes(word), word);
    for (const word of inactive) assert.ok(!visible.includes(word), word);
    const diagnostics = nodes(tree).find(node => node.type === "details" &&
      node.children.some(child => child?.type === "summary" && /Diagnóstico técnico/.test(text(child))));
    assert.ok(diagnostics);
    assert.ok(!diagnostics.attributes.open);
    for (const detail of ["INTERNAL-CLOCK", props.library ? "Expert metadata preserved" : "Inference metadata preserved", "E5-B"]) {
      assert.ok(text(diagnostics).includes(detail), detail);
      assert.ok(!visible.includes(detail), detail);
    }
    assert.doesNotMatch(visible, /localhost|Columnas originales/);
  }
});

test("technical summary reports discontinuities only when the source provides comparable timestamps", () => {
  const examples = [
    ["value,time_ms\n500,0", /Aún no evaluable/],
    ["value\n500\n502\n503", /Aún no evaluable/],
    ["value,time_ms\n500,0\n502,5\n503,10", /Sin saltos detectados/],
    ["value,time_ms\n500,0\n502,5\n503,10\n505,70", /1 discontinuidad detectada/]
  ];
  for (const [csv, expected] of examples) {
    const parsed = parseEcgCsv(csv), samples = parsed.samples;
    const { tree } = render(TechnicalPanel, technicalProps({ lastSample: samples.at(-1),
      monitorStats: buildMonitorStats(samples, samples.length, 0),
      replayState: replay({ status: "paused", loadedCount: samples.length,
        recognizedFields: parsed.recognizedFields, warnings: parsed.warnings }) }));
    assert.match(visibleText(tree), expected);
  }
});

test("failed import shows the failure without identifying a signal from an old preview", () => {
  const state = replay({ status: "error", error: "Falta la columna value", warnings: [] });
  const { tree } = render(TechnicalPanel, technicalProps({ replayState: state }));
  const visible = visibleText(tree);
  assert.match(visible, /Falta la columna value/);
  assert.doesNotMatch(visible, /ARTIFICIAL_SESSION|ADC sin calibrar|Sin saltos detectados/);
});

for (const mode of ['live', 'replay']) test(`decision B: ${mode} technical information explains MIT-BIH scope without committee controls`, () => {
  const { tree } = render(TechnicalPanel, technicalProps({ mode, expertCriterion: null }));
  assert.match(text(tree), /Disponible únicamente en la biblioteca MIT-BIH/);
  assert.match(text(tree), /análisis experimental con el ensemble de CNN en fuentes compatibles/);
  assert.equal(byClass(tree, 'expert-technical-details').length, 0);
  assert.doesNotMatch(text(tree), /Último recibo conservado|Pendiente de calibración del dispositivo/);
});

for (const mode of ['live', 'replay']) for (const valid of [false, true]) {
  test(`E5-C UX FC remains mounted in ${mode} with ${valid ? 'valid estimate' : 'no valid samples'}`, () => {
    const props = statusProps({ dataSourceMode: mode, libraryActive: false,
      monitorStats: stats({ lastReceivedAt: new Date(10000).toISOString() }),
      pulseEstimate: valid ? { pulseBpm: 75, quality: { sufficient: true } } : null });
    const before = structuredClone(props), { tree, retentionPeriods } = render(StatusPanel, props);
    assert.equal(byClass(tree, 'pulse-metric').length, 1);
    assert.equal(byClass(tree, valid ? 'fc-green' : 'fc-neutral').length, 1);
    assert.deepEqual(retentionPeriods, [1000]);
    assert.deepEqual(props, before, 'presentation never changes the physiological inputs');
  });
}
test('E5-C UX original MIT-BIH removes only FC, preserving both analysis children with no placeholder', () => {
  const criterion = { type: 'section', attributes: { className: 'test-experts' }, children: ['Expert criterion'] };
  const { tree } = render(StatusPanel, statusProps({ dataSourceMode: 'replay', referenceProfile: true, libraryActive: true,
    children: [inferenceChild, criterion] }));
  assert.deepEqual(nodes(tree).filter(n => n.type === 'section').map(n => n.attributes.className), ['test-inference', 'test-experts']);
  assert.doesNotMatch(visibleText(tree), /FC estimada|FC no disponible|Experimental|Replay/);
  assert.equal(byClass(tree, 'metrics-panel-library').length, 1);
});
test('E5-C UX reference examples and live mode are not mistaken for the original MIT-BIH library', () => {
  for (const props of [statusProps({ dataSourceMode: 'replay', referenceProfile: true, libraryActive: false }),
    statusProps({ dataSourceMode: 'live', libraryActive: true })]) {
    const { tree } = render(StatusPanel, props);
    assert.equal(byClass(tree, 'pulse-metric').length, 1);
  }
});
test('E5-C UX source transitions restore or remove FC without retained presentation flags', () => {
  const cases = [ ['replay', true, true, 0], ['replay', false, false, 1], ['replay', true, true, 0],
    ['live', false, false, 1], ['replay', false, false, 1] ];
  for (const [dataSourceMode, referenceProfile, libraryActive, count] of cases) {
    const { tree } = render(StatusPanel, statusProps({ dataSourceMode, referenceProfile, libraryActive }));
    assert.equal(byClass(tree, 'pulse-metric').length, count);
    assert.equal(byClass(tree, 'test-inference').length, 1);
  }
});

for (const mode of ["live", "replay"]) test(`hierarchy ${mode}: FC and rhythm precede auxiliaries; peaks move to technical information`, () => {
  const { tree } = render(StatusPanel, statusProps({ dataSourceMode: mode }));
  const sections = nodes(tree).filter(node => node.type === "section").map(node => node.attributes.className);
  assert.deepEqual(sections, ["pulse-metric fc-neutral", "test-inference", "paired-metrics"]);
  assert.equal(byClass(tree, "session-context").length, 0);
  assert.equal(byClass(tree, "inline-technical").length, 0);
  assert.equal(byClass(tree, "peak-details").length, 0);
  assert.match(visibleText(tree), /FC estimada/);
  assert.doesNotMatch(visibleText(tree), /Candidatos de pico|Rango ADC reciente/);
  assert.doesNotMatch(text(tree), /0\s*bpm/);
});

test("MLII has no ADC pulse/RR readings even if old ADC values are supplied", () => {
  const { tree } = render(StatusPanel, statusProps({ referenceProfile: true,
    lastSample: { value: 777 }, monitorStats: stats({ bufferCount: 2000, lastReceivedAt: 10000 }),
    pulseEstimate: { pulseBpm: 72, latestRrMs: 833, peakCount: 5, intervalsUsed: 4 } }));
  assert.equal(byClass(tree, "pulse-metric").length, 1); assert.equal(byClass(tree, "paired-metrics").length, 0);
  assert.doesNotMatch(text(tree), /777|833|72|bpm/);
  assert.match(text(tree), /FC no disponible para este perfil/);
  assert.equal(nodes(tree).filter(node => node.type === "section")[1].attributes.className, "test-inference");
});

test("stale estimate and active technical incident remain visible outside collapsed peak details", () => {
  const { tree } = render(StatusPanel, statusProps({ monitorStats: stats({ bufferCount: 4000, lastReceivedAt: 1 }),
    lastSample: { value: 510 }, pulseEstimate: { pulseBpm: 72, latestRrMs: 833, peakCount: 6, intervalsUsed: 5 },
    connection: { ...connection, error: "Recepción artificial interrumpida" }, now: 10000 }));
  assert.match(visibleText(tree), /Recepción artificial interrumpida/);
  assert.match(visibleText(tree), /Lectura no reciente/);
  assert.doesNotMatch(visibleText(tree), /72|833|0\s*bpm/);
  assert.equal(nodes(tree).find(node => node.attributes?.role === "alert").attributes.role, "alert");
});

test("una FC atrasada queda fechada y fuera de la lectura principal y del aviso en directo", () => {
  function panel(liveBacklog, mode = 'live', now = 10000) {
    return render(StatusPanel, statusProps({ dataSourceMode: mode, now, replayState: replay({ status: 'playing' }),
      onSaveFcReference() {}, monitorStats: stats({ lastReceivedAt: new Date(10000).toISOString(), liveBacklog }),
      lastSample: { time_ms: 5000, time_source: 'recorded', value: 510 },
      pulseEstimate: { pulseBpm: 130, quality: { sufficient: true }, availability: { state: 'available' } } }));
  }
  const delayed = panel(true);
  assert.match(text(byClass(delayed.tree, 'fc-reading')[0]), /—/);
  assert.match(text(byClass(delayed.tree, 'fc-state')[0]), /Recuperando el directo/);
  assert.match(text(byClass(delayed.tree, 'fc-latest')[0]), /FC del lote atrasado.*5 s.*130/);
  assert.equal(delayed.soundProps.monitoring, false);
  const silence = panel(true, 'live', 14000);
  assert.match(text(byClass(silence.tree, 'fc-state')[0]), /Lectura no reciente/);
  assert.doesNotMatch(text(byClass(silence.tree, 'fc-latest')[0]), /130/);
  for (const fresh of [panel(false), panel(true, 'replay')]) {
    assert.match(text(byClass(fresh.tree, 'fc-reading')[0]), /130/);
    assert.match(text(byClass(fresh.tree, 'fc-latest')[0]), /Última estimación/);
    assert.equal(fresh.soundProps.monitoring, true);
  }
});

test("insufficient pulse quality is explained without opening the peak counts", () => {
  const { tree } = render(StatusPanel, statusProps({ dataSourceMode: "replay", monitorStats: stats({ bufferCount: 2000 }),
    lastSample: { value: 510 }, pulseEstimate: { pulseBpm: null, latestRrMs: null, peakCount: 1, intervalsUsed: 0,
      quality: { sufficient: false, reason: "Discontinuidad artificial en la ventana." } } }));
  assert.match(visibleText(tree), /Discontinuidad artificial/);
  assert.equal(byClass(tree, "peak-details").length, 0);
});

test("replay pulse empty states do not imply live reception or running analysis", () => {
  for (const [status, message] of [["ready", /Captura preparada/], ["paused", /Reproducción pausada/],
    ["finished", /Reproducción finalizada/], ["loading", /Preparando la captura/], ["error", /Captura no disponible/]]) {
    const { tree } = render(StatusPanel, statusProps({ dataSourceMode: "replay", replayState: replay({ status }) }));
    assert.match(visibleText(tree), message); assert.doesNotMatch(visibleText(tree), /Esperando señal del dispositivo/);
  }
});

test("Replay footer keeps full name accessible but moves parser statistics to technical information", () => {
  const state = replay(), before = structuredClone(state);
  const { tree } = render(DataSourceControls, { replayState: state });
  assert.doesNotMatch(text(tree), /4000|4001|123456 bytes|Campos reconocidos|Frecuencia temporal|time_ms|sample_index/);
  assert.equal(byClass(tree, "replay-file-details").length, 0);
  const identity = byClass(tree, "replay-file-identity")[0];
  assert.equal(identity.attributes.open, undefined);
  assert.match(nodes(identity).find(node => node.type === "summary").attributes["aria-label"], /ARTIFICIAL_LONG_CAPTURE_NAME_1234567890.csv/);
  assert.match(text(identity), /Nombre completo:/);
  assert.deepEqual(state, before);
});

test("Replay import error/warnings remain visible and only warnings expose their contextual action", () => {
  let opened = 0;
  const { tree } = render(DataSourceControls, { replayState: replay({ error: "CSV artificial inválido." }), onOpenImportDetails: () => { opened += 1; } });
  assert.match(visibleText(tree), /CSV artificial inválido/);
  assert.match(visibleText(tree), /se ignoraron/);
  const button = nodes(tree).find(node => node.type === "button" && node.attributes["aria-label"]?.startsWith("Ver advertencias:"));
  assert.match(button.attributes["aria-label"], /se ignoraron/);
  button.attributes.onClick(); assert.equal(opened, 1);
  const clean = render(DataSourceControls, { replayState: replay({ warnings: [], ignoredRows: 0 }), onOpenImportDetails: () => {} }).tree;
  assert.doesNotMatch(text(clean), /Ver advertencias/);
});

test("CSV drop/input and transport delegate exactly the existing actions", () => {
  const calls = [], input = { name: "ARTIFICIAL.csv" };
  const { tree } = render(DataSourceControls, { replayState: replay({ status: "playing" }),
    onLoadCsv: file => calls.push(["load", file]), onPause: () => calls.push(["pause"]), onPlay: () => calls.push(["play"]),
    onSkip: value => calls.push(["skip", value]), onSeek: value => calls.push(["seek", value]),
    onRestart: () => calls.push(["restart"]), onSpeedChange: value => calls.push(["speed", value]) });
  const file = nodes(tree).find(node => node.type === "input" && node.attributes.type === "file");
  const change = { target: { files: [input], value: "selected" } };
  file.attributes.onChange(change); assert.equal(change.target.value, "");
  byClass(tree, "csv-dropzone")[0].attributes.onDrop({ preventDefault() {}, dataTransfer: { files: [input] } });
  const button = label => nodes(tree).find(node => node.type === "button" && node.attributes["aria-label"] === label);
  button("Pausar reproducción").attributes.onClick(); button("Retroceder 5 segundos").attributes.onClick();
  button("Avanzar 5 segundos").attributes.onClick(); button("Reiniciar replay desde el principio").attributes.onClick();
  nodes(tree).find(node => node.type === "input" && node.attributes.type === "range").attributes.onChange({ target: { value: "25" } });
  nodes(tree).find(node => node.type === "button" && text(node) === "2 ×").attributes.onClick();
  assert.deepEqual(calls, [["load", input], ["load", input], ["pause"], ["skip", -5000], ["skip", 5000], ["restart"], ["seek", 25], ["speed", 2]]);
});

test("technical information retains import/acquisition/transport fields and existing visualization delay", () => {
  const props = technicalProps({ monitorStats: stats({ receivedCount: 20, bufferCount: 20, droppedCount: 3, gapCount: 2,
    maxGapMs: 50, effectiveSamplingRateHz: 198.5, deviceDroppedSamples: 7, acquisitionSamplingRateHz: 200, publishIntervalMs: 100 }),
    lastSample: { time_ms: 9050, sample_index: 10, time_source: "recorded", session_id: "ARTIFICIAL_SESSION",
      max_sample_gap_ms: 55, max_publish_duration_ms: 8 }, replayState: replay({ currentTimeMs: 50 }), inference: {} });
  const before = structuredClone(props), { tree } = render(TechnicalPanel, props), printed = text(tree);
  for (const expected of ["Archivo e importación", "4001", "4000", "123456 bytes", "Columnas originales", "sample_index, time_ms, value, session_id",
    "Adquisición nominal declarada", "198.5 Hz", "Mayor dt dispositivo", "55 ms", "Overflow acumulado dispositivo", "Máximo envío local dispositivo",
    "8 ms", "ADC completa 0–1023", "10 s", "Inference metadata preserved"]) assert.ok(printed.includes(expected), expected);
  assert.doesNotMatch(printed, /Retardo visual objetivo/);
  const live = render(TechnicalPanel, { ...props, mode: "live" }).tree;
  assert.ok(text(live).includes(`${LIVE_PLAYOUT_DELAY_MS} ms`));
  assert.doesNotMatch(visibleText(live), /Retardo visual objetivo/);
  assert.deepEqual(props, before);
  assert.match(printed, /Cálculo y actualización de FC/);
  assert.doesNotMatch(printed, /Cómo se calcula la FC|0,5 s, configurable/);
});

test("capture nonzero original clock and elapsed Replay time remain separate", () => {
  const state = replay({ currentTimeMs: 50, warnings: [], ignoredRows: 0 });
  const { tree } = render(TechnicalPanel, technicalProps({ replayState: state,
    lastSample: { time_ms: 9050, time_source: "recorded", sample_index: 10 } }));
  const pairs = nodes(tree).filter(node => node.attributes?.className === "technical-value");
  const value = label => text(pairs.find(node => node.children.some(child => child.type === "dt" && text(child) === label)));
  assert.match(value("Tiempo original de la muestra"), /9050 ms/);
  assert.match(value("Tiempo transcurrido de reproducción"), /00:00\.1/);
  assert.match(text(render(DataSourceControls, { replayState: state }).tree), /00:00.1/);
  assert.equal(state.currentTimeMs, 50);
});

// Fabricated times exercise the production footer, including its accessible
// clock. No signal, worker or inference is needed for this display regression.
function assertReplayClock(milliseconds, expected) {
  const state = replay({ currentTimeMs: milliseconds, durationMs: milliseconds });
  const before = structuredClone(state);
  const { tree } = render(DataSourceControls, { replayState: state });
  const timeline = byClass(tree, "replay-timeline")[0];
  assert.deepEqual(timeline.children.filter(child => child.type === "span").map(text),
    [expected, expected], `visible clocks at ${milliseconds} ms`);
  assert.equal(nodes(timeline).find(node => node.type === "input").attributes["aria-valuetext"],
    `${expected} de ${expected}`);
  assert.deepEqual(state, before);
}

for (const [boundary, previousMinute, nextMinute] of [[60000, "00", "01"],
  [480000, "07", "08"], [1140000, "18", "19"]]) {
  test(`Replay clock carries rounded tenths across ${boundary} ms without seconds 60`, () => {
    for (const [offset, expected] of [[-51, `${previousMinute}:59.9`],
      [-50, `${nextMinute}:00.0`], [-1, `${nextMinute}:00.0`], [0, `${nextMinute}:00.0`],
      [49, `${nextMinute}:00.0`], [50, `${nextMinute}:00.1`]]) {
      assertReplayClock(boundary + offset, expected);
    }
  });
}

test("Replay clock preserves ordinary formatting and invalid-input fallback", () => {
  for (const [milliseconds, expected] of [[0, "00:00.0"], [49, "00:00.0"], [50, "00:00.1"],
    [12345, "00:12.3"], [451234, "07:31.2"], [1120000, "18:40.0"], [6000000, "100:00.0"],
    [-1, "00:00.0"], [NaN, "00:00.0"], [Infinity, "00:00.0"], [-Infinity, "00:00.0"],
    [undefined, "00:00.0"], [null, "00:00.0"], ["59950", "00:00.0"]]) {
    assertReplayClock(milliseconds, expected);
  }
});

test("Replay clock rounding does not round progress or change transport time", () => {
  const state = replay({ currentTimeMs: 59950, durationMs: 60000, startTimeMs: 0 });
  const before = structuredClone(state), seek = [];
  const { tree } = render(DataSourceControls, { replayState: state, onSeek: value => seek.push(value) });
  const slider = nodes(tree).find(node => node.type === "input" && node.attributes.type === "range");
  assert.equal(slider.attributes.value, 59950 / 60000 * 100);
  assert.ok(slider.attributes.value < 100);
  slider.attributes.onChange({ target: { value: "99.9" } });
  assert.deepEqual(seek, [99.9]);
  assert.deepEqual(state, before);
});

test("rejected/loading Replay never presents unvalidated preview session metadata", () => {
  for (const status of ["loading", "error", "idle"]) {
    const { tree } = render(TechnicalPanel, technicalProps({ replayState: replay({ status }) }));
    assert.doesNotMatch(text(tree), /ARTIFICIAL_SESSION/);
    assert.match(text(tree), /no acredita sus metadatos hasta validarlo/);
  }
});

test("generated and adjusted CSV clocks do not masquerade as their original timestamps", () => {
  for (const [time_source, source_time_ms, expected] of [["generated", null, null], ["adjusted", 8950, 8950]]) {
    const { tree } = render(TechnicalPanel, technicalProps({ lastSample: { time_ms: 9050, source_time_ms, time_source, sample_index: 10 } }));
    const pairs = nodes(tree).filter(node => node.attributes?.className === "technical-value");
    const original = pairs.find(node => node.children.some(child => child.type === "dt" && text(child) === "Tiempo original de la muestra"));
    if (expected === null) assert.equal(original, undefined);
    else { assert.match(text(original), /8950 ms/); assert.doesNotMatch(text(original), /9050/); }
    assert.match(text(tree), /9050 ms/);
    assert.match(text(tree), time_source === "generated" ? /Generado para visualización; sin marca original/ : /Ajustado para visualización/);
    assert.match(text(tree), /no mide frecuencia de recepción por reloj de pared/);
  }
});

test("reference clock metadata remains original without borrowing ADC parser flags", () => {
  const { tree } = render(TechnicalPanel, technicalProps({ referenceProfile: true,
    lastSample: { time_ms: 10000, source_time_ms: 10000, sample_index: 3600 } }));
  assert.match(text(tree), /Tiempo original de la muestra/);
  assert.match(text(tree), /Reloj original de la referencia/);
});

for (const [name, csv, expected, fieldIncluded] of [
  ["declared publication column", "time_ms,value,publish_interval_ms\n9000,500,100\n9005,501,100\n", 100, true],
  ["publication absent from CSV", "time_ms,value\n9000,500\n9005,501\n", 5, false],
  ["publication column with empty cells", "time_ms,value,publish_interval_ms\n9000,500,\n9005,501,\n", 5, true]
]) test(`publication provenance: ${name} preserves values without claiming a transport measurement`, () => {
  const parsed = parseEcgCsv(csv), sample = parsed.samples.at(-1);
  const state = replay({ headers: parsed.headers, recognizedFields: parsed.recognizedFields,
    previewSample: parsed.samples[0], warnings: parsed.warnings });
  const { tree } = render(TechnicalPanel, technicalProps({ replayState: state, lastSample: sample,
    monitorStats: stats({ publishIntervalMs: sample.publish_interval_ms }) }));
  const pairs = nodes(tree).filter(node => node.attributes?.className === "technical-value");
  const label = fieldIncluded ? "Intervalo de publicación (campo del CSV)" : "Intervalo derivado por el parser";
  const publication = pairs.find(node => node.children.some(child => child.type === "dt" && text(child) === label));
  assert.ok(publication); assert.match(text(publication), new RegExp(`${expected} ms`));
  assert.doesNotMatch(text(tree), /Publicación declarada/);
  assert.match(text(tree), /No es una medición del transporte/);
  assert.match(text(tree), fieldIncluded ? /no permite distinguir ambas procedencias por fila/ : /CSV no incluye un campo de publicación/);
  assert.equal(sample.publish_interval_ms, expected);
});

test("contextual warning access targets the import heading without changing data or invoking analysis", () => {
  const previousRequest = globalThis.requestAnimationFrame, previousCancel = globalThis.cancelAnimationFrame;
  const callbacks = [];
  globalThis.requestAnimationFrame = callback => { callbacks.push(callback); return callbacks.length; };
  globalThis.cancelAnimationFrame = () => {};
  try {
    for (const [state, expected] of [[replay(), /se ignoraron porque value/],
      [replay({ warnings: [], ignoredRows: 2 }), /Filas ignoradas.*2/]]) {
      const props = technicalProps({ replayState: state, initialSection: "import" }), before = structuredClone(props);
      const fixture = render(TechnicalPanel, props);
      assert.match(visibleText(fixture.tree), expected);
      const cleanups = fixture.effects.map(effect => effect());
      callbacks.splice(0).forEach(callback => callback());
      assert.deepEqual(fixture.focus.map(entry => [entry.action, entry.id]), [["focus", "technical-import-title"], ["scroll", "technical-import-title"]]);
      assert.deepEqual(props, before); cleanups.forEach(cleanup => cleanup?.());
    }
  } finally {
    globalThis.requestAnimationFrame = previousRequest; globalThis.cancelAnimationFrame = previousCancel;
  }
});

test("reference technical metadata reads current clock and epoch from consumer state, never stale last-window fields", () => {
  const { tree } = render(TechnicalPanel, technicalProps({ referenceProfile: true,
    analyticalState: { clock_id: "clock-current-203", signal_epoch_id: "epoch-current-203", last_window: {
      clock_id: "clock-stale-100", signal_epoch_id: "epoch-stale-100" } } }));
  assert.match(text(tree), /clock-current-203/); assert.match(text(tree), /epoch-current-203/);
  assert.doesNotMatch(text(tree), /clock-stale-100|epoch-stale-100/);
});

test("bounded reference transport and technical metadata distinguish visible fragment from auxiliary context and original EOF", () => {
  const replayState = replay({ status: "finished", fragmentLimited: true,
    visibleScope: { start_tick: 0, end_tick: 7200, ticks_per_second: 360 },
    auxiliaryScope: { start_tick: 7200, end_tick: 7201, purpose: "causal_boundary" } });
  const transport = render(DataSourceControls, { sourceKind: "reference", replayState }).tree;
  assert.match(text(transport), /Fin del fragmento autorizado · el registro continúa/);
  const technical = render(TechnicalPanel, technicalProps({ referenceProfile: true, replayState,
    example: { manifest: { artificial: false, split: "validation" }, fragments: [{ signal: { identity: { record_id: "203" } } }] } })).tree;
  assert.match(text(technical), /MIT-BIH original de desarrollo/); assert.match(text(technical), /0–20 s/);
  assert.match(text(technical), /Tick 7200; no se dibuja ni se incluye en X/); assert.match(text(technical), /no es EOF/);
});


for (const mode of ["live", "replay"]) test(`technical ${mode} never displays retained inactive reference metadata`, () => {
  const { tree } = render(TechnicalPanel, technicalProps({ mode, referenceProfile: false,
    example: { manifest: { artificial: false, split: "validation" }, fragments: [{ signal: { identity: { record_id: "203" } } }] },
    replayState: replay({ visibleScope: { start_tick: 0, end_tick: 7200 }, auxiliaryScope: { start_tick: 7200, end_tick: 7201 }, fragmentLimited: true }),
    lastSample: { value: 500, source: "A0", time_ms: 6000 }, analyticalState: { clock_id: "active-ADC-clock", signal_epoch_id: "active-ADC-epoch" } }));
  assert.doesNotMatch(text(tree), /Fragmento visible autorizado|0–20 s|Tick 7200|MIT-BIH original|validation|Registro|203/);
  assert.match(text(tree), /active-ADC-clock/); assert.match(text(tree), /active-ADC-epoch/);
});
for (const status of ["loading", "error", "idle"]) test(`technical reference ${status} does not present unauthoritative retained fragment fields`, () => {
  const { tree } = render(TechnicalPanel, technicalProps({ referenceProfile: true,
    replayState: replay({ status, visibleScope: { start_tick: 0, end_tick: 7200 }, auxiliaryScope: { start_tick: 7200, end_tick: 7201 }, fragmentLimited: true }),
    example: { manifest: { artificial: false, split: "validation" }, fragments: [{ signal: { identity: { record_id: "203" } } }] } }));
  assert.doesNotMatch(text(tree), /0–20 s|Tick 7200|MIT-BIH original|validation|203/);
});


test("#143 U06: contextual green FC and fabricated AFIB remain distinct and simultaneous", () => {
  const child = { type: "section", attributes: { className: "fabricated-rhythm" }, children: ["AFIB · fabricada, sin inferencia"] };
  const { tree } = render(StatusPanel, statusProps({ dataSourceMode: "replay", sourceKey: "artificial-source", children: child,
    pulseEstimate: { pulseBpm: 72, latestRrMs: 800, quality: { sufficient: true } } }));
  assert.equal(byClass(tree,"fc-green").length,1);assert.match(visibleText(tree),/72/);assert.match(visibleText(tree),/AFIB/);
});
test("valid FC uses the default colour reference immediately when no adjustment has been saved", () => {
  for (const mode of ['live', 'replay']) for (const sourceKey of [null, 'original', 'another-source']) {
    for (const [pulseBpm, tone] of [[50, 'cyan'], [75, 'green'], [101.8, 'orange']]) {
      const { tree } = render(StatusPanel, statusProps({ dataSourceMode: mode, sourceKey,
        monitorStats: stats({ lastReceivedAt: new Date(10000).toISOString() }),
        pulseEstimate: { pulseBpm, quality: { sufficient: true } } }));
      assert.equal(byClass(tree, `fc-${tone}`).length, 1);
      assert.match(visibleText(tree), /Rango de referencia\s+60–100 lpm/);
      assert.doesNotMatch(text(tree), /Ajustar FC|Sin perfil|confirmado para esta fuente/);
      assert.equal(nodes(tree).filter(n => ['button', 'dialog'].includes(n.type)).length, 0);
      const selectors = nodes(tree).filter(n => n.type === 'select');
      assert.equal(selectors.length, 0);
    }
  }
});
test("an editable range uses one control and classifies the same FC against the displayed limits", () => {
  const props = statusProps({ dataSourceMode: "replay", onSaveFcReference: () => {},
    pulseEstimate: { pulseBpm: 75, quality: { sufficient: true } } });
  const original = render(StatusPanel, props).tree;
  const updated = render(StatusPanel, { ...props, fcReference: { lower: 80, upper: 110 } }).tree;
  assert.equal(byClass(original, "fc-green").length, 1);
  assert.equal(byClass(updated, "fc-cyan").length, 1);
  assert.equal(text(byClass(original, "fc-reading")[0]), text(byClass(updated, "fc-reading")[0]));
  assert.match(text(byClass(updated, "fc-reference-bar")[0]), /80–110 lpm/);
  assert.deepEqual(byClass(updated, "fc-reference-trigger").map(text), ["Ajustar rango"]);
  for (const propsOverride of [{ referenceProfile: true }, { onSaveFcReference: undefined }]) {
    assert.equal(byClass(render(StatusPanel, { ...props, ...propsOverride }).tree, "fc-reference-trigger").length, 0);
  }
});
test("paused and finished Replay retain historical FC colours independently of live transport", () => {
  for (const status of ['paused', 'finished']) {
    const { tree } = render(StatusPanel, statusProps({ dataSourceMode: 'replay',
      connection: { websocketConnected: false, mqttConnected: false },
      monitorStats: stats({ lastReceivedAt: new Date(0).toISOString() }), replayState: replay({ status }),
      pulseEstimate: { pulseBpm: 75, quality: { sufficient: true } } }));
    assert.equal(byClass(tree, 'fc-green').length, 1);
    assert.match(visibleText(tree), status === 'paused' ? /Reproducción pausada/ : /Reproducción finalizada/);
  }
});
test("#143 F02: disconnected MQTT/WS and stale receipt retire a valid FC and its green colour", () => {
  for (const [connected, received] of [[false,new Date(10000).toISOString()],[true,new Date(0).toISOString()]]) {
    const { tree } = render(StatusPanel, statusProps({sourceKey:'a',connection:{websocketConnected:connected,mqttConnected:connected},now:10000,
      monitorStats:stats({lastReceivedAt:received}),pulseEstimate:{pulseBpm:72,latestRrMs:800,quality:{sufficient:true}}}));
    assert.equal(byClass(tree,'fc-green').length,0);assert.doesNotMatch(visibleText(tree),/72|800/);
  }
});
test('#143 C02: an explicitly unverified original clock cannot retain a valid colour or RR',()=>{
 const {tree}=render(StatusPanel,statusProps({dataSourceMode:'replay',sourceKey:'a',lastSample:{value:500,time_ms:null,time_source:'unverified'},
   pulseEstimate:{pulseBpm:72,latestRrMs:800,quality:{sufficient:true}}}));
 assert.equal(byClass(tree,'fc-green').length,0);assert.match(visibleText(tree),/Tiempo no verificable/);assert.doesNotMatch(visibleText(tree),/72|800/);
});

test('E3 mosaic shows all five shared ranges permanently and highlights only the current category', () => {
  for (const [pulseBpm, tone] of [[50, 'cyan'], [75, 'green'], [150, 'orange'], [201, 'red'], [null, 'neutral'], [NaN, 'neutral']]) {
    const { tree } = render(StatusPanel, statusProps({ dataSourceMode: 'replay',
      pulseEstimate: { pulseBpm, quality: { sufficient: true } } }));
    const legend = byClass(tree, 'fc-color-legend')[0];
    assert.equal(legend.type, 'div');
    assert.equal(nodes(legend).filter(node => ['details', 'summary', 'button'].includes(node.type)).length, 0);
    const cells = byClass(legend, 'fc-legend-cell');
    assert.equal(cells.length, 5);
    assert.deepEqual(cells.map(cell => cell.attributes['data-tone']), FC_COLOR_LEGEND.map(item => item.tone));
    for (const item of FC_COLOR_LEGEND) {
      assert.ok(visibleText(legend).includes(item.range));
      assert.ok(visibleText(legend).includes(item.meaning));
    }
    assert.deepEqual(cells.filter(cell => cell.attributes['data-active']).map(cell => cell.attributes['data-tone']), [tone]);
    assert.deepEqual(cells.filter(cell => cell.attributes['aria-current'] === 'true').map(cell => cell.attributes['data-tone']), [tone]);
    assert.match(visibleText(legend), /Los colores de FC no clasifican N\/AFIB/);
  }
});

test('E3 production cadence is fixed at 1 s without a selector or announcement per reading', () => {
  const { tree, retentionPeriods } = render(StatusPanel, statusProps({ dataSourceMode: 'replay',
    pulseEstimate: { pulseBpm: 118, quality: { sufficient: true } } }));
  assert.deepEqual(retentionPeriods, [1000]);
  assert.equal(nodes(tree).filter(node => ['select', 'option'].includes(node.type)).length, 0);
  assert.doesNotMatch(text(tree), /0,5 s|periodo elegido/);
  // Calculation details can be collapsed; both readings, cadence and the
  // entire colour reference remain visible without opening anything.
  const details = byClass(tree, 'fc-support')[0];
  assert.equal(details.attributes.open, undefined);
  assert.match(visibleText(details), /Cálculo y actualización de FC/);
  assert.match(visibleText(tree), /Visual:.*1 s/);
  assert.match(visibleText(byClass(tree, 'fc-values')[0]), /118.*lpm.*Última estimación:.*118.*lpm/);
  assert.match(text(byClass(tree, 'fc-latest')[0]), /Última estimación:.*118.*lpm/);
  assert.equal(nodes(byClass(tree, 'pulse-metric')[0]).filter(node => node.attributes['aria-live']
    || ['status', 'log', 'timer'].includes(node.attributes.role)).length, 0);
});
