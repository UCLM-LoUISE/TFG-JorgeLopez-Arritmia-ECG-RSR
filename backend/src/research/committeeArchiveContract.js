// Pure structural checks for archived decisions; no model or calibration execution.
const INDEX_SCHEMA = 'e5b-archive-index/1.0';
const DECISIONS_SCHEMA = 'e5b-archive-decisions/1.0';
const RECORDS = new Set(['108', '116', '118', '203', '209', '212', '217', '233']);
const METHODS = new Set(['uniform', 'macro_f1', 'joint']);
const LEVELS = new Set(['A', 'B', 'C_flat', 'C_hier']);
const FOLDS = Object.freeze({ P_to_Q: { fit: ['108', '118', '209', '203'], evaluate: ['116', '212', '233', '217'] }, Q_to_P: { fit: ['116', '212', '233', '217'], evaluate: ['108', '118', '209', '203'] } });
function sameSet(actual, expected) { return Array.isArray(actual) && actual.length === expected.length && new Set(actual).size === actual.length && actual.every(value => expected.includes(value)); }
const HASH = /^[a-f0-9]{64}$/;
const TOLERANCE = 1e-10;
const unavailable = message => Object.assign(new Error(message), { code: 'E5B_ARCHIVE_UNAVAILABLE', statusCode: 503 });
function requireValue(condition, message) { if (!condition) throw unavailable(message); }
function near(actual, expected) { return Number.isFinite(actual) && Math.abs(actual - expected) <= TOLERANCE; }
function text(value) { return typeof value === 'string' && value.length > 0; }
function probability(value) { return Number.isFinite(value) && value >= 0 && value <= 1; }

