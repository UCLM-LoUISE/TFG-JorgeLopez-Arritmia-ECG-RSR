// Read-only E5-B inspection. This module never loads checkpoints, acquires ECG,
// starts a session or changes the operational V3 resident.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const express = require('express');

const INDEX_SCHEMA = 'e5b-archive-index/1.0';
const DECISIONS_SCHEMA = 'e5b-archive-decisions/1.0';
const RECORDS = new Set(['108', '116', '118', '203', '209', '212', '217', '233']);
const METHODS = new Set(['uniform', 'macro_f1', 'joint']);
const LEVELS = new Set(['A', 'B', 'C_flat', 'C_hier']);
const HASH = /^[a-f0-9]{64}$/;
const TOLERANCE = 1e-10;
const unavailable = message => Object.assign(new Error(message), { code: 'E5B_ARCHIVE_UNAVAILABLE', statusCode: 503 });
function requireValue(condition, message) { if (!condition) throw unavailable(message); }
function near(actual, expected) { return Number.isFinite(actual) && Math.abs(actual - expected) <= TOLERANCE; }
function text(value) { return typeof value === 'string' && value.length > 0; }
function probability(value) { return Number.isFinite(value) && value >= 0 && value <= 1; }

// Paths originate only in the local configuration and signed-by-hash index,
// never in query parameters. Reject symlinks and traversal at every component.
function archivePath(repoRoot, requested) {
  const root = path.resolve(repoRoot, 'private/e5b-comite-expertos');
  const target = path.resolve(repoRoot, requested);
  const relative = path.relative(root, target);
  requireValue(relative && !relative.startsWith('..') && !path.isAbsolute(relative), 'Ruta de archivo E5-B fuera del directorio permitido.');
  const relativeRepo = path.relative(path.resolve(repoRoot), target);
  let current = path.resolve(repoRoot);
  for (const part of relativeRepo.split(path.sep)) {
    current = path.join(current, part);
    requireValue(!fs.lstatSync(current).isSymbolicLink(), 'No se admiten enlaces simbólicos en el archivo E5-B.');
  }
  return target;
}
function readJson(file, maximumBytes) {
  const stat = fs.statSync(file);
  requireValue(stat.isFile() && stat.size <= maximumBytes, 'El archivo E5-B excede el límite de lectura.');
  const bytes = fs.readFileSync(file);
  return { value: JSON.parse(bytes.toString('utf8')), hash: crypto.createHash('sha256').update(bytes).digest('hex') };
}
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
function validateExpert(expert, checkpoints, ids) {
  requireValue(text(expert?.id) && text(expert.label) && text(expert.family) && !ids.has(expert.id), 'Experto ausente o duplicado.');
  ids.add(expert.id);
  requireValue(['available', 'unavailable'].includes(expert.status) && probability(expert.nominal_weight) && probability(expert.effective_weight), 'Estado o peso de experto inválido.');
  if (expert.status === 'unavailable') {
    requireValue(expert.transformed_score == null && expert.vote == null && expert.contribution == null, 'Una ausencia no puede contener una predicción inventada.');
    return;
  }
  requireValue(probability(expert.transformed_score) && expert.vote === (expert.transformed_score > 0.5 ? 'AFIB' : 'N')
    && near(expert.contribution, expert.effective_weight * expert.transformed_score), 'Score, voto o contribución de experto inconsistente.');
  if (expert.leaves?.length) {
    requireValue(expert.leaves.length <= 14, 'Demasiadas hojas en el bloque.');
    for (const leaf of expert.leaves) validateExpert(leaf, checkpoints, ids);
    requireValue(expert.leaves.every(leaf => leaf.status === 'available')
      && expert.leaves.every(leaf => near(leaf.nominal_weight, 1 / expert.leaves.length))
      && near(expert.leaves.reduce((sum, leaf) => sum + leaf.nominal_weight, 0), 1)
      && near(expert.leaves.reduce((sum, leaf) => sum + leaf.effective_weight, 0), expert.effective_weight)
      && near(expert.leaves.reduce((sum, leaf) => sum + leaf.nominal_weight * leaf.transformed_score, 0), expert.transformed_score), 'La familia no conserva la media interna y los pesos efectivos.');
  } else {
    const hashes = expert.checkpoint_sha256s || [expert.checkpoint_sha256];
    requireValue(Array.isArray(hashes) && hashes.length && hashes.every(hash => HASH.test(hash) && !checkpoints.has(hash))
      && new Set(hashes).size === hashes.length, 'Checkpoint ausente o contado más de una vez.');
    hashes.forEach(hash => checkpoints.add(hash));
    requireValue(Number.isFinite(expert.native_score) && text(expert.native_kind) && text(expert.preparation)
      && text(expert.calibrator?.id) && HASH.test(expert.calibrator?.sha256)
      && Array.isArray(expert.calibrator?.adjustment_participants) && expert.calibrator.adjustment_participants.length > 0, 'Falta procedencia del score o calibrador.');
  }
}
function validateDecision(row, configuration) {
  const i = row?.identity, r = row?.result;
  requireValue(text(row?.id) && row.configuration_id === configuration.id && i?.split === 'validation' && RECORDS.has(i.record_id)
    && i.participant_id === i.record_id && i.dataset === 'mitbih' && text(i.version) && i.channel === 'MLII' && i.unit === 'mV'
    && ['source_ref', 'clock_id', 'signal_epoch_id', 'execution_id', 'session_id', 'window_id'].every(key => text(i[key]))
    && Number.isSafeInteger(i.start_tick) && i.start_tick >= 0 && Number.isSafeInteger(i.end_tick)
    && i.sample_rate === 360 && i.duration_seconds === 10 && i.stride_seconds === 10 && i.end_tick - i.start_tick === 3600,
  'Identidad o soporte E5-B no autorizado.');
  requireValue(['N', 'AFIB'].includes(row.reference?.label) && METHODS.has(row.weighting?.method)
    && row.weighting.method === configuration.weighting && text(row.weighting.explanation)
    && text(row.weighting.vector_id) && Array.isArray(row.weighting.adjustment_participants)
    && !row.weighting.adjustment_participants.includes(i.participant_id), 'Referencia o población de ajuste incompatible.');
  requireValue(Array.isArray(row.experts) && row.experts.length > 0 && row.experts.length <= 14, 'No hay un conjunto de expertos válido.');
  const checkpoints = new Set(), ids = new Set();
  row.experts.forEach(expert => validateExpert(expert, checkpoints, ids));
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
    && missing.every(id => r.missing.includes(id)), 'No se admite renormalización silenciosa ante un experto ausente.');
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
function publicConfiguration(item) {
  return Object.fromEntries(['id', 'label', 'level', 'weighting', 'fold', 'count'].map(key => [key, item[key]]));
}
function createCommitteeArchive({ repoRoot, indexPath = process.env.ECG_E5B_ARCHIVE_INDEX } = {}) {
  let cache = null;
  function index() {
    requireValue(indexPath, 'Revisión archivada no disponible. Configura el archivo local E5-B verificado. V3 sigue disponible.');
    const location = archivePath(repoRoot, indexPath), loaded = readJson(location, 2 * 1024 * 1024), doc = loaded.value;
    requireValue(doc.schema === INDEX_SCHEMA && text(doc.archive_id) && text(doc.title) && HASH.test(doc.manifest_sha256)
      && Array.isArray(doc.configurations) && doc.configurations.length > 0 && doc.configurations.length <= 32, 'Índice archivado E5-B incompatible.');
    const ids = new Set();
    for (const config of doc.configurations) {
      requireValue(text(config.id) && !ids.has(config.id) && text(config.label) && LEVELS.has(config.level)
        && METHODS.has(config.weighting) && ['P_to_Q', 'Q_to_P'].includes(config.fold)
        && Number.isSafeInteger(config.count) && config.count >= 0 && config.count <= 1154
        && text(config.decisions_file) && !path.isAbsolute(config.decisions_file) && !config.decisions_file.split(/[\\/]/).includes('..')
        && HASH.test(config.decisions_sha256), 'Configuración del índice incompatible.');
      ids.add(config.id);
    }
    return { doc, location, hash: loaded.hash };
  }
  function rows(configurationId) {
    const state = index(), config = state.doc.configurations.find(item => item.id === configurationId);
    requireValue(config, 'Configuración archivada desconocida.');
    const location = archivePath(repoRoot, path.join(path.dirname(state.location), config.decisions_file));
    // Hash on every access; replacing a file cannot retain a previously accepted
    // cached result. Keep at most one decoded configuration in memory.
    const loaded = readJson(location, 96 * 1024 * 1024);
    requireValue(loaded.hash === config.decisions_sha256, 'El archivo de decisiones ha cambiado respecto al índice.');
    if (cache?.key !== `${state.hash}:${config.id}:${loaded.hash}`) {
      const value = loaded.value;
      requireValue(value.schema === DECISIONS_SCHEMA && value.configuration_id === config.id && Array.isArray(value.decisions)
        && value.decisions.length === config.count, 'Inventario de decisiones incoherente.');
      const ids = new Set();
      for (const row of value.decisions) { validateDecision(row, config); requireValue(!ids.has(row.id), 'Identidad de decisión duplicada.'); ids.add(row.id); }
      cache = { key: `${state.hash}:${config.id}:${loaded.hash}`, rows: value.decisions };
    }
    return { rows: cache.rows, config, archive_id: state.doc.archive_id };
  }
  return {
    catalog() { const { doc, hash } = index(); return { schema: INDEX_SCHEMA, status: 'available', archive_id: doc.archive_id,
      title: doc.title, manifest_sha256: doc.manifest_sha256, index_sha256: hash, provenance: doc.provenance,
      configurations: doc.configurations.map(publicConfiguration) }; },
    list(query = {}) {
      const known = new Set(['configuration', 'record', 'expert', 'outcome', 'start', 'end', 'offset']);
      requireValue(Object.keys(query).every(key => known.has(key)) && Object.values(query).every(value => typeof value === 'string'), 'Filtros de revisión no válidos.');
      const data = rows(query.configuration);
      const offset = query.offset == null ? 0 : Number(query.offset);
      const start = query.start === undefined || query.start === '' ? null : Number(query.start);
      const end = query.end === undefined || query.end === '' ? null : Number(query.end);
      requireValue(Number.isSafeInteger(offset) && offset >= 0 && offset <= 1154
        && (start === null || Number.isFinite(start) && start >= 0) && (end === null || Number.isFinite(end) && end >= 0)
        && (start === null || end === null || end > start), 'Rango temporal o página inválidos.');
      requireValue(!query.outcome || ['TP', 'TN', 'FP', 'FN', 'unavailable'].includes(query.outcome), 'Caso de revisión desconocido.');
      const filtered = data.rows.filter(row => (!query.record || row.identity.record_id === query.record)
        && (!query.expert || row.experts.some(item => item.id === query.expert || item.leaves?.some(leaf => leaf.id === query.expert)))
        && (!query.outcome || outcome(row) === query.outcome)
        && (start === null || row.identity.end_tick / 360 > start) && (end === null || row.identity.start_tick / 360 < end));
      const experts = new Map();
      for (const row of data.rows) for (const item of row.experts.flatMap(item => [item, ...(item.leaves || [])])) experts.set(item.id, item.label);
      return { archive_id: data.archive_id, configuration: publicConfiguration(data.config), total: filtered.length, offset, page_size: 20,
        records: [...new Set(data.rows.map(row => row.identity.record_id))].sort(), experts: [...experts].map(([id, label]) => ({ id, label })),
        decisions: filtered.slice(offset, offset + 20).map(row => ({ id: row.id, identity: row.identity, reference: row.reference,
          result: row.result, agreement: row.agreement, outcome: outcome(row) })) };
    },
    detail(configurationId, id) { const data = rows(configurationId), decision = data.rows.find(row => row.id === id);
      requireValue(decision, 'Decisión archivada no encontrada.'); return { archive_id: data.archive_id, decision }; }
  };
}
function createCommitteeArchiveRouter(options) {
  const router = express.Router(), archive = createCommitteeArchive(options);
  router.use((_req, res, next) => { res.set('Cache-Control', 'no-store'); next(); });
  const respond = handler => (req, res) => {
    try { res.json(handler(req)); }
    catch (error) { res.status(error.statusCode || 503).json({ status: 'unavailable', code: error.code || 'E5B_ARCHIVE_UNAVAILABLE',
      error: error.code ? error.message : 'El archivo E5-B no está disponible o no ha superado la verificación.' }); }
  };
  router.get('/catalog', respond(() => archive.catalog()));
  router.get('/decisions', respond(req => archive.list(req.query)));
  router.get('/decisions/:configuration/:id', respond(req => archive.detail(req.params.configuration, req.params.id)));
  return router;
}
module.exports = { createCommitteeArchive, createCommitteeArchiveRouter, validateDecision, agreementFor, outcome, TOLERANCE };
