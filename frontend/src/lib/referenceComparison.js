// Read-only comparison sidecar. No value returned by this module is an input
// to a model, an eligibility gate, a threshold or a replacement prediction.
import { OWN_V3_ID } from './ownV3Contract.js';
const integer = Number.isSafeInteger;
const text = value => typeof value === 'string' && value.length > 0;
const MITBIH = /^mitbih_original\/1\.0\.0\/(\d{3})$/;
const SOURCE = ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref'];
const BINDING = [...SOURCE, 'execution_id', 'window_id', 'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'];
const LABELS = new Map([['(N', 'N'], ['N', 'N'], ['(AFIB', 'AFIB'], ['AFIB', 'AFIB']]);
const clone = value => JSON.parse(JSON.stringify(value));

export function isMitbihComparisonEntry(entry) { return entry?.model_id === OWN_V3_ID && MITBIH.test(entry?.window?.source_ref || ''); }

export function referenceLabel(reference) {
  return reference.label || (reference.status === 'unavailable' ? 'No disponible' : 'No comparable');
}

/** Captured at the validated library producer, BEFORE annotations are stripped
 * from inference HTTP input. Only interval labels and their authority survive;
 * amplitudes, raw paths and features never enter the retained sidecar. */
export function createReferenceEvidence(window, annotations) {
  const provenance = annotations?.comparison_provenance;
  if (provenance?.schema !== 'mitbih_reference_provenance/1') return null;
  const scale = window?.timebase?.ticks_per_second ?? window?.ticks_per_second;
  return {
    schema: 'mitbih_window_reference/1', binding: Object.fromEntries(BINDING.map(key => [key, window?.[key] ?? null])),
    ticks_per_second: scale ?? null, record_id: window?.identity?.record_id ?? annotations.record_id,
    annotation_set_id: annotations.annotation_set_id, annotation_type: annotations.annotation_type,
    source_id: annotations.source_id, signal_epoch_id: annotations.signal_epoch_id, clock_id: annotations.clock_id,
    provenance: clone(provenance),
    intervals: Array.isArray(annotations.intervals) ? annotations.intervals
      .filter(row => row.end_tick > window.start_tick && row.start_tick < window.end_tick)
      .map(row => ({ start_tick: row.start_tick, end_tick: row.end_tick, label: row.label })) : null
  };
}

function authorized(evidence, binding, now) {
  const p = evidence?.provenance, record = MITBIH.exec(binding?.source_ref || '')?.[1];
  if (evidence?.schema !== 'mitbih_window_reference/1' || !record ||
      p?.schema !== 'mitbih_reference_provenance/1' || p.authorized !== true ||
      p.verified_by !== 'mitbih_reference_catalog/1.0.0+library_page' ||
      !['train', 'validation'].includes(p.split) || p.record_id !== record || evidence.record_id !== record ||
      evidence.source_id !== binding.source_ref || evidence.signal_epoch_id !== binding.signal_epoch_id ||
      evidence.clock_id !== binding.clock_id || evidence.annotation_set_id !== `${binding.source_ref}/atr` ||
      !['rhythm', 'RHYTHM'].includes(evidence.annotation_type) ||
      !SOURCE.every(key => text(binding[key]) && p[key] === binding[key]) ||
      p.clock_id !== `${binding.source_ref}/clock/source-index` || p.signal_epoch_id !== `${binding.source_ref}/epoch/0` ||
      !['MLII', 'V1', 'V2', 'V4', 'V5'].includes(p.channel_name) || p.channel_ref !== p.channel_name ||
      !BINDING.every(key => evidence.binding?.[key] === binding[key]) ||
      !text(binding.execution_id) || !text(binding.window_id) || !text(p.producer_run_ref) ||
      p.ticks_per_second !== 360 || evidence.ticks_per_second !== 360 ||
      !integer(binding.start_tick) || !integer(binding.end_tick) || binding.end_tick <= binding.start_tick ||
      !integer(p.scope?.start_tick) || !integer(p.scope?.end_tick) ||
      binding.start_tick < p.scope.start_tick || binding.end_tick > p.scope.end_tick ||
      !integer(p.scope.channel_index) || !Array.isArray(p.scope.channels) || !p.scope.channels.includes(p.scope.channel_index)) return false;
  return p.expires_at === null && p.view_policy === 'mitbih_local_development_view/1.0.0' ||
    Number.isFinite(Date.parse(p.expires_at)) && Date.parse(p.expires_at) > now;
}

function sameSource(context, evidence) {
  const p = context?.provenance;
  return p && SOURCE.every(key => p[key] === evidence?.binding?.[key]) &&
    p.record_id === evidence.record_id && p.producer_run_ref === evidence.provenance?.producer_run_ref;
}

/** Late references may fill the SAME validated producer/run; they cannot move
 * a prediction to another execution or re-label a preserved model result. */
