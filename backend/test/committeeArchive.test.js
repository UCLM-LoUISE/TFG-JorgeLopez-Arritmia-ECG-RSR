const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { createCommitteeArchive, validateDecision, agreementFor, outcome } = require('../src/research/committeeArchive');
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const config = () => ({ id: 'A_joint_P_to_Q', label: 'A · rendimiento conjunto', level: 'A', weighting: 'joint', fold: 'P_to_Q', count: 1,
  decisions_file: 'decisions.json', decisions_sha256: 'a'.repeat(64) });
function expert(id, score, weight) {
  return { id, label: id, family: id, checkpoint_sha256: hash(id), preparation: 'artificial-test-only',
    calibrator: { id: `calibrator-${id}`, sha256: hash(`cal-${id}`), adjustment_participants: ['108', '118', '209', '203'] },
    native_score: score, native_kind: 'bounded_score', transformed_score: score, vote: score > .5 ? 'AFIB' : 'N',
    nominal_weight: weight, effective_weight: weight, contribution: score * weight, status: 'available' };
}
function decision(experts = [expert('one', .4, .5), expert('two', .8, .5)]) {
  const score = experts.reduce((sum, item) => sum + item.contribution, 0);
  return { id: 'artificial:116:3600', configuration_id: config().id, identity: { dataset: 'mitbih', version: '1.0.0',
    record_id: '116', participant_id: '116', split: 'validation', channel: 'MLII', unit: 'mV', source_ref: 'artificial-source',
    clock_id: 'original-record', signal_epoch_id: 'artificial-epoch', execution_id: 'artificial-execution', session_id: 'archived-only',
    window_id: '116:3600:10', start_tick: 0, end_tick: 3600, sample_rate: 360, duration_seconds: 10, stride_seconds: 10 },
    reference: { label: 'N' }, result: { status: 'available', decision: score > .5 ? 'AFIB' : 'N', score, threshold: .5, operator: '>', missing: [] },
    weighting: { method: 'joint', explanation: 'Artificial fixture, no inference.', vector_id: 'weights-test', adjustment_participants: ['108', '118', '209', '203'] },
    experts, agreement: agreementFor(experts), explanation: { signal_attribution: 'not_calculated', expert_review: 'pending' } };
}
function fixture(rows = [decision()]) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'e5b-archive-test-'));
  const dir = path.join(root, 'private/e5b-comite-expertos/unit'); fs.mkdirSync(dir, { recursive: true });
  const data = JSON.stringify({ schema: 'e5b-archive-decisions/1.0', configuration_id: config().id, decisions: rows });
  fs.writeFileSync(path.join(dir, 'decisions.json'), data);
  const index = { schema: 'e5b-archive-index/1.0', archive_id: 'artificial-test', title: 'No real model execution', manifest_sha256: hash('manifest'),
    configurations: [{ ...config(), count: rows.length, decisions_sha256: hash(data) }] };
  const indexPath = path.join(dir, 'index.json'); fs.writeFileSync(indexPath, JSON.stringify(index));
  return { root, dir, indexPath, index, archive: createCommitteeArchive({ repoRoot: root, indexPath }),
    close: () => fs.rmSync(root, { recursive: true, force: true }) };
}
test('no configured bundle is explicit unavailable; no fallback simulator or model import', () => {
  assert.throws(() => createCommitteeArchive({ repoRoot: '/tmp', indexPath: '' }).catalog(), /no disponible/);
  const source = fs.readFileSync(require.resolve('../src/research/committeeArchive'), 'utf8');
  assert.doesNotMatch(source, /require\(['"][^'"]*(?:Executor|mqtt|researchService|child_process)/);
});
test('exact support, provenance, separate reference, pagination and detail are read only', () => {
  const row = decision(), f = fixture([row]);
  try {
    assert.equal(f.archive.catalog().configurations[0].decisions_file, undefined);
    const page = f.archive.list({ configuration: config().id }); assert.equal(page.total, 1); assert.equal(page.decisions[0].outcome, 'FP');
    assert.equal(page.decisions[0].experts, undefined); assert.deepEqual(f.archive.detail(config().id, row.id).decision, row);
    assert.equal(f.archive.list({ configuration: config().id, record: '203' }).total, 0);
    assert.equal(f.archive.list({ configuration: config().id, expert: 'two', start: '5', end: '10', outcome: 'FP' }).total, 1);
    assert.equal(f.archive.list({ configuration: config().id, start: '10' }).total, 0);
    assert.equal(f.archive.list({ configuration: config().id, end: '0' }).total, 0);
  } finally { f.close(); }
});
test('reference affects only outcome; aggregation is already archived', () => {
  const row = decision(); validateDecision(row, config()); assert.equal(outcome(row), 'FP');
  row.reference.label = 'AFIB'; validateDecision(row, config()); assert.equal(outcome(row), 'TP'); assert.equal(row.result.decision, 'AFIB');
});
test('uniform strategy has equal weights and cannot mislabel a joint vector', () => {
  const row = decision(); row.weighting.method = 'uniform'; const cfg = { ...config(), weighting: 'uniform' };
  validateDecision(row, cfg);
  const unequal = decision([expert('one', .2, .2), expert('two', .8, .8)]); unequal.weighting.method = 'uniform';
  assert.throws(() => validateDecision(unequal, cfg), /pesos iguales/);
});
for (const [name, scores, weights, expected, predicted] of [
  ['unanimity N', [.2,.3], [.5,.5], 'unanimous_N', 'N'], ['unanimity AFIB', [.7,.8], [.5,.5], 'unanimous_AFIB', 'AFIB'],
  ['majority N', [.2,.3,.8], [.3,.3,.4], 'majority_N', 'N'], ['majority AFIB', [.7,.8,.2], [.3,.3,.4], 'majority_AFIB', 'AFIB'],
  ['tie at decision threshold', [.2,.8], [.5,.5], 'tie', 'N'],
  ['majority differs from weighted decision', [.6,.6,.1], [.1,.1,.8], 'majority_AFIB', 'N'],
  ['zero weight remains a descriptive vote', [.9,.1], [0,1], 'tie', 'N']
]) test(name, () => {
  const row = decision(scores.map((score, index) => expert(`e${index}`, score, weights[index])));
  validateDecision(row, config()); assert.equal(row.agreement.status, expected); assert.equal(row.result.decision, predicted);
});
test('family with three seeds counts one family and exposes separate leaf agreement', () => {
  const family = expert('family', .5, .5);
  family.leaves = [.2,.4,.9].map((score, i) => ({ ...expert(`leaf${i}`, score, 1/3), effective_weight: 1/6, contribution: score/6 }));
  const row = decision([family, expert('other', .8, .5)]); row.leaf_agreement = agreementFor([...family.leaves, row.experts[1]]);
  validateDecision(row, config()); assert.equal(row.agreement.counts.AFIB, 1); assert.equal(row.leaf_agreement.counts.AFIB, 2);
});
test('atomic V3 carries three unique checkpoint hashes without three additional votes', () => {
  const v3 = expert('V3', .4, .5); v3.checkpoint_sha256 = null; v3.checkpoint_sha256s = ['c1a','c1b','c1c'].map(hash);
  const row = decision([v3, expert('C2', .8, .5)]); validateDecision(row, config()); assert.equal(row.experts.length, 2);
  row.experts[1].checkpoint_sha256 = hash('c1a'); assert.throws(() => validateDecision(row, config()), /Checkpoint/);
});
test('required missing expert prevents an available aggregate or unanimity, without renormalization', () => {
  const row = decision(); Object.assign(row.experts[1], { status: 'unavailable', transformed_score: null, vote: null, contribution: null });
  Object.assign(row.result, { status: 'unavailable', score: null, decision: null, missing: ['two'] }); row.agreement = agreementFor(row.experts);
  validateDecision(row, config()); assert.equal(row.agreement.status, 'not_estimable');
  row.result.status = 'available'; assert.throws(() => validateDecision(row, config()), /renormalización/);
});
const corruptions = [
  ['negative weight', row => row.experts[0].effective_weight = -.5], ['weights not normalized', row => row.experts[0].nominal_weight = .1],
  ['NaN score', row => row.experts[0].native_score = NaN], ['infinite score', row => row.experts[0].transformed_score = Infinity],
  ['score outside interval', row => row.experts[0].transformed_score = 2], ['forged contribution', row => row.experts[0].contribution = .1],
  ['forged decision', row => row.result.decision = 'N'], ['forged aggregate', row => row.result.score = .9],
  ['threshold changed', row => row.result.threshold = .2], ['inclusive comparator', row => row.result.operator = '>='],
  ['unknown weighting', row => row.weighting.method = 'clinical'], ['invented attribution', row => row.explanation.signal_attribution = 'calculated'],
  ['invented expert approval', row => row.explanation.expert_review = 'approved'], ['wrong channel', row => row.identity.channel = 'V1'],
  ['test reserved', row => { row.identity.split = 'test'; row.identity.record_id = '114'; }], ['mixed reference', row => row.reference.label = 'mixed'],
  ['wrong duration', row => row.identity.end_tick = 2520], ['wrong cadence', row => row.identity.stride_seconds = 5],
  ['missing clock', row => row.identity.clock_id = ''], ['wrong configuration', row => row.configuration_id = 'other'],
  ['evaluation person used for weight fitting', row => row.weighting.adjustment_participants.push('116')],
  ['evaluation person used for calibration', row => row.experts[0].calibrator.adjustment_participants.push('116')],
  ['unknown calibration participant', row => row.experts[0].calibrator.adjustment_participants.push('114')],
  ['participant record mismatch', row => row.identity.participant_id = '203'],
  ['duplicate model id', row => row.experts[1].id = row.experts[0].id], ['duplicate checkpoint', row => row.experts[1].checkpoint_sha256 = row.experts[0].checkpoint_sha256],
  ['forged consensus', row => row.agreement.status = 'unanimous_AFIB'], ['forged vote count', row => row.agreement.counts.N = 0],
  ['forged weight mass', row => row.agreement.weight_mass.N = .1], ['missing calibrator hash', row => row.experts[0].calibrator.sha256 = '']
];
for (const [name, mutate] of corruptions) test(`reject ${name}`, () => { const row = decision(); mutate(row); assert.throws(() => validateDecision(row, config())); });
test('index and selected file hashes are checked on every access, including cached files', () => {
  const f = fixture(); try {
    f.archive.list({ configuration: config().id }); fs.appendFileSync(path.join(f.dir, 'decisions.json'), ' ');
    assert.throws(() => f.archive.list({ configuration: config().id }), /cambiado/);
  } finally { f.close(); }
});
test('duplicate archived windows, count mismatch and schema mismatch fail closed', () => {
  for (const kind of ['duplicate', 'count', 'schema']) {
    const f = fixture(kind === 'duplicate' ? [decision(), decision()] : [decision()]); try {
      if (kind !== 'duplicate') {
        if (kind === 'count') f.index.configurations[0].count++;
        else f.index.schema = 'different-version';
        fs.writeFileSync(f.indexPath, JSON.stringify(f.index));
      }
      assert.throws(() => f.archive.list({ configuration: config().id }));
    } finally { f.close(); }
  }
});
test('paths cannot escape the archive root or follow symlinks', () => {
  const f = fixture(); try {
    assert.throws(() => createCommitteeArchive({ repoRoot: f.root, indexPath: '/etc/passwd' }).catalog(), /fuera/);
    fs.symlinkSync(f.indexPath, path.join(f.dir, 'alias.json'));
    assert.throws(() => createCommitteeArchive({ repoRoot: f.root, indexPath: path.join(f.dir, 'alias.json') }).catalog(), /simbólicos/);
    f.index.configurations[0].decisions_file = '../decisions.json'; fs.writeFileSync(f.indexPath, JSON.stringify(f.index));
    assert.throws(() => f.archive.catalog());
  } finally { f.close(); }
});
test('invalid filters and arbitrary file input are rejected', () => {
  const f = fixture(); try {
    for (const extra of [{ filename: '/etc/passwd' }, { offset: '-1' }, { offset: '1.2' }, { start: 'NaN' }, { start: '20', end: '10' }, { outcome: 'NORMAL' }, { record: ['108','116'] }])
      assert.throws(() => f.archive.list({ configuration: config().id, ...extra }));
    assert.throws(() => f.archive.detail(config().id, '../../index.json'));
  } finally { f.close(); }
});
