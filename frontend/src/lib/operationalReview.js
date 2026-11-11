import { arrhythmiaEntryKey } from './arrhythmiaOverlay.js';
import { OWN_V3_ID } from './ownV3Contract.js';
import { expertDecisionLabel, expertRowKey } from './expertCriterionPresentation.js';
import { formatOriginalInterval } from './inferencePresentation.js';

const SOURCE = ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref'];
const text = value => typeof value === 'string' && value.length > 0;
const sourceMatches = (binding, context) => SOURCE.every(key => text(context?.[key]) && binding?.[key] === context[key]);
const validSupport = (binding, scale) => Number.isSafeInteger(binding?.start_tick) && binding.start_tick >= 0 &&
  Number.isSafeInteger(binding?.end_tick) && binding.end_tick > binding.start_tick && Number.isFinite(scale) && scale > 0;
export const REVIEW_PAGE_SIZE = 8;

/** Presentation identity only, including the reference source fields used by
 * the history filter. Producer generation, cursor, transport, theme and layout
 * are absent: pause/STOP must not erase already accepted historical receipts. */
export function reviewScopeKey(context, referenceContext, libraryActive, resetGeneration = 0) {
  return JSON.stringify([...SOURCE.map(key => context?.[key] ?? null),
    ...SOURCE.map(key => referenceContext?.provenance?.[key] ?? null),
    context?.ticks_per_second ?? null, libraryActive, resetGeneration]);
}

function v3Visible(entry, context) {
  const binding = entry?.window;
  return (entry?.model_id === OWN_V3_ID || !entry?.model_id && entry?.result?.status === 'unavailable') &&
    sourceMatches(binding, context) && text(binding.execution_id) &&
    entry.binding?.execution_id === binding.execution_id &&
    (entry.result?.execution_id == null || entry.result.execution_id === binding.execution_id) &&
    binding.ticks_per_second === context.ticks_per_second && validSupport(binding, binding.ticks_per_second);
}

function criterionVisible(row, context, referenceContext, libraryActive) {
  const binding = row?.binding, current = referenceContext?.provenance, original = row?.reference?.comparison_provenance;
  if (!libraryActive || !/^mitbih_original\/1\.0\.0\/\d{3}$/.test(context?.source_ref || '') ||
      !sourceMatches(binding, context) || !text(binding.execution_id) ||
      !sourceMatches(current, context) || !sourceMatches(original, context) ||
      !text(original?.producer_run_ref)) return false;
  // The two builders have different execution IDs. The validated library run
  // provides their common identity; never equate their sessions by proximity.
  const generation = /\/library-run\/(\d+)$/.exec(original.producer_run_ref)?.[1];
  const scale = row.ticks_per_second ?? row.result?.interval?.ticks_per_second;
  return generation !== undefined && binding.execution_id === `expert-library-${generation}` &&
    scale === context.ticks_per_second && validSupport(binding, scale);
}

/** Input is the clients' bounded, accepted histories, never raw HTTP replies.
 * Missing classifications remain reviewable. No scores/labels determine which
 * rows survive, and previous-source history is intentionally not merged here.
 * Pause/STOP may retire a producer execution but preserve accepted receipts.
 * Their own execution remains verifiable; it need not equal the new producer.
 * A true source/seek reset is owned by the clients and resetGeneration. */
export function reviewEntries({ results = [], criterionRows = [], context, referenceContext, libraryActive = false } = {}) {
  const unique = items => [...new Map(items.map(item => [item.key, item])).values()].slice(-100).reverse();
  return {
    v3: unique(results.filter(entry => v3Visible(entry, context)).map(entry => ({
      kind: 'v3', key: `v3:${arrhythmiaEntryKey(entry)}`, raw: entry,
      interval: formatOriginalInterval(entry.window),
      label: entry.result?.status === 'available' && ['N', 'AFIB'].includes(entry.result.predicted_class)
        ? entry.result.predicted_class : 'No disponible'
    }))),
    criterion: unique(criterionRows.filter(row => criterionVisible(row, context, referenceContext, libraryActive)).map(row => ({
      kind: 'criterion', key: `criterion:${expertRowKey(row)}`, raw: row,
      interval: formatOriginalInterval({ ...row.binding, ticks_per_second: row.ticks_per_second ?? row.result?.interval?.ticks_per_second }),
      label: expertDecisionLabel(row)
    })))
  };
}

export function reviewPage(items, requestedPage = 0) {
  const pages = Math.max(1, Math.ceil(items.length / REVIEW_PAGE_SIZE));
  const page = Math.min(Math.max(0, Number.isSafeInteger(requestedPage) ? requestedPage : 0), pages - 1);
  return { page, pages, items: items.slice(page * REVIEW_PAGE_SIZE, (page + 1) * REVIEW_PAGE_SIZE) };
}
