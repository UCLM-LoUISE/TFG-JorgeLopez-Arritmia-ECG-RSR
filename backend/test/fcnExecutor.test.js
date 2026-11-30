// No genuine ECG/checkpoint: manufactured bytes or zero weights only.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { createFcnExecutor, inputHash, PROFILE, BINDING, validateScientificApprovals, validateAuthorityScope, readAuthority } = require('../src/research/fcnExecutor');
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
      const claim = path.join(f.root, 'private/state', `forward-${request.key}.claim`);
      if (!fs.existsSync(claim)) fs.writeFileSync(claim, request.token, { mode: 0o600, flag: 'wx' });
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
  const restarted = executor(f, fakeFactory(f)); await assert.rejects(restarted.load(), /not_repeatable/);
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
  const restarted = executor(f, fake); await assert.rejects(restarted.load(), /not_repeatable/);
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

test('regression C: deleted state advertises unknown budget and unavailable without writes', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  fs.unlinkSync(path.join(f.root, 'private/state/state.json'));
  const before = fs.readdirSync(path.join(f.root, 'private/state')).sort();
  const capability = ex.capabilities();
  assert.equal(capability.available, false);
  assert.equal(capability.forwards_reserved, null);
  assert.ok(capability.blockers.includes('fcn_state_missing_no_reset'));
  assert.deepEqual(fs.readdirSync(path.join(f.root, 'private/state')).sort(), before);
});
test('regression E: class discrepancy stops pair and further forwards durably', async t => {
  const f = fixture(t), base = fakeFactory(f);
  const fake = fakeFactory(f, { predict: async request => ({ ...(await base.factory().call(request)),
    ...(request.route === 'web' ? { predicted_class: 'AFIB', scores: [.25, .75], logits: [0, Math.log(3)] } : {}) }) });
  const ex = executor(f, fake); await ex.load();
  await ex.execute({ window: f.window(), route: 'offline' });
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /equivalence_discrepancy/);
  const restarted = executor(f, fake);
  await assert.rejects(restarted.execute({ window: f.window(1), route: 'web' }));
  await assert.rejects(restarted.execute({ window: f.window(), route: 'offline' }));
  assert.equal(fake.calls.filter(c => c.op === 'predict').length, 2);
  assert.equal(f.state().stopped, true);
});

