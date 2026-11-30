import { validateCatalog } from './mitbihLibrary.js';

// Frozen from original rhythm annotations, before running V3. These labels
// describe the reference, never a prediction or an input to the classifier.
export const E2_CATALOG_SHA256 = 'c1c4c9b1f7861db00f93c048188d542a4aa65e21e4b9f1d48852a8dc45d41a52';
export const MITBIH_DEMO_CASES = Object.freeze([
  Object.freeze({ id: 'A', name: 'Caso N', record_id: '100', group_id: 'mitdb_subject_100',
    start_tick: 3600, end_tick: 18000, rangeLabel: '10–50 s', reference: 'N sostenido' }),
  Object.freeze({ id: 'B', name: 'Caso AFIB', record_id: '210', group_id: 'mitdb_subject_210',
    start_tick: 403200, end_tick: 417600, rangeLabel: '1120–1160 s', reference: 'AFIB sostenida' }),
  Object.freeze({ id: 'C', name: 'Caso mixto', record_id: '201', group_id: 'mitdb_subject_201_202',
    start_tick: 162000, end_tick: 198000, rangeLabel: '450–550 s', reference: 'N → AFIB → nodal → N' })
]);

export function resolveDemoCase(payload, caseId) {
  const preset = MITBIH_DEMO_CASES.find(item => item.id === caseId);
  if (!preset) throw new Error('Caso de demostración desconocido.');
  const catalog = validateCatalog(payload);
  if (catalog.catalog_sha256 !== E2_CATALOG_SHA256) {
    throw new Error('El catálogo ha cambiado. Revisa los casos documentados antes de abrir esta demostración.');
  }
  const record = catalog.records.find(item => item.record_id === preset.record_id);
  if (!record?.authorized || !record.annotations_authorized || record.split !== 'train' ||
      record.group_id !== preset.group_id || record.channels[0]?.name !== 'MLII' ||
      !record.scope?.channels.includes(0) || record.scope.start_tick > preset.start_tick ||
      record.scope.end_tick < preset.end_tick) {
    throw new Error('Este caso necesita la señal MLII y sus anotaciones originales disponibles en el equipo.');
  }
  return { record, channel: 0, range: { start_tick: preset.start_tick, end_tick: preset.end_tick,
    case_id: preset.id, label: `${preset.name} · ${preset.rangeLabel}` } };
}