function referenceFor(evidence, binding, context, now) {
  if (!authorized(evidence, binding, now)) return { status: 'unavailable', label: null, reason: 'authority_or_identity' };
  let intervals = evidence.intervals;
  if ((!Array.isArray(intervals) || intervals.length === 0) && context?.schema === 'mitbih_reference_context/1' && sameSource(context, evidence) &&
      Array.isArray(context.intervals)) {
    const candidate = { ...evidence, provenance: context.provenance, intervals: context.intervals };
    if (authorized(candidate, binding, now)) intervals = candidate.intervals;
  }
  if (!Array.isArray(intervals)) return { status: 'unavailable', label: null, reason: 'missing_annotation' };
  let frontier = binding.start_tick;
  const labels = new Set();
  for (const row of intervals) {
    if (!integer(row.start_tick) || !integer(row.end_tick) || row.end_tick <= row.start_tick) {
      return { status: 'unavailable', label: null, reason: 'invalid_coverage' };
    }
    if (row.end_tick <= binding.start_tick || row.start_tick >= binding.end_tick) continue;
    const start = Math.max(binding.start_tick, row.start_tick), end = Math.min(binding.end_tick, row.end_tick);
    if (start !== frontier) return { status: 'unavailable', label: null, reason: 'incomplete_or_overlapping_coverage' };
    frontier = end;
    if (row.label === null || row.label === '' || ['UNKNOWN', 'unknown', '?', '(UNK'].includes(row.label)) {
      return { status: 'unavailable', label: null, reason: 'unknown_annotation' };
    }
    labels.add(LABELS.get(row.label) || `other:${row.label}`);
  }
  if (frontier !== binding.end_tick) return { status: 'unavailable', label: null, reason: 'incomplete_coverage' };
  if (labels.size !== 1 || [...labels].some(label => label.startsWith('other:'))) {
    return { status: 'not_comparable', label: null, reason: labels.size > 1 ? 'mixed_rhythms' : 'outside_target' };
  }
  return { status: 'comparable', label: [...labels][0], reason: null };
}

function expertEvidence(row) {
  return createReferenceEvidence({ ...row?.binding, identity: { record_id: row?.record_id }, ticks_per_second: 360 }, row?.reference);
}

function matchingCriterion(row, evidence, entry, now) {
  const b = row?.binding, w = entry.window, result = row?.result;
  const reference = expertEvidence(row);
  if (!authorized(reference, b, now) || !authorized(evidence, w, now) ||
      !text(row.session_id) || row.session_id !== result?.session_id ||
      !validV3Prediction(entry) ||
      !SOURCE.every(key => b[key] === w[key]) || b.start_tick !== w.start_tick || b.end_tick !== w.end_tick ||
      result.interval?.start_tick !== w.start_tick || result.interval?.end_tick !== w.end_tick ||
      result.interval?.ticks_per_second !== 360 ||
      !BINDING.every(key => result.binding?.[key] === b[key]) ||
      !text(result.execution?.receipt_ref) || !['real', 'archived'].includes(result.execution?.kind) ||
      reference.provenance.producer_run_ref !== evidence.provenance.producer_run_ref) return false;
  // Producer executions/window IDs deliberately differ between the independent
  // V3 and criterion builders. Their accredited common run and EXACT support,
  // rather than accidental cursor proximity or session-string equality, bind them.
  return true;
}

function validV3Prediction(entry) {
  const w = entry?.window, result = entry?.result;
  return result?.status === 'available' && ['N', 'AFIB'].includes(result.predicted_class) &&
    text(entry.session_id) && entry.session_id === result.session_id &&
    result.window_ref === w?.window_id && result.execution_id === w.execution_id &&
    result.source_ref === w.source_ref && result.signal_epoch_id === w.signal_epoch_id && result.clock_id === w.clock_id &&
    result.interval?.start_tick === w.start_tick && result.interval.end_tick === w.end_tick && result.interval.ticks_per_second === 360;
}

export function rhythmReferenceComparison({ entry, criterionRows = [], referenceContext = null, historical = false, now = Date.now() } = {}) {
  if (!isMitbihComparisonEntry(entry)) return null;
  const window = entry.window, evidence = entry.expected?.reference_evidence;
  const sourceChanged = referenceContext?.provenance && evidence &&
    !SOURCE.every(key => referenceContext.provenance[key] === evidence.binding?.[key]);
  const reference = !historical && sourceChanged
    ? { status: 'unavailable', label: null, reason: 'source_changed' }
    : referenceFor(evidence, window, referenceContext, now);
  const v3 = validV3Prediction(entry) ? entry.result.predicted_class : null;
  const matched = !sourceChanged ? criterionRows.filter(row => matchingCriterion(row, evidence, entry, now)) : [];
  // Ambiguous multiple receipts are not silently collapsed to the last result.
  const row = matched.length === 1 ? matched[0] : null;
  const criterion = row ? row.result.status === 'available' && ['N', 'AFIB'].includes(row.result.decision)
    ? row.result.decision : row.result.status === 'inconclusive' ? 'No concluyente' : 'No disponible' : null;
  const agreement = reference.status === 'comparable' && v3 ? reference.label === v3 ? 'Coincidencia del ensemble' : 'Discrepancia del ensemble' : null;
  return { recordId: MITBIH.exec(window.source_ref)[1], reference, v3, criterion,
    criterionRow: row, agreement,
    criterionAgreement: reference.status === 'comparable' && ['N', 'AFIB'].includes(criterion)
      ? criterion === reference.label ? 'Coincidencia del criterio' : 'Discrepancia del criterio' : null,
    split: evidence?.provenance?.split || null, historical };
}
