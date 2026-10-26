// No genuine ECG/checkpoint: manufactured bytes or zero weights only.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { createFcnExecutor, inputHash, PROFILE, BINDING, validateScientificApprovals } = require('../src/research/fcnExecutor');
const { sha256, TEMPORAL_POLICY, FCN_MODEL } = require('../src/research/artifactRegistry');
const repoRoot = path.resolve(__dirname, '../..');

function write(root, name, value) {
  const file = path.join(root, name);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const bytes = Buffer.isBuffer(value) ? value : Buffer.from(JSON.stringify(value));
  fs.writeFileSync(file, bytes, { mode: 0o600 });
  return sha256(bytes);
}
function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-executor-fixture-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const X = Array.from({ length: 3600 }, (_, i) => (i % 64) / 64 - .5);
  const float32 = Buffer.alloc(3600 * 4); X.forEach((v, i) => float32.writeFloatLE(v, i * 4));
  const recipe = { seed: 42, fixture_only: true };
  const manifest = { schema: 'issue142_fcn_operational/1.0.0', kind: 'fixture', approved: true,
    model_id: 'manufactured-fcn', model_version: 'fixture-only', profile: PROFILE, checkpoint_epoch: 14,
    temporal_policy_ref: TEMPORAL_POLICY, recipe_path: 'private/recipe.json', recipe_sha256: write(root, 'private/recipe.json', recipe),
    paths: { checkpoint: 'private/checkpoint', transform: 'private/transform', executed_config: 'private/executed' }, hashes: {} };
  for (const name of ['checkpoint', 'transform', 'executed_config']) manifest.hashes[name] = write(root, manifest.paths[name],
    name === 'executed_config' ? { design: recipe, batch: 16 } : Buffer.from(`MANUFACTURED ${name}`));
  const grant = { schema: 'issue142_bounded_inference/1.0.0', approved: true, operation: 'bounded_fcn_equivalence',
    author: 'ARTIFICIAL TEST', authorization_id: 'fixture-only', model_id: manifest.model_id, model_version: manifest.model_version,
    manifest_sha256: write(root, 'private/manifest.json', manifest), max_forwards: 8, routes: ['offline', 'web'],
    tolerances: { atol: 0, rtol: 0 }, created_at: new Date(Date.now() - 1000).toISOString(), expires_at: new Date(Date.now() + 3600000).toISOString(),
    windows: ['100', '203'].flatMap(rid => [0, 3600].map(start => ({ window_id: `artificial-window/${rid}/${start}`, record_id: rid,
      split: rid === '100' ? 'train' : 'validation', source_ref: `artificial/${rid}`, clock_id: `artificial/${rid}/clock`,
      signal_epoch_id: `artificial/${rid}/epoch`, start_tick: start, end_tick: start + 3600, x_sha256: inputHash(X), tensor_sha256: sha256(float32) }))) };
  const config = { schema: 'issue142_fcn_executor_config/1.0.0', manifest_path: 'private/manifest.json', manifest_sha256: grant.manifest_sha256,
    authorization_path: 'private/authorization.json', authorization_sha256: write(root, 'private/authorization.json', grant), state_dir: 'private/state' };
  write(root, 'private/config.json', config);
  return { root, X, manifest, grant, config, window: (index = 0) => ({ ...grant.windows[index], profile: PROFILE, X: X.slice() }),
    updateGrant() { config.authorization_sha256 = write(root, config.authorization_path, grant); write(root, 'private/config.json', config); },
    updateManifest() { config.manifest_sha256 = write(root, config.manifest_path, manifest); grant.manifest_sha256 = config.manifest_sha256; this.updateGrant(); },
    state() { return JSON.parse(fs.readFileSync(path.join(root, 'private/state/state.json'))); } };
}
function fakeFactory(f, behavior = {}) {
  const calls = [];
  return { calls, factory() {
    let alive = true;
    return { get alive() { return alive; }, close() { alive = false; }, async call(request, signal) {
      calls.push(request);
      if (request.op === 'load') return { loaded: true, forwards: 0, load_seconds: 0 };
      if (behavior.predict) return behavior.predict(request, signal);
      return { status: 'COMPLETED', model_id: f.manifest.model_id, model_version: f.manifest.model_version,
        checkpoint_sha256: f.manifest.hashes.checkpoint, binding: request.binding, tensor_sha256: request.binding.tensor_sha256,
        route: request.route, class_order: ['N', 'AFIB'], predicted_class: 'N', scores: [.5, .5], logits: [0, 0],
        device: 'cpu', precision: 'float32', batch: 1, threads: 4, batchnorm_unchanged: true };
    } };
  } };
}
function executor(f, fake, extra = {}) {
  return createFcnExecutor({ repoRoot: f.root, configPath: 'private/config.json', fixtureOnly: true, workerFactory: fake.factory, ...extra });
}