function agreementFor(experts) {
  const counts = { N: 0, AFIB: 0, unavailable: 0 }, weight_mass = { N: 0, AFIB: 0 };
  for (const item of experts) {
    if (item.status !== 'available') counts.unavailable++;
    else { counts[item.vote]++; weight_mass[item.vote] += item.effective_weight; }
  }
  const status = counts.unavailable ? 'not_estimable' : counts.N === experts.length ? 'unanimous_N'
    : counts.AFIB === experts.length ? 'unanimous_AFIB' : counts.N === counts.AFIB ? 'tie'
      : counts.N > counts.AFIB ? 'majority_N' : 'majority_AFIB';
  return { status, counts, weight_mass };
}
function validateAgreement(received, experts) {
  const expected = agreementFor(experts);
  requireValue(received?.status === expected.status && ['N', 'AFIB', 'unavailable'].every(key => received.counts?.[key] === expected.counts[key])
    && ['N', 'AFIB'].every(key => near(received.weight_mass?.[key], expected.weight_mass[key])), 'El acuerdo archivado no corresponde a los votos y pesos.');
}
function validateExpert(expert, checkpoints, ids, fold) {
  requireValue(text(expert?.id) && text(expert.label) && text(expert.family) && !ids.has(expert.id), 'Experto ausente o duplicado.');
  ids.add(expert.id);
  requireValue(['available', 'unavailable'].includes(expert.status) && probability(expert.nominal_weight) && probability(expert.effective_weight), 'Estado o peso de experto inválido.');
  if (expert.leaves?.length) {
    requireValue(expert.leaves.length <= 14, 'Demasiadas hojas en el bloque.');
    for (const leaf of expert.leaves) validateExpert(leaf, checkpoints, ids, fold);
    requireValue(expert.leaves.every(leaf => near(leaf.nominal_weight, 1 / expert.leaves.length) && near(leaf.effective_weight, expert.effective_weight / expert.leaves.length))
      && near(expert.leaves.reduce((sum, leaf) => sum + leaf.nominal_weight, 0), 1)
      && near(expert.leaves.reduce((sum, leaf) => sum + leaf.effective_weight, 0), expert.effective_weight), 'La familia no conserva sus pesos internos.');
    const available = expert.leaves.every(leaf => leaf.status === 'available');
    requireValue((expert.status === 'available') === available, 'Estado de familia incompatible con sus hojas.');
    if (available) requireValue(near(expert.leaves.reduce((sum, leaf) => sum + leaf.nominal_weight * leaf.transformed_score, 0), expert.transformed_score), 'La familia no conserva la media interna.');
  } else {
    requireValue(expert.calibrator?.id === `${fold.id}/${expert.id}` && sameSet(expert.calibrator?.adjustment_participants, fold.fit), 'Población o identidad del calibrador incompatible con la evaluación.');
    const hashes = expert.checkpoint_sha256s || [expert.checkpoint_sha256];
    requireValue(Array.isArray(hashes) && hashes.length && hashes.every(hash => HASH.test(hash) && !checkpoints.has(hash))
      && new Set(hashes).size === hashes.length, 'Checkpoint ausente o contado más de una vez.');
    hashes.forEach(hash => checkpoints.add(hash));
    requireValue(text(expert.native_kind) && text(expert.preparation) && HASH.test(expert.calibrator?.sha256), 'Falta procedencia del score o calibrador.');
    if (expert.status === 'available') requireValue(Number.isFinite(expert.native_score), 'Score nativo no finito.');
  }
  if (expert.status === 'unavailable') {
    requireValue(expert.transformed_score == null && expert.vote == null && expert.contribution == null, 'Una ausencia no puede contener una predicción inventada.');
    return;
  }
  requireValue(probability(expert.transformed_score) && expert.vote === (expert.transformed_score > 0.5 ? 'AFIB' : 'N')
    && near(expert.contribution, expert.effective_weight * expert.transformed_score), 'Score, voto o contribución de experto inconsistente.');
}
function validateDecision(row, configuration) {
  const i = row?.identity, r = row?.result;
  const fold = FOLDS[configuration.fold];
  requireValue(fold && LEVELS.has(configuration.level) && METHODS.has(configuration.weighting)
    && configuration.id === `${configuration.fold}/${configuration.level}/${configuration.weighting}`, 'Fold o identidad de configuración E5-B incoherente.');
  requireValue(text(row?.id) && row.configuration_id === configuration.id && i?.split === 'validation' && RECORDS.has(i.record_id)
    && i.participant_id === i.record_id && i.dataset === 'mitbih' && text(i.version) && i.channel === 'MLII' && i.unit === 'mV'
    && ['source_ref', 'clock_id', 'signal_epoch_id', 'execution_id', 'session_id', 'window_id'].every(key => text(i[key]))
    && Number.isSafeInteger(i.start_tick) && i.start_tick >= 0 && Number.isSafeInteger(i.end_tick)
    && i.sample_rate === 360 && i.duration_seconds === 10 && i.stride_seconds === 10 && i.end_tick - i.start_tick === 3600,
  'Identidad o soporte E5-B no autorizado.');
  requireValue(['N', 'AFIB'].includes(row.reference?.label) && METHODS.has(row.weighting?.method)
    && row.weighting.method === configuration.weighting && text(row.weighting.explanation)
    && text(row.weighting.vector_id) && Array.isArray(row.weighting.adjustment_participants)
    && sameSet(row.weighting.adjustment_participants, fold.fit) && sameSet(row.weighting.evaluation_participants, fold.evaluate) && fold.evaluate.includes(i.participant_id), 'Referencia o población de ajuste incompatible.');
  requireValue(Array.isArray(row.experts) && row.experts.length > 0 && row.experts.length <= 14, 'No hay un conjunto de expertos válido.');
  const checkpoints = new Set(), ids = new Set();
  row.experts.forEach(expert => validateExpert(expert, checkpoints, ids, { ...fold, id: configuration.fold }));
  for (const expert of row.experts.flatMap(item => item.leaves || [item])) {
    if (expert.status === 'available') requireValue(expert.calibrator.adjustment_participants.every(id => RECORDS.has(id) && id !== i.participant_id), 'Población del calibrador incompatible con la evaluación.');
  }
  requireValue(near(row.experts.reduce((sum, item) => sum + item.nominal_weight, 0), 1)
    && near(row.experts.reduce((sum, item) => sum + item.effective_weight, 0), 1)
    && row.experts.every(item => near(item.nominal_weight, item.effective_weight)), 'Los pesos archivados no suman uno o se han redistribuido.');
  if (row.weighting.method === 'uniform') requireValue(row.experts.every(item => near(item.effective_weight, 1 / row.experts.length)), 'La etiqueta de pesos iguales no corresponde al vector.');
  requireValue(r?.threshold === 0.5 && r.operator === '>' && Array.isArray(r.missing), 'Regla del comité incorrecta.');
  const missing = row.experts.filter(item => item.status !== 'available').map(item => item.id);
  if (missing.length) requireValue(r.status === 'unavailable' && r.decision == null && r.score == null
    && sameSet(r.missing, missing), 'No se admite renormalización silenciosa ante un experto ausente.');
  else requireValue(r.status === 'available' && !r.missing.length && probability(r.score)
    && near(r.score, row.experts.reduce((sum, item) => sum + item.contribution, 0))
    && r.decision === (r.score > r.threshold ? 'AFIB' : 'N'), 'La decisión archivada no reproduce la suma ponderada.');
  validateAgreement(row.agreement, row.experts);
  if (row.leaf_agreement) validateAgreement(row.leaf_agreement, row.experts.flatMap(item => item.leaves || [item]));
  requireValue(row.explanation?.signal_attribution === 'not_calculated' && row.explanation?.expert_review === 'pending', 'La revisión no acredita atribuciones ni aprobación sanitaria.');
  return row;
}
function outcome(row) {
  if (row.result.status !== 'available') return 'unavailable';
  return row.reference.label === 'AFIB' ? row.result.decision === 'AFIB' ? 'TP' : 'FN' : row.result.decision === 'N' ? 'TN' : 'FP';
}

module.exports = { INDEX_SCHEMA, DECISIONS_SCHEMA, RECORDS, METHODS, LEVELS, HASH, FOLDS, TOLERANCE, unavailable, requireValue, near, text, probability, sameSet, validateDecision, agreementFor, outcome };