function stateSnapshot(f) {
  const dir = path.join(f.root, 'private/state');
  return fs.existsSync(dir) ? Object.fromEntries(fs.readdirSync(dir).sort().map(name => [name, sha256(fs.readFileSync(path.join(dir, name)))])) : null;
}
test('observational APIs leave never-started state nonexistent and expose four exact cases', t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake);
  assert.equal(ex.capabilities().forwards_reserved, 0);
  const descriptor = ex.campaignDescriptor(), status = ex.campaignStatus();
  assert.equal(descriptor.windows.length, 4); assert.equal(status.status, 'PENDING');
  assert.equal(status.completed_pairs, 0); assert.equal(status.pairs.length, 4);
  assert.ok(descriptor.windows.every(row => Object.keys(row).sort().join() === [...BINDING].sort().join()));
  assert.equal(stateSnapshot(f), null); assert.equal(fake.calls.length, 0);
});
for (const [label, mutate, reason] of [
  ['JSON corruption', f => fs.writeFileSync(path.join(f.root, 'private/state/state.json'), '{'), 'fcn_state_integrity_failed'],
  ['schema corruption', f => { const s = f.state(); s.schema = 'wrong'; write(f.root, 'private/state/state.json', s); }, 'fcn_state_integrity_failed'],
  ['foreign authorization', f => { f.grant.authorization_id = 'different'; f.updateGrant(); }, 'fcn_state_integrity_failed'],
  ['altered result', f => { const s = f.state(); Object.values(s.operations)[0].result.scores = [.1, .9]; write(f.root, 'private/state/state.json', s); }, 'fcn_result_integrity_failed'],
  ['missing initialization anchor', f => fs.unlinkSync(path.join(f.root, 'private/state/initialized')), 'fcn_initialization_anchor_missing'],
  ['orphan claim', f => write(f.root, `private/state/forward-${'a'.repeat(64)}.claim`, Buffer.from('irreversible')), 'fcn_consumption_history_mismatch'],
  ['missing completed claim', f => fs.unlinkSync(path.join(f.root, 'private/state', `forward-${Object.keys(f.state().operations)[0]}.claim`)), 'fcn_completed_claim_missing'],
  ['wrong claim token', f => write(f.root, `private/state/forward-${Object.keys(f.state().operations)[0]}.claim`, Buffer.from('wrong')), 'fcn_claim_integrity_failed'],
  ['altered comparison evidence', f => { const s = f.state(); s.equivalence.completed_pairs = 4; write(f.root, 'private/state/state.json', s); }, 'fcn_comparison_integrity_failed']
]) test(`capabilities blocks ${label} with unknown count; no observation writes or forward`, async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' }); mutate(f);
  const before = stateSnapshot(f), cap = ex.capabilities();
  assert.equal(cap.available, false); assert.equal(cap.forwards_reserved, null);
  assert.ok(cap.blockers.includes(reason), JSON.stringify(cap)); assert.deepEqual(stateSnapshot(f), before);
  await assert.rejects(ex.execute({ window: f.window(1), route: 'web' }));
  assert.equal(fake.calls.filter(c => c.op === 'predict').length, 1);
});
test('orphan reservation retains known consumed count and blocks without reconciliation', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake); await ex.load();
  await ex.execute({ window: f.window(), route: 'web' });
  const s = f.state(); Object.values(s.operations)[0].status = 'RESERVED'; write(f.root, 'private/state/state.json', s);
  const before = stateSnapshot(f), cap = ex.capabilities();
  assert.equal(cap.forwards_reserved, 1); assert.equal(cap.available, false);
  assert.deepEqual(cap.blockers, ['fcn_incomplete_previous_operation']); assert.deepEqual(stateSnapshot(f), before);
});
test('active concurrent lock is BUSY, preserves legitimate first client and known reservation', async t => {
  const f = fixture(t), base = fakeFactory(f); let release;
  const fake = fakeFactory(f, { predict: request => new Promise(resolve => { release = async () => resolve(await base.factory().call(request)); }) });
  const ex = executor(f, fake), other = executor(f, fakeFactory(f)); await ex.load(); await other.load();
  const pending = ex.execute({ window: f.window(), route: 'web' });
  const before = stateSnapshot(f), cap = other.capabilities();
  assert.equal(cap.campaign_status, 'BUSY'); assert.equal(cap.forwards_reserved, 1); assert.equal(cap.campaign_stopped, false);
  assert.deepEqual(stateSnapshot(f), before);
  await assert.rejects(other.execute({ window: f.window(1), route: 'web' }), /campaign_locked/);
  await release(); const result = await pending;
  assert.equal(result.status, 'COMPLETED'); assert.equal(f.state().stopped, false);
});
test('stale lock is blocked and never removed or converted into a new campaign', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load(); await ex.execute({ window: f.window(), route: 'web' });
  write(f.root, 'private/state/.execution.lock', { pid: 2147483647, authorization_id: f.grant.authorization_id });
  const before = stateSnapshot(f), cap = ex.capabilities();
  assert.equal(cap.campaign_status, 'BLOCKED'); assert.deepEqual(cap.blockers, ['fcn_campaign_lock_unresolved']);
  assert.equal(cap.forwards_reserved, 1); assert.deepEqual(stateSnapshot(f), before);
});
test('STOP_REQUESTED alone stops capability and cached reuse without hiding history', async t => {
  const f = fixture(t), ex = executor(f, fakeFactory(f)); await ex.load(); await ex.execute({ window: f.window(), route: 'web' });
  write(f.root, 'private/state/STOP_REQUESTED.json', { authorization_sha256: f.config.authorization_sha256, error_code: 'external_stop', at: new Date().toISOString() });
  const before = stateSnapshot(f), cap = ex.capabilities();
  assert.equal(cap.campaign_stopped, true); assert.equal(cap.forwards_reserved, 1); assert.equal(cap.available, false);
  assert.deepEqual(stateSnapshot(f), before);
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /not_repeatable/);
  assert.equal(ex.campaignStatus().status, 'STOPPED');
});
test('four exact pairs complete only after eighth operation; order and restart preserve pending status', async t => {
  const f = fixture(t), fake = fakeFactory(f); let ex = executor(f, fake); await ex.load();
  for (let i = 0; i < 4; i++) {
    const first = i % 2 ? 'offline' : 'web', second = first === 'web' ? 'offline' : 'web';
    const half = await ex.execute({ window: f.window(i), route: first });
    assert.equal(half.equivalence.status, 'PENDING_PAIR'); assert.equal(ex.campaignStatus().status, 'PENDING');
    ex.close(); ex = executor(f, fake); await ex.load();
    const whole = await ex.execute({ window: f.window(i), route: second });
    assert.equal(whole.equivalence.status, 'PASS'); assert.equal(whole.equivalence.max_scores_difference, 0);
    assert.equal(whole.equivalence.max_logits_difference, 0);
    assert.equal(ex.campaignStatus().completed_pairs, i + 1);
  }
  assert.equal(ex.campaignStatus().status, 'COMPLETED'); assert.equal(ex.capabilities().forwards_reserved, 8);
  assert.equal(ex.capabilities().available, false);
  assert.equal((await ex.execute({ window: f.window(), route: 'web' })).reused, true);
  assert.equal(fake.calls.filter(c => c.op === 'predict').length, 8);
});
test('same-class unequal scores fail exact tolerance, preserve both outputs and block cached evidence', async t => {
  const f = fixture(t), base = fakeFactory(f);
  const fake = fakeFactory(f, { predict: async request => ({ ...(await base.factory().call(request)),
    ...(request.route === 'web' ? { scores: [.75, .25], logits: [Math.log(3), 0] } : {}) }) });
  const ex = executor(f, fake); await ex.load();
  await ex.execute({ window: f.window(), route: 'offline' });
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /equivalence_discrepancy/);
  const s = f.state(), pair = s.equivalence.pairs[0];
  assert.equal(pair.classes_match, true); assert.equal(pair.max_scores_difference, .25); assert.equal(pair.status, 'FAILED');
  assert.equal(Object.values(s.operations).filter(op => op.status === 'COMPLETED').length, 2);
  assert.equal(ex.campaignStatus().status, 'STOPPED');
  await assert.rejects(ex.execute({ window: f.window(), route: 'offline' }), /not_repeatable/);
});
test('explicit revocation prevents resident calls and history disclosure as authorized results', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake); await ex.load();
  await ex.execute({ window: f.window(), route: 'offline' });
  f.grant.revoked = true; f.updateGrant();
  assert.equal(ex.capabilities().authorized, false); assert.equal(ex.capabilities().forwards_reserved, null);
  assert.throws(() => ex.campaignDescriptor(), /authorization_invalid/);
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /authorization_invalid/);
  assert.equal(fake.calls.filter(c => c.op === 'predict').length, 1);
});

