import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { transformSync } from 'rolldown/utils';
import { reviewEntries, reviewPage, reviewScopeKey } from './operationalReview.js';
import { createReferenceEvidence } from './referenceComparison.js';
import { OWN_V3_ID } from './ownV3Contract.js';
import { V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';
import { createLibraryReplay } from './mitbihLibrary.js';
import { alignExpected, windowBinding } from './inferenceClient.js';

// Artificial metadata and simulated accepted outputs only: no service,
// acquisition, physiological samples or trained checkpoints.
const source = 'mitbih_original/1.0.0/201';
const context = () => ({ source_ref: source, signal_epoch_id: `${source}/epoch/0`, clock_id: `${source}/clock/source-index`,
  channel_ref: 'MLII', execution_id: 'v3-library-4', ticks_per_second: 360 });
const provenance = () => ({ schema: 'mitbih_reference_provenance/1', verified_by: 'mitbih_reference_catalog/1.0.0+library_page',
  authorized: true, ...context(), record_id: '201', group_id: '201-202', split: 'train', channel_name: 'MLII',
  producer_run_ref: `${source}/library-run/4`, scope: { start_tick: 0, end_tick: 650000, channel_index: 0, channels: [0] },
  expires_at: null, view_policy: 'mitbih_local_development_view/1.0.0' });
const referenceContext = () => ({ schema: 'mitbih_reference_context/1', provenance: provenance(), intervals: null });
function entry(index = 0, prediction = 'N', mixed = false) {
  const window = { ...context(), window_id: `window-${index}`, start_tick: index * 3600, end_tick: (index + 1) * 3600,
    window_policy_ref: 'fixed-window', temporal_policy_ref: V3_DEFAULT_TEMPORAL_REF };
  const intervals = mixed ? [{ start_tick: window.start_tick, end_tick: window.start_tick + 1800, label: '(N' },
    { start_tick: window.start_tick + 1800, end_tick: window.end_tick, label: '(AFIB' }]
    : [{ start_tick: window.start_tick, end_tick: window.end_tick, label: '(N' }];
  const annotations = { comparison_provenance: provenance(), record_id: '201', source_id: source,
    signal_epoch_id: window.signal_epoch_id, clock_id: window.clock_id, annotation_set_id: `${source}/atr`, annotation_type: 'rhythm', intervals };
  return { model_id: OWN_V3_ID, model_version: 'fixture', session_id: 'v3-session', window, binding: { ...window },
    expected: { reference_evidence: createReferenceEvidence(window, annotations) },
    result: { ...window, status: prediction ? 'available' : 'unavailable', predicted_class: prediction, result_kind: 'model',
      session_id: 'v3-session', window_ref: window.window_id, interval: { start_tick: window.start_tick, end_tick: window.end_tick, ticks_per_second: 360 },
      reason_code: prediction ? null : 'gap' } };
}
function criterionRow(index = 0) {
  const original = entry(index), binding = { ...original.binding, execution_id: 'expert-library-4' };
  return { record_id: '201', source_type: 'annotated_reference', session_id: 'expert-session', ticks_per_second: 360, binding,
    reference: { comparison_provenance: provenance(), record_id: '201', source_id: source,
      signal_epoch_id: binding.signal_epoch_id, clock_id: binding.clock_id, annotation_type: 'rhythm', annotation_set_id: `${source}/atr`,
      intervals: [{ start_tick: binding.start_tick, end_tick: binding.end_tick, label: '(N' }] },
    result: { status: 'available', decision: 'AFIB', session_id: 'expert-session', binding,
      interval: { start_tick: binding.start_tick, end_tick: binding.end_tick, ticks_per_second: 360 },
      vote_mass: { N: .2, AFIB: .8 }, agreement: { N: 1, AFIB: 1 },
      experts: [{ id: 'V3', vote: 'N', weight: .2, contribution_N: .2, contribution_AFIB: 0 },
        { id: 'C2_42', vote: 'AFIB', weight: .8, contribution_N: 0, contribution_AFIB: .8 }],
      execution: { kind: 'archived', receipt_ref: 'fixture-only' } } };
}
const project = options => reviewEntries({ context: context(), referenceContext: referenceContext(), libraryActive: true, ...options });

for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id']) {
  test(`review: excludes V3 receipt with another ${field}`, () => {
    const bad = entry(); bad.window[field] = 'other'; assert.equal(project({ results: [bad] }).v3.length, 0);
  });
}
test('review: missing context, scale mismatch and malformed original support are not located in this source', () => {
  assert.equal(project({ context: null, results: [entry()] }).v3.length, 0);
  for (const patch of [{ ticks_per_second: 1000 }, { start_tick: -1 }, { end_tick: 0 }]) {
    const bad = entry(); Object.assign(bad.window, patch); assert.equal(project({ results: [bad] }).v3.length, 0);
  }
});
test('review: local unavailable V3 result remains reviewable without fabricated N or loaded model', () => {
  const missing = entry(0, null); missing.model_id = null;
  const values = project({ results: [missing] }).v3;
  assert.equal(values.length, 1); assert.equal(values[0].label, 'No disponible'); assert.equal(values[0].raw, missing);
});
test('review: criterion different execution uses its validated common library run', () => {
  assert.equal(project({ criterionRows: [criterionRow()] }).criterion.length, 1);
  const old = criterionRow(); old.binding.execution_id = 'expert-library-3';
  assert.equal(project({ criterionRows: [old] }).criterion.length, 0);
  old.binding.execution_id = 'expert-library-4'; old.reference.comparison_provenance.producer_run_ref = `${source}/library-run/3`;
  assert.equal(project({ criterionRows: [old] }).criterion.length, 0);
});
test('review: failed criterion interval with original identity is retained without requiring a model receipt', () => {
  const row = criterionRow(); delete row.result; row.status = 'unavailable'; row.error = 'límite de cola';
  const values = project({ criterionRows: [row] }).criterion;
  assert.equal(values.length, 1); assert.equal(values[0].label, 'No disponible');
});
test('review: criterion is never exposed for ADC or a mismatched channel/epoch/clock', () => {
  assert.equal(project({ criterionRows: [criterionRow()], libraryActive: false }).criterion.length, 0);
  for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref']) {
    const row = criterionRow(); row.binding[field] = 'other'; assert.equal(project({ criterionRows: [row] }).criterion.length, 0);
  }
});
test('review: bounded newest-first pagination and identity preserve distinct overlapping windows and original objects', () => {
  const results = Array.from({ length: 110 }, (_, i) => entry(i));
  const before = JSON.stringify(results), values = project({ results }).v3;
  assert.equal(values.length, 100); assert.equal(values[0].raw, results[109]);
  assert.equal(reviewPage(values).items.length, 8); assert.equal(reviewPage(values, 100).page, 12);
  assert.equal(reviewPage(values, 100).items.length, 4); assert.equal(JSON.stringify(results), before);
  assert.equal(project({ results: [results[0], results[0]] }).v3.length, 1);
});
test('review: source identity ignores transport/producer restarts but includes explicit source reset generation', () => {
  const key = reviewScopeKey(context(), referenceContext(), true);
  assert.equal(reviewScopeKey({ ...context(), status: 'paused', currentTimeMs: 333 }, referenceContext(), true), key);
  assert.equal(reviewScopeKey({ ...context(), execution_id: 'new' }, referenceContext(), true), key);
  const next = referenceContext(); next.provenance.producer_run_ref = 'new-run';
  assert.equal(reviewScopeKey(context(), next, true), key);
  assert.notEqual(reviewScopeKey(context(), next, true, 1), key);
});
test('review: absent, restored and mismatched reference provenance change the projection scope', () => {
  const key = reviewScopeKey(context(), referenceContext(), true);
  const absent = reviewScopeKey(context(), null, true);
  assert.notEqual(absent, key);
  assert.notEqual(reviewScopeKey(context(), {}, true), key);
  assert.equal(reviewScopeKey(context(), referenceContext(), true), key);
  for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref']) {
    const wrong = referenceContext(); wrong.provenance[field] = 'other';
    assert.notEqual(reviewScopeKey(context(), wrong, true), key);
  }
});

