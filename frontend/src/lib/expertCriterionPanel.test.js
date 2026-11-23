import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { transformSync } from 'rolldown/utils';
import { expertAction, expertAgreement, expertDecisionLabel, expertDiagnostic, expertHistoryPage, expertIsHistorical, expertMajorityNote,
  expertPercent, expertTechnicalExport } from './expertCriterionPresentation.js';

// Artificial presentation fixtures. No service, model, trained weights or inference.
const KEY = '__expertPanelTest', moduleUrl = s => `data:text/javascript;base64,${Buffer.from(s).toString('base64')}`;
const react = moduleUrl(`export const useState=(...args)=>globalThis.${KEY}.useState(...args); export const useRef=()=>({current:null});export const useEffect=()=>{};`);
const dialog = moduleUrl('export function AppDialog(p){return p.open?{type:"dialog",attributes:p,children:p.children}:null;}');
const prelude = `const fragment='fragment',jsx=(type,attributes,...children)=>typeof type==='function'?type({...attributes,children}):({type,attributes:attributes||{},children});\n`;
async function compile(name, imports = {}) {
  const location = new URL(`../components/${name}.jsx`, import.meta.url), source = await readFile(location, 'utf8');
  const compiled = transformSync(location.pathname, source, { lang: 'jsx', jsx: { runtime: 'classic', pragma: 'jsx', pragmaFrag: 'fragment' } });
  assert.deepEqual(compiled.errors, []);
  const code = compiled.code.replace(/import\s+["'][^"']+\.css["'];?/g, '').replace(/from\s+(["'])([^"']+)\1/g,
    (_a, _q, s) => `from ${JSON.stringify(s === 'react' ? react : imports[s] || new URL(s, location).href)}`);
  return moduleUrl(prelude + code);
}
const detailsUrl = await compile('ExpertCriterionDetails');
const { ExpertTechnicalDetails } = await import(detailsUrl);
const { ExpertCriterionPanel } = await import(await compile('ExpertCriterionPanel', {
  './AppDialog.jsx': dialog, './ExpertCriterionDetails.jsx': detailsUrl
}));
const nodes = n => Array.isArray(n) ? n.flatMap(nodes) : n && typeof n === 'object' ? [n, ...nodes(n.children)] : [];
const text = n => Array.isArray(n) ? n.map(text).join(' ') : n && typeof n === 'object' ? text(n.children) : typeof n === 'string' || typeof n === 'number' ? String(n) : '';
const normalized = n => text(n).replace(/\s+/g, ' ').trim();
function fixture(criterion, extra = {}) {
  const slots = []; let cursor = 0, starts = 0, stops = 0;
  const props = { criterion: { state: 'IDLE', message: '', rows: [], queued: 0, ...criterion, stop: () => { stops++; props.criterion.state = 'STOPPING'; } },
    replayStatus: 'paused', onStart: () => { starts++; props.criterion.state = 'PREPARING'; }, ...extra };
  const f = { tree: null, props, useState(value) { const i = cursor++; if (!(i in slots)) slots[i] = typeof value === 'function' ? value() : value; return [slots[i], next => slots[i] = typeof next === 'function' ? next(slots[i]) : next]; },
    render() { cursor = 0; globalThis[KEY] = f; f.tree = ExpertCriterionPanel(props); return f.tree; },
    click(label) { const found = nodes(f.tree).filter(n => n.type === 'button' && (normalized(n) === label || n.attributes['aria-label'] === label));
      assert.equal(found.length, 1, label); assert.notEqual(found[0].attributes.disabled, true); found[0].attributes.onClick(); f.render(); },
    selectHistoryInterval(interval) {
      const rows = nodes(f.tree).filter(node => node.attributes.className === 'expert-history-row' && normalized(node).includes(interval));
      assert.equal(rows.length, 1, interval);
      rows[0].attributes.onClick();
      f.render();
    },
    close() { nodes(f.tree).find(n => n.type === 'dialog').attributes.onClose(); f.render(); },
    get starts() { return starts; }, get stops() { return stops; } }; f.render(); return f;
}
const row = (index = 0) => ({ record_id: '203', session_id: 'ARTIFICIAL-session', binding: { window_id: `own-library-window:["mitbih_original/1.0.0/203","epoch","MLII",${index * 3600},${(index + 1) * 3600}]`,
  source_ref: 'mitbih_original/1.0.0/203', channel_ref: 'MLII', start_tick: index * 3600, end_tick: (index + 1) * 3600 },
  reference: { intervals: [{ start_tick: 0, end_tick: 7200, label: '(AFIB' }] },
  policy: { id: 'ARTIFICIAL-policy', sha256: 'a'.repeat(64), context_seconds: 10, stride_seconds: 10,
    weight_fit: { cohort: 'P', participants: ['108', '203'], independent_test: false },
    members: [{ id: 'V3', label: 'Modelo artificial V3', weight: .2, native_rule: { threshold: .215, comparison: '>', tie: 'N' }, fit_metrics: { macro_f1: .8, sensitivity_AFIB: .9, n: 10 }, reliability: .72 }] },
  result: { status: 'available', decision: 'N', policy_id: 'ARTIFICIAL-policy', policy_sha256: 'a'.repeat(64),
    experts: [{ id: 'V3', family: 'V3', vote: 'AFIB', weight: .2, native_score: .9, contribution_N: 0, contribution_AFIB: .2, status: 'available' },
      { id: 'C2_42', family: 'C2', vote: 'N', weight: .8, native_score: .1, native_logits: [2, 1], contribution_N: .8, contribution_AFIB: 0, status: 'available' }],
    disagreement: true, agreement: { N: 1, AFIB: 1 }, vote_mass: { N: .8, AFIB: .2 }, execution: { kind: 'real', receipt_ref: 'private/DO-NOT-EXPORT.json' },
    timings: { total_seconds: .42, model_seconds: .1 } } });

test('UX compact card shows a single contextual START, disabled secondary reads before results', () => {
  const f = fixture(); const buttons = nodes(f.tree).filter(n => n.type === 'button' && !n.attributes.disabled);
  assert.equal(buttons.length, 1); assert.equal(buttons[0].attributes['aria-label'], 'Iniciar Criterio de expertos');
  assert.equal(nodes(f.tree).some(n => n.type === 'dialog'), false); f.click('Iniciar'); assert.equal(f.starts, 1);
  assert.equal(nodes(f.tree).some(n => n.attributes['aria-label'] === 'Iniciar Criterio de expertos'), false);
});
test('UX same action location switches to STOP during preparation and active sessions', () => {
  for (const state of ['PREPARING', 'STARTING', 'ACTIVE', 'DRAINING']) {
    const f = fixture({ state }); assert.equal(nodes(f.tree).filter(n => n.attributes.className?.includes('expert-context-action')).length, 1);
    f.click('Detener'); assert.equal(f.stops, 1); assert.equal(f.starts, 0);
    const pending = nodes(f.tree).find(n => n.attributes.className?.includes('expert-context-action')); assert.equal(pending.attributes.disabled, true);
  }
});
test('UX unconfirmed STOP exposes retry and cannot start another session', () => {
  const f = fixture({ state: 'STOP_UNCONFIRMED' }); assert.match(normalized(f.tree), /Parada sin confirmar/);
  f.click('Reintentar parada'); assert.equal(f.stops, 1); assert.equal(f.starts, 0);
});
test('UX paused transport asks for playback without starting it', () => {
  const f = fixture({ state: 'ACTIVE' }); assert.match(normalized(f.tree), /pulsa Reproducir/); assert.equal(f.starts, 0);
  f.props.replayStatus = 'playing'; f.render(); assert.match(normalized(f.tree), /esperando segmento/);
});
test('UX compact votes, weights and received decision are immediately visible, no JSON or details', () => {
  const r = row(), f = fixture({ state: 'ACTIVE', session: { session_id: r.session_id }, rows: [r] });
  const before = JSON.stringify(r); assert.equal(normalized(nodes(f.tree).find(n => n.attributes.className === 'expert-decision-label')), 'N');
  assert.match(normalized(f.tree), /1 de 2 modelos vota N/); assert.match(normalized(f.tree), /N 80 % · AFIB 20 %/);
  assert.equal(nodes(f.tree).some(n => n.type === 'pre' || n.type === 'details' || n.type === 'dialog'), false);
  const votes = nodes(f.tree).filter(node => node.attributes.className === 'expert-vote').map(normalized);
  assert.deepEqual(votes, ['Ensemble de 3 CNN AFIB Peso 20 %', 'CNN dilatada N Peso 80 %']);
  assert.equal(JSON.stringify(r), before); assert.equal(f.starts, 0);
});
test('UX mathematical explanation and model detail only open on request, reference stays distinct', () => {
  const f = fixture({ state: 'ACTIVE', rows: [row()] }); f.click('¿Por qué esta decisión?');
  const body = normalized(f.tree); assert.match(body, /no probabilidades clínicas/); assert.match(body, /El modelo vota AFIB si la puntuación supera 0,215/);
  assert.match(body, /Referencia anotada · independiente/); assert.match(body, /no se envían al criterio/);
  assert.match(body, /revisión experta pendiente/); assert.match(body, /mapas de señal no superaron/);
  assert.equal(nodes(f.tree).some(n => n.type === 'pre'), false); assert.equal(f.starts, 0); assert.equal(f.stops, 0);
});
test('UX expert click uses that expert native logits and original contribution', () => {
  const f = fixture({ rows: [row()] }); f.click('Explicar voto de CNN dilatada · N · Peso 80 %');
  assert.match(normalized(f.tree), /Salida N 2 · salida AFIB 1/);
  assert.match(normalized(f.tree), /Gana la clase con mayor salida/);
  assert.match(normalized(f.tree), /Aportación a N 80 %/); assert.equal(f.starts, 0);
});
test('UX historical dialog paginates 100 rows in 10 and main card has no history list', () => {
  const rows = Array.from({ length: 100 }, (_, i) => row(i)), f = fixture({ rows });
  assert.equal(nodes(f.tree).filter(n => n.attributes.className === 'expert-history-row').length, 0);
  f.click('Historial (100)'); assert.equal(nodes(f.tree).filter(n => n.attributes.className === 'expert-history-row').length, 10);
  assert.match(normalized(f.tree), /Página 1 de 10/); f.click('Más antiguos'); assert.match(normalized(f.tree), /Página 2 de 10/);
  assert.equal(f.starts, 0); assert.equal(f.stops, 0);
});
test('UX selecting old history preserves original identity and source without inference; latest return works', () => {
  const old = row(), latest = row(1), f = fixture({ state: 'ACTIVE', session: { session_id: old.session_id }, rows: [old, latest] });
  f.click('Historial (2)'); f.selectHistoryInterval('0–10 s');
  assert.equal(nodes(f.tree).some(n => n.type === 'dialog'), false); assert.match(normalized(f.tree), /Histórico Registro 203 · 0–10 s/);
  f.click('Volver al último'); assert.match(normalized(f.tree), /Último analizado Registro 203 · 10–20 s/);
  assert.equal(f.starts, 0); assert.equal(f.stops, 0);
});
test('UX closing history conserves session and latest display', () => {
  const r = row(), f = fixture({ state: 'ACTIVE', session: { session_id: r.session_id }, rows: [r] });
  f.click('Historial (1)'); f.close(); assert.equal(f.props.criterion.session.session_id, r.session_id);
  assert.match(normalized(f.tree), /Último analizado/); assert.equal(f.stops, 0);
});
test('UX explanation is pinned to its original receipt while new results arrive', () => {
  const r = row(), f = fixture({ rows: [r] }); f.click('¿Por qué esta decisión?'); f.props.criterion.rows.push(row(1)); f.render();
  const modal = nodes(f.tree).find(n => n.type === 'dialog'); assert.match(normalized(modal), /Registro 203 · 0–10 s/);
  assert.doesNotMatch(normalized(modal), /10–20 s/);
});
test('UX history snapshot does not reorder its page when a new result arrives', () => {
  const f = fixture({ rows: Array.from({ length: 48 }, (_, i) => row(i)) }); f.click('Historial (48)');
  f.props.criterion.rows.push(row(48)); f.render(); const modal = nodes(f.tree).find(n => n.type === 'dialog');
  assert.match(normalized(modal), /48 intervalos/); assert.doesNotMatch(normalized(modal), /480–490 s/);
});
test('A one-page history identifies its source, distinguishes missing votes and keeps neutral results', () => {
  const partial = row(), missing = row(1);
  partial.result = { status: 'inconclusive', agreement: { N: 1, AFIB: 1, unavailable: 2 }, vote_mass: { N: .3, AFIB: .2 } };
  missing.result = null;
  const f = fixture({ rows: [partial, missing] });
  f.click('Historial (2)');
  const modal = nodes(f.tree).find(n => n.type === 'dialog');
  const entries = nodes(modal).filter(n => n.attributes.className === 'expert-history-row');
  assert.match(normalized(modal), /Registro 203 · 2 intervalos/);
  assert.doesNotMatch(normalized(modal), /Más antiguos|Más recientes/);
  assert.match(entries[0].attributes['aria-label'], /10–20 s.*No disponible.*Recuento no disponible/);
  assert.match(entries[1].attributes['aria-label'], /0–10 s.*No concluyente.*1 N · 1 AFIB · 2 sin voto/);
  f.selectHistoryInterval('0–10 s');
  f.click('¿Por qué esta decisión?');
  assert.match(normalized(f.tree), /Apoyo parcial · faltan votos N 30 % AFIB 20 %/);
  assert.match(expertAgreement(partial.result), /Falta una respuesta válida/);
  assert.equal(f.starts, 0);
});
test('UX same-source stopped receipts are historical but incompatible sources show no previous result', () => {
  const r = row();
  for (const state of ['FINISHED', 'STOPPED', 'IDLE', 'ERROR']) assert.equal(expertIsHistorical(r, { rows: [r], session: { session_id: r.session_id }, state }), true);
  const f = fixture({ state: 'ACTIVE', session: { session_id: r.session_id }, rows: [r] }, { visibleSourceRef: null });
  assert.match(normalized(f.tree), /No disponible para esta fuente/); assert.doesNotMatch(normalized(f.tree), /Registro 203|AFIB|Historial|Histórico/);
});
test('UX a previous session receipt is historical while new active session waits', () => {
  const f = fixture({ state: 'ACTIVE', session: { session_id: 'new' }, rows: [row()] }); assert.match(normalized(f.tree), /Histórico/);
});
test('UX no available prediction is invented for unavailable, missing or tied results', () => {
  for (const status of ['unavailable', 'inconclusive']) {
    const r = row(); r.result.status = status; r.result.decision = null; const f = fixture({ rows: [r] });
    assert.equal(normalized(nodes(f.tree).find(n => n.attributes.className === 'expert-decision-label')), status === 'inconclusive' ? 'No concluyente' : 'No disponible');
  }
  assert.equal(expertDecisionLabel({ status: 'unavailable', error: 'bad' }), 'No disponible');
});
test('UX a missing expert and exact tie are explicitly distinct', () => {
  const r = row(); r.result.status = 'unavailable'; assert.match(expertAgreement(r.result), /Falta/);
  r.result.status = 'inconclusive'; assert.match(expertAgreement(r.result), /Empate ponderado/);
});
test('UX minority winner is explained without recomputing a supplied decision', () => {
  const r = row(); r.result.agreement = { N: 1, AFIB: 3 }; r.result.decision = 'N';
  assert.match(expertMajorityNote(r.result), /clase con más votos difiere del resultado/);
  const f = fixture({ rows: [r] }); assert.equal(normalized(nodes(f.tree).find(n => n.attributes.className === 'expert-decision-label')), 'N');
  f.click('¿Por qué esta decisión?'); assert.match(normalized(f.tree), /clase con más votos difiere del resultado/);
});
test('UX tiny positive and zero weights remain distinguishable', () => {
  assert.notEqual(expertPercent(1e-12), expertPercent(0)); assert.match(expertPercent(1e-12), /E-10/);
  const r = row(); r.result.experts[0].weight = 0; const f = fixture({ rows: [r] }); f.click('Explicar voto de Ensemble de 3 CNN · AFIB · Peso 0 %');
  assert.match(normalized(f.tree), /peso cero no influye/);
});
test('UX export preserves full public window identity and hashes and never mutates original', () => {
  const r = row(), original = JSON.stringify(r), data = expertTechnicalExport(r);
  assert.equal(data.binding.window_id, r.binding.window_id); assert.equal(data.session_id, r.session_id);
  assert.equal(data.policy.sha256, r.policy.sha256); assert.equal(data.experts[0].native_rule.threshold, .215);
  assert.equal(data.experts[0].fit_metrics.macro_f1, .8); assert.equal(JSON.stringify(r), original);
});
test('UX export drops raw vectors, credentials, paths and unexpected nested payloads', () => {
  const r = row(); r.X = [9, 8]; r.password = 'secret'; r.result.execution.raw = [1, 2]; r.result.experts[0].raw_signal = [3, 4];
  r.binding.execution_id = '/home/user/secret'; r.result.experts[0].preparation_ref = 'private/artifact';
  const serialized = JSON.stringify(expertTechnicalExport(r));
  assert.doesNotMatch(serialized, /DO-NOT-EXPORT|secret|raw_signal|\/home\/|private\/|password/);
  assert.equal(expertTechnicalExport(r).binding.execution_id, null);
});
test('UX technical export bounds arrays and disallows unsafe numeric values', () => {
  const r = row(); r.result.experts = Array.from({ length: 100 }, () => ({ ...r.result.experts[0], native_logits: [1, Infinity, 99], checkpoint_sha256s: Array(100).fill('b'.repeat(64)) }));
  const data = expertTechnicalExport(r); assert.equal(data.experts.length, 16); assert.equal(data.experts[0].checkpoint_sha256s.length, 6);
  assert.deepEqual(data.experts[0].native_logits, [1, null]);
});
test('UX technical view is readable, exports only on request, and never exposes receipt paths', () => {
  const f = fixture({ rows: [row()] }); f.click('¿Por qué esta decisión?'); f.click('Información técnica de esta decisión');
  const body = normalized(f.tree); assert.match(body, /Cálculo medido 0,42 s/); assert.match(body, /no incluye la adquisición/);
  assert.doesNotMatch(body, /private\/|JSON|DO-NOT-EXPORT/); assert.equal(nodes(f.tree).some(n => n.type === 'pre'), false);
  assert.equal(f.starts, 0); assert.equal(f.stops, 0); assert.ok(ExpertTechnicalDetails({ row: null }));
});
test('UX no scientific state changes when explanatory expert or theme representation changes', () => {
  const r = row(), original = JSON.stringify(r), f = fixture({ rows: [r] }); f.click('Explicar voto de CNN dilatada · N · Peso 80 %');
  f.props.theme = 'light'; f.render(); f.props.theme = 'dark'; f.render(); assert.equal(JSON.stringify(r), original);
  assert.equal(f.starts, 0); assert.equal(f.stops, 0);
});
test('UX bounded history and actions handle empty, invalid page and unknown status', () => {
  assert.equal(expertHistoryPage([], 100).page, 0); assert.equal(expertHistoryPage([row()], -5).rows.length, 1);
  assert.equal(expertAction('STOPPING').disabled, true); assert.equal(expertTechnicalExport(null), null);
});
test('UX finite EOF has a specific recovery hint instead of misleading source incompatibility', () => {
  const f = fixture({ state: 'INCOMPATIBLE', message: 'No queda un segmento completo de 10 s. Retrocede en Replay.' });
  assert.match(normalized(f.tree), /Retrocede en Replay/); assert.doesNotMatch(normalized(f.tree), /Selecciona MIT-BIH/);
});
test('UX diagnostic preserves actionable cause but never prints internal path or credential strings', () => {
  for (const [message, expected] of [['Segmento incompleto o con calidad insuficiente', /no se envió/],
    ['No se ha recibido la identidad de la sesión iniciada', /Comprueba el servicio antes de recargar/],
    ['Segmento omitido: límite de cola alcanzado', /cola/], ['identidad no verificable', /identidad/],
    ['network offline /home/jorge/private/password', /conectar/], ['timeout /private/secret', /tiempo/]]) {
    assert.match(expertDiagnostic(message), expected); assert.doesNotMatch(expertDiagnostic(message), /home|private|password|secret/);
  }
});
test('UX selecting the latest receipt through history is still an explicit historical consultation', () => {
  const r = row(), f = fixture({ state: 'ACTIVE', session: { session_id: r.session_id }, rows: [r] });
  f.click('Historial (1)'); f.selectHistoryInterval('0–10 s');
  assert.match(normalized(f.tree), /Histórico Registro/); assert.doesNotMatch(normalized(f.tree), /Último analizado/);
  f.click('Volver al último'); assert.match(normalized(f.tree), /Último analizado/);
});


test('Correction MIT-BIH to CSV clears result, votes and open technical dialog before any effect', () => {
  const r = row(), f = fixture({ state: 'ACTIVE', rows: [r] }, { visibleSourceRef: r.binding.source_ref, visibleSourceKey: 'mitbih-203', sourceCompatible: true });
  f.click('Explicar voto de CNN dilatada · N · Peso 80 %'); f.click('Información técnica de esta decisión');
  f.props.sourceCompatible = false; f.props.visibleSourceRef = null; f.props.visibleSourceKey = 'csv-1'; f.render();
  assert.doesNotMatch(normalized(f.tree), /AFIB|Registro 203|Historial|Apoyo ponderado|Volver a la explicación/);
  assert.equal(nodes(f.tree).some(n => n.type === 'dialog' || n.attributes.className === 'expert-vote'), false);
  assert.equal(f.starts, 0); assert.equal(f.stops, 0);
});
test('Correction MIT-BIH to Directo hides previous analysis while STOP awaits confirmation', () => {
  const f = fixture({ state: 'STOPPING', rows: [row()] }, { sourceCompatible: false, visibleSourceKey: 'directo', visibleSourceRef: null });
  assert.match(normalized(f.tree), /Confirmando parada/); assert.match(normalized(f.tree), /No disponible para esta fuente/);
  assert.doesNotMatch(normalized(f.tree), /AFIB|Registro 203|Historial/);
  const action = nodes(f.tree).find(n => n.attributes.className?.includes('expert-context-action')); assert.equal(action.attributes.disabled, true);
});
test('Correction incompatible source after STOP failure offers only safe retry and no old votes', () => {
  const f = fixture({ state: 'STOP_UNCONFIRMED', message: 'Parada sin confirmar', rows: [row()] }, { sourceCompatible: false, visibleSourceKey: 'csv' });
  assert.match(normalized(f.tree), /Parada sin confirmar/); assert.doesNotMatch(normalized(f.tree), /AFIB|Registro 203|Historial/);
  f.click('Reintentar parada'); assert.equal(f.stops, 1); assert.equal(f.starts, 0);
});
test('Correction returning to MIT-BIH cannot reopen retired technical or history selection', () => {
  const r = row(), f = fixture({ rows: [r], resetGeneration: 0 }, { sourceCompatible: true, visibleSourceKey: 'mitbih-203' });
  f.click('Historial (1)'); f.selectHistoryInterval('0–10 s'); f.click('¿Por qué esta decisión?');
  f.props.sourceCompatible = false; f.props.visibleSourceKey = 'csv'; f.props.criterion.rows = []; f.props.criterion.resetGeneration = 1; f.render();
  f.props.sourceCompatible = true; f.props.visibleSourceKey = 'mitbih-203'; f.props.criterion.resetGeneration = 2; f.render();
  assert.equal(nodes(f.tree).some(n => n.type === 'dialog'), false); assert.doesNotMatch(normalized(f.tree), /Registro 203|AFIB|Histórico/);
  assert.match(normalized(f.tree), /Iniciar/); assert.equal(f.starts, 0);
});
test('Correction new record and channel immediately reject previous bound rows', () => {
  const r = row(), f = fixture({ rows: [r] }, { sourceCompatible: true, visibleSourceRef: r.binding.source_ref, visibleSourceKey: '203-MLII' });
  f.click('¿Por qué esta decisión?'); f.props.visibleSourceKey = '108-MLII'; f.props.visibleSourceRef = 'mitbih_original/1.0.0/108'; f.render();
  assert.doesNotMatch(normalized(f.tree), /Registro 203|AFIB/); assert.equal(nodes(f.tree).some(n => n.type === 'dialog'), false);
  f.props.visibleSourceRef = r.binding.source_ref; f.props.visibleSourceKey = '203-V1';
  f.props.visibleSourceIdentity = { ...r.binding, channel_ref: 'V1' }; f.render(); assert.doesNotMatch(normalized(f.tree), /Registro 203|AFIB/);
});
test('Correction seek generation clears selected history and pinned explanation in the same render', () => {
  const f = fixture({ rows: [row(), row(1)], resetGeneration: 0 }, { sourceCompatible: true, visibleSourceKey: '203-MLII' });
  f.click('Historial (2)'); f.selectHistoryInterval('0–10 s'); f.click('¿Por qué esta decisión?');
  f.props.criterion.resetGeneration = 1; f.props.criterion.rows = []; f.props.criterion.state = 'STOPPING'; f.render();
  assert.equal(nodes(f.tree).some(n => n.type === 'dialog'), false); assert.doesNotMatch(normalized(f.tree), /Registro 203|AFIB|Volver al último/);
});
test('Correction pause within source preserves receipt and selected expert despite execution change', () => {
  const r = row(), identity = { ...r.binding, execution_id: 'before' }, f = fixture({ state: 'ACTIVE', rows: [r], resetGeneration: 0 },
    { sourceCompatible: true, visibleSourceKey: 'same-source', visibleSourceRef: r.binding.source_ref, visibleSourceIdentity: identity });
  f.click('Explicar voto de CNN dilatada · N · Peso 80 %'); f.props.criterion.state = 'STOPPED'; f.props.visibleSourceIdentity = { ...identity, execution_id: 'after' }; f.render();
  assert.match(normalized(f.tree), /CNN 1D multiescala dilatada · N/); assert.equal(nodes(f.tree).some(n => n.type === 'dialog'), true);
  assert.equal(f.starts, 0); assert.equal(f.stops, 0);
});
test('Correction redundant source render keeps a valid decision and explanation', () => {
  const f = fixture({ rows: [row()], resetGeneration: 0 }, { sourceCompatible: true, visibleSourceKey: '203' });
  f.click('Explicar voto de CNN dilatada · N · Peso 80 %'); f.render(); f.render(); assert.equal(nodes(f.tree).some(n => n.type === 'dialog'), true);
  assert.match(normalized(f.tree), /CNN 1D multiescala dilatada · N/); assert.equal(f.starts, 0);
});
test('Correction technical back is a real button and preserves selected expert and support', () => {
  const f = fixture({ rows: [row()] }); f.click('Explicar voto de CNN dilatada · N · Peso 80 %'); f.click('Información técnica de esta decisión');
  const back = nodes(f.tree).find(n => n.attributes.className === 'tool-button expert-back-button');
  assert.ok(back); assert.equal(back.type, 'button'); back.attributes.onClick(); f.render();
  const modal = nodes(f.tree).find(n => n.type === 'dialog'); assert.match(normalized(modal), /Registro 203 · 0–10 s/);
  assert.match(normalized(modal), /CNN 1D multiescala dilatada · N/); assert.equal(f.starts, 0); assert.equal(f.stops, 0);
});
test('Correction explanation includes decision, received agreement and both masses', () => {
  const f = fixture({ rows: [row()] }); f.click('¿Por qué esta decisión?');
  const modal = nodes(f.tree).find(n => n.type === 'dialog'); assert.match(normalized(modal), /1 de 2 modelos vota N/);
  assert.match(normalized(modal), /Apoyo ponderado N 80 % AFIB 20 %/);
  assert.equal(nodes(modal).filter(n => n.attributes.className === 'expert-individual').length, 1);
});

test('Source admission explains concrete ADC requirements without exposing an inference start', () => {
  const f = fixture({ state:'IDLE' }, {sourceCompatible:false,sourceReadiness:{message:'Entrada ADC pendiente de calibración y derivación verificadas.',requirements:['Falta calibración ADC → mV acreditada.','Falta verificar la derivación del dispositivo.'],serviceMessage:null}});
  assert.match(normalized(f.tree),/ADC pendiente de calibración/);assert.match(normalized(f.tree),/Ver requisitos/);assert.match(normalized(f.tree),/no ejecuta modelos/);
  assert.equal(nodes(f.tree).filter(n=>n.attributes.className?.includes('expert-context-action')).length,0);assert.equal(f.starts,0);assert.equal(f.stops,0);
});
test('Source admission cannot hide pending STOP or restore an old decision', () => {
 const f=fixture({state:'STOP_UNCONFIRMED',rows:[row()],message:'Parada sin confirmar'},{sourceCompatible:false,sourceReadiness:{message:'Entrada ADC pendiente de calibración.',requirements:['Falta calibración.'],serviceMessage:'Servicio de admisión no disponible.'}});
 assert.match(normalized(f.tree),/Parada/);assert.match(normalized(f.tree),/ADC pendiente/);assert.doesNotMatch(normalized(f.tree),/Registro 203|Apoyo ponderado/);assert.equal(f.starts,0);
});

test('Automatic expert panel waits without presenting a required start or running a callback', () => {
  let calls = 0;
  const f = fixture({ state:'IDLE' }, { automation:{ phase:'ready', status:'Análisis automático listo', canStop:false,
    stop:()=>calls++, resume:()=>calls++, retry:()=>calls++ } });
  assert.match(normalized(f.tree), /Análisis automático listo/); assert.doesNotMatch(normalized(f.tree), /Iniciar|Inicia el criterio/);
  assert.equal(nodes(f.tree).filter(n=>n.attributes.className?.includes('expert-context-action')).length,0);
  f.render(); assert.equal(calls,0); assert.equal(f.starts,0);
});
test('Automatic expert stop and resume use the supplied manual controls rather than legacy start', () => {
  let stops=0, resumes=0;
  const f=fixture({ state:'ACTIVE' }, { automation:{phase:'active',status:'Análisis activo',canStop:true,
    stop:()=>stops++,resume:()=>resumes++} });
  f.click('Detener análisis'); assert.equal(stops,1); assert.equal(f.stops,0);
  f.props.automation={...f.props.automation,phase:'stopped',status:'Detenido manualmente',manualSuspended:true}; f.props.criterion.state='STOPPED'; f.render();
  assert.match(normalized(f.tree),/Detenido manualmente/); f.click('Reanudar análisis');
  assert.equal(resumes,1); assert.equal(f.starts,0);
});
test('Automatic expert STOP pending and unconfirmed outrank manual resume even on an incompatible source', () => {
  let resumes=0,retries=0;
  const f=fixture({state:'STOPPING'}, {sourceCompatible:false, automation:{phase:'stopped',status:'Detenido manualmente',manualSuspended:true,
    resume:()=>resumes++,retry:()=>retries++}});
  const button=nodes(f.tree).find(n=>n.attributes.className?.includes('expert-context-action'));
  assert.equal(normalized(button),'Deteniendo…');assert.equal(button.attributes.disabled,true);
  assert.doesNotMatch(normalized(f.tree),/Reanudar análisis/);
  f.props.criterion.state='STOP_UNCONFIRMED';f.render();f.click('Reintentar parada');
  assert.equal(retries,1);assert.equal(resumes,0);assert.equal(f.starts,0);
});
test('Automatic expert ADC notice stays compact and the detailed requirements remain explicitly closed', () => {
  const f=fixture({state:'IDLE'}, {sourceCompatible:false,sourceReadiness:{message:'Faltan cinco requisitos físicos.',
    requirements:['Calibración ADC → mV','Derivación','Polaridad','Preparación','Continuidad']},
    automation:{phase:'incompatible',status:'Incompatible',canStop:false}});
  const requirements=nodes(f.tree).find(n=>n.type==='details');assert.ok(requirements);assert.notEqual(requirements.attributes.open,true);
  assert.equal(normalized(nodes(f.tree).find(n=>n.attributes.className?.includes('expert-criterion-status'))),'No disponible para esta fuente');
  assert.match(normalized(f.tree),/Pendiente de calibración del dispositivo/);assert.equal(normalized(nodes(requirements).find(n=>n.type==='summary')),'Ver requisitos');
  assert.equal(nodes(f.tree).filter(n=>n.attributes.className?.includes('expert-context-action')).length,0);assert.equal(f.starts,0);
});
test('Automatic expert rendering and historical consultation cannot resume a manually suspended analysis', () => {
  let resumes=0;
  const f=fixture({state:'STOPPED',rows:[row()]}, {automation:{phase:'stopped',status:'Detenido manualmente',manualSuspended:true,resume:()=>resumes++}});
  f.click('Historial (1)');f.close();f.props.criterion.rows.push(row(1));f.props.theme='light';f.render();
  assert.equal(resumes,0);assert.equal(f.starts,0);assert.match(normalized(f.tree),/Reanudar análisis/);
});
