/** Contextual display, not a diagnostic or effort scale. Compare before rounding. */
export function heartRatePresentation(value, { usable = true, profile = false, reason = 'Sin estimación' } = {}) {
  if (!usable || typeof value !== 'number' || !Number.isFinite(value) || value <= 0)
    return { value: '—', tone: 'neutral', label: reason };
  const text = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 1 }).format(value);
  // Never round across a contextual boundary (e.g. 200.01 -> 200).
  const boundary = [25, 60, 100, 200].find(n => value !== n && Math.round(value * 10) / 10 === n);
  const display = boundary === undefined ? text : `${value < boundary ? '<' : '>'}${boundary}`;
  if (!profile) return { value: display, tone: 'neutral', label: 'Sin perfil' };
  if (value < 25) return { value: display, tone: 'red', label: 'Consigna baja' };
  if (value < 60) return { value: display, tone: 'cyan', label: 'Por debajo de referencia' };
  if (value <= 100) return { value: display, tone: 'green', label: 'Dentro de referencia' };
  if (value <= 200) return { value: display, tone: 'orange', label: 'Por encima de referencia' };
  return { value: display, tone: 'red', label: 'Consigna alta' };
}
