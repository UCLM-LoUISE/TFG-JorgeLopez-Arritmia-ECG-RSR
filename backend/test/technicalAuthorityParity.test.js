// Data-only authority fixtures shared with Python. No dataset, checkpoint,
// torch import, model construction, forward or real operational state.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { sha256, canonical, FCN_MODEL, TEMPORAL_POLICY } = require('../src/research/artifactRegistry');
const { validateAuthorityScope, validateScientificApprovals, PROFILE, BINDING } = require('../src/research/fcnExecutor');

const REPO = path.resolve(__dirname, '../..');
const NOW = '2026-10-27T12:00:00Z';
const CAMPAIGN = 'issue142-real-c142-fcn42-epoch14-v1';
const RECIPE = 'e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241';

function write(root, relative, value) {
  const file = path.join(root, relative);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const data = typeof value === 'string' ? value : JSON.stringify(value, null, 2);
  fs.writeFileSync(file, data, { mode: 0o600 });
  fs.chmodSync(file, 0o600);
  return sha256(data);
}

function fixture(root) {
  fs.mkdirSync(root, { recursive: true });
  const base = 'ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/';
  const manifest = {
    schema: 'issue142_fcn_operational/1.0.0', kind: 'real', approved: true,
    authority_profile: 'engineering_equivalence/1.0.0',
    model_id: FCN_MODEL.id, model_version: FCN_MODEL.version, checkpoint_epoch: 14,
    profile: PROFILE, temporal_policy_ref: TEMPORAL_POLICY, recipe_sha256: RECIPE,
    paths: { checkpoint: `${base}checkpoint.pt`, transform: `${base}transform.json`, executed_config: `${base}executed_config.json` },
    hashes: { checkpoint: FCN_MODEL.hash, transform: FCN_MODEL.transform_sha256, executed_config: FCN_MODEL.executed_config_sha256 },
    approved_subjects: {},
  };
  const subjects = {
    academic_manifest: {
      issue: 139, proposed_schema_label: 'rhythm_freeze_draft/1.0.0', scenario: 'A', approved: false, freeze_state: 'FREEZE_BLOCKED',
      limited_author_decisions: { selected_attempt: FCN_MODEL.version, selected_seed: 42, selected_checkpoint_epoch: 14, refit: 'NO_REFIT_THIS_VERSION' },
      artifact: { selected_checkpoint: { path: manifest.paths.checkpoint, sha256: FCN_MODEL.hash } },
      preparation: { normalizer: { path: manifest.paths.transform, sha256: FCN_MODEL.transform_sha256 } },
      recipe: { source_config: { sha256: RECIPE }, executed_config: { path: manifest.paths.executed_config, sha256: FCN_MODEL.executed_config_sha256 }, seed: 42, checkpoint_epoch: 14 },
    },
    temporal_policy: { temporal_policy_id: 'rhythm_nonoverlap_10s', revision: '1.0.0', duration_seconds: 10, stride_seconds: 10, first_decision_offset_seconds: 10 },
  };
  const subjectPaths = { academic_manifest: 'docs/ml/issue_139_finalistas_estabilidad_freeze.md', temporal_policy: 'docs/architecture/temporal_policy_10s_nonoverlap_v1.md' };
  const d01 = {
    schema: 'issue142_documentary_author_decision_record/1.0.0', decision_id: 'H142-D01-MANIFEST-POLICY',
    decision: 'ACCEPTED_FOR_ISSUE142_EXPERIMENTAL_INTEGRATION_ONLY', author: 'ARTIFICIAL TEST ONLY',
    D02: 'PENDING_ACADEMIC_SCOPE_RESOLUTION', operational_authority_created: false, verified_subjects: {},
  };
  for (const [key, obj] of Object.entries(subjects)) {
    const block = JSON.stringify(obj, null, 2);
    const documentHash = write(root, subjectPaths[key], `ARTIFICIAL DOCUMENT ONLY\n\n\x60\x60\x60json\n${block}\n\x60\x60\x60\n`);
    manifest.approved_subjects[key] = documentHash;
    d01.verified_subjects[key] = { path: subjectPaths[key], document_sha256: documentHash,
      object_sha256: key === 'academic_manifest' ? sha256(block) : sha256(canonical(obj)),
      object_hash_algorithm: key === 'academic_manifest' ? 'sha256_utf8_json_block' : 'sha256_canonical_issue120', content_identical: true };
  }
  const windows = ['100', '203'].flatMap(rid => [0, 3600].map(start => ({
    window_id: `ARTIFICIAL/${rid}/${start}`, record_id: rid, split: rid === '100' ? 'train' : 'validation',
    source_ref: `ARTIFICIAL/${rid}`, clock_id: `ARTIFICIAL/${rid}/clock`, signal_epoch_id: `ARTIFICIAL/${rid}/epoch`,
    start_tick: start, end_tick: start + 3600, x_sha256: sha256(`ARTIFICIAL X ${rid}/${start}`), tensor_sha256: sha256(`ARTIFICIAL TENSOR ${rid}/${start}`),
  })));
  const grant = {
    schema: 'issue142_bounded_inference/1.0.0', approved: true, revoked: false, operation: 'bounded_fcn_equivalence',
    author: 'ARTIFICIAL TEST ONLY', authorization_id: CAMPAIGN, model_id: FCN_MODEL.id, model_version: FCN_MODEL.version,
    max_forwards: 8, routes: ['offline', 'web'], tolerances: { atol: 0, rtol: 0 }, windows,
    created_at: '2026-10-27T11:00:00Z', expires_at: '2026-10-27T13:00:00Z',
  };
  const proposal = {
    schema: 'issue142_preregistration_proposal/1.0.0', status: 'PREPARED_NOT_APPROVED', approved: false,
    profile: { ...PROFILE, dtype: 'float32' }, device: 'cpu', threads: 4, batch: 1,
    routes: ['offline', 'web'], tolerances: { atol: 0, rtol: 0 }, max_total_campaign_forwards: 8,
    windows: structuredClone(windows), model: { selected_attempt: FCN_MODEL.version, seed: 42, checkpoint_epoch: 14,
      refit: 'NO_REFIT_THIS_VERSION', recipe_sha256: RECIPE,
      artifact_hashes: Object.fromEntries(Object.keys(manifest.paths).map(key => [manifest.paths[key], manifest.hashes[key]])) },
  };
  const scope = {
    schema: 'issue142_engineering_equivalence_scope/1.0.0', approved: true, revoked: false,
    execution_authorized: false, allows_scientific_promotion: false, decision: 'APPROVE_TECHNICAL_SCOPE_SEPARATION',
    purpose: 'BOUNDED_SOFTWARE_EQUIVALENCE_ONLY', author: 'ARTIFICIAL TEST ONLY', decided_at: '2026-10-27T10:00:00Z',
    campaign_id: CAMPAIGN, model_id: FCN_MODEL.id, model_version: FCN_MODEL.version, seed: 42, checkpoint_epoch: 14, refit: 'NO_REFIT_THIS_VERSION',
    academic_scope_status: 'PENDING_ACADEMIC_SCOPE_RESOLUTION', scientific_freeze_status: 'FREEZE_BLOCKED',
    rf_g1g2_status: 'NOT_PERFORMED/BLOCKED', incremental_rr_status: 'PENDING',
    limits: { device: 'cpu', precision: 'float32', batch: 1, threads: 4, max_forwards: 8, routes: ['offline', 'web'], tolerances: { atol: 0, rtol: 0 } },
    d01_ref: { path: 'private/d01.json' }, preregistration_ref: { path: 'private/proposal.json' },
    subjects: Object.fromEntries(Object.entries(d01.verified_subjects).map(([key, value]) => [key,
      Object.fromEntries(['path', 'document_sha256', 'object_sha256', 'object_hash_algorithm'].map(field => [field, value[field]]))])),
    windows: structuredClone(windows),
  };
  manifest.technical_scope = { path: 'private/technical-scope.json' };
  const f = { root, manifest, grant, scope, proposal, d01, subjects };
  f.save = () => {
    scope.d01_ref.sha256 = write(root, scope.d01_ref.path, d01);
    scope.preregistration_ref.sha256 = write(root, scope.preregistration_ref.path, proposal);
    manifest.technical_scope.sha256 = write(root, manifest.technical_scope.path, scope);
  };
  f.save();
  return f;
}