test('known discrepancy STOP marker survives restart and never returns cached approval', async t => {
  const f = fixture(t), base = fakeFactory(f);
  const fake = fakeFactory(f, { predict: async request => ({ ...(await base.factory().call(request)),
    ...(request.route === 'web' ? { scores: [.75, .25], logits: [Math.log(3), 0] } : {}) }) });
  const ex = executor(f, fake); await ex.load(); await ex.execute({ window: f.window(), route: 'offline' });
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /equivalence_discrepancy/);
  assert.equal(JSON.parse(fs.readFileSync(path.join(f.root, 'private/state/STOP_REQUESTED.json'))).error_code, 'fcn_equivalence_discrepancy');
  const restarted = executor(f, fake), cap = restarted.capabilities();
  assert.equal(cap.campaign_stopped, true); assert.equal(cap.forwards_reserved, 2);
  assert.equal(restarted.campaignStatus().pairs[0].status, 'FAILED');
  await assert.rejects(restarted.execute({ window: f.window(), route: 'offline' }), /not_repeatable/);
  assert.equal(fake.calls.filter(c => c.op === 'predict').length, 2);
});
test('busy malformed second request cannot stop a valid writer', async t => {
  const f = fixture(t), base = fakeFactory(f); let release;
  const fake = fakeFactory(f, { predict: request => new Promise(resolve => { release = async () => resolve(await base.factory().call(request)); }) });
  const ex = executor(f, fake), other = executor(f, fakeFactory(f)); await ex.load();
  const pending = ex.execute({ window: f.window(), route: 'offline' });
  await assert.rejects(other.execute({ window: { X: [NaN] }, route: 'web' }), /campaign_locked/);
  await release(); await pending;
  assert.equal(f.state().stopped, false); assert.equal(ex.campaignStatus().status, 'PENDING');
});
test('duplicate window ids rejected before worker or campaign creation', async t => {
  const f = fixture(t), fake = fakeFactory(f);
  f.grant.windows[1].window_id = f.grant.windows[0].window_id; f.updateGrant();
  await assert.rejects(executor(f, fake).load(), /window_scope_invalid/);
  assert.equal(fake.calls.length, 0); assert.equal(stateSnapshot(f), null);
});

