// Architectures from docs/ml/{e5c_fuentes_admision,e5a_inventario_modelos_ritmo}.md.
// The receipt, inference and archive APIs keep their original identifiers.
const models = new Map([
  ['V3', { name: 'Ensemble de 3 CNN 1D multiescala', short: 'Ensemble de 3 CNN' }],
  ['C1', { name: 'CNN 1D residual multiescala', short: 'CNN multiescala' }],
  ['C2', { name: 'CNN 1D multiescala dilatada', short: 'CNN dilatada' }],
  ['FCN', { name: 'FCN 1D de Wang', short: 'FCN' }],
  ['TCN', { name: 'TCN causal', short: 'TCN' }],
  ['TST', { name: 'Transformer para series temporales (TST)' }],
  ['SVM', { name: 'SVM con núcleo RBF' }],
  ['LGBM', { name: 'LightGBM' }],
  ['own-nafib-multiscale-v1', { name: 'CNN 1D multiescala · decisión por clase de mayor puntuación' }],
  ['own-nafib-multiscale-v2', { name: 'CNN 1D multiescala · umbral de decisión' }]
]);

function modelFor(id) {
  if (id === 'own-nafib-c1-mean3-v3') return models.get('V3');
  if (id === 'fcn-wang-seed42') return models.get('FCN');
  const checkpoint = /^(C1|C2|FCN)_(42|43|44)$/.exec(id);
  return models.get(checkpoint ? checkpoint[1] : id);
}

export function rhythmModelName(id, fallback) {
  return modelFor(id)?.name ?? fallback ?? id;
}

export function rhythmModelShortName(id, fallback) {
  const model = modelFor(id);
  return model?.short ?? model?.name ?? fallback ?? id;
}
