import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { transformSync } from 'rolldown/utils';
import { createReferenceEvidence, rhythmReferenceComparison } from './referenceComparison.js';
import { alignExpected, projectWindow, windowBinding } from './inferenceClient.js';
import { expertRequestWindow } from './expertCriterion.js';
import { ownLibraryWindow } from './ownModelWindow.js';
import { createLibraryReplay } from './mitbihLibrary.js';
import { V3_CONTEXT_PROFILES, V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';

// Artificial amplitudes/annotations and simulated accepted responses. These
// tests neither read a physiological signal nor execute trained checkpoints.
const source = 'mitbih_original/1.0.0/201';
const provenance = () => ({ schema: 'mitbih_reference_provenance/1',
  verified_by: 'mitbih_reference_catalog/1.0.0+library_page', authorized: true,
  source_ref: source, record_id: '201', group_id: '201-202', split: 'train',
  signal_epoch_id: `${source}/epoch/0`, clock_id: `${source}/clock/source-index`, channel_ref: 'MLII', channel_name: 'MLII',
  ticks_per_second: 360, producer_run_ref: `${source}/library-run/4`,
  scope: { start_tick: 0, end_tick: 650000, channel_index: 0, channels: [0, 1] },
  expires_at: null, view_policy: 'mitbih_local_development_view/1.0.0' });

function fixture({ label = '(N', intervals, context = 10, stride = 10, start = 3600, prediction = 'N' } = {}) {
  const profile = V3_CONTEXT_PROFILES.find(item => item.context_seconds === context && item.stride_seconds === stride);
  assert.ok(profile);
  const signal = { identity: { source_type: 'annotated_reference', source_id: source, record_id: '201', group_id: '201-202' },
    signal_epoch_id: `${source}/epoch/0`, split: 'train',
    channel: { index: 0, name: 'MLII', lead: 'MLII', unit: 'mV', channel_id: 'MLII' },
    timebase: { clock_id: `${source}/clock/source-index`, ticks_per_second: 360, grid_origin_tick: 0 } };
  const end = start + context * 360;
  const labels = intervals === undefined ? [{ start_tick: start, end_tick: end, label }] : intervals;
  const window = ownLibraryWindow({ record_id: '201', generation: 4, start_tick: start, end_tick: end, eligible: true,
    temporal_policy_ref: profile.ref, X: Array.from({ length: context * 360 }, (_, i) => i % 11 / 100) }, signal, labels, provenance());
  const binding = windowBinding(window);
  const entry = { model_id: 'own-nafib-c1-mean3-v3', session_id: 'v3-accepted-session', binding,
    window: { ...binding, ticks_per_second: 360 }, expected: alignExpected(window, window.annotations),
    result: { ...binding, session_id: 'v3-accepted-session', status: 'available', predicted_class: prediction,
      result_kind: 'model', window_ref: window.window_id, interval: { start_tick: start, end_tick: end, ticks_per_second: 360 } } };
  return { window, entry, signal, labels };
}

function criterionFor(original, { decision = 'N', start = original.window.start_tick, run = 4 } = {}) {
  const { window: sample } = fixture({ start });
  const window = { ...sample, execution_id: `expert-library-${run}` };
  window.annotations.comparison_provenance.producer_run_ref = `${source}/library-run/${run}`;
  const binding = windowBinding(window);
  return { binding, session_id: 'criterion-accepted-session', record_id: '201', reference: window.annotations,
    result: { status: 'available', decision, session_id: 'criterion-accepted-session', binding,
      interval: { start_tick: start, end_tick: start + 3600, ticks_per_second: 360 },
      execution: { kind: 'real', receipt_ref: 'fixture-receipt-not-a-real-inference' } } };
}
const compare = (sample, options = {}) => rhythmReferenceComparison({ entry: sample.entry, ...options });

test('reference 01: a completely N window is comparable to its independent original prediction', () => {
  const view = compare(fixture()); assert.equal(view.reference.label, 'N'); assert.equal(view.agreement, 'Coincidencia del ensemble');
});
test('reference 02: a completely AFIB window retains AFIB', () => {
  const view = compare(fixture({ label: '(AFIB', prediction: 'AFIB' })); assert.equal(view.reference.label, 'AFIB');
});
test('reference 03: mixed N and AFIB are not a binary truth', () => {
  const sample = fixture({ intervals: [{ start_tick: 3600, end_tick: 5400, label: '(N' }, { start_tick: 5400, end_tick: 7200, label: '(AFIB' }] });
  assert.equal(compare(sample).reference.status, 'not_comparable'); assert.equal(compare(sample).agreement, null);
});
test('reference 04: N to AFIB to nodal to N inside one interval is a transition', () => {
  const sample = fixture({ intervals: ['(N', '(AFIB', '(NOD', '(N'].map((label, index) => ({ start_tick: 3600 + index * 900, end_tick: 4500 + index * 900, label })) });
  assert.equal(compare(sample).reference.reason, 'mixed_rhythms');
});
test('reference 05: NOD, AFL and other out-of-target rhythms are never converted to N', () => {
  for (const label of ['(NOD', '(AFL', '(VT', '(SVTA']) {
    const view = compare(fixture({ label })); assert.equal(view.reference.status, 'not_comparable'); assert.equal(view.reference.label, null);
  }
});
test('reference 06: absent annotations stay unavailable despite a compatible prediction', () => {
  const view = compare(fixture({ intervals: null })); assert.equal(view.reference.status, 'unavailable'); assert.equal(view.v3, 'N');
});
test('reference 07: incomplete, overlapping and unknown coverage are unavailable', () => {
  for (const intervals of [[], [{ start_tick: 3601, end_tick: 7200, label: '(N' }], [{ start_tick: 3600, end_tick: 7199, label: '(N' }],
    [{ start_tick: 3600, end_tick: 6000, label: '(N' }, { start_tick: 5900, end_tick: 7200, label: '(N' }],
    [{ start_tick: 3600, end_tick: 7200, label: null }]]) assert.equal(compare(fixture({ intervals })).reference.status, 'unavailable');
});
test('reference 08: V3 10/10 uses the exact ten-second support', () => {
  const sample = fixture(); assert.equal(sample.window.end_tick - sample.window.start_tick, 3600); assert.equal(compare(sample).reference.label, 'N');
});
test('reference 09: V3 10/5 retains ten seconds and can pair an exactly coincident criterion support', () => {
  const sample = fixture({ stride: 5 }); const view = compare(sample, { criterionRows: [criterionFor(sample)] });
  assert.equal(view.reference.label, 'N'); assert.equal(view.criterion, 'N');
});
test('reference 10: V3 7/5 references seven seconds and does not pair a ten-second criterion', () => {
  const sample = fixture({ context: 7, stride: 5, start: 1080 });
  assert.equal(sample.window.end_tick - sample.window.start_tick, 2520);
  assert.equal(compare(sample, { criterionRows: [criterionFor(sample, { start: 0 })] }).criterion, null);
  assert.equal(compare(sample).reference.label, 'N');
});
test('reference 11: V3 5/5 references five seconds and does not pair a ten-second criterion', () => {
  const sample = fixture({ context: 5, stride: 5 }); assert.equal(sample.window.end_tick - sample.window.start_tick, 1800);
  assert.equal(compare(sample, { criterionRows: [criterionFor(sample)] }).criterion, null); assert.equal(compare(sample).reference.label, 'N');
});
test('reference 12: fixed criterion 10/10 preserves its own session and producer execution', () => {
  const sample = fixture(), row = criterionFor(sample);
  assert.equal(row.binding.temporal_policy_ref, V3_DEFAULT_TEMPORAL_REF);
  assert.notEqual(row.binding.execution_id, sample.entry.window.execution_id);
  assert.notEqual(row.session_id, sample.entry.session_id);
  assert.equal(compare(sample, { criterionRows: [row] }).criterion, 'N');
});
test('reference 13: same original support and accredited common run allow the third column', () => {
  const sample = fixture({ prediction: 'AFIB' }); const view = compare(sample, { criterionRows: [criterionFor(sample)] });
  assert.equal(view.v3, 'AFIB'); assert.equal(view.criterion, 'N'); assert.equal(view.criterionAgreement, 'Coincidencia del criterio');
});
test('reference 14: nearby times, different supports, datasets, channels, epochs and executions never pair', () => {
  const sample = fixture();
  const wrong = [criterionFor(sample, { start: 3601 }), criterionFor(sample, { run: 3 })];
  for (const [key, value] of [['source_ref', 'mitbih_original/1.0.0/203'], ['channel_ref', 'V1'], ['clock_id', 'other-clock'], ['signal_epoch_id', 'other-epoch'], ['execution_id', 'other-execution']]) {
    const row = criterionFor(sample); row.binding = { ...row.binding, [key]: value }; wrong.push(row);
  }
  for (const row of wrong) assert.equal(compare(sample, { criterionRows: [row] }).criterion, null);
});
test('reference 15: changing record does not restore an older reference as current', () => {
  const sample = fixture(); const context = { schema: 'mitbih_reference_context/1', provenance: { ...provenance(), source_ref: 'mitbih_original/1.0.0/203', record_id: '203' }, intervals: sample.labels };
  const view = compare(sample, { referenceContext: context, criterionRows: [criterionFor(sample)] });
  assert.equal(view.reference.reason, 'source_changed'); assert.equal(view.criterion, null);
});
test('reference 16: missing authority, expiry, forbidden split and wrong set cannot supply truth', () => {
  for (const mutate of [p => { p.authorized = false; }, p => { p.split = 'test'; }, p => { p.expires_at = '2000-01-01'; },
    p => { p.scope.channels = [1]; }, p => { p.scope.end_tick = 6000; }, p => { p.verified_by = 'untrusted'; }]) {
    const sample = fixture(); mutate(sample.entry.expected.reference_evidence.provenance); assert.equal(compare(sample).reference.status, 'unavailable');
  }
  const sample = fixture(); sample.entry.expected.reference_evidence.annotation_set_id = 'foreign/atr'; assert.equal(compare(sample).reference.status, 'unavailable');
  delete sample.entry.expected.reference_evidence; assert.equal(compare(sample).reference.status, 'unavailable');
});
test('reference 17: a later authorized annotation can fill the same window without changing its prediction', () => {
  const sample = fixture({ intervals: null, prediction: 'N' }); const result = structuredClone(sample.entry.result);
  const context = { schema: 'mitbih_reference_context/1', provenance: provenance(), intervals: [{ start_tick: 3600, end_tick: 7200, label: '(AFIB' }] };
  assert.equal(compare(sample).reference.status, 'unavailable');
  assert.equal(compare(sample, { referenceContext: context }).reference.label, 'AFIB');
  assert.deepEqual(sample.entry.result, result);
  context.provenance.producer_run_ref = `${source}/library-run/5`;
  assert.equal(compare(sample, { referenceContext: context }).reference.status, 'unavailable');
});
test('reference 18: disagreement stays visible; AFIB reference and N prediction are never corrected to agree', () => {
  const sample = fixture({ label: '(AFIB', prediction: 'N' }), before = JSON.stringify(sample.entry);
  const view = compare(sample, { criterionRows: [criterionFor(sample, { decision: 'AFIB' })] });
  assert.equal(view.reference.label, 'AFIB'); assert.equal(view.v3, 'N'); assert.equal(view.agreement, 'Discrepancia del ensemble');
  assert.equal(view.criterion, 'AFIB'); assert.equal(JSON.stringify(sample.entry), before);
});
test('reference sidecars and future reference updates never enter either classifier request', () => {
  const sample = fixture(); const original = projectWindow(sample.window), expert = expertRequestWindow(sample.window);
  sample.window.annotations.intervals[0].label = '(AFIB'; sample.window.annotations.comparison_provenance.authorized = false;
  assert.deepEqual(projectWindow(sample.window), original); assert.deepEqual(expertRequestWindow(sample.window), expert);
  assert.equal(JSON.stringify(original).includes('comparison_provenance'), false);
  assert.equal(JSON.stringify(expert).includes('annotation_set_id'), false);
  assert.deepEqual(original.X, expert.X); assert.equal(original.X.length, 3600);
});
test('historical annotation stays attached to accepted support when current bounded annotation cache advances', () => {
  const sample = fixture({ label: '(AFIB' }); const context = { schema: 'mitbih_reference_context/1', provenance: provenance(),
    intervals: [{ start_tick: 7200, end_tick: 10800, label: '(N' }] };
  assert.equal(compare(sample, { referenceContext: context, historical: true }).reference.label, 'AFIB');
});
test('a duplicated or mismatched receipt is not silently chosen for the third comparison column', () => {
  const sample = fixture(), row = criterionFor(sample);
  assert.equal(compare(sample, { criterionRows: [row, structuredClone(row)] }).criterion, null);
  row.result.session_id = 'other-session'; assert.equal(compare(sample, { criterionRows: [row] }).criterion, null);
  sample.entry.result.interval.end_tick++; assert.equal(compare(sample).v3, null);
});
test('read-only comparison renders unavailable, disagreement and training provenance without clinical alarm', async () => {
  const url = new URL('../components/ReferenceComparison.jsx', import.meta.url);
  const code = (await readFile(url, 'utf8')).replace('../lib/referenceComparison.js', new URL('./referenceComparison.js', import.meta.url).href);
  const transformed = transformSync(url.pathname, code, { lang: 'jsx', jsx: { runtime: 'classic', pragma: 'React.createElement' } });
  const { ReferenceComparison } = await import(`data:text/javascript;base64,${Buffer.from(`import React from ${JSON.stringify(new URL('../../node_modules/react/index.js', import.meta.url).href)};\n${transformed.code}`).toString('base64')}`);
  const sample = fixture({ label: '(AFIB' });
  const html = renderToStaticMarkup(React.createElement(ReferenceComparison, { entry: sample.entry, criterionRows: [criterionFor(sample)], historical: true }));
  assert.match(html, /Referencia anotada/); assert.match(html, /Predicción del ensemble/); assert.match(html, /Criterio de expertos/);
  assert.match(html, /Discrepancia del ensemble/); assert.match(html, /Registro de entrenamiento/);
  const missing = fixture({ intervals: null }); assert.match(renderToStaticMarkup(React.createElement(ReferenceComparison, { entry: missing.entry })), /Referencia no disponible/);
  const adc = { window: { source_ref: 'ecg-device' } }; assert.equal(renderToStaticMarkup(React.createElement(ReferenceComparison, { entry: adc })), '');
});

const catalog = JSON.parse(await readFile(new URL('../../../backend/src/research/mitbihCatalog.json', import.meta.url), 'utf8'));
function libraryRecord() { return { ...structuredClone(catalog.records.find(row => row.record_id === '201')), authorized: true, annotations_authorized: true,
  scope: { start_tick: 0, end_tick: 18000, channels: [0, 1], amplitudes: true }, expires_at: null, view_policy: 'mitbih_local_development_view/1.0.0' }; }
function syntheticPage(query) {
  const record = libraryRecord(), start = query.start_tick, end = start + query.count, signal = fixture().signal;
  return { kind: 'library_page', artificial: false, inference_authorized: false, start_tick: start, end_tick: end,
    source_end_tick: 650000, scope: record.scope, expires_at: null, end_of_scope: end === record.scope.end_tick, end_of_source: false,
    signal: { ...signal, identity: { ...signal.identity, group_id: record.group_id }, channel: { ...signal.channel, index: query.channel }, representation: 'raw',
      samples: { values: Array.from({ length: query.count }, (_, i) => i % 9 / 100), time_ticks: Array.from({ length: query.count }, (_, i) => start + i), source_indices: Array.from({ length: query.count }, (_, i) => start + i) } },
    annotations: [{ start_tick: start, end_tick: end, label: '(AFIB' }] };
}
const flush = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
test('validated library producer gives both consumers one comparison run but separate execution IDs', async () => {
  const v3 = [], criterion = [], replay = createLibraryReplay({ readPage: async q => syntheticPage(q), onAnalyticalWindow: w => v3.push(w), onExpertWindow: w => criterion.push(w) });
  await replay.load(libraryRecord(), 0); replay.play(); for (let i = 0; i < 10; i++) { await replay.advance(1000); await flush(); }
  assert.equal(v3.length, 1); assert.equal(criterion.length, 1);
  assert.notEqual(v3[0].execution_id, criterion[0].execution_id);
  const a = createReferenceEvidence(v3[0], v3[0].annotations), b = createReferenceEvidence(criterion[0], criterion[0].annotations);
  assert.equal(a.provenance.producer_run_ref, b.provenance.producer_run_ref);
  assert.equal(a.provenance.authorized, true); assert.equal(replay.getState().referenceContext.provenance.producer_run_ref, a.provenance.producer_run_ref);
  assert.equal(a.intervals[0].label, '(AFIB'); replay.cancel();
});
test('pause, seek, restart and reload renew the common reference run, keeping original tick identity', async () => {
  const replay = createLibraryReplay({ readPage: async q => syntheticPage(q) }); await replay.load(libraryRecord(), 0);
  let old = replay.getState().referenceContext.provenance.producer_run_ref;
  for (const action of [() => replay.pause(), () => replay.seek(3600), () => replay.seek(0), () => replay.load(libraryRecord(), 0)]) {
    await action(); const next = replay.getState().referenceContext.provenance;
    assert.notEqual(next.producer_run_ref, old); assert.equal(next.clock_id, `${source}/clock/source-index`); old = next.producer_run_ref;
  }
  replay.cancel(); assert.equal(replay.getState().referenceContext, null);
});
