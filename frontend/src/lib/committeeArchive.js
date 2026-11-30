import { requestResearchJson } from './apiConfig.js';
import { rhythmModelName } from './rhythmModelNames.js';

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
export function archiveExpertName(id, label) {
  if (id?.startsWith('family:')) {
    const family = id.slice('family:'.length);
    const name = rhythmModelName(family);
    return name === family && label ? label : `Familia de ${name}`;
  }
  const name = rhythmModelName(id);
  if (name === id) return label || id;
  const seed = /_(\d+)$/.exec(id);
  return seed ? `${name} · semilla ${seed[1]}` : name;
}
export function archiveNumber(value) {
  if (!Number.isFinite(value)) return 'No disponible';
  if (value === 0) return '0';
  return value.toLocaleString('es-ES', Math.abs(value) < 0.0001
    ? { notation: 'scientific', maximumFractionDigits: 4 }
    : { maximumFractionDigits: 4 });
}
// Describe the archived inventory, never recompute a vote or a decision.
export function archiveInfluence(experts) {
  const count = items => ({
    total: items.length,
    available: items.filter(item => item.status === 'available' && Number.isFinite(item.transformed_score) && ['N', 'AFIB'].includes(item.vote)).length,
    positive: items.filter(item => item.effective_weight > 0).length,
    availablePositive: items.filter(item => item.status === 'available' && Number.isFinite(item.transformed_score) && ['N', 'AFIB'].includes(item.vote) && item.effective_weight > 0).length,
    zero: items.filter(item => item.effective_weight === 0).length,
  });
  const families = experts.filter(item => item.leaves?.length > 0);
  const leaves = items => items.flatMap(item => item.leaves?.length ? leaves(item.leaves) : [item]);
  return { ...count(experts), families: families.length, individuals: experts.length - families.length,
    leaves: families.length ? count(leaves(experts)) : null };
}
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