test('missing authority exposes implementation, no loading or forward', () => {
  const ex = createFcnExecutor({ repoRoot, configPath: null });
  assert.equal(ex.capabilities().implemented, true);
  assert.equal(ex.capabilities().loaded, false);
  assert.equal(ex.capabilities().authorized, false);
});
test('capabilities and explicit loading never forward', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake);
  assert.equal(ex.capabilities().artifact_verified, true);
  assert.equal(ex.capabilities().loaded, false);
  assert.equal(fake.calls.length, 0);
  await ex.load(); await ex.load();
  assert.equal(fake.calls.length, 1);
  assert.equal(ex.capabilities().available, true);
});
test('explicit load required, no reservation consumed by an unloaded model', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake);
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /explicit_load/);
  assert.equal(Object.keys(f.state().operations).length, 0);
});
test('two routes independently consume once, playback reuses exact result after restart', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake);
  await ex.load();
  const one = await ex.execute({ window: f.window(), route: 'web' });
  const two = await ex.execute({ window: f.window(), route: 'offline' });
  assert.notEqual(one.consumption_key, two.consumption_key);
  assert.equal(fake.calls.length, 3);
  ex.close();
  const restarted = executor(f, fake);
  const reused = await restarted.execute({ window: f.window(), route: 'web' });
  assert.equal(reused.reused, true);
  assert.equal(reused.display_notice, 'Resultado conservado de la comprobación');
  assert.equal(fake.calls.length, 3);
  assert.equal(Object.keys(f.state().operations).length, 2);
});
test('exactly eight fixed operations across clients, no generation/seek refill', async t => {
  const f = fixture(t), fake = fakeFactory(f), a = executor(f, fake), b = executor(f, fake);
  await a.load(); await b.load();
  for (let i = 0; i < 4; i++) for (const route of ['offline', 'web']) await (route === 'web' ? a : b).execute({ window: { ...f.window(i), generation: i }, route });
  assert.equal(Object.keys(f.state().operations).length, 8);
  assert.equal(a.capabilities().available, false);
  assert.equal((await b.execute({ window: { ...f.window(), generation: 999 }, route: 'web' })).reused, true);
  assert.equal(fake.calls.filter(c => c.op === 'predict').length, 8);
  await assert.rejects(a.execute({ window: { ...f.window(), end_tick: 10800 }, route: 'web' }), /scope/);
});
test('concurrent clients share exclusive persistent lock', async t => {
  const f = fixture(t);
  let release;
  const delayed = fakeFactory(f, { predict: () => new Promise(resolve => { release = resolve; }) });
  const a = executor(f, delayed), b = executor(f, fakeFactory(f));
  await a.load(); await b.load();
  const first = a.execute({ window: f.window(), route: 'web' });
  await assert.rejects(b.execute({ window: f.window(1), route: 'offline' }), /campaign_locked/);
  release({ status: 'INVALID' });
  await assert.rejects(first, /output_identity/);
  assert.equal(Object.keys(f.state().operations).length, 1);
});
test('timeout is persisted and consumes one; no retry/new route after restart', async t => {
  const f = fixture(t), fake = fakeFactory(f, { predict: async () => { throw Object.assign(new Error('fcn_timeout'), { code: 'fcn_timeout' }); } });
  const ex = executor(f, fake); await ex.load();
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /timeout/);
  assert.equal(f.state().stopped, true);
  assert.equal(Object.values(f.state().operations)[0].status, 'FAILED');
  const restarted = executor(f, fakeFactory(f)); await restarted.load();
  await assert.rejects(restarted.execute({ window: f.window(), route: 'offline' }), /not_repeatable/);
  await assert.rejects(restarted.execute({ window: f.window(), route: 'web' }), /not_repeatable/);
});
test('cancellation before execution consumes zero', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)), controller = new AbortController();
  controller.abort();
  await assert.rejects(ex.execute({ window: f.window(), route: 'web', signal: controller.signal }), /cancelled/);
  assert.equal(fs.existsSync(path.join(f.root, 'private/state')), false);
});
test('cancelled late response discarded, failure persisted', async t => {
  const f = fixture(t), controller = new AbortController();
  const fake = fakeFactory(f, { predict: async () => { controller.abort(); return {}; } });
  const ex = executor(f, fake); await ex.load();
  await assert.rejects(ex.execute({ window: f.window(), route: 'web', signal: controller.signal }), /output_identity/);
  assert.equal(f.state().stopped, true);
});
test('invalid amplitude/profile/source before reserve', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load();
  for (const w of [{ ...f.window(), X: [0] }, { ...f.window(), X: Array(3600).fill(NaN) },
    { ...f.window(), profile: { ...PROFILE, unit: 'ADC_count' } }, { ...f.window(), record_id: '999' },
    { ...f.window(), X: f.X.map(x => x + 1) }, { ...f.window(), clock_id: 'another-clock' }]) {
    await assert.rejects(ex.execute({ window: w, route: 'web' }));
  }
  assert.equal(fs.existsSync(path.join(f.root, 'private/state')), false);
});
test('denied, expired and extended grants never construct a worker', async t => {
  for (const mutate of [g => { g.approved = false; }, g => { g.expires_at = '2020-01-01T00:00:00Z'; }, g => { g.max_forwards = 9; }]) {
    const f = fixture(t), fake = fakeFactory(f); mutate(f.grant); f.updateGrant();
    const ex = executor(f, fake); await assert.rejects(ex.load()); assert.equal(fake.calls.length, 0);
  }
});
test('hash mismatch and modified scientific profile rejected before worker', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake);
  fs.appendFileSync(path.join(f.root, f.manifest.paths.checkpoint), 'changed');
  await assert.rejects(ex.load(), /hash_mismatch/); assert.equal(fake.calls.length, 0);
  const g = fixture(t); g.manifest.profile = { ...PROFILE, shape: [1, 1, 3600] }; g.updateManifest();
  await assert.rejects(executor(g, fake).load(), /profile/);
});
test('paths outside root and symlinks rejected', async t => {
  const f = fixture(t), fake = fakeFactory(f);
  f.config.manifest_path = '../private'; write(f.root, 'private/config.json', f.config);
  await assert.rejects(executor(f, fake).load(), /outside_allowed_root/);
  f.config.manifest_path = 'private/link'; fs.symlinkSync(path.join(f.root, 'private/manifest.json'), path.join(f.root, 'private/link'));
  write(f.root, 'private/config.json', f.config);
  await assert.rejects(executor(f, fake).load(), /symlink/);
});
test('revocation blocks resident and stored results, model identity cannot switch', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  f.grant.approved = false; f.updateGrant();
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /authorization_invalid/);
  assert.equal(ex.capabilities().authorized, false);
  f.grant.approved = true; f.grant.model_id = 'another'; f.updateGrant();
  await assert.rejects(ex.load(), /authorization_invalid/);
});
test('deleted state or stale lock cannot reset budget', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  fs.unlinkSync(path.join(f.root, 'private/state/state.json'));
  await assert.rejects(ex.execute({ window: f.window(), route: 'offline' }), /state_missing_no_reset/);
  fs.writeFileSync(path.join(f.root, 'private/state/.execution.lock'), 'unreconciled crash', { mode: 0o600 });
  await assert.rejects(ex.execute({ window: f.window(), route: 'offline' }), /campaign_locked/);
});
test('orphan reservation blocks new work without reconciling history', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  const state = f.state(); Object.values(state.operations)[0].status = 'RESERVED';
  write(f.root, 'private/state/state.json', state);
  await assert.rejects(ex.execute({ window: f.window(1), route: 'web' }), /incomplete_previous_operation/);
});
test('output/model mismatch stops consumed campaign', async t => {
  const f = fixture(t), fake = fakeFactory(f, { predict: async () => ({ status: 'COMPLETED', model_id: 'wrong' }) });
  const ex = executor(f, fake); await ex.load();
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /output_identity/);
  assert.equal(f.state().stopped, true);
});
test('cached response integrity must hold', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  const state = f.state(); Object.values(state.operations)[0].result.scores = [.1, .9];
  write(f.root, 'private/state/state.json', state);
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /result_integrity/);
});
test('actual JSON-line worker: artificial zero weights, exact two-route scores, no implicit forward', async t => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-rpc-fixture-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  fs.symlinkSync(path.join(repoRoot, '.venv-ritmos'), path.join(root, '.venv-ritmos'));
  fs.mkdirSync(path.join(root, 'ml')); fs.symlinkSync(path.join(repoRoot, 'ml/src'), path.join(root, 'ml/src'));
  const build = spawnSync(path.join(repoRoot, '.venv-ritmos/bin/python'), ['-B', '-c',
    'from pathlib import Path; from test_web_fcn_worker import fixture; import sys; fixture(Path(sys.argv[1]))', root],
  { cwd: repoRoot, env: { ...process.env, PYTHONPATH: path.join(repoRoot, 'ml/tests'), PYTHONDONTWRITEBYTECODE: '1', CUDA_VISIBLE_DEVICES: '' }, encoding: 'utf8' });
  assert.equal(build.status, 0, build.stderr);
  const grant = JSON.parse(fs.readFileSync(path.join(root, 'private/authorization.json')));
  const ex = createFcnExecutor({ repoRoot: root, configPath: 'private/config.json', fixtureOnly: true });
  t.after(() => ex.close());
  assert.equal(ex.capabilities().loaded, false);
  assert.equal((await ex.load()).forwards, 0);
  const X = Array.from({ length: 3600 }, (_, i) => (i % 64) / 64 - .5);
  const window = { ...grant.windows[0], profile: PROFILE, X };
  const web = await ex.execute({ window, route: 'web' });
  const offline = await ex.execute({ window, route: 'offline' });
  assert.deepEqual(web.scores, [.5, .5]); assert.deepEqual(web.scores, offline.scores);
  assert.equal(web.predicted_class, 'N'); assert.equal(web.batchnorm_unchanged, true);
  assert.equal(ex.capabilities().forwards_reserved, 2);
  ex.close();
  // A new OS process displays the already persisted result without loading or
  // running a model. This is a restart test, not merely another JS instance.
  const child = spawnSync(process.execPath, ['-e',
    "const {createFcnExecutor}=require(process.argv[1]); const ex=createFcnExecutor({repoRoot:process.argv[2],configPath:'private/config.json',fixtureOnly:true}); ex.execute({window:JSON.parse(process.argv[3]),route:'web'}).then(r=>process.stdout.write(JSON.stringify({reused:r.reused,scores:r.scores,cap:ex.capabilities()}))).catch(e=>{console.error(e.code);process.exitCode=1});",
    path.join(repoRoot, 'backend/src/research/fcnExecutor.js'), root, JSON.stringify(window)], { encoding: 'utf8' });
  assert.ifError(child.error);
  assert.equal(child.status, 0, child.stderr);
  const persisted = JSON.parse(child.stdout);
  assert.equal(persisted.reused, true); assert.equal(persisted.cap.loaded, false);
  assert.equal(persisted.cap.forwards_reserved, 2); assert.deepEqual(persisted.scores, web.scores);
  const timed = createFcnExecutor({ repoRoot: root, configPath: 'private/config.json', fixtureOnly: true, timeoutMs: 1 });
  t.after(() => timed.close());
  await assert.rejects(timed.load(), /timeout/);
  assert.equal(timed.capabilities().forwards_reserved, 2); // load timeout performs no forward
});

