const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { createCommitteeArchive, validateDecision, agreementFor, outcome, MAX_PENDING } = require('../src/research/committeeArchive');
const hash = value => crypto.createHash('sha256').update(value).digest('hex');
const config = () => ({ id: 'P_to_Q/A/joint', label: 'A · rendimiento conjunto', level: 'A', weighting: 'joint', fold: 'P_to_Q', count: 1,
  decisions_file: 'decisions.json', decisions_sha256: 'a'.repeat(64) });
function expert(id, score, weight) {
  return { id, label: id, family: id, checkpoint_sha256: hash(id), preparation: 'artificial-test-only',
    calibrator: { id: `P_to_Q/${id}`, sha256: hash(`cal-${id}`), adjustment_participants: ['108', '118', '209', '203'] },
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
    weighting: { method: 'joint', explanation: 'Artificial fixture, no inference.', vector_id: 'weights-test', adjustment_participants: ['108', '118', '209', '203'], evaluation_participants: ['116', '212', '233', '217'] },
    experts, agreement: agreementFor(experts), explanation: { signal_attribution: 'not_calculated', expert_review: 'pending' } };
}
const { fixture } = require('./fixtures/committeeArchiveFixture');
const { FOLDS } = require('../src/research/committeeArchiveContract');
const { createCommitteeArchiveCore, readVerified } = require('../src/research/committeeArchiveCore');
test('reference affects only outcome; aggregation is already archived', () => {
  const row = decision(); validateDecision(row, config()); assert.equal(outcome(row), 'FP');
  row.reference.label = 'AFIB'; validateDecision(row, config()); assert.equal(outcome(row), 'TP'); assert.equal(row.result.decision, 'AFIB');
});
test('uniform strategy has equal weights and cannot mislabel a joint vector', () => {
  const row = decision(); row.weighting.method = 'uniform'; const cfg = { ...config(), id: 'P_to_Q/A/uniform', weighting: 'uniform' }; row.configuration_id = cfg.id;
  validateDecision(row, cfg);
  const unequal = decision([expert('one', .2, .2), expert('two', .8, .8)]); unequal.weighting.method = 'uniform'; unequal.configuration_id = cfg.id;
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

for (const foldId of Object.keys(FOLDS)) {
  function folded() {
    const row = decision(), fold = FOLDS[foldId], cfg = { ...config(), id: `${foldId}/A/joint`, fold: foldId }; row.configuration_id = cfg.id;
    row.identity.record_id = row.identity.participant_id = fold.evaluate[0];
    row.weighting.adjustment_participants = [...fold.fit]; row.weighting.evaluation_participants = [...fold.evaluate];
    for (const e of row.experts) { e.calibrator.id = `${foldId}/${e.id}`; e.calibrator.adjustment_participants = [...fold.fit]; }
    return { row, cfg };
  }
  test(`${foldId}: order-independent exact populations for weights and all calibrators`, () => {
    const { row, cfg } = folded(); row.weighting.adjustment_participants.reverse(); row.weighting.evaluation_participants.reverse();
    row.experts.forEach(e => e.calibrator.adjustment_participants.reverse()); validateDecision(row, cfg);
  });
  test(`${foldId}: configuration identity cannot contradict its fold`, () => {
    const { row, cfg } = folded(); cfg.id = row.configuration_id = `${foldId === 'P_to_Q' ? 'Q_to_P' : 'P_to_Q'}/A/joint`;
    assert.throws(() => validateDecision(row, cfg), /identidad de configuración/);
  });
  for (const kind of ['weight-fit','weight-evaluation','calibrator','unavailable-calibrator','hierarchical-leaf','unavailable-hierarchical-leaf']) {
    for (const mutation of ['duplicate','missing','extra','opposite-fold']) test(`${foldId}: rejects ${kind} ${mutation}`, () => {
      const { row, cfg } = folded(), fold = FOLDS[foldId]; let values;
      if (kind === 'weight-fit') values = row.weighting.adjustment_participants;
      else if (kind === 'weight-evaluation') values = row.weighting.evaluation_participants;
      else {
        let target = row.experts[0];
        if (kind.includes('hierarchical')) {
          const leaf = structuredClone(target); leaf.id = 'leaf'; leaf.calibrator.id = `${foldId}/leaf`; leaf.nominal_weight = 1;
          target.leaves = [leaf]; target.id = 'family'; target = leaf;
        }
        if (kind.includes('unavailable')) {
          Object.assign(target, { status: 'unavailable', transformed_score: null, vote: null, contribution: null });
          Object.assign(row.experts[0], { status: 'unavailable', transformed_score: null, vote: null, contribution: null });
          Object.assign(row.result, { status: 'unavailable', score: null, decision: null, missing: [row.experts[0].id] }); row.agreement = agreementFor(row.experts);
        }
        values = target.calibrator.adjustment_participants;
      }
      if (mutation === 'duplicate') values[1] = values[0];
      if (mutation === 'missing') values.pop();
      if (mutation === 'extra') values.push('999');
      if (mutation === 'opposite-fold') values.splice(0, values.length, ...(kind === 'weight-evaluation' ? fold.fit : fold.evaluate));
      assert.throws(() => validateDecision(row, cfg));
    });
  }
}
test('exact support, separate reference, pagination, detail and filters remain read only', () => {
  const f = fixture(); try {
    assert.equal(f.archive.catalog().configurations.length, 24);
    assert.equal(f.archive.catalog().configurations[0].decisions_file, undefined);
    const page = f.archive.list({ configuration: config().id }); assert.equal(page.total, 4); assert.equal(page.decisions[0].outcome, 'FP');
    assert.equal(page.decisions[0].experts, undefined); assert.equal(f.archive.detail(config().id, page.decisions[0].id).decision.identity.record_id, '116');
    assert.equal(f.archive.list({ configuration: config().id, record: '203' }).total, 0);
    assert.equal(f.archive.list({ configuration: config().id, record: '116', expert: 'C2_42', start: '5', end: '10', outcome: 'FP' }).total, 1);
    assert.equal(f.archive.list({ configuration: config().id, start: '10' }).total, 0);
  } finally { f.close(); }
});
test('cache hashes selected file every access and parses only once; at most one configuration decoded', () => {
  const f = fixture(); try {
    f.archive.list({ configuration: config().id }); const before = f.archive.diagnostics();
    f.archive.list({ configuration: config().id }); const after = f.archive.diagnostics();
    assert.equal(after.configuration_parses, 1); assert.equal(after.cache_hits, 1); assert.ok(after.bytes_read > before.bytes_read); assert.ok(after.metadata_hits > 0);
    f.archive.list({ configuration: 'P_to_Q/B/joint' }); assert.equal(f.archive.diagnostics().cached_configurations, 1);
    f.archive.list({ configuration: config().id }); assert.equal(f.archive.diagnostics().configuration_parses, 3);
    fs.appendFileSync(path.join(f.web, 'P_to_Q__A__joint.json'), ' ');
    assert.throws(() => f.archive.list({ configuration: config().id }), /cambiado/); assert.equal(f.archive.diagnostics().cached_configurations, 0);
  } finally { f.close(); }
});
for (const file of ['manifest.json','cohort.json','calibrators.json','evaluations.json','freeze-receipt.json','audit-receipt.json','ledger.json','summary.json']) {
  test(`cached provenance cannot survive altered ${file}`, () => {
    const f = fixture(); try { f.archive.list({ configuration: config().id }); fs.appendFileSync(path.join(f.dir, file), ' ');
      assert.throws(() => f.archive.list({ configuration: config().id }), /cambiado/); assert.equal(f.archive.diagnostics().cached_configurations, 0);
    } finally { f.close(); }
  });
}
test('jointly rehashed index, manifest and decisions cannot replace the trusted baseline', () => {
  const f = fixture(); try {
    const filename = 'P_to_Q__A__joint.json', data = f.decisions[filename]; data.decisions[0].result.decision = 'N';
    const bytes = JSON.stringify(data); fs.writeFileSync(path.join(f.web, filename), bytes);
    f.index.configurations.find(c => c.id === config().id).decisions_sha256 = hash(bytes);
    fs.appendFileSync(path.join(f.dir, 'manifest.json'), ' '); f.index.manifest_sha256 = hash(fs.readFileSync(path.join(f.dir, 'manifest.json')));
    fs.writeFileSync(f.indexPath, JSON.stringify(f.index)); assert.throws(() => f.archive.list({ configuration: config().id }), /anclaje/);
  } finally { f.close(); }
});
const chainMutations = [
  ['duplicate configuration', ({ index }) => index.configurations[1].id = index.configurations[0].id],
  ['configuration fold mismatch', ({ index }) => index.configurations[0].fold = 'Q_to_P'],
  ['configuration method mismatch', ({ index }) => index.configurations[0].weighting = 'joint'],
  ['configuration traversal', ({ index }) => index.configurations[0].decisions_file = '../escape.json'],
  ['duplicate window', ({ decisions }) => { const d = decisions['P_to_Q__A__uniform.json']; d.decisions[1] = structuredClone(d.decisions[0]); }],
  ['invented identity', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].identity.clock_id = 'other'],
  ['wrong provenance', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].provenance.manifest_sha256 = hash('other')],
  ['wrong calibrator id', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].experts[0].calibrator.id = 'Q_to_P/V3'],
  ['wrong calibrator receipt hash', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].experts[0].calibrator.sha256 = hash('other')],
  ['wrong native score', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].experts[0].native_score = 0],
  ['wrong calibrator parameters', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].experts[0].calibrator.slope = 2],
  ['wrong checkpoint provenance', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].experts[0].checkpoint_sha256s = [hash('other')]],
  ['changed reference', ({ decisions }) => decisions['P_to_Q__A__uniform.json'].decisions[0].reference.label = 'AFIB'],
  ['wrong evaluation population', ({ docs }) => docs['evaluations.json'][0].evaluation_participants = ['116']],
  ['wrong frozen population', ({ docs }) => docs['manifest.json'].repetitions[0].fit_participants = ['108']],
  ['wrong calibrator fit supports', ({ docs }) => docs['calibrators.json']['P_to_Q/V3'].fit_support_ids.pop()],
  ['wrong freeze hash', ({ docs }) => docs['freeze-receipt.json'].manifest_hash = hash('other')]
];
for (const [name, mutate] of chainMutations) test(`structural chain rejects ${name} even with artificial re-sealed inputs`, () => {
  const f = fixture(mutate); try { assert.throws(() => f.archive.list({ configuration: 'P_to_Q/A/uniform' })); } finally { f.close(); }
});
test('paths and replacement of an intermediate directory with a symlink are rejected', () => {
  const f = fixture(); try {
    assert.throws(() => createCommitteeArchiveCore({ ...f.options, indexPath: '/etc/passwd' }).catalog(), /fuera/);
    fs.symlinkSync(f.indexPath, path.join(f.web, 'alias.json'));
    assert.throws(() => createCommitteeArchiveCore({ ...f.options, indexPath: path.join(f.web, 'alias.json') }).catalog(), /simbólicos/);
    f.archive.list({ configuration: config().id }); fs.renameSync(f.web, `${f.web}-old`); fs.symlinkSync(`${f.web}-old`, f.web);
    assert.throws(() => f.archive.list({ configuration: config().id }), /simbólicos/);
  } finally { f.close(); }
});
for (const race of ['beforeOpen','afterRead']) test(`TOCTOU ${race}: replaced inode is rejected before caching`, () => {
  const f = fixture(); try {
    const stats = { read_ms: 0, hash_ms: 0, bytes_read: 0 }, target = path.join(f.web, 'P_to_Q__A__joint.json');
    assert.throws(() => readVerified(f.root, target, 1e6, stats, { [race](file) { fs.renameSync(file, `${file}.old`); fs.copyFileSync(`${file}.old`, file); } }), /cambió/);
  } finally { f.close(); }
});
test('TOCTOU: FIFO replacement cannot block open before fstat rejection', () => {
  const f = fixture(); try {
    const stats = { read_ms: 0, hash_ms: 0, bytes_read: 0 }, target = path.join(f.web, 'P_to_Q__A__joint.json');
    assert.throws(() => readVerified(f.root, target, 1e6, stats, { beforeOpen(file) {
      fs.unlinkSync(file); require('node:child_process').execFileSync('mkfifo', [file]);
    } }), /cambió/);
  } finally { f.close(); }
});
test('invalid filters and arbitrary file input are rejected', () => {
  const f = fixture(); try {
    for (const extra of [{ filename: '/etc/passwd' }, { offset: '-1' }, { offset: '1.2' }, { start: 'NaN' }, { start: '20', end: '10' }, { outcome: 'NORMAL' }, { record: ['108','116'] }])
      assert.throws(() => f.archive.list({ configuration: config().id, ...extra }));
    assert.throws(() => f.archive.detail(config().id, '../../index.json'));
  } finally { f.close(); }
});
test('unconfigured and untrusted bundles are explicit unavailable; no model import or substitute', async () => {
  const a = createCommitteeArchive({ repoRoot: '/tmp', indexPath: '' }), f = fixture(), untrusted = createCommitteeArchive({ repoRoot: f.root, indexPath: f.indexPath });
  try { await assert.rejects(a.catalog(), /no disponible/); await assert.rejects(untrusted.catalog(), /anclaje/); }
  finally { await a.close(); await untrusted.close(); f.close(); }
  for (const file of ['committeeArchive','committeeArchiveCore','committeeArchiveContract','committeeArchiveWorker'])
    assert.doesNotMatch(fs.readFileSync(require.resolve(`../src/research/${file}`), 'utf8'), /require\(['"][^'"]*(?:Executor|mqtt|researchService|child_process)/);
});
test('worker serializes bounded concurrency, preserves cache and closes queued work', async () => {
  const f = fixture(), a = createCommitteeArchive(f.options);
  try {
    const requests = Array.from({ length: MAX_PENDING }, () => a.list({ configuration: config().id }));
    await assert.rejects(a.catalog(), /ocupada/);
    const results = await Promise.all(requests); assert.ok(results.every(r => r.total === 4));
    const diagnostics = await a.diagnostics(); assert.equal(diagnostics.configuration_parses, 1); assert.equal(diagnostics.cache_hits, MAX_PENDING - 1);
    const pending = [a.list({ configuration: config().id }), a.catalog()]; const settled = Promise.allSettled(pending); await a.close();
    assert.ok((await settled).every(r => r.status === 'rejected')); await assert.rejects(a.catalog(), /cerrada/);
  } finally { await a.close(); f.close(); }
});
test('worker failure rejects active and queued requests; recovery waits for old worker termination', async () => {
  const { EventEmitter } = require('node:events'); let started = 0, finishTermination;
  const workers = [];
  const a = createCommitteeArchive({ repoRoot: '/tmp', indexPath: '', workerFactory() {
    const w = new EventEmitter(); started++; workers.push(w); w.ref = w.unref = () => {};
    w.postMessage = ({ id }) => { if (started > 1) queueMicrotask(() => w.emit('message', { id, value: { status: 'available' } })); };
    w.terminate = () => started === 1 ? new Promise(resolve => { finishTermination = resolve; }) : Promise.resolve(); return w;
  } });
  try {
    const first = a.catalog(), queued = a.catalog(), failures = Promise.allSettled([first, queued]); workers[0].emit('error', new Error('artificial crash'));
    assert.ok((await failures).every(x => x.status === 'rejected'));
    const recovered = a.catalog(); assert.equal(started, 1); finishTermination(); assert.equal((await recovered).status, 'available'); assert.equal(started, 2);
  } finally { await a.close(); }
});
test('worker constructor failure clears its queue and permits a later recovery', async () => {
  const { Worker } = require('node:worker_threads'); const f = fixture(); let fail = true;
  const a = createCommitteeArchive({ ...f.options, workerFactory(file, options) { if (fail) throw new Error('artificial resource exhaustion'); return new Worker(file, options); } });
  try {
    for (let i = 0; i < MAX_PENDING + 2; i++) await assert.rejects(a.catalog(), /No se pudo iniciar/);
    fail = false; assert.equal((await a.catalog()).configurations.length, 24);
  } finally { await a.close(); f.close(); }
});
