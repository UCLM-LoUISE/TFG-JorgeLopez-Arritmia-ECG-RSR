// One boundary policy for the display, the legend and rounding safeguards.
const FC_BOUNDARIES = Object.freeze([25, 60, 100, 200]);
const [LOW_CONSIGNA, REFERENCE_LOW, REFERENCE_HIGH, HIGH_CONSIGNA] = FC_BOUNDARIES;

export const FC_COLOR_LEGEND = Object.freeze([
  { tone: 'cyan', range: `${LOW_CONSIGNA} a <${REFERENCE_LOW} lpm`, meaning: 'Bajo la referencia' },
  { tone: 'green', range: `${REFERENCE_LOW}–${REFERENCE_HIGH} lpm`, meaning: 'En referencia' },
  { tone: 'orange', range: `>${REFERENCE_HIGH} a ${HIGH_CONSIGNA} lpm`, meaning: 'Sobre la referencia' },
  { tone: 'red', range: `<${LOW_CONSIGNA} o >${HIGH_CONSIGNA} lpm`, meaning: 'Límites del proyecto' },
  { tone: 'neutral', range: 'Sin FC válida', meaning: 'No disponible (—)' }
].map(item => Object.freeze(item)));

/** Contextual display, not a diagnostic or effort scale. Compare before rounding. */
export function heartRatePresentation(value, { usable = true, profile = false, reason = 'Sin estimación' } = {}) {
  if (!usable || typeof value !== 'number' || !Number.isFinite(value) || value <= 0)
    return { value: '—', tone: 'neutral', label: reason };
  const text = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 1 }).format(value);
  // Never round across a contextual boundary (e.g. 200.01 -> 200).
  const boundary = FC_BOUNDARIES.find(n => value !== n && Math.round(value * 10) / 10 === n);
  const display = boundary === undefined ? text : `${value < boundary ? '<' : '>'}${boundary}`;
  if (!profile) return { value: display, tone: 'neutral', label: 'Sin perfil' };
  if (value < LOW_CONSIGNA) return { value: display, tone: 'red', label: 'Consigna baja' };
  if (value < REFERENCE_LOW) return { value: display, tone: 'cyan', label: 'Por debajo de referencia' };
  if (value <= REFERENCE_HIGH) return { value: display, tone: 'green', label: 'Dentro de referencia' };
  if (value <= HIGH_CONSIGNA) return { value: display, tone: 'orange', label: 'Por encima de referencia' };
  return { value: display, tone: 'red', label: 'Consigna alta' };
}
