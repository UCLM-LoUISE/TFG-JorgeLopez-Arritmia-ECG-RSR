import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { E2_CATALOG_SHA256, MITBIH_DEMO_CASES, resolveDemoCase } from './mitbihDemoCases.js';

// Catalog metadata only. No samples, detailed test annotations, model output
// or weights are opened to exercise preset identity and authorization checks.
const catalogBytes = await readFile(new URL('../../../backend/src/research/mitbihCatalog.json', import.meta.url));
const catalog = JSON.parse(catalogBytes);
function availableCatalog() {
  return { ...structuredClone(catalog), catalog_sha256: E2_CATALOG_SHA256, inference_authorized: false,
    records: catalog.records.map(row => ({ ...structuredClone(row), authorized: ['train', 'validation'].includes(row.split),
      annotations_authorized: ['train', 'validation'].includes(row.split), inference_authorized: false,
      scope: ['train', 'validation'].includes(row.split) ? { start_tick: 0, end_tick: row.samples_per_channel, channels: [0, 1], amplitudes: true } : null,
      expires_at: null, view_policy: 'mitbih_local_development_view/1.0.0' })) };
}

test('E2 frozen presets match the checked-in metadata and original clock without prediction fields', () => {
  assert.equal(createHash('sha256').update(catalogBytes).digest('hex'), E2_CATALOG_SHA256);
  assert.ok(Object.isFrozen(MITBIH_DEMO_CASES));
  const payload = availableCatalog();
  const expected = [
    ['A', '100', 'mitdb_subject_100', 3600, 18000],
    ['B', '210', 'mitdb_subject_210', 403200, 417600],
    ['C', '201', 'mitdb_subject_201_202', 162000, 198000]
  ];
  for (const [id, recordId, group, start, end] of expected) {
    const preset = MITBIH_DEMO_CASES.find(row => row.id === id);
    assert.ok(Object.isFrozen(preset));
    const selection = resolveDemoCase(payload, id);
    assert.equal(selection.record.record_id, recordId); assert.equal(selection.record.group_id, group);
    assert.equal(selection.record.split, 'train'); assert.equal(selection.channel, 0);
    assert.equal(selection.record.channels[0].name, 'MLII'); assert.equal(selection.record.channels[0].unit, 'mV');
    assert.equal(selection.record.fs_hz, 360);
    assert.deepEqual([selection.range.start_tick, selection.range.end_tick], [start, end]);
    assert.equal(selection.range.case_id, id);
    assert.equal(start % 3600, 0); assert.equal(end % 3600, 0);
    assert.deepEqual(Object.keys(selection).sort(), ['channel', 'range', 'record']);
    assert.ok(!('predicted_class' in preset)); assert.ok(!('score' in preset));
  }
  assert.equal(payload.records.find(row => row.record_id === '202').group_id, expected[2][2]);
});

test('E2 identifies the intermediate nodal rhythm rather than presenting C as a direct N/AFIB/N transition', () => {
  assert.equal(MITBIH_DEMO_CASES.find(row => row.id === 'C').reference, 'N → AFIB → nodal → N');
  assert.notEqual(MITBIH_DEMO_CASES[0].group_id, MITBIH_DEMO_CASES[1].group_id);
});

test('E2 range resolution leaves the grant and frozen protocol unchanged', () => {
  const payload = availableCatalog(), before = structuredClone(payload);
  const first = resolveDemoCase(payload, 'A');
  assert.equal(first.record, payload.records.find(row => row.record_id === '100'));
  assert.deepEqual(first.record.scope, { start_tick: 0, end_tick: 650000, channels: [0, 1], amplitudes: true });
  first.range.end_tick = 650000;
  assert.equal(resolveDemoCase(payload, 'A').range.end_tick, 18000);
  assert.deepEqual(payload, before);
});

for (const changedHash of [null, '', '0'.repeat(64), E2_CATALOG_SHA256.slice(0, -1)]) {
  test(`E2 rejects a missing or changed catalog fingerprint (${String(changedHash).length} characters)`, () => {
    const payload = availableCatalog(); payload.catalog_sha256 = changedHash;
    assert.throws(() => resolveDemoCase(payload, 'A'), /catálogo ha cambiado/);
  });
}

for (const [label, change] of [
  ['test split', row => { row.split = 'test'; row.authorized = false; row.annotations_authorized = false; row.scope = null; }],
  ['changed development split', row => { row.split = 'validation'; }],
  ['amplitude permission missing', row => { row.authorized = false; }],
  ['annotation permission missing', row => { row.annotations_authorized = false; }],
  ['different participant', row => { row.group_id = 'mitdb_subject_other'; }],
  ['different lead', row => { row.channels[0].name = 'V5'; }],
  ['wrong unit', row => { row.channels[0].unit = 'ADC'; }],
  ['channel outside grant', row => { row.scope.channels = [1]; }],
  ['crop start outside grant', row => { row.scope.start_tick = 3601; }],
  ['crop end outside grant', row => { row.scope.end_tick = 17999; }],
  ['amplitudes outside grant', row => { row.scope.amplitudes = false; }]
]) test(`E2 rejects ${label} before yielding a selection`, () => {
  const payload = availableCatalog(); change(payload.records.find(row => row.record_id === '100'));
  assert.throws(() => resolveDemoCase(payload, 'A'));
});

test('E2 cannot resolve an unknown preset or a malformed catalog', () => {
  assert.throws(() => resolveDemoCase(availableCatalog(), 'unknown'), /desconocido/);
  const payload = availableCatalog(); payload.records.pop();
  assert.throws(() => resolveDemoCase(payload, 'A'), /Catálogo/);
  const repeated = availableCatalog(); repeated.records[1].record_id = repeated.records[0].record_id;
  assert.throws(() => resolveDemoCase(repeated, 'A'), /Catálogo/);
});