test('worker output without its irreversible claim cannot complete even the last pair', async t => {
  const f = fixture(t), base = fakeFactory(f);
  const fake = fakeFactory(f, { predict: async request => {
    const result = await base.factory().call(request);
    fs.unlinkSync(path.join(f.root, 'private/state', `forward-${request.key}.claim`));
    return result;
  } });
  const ex = executor(f, fake); await ex.load();
  await assert.rejects(ex.execute({ window: f.window(), route: 'web' }), /completed_claim_missing/);
  assert.equal(f.state().stopped, true); assert.equal(ex.campaignStatus().status, 'STOPPED');
  assert.equal(ex.campaignStatus().completed_pairs, 0);
});

test('explicit load refuses corrupt or stopped history before constructing a worker', async t => {
  const f=fixture(t), fake=fakeFactory(f), ex=executor(f,fake);await ex.load();await ex.execute({window:f.window(),route:'web'});ex.close();
  ex.stopForProtocolError('fixture_stop');const before=fake.calls.length;
  await assert.rejects(executor(f,fake).load(),/not_repeatable/);assert.equal(fake.calls.length,before);
  fs.unlinkSync(path.join(f.root,'private/state/state.json'));
  await assert.rejects(executor(f,fake).load(),/state_missing_no_reset/);assert.equal(fake.calls.length,before);
});