function approvalFixture(t) {
  const f = fixture(t), base = 'ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/';
  const manifest = { paths: { checkpoint: `${base}checkpoint.pt`, transform: `${base}transform.json`, executed_config: `${base}executed_config.json` },
    approved_subjects: {}, approvals: {} };
  const academic = { issue: 139, proposed_schema_label: 'rhythm_freeze_draft/1.0.0', scenario: 'A',
    limited_author_decisions: { selected_attempt: FCN_MODEL.version, selected_seed: 42, selected_checkpoint_epoch: 14, refit: 'NO_REFIT_THIS_VERSION' },
    artifact: { selected_checkpoint: { path: manifest.paths.checkpoint, sha256: FCN_MODEL.hash } },
    preparation: { normalizer: { path: manifest.paths.transform, sha256: FCN_MODEL.transform_sha256 } },
    recipe: { executed_config: { path: manifest.paths.executed_config, sha256: FCN_MODEL.executed_config_sha256 },
      source_config: { sha256: 'e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241' }, seed: 42, checkpoint_epoch: 14 } };
  const temporal = { temporal_policy_id: 'rhythm_nonoverlap_10s', revision: '1.0.0', duration_seconds: 10, stride_seconds: 10, first_decision_offset_seconds: 10 };
  const paths = { academic_manifest: 'docs/ml/issue_139_finalistas_estabilidad_freeze.md', temporal_policy: 'docs/architecture/temporal_policy_10s_nonoverlap_v1.md' };
  const approvals = {};
  for (const [key, subject] of [['academic_manifest', academic], ['temporal_policy', temporal]]) {
    const block = JSON.stringify(subject, null, 2);
    const fileSha = write(f.root, paths[key], Buffer.from('ARTIFICIAL APPROVAL TEST ONLY\n\n```json\n' + block + '\n```\n'));
    approvals[key] = { schema: 'issue142_scientific_acceptance/1.0.0', approved: true, author: 'ARTIFICIAL TEST', approved_at: new Date().toISOString(),
      decision: key === 'academic_manifest' ? 'ACCEPT_COMPLETE_MANIFEST' : 'ACCEPT_TEMPORAL_POLICY', freeze_decision: 'APPROVED', subject_path: paths[key], subject_sha256: fileSha,
      subject_object_sha256: key === 'academic_manifest' ? sha256(block) : TEMPORAL_POLICY.split('sha256:')[1],
      subject_object_hash_algorithm: key === 'academic_manifest' ? 'sha256_utf8_json_block' : 'sha256_canonical_issue120' };
    manifest.approved_subjects[key] = fileSha;
    manifest.approvals[key] = { path: `private/${key}-acceptance.json`, sha256: write(f.root, `private/${key}-acceptance.json`, approvals[key]) };
  }
  const resolution = { schema: 'issue142_academic_applicability/1.0.0', author: 'ARTIFICIAL TEST', decided_at: new Date().toISOString(),
    rationale: 'Manufactured scope decision for engineering regression only', academic_object_sha256: approvals.academic_manifest.subject_object_sha256,
    decision: 'NOT_APPLICABLE', evidence: [{ path: 'private/fake-evidence.txt', sha256: write(f.root, 'private/fake-evidence.txt', Buffer.from('ARTIFICIAL EVIDENCE ONLY')) }] };
  manifest.academic_resolution = { path: 'private/scope.json', sha256: write(f.root, 'private/scope.json', resolution) };
  return { ...f, manifest, academic, temporal, approvals, resolution,
    saveApproval(key) { manifest.approvals[key].sha256 = write(f.root, manifest.approvals[key].path, approvals[key]); },
    saveSubject(key, object) { const block = JSON.stringify(object, null, 2); const hash = write(f.root, paths[key], Buffer.from('```json\n' + block + '\n```\n'));
      approvals[key].subject_sha256 = hash; manifest.approved_subjects[key] = hash;
      if (key === 'academic_manifest') approvals[key].subject_object_sha256 = sha256(block);
      this.saveApproval(key); } };
}
test('scientific approvals bind exact objects and explicit evidenced applicability', t => {
  const f = approvalFixture(t);
  validateScientificApprovals(f.root, f.manifest);
  f.resolution.decision = 'REQUIREMENT_SATISFIED'; f.manifest.academic_resolution.sha256 = write(f.root, 'private/scope.json', f.resolution);
  validateScientificApprovals(f.root, f.manifest);
  delete f.manifest.academic_resolution;
  f.manifest.academic_dependency_applicable = false;
  assert.throws(() => validateScientificApprovals(f.root, f.manifest));
});
test('approval of unrelated subject cannot authorize real operational mapping', t => {
  const f = approvalFixture(t);
  f.approvals.academic_manifest.subject_path = 'private/unrelated.json'; f.saveApproval('academic_manifest');
  assert.throws(() => validateScientificApprovals(f.root, f.manifest), /scientific_approval_missing/);
  const g = approvalFixture(t); g.academic.limited_author_decisions.selected_seed = 43; g.saveSubject('academic_manifest', g.academic);
  assert.throws(() => validateScientificApprovals(g.root, g.manifest), /mapping_mismatch/);
});
test('self-consistent different temporal object does not match fixed policy', t => {
  const f = approvalFixture(t); f.temporal.duration_seconds = 20; f.saveSubject('temporal_policy', f.temporal);
  assert.throws(() => validateScientificApprovals(f.root, f.manifest), /temporal_subject_mismatch/);
});
test('input identity failure after start durably stops another valid operation', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  const changed = f.window(1); changed.X[0] += 1;
  await assert.rejects(ex.execute({ window: changed, route: 'web' }), /scope_mismatch/);
  assert.equal(f.state().stopped, true);
  const restarted = executor(f, fake); await restarted.load();
  await assert.rejects(restarted.execute({ window: f.window(), route: 'offline' }), /not_repeatable/);
  assert.equal(fake.calls.filter(c => c.op === 'predict').length, 1);
});
test('scores inconsistent with finite logits stop campaign', async t => {
  const f = fixture(t), base = fakeFactory(f);
  const fake = fakeFactory(f, { predict: async request => ({ ...(await base.factory().call(request)), scores: [.1, .9] }) });
  const ex = executor(f, fake); await ex.load();
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /output_identity/);
  assert.equal(f.state().stopped, true);
});

test('service protocol error hook consumes nothing before start, stops started campaign', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake);
  assert.equal(ex.stopForProtocolError('support_mismatch'), false);
  assert.equal(fs.existsSync(path.join(f.root, 'private/state')), false);
  await ex.load(); await ex.execute({ window: f.window(), route: 'web' });
  assert.equal(ex.stopForProtocolError('decision_time_mismatch'), true);
  assert.equal(f.state().stopped, true);
  await assert.rejects(ex.execute({ window: f.window(), route: 'offline' }), /not_repeatable/);
  assert.equal(Object.keys(f.state().operations).length, 1);
});
test('protocol stop uses last validated identity after revocation, without granting access', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  f.grant.approved = false; f.updateGrant();
  assert.equal(ex.stopForProtocolError('authorization_revoked'), true);
  assert.equal(f.state().stopped, true); assert.equal(ex.capabilities().authorized, false);
  const empty = createFcnExecutor({ repoRoot: f.root, configPath: null });
  assert.equal(empty.stopForProtocolError('invalid_input'), false);
});