// Behavioral JSX harness: executes actual components and handlers, preserving
// useState across renders. It does not claim browser layout/focus coverage.
const KEY = '__operationalReviewTest', moduleUrl = value => `data:text/javascript;base64,${Buffer.from(value).toString('base64')}`;
const react = moduleUrl(`export const useState=(...a)=>globalThis.${KEY}.useState(...a);export const useMemo=(...a)=>globalThis.${KEY}.useMemo(...a);`);
const prelude = `const fragment='fragment',jsx=(type,attributes,...children)=>typeof type==='function'?type({...attributes,children}):({type,attributes:attributes||{},children});\n`;
async function compile(name, imports = {}) {
  const location = new URL(`../components/${name}.jsx`, import.meta.url), sourceText = await readFile(location, 'utf8');
  const compiled = transformSync(location.pathname, sourceText, { lang: 'jsx', jsx: { runtime: 'classic', pragma: 'jsx', pragmaFrag: 'fragment' } });
  assert.deepEqual(compiled.errors, []);
  return moduleUrl(prelude + compiled.code.replace(/from\s+(["'])([^"']+)\1/g,
    (_all, _quote, path) => `from ${JSON.stringify(path === 'react' ? react : imports[path] || new URL(path, location).href)}`));
}
const { ReviewWorkspace } = await import(await compile('ReviewWorkspace', {
  './ReferenceComparison.jsx': await compile('ReferenceComparison'), './ExpertCriterionDetails.jsx': await compile('ExpertCriterionDetails')
}));
const nodes = node => Array.isArray(node) ? node.flatMap(nodes) : node && typeof node === 'object' ? [node, ...nodes(node.children)] : [];
const textContent = node => Array.isArray(node) ? node.map(textContent).join(' ') : node && typeof node === 'object' ? textContent(node.children)
  : typeof node === 'string' || typeof node === 'number' ? String(node) : '';
const normalized = node => textContent(node).replace(/\s+/g, ' ').replace(/\(\s+/g, '(').replace(/\s+\)/g, ')').trim();
function fixture(results = [entry()], rows = [criterionRow()]) {
  const slots = []; let cursor = 0, operations = 0;
  const props = { visible: true, context: context(), referenceContext: referenceContext(), libraryActive: true,
    inference: { state: { results }, serviceState: { capabilities: { models: [{ id: OWN_V3_ID, kind: 'own_experimental' }] } },
      start: () => operations++, stop: () => operations++ }, criterion: { rows, resetGeneration: 0, start: () => operations++, stop: () => operations++ } };
  const f = { props, tree: null, useState(value) { const i = cursor++; if (!(i in slots)) slots[i] = typeof value === 'function' ? value() : value;
    return [slots[i], next => slots[i] = typeof next === 'function' ? next(slots[i]) : next]; },
    useMemo(compute, dependencies) { const i = cursor++, previous = slots[i];
      if (!previous || !dependencies.every((value, index) => Object.is(value, previous.dependencies[index]))) {
        slots[i] = { dependencies, value: compute() };
      }
      return slots[i].value;
    },
    render() { cursor = 0; globalThis[KEY] = f; f.tree = ReviewWorkspace(props); },
    click(label) { const matches = nodes(f.tree).filter(node => node.type === 'button' && normalized(node) === label);
      assert.equal(matches.length, 1, label); assert.notEqual(matches[0].attributes.disabled, true); matches[0].attributes.onClick(); f.render(); },
    detail() { return nodes(f.tree).find(node => node.attributes.className === 'review-detail'); },
    get operations() { return operations; } };
  f.render(); return f;
}
test('review UX: mutually exclusive history controls select one list and preserve clients', () => {
  const f = fixture(); assert.equal(nodes(f.tree).filter(node => node.attributes.className === 'review-history-list').length, 1);
  assert.match(normalized(f.tree), /Elige un intervalo/); f.click('Criterio de expertos (1)');
  assert.equal(nodes(f.tree).filter(node => node.type === 'button' && node.attributes['aria-pressed'] === true).length, 1);
  assert.match(normalized(f.tree), /0,00–10,00 s AFIB/); assert.equal(f.operations, 0);
});
test('review UX: different V3 and criterion histories really switch their rows and clear selected receipt', () => {
  const f = fixture([entry(), entry(1, 'AFIB')], [criterionRow(2)]);
  const list = () => normalized(nodes(f.tree).find(node => node.attributes.className === 'review-history-list'));
  assert.match(normalized(f.tree), /Historial del ensemble de CNN/); assert.match(list(), /0,00–10,00 s N/); assert.match(list(), /10,00–20,00 s AFIB/);
  f.click('0,00–10,00 s N'); f.click('Criterio de expertos (1)');
  assert.equal(list(), '20,00–30,00 s AFIB'); assert.match(normalized(f.tree), /Historial del Criterio/);
  assert.match(normalized(f.detail()), /Elige un intervalo del Criterio/);
  f.click('20,00–30,00 s AFIB'); assert.match(normalized(f.detail()), /Resultado histórico · Criterio de expertos/);
  f.click('Ensemble de 3 CNN (2)'); assert.match(normalized(f.detail()), /Elige un intervalo del ensemble de CNN/);
  assert.doesNotMatch(list(), /20,00–30,00/); assert.match(list(), /10,00–20,00 s AFIB/); assert.equal(f.operations, 0);
});
test('review UX: identical interval/class lists still change visible history identity and receipt detail', () => {
  const f = fixture([entry(0, 'AFIB')], [criterionRow()]);
  const list = () => normalized(nodes(f.tree).find(node => node.attributes.className === 'review-history-list'));
  const original = list(); f.click('0,00–10,00 s AFIB');
  assert.match(normalized(f.detail()), /Resultado histórico · Ensemble de 3 CNN/); assert.doesNotMatch(normalized(f.detail()), /Cómo se obtuvo esta decisión/);
  f.click('Criterio de expertos (1)'); assert.equal(list(), original);
  assert.match(normalized(f.tree), /Historial del Criterio/); assert.match(normalized(f.tree), /Decisiones ponderadas de los modelos del comité/);
  f.click('0,00–10,00 s AFIB'); assert.match(normalized(f.detail()), /Resultado histórico · Criterio de expertos/);
  assert.match(normalized(f.detail()), /Cómo se obtuvo esta decisión/);
  f.click('Ensemble de 3 CNN (1)'); assert.equal(list(), original); assert.match(normalized(f.tree), /Historial del ensemble de CNN/);
  assert.match(normalized(f.detail()), /Elige un intervalo del ensemble de CNN/); assert.equal(f.operations, 0);
});
test('review UX: clicking the active history keeps selection and page, changing history resets both', () => {
  const f = fixture(Array.from({ length: 10 }, (_, i) => entry(i)), Array.from({ length: 10 }, (_, i) => criterionRow(i)));
  f.click('Más antiguos'); f.click('0,00–10,00 s N'); f.click('Ensemble de 3 CNN (10)');
  assert.match(normalized(f.tree), /Página 2 de 2/); assert.match(normalized(f.detail()), /Resultado histórico · Ensemble de 3 CNN/);
  assert.match(normalized(f.detail()), /0,00–10,00 s/); f.click('Criterio de expertos (10)');
  assert.match(normalized(f.tree), /Página 1 de 2/); assert.match(normalized(f.detail()), /Elige un intervalo del Criterio/);
  f.click('Más antiguos'); f.click('0,00–10,00 s AFIB'); f.click('Criterio de expertos (10)');
  assert.match(normalized(f.tree), /Página 2 de 2/); assert.match(normalized(f.detail()), /Resultado histórico · Criterio de expertos/);
  assert.match(normalized(f.detail()), /0,00–10,00 s/); f.click('Ensemble de 3 CNN (10)');
  assert.match(normalized(f.tree), /Página 1 de 2/); assert.match(normalized(f.detail()), /Elige un intervalo del ensemble de CNN/); assert.equal(f.operations, 0);
});
test('review UX: selecting an old interval remains pinned across new receipts and hidden/show changes', () => {
  const f = fixture(); f.click('0,00–10,00 s N');
  f.props.inference.state.results = [entry(), entry(1, 'AFIB')]; f.props.visible = false; f.render();
  assert.equal(f.tree.attributes.hidden, true); assert.match(normalized(f.detail()), /0,00–10,00 s/);
  assert.doesNotMatch(normalized(f.detail()), /10,00–20,00 s/);
  f.props.visible = true; f.render(); assert.match(normalized(f.detail()), /Resultado histórico/); assert.equal(f.operations, 0);
});
test('review UX: changing source clears selection before render and returning cannot resurrect it', () => {
  const f = fixture(); f.click('0,00–10,00 s N'); f.props.context = { ...context(), source_ref: 'other' }; f.render();
  assert.match(normalized(f.detail()), /Elige un intervalo/); assert.doesNotMatch(normalized(f.tree), /0,00–10,00 s/);
  f.props.context = context(); f.render(); assert.match(normalized(f.detail()), /Elige un intervalo/);
});
test('review UX: changing history clears selection, and ADC removes criterion history', () => {
  const f = fixture(); f.click('0,00–10,00 s N'); f.click('Criterio de expertos (1)');
  assert.match(normalized(f.detail()), /Elige un intervalo/); f.click('0,00–10,00 s AFIB');
  f.props.libraryActive = false; f.render(); assert.doesNotMatch(normalized(f.tree), /Criterio de expertos \(/);
  assert.match(normalized(f.detail()), /Elige un intervalo/); assert.equal(f.operations, 0);
});
test('review UX: mixed annotations remain not comparable while a missing result is never N', () => {
  const f = fixture([entry(0, 'AFIB', true)], []); f.click('0,00–10,00 s AFIB');
  assert.match(normalized(f.detail()), /Referencia no comparable/); assert.doesNotMatch(normalized(f.detail()), /Coincidencia/);
  const missing = fixture([entry(0, null)], []); missing.click('0,00–10,00 s No disponible');
  assert.match(normalized(missing.detail()), /Intervalo no clasificable: faltan datos/);
  assert.doesNotMatch(normalized(missing.detail()), /Predicción del ensemble N\b/);
});
test('review UX: criterion explanation reuses received weights and contributions without recomputation', () => {
  const rows = [criterionRow()], before = JSON.stringify(rows), f = fixture([entry()], rows);
  f.click('Criterio de expertos (1)'); f.click('0,00–10,00 s AFIB');
  assert.match(normalized(f.detail()), /AFIB 80 %/); assert.match(normalized(f.detail()), /no probabilidades clínicas/);
  assert.match(normalized(f.detail()), /revisión experta pendiente/);
  f.click('Información técnica de esta decisión');
  const closeDetails = nodes(f.detail()).find(node => node.type === 'button' && normalized(node) === 'Ocultar información técnica');
  assert.equal(closeDetails.attributes['aria-expanded'], true);
  assert.match(normalized(f.detail()), /Exportar información técnica/);
  f.click('Ocultar información técnica');
  assert.doesNotMatch(normalized(f.detail()), /Exportar información técnica/);
  assert.equal(JSON.stringify(rows), before); assert.equal(f.operations, 0);
});
test('review UX: one inspected receipt remains bounded and readable after it leaves rolling history', () => {
  const f = fixture(); f.click('0,00–10,00 s N');
  f.props.inference.state.results = Array.from({ length: 100 }, (_, i) => entry(i + 1)); f.render();
  assert.match(normalized(f.detail()), /0,00–10,00 s/);
  assert.equal(nodes(f.tree).filter(node => node.attributes.className === 'review-history-item').length, 8);
  f.click('Limpiar selección'); assert.match(normalized(f.detail()), /Elige un intervalo/); assert.equal(f.operations, 0);
});
test('review UX: STOP bookkeeping retains historical selection and cannot make it a current prediction', () => {
  const f = fixture(); f.click('0,00–10,00 s N');
  f.props.inference.state.v3Session = { status: 'STOPPED' }; f.props.criterion.state = 'STOPPED'; f.render();
  assert.match(normalized(f.detail()), /Resultado histórico/);
  assert.match(normalized(f.detail()), /no al instante actual de la gráfica/); assert.equal(f.operations, 0);
});
test('review UX: a new analysis of the same record retires its pinned V3 result', () => {
  const f = fixture([entry()], []);
  const state = f.props.inference.state;
  state.historyGeneration = 1;
  state.v3Session = { status: 'ACTIVE' };
  f.render();
  f.click('0,00–10,00 s N');
  state.v3Session = { status: 'STOPPED' };
  f.render();
  assert.equal(f.detail().attributes['data-has-selection'], true);

  const current = entry(0, 'AFIB');
  current.session_id = current.result.session_id = 'new-v3-session';
  state.previousResults = state.results;
  state.results = [current];
  state.historyGeneration++;
  state.v3Session = { status: 'ACTIVE' };
  f.render();
  assert.equal(f.detail().attributes['data-has-selection'], false);
  f.click('0,00–10,00 s AFIB');
  assert.equal(f.detail().attributes['data-has-selection'], true);
  assert.match(normalized(f.detail()), /Predicción del ensemble AFIB/);
  assert.equal(f.operations, 0);
});
test('review UX: restarting the ensemble alone preserves the selected committee decision', () => {
  const f = fixture();
  f.click('Criterio de expertos (1)');
  f.click('0,00–10,00 s AFIB');
  f.props.inference.state.results = [];
  f.props.inference.state.historyGeneration = 1;
  f.render();
  assert.equal(f.detail().attributes['data-has-selection'], true);
  assert.match(normalized(f.detail()), /Resultado histórico · Criterio de expertos/);
  assert.match(normalized(f.detail()), /0,00–10,00 s AFIB/);
  assert.equal(f.operations, 0);
});
test('review UX: absent annotations stay unavailable independently of a received N', () => {
  const accepted = entry(); accepted.expected.reference_evidence.intervals = null;
  const f = fixture([accepted], []); f.click('0,00–10,00 s N');
  assert.match(normalized(f.detail()), /Referencia anotada No disponible/);
  assert.match(normalized(f.detail()), /Predicción del ensemble N\b/); assert.doesNotMatch(normalized(f.detail()), /Coincidencia del ensemble/);
});
test('review UX: seek reset clears a pinned criterion even when record and clock are unchanged', () => {
  const f = fixture(); f.click('Criterio de expertos (1)'); f.click('0,00–10,00 s AFIB');
  f.props.referenceContext = referenceContext(); f.props.referenceContext.provenance.producer_run_ref = `${source}/library-run/5`;
  f.props.criterion.resetGeneration++; f.props.criterion.rows = []; f.props.inference.state.results = [];
  f.render(); assert.match(normalized(f.detail()), /Elige un intervalo/);
  assert.match(normalized(f.tree), /Criterio de expertos \(0\)/); assert.equal(f.operations, 0);
});
test('review UX: pause/STOP preserve accepted histories and selection while the library producer generation advances', () => {
  const f = fixture(); f.click('Criterio de expertos (1)'); f.click('0,00–10,00 s AFIB');
  f.props.referenceContext = referenceContext(); f.props.referenceContext.provenance.producer_run_ref = `${source}/library-run/5`;
  f.props.criterion.state = 'STOPPED'; f.render();
  assert.match(normalized(f.tree), /Criterio de expertos \(1\)/); assert.match(normalized(f.detail()), /0,00–10,00 s/);
  f.props.context = { ...context(), execution_id: 'v3-library-5' }; f.render();
  assert.match(normalized(f.tree), /Ensemble de 3 CNN \(1\)/); assert.match(normalized(f.detail()), /0,00–10,00 s/);
  assert.equal(f.operations, 0);
});
test('review UX: memoized criterion history refreshes when its reference source disappears, mismatches or returns', () => {
  const f = fixture(); f.click('Criterio de expertos (1)'); f.click('0,00–10,00 s AFIB');
  f.props.referenceContext = null; f.render();
  assert.match(normalized(f.tree), /Criterio de expertos \(0\)/); assert.match(normalized(f.detail()), /Elige un intervalo/);
  f.props.referenceContext = referenceContext(); f.render();
  assert.match(normalized(f.tree), /Criterio de expertos \(1\)/); assert.match(normalized(f.detail()), /Elige un intervalo/);
  for (const field of ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref']) {
    f.props.referenceContext = referenceContext(); f.props.referenceContext.provenance[field] = 'other'; f.render();
    assert.match(normalized(f.tree), /Criterio de expertos \(0\)/);
    f.props.referenceContext = referenceContext(); f.render(); assert.match(normalized(f.tree), /Criterio de expertos \(1\)/);
  }
  assert.equal(f.operations, 0);
});
test('review producer: real library pause/resume retains both histories across producer executions', async () => {
  const catalog = JSON.parse(await readFile(new URL('../../../backend/src/research/mitbihCatalog.json', import.meta.url), 'utf8'));
  const record = { ...structuredClone(catalog.records.find(item => item.record_id === '201')), authorized: true, annotations_authorized: true,
    inference_authorized: false, expires_at: '2099-01-01T00:00:00Z', scope: { start_tick: 0, end_tick: 21600, channels: [0], amplitudes: true } };
  const results = [], rows = [];
  const replay = createLibraryReplay({
    readPage: async ({ start_tick: start, count, channel, annotations }) => ({
      kind: 'library_page', artificial: false, inference_authorized: false, start_tick: start, end_tick: start + count,
      scope: record.scope, source_end_tick: 650000, expires_at: record.expires_at, end_of_page: true,
      end_of_scope: start + count === record.scope.end_tick, end_of_source: false,
      signal: { identity: { source_type: 'annotated_reference', source_id: source, record_id: '201', group_id: record.group_id },
        signal_epoch_id: `${source}/epoch/0`, split: record.split,
        channel: { ...record.channels[channel], lead: 'MLII', channel_id: 'MLII' }, nominal_sampling_rate_hz: 360, representation: 'raw',
        timebase: { clock_id: `${source}/clock/source-index`, timestamp_origin: 'uniform_source_reconstructed', ticks_per_second: 360, uniform_period_ticks: 1, grid_origin_tick: 0 },
        samples: { values: Array.from({ length: count }, (_, i) => i % 17 / 200),
          time_ticks: Array.from({ length: count }, (_, i) => start + i), source_indices: Array.from({ length: count }, (_, i) => start + i) } },
      annotations: annotations ? [{ start_tick: start, end_tick: start + count, label: '(N' }] : null
    }),
    onAnalyticalWindow: window => results.push({ model_id: OWN_V3_ID, binding: windowBinding(window),
      window: { ...windowBinding(window), ticks_per_second: 360 }, expected: alignExpected(window, window.annotations),
      result: { status: 'unavailable', predicted_class: null, reason_code: 'service_unavailable' } }),
    onExpertWindow: window => rows.push({ binding: windowBinding(window), record_id: '201', ticks_per_second: 360,
      reference: window.annotations, session_id: 'fixture', status: 'unavailable', error: 'No model is run in this test' })
  });
  try {
    assert.equal((await replay.load(record, 0)).status, 'loaded'); replay.play();
    const advance = async () => { for (let i = 0; i < 11; i++) { await replay.advance(1000); for (let j = 0; j < 20; j++) await Promise.resolve(); } };
    await advance();
    const before = replay.getState(); assert.equal(results.length, 1); assert.equal(rows.length, 1);
    replay.pause();
    const after = replay.getState();
    assert.notEqual(before.referenceContext.provenance.producer_run_ref, after.referenceContext.provenance.producer_run_ref);
    const select = state => reviewEntries({ results, criterionRows: rows, context: state.presentationContext,
      referenceContext: state.referenceContext, libraryActive: true });
    assert.equal(select(after).v3.length, 1); assert.equal(select(after).criterion.length, 1);
    replay.play(); await advance(); await advance(); const resumed = replay.getState();
    assert.notEqual(before.presentationContext.execution_id, resumed.presentationContext.execution_id);
    assert.equal(select(resumed).v3.length, results.length); assert.equal(select(resumed).criterion.length, rows.length);
  } finally { replay.cancel(); }
});
