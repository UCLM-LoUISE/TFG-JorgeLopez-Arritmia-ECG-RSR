// The editable reference is inclusive. The two project limits stay fixed.
const LOW_CONSIGNA = 25;
const HIGH_CONSIGNA = 200;
export const DEFAULT_FC_REFERENCE = Object.freeze({ lower: 60, upper: 100 });
const numberFormat = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 1 });

function limitNumber(value) {
  if (typeof value === 'number') return value;
  if (typeof value === 'string' && /^\d+$/.test(value.trim())) return Number(value.trim());
  return NaN;
}

export function parseFcReferenceDraft(draft) {
  const lower = limitNumber(draft?.lower);
  const upper = limitNumber(draft?.upper);
  const errors = {};
  if (!Number.isInteger(lower) || lower <= LOW_CONSIGNA || lower > HIGH_CONSIGNA - 2)
    errors.lower = `Introduce un entero entre ${LOW_CONSIGNA + 1} y ${HIGH_CONSIGNA - 2} lpm.`;
  if (!Number.isInteger(upper) || upper < LOW_CONSIGNA + 2 || upper >= HIGH_CONSIGNA)
    errors.upper = `Introduce un entero entre ${LOW_CONSIGNA + 2} y ${HIGH_CONSIGNA - 1} lpm.`;
  if (!errors.lower && !errors.upper && upper <= lower)
    errors.upper = 'El límite superior debe ser mayor que el inferior.';
  return { reference: errors.lower || errors.upper ? null : { lower, upper }, errors };
}

export function formatFcRange({ lower, upper } = DEFAULT_FC_REFERENCE) {
  return `${lower}–${upper} lpm`;
}

export function fcColorLegend(reference = DEFAULT_FC_REFERENCE) {
  return Object.freeze([
    { tone: 'cyan', range: `${LOW_CONSIGNA} a <${reference.lower} lpm`, meaning: 'Bajo la referencia' },
    { tone: 'green', range: formatFcRange(reference), meaning: 'En referencia' },
    { tone: 'orange', range: `>${reference.upper} a ${HIGH_CONSIGNA} lpm`, meaning: 'Sobre la referencia' },
    { tone: 'red', range: `<${LOW_CONSIGNA} o >${HIGH_CONSIGNA} lpm`, meaning: 'Límites del proyecto' },
    { tone: 'neutral', range: 'Sin FC válida', meaning: 'No disponible (—)' }
  ].map(item => Object.freeze(item)));
}

export const FC_COLOR_LEGEND = fcColorLegend();

/** Contextual display, not a diagnostic or effort scale. Compare before rounding. */
export function heartRatePresentation(value, { usable = true, profile = false, reason = 'Sin estimación',
  reference = DEFAULT_FC_REFERENCE } = {}) {
  if (!usable || typeof value !== 'number' || !Number.isFinite(value) || value <= 0)
    return { value: '—', tone: 'neutral', label: reason };
  const text = numberFormat.format(value);
  // If display rounding lands on a boundary, retain the side of the actual reading.
  const boundary = [LOW_CONSIGNA, reference.lower, reference.upper, HIGH_CONSIGNA]
    .find(limit => value !== limit && text === String(limit));
  const display = boundary === undefined ? text : `${value < boundary ? '<' : '>'}${text}`;
  if (!profile) return { value: display, tone: 'neutral', label: 'Sin perfil' };
  if (value < LOW_CONSIGNA) return { value: display, tone: 'red', label: 'Consigna baja' };
  if (value < reference.lower) return { value: display, tone: 'cyan', label: 'Por debajo de referencia' };
  if (value <= reference.upper) return { value: display, tone: 'green', label: 'Dentro de referencia' };
  if (value <= HIGH_CONSIGNA) return { value: display, tone: 'orange', label: 'Por encima de referencia' };
  return { value: display, tone: 'red', label: 'Consigna alta' };
}