// Data-only authority fixtures: historical identities are metadata, never real
// checkpoint bytes. No production authority or operational grant is created.
function technicalScopeFixture(t) {
  const f = approvalFixture(t), now = Date.parse('2026-10-27T12:00:00.000Z');
  const manifest = { ...f.manifest, schema: 'issue142_fcn_operational/1.0.0', kind: 'real', approved: true,
    authority_profile: 'engineering_equivalence/1.0.0', model_id: FCN_MODEL.id, model_version: FCN_MODEL.version,
    checkpoint_epoch: 14, profile: PROFILE, temporal_policy_ref: TEMPORAL_POLICY,
    hashes: { checkpoint: FCN_MODEL.hash, transform: FCN_MODEL.transform_sha256, executed_config: FCN_MODEL.executed_config_sha256 },
    recipe_sha256: 'e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241' };
  delete manifest.approvals; delete manifest.academic_resolution;
  const grant = { ...f.grant, authorization_id: 'issue142-real-c142-fcn42-epoch14-v1', model_id: FCN_MODEL.id,
    model_version: FCN_MODEL.version, revoked: false, created_at: '2026-10-27T11:00:00.000Z', expires_at: '2026-10-27T13:00:00.000Z' };
  const subjects = Object.fromEntries(Object.keys(f.approvals).map(key => [key, {
    path: f.approvals[key].subject_path, document_sha256: f.approvals[key].subject_sha256,
    object_sha256: f.approvals[key].subject_object_sha256, object_hash_algorithm: f.approvals[key].subject_object_hash_algorithm
  }]));
  const d01 = { schema: 'issue142_documentary_author_decision_record/1.0.0', decision_id: 'H142-D01-MANIFEST-POLICY',
    decision: 'ACCEPTED_FOR_ISSUE142_EXPERIMENTAL_INTEGRATION_ONLY', author: 'ARTIFICIAL TEST ONLY',
    D02: 'PENDING_ACADEMIC_SCOPE_RESOLUTION', operational_authority_created: false, verified_subjects: subjects };
  const windows = grant.windows.map(row => Object.fromEntries(BINDING.map(key => [key, row[key]])));
  const pre = { schema: 'issue142_preregistration_proposal/1.0.0', status: 'PREPARED_NOT_APPROVED', approved: false,
    profile: { ...PROFILE, dtype: 'float32' }, device: 'cpu', threads: 4, batch: 1, routes: ['offline', 'web'],
    tolerances: { atol: 0, rtol: 0 }, max_total_campaign_forwards: 8, windows: structuredClone(windows),
    model: { selected_attempt: FCN_MODEL.version, seed: 42, checkpoint_epoch: 14, refit: 'NO_REFIT_THIS_VERSION',
      recipe_sha256: manifest.recipe_sha256, artifact_hashes: Object.fromEntries(Object.keys(manifest.paths).map(key => [manifest.paths[key], manifest.hashes[key]])) } };
  const scope = { schema: 'issue142_engineering_equivalence_scope/1.0.0', approved: true, revoked: false,
    execution_authorized: false, allows_scientific_promotion: false, author: 'ARTIFICIAL TEST ONLY',
    decision: 'APPROVE_TECHNICAL_SCOPE_SEPARATION', purpose: 'BOUNDED_SOFTWARE_EQUIVALENCE_ONLY',
    decided_at: '2026-10-27T10:00:00.000000Z', campaign_id: grant.authorization_id,
    model_id: FCN_MODEL.id, model_version: FCN_MODEL.version, seed: 42, checkpoint_epoch: 14, refit: 'NO_REFIT_THIS_VERSION',
    academic_scope_status: 'PENDING_ACADEMIC_SCOPE_RESOLUTION', scientific_freeze_status: 'FREEZE_BLOCKED',
    rf_g1g2_status: 'NOT_PERFORMED/BLOCKED', incremental_rr_status: 'PENDING',
    limits: { device: 'cpu', precision: 'float32', batch: 1, threads: 4, max_forwards: 8, routes: ['offline', 'web'], tolerances: { atol: 0, rtol: 0 } },
    subjects: structuredClone(subjects), windows, d01_ref: { path: 'private/d01.json' }, preregistration_ref: { path: 'private/preregistration.json' } };
  manifest.technical_scope = { path: 'private/technical-scope.json' };
  function save() {
    scope.d01_ref.sha256 = write(f.root, scope.d01_ref.path, d01);
    scope.preregistration_ref.sha256 = write(f.root, scope.preregistration_ref.path, pre);
    manifest.technical_scope.sha256 = write(f.root, manifest.technical_scope.path, scope);
    grant.manifest_sha256 = write(f.root, f.config.manifest_path, manifest);
    f.config.manifest_sha256 = grant.manifest_sha256;
    f.config.authorization_sha256 = write(f.root, f.config.authorization_path, grant);
    write(f.root, 'private/config.json', f.config);
  }
  save();
  return { ...f, manifest, grant, scope, d01, pre, now, save,
    validate() { return validateAuthorityScope(f.root, manifest, grant, now); } };
}
test('technical scope accepts exact bounded identity without approving freeze or D02', t => {
  const f = technicalScopeFixture(t);
  assert.deepEqual(f.validate(), { authority_profile: 'engineering_equivalence/1.0.0', scientific_promotion: false,
    academic_scope_status: 'PENDING_ACADEMIC_SCOPE_RESOLUTION', scientific_freeze_status: 'FREEZE_BLOCKED' });
  assert.equal(f.scope.scientific_freeze_status, 'FREEZE_BLOCKED');
  assert.equal(f.scope.academic_scope_status, 'PENDING_ACADEMIC_SCOPE_RESOLUTION');
  assert.throws(() => validateScientificApprovals(f.root, f.manifest), /authority_profile_invalid/);
  assert.equal(stateSnapshot(f), null);
});
test('historical scientific dispatcher preserves acceptance and pending-D02 rejection', t => {
  const f = approvalFixture(t);
  assert.equal(validateAuthorityScope(f.root, f.manifest, {}).authority_profile, 'scientific_freeze/1.0.0');
  f.manifest.authority_profile = 'scientific_freeze/1.0.0';
  validateAuthorityScope(f.root, f.manifest, {});
  f.resolution.decision = 'PENDING_ACADEMIC_SCOPE_RESOLUTION';
  f.manifest.academic_resolution.sha256 = write(f.root, 'private/scope.json', f.resolution);
  assert.throws(() => validateAuthorityScope(f.root, f.manifest, {}), /academic_dependency_not_resolved/);
  delete f.manifest.academic_resolution; f.manifest.academic_dependency_applicable = false;
  assert.throws(() => validateAuthorityScope(f.root, f.manifest, {}));
});
for (const profile of [null, '', 'engineering_equivalence/2.0.0', false]) test(`unsupported authority profile cannot fall back: ${String(profile)}`, t => {
  const f = technicalScopeFixture(t); f.manifest.authority_profile = profile;
  assert.throws(() => f.validate(), /authority_profile_invalid/);
});
for (const [label, mutate] of [
  ['missing GO', f => { f.grant = {}; }],
  ['unapproved GO', f => { f.grant.approved = false; }],
  ['revoked GO', f => { f.grant.revoked = true; }],
  ['missing revocation field', f => { delete f.grant.revoked; }],
  ['wrong GO operation', f => { f.grant.operation = 'promote_model'; }],
  ['future GO', f => { f.grant.created_at = '2026-10-27T12:00:00.000001Z'; }],
  ['expired GO', f => { f.grant.expires_at = '2026-10-27T12:00:00Z'; }],
  ['overlong GO', f => { f.grant.expires_at = '2026-10-28T11:00:00.000001Z'; }],
  ['rollover GO date', f => { f.grant.created_at = '2026-02-30T11:00:00Z'; }],
  ['GO date offset', f => { f.grant.expires_at = '2026-10-27T13:00:00+00:00'; }],
  ['different campaign', f => { f.grant.authorization_id = 'new-budget'; }],
  ['different model', f => { f.grant.model_id = 'another-model'; }],
  ['ninth operation', f => { f.grant.max_forwards = 9; }],
  ['nonzero tolerance', f => { f.grant.tolerances.rtol = 1e-9; }]
]) test(`technical scope requires separate valid bounded GO: ${label}`, t => {
  const f = technicalScopeFixture(t); mutate(f); f.save();
  // Use current fixture field so replacing the entire grant is also exercised.
  assert.throws(() => validateAuthorityScope(f.root, f.manifest, f.grant, f.now));
});
for (const [label, mutate] of [
  ['scope unapproved', f => { f.scope.approved = false; }],
  ['scope revoked', f => { f.scope.revoked = true; }],
  ['scope author missing', f => { f.scope.author = ' '; }],
  ['inference permission smuggled', f => { f.scope.execution_authorized = true; }],
  ['promotion smuggled', f => { f.scope.allows_scientific_promotion = true; }],
  ['promotion assertion smuggled', f => { f.scope.promotion_approved = false; }],
  ['freeze assertion smuggled', f => { f.scope.freeze_decision = 'APPROVED'; }],
  ['academic assertion smuggled', f => { f.scope.academic_resolution = {}; }],
  ['academic boolean bypass', f => { f.scope.academic_dependency_applicable = false; }],
  ['future scope', f => { f.scope.decided_at = '2026-10-27T12:00:00.000001Z'; }],
  ['scope later than GO', f => { f.scope.decided_at = '2026-10-27T11:00:00.000001Z'; }],
  ['invalid February date', f => { f.scope.decided_at = '2026-02-30T10:00:00Z'; }],
  ['date without zone', f => { f.scope.decided_at = '2026-10-27T10:00:00'; }],
  ['seed selection changed', f => { f.scope.seed = 43; }],
  ['checkpoint changed', f => { f.scope.checkpoint_epoch = 15; }],
  ['D02 silently resolved', f => { f.scope.academic_scope_status = 'REQUIREMENT_SATISFIED'; }],
  ['freeze silently approved', f => { f.scope.scientific_freeze_status = 'APPROVED'; }],
  ['RR silently completed', f => { f.scope.incremental_rr_status = 'COMPLETED'; }],
  ['refit requested', f => { f.scope.refit = 'REFIT'; }],
  ['CUDA requested', f => { f.scope.limits.device = 'cuda'; }],
  ['extra forward', f => { f.scope.limits.max_forwards = 9; }],
  ['threads changed', f => { f.scope.limits.threads = 8; }],
  ['tolerance changed', f => { f.scope.limits.tolerances.atol = 1e-6; }],
  ['missing route', f => { f.scope.limits.routes = ['web']; }],
  ['D01 not identified', f => { f.d01.decision_id = 'another'; }],
  ['D01 grants execution', f => { f.d01.operational_authority_created = true; }],
  ['D01 resolves D02', f => { f.d01.D02 = 'NOT_APPLICABLE'; }],
  ['subject unrelated', f => { f.scope.subjects.academic_manifest.path = 'private/another.md'; }],
  ['subject object hash mismatch', f => { f.scope.subjects.academic_manifest.object_sha256 = 'a'.repeat(64); }],
  ['D01 pin mismatch', f => { f.d01.verified_subjects.temporal_policy.object_sha256 = 'a'.repeat(64); }],
  ['additional window field', f => { f.scope.windows[0].additional = true; }],
  ['window order changed', f => { f.scope.windows.reverse(); }],
  ['window tensor changed', f => { f.scope.windows[0].tensor_sha256 = 'a'.repeat(64); }],
  ['proposal marked approved', f => { f.pre.approved = true; }],
  ['proposal route changed', f => { f.pre.routes = ['web']; }],
  ['proposal shape changed', f => { f.pre.profile.shape = [1, 7200, 1]; }],
  ['proposal checkpoint changed', f => { f.pre.model.checkpoint_epoch = 15; }],
  ['proposal weights changed', f => { f.pre.model.artifact_hashes[f.manifest.paths.checkpoint] = 'a'.repeat(64); }],
  ['proposal window changed', f => { f.pre.windows[0].start_tick = 1; }]
]) test(`technical authority rejects ${label}`, t => {
  const f = technicalScopeFixture(t); mutate(f); f.save();
  assert.throws(() => f.validate()); assert.equal(stateSnapshot(f), null);
});
for (const key of ['approvals', 'academic_resolution', 'academic_dependency_applicable', 'freeze_decision']) test(`technical authority rejects mixed historical field ${key}`, t => {
  const f = technicalScopeFixture(t); f.manifest[key] = key === 'academic_dependency_applicable' ? false : {}; f.save();
  assert.throws(() => f.validate(), /technical_scope_invalid/);
});
test('technical authority pins private receipt bytes, permissions and non-symlink path', t => {
  const f = technicalScopeFixture(t), file = path.join(f.root, f.manifest.technical_scope.path);
  fs.appendFileSync(file, '\n'); assert.throws(() => f.validate(), /artifact_hash_mismatch/);
  f.save(); fs.chmodSync(file, 0o644); assert.throws(() => f.validate(), /private_file_required/);
  fs.chmodSync(file, 0o600); fs.renameSync(file, `${file}.saved`); fs.symlinkSync(`${file}.saved`, file);
  assert.throws(() => f.validate(), /symlink/);
});
for (const [label, getRef] of [['scope', f => f.manifest.technical_scope], ['D01', f => f.scope.d01_ref], ['preregistration', f => f.scope.preregistration_ref]]) {
  test(`technical ${label} rejects duplicate JSON keys including escaped spelling`, t => {
    const f = technicalScopeFixture(t), ref = getRef(f), filename = path.join(f.root, ref.path);
    const raw = fs.readFileSync(filename, 'utf8').replace('{', '{"dup":1,"d\\u0075p":2,');
    ref.sha256 = write(f.root, ref.path, Buffer.from(raw));
    if (label !== 'scope') f.manifest.technical_scope.sha256 = write(f.root, f.manifest.technical_scope.path, f.scope);
    assert.throws(() => f.validate(), /duplicate_json_key/);
  });
}
test('technical real path validates new authority before touching absent checkpoint', t => {
  const f = technicalScopeFixture(t);
  // Only manufacture runtime source bytes. No checkpoint file is created at its
  // historical path, so an invalid decision must fail before reaching weights.
  const runtime = ['ml/src/rhythm/fcn_model.py', 'ml/src/rhythm/web_fcn_worker.py', 'backend/src/research/fcnExecutor.js',
    'backend/src/research/artifactRegistry.js', 'backend/src/research/equivalenceCoordinator.js', 'backend/src/research/researchService.js',
    'ml/src/rhythm/web_fcn_inputs.py', 'ml/src/rhythm/web_replay_bridge.py'];
  f.manifest.runtime_sources = Object.fromEntries(runtime.map(name => [name, write(f.root, name, Buffer.from('ARTIFICIAL SOURCE ONLY'))]));
  f.config.state_dir = `ml/reports/rhythm_v1/issue142_private/fcn-operations-${sha256(f.grant.authorization_id)}`;
  f.scope.execution_authorized = true; f.save();
  assert.throws(() => readAuthority(f.root, 'private/config.json', false, f.now), /technical_scope_invalid/);
  f.scope.execution_authorized = false; f.save();
  assert.throws(() => readAuthority(f.root, 'private/config.json', false, f.now), /ENOENT/);
  // A valid final microsecond must reach the same absent-weight boundary,
  // rather than being falsely expired by the historical millisecond parser.
  f.grant.expires_at = '2026-10-27T12:00:00.000001Z'; f.save();
  assert.throws(() => readAuthority(f.root, 'private/config.json', false, f.now), /ENOENT/);
  assert.equal(fs.existsSync(path.join(f.root, f.config.state_dir)), false);
});

