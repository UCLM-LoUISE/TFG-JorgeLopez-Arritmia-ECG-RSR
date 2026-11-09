import { requestResearchJson } from './apiConfig.js';

export const ARCHIVE_TITLE = 'Revisión de resultados experimentales archivados';
export const WEIGHT_LABELS = Object.freeze({ uniform: 'Pesos iguales', macro_f1: 'Proporcionales a Macro-F1', joint: 'Rendimiento conjunto' });
export const LEVEL_LABELS = Object.freeze({ A: 'A · control mínimo', B: 'B · multifamilia', C_flat: 'C · checkpoints', C_hier: 'C · familias' });
export const AGREEMENT_LABELS = Object.freeze({ unanimous_N: 'Unanimidad N', unanimous_AFIB: 'Unanimidad AFIB',
  majority_N: 'Mayoría N', majority_AFIB: 'Mayoría AFIB', tie: 'Empate de votos', not_estimable: 'Acuerdo no estimable' });
export const OUTCOME_LABELS = Object.freeze({ TN: 'N acertada · TN', TP: 'AFIB acertada · TP', FP: 'Falso positivo · FP', FN: 'Falso negativo · FN', unavailable: 'No disponible' });
const BASE = '/api/research/committee-archive';
export const archiveCatalog = options => requestResearchJson(`${BASE}/catalog`, options);
export function archiveDecisions(filters, options) {
  const query = new URLSearchParams(Object.entries(filters).filter(([, value]) => value !== '' && value !== null && value !== undefined));
  return requestResearchJson(`${BASE}/decisions?${query}`, options);
}
export const archiveDecision = (configuration, id, options) => requestResearchJson(`${BASE}/decisions/${encodeURIComponent(configuration)}/${encodeURIComponent(id)}`, options);
export const archiveNumber = value => Number.isFinite(value) ? value.toLocaleString('es-ES', { maximumFractionDigits: 4 }) : 'No disponible';
export function archiveInterval(identity) {
  if (!Number.isFinite(identity?.sample_rate) || identity.sample_rate <= 0) return 'Intervalo no disponible';
  return `${archiveNumber(identity.start_tick / identity.sample_rate)}–${archiveNumber(identity.end_tick / identity.sample_rate)} s`;
}
// Presentation only: the server supplied the score, decision, agreement and
// outcome. Never infer a new class from displayed/rounded numbers or labels.
export function disagreementNote(agreement, decision) {
  const majority = { majority_N: 'N', majority_AFIB: 'AFIB' }[agreement?.status];
  return majority && decision && majority !== decision
    ? 'La mayoría de votos difiere de la decisión ponderada. Los pesos y los scores determinan la decisión.' : null;
}
