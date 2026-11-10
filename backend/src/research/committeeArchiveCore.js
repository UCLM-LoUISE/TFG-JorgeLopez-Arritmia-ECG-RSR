// Worker-only I/O and verification of one archived configuration at a time.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { performance } = require('node:perf_hooks');
const ANCHOR = require('./committeeArchiveAnchor');
const { INDEX_SCHEMA, DECISIONS_SCHEMA, FOLDS, METHODS, LEVELS, HASH, requireValue, near, text, sameSet, validateDecision, outcome } = require('./committeeArchiveContract');
const sha = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const equal = (a, b) => {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length === b.length && a.every((v, i) => equal(v, b[i]));
  if (a && b && typeof a === 'object' && typeof b === 'object') return sameSet(Object.keys(a), Object.keys(b)) && Object.keys(a).every(k => equal(a[k], b[k]));
  return false;
};
function sameFile(a, b) { return a.dev === b.dev && a.ino === b.ino && a.size === b.size && a.mtimeNs === b.mtimeNs && a.ctimeNs === b.ctimeNs; }
function archivePath(repoRoot, requested) {
  requireValue(typeof requested === 'string' && requested.length > 0 && !requested.includes('\0') && !requested.split(/[\\/]/).includes('..'), 'Ruta de archivo E5-B fuera del directorio permitido.');
  const root = path.resolve(repoRoot, 'private/e5b-comite-expertos'), target = path.resolve(repoRoot, requested), relative = path.relative(root, target);
  requireValue(relative && !relative.startsWith('..') && !path.isAbsolute(relative), 'Ruta de archivo E5-B fuera del directorio permitido.');
  return target;
}
function readVerified(repoRoot, file, maximumBytes, stats, hooks = {}, previous = null) {
  const started = performance.now(), target = archivePath(repoRoot, file), parts = target.split(path.sep).filter(Boolean);
  let current = path.parse(target).root;
  const parents = [];
  for (const part of parts) {
    current = path.join(current, part);
    const stat = fs.lstatSync(current, { bigint: true });
    requireValue(!stat.isSymbolicLink(), 'No se admiten enlaces simbólicos en el archivo E5-B.');
    parents.push([current, stat]);
  }
  const before = parents.at(-1)[1];
  requireValue(before.isFile() && before.size <= BigInt(maximumBytes), 'El archivo E5-B excede el límite de lectura.');
  hooks.beforeOpen?.(target); // deterministic artificial race tests; never supplied by HTTP
  const fd = fs.openSync(target, fs.constants.O_RDONLY | fs.constants.O_NOFOLLOW | fs.constants.O_NONBLOCK);
  try {
    requireValue(sameFile(before, fs.fstatSync(fd, { bigint: true })), 'El archivo cambió antes de la lectura.');
    const reused = previous && sameFile(before, previous.stat);
    const bytes = reused ? null : fs.readFileSync(fd);
    hooks.afterRead?.(target);
    requireValue((bytes === null || BigInt(bytes.length) === before.size) && sameFile(before, fs.fstatSync(fd, { bigint: true })), 'El archivo cambió durante la lectura.');
    for (const [parent, prior] of parents) {
      const now = fs.lstatSync(parent, { bigint: true });
      requireValue(!now.isSymbolicLink() && now.dev === prior.dev && now.ino === prior.ino, 'La ruta cambió durante la lectura.');
      if (parent === target) requireValue(sameFile(now, prior), 'El archivo cambió durante la lectura.');
    }
    stats.read_ms += performance.now() - started;
    if (reused) { stats.metadata_hits++; return { bytes: null, hash: previous.hash, stat: before }; }
    const hashStart = performance.now(), hash = sha(bytes);
    stats.hash_ms += performance.now() - hashStart; stats.bytes_read += bytes.length;
    return { bytes, hash, stat: before };
  } finally { fs.closeSync(fd); }
}
// Preserve the original Python numeric lexemes (1.0 / 1e-06) while removing
// insignificant whitespace. Original receipts have sorted keys. Do not hash a
// JS reserialization: it changes those lexemes and therefore the historical hash.
function compactJson(source) {
  let quoted = false, escaped = false, result = '';
  for (const ch of source) {
    if (quoted) { result += ch; if (escaped) escaped = false; else if (ch === '\\') escaped = true; else if (ch === '"') quoted = false; }
    else if (ch === '"') { quoted = true; result += ch; }
    else if (!/\s/.test(ch)) result += ch;
  }
  return result;
}
function objectHashes(source) {
  const hashes = new Map(); let position = 1;
  while (position < source.length) {
    while (/\s|,/.test(source[position] || '') && position < source.length) position++;
    if (source[position] === '}') break;
    const keyStart = position++;
    while (position < source.length) { if (source[position] === '\\') position += 2; else if (source[position++] === '"') break; }
    const key = JSON.parse(source.slice(keyStart, position));
    while (/\s|:/.test(source[position] || '') && position < source.length) position++;
    const start = position; let depth = 0, quoted = false, escaped = false;
    do {
      const ch = source[position++];
      if (quoted) { if (escaped) escaped = false; else if (ch === '\\') escaped = true; else if (ch === '"') quoted = false; }
      else if (ch === '"') quoted = true;
      else if (ch === '{' || ch === '[') depth++;
      else if (ch === '}' || ch === ']') depth--;
    } while (depth > 0 && position < source.length);
    requireValue(!hashes.has(key), 'Calibrador duplicado en el recibo.');
    hashes.set(key, sha(compactJson(source.slice(start, position))));
  }
  return hashes;
}
function buildLineage(documents, anchor) {
  const m = documents['manifest.json'], c = documents['cohort.json'], evaluations = documents['evaluations.json'], calibrators = documents['calibrators.json'];
  const freeze = documents['freeze-receipt.json'], audit = documents['audit-receipt.json'];
  requireValue(freeze.manifest_hash === anchor.manifest && freeze.cohort_hash === anchor.cohort && m.cohort_hash === anchor.cohort
    && m.scientific_protocol_sha256 === anchor.protocol && text(m.git_base), 'La cadena protocolo-manifiesto-congelación es incoherente.');
  for (const [name, hash] of Object.entries(anchor.files)) if (!['freeze-receipt.json', 'audit-receipt.json'].includes(name)) {
    requireValue(audit.inputs?.[name] === hash, 'El recibo histórico no ancla los resultados.');
  }
  requireValue(Array.isArray(c.supports) && c.supports.length === m.population?.n && sameSet(m.population.participants, Object.values(FOLDS).flatMap(f => f.fit).filter((x, i, a) => a.indexOf(x) === i)), 'Población archivada incoherente.');
  const supports = new Map();
  for (const s of c.supports) {
    requireValue(text(s.id) && !supports.has(s.id), 'Soporte de cohorte duplicado.'); supports.set(s.id, s);
  }
  const evalMap = new Map();
  for (const e of evaluations.filter(e => !e.sensitivity && LEVELS.has(e.level))) {
    const fold = FOLDS[e.rep_id], definition = m.sets?.[e.level];
    requireValue(fold && definition && e.id === `${e.rep_id}/${e.level}/${e.method}` && METHODS.has(e.method) && !evalMap.has(e.id)
      && sameSet(e.fit_participants, fold.fit) && sameSet(e.evaluation_participants, fold.evaluate)
      && equal(e.block_order, definition.block_order) && equal(e.blocks, definition.blocks)
      && e.status === 'completed' && e.ids.length === e.reported_scores.length && e.ids.length === e.decisions.length
      && new Set(e.ids).size === e.ids.length, 'Evaluación archivada incompatible con el protocolo.');
    const expected = c.supports.filter(s => fold.evaluate.includes(s.participant)).map(s => s.id);
    requireValue(sameSet(e.ids, expected), 'La evaluación no contiene exactamente los soportes autorizados.');
    e.position = new Map(e.ids.map((id, i) => [id, i])); evalMap.set(e.id, e);
  }
  requireValue(evalMap.size === 24, 'Faltan configuraciones principales del archivo E5-B.');
  for (const [foldId, fold] of Object.entries(FOLDS)) {
    const repetition = m.repetitions?.find(r => r.id === foldId && !r.sensitivity);
    requireValue(repetition && sameSet(repetition.fit_participants, fold.fit) && sameSet(repetition.evaluation_participants, fold.evaluate), 'Fold del manifiesto incompatible.');
    const expected = c.supports.filter(s => fold.fit.includes(s.participant)).map(s => s.id);
    for (const expert of Object.keys(m.experts)) {
      const id = `${foldId}/${expert}`, cal = calibrators[id];
      requireValue(cal?.id === id && cal.expert === expert && cal.status === 'completed' && sameSet(cal.fit_participants, fold.fit)
        && sameSet(cal.fit_support_ids, expected) && cal.n === expected.length && equal(cal.classes, ['N', 'AFIB'])
        && ['afib_score', 'margin'].includes(cal.kind) && Number.isFinite(cal.coef) && Number.isFinite(cal.intercept), 'Identidad o población exacta del calibrador incoherente.');
    }
  }
  return { m, c, calibrators, supports, evaluations: evalMap, anchor };
}
function validateLineageDecision(row, configuration, lineage) {
  validateDecision(row, configuration);
  const { m, c, supports, calibrators, evaluations, anchor, calibratorHashes } = lineage;
  const e = evaluations.get(configuration.id), s = supports.get(row.id), i = row.identity, at = e.position.get(row.id);
  requireValue(s && at !== undefined && i.dataset_original === s.dataset && i.version === s.version && i.record_id === s.record_id
    && i.participant_id === s.participant && i.participant_group_id === s.participant_id && i.channel === s.channel
    && i.unit === s.unit && i.source_ref === s.source_ref && i.clock_id === s.clock_id && i.signal_epoch_id === s.clock_id
    && i.start_tick === s.start_tick && i.end_tick === s.end_tick && i.sample_rate === s.fs && i.window_id === row.id
    && i.execution_id === `e5b:${anchor.manifest}` && i.session_id === `archived:${configuration.fold}`
    && row.reference.label === s.truth, 'La identidad o referencia no coincide con la cohorte congelada.');
  requireValue(row.provenance?.kind === 'archived_experimental' && row.provenance.manifest_sha256 === anchor.manifest
    && row.provenance.cohort_sha256 === anchor.cohort && equal(row.provenance.calibrator_ids, e.calibrator_ids)
    && row.provenance.model_execution_context === c.execution_context, 'Procedencia de la decisión incoherente.');
  requireValue(row.weighting.vector_id === (e.selected_candidate_id || e.method) && equal(row.weighting.evaluation_metrics, e.metrics)
    && row.experts.length === e.block_order.length && row.result.decision === e.decisions[at] && near(row.result.score, e.reported_scores[at]), 'Decisión o vector distintos de la evaluación congelada.');
  function atomic(item) {
    const meta = m.experts[item.id], calId = e.calibrator_ids[item.id], original = calibrators[calId], embedded = item.calibrator;
    requireValue(meta && original && calId === `${configuration.fold}/${item.id}` && embedded.id === calId
      && embedded.sha256 === calibratorHashes.get(calId) && embedded.version === original.schema
      && embedded.kind === original.kind && embedded.clip === original.clip && embedded.slope === original.coef
      && embedded.intercept === original.intercept && embedded.negative_slope === original.negative_slope
      && equal(embedded.parameters, original.parameters) && sameSet(embedded.adjustment_participants, original.fit_participants)
      && item.family === meta.family && sameSet(item.checkpoint_sha256s, meta.checkpoint_hashes)
      && item.native_kind === meta.score_kind && equal(JSON.parse(item.preparation), meta.preparation)
      && item.native_prediction === c.native_predictions[item.id]?.[row.id]
      && near(item.native_score, c.native_scores[item.id]?.[row.id]), 'Experto o calibrador distintos de los recibos congelados.');
    const raw = item.native_score, p = original.kind === 'afib_score' ? Math.min(1 - original.clip, Math.max(original.clip, raw)) : raw;
    const x = original.kind === 'afib_score' ? Math.log(p / (1 - p)) : p;
    const z = original.coef * x + original.intercept, value = z >= 0 ? 1 / (1 + Math.exp(-z)) : Math.exp(z) / (1 + Math.exp(z));
    requireValue(near(item.transformed_score, value), 'El score calibrado no reproduce el recibo.');
  }
  row.experts.forEach((item, index) => {
    const block = e.block_order[index], members = e.blocks[block], hierarchical = members.length > 1;
    requireValue(item.id === (hierarchical ? `family:${block}` : members[0]) && near(item.nominal_weight, e.weights[index]), 'Orden o peso del experto incompatible con la evaluación.');
    if (hierarchical) {
      requireValue(item.family === block && item.calibrator === null && item.native_score === null && item.native_kind === 'family_mean_of_calibrated_scores'
        && equal(item.leaves?.map(leaf => leaf.id), members)
        && sameSet(item.checkpoint_sha256s, members.flatMap(id => m.experts[id].checkpoint_hashes)), 'La familia no conserva sus hojas originales.');
      item.leaves.forEach(atomic);
    } else { requireValue(!item.leaves, 'Un experto atómico no admite hojas añadidas.'); atomic(item); }
  });
  requireValue(Boolean(row.leaf_agreement) === (configuration.level === 'C_hier'), 'Acuerdo de hojas incompatible con el nivel.');
}
function publicConfiguration(item) { return Object.fromEntries(['id', 'label', 'level', 'weighting', 'fold', 'count'].map(key => [key, item[key]])); }
function createCommitteeArchiveCore({ repoRoot, indexPath, trust = ANCHOR, readHooks } = {}) {
  let cache = null, lineageCache = null;
  const fileCache = new Map();
  const stats = { read_ms: 0, hash_ms: 0, parse_ms: 0, validate_ms: 0, bytes_read: 0, metadata_hits: 0, configuration_parses: 0, cache_hits: 0, cached_configurations: 0 };
  function parse(bytes) { const start = performance.now(); const value = JSON.parse(bytes.toString('utf8')); stats.parse_ms += performance.now() - start; return value; }
  function read(file, limit, expected, cacheIdentity = false) {
    const loaded = readVerified(repoRoot, file, limit, stats, readHooks, cacheIdentity ? fileCache.get(file) : null);
    requireValue(HASH.test(expected) && loaded.hash === expected, 'El archivo ha cambiado respecto al anclaje local verificado.');
    if (cacheIdentity) fileCache.set(file, { hash: loaded.hash, stat: loaded.stat });
    return loaded;
  }
  function index() {
    requireValue(indexPath, 'Revisión archivada no disponible. Configura el archivo local E5-B verificado. V3 sigue disponible.');
    const location = archivePath(repoRoot, indexPath), loaded = read(location, 2 * 1024 * 1024, trust.index), root = path.dirname(path.dirname(location));
    const documents = {}, raw = {}, parsed = new Set(['manifest.json', 'cohort.json', 'calibrators.json', 'evaluations.json', 'freeze-receipt.json', 'audit-receipt.json']);
    for (const [name, expected] of Object.entries(trust.files)) {
      requireValue(path.basename(name) === name && name.endsWith('.json'), 'Nombre de recibo no permitido.');
      const input = read(path.join(root, name), 128 * 1024 * 1024, expected, true);
      if (!lineageCache && parsed.has(name)) { raw[name] = input.bytes; documents[name] = parse(input.bytes); }
    }
    if (!lineageCache) {
      const doc = parse(loaded.bytes);
      requireValue(doc.schema === INDEX_SCHEMA && text(doc.archive_id) && text(doc.title) && doc.manifest_sha256 === trust.manifest
        && Array.isArray(doc.configurations) && doc.configurations.length === 24, 'Índice archivado E5-B incompatible.');
      const lineage = buildLineage(documents, trust), ids = new Set(), files = new Set();
      lineage.calibratorHashes = objectHashes(raw['calibrators.json'].toString('utf8'));
      for (const config of doc.configurations) {
        const e = lineage.evaluations.get(config.id);
        requireValue(e && config.id === `${config.fold}/${config.level}/${config.weighting}` && !ids.has(config.id) && text(config.label)
          && LEVELS.has(config.level) && METHODS.has(config.weighting) && FOLDS[config.fold]
          && config.count === e.ids.length && text(config.decisions_file) && path.basename(config.decisions_file) === config.decisions_file
          && !config.decisions_file.includes('\\') && config.decisions_file.endsWith('.json') && !files.has(config.decisions_file) && HASH.test(config.decisions_sha256), 'Configuración del índice incompatible.');
        ids.add(config.id); files.add(config.decisions_file);
      }
      lineageCache = { doc, lineage };
    }
    return { ...lineageCache, location, hash: loaded.hash };
  }
  function rows(configurationId) {
    const state = index(), config = state.doc.configurations.find(item => item.id === configurationId);
    requireValue(config, 'Configuración archivada desconocida.');
    const loaded = read(path.join(path.dirname(state.location), config.decisions_file), 96 * 1024 * 1024, config.decisions_sha256);
    const key = `${state.hash}:${config.id}:${loaded.hash}`;
    if (cache?.key !== key) {
      cache = null; stats.cached_configurations = 0;
      const value = parse(loaded.bytes); stats.configuration_parses++;
      requireValue(value.schema === DECISIONS_SCHEMA && value.configuration_id === config.id && Array.isArray(value.decisions)
        && value.decisions.length === config.count, 'Inventario de decisiones incoherente.');
      const ids = new Set(), identities = new Set(), start = performance.now();
      for (const row of value.decisions) {
        validateLineageDecision(row, config, state.lineage);
        const identity = `${row.identity.source_ref}:${row.identity.start_tick}:${row.identity.end_tick}`;
        requireValue(!ids.has(row.id) && !identities.has(identity), 'Identidad de decisión duplicada.'); ids.add(row.id); identities.add(identity);
      }
      requireValue(sameSet([...ids], state.lineage.evaluations.get(config.id).ids), 'El archivo no conserva todos los soportes evaluados.');
      stats.validate_ms += performance.now() - start; cache = { key, rows: value.decisions }; stats.cached_configurations = 1;
    } else stats.cache_hits++;
    return { rows: cache.rows, config, archive_id: state.doc.archive_id };
  }
  function protect(operation) { try { return operation(); } catch (error) { cache = null; lineageCache = null; fileCache.clear(); stats.cached_configurations = 0; throw error; } }
  return {
    catalog() { return protect(() => { const { doc, hash } = index(); return { schema: INDEX_SCHEMA, status: 'available', archive_id: doc.archive_id,
      title: doc.title, manifest_sha256: doc.manifest_sha256, index_sha256: hash, provenance: doc.provenance, configurations: doc.configurations.map(publicConfiguration) }; }); },
    list(query = {}) { return protect(() => {
      const known = new Set(['configuration', 'record', 'expert', 'outcome', 'start', 'end', 'offset']);
      requireValue(Object.keys(query).every(key => known.has(key)) && Object.values(query).every(value => typeof value === 'string'), 'Filtros de revisión no válidos.');
      const offset = query.offset == null ? 0 : Number(query.offset), start = query.start == null || query.start === '' ? null : Number(query.start), end = query.end == null || query.end === '' ? null : Number(query.end);
      requireValue(Number.isSafeInteger(offset) && offset >= 0 && offset <= 1154 && (start === null || Number.isFinite(start) && start >= 0)
        && (end === null || Number.isFinite(end) && end >= 0) && (start === null || end === null || end > start), 'Rango temporal o página inválidos.');
      requireValue(!query.outcome || ['TP', 'TN', 'FP', 'FN', 'unavailable'].includes(query.outcome), 'Caso de revisión desconocido.');
      const data = rows(query.configuration), filtered = data.rows.filter(row => (!query.record || row.identity.record_id === query.record)
        && (!query.expert || row.experts.some(item => item.id === query.expert || item.leaves?.some(leaf => leaf.id === query.expert)))
        && (!query.outcome || outcome(row) === query.outcome) && (start === null || row.identity.end_tick / 360 > start) && (end === null || row.identity.start_tick / 360 < end));
      const experts = new Map();
      for (const row of data.rows) for (const item of row.experts.flatMap(item => [item, ...(item.leaves || [])])) experts.set(item.id, item.label);
      return { archive_id: data.archive_id, configuration: publicConfiguration(data.config), total: filtered.length, offset, page_size: 20,
        records: [...new Set(data.rows.map(row => row.identity.record_id))].sort(), experts: [...experts].map(([id, label]) => ({ id, label })),
        decisions: filtered.slice(offset, offset + 20).map(row => ({ id: row.id, identity: row.identity, reference: row.reference, result: row.result, agreement: row.agreement, outcome: outcome(row) })) };
    }); },
    detail(configurationId, id) { return protect(() => { const data = rows(configurationId), decision = data.rows.find(row => row.id === id); requireValue(decision, 'Decisión archivada no encontrada.'); return { archive_id: data.archive_id, decision }; }); },
    diagnostics() { return { ...stats }; }
  };
}
module.exports = { createCommitteeArchiveCore, readVerified, compactJson, objectHashes, buildLineage, validateLineageDecision };