const CASES = [
  ['valid technical scope', true, () => {}],
  ['scope is not an inference GO', false, f => { f.grant.approved = false; }],
  ['missing operational grant', false, f => { f.grant = {}; }],
  ['unknown profile', false, f => { f.manifest.authority_profile = 'other/1.0.0'; }],
  ['null profile', false, f => { f.manifest.authority_profile = null; }],
  ['mixed historical approvals', false, f => { f.manifest.approvals = {}; }],
  ['mixed academic resolution', false, f => { f.manifest.academic_resolution = {}; }],
  ['scope promotes scientific model', false, f => { f.scope.allows_scientific_promotion = true; }],
  ['scope authorizes execution', false, f => { f.scope.execution_authorized = true; }],
  ['scope declares freeze approved', false, f => { f.scope.scientific_freeze_status = 'APPROVED'; }],
  ['scope contains freeze decision', false, f => { f.scope.freeze_decision = 'APPROVED'; }],
  ['scope replaces academic decision', false, f => { f.scope.academic_scope_status = 'NOT_APPLICABLE'; }],
  ['scope boolean bypass', false, f => { f.scope.academic_dependency_applicable = false; }],
  ['scope revoked', false, f => { f.scope.revoked = true; }],
  ['scope missing author', false, f => { f.scope.author = ''; }],
  ['scope future decision', false, f => { f.scope.decided_at = '2026-10-28T10:00:00Z'; }],
  ['scope after grant', false, f => { f.scope.decided_at = '2026-10-27T11:30:00Z'; }],
  ['calendar rollover decision', false, f => { f.scope.decided_at = '2026-02-30T10:00:00Z'; }],
  ['year zero decision', false, f => { f.scope.decided_at = '0000-10-27T10:00:00Z'; }],
  ['decision after grant by one microsecond', false, f => { f.scope.decided_at = '2026-10-27T11:00:00.000001Z'; f.grant.created_at = '2026-10-27T11:00:00.000000Z'; }],
  ['ordered microsecond precision', true, f => { f.scope.decided_at = '2026-10-27T10:00:00.123456Z'; f.grant.created_at = '2026-10-27T11:00:00.123456Z'; }],
  ['naive decision time', false, f => { f.scope.decided_at = '2026-10-27T10:00:00'; }],
  ['expired grant', false, f => { f.grant.expires_at = NOW; }],
  ['future grant', false, f => { f.grant.created_at = '2026-10-27T12:00:01Z'; }],
  ['grant one microsecond in future', false, f => { f.grant.created_at = '2026-10-27T12:00:00.000001Z'; }],
  ['overlong grant', false, f => { f.grant.expires_at = '2026-10-29T12:00:00Z'; }],
  ['calendar rollover grant', false, f => { f.grant.created_at = '2026-02-30T11:00:00Z'; }],
  ['grant revoked', false, f => { f.grant.revoked = true; }],
  ['grant revocation unspecified', false, f => { delete f.grant.revoked; }],
  ['grant author missing', false, f => { f.grant.author = ''; }],
  ['different campaign', false, f => { f.grant.authorization_id += '-new'; }],
  ['different model', false, f => { f.scope.model_id = 'another-model'; }],
  ['different seed', false, f => { f.scope.seed = 43; }],
  ['boolean epoch', false, f => { f.scope.checkpoint_epoch = true; }],
  ['boolean batch', false, f => { f.scope.limits.batch = true; }],
  ['boolean tolerance', false, f => { f.scope.limits.tolerances.atol = false; }],
  ['nonzero tolerance', false, f => { f.scope.limits.tolerances.atol = 1e-9; }],
  ['nine forwards', false, f => { f.grant.max_forwards = 9; }],
  ['different routes', false, f => { f.grant.routes = ['web']; }],
  ['ADC profile', false, f => { f.proposal.profile.channel = 'A0'; }],
  ['boolean proposal rate', false, f => { f.proposal.profile.fs_hz = true; }],
  ['proposal upgraded to approval', false, f => { f.proposal.approved = true; }],
  ['proposal changes recipe', false, f => { f.proposal.model.recipe_sha256 = '0'.repeat(64); }],
  ['proposal changes window hash', false, f => { f.proposal.windows[0].x_sha256 = '0'.repeat(64); }],
  ['scope changes window hash', false, f => { f.scope.windows[0].x_sha256 = '0'.repeat(64); }],
  ['all bindings shift support', false, f => { for (const rows of [f.scope.windows, f.grant.windows, f.proposal.windows]) { rows[0].start_tick = 1; rows[0].end_tick = 3601; } }],
  ['all bindings change record', false, f => { for (const rows of [f.scope.windows, f.grant.windows, f.proposal.windows]) rows[0].record_id = '999'; }],
  ['all bindings duplicate population', false, f => { for (const rows of [f.scope.windows, f.grant.windows, f.proposal.windows]) rows[1] = structuredClone(rows[0]); }],
  ['all bindings use boolean tick', false, f => { for (const rows of [f.scope.windows, f.grant.windows, f.proposal.windows]) rows[0].start_tick = false; }],
  ['all bindings use coerced hash array', false, f => { for (const rows of [f.scope.windows, f.grant.windows, f.proposal.windows]) rows[0].x_sha256 = [rows[0].x_sha256]; }],
  ['scope adds window field', false, f => { f.scope.windows[0].extra = true; }],
  ['D01 changes scope', false, f => { f.d01.decision = 'ACCEPT_GLOBAL_FREEZE'; }],
  ['D01 resolves academic requirement', false, f => { f.d01.D02 = 'REQUIREMENT_SATISFIED'; }],
  ['subject hash differs', false, f => { f.scope.subjects.academic_manifest.object_sha256 = '0'.repeat(64); }],
  ['subject has extra scope field', false, f => { f.scope.subjects.academic_manifest.extra = true; }],
  ['scope hash corrupt', false, f => { f.afterSave = () => { f.manifest.technical_scope.sha256 = '0'.repeat(64); }; }],
  ['scope permissions public', false, f => { f.afterSave = () => fs.chmodSync(path.join(f.root, f.manifest.technical_scope.path), 0o644); }],
  ['scope duplicate escaped key', false, f => { f.afterSave = () => {
    const data = JSON.stringify(f.scope).replace('"approved":true', '"approved":false,"\\u0061pproved":true');
    f.manifest.technical_scope.sha256 = write(f.root, f.manifest.technical_scope.path, data);
  }; }],
  ['D01 duplicate key', false, f => { f.afterSave = () => {
    const data = JSON.stringify(f.d01).replace('"operational_authority_created":false', '"operational_authority_created":true,"operational_authority_created":false');
    f.scope.d01_ref.sha256 = write(f.root, f.scope.d01_ref.path, data);
    f.manifest.technical_scope.sha256 = write(f.root, f.manifest.technical_scope.path, f.scope);
  }; }],
  ['preregistration duplicate key', false, f => { f.afterSave = () => {
    const data = JSON.stringify(f.proposal).replace('"approved":false', '"approved":true,"approved":false');
    f.scope.preregistration_ref.sha256 = write(f.root, f.scope.preregistration_ref.path, data);
    f.manifest.technical_scope.sha256 = write(f.root, f.manifest.technical_scope.path, f.scope);
  }; }],
];

