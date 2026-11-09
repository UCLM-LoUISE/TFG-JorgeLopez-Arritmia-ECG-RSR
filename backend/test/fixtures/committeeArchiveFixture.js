// Artificial receipts only: no model execution or copied private observations.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { FOLDS, agreementFor } = require('../../src/research/committeeArchiveContract');
const { createCommitteeArchiveCore } = require('../../src/research/committeeArchiveCore');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const encode = value => JSON.stringify(value, null, 2);
function fixture(mutate = () => {}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'e5b-archive-test-'));
  const dir = path.join(root, 'private/e5b-comite-expertos/unit'), web = path.join(dir, 'web'); fs.mkdirSync(web, { recursive: true });
  const participants = [...FOLDS.P_to_Q.fit, ...FOLDS.P_to_Q.evaluate], expertIds = ['V3', 'C2_42'];
  const supports = participants.map(record => ({ id: hash(record), dataset: 'mitbih_original', version: '1.0.0', participant: record, participant_id: `mitdb_subject_${record}`,
    record_id: record, split: 'validation', channel: 'MLII', unit: 'mV', source_ref: `mitbih_original/1.0.0/${record}/MLII`, clock_id: `mitbih_original/1.0.0/${record}/source-index`,
    start_tick: 0, end_tick: 3600, fs: 360, truth: 'N' }));
  const cohort = { supports, execution_context: 'Artificial fixture: no inference.', native_scores: {}, native_predictions: {} };
  for (const [at, id] of expertIds.entries()) {
    cohort.native_scores[id] = Object.fromEntries(supports.map(s => [s.id, at ? Math.log(4) : Math.log(2/3)]));
    cohort.native_predictions[id] = Object.fromEntries(supports.map(s => [s.id, at ? 'AFIB' : 'N']));
  }
  const cohortHash = hash(JSON.stringify(cohort)), protocol = hash('artificial protocol');
  const manifest = { cohort_hash: cohortHash, scientific_protocol_sha256: protocol, git_base: 'artificial-no-git-claim', population: { n: 8, participants },
    repetitions: Object.entries(FOLDS).map(([id, f]) => ({ id, sensitivity: false, fit_participants: f.fit, evaluation_participants: f.evaluate })),
    sets: Object.fromEntries(['A','B','C_flat','C_hier'].map(level => [level, { block_order: expertIds, blocks: Object.fromEntries(expertIds.map(id => [id, [id]])) }])),
    experts: Object.fromEntries(expertIds.map(id => [id, { id, label: id, family: id, checkpoint_hashes: [hash(id)], score_kind: 'margin', preparation: 'artificial fixture only' }])) };
  const manifestHash = hash(JSON.stringify(manifest)), calibrators = {};
  for (const [foldId, f] of Object.entries(FOLDS)) for (const expert of expertIds) {
    const id = `${foldId}/${expert}`;
    calibrators[id] = { id, expert, status: 'completed', schema: 'e5b.sigmoid.v1', fit_participants: f.fit, fit_support_ids: supports.filter(s => f.fit.includes(s.participant)).map(s => s.id),
      n: 4, classes: ['N','AFIB'], coef: 1, intercept: 0, clip: 1e-6, kind: 'margin', negative_slope: false, parameters: { C: 1, max_iter: 100 } };
  }
  const evaluations = [], configurations = [], decisions = {};
  for (const [foldId, f] of Object.entries(FOLDS)) for (const level of ['A','B','C_flat','C_hier']) for (const method of ['uniform','macro_f1','joint']) {
    const id = `${foldId}/${level}/${method}`, ids = supports.filter(s => f.evaluate.includes(s.participant)).map(s => s.id);
    const calIds = Object.fromEntries(expertIds.map(expert => [expert, `${foldId}/${expert}`]));
    const e = { id, rep_id: foldId, level, method, sensitivity: false, status: 'completed', fit_participants: f.fit, evaluation_participants: f.evaluate,
      block_order: expertIds, blocks: manifest.sets[level].blocks, calibrator_ids: calIds, ids, weights: [.5,.5], metrics: { n: 4 }, selected_candidate_id: null,
      reported_scores: ids.map(() => .6), decisions: ids.map(() => 'AFIB') };
    evaluations.push(e);
    const rows = ids.map(supportId => {
      const s = supports.find(s => s.id === supportId);
      const experts = expertIds.map((expertId, at) => {
        const cal = calibrators[calIds[expertId]], score = at ? .8 : .4;
        return { id: expertId, label: expertId, family: expertId, checkpoint_sha256: hash(expertId), checkpoint_sha256s: [hash(expertId)],
          native_kind: 'margin', native_score: cohort.native_scores[expertId][s.id], native_prediction: cohort.native_predictions[expertId][s.id], preparation: JSON.stringify('artificial fixture only'),
          nominal_weight: .5, effective_weight: .5, transformed_score: score, vote: at ? 'AFIB' : 'N', contribution: score/2, status: 'available',
          calibrator: { id: cal.id, sha256: hash(JSON.stringify(cal)), version: cal.schema, adjustment_participants: f.fit, kind: cal.kind, clip: cal.clip,
            slope: cal.coef, intercept: cal.intercept, negative_slope: cal.negative_slope, parameters: cal.parameters } };
      });
      const row = { id: s.id, configuration_id: id, identity: { dataset: 'mitbih', dataset_original: s.dataset, version: s.version, record_id: s.record_id,
        participant_id: s.participant, participant_group_id: s.participant_id, split: s.split, channel: s.channel, unit: s.unit, source_ref: s.source_ref,
        clock_id: s.clock_id, signal_epoch_id: s.clock_id, execution_id: `e5b:${manifestHash}`, session_id: `archived:${foldId}`, window_id: s.id,
        start_tick: s.start_tick, end_tick: s.end_tick, sample_rate: s.fs, duration_seconds: 10, stride_seconds: 10 }, reference: { label: s.truth },
        result: { status: 'available', decision: 'AFIB', score: .6, threshold: .5, operator: '>', missing: [] },
        weighting: { method, explanation: 'Artificial fixture only.', vector_id: method, adjustment_participants: f.fit, evaluation_participants: f.evaluate, evaluation_metrics: e.metrics },
        experts, agreement: agreementFor(experts), explanation: { signal_attribution: 'not_calculated', expert_review: 'pending' },
        provenance: { kind: 'archived_experimental', manifest_sha256: manifestHash, cohort_sha256: cohortHash, calibrator_ids: calIds, model_execution_context: cohort.execution_context } };
      if (level === 'C_hier') row.leaf_agreement = agreementFor(experts);
      return row;
    });
    const file = `${foldId}__${level}__${method}.json`;
    decisions[file] = { schema: 'e5b-archive-decisions/1.0', configuration_id: id, decisions: rows };
    configurations.push({ id, label: id, fold: foldId, level, weighting: method, count: rows.length, decisions_file: file, decisions_sha256: '' });
  }
  const docs = { 'manifest.json': manifest, 'cohort.json': cohort, 'calibrators.json': calibrators, 'evaluations.json': evaluations,
    'freeze-receipt.json': { manifest_hash: manifestHash, cohort_hash: cohortHash }, 'audit.json': {}, 'candidates.json': {}, 'ledger.json': {}, 'summary.json': {} };
  const index = { schema: 'e5b-archive-index/1.0', archive_id: 'artificial-only', title: 'Artificial fixtures', manifest_sha256: manifestHash, configurations };
  mutate({ docs, decisions, index });
  const trust = { manifest: manifestHash, cohort: cohortHash, protocol, files: {} };
  for (const [name, data] of Object.entries(docs)) { const bytes = encode(data); fs.writeFileSync(path.join(dir, name), bytes); trust.files[name] = hash(bytes); }
  docs['audit-receipt.json'] = { inputs: Object.fromEntries(Object.entries(trust.files).filter(([name]) => name !== 'freeze-receipt.json')) };
  const auditBytes = encode(docs['audit-receipt.json']); fs.writeFileSync(path.join(dir, 'audit-receipt.json'), auditBytes); trust.files['audit-receipt.json'] = hash(auditBytes);
  for (const [name, data] of Object.entries(decisions)) {
    const bytes = encode(data); fs.writeFileSync(path.join(web, name), bytes);
    const config = configurations.find(c => c.decisions_file === name); if (config) config.decisions_sha256 = hash(bytes);
  }
  const indexPath = path.join(web, 'index.json'), bytes = encode(index); fs.writeFileSync(indexPath, bytes); trust.index = hash(bytes);
  const options = { repoRoot: root, indexPath, trust };
  return { root, dir, web, indexPath, index, trust, options, docs, decisions, archive: createCommitteeArchiveCore(options), close: () => fs.rmSync(root, { recursive: true, force: true }) };
}
module.exports = { fixture, hash };