test('technical subjects reject undocumented extra identity fields', t => {
  const f = technicalScopeFixture(t); f.scope.subjects.academic_manifest.extra = true; f.save();
  assert.throws(() => f.validate(), /technical_scope_subject_mismatch/);
});
for (const [label, mutate] of [
  ['unknown record', row => { row.record_id = '101'; }],
  ['wrong split', row => { row.split = 'test'; }],
  ['string support', row => { row.start_tick = '0'; }],
  ['different support', row => { row.end_tick = 3601; }],
  ['invalid X digest', row => { row.x_sha256 = 1; }],
  ['empty source', row => { row.source_ref = ''; }]
]) test(`jointly changing grant/scope/preregistration cannot widen fixed population: ${label}`, t => {
  const f = technicalScopeFixture(t);
  for (const row of [f.grant.windows[0], f.scope.windows[0], f.pre.windows[0]]) mutate(row);
  f.save(); assert.throws(() => f.validate(), /window_scope_invalid/);
});
test('technical approval ordering retains the last microsecond', t => {
  const f = technicalScopeFixture(t);
  f.grant.created_at = '2026-10-27T11:00:00.999998Z'; f.scope.decided_at = '2026-10-27T11:00:00.999999Z'; f.save();
  assert.throws(() => f.validate(), /technical_scope_invalid/);
  f.scope.decided_at = '2026-10-27T11:00:00.999998Z'; f.save(); f.validate();
});
test('technical window hashes require strings without JavaScript coercion', t => {
  const f = technicalScopeFixture(t);
  for (const row of [f.grant.windows[0], f.scope.windows[0], f.pre.windows[0]]) row.x_sha256 = [row.x_sha256];
  f.save(); assert.throws(() => f.validate(), /window_scope_invalid/);
});
for (const target of ['config', 'manifest', 'grant']) test(`technical enclosing ${target} rejects duplicate keys before weights or state`, t => {
  const f = technicalScopeFixture(t), duplicated = value => Buffer.from(JSON.stringify(value).replace('{', '{"dup":1,"d\\u0075p":2,'));
  f.config.manifest_sha256 = write(f.root, f.config.manifest_path, target === 'manifest' ? duplicated(f.manifest) : f.manifest);
  f.grant.manifest_sha256 = f.config.manifest_sha256;
  f.config.authorization_sha256 = write(f.root, f.config.authorization_path, target === 'grant' ? duplicated(f.grant) : f.grant);
  write(f.root, 'private/config.json', target === 'config' ? duplicated(f.config) : f.config);
  assert.throws(() => readAuthority(f.root, 'private/config.json', false, f.now), /duplicate_json_key/);
  assert.equal(fs.existsSync(path.join(f.root, f.config.state_dir)), false);
});
test('observed and persisted fixture metadata cannot assert scientific promotion', async t => {
  const f = fixture(t), fake = fakeFactory(f), ex = executor(f, fake);
  for (const snapshot of [ex.capabilities(), ex.campaignDescriptor(), ex.campaignStatus()]) {
    assert.equal(snapshot.authority_profile, 'fixture_only/1.0.0');
    assert.equal(snapshot.scientific_promotion, false);
  }
  await ex.load(); await ex.execute({ window: f.window(), route: 'offline' });
  assert.equal(f.state().equivalence.authority_profile, 'fixture_only/1.0.0');
  assert.equal(f.state().equivalence.scientific_promotion, false);
});
