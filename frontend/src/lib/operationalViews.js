// Presentation choices only. None participates in a source or session identity.
export const OPERATIONAL_VIEWS = Object.freeze([
  { id: 'monitor', label: 'Monitor', description: 'ECG y análisis en paralelo' },
  { id: 'focus', label: 'Panorámica', description: 'ECG ampliado · controles laterales e indicadores debajo' },
  { id: 'review', label: 'Revisión', description: 'Historial lateral · detalle del intervalo debajo del ECG' }
]);

export function operationalViewForKey(current, key) {
  const index = OPERATIONAL_VIEWS.findIndex(view => view.id === current);
  if (index < 0) return null;
  if (key === 'Home') return OPERATIONAL_VIEWS[0].id;
  if (key === 'End') return OPERATIONAL_VIEWS.at(-1).id;
  const direction = key === 'ArrowRight' ? 1 : key === 'ArrowLeft' ? -1 : 0;
  return direction ? OPERATIONAL_VIEWS[(index + direction + OPERATIONAL_VIEWS.length) % OPERATIONAL_VIEWS.length].id : null;
}