test('Node/Python agree on the same data-only technical authority corpus', async t => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'issue142-authority-parity-'));
  t.after(() => fs.rmSync(temp, { recursive: true, force: true }));
  const rows = CASES.map(([name, expected, mutate], index) => {
    const f = fixture(path.join(temp, String(index))); mutate(f); f.save(); f.afterSave?.();
    let accepted;
    try { validateAuthorityScope(f.root, f.manifest, f.grant, Date.parse(NOW)); accepted = true; } catch { accepted = false; }
    return { name, expected, accepted, root: f.root, manifest: f.manifest, grant: f.grant };
  });
  const program = `import json,sys\nfrom pathlib import Path\nfrom datetime import datetime,timezone\nsys.path.insert(0,sys.argv[1])\nfrom rhythm.web_fcn_worker import validate_authority_scope\nassert 'torch' not in sys.modules\nrows=json.load(sys.stdin)\nout=[]\nfor row in rows:\n try:\n  validate_authority_scope(Path(row['root']),row['manifest'],row['grant'],now=datetime.fromisoformat(sys.argv[2].replace('Z','+00:00')))\n  out.append(True)\n except Exception:\n  out.append(False)\nassert 'torch' not in sys.modules\nprint(json.dumps(out))\n`;
  const child = spawnSync(path.join(REPO, '.venv-ritmos/bin/python'), ['-B', '-c', program, path.join(REPO, 'ml/src'), NOW], {
    input: JSON.stringify(rows), encoding: 'utf8', timeout: 30000,
    env: { ...process.env, CUDA_VISIBLE_DEVICES: '', PYTHONDONTWRITEBYTECODE: '1' },
  });
  assert.equal(child.status, 0, child.stderr || child.error?.message);
  const python = JSON.parse(child.stdout);
  assert.equal(python.length, rows.length);
  for (const [index, row] of rows.entries()) await t.test(row.name, () => {
    assert.equal(row.accepted, row.expected, 'Node acceptance differs from expected decision');
    assert.equal(python[index], row.expected, 'Python acceptance differs from expected decision');
  });
  const f = fixture(path.join(temp, 'no-promotion'));
  assert.throws(() => validateScientificApprovals(f.root, f.manifest), /authority_profile/);
  assert.equal(BINDING.length, 10);
  assert.equal(fs.existsSync(path.join(temp, 'checkpoint.pt')), false);
});
