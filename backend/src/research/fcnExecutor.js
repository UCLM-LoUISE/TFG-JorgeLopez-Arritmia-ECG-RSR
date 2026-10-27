// #142 private resident FCN boundary. No process/model/forward at construction.
// The browser supplies no path or authority; local operator configuration does.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawn } = require('node:child_process');
const { canonical, sha256, FCN_MODEL, TEMPORAL_POLICY } = require('./artifactRegistry');
const REAL_RECIPE_HASH = 'e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241';
const RUNTIME_FILES = ['ml/src/rhythm/fcn_model.py', 'ml/src/rhythm/web_fcn_worker.py',
  'backend/src/research/fcnExecutor.js', 'backend/src/research/artifactRegistry.js',
  'backend/src/research/equivalenceCoordinator.js', 'backend/src/research/researchService.js',
  'ml/src/rhythm/web_fcn_inputs.py', 'ml/src/rhythm/web_replay_bridge.py'];
const PROFILE = { channel: 'MLII', unit: 'mV', fs_hz: 360, shape: [1, 3600, 1], class_order: ['N', 'AFIB'] };
const BINDING = ['window_id', 'record_id', 'split', 'source_ref', 'clock_id', 'signal_epoch_id', 'start_tick', 'end_tick', 'x_sha256', 'tensor_sha256'];
const HASH = /^[a-f0-9]{64}$/;
// Cross-language FP32/JS softmax consistency only; C equivalence remains
// exact score equality (atol=0, rtol=0), never this sanity-check tolerance.
const softmaxAfib = logits => { const peak = Math.max(...logits); const n = Math.exp(logits[0] - peak), a = Math.exp(logits[1] - peak); return a / (n + a); };
const fail = (code, statusCode = 403) => Object.assign(new Error(code), { code, statusCode });
function safePath(root, value, exists = true) {
  if (typeof value !== 'string' || !value || value.includes('\0')) throw fail('invalid_private_path');
  const base = fs.realpathSync(root), target = path.resolve(base, value);
  if (target === base || !target.startsWith(`${base}${path.sep}`)) throw fail('path_outside_allowed_root');
  let cursor = base;
  for (const part of path.relative(base, target).split(path.sep)) {
    cursor = path.join(cursor, part);
    if (fs.existsSync(cursor) && fs.lstatSync(cursor).isSymbolicLink()) throw fail('symlink_not_allowed');
  }
  if (exists && (!fs.statSync(target).isFile() || fs.realpathSync(target) !== target)) throw fail('invalid_private_file');
  return target;
}
function bytes(root, name, digest, privateFile = false, max = 16 * 1024 * 1024) {
  const target = safePath(root, name), stat = fs.statSync(target);
  if (stat.size > max || (privateFile && (stat.mode & 0o077))) throw fail('private_file_required');
  const data = fs.readFileSync(target);
  if (!HASH.test(digest || '') || sha256(data) !== digest) throw fail('artifact_hash_mismatch');
  return data;
}
const SCIENTIFIC_AUTHORITY = 'scientific_freeze/1.0.0';
const TECHNICAL_AUTHORITY = 'engineering_equivalence/1.0.0';
const CAMPAIGN_ID = 'issue142-real-c142-fcn42-epoch14-v1';
const SUBJECT_PATHS = { academic_manifest: 'docs/ml/issue_139_finalistas_estabilidad_freeze.md',
  temporal_policy: 'docs/architecture/temporal_policy_10s_nonoverlap_v1.md' };
const TECHNICAL_LIMITS = { device: 'cpu', precision: 'float32', batch: 1, threads: 4, max_forwards: 8,
  routes: ['offline', 'web'], tolerances: { atol: 0, rtol: 0 } };
const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
const nonempty = value => typeof value === 'string' && value.trim().length > 0;
function authorityProfile(manifest) {
  const profile = has(manifest, 'authority_profile') ? manifest.authority_profile : SCIENTIFIC_AUTHORITY;
  if (![SCIENTIFIC_AUTHORITY, TECHNICAL_AUTHORITY].includes(profile)) throw fail('authority_profile_invalid');
  return profile;
}
function strictJson(data) {
  const text = Buffer.isBuffer(data) ? new TextDecoder('utf-8', { fatal: true }).decode(data) : data.toString(), value = JSON.parse(text);
  // JSON.parse accepts duplicate keys. Reject them in new authority receipts,
  // including escaped spellings of the same key, before trusting any decision.
  const tokens = text.match(/"(?:\\.|[^"\\])*"|[{}\[\],:]|true|false|null|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g) || [];
  const stack = [];
  for (let i = 0; i < tokens.length; i++) {
    const token = tokens[i];
    if (token === '{') stack.push(new Set());
    else if (token === '[') stack.push(null);
    else if (token === '}' || token === ']') stack.pop();
    else if (token.startsWith('"') && tokens[i + 1] === ':') {
      const key = JSON.parse(token), keys = stack[stack.length - 1];
      if (keys.has(key)) throw fail('duplicate_json_key');
      keys.add(key);
    }
  }
  return value;
}
function scientificSubject(root, key, documentHash, manifest, strict = false) {
  const documentBytes = bytes(root, SUBJECT_PATHS[key], documentHash, false, 4 * 1024 * 1024);
  const document = strict ? new TextDecoder('utf-8', { fatal: true }).decode(documentBytes) : documentBytes.toString('utf8');
  const candidates = [...document.matchAll(/```json\s*\n([\s\S]*?)\n```/g)].map(match => ({ block: match[1], value: strict ? strictJson(match[1]) : JSON.parse(match[1]) }))
    .filter(({ value }) => key === 'academic_manifest'
      ? value.issue === 139 && value.proposed_schema_label === 'rhythm_freeze_draft/1.0.0'
      : value.temporal_policy_id === 'rhythm_nonoverlap_10s');
  if (candidates.length !== 1) throw fail('scientific_subject_not_identified');
  const { block, value: subject } = candidates[0];
  if (key === 'temporal_policy') {
    const hash = TEMPORAL_POLICY.split('sha256:')[1];
    if (sha256(canonical(subject)) !== hash) throw fail('temporal_subject_mismatch');
    return { hash, algorithm: 'sha256_canonical_issue120' };
  }
  const selected = subject.limited_author_decisions, recipe = subject.recipe;
  if (subject.scenario !== 'A' || selected?.selected_attempt !== FCN_MODEL.version || selected?.selected_seed !== 42
      || selected?.selected_checkpoint_epoch !== 14 || selected?.refit !== 'NO_REFIT_THIS_VERSION'
      || subject.artifact?.selected_checkpoint?.path !== manifest.paths?.checkpoint || subject.artifact?.selected_checkpoint?.sha256 !== FCN_MODEL.hash
      || subject.preparation?.normalizer?.path !== manifest.paths?.transform || subject.preparation?.normalizer?.sha256 !== FCN_MODEL.transform_sha256
      || recipe?.executed_config?.path !== manifest.paths?.executed_config || recipe?.executed_config?.sha256 !== FCN_MODEL.executed_config_sha256
      || recipe?.source_config?.sha256 !== REAL_RECIPE_HASH || recipe?.seed !== 42 || recipe?.checkpoint_epoch !== 14) throw fail('academic_operational_mapping_mismatch');
  return { hash: sha256(block), algorithm: 'sha256_utf8_json_block' };
}
function validateScientificApprovals(root, manifest) {
  // The technical receipt cannot be repurposed as scientific promotion.
  if (authorityProfile(manifest) !== SCIENTIFIC_AUTHORITY) throw fail('authority_profile_invalid');
  let academicHash;
  for (const [key, expectedPath] of Object.entries(SUBJECT_PATHS)) {
    const ref = manifest.approvals?.[key];
    const approval = JSON.parse(bytes(root, ref?.path, ref?.sha256, true));
    if (approval.schema !== 'issue142_scientific_acceptance/1.0.0' || approval.approved !== true || !approval.author || !approval.approved_at
        || approval.subject_path !== expectedPath || approval.subject_sha256 !== manifest.approved_subjects?.[key]
        || approval.decision !== (key === 'academic_manifest' ? 'ACCEPT_COMPLETE_MANIFEST' : 'ACCEPT_TEMPORAL_POLICY')) throw fail('scientific_approval_missing');
    const subject = scientificSubject(root, key, approval.subject_sha256, manifest);
    if (key === 'temporal_policy') {
      if (approval.subject_object_sha256 !== subject.hash || approval.subject_object_hash_algorithm !== subject.algorithm) throw fail('temporal_subject_mismatch');
    } else {
      academicHash = subject.hash;
      if (approval.subject_object_sha256 !== academicHash || approval.subject_object_hash_algorithm !== subject.algorithm
          || approval.freeze_decision !== 'APPROVED') throw fail('academic_subject_mismatch');
    }
  }
  const ref = manifest.academic_resolution;
  const resolution = JSON.parse(bytes(root, ref?.path, ref?.sha256, true));
  if (resolution.schema !== 'issue142_academic_applicability/1.0.0' || !resolution.author || !resolution.decided_at || !resolution.rationale
      || resolution.academic_object_sha256 !== academicHash || !['NOT_APPLICABLE', 'REQUIREMENT_SATISFIED'].includes(resolution.decision)
      || !Array.isArray(resolution.evidence) || !resolution.evidence.length) throw fail('academic_dependency_not_resolved');
  for (const evidence of resolution.evidence) bytes(root, evidence.path, evidence.sha256, false, 4 * 1024 * 1024);
}
function utcTimestamp(value) {
  if (typeof value !== 'string') return null;
  const parts = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?Z$/.exec(value);
  if (!parts) return null;
  const [year, month, day, hour, minute, second] = parts.slice(1, 7).map(Number);
  const date = new Date(0);
  date.setUTCFullYear(year, month - 1, day); date.setUTCHours(hour, minute, second, 0);
  if (year < 1 || date.getUTCFullYear() !== year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day
      || date.getUTCHours() !== hour || date.getUTCMinutes() !== minute || date.getUTCSeconds() !== second) return null;
  // Use exact microseconds so approval ordering cannot disappear by rounding.
  return BigInt(date.getTime()) * 1000n + BigInt((parts[7] || '').padEnd(6, '0'));
}
function projectBindings(windows) {
  if (!Array.isArray(windows) || windows.length !== 4 || windows.some(row => !row || typeof row !== 'object' || Array.isArray(row)
      || BINDING.some(key => !has(row, key)))) throw fail('technical_scope_preregistration_mismatch');
  return windows.map(row => Object.fromEntries(BINDING.map(key => [key, row[key]])));
}
function validateTechnicalScope(root, manifest, grant, now) {
  if (['approvals', 'academic_resolution', 'academic_dependency_applicable', 'freeze_decision'].some(key => has(manifest, key))) throw fail('technical_scope_invalid');
  const ref = manifest.technical_scope;
  const scope = strictJson(bytes(root, ref?.path, ref?.sha256, true));
  const decided = utcTimestamp(scope.decided_at), created = utcTimestamp(grant?.created_at), expiry = utcTimestamp(grant?.expires_at);
  const nowUs = typeof now === 'number' && Number.isFinite(now) ? BigInt(Math.floor(now * 1000)) : null;
  if (grant?.schema !== 'issue142_bounded_inference/1.0.0' || grant.approved !== true || grant.revoked !== false
      || grant.operation !== 'bounded_fcn_equivalence' || !nonempty(grant.author) || grant.authorization_id !== CAMPAIGN_ID
      || grant.model_id !== FCN_MODEL.id || grant.model_version !== FCN_MODEL.version || grant.max_forwards !== 8
      || canonical(grant.routes) !== canonical(TECHNICAL_LIMITS.routes) || canonical(grant.tolerances) !== canonical(TECHNICAL_LIMITS.tolerances)
      || created === null || expiry === null || nowUs === null || created > nowUs || expiry <= nowUs
      || expiry - created > 86400000000n) throw fail('inference_authorization_invalid');
  if (scope.schema !== 'issue142_engineering_equivalence_scope/1.0.0' || scope.approved !== true || scope.revoked !== false
      || scope.execution_authorized !== false || scope.allows_scientific_promotion !== false
      || scope.decision !== 'APPROVE_TECHNICAL_SCOPE_SEPARATION' || scope.purpose !== 'BOUNDED_SOFTWARE_EQUIVALENCE_ONLY'
      || !nonempty(scope.author) || decided === null || decided > nowUs || decided > created
      || scope.campaign_id !== CAMPAIGN_ID || scope.campaign_id !== grant.authorization_id
      || scope.model_id !== FCN_MODEL.id || scope.model_id !== manifest.model_id
      || scope.model_version !== FCN_MODEL.version || scope.model_version !== manifest.model_version
      || scope.seed !== 42 || scope.checkpoint_epoch !== 14 || scope.checkpoint_epoch !== manifest.checkpoint_epoch || scope.refit !== 'NO_REFIT_THIS_VERSION'
      || scope.academic_scope_status !== 'PENDING_ACADEMIC_SCOPE_RESOLUTION' || scope.scientific_freeze_status !== 'FREEZE_BLOCKED'
      || scope.rf_g1g2_status !== 'NOT_PERFORMED/BLOCKED' || scope.incremental_rr_status !== 'PENDING'
      || canonical(scope.limits) !== canonical(TECHNICAL_LIMITS)
      || ['freeze_decision', 'academic_resolution', 'academic_dependency_applicable', 'promotion_approved'].some(key => has(scope, key))) throw fail('technical_scope_invalid');
  const d01ref = scope.d01_ref, d01 = strictJson(bytes(root, d01ref?.path, d01ref?.sha256, true));
  if (d01.schema !== 'issue142_documentary_author_decision_record/1.0.0' || d01.decision_id !== 'H142-D01-MANIFEST-POLICY'
      || d01.decision !== 'ACCEPTED_FOR_ISSUE142_EXPERIMENTAL_INTEGRATION_ONLY' || !nonempty(d01.author)
      || d01.D02 !== 'PENDING_ACADEMIC_SCOPE_RESOLUTION' || d01.operational_authority_created !== false) throw fail('technical_scope_invalid');
  if (canonical(Object.keys(scope.subjects || {}).sort()) !== canonical(Object.keys(SUBJECT_PATHS).sort())) throw fail('technical_scope_subject_mismatch');
  for (const [key, expectedPath] of Object.entries(SUBJECT_PATHS)) {
    const subject = scope.subjects[key], original = d01.verified_subjects?.[key];
    if (!subject || canonical(Object.keys(subject).sort()) !== canonical(['path', 'document_sha256', 'object_sha256', 'object_hash_algorithm'].sort())
        || subject.path !== expectedPath || subject.document_sha256 !== manifest.approved_subjects?.[key]
        || ['path', 'document_sha256', 'object_sha256', 'object_hash_algorithm'].some(field => subject[field] !== original?.[field])) throw fail('technical_scope_subject_mismatch');
    const actual = scientificSubject(root, key, subject.document_sha256, manifest, true);
    if (subject.object_sha256 !== actual.hash || subject.object_hash_algorithm !== actual.algorithm) throw fail('technical_scope_subject_mismatch');
  }
  const seen = new Set(), windowIds = new Set();
  for (const row of projectBindings(grant.windows)) {
    const pair = `${row.record_id}/${row.start_tick}`;
    if (!['100', '203'].includes(row.record_id) || row.split !== (row.record_id === '100' ? 'train' : 'validation')
        || ![0, 3600].includes(row.start_tick) || row.end_tick !== row.start_tick + 3600 || seen.has(pair)
        || ['window_id', 'source_ref', 'clock_id', 'signal_epoch_id'].some(key => !nonempty(row[key]))
        || windowIds.has(row.window_id) || typeof row.x_sha256 !== 'string' || typeof row.tensor_sha256 !== 'string'
        || !HASH.test(row.x_sha256) || !HASH.test(row.tensor_sha256)) throw fail('window_scope_invalid');
    seen.add(pair); windowIds.add(row.window_id);
  }
  const windows = projectBindings(scope.windows);
  if (scope.windows.some(row => canonical(Object.keys(row).sort()) !== canonical(BINDING.slice().sort()))
      || canonical(windows) !== canonical(projectBindings(grant.windows))) throw fail('technical_scope_preregistration_mismatch');
  const preref = scope.preregistration_ref, pre = strictJson(bytes(root, preref?.path, preref?.sha256, true));
  if (pre.schema !== 'issue142_preregistration_proposal/1.0.0' || pre.status !== 'PREPARED_NOT_APPROVED' || pre.approved !== false
      || canonical(pre.profile) !== canonical({ ...PROFILE, dtype: 'float32' }) || pre.device !== 'cpu' || pre.threads !== 4 || pre.batch !== 1
      || canonical(pre.routes) !== canonical(TECHNICAL_LIMITS.routes) || canonical(pre.tolerances) !== canonical(TECHNICAL_LIMITS.tolerances)
      || pre.max_total_campaign_forwards !== 8 || pre.model?.selected_attempt !== FCN_MODEL.version || pre.model?.seed !== 42
      || pre.model?.checkpoint_epoch !== 14 || pre.model?.refit !== 'NO_REFIT_THIS_VERSION' || pre.model?.recipe_sha256 !== REAL_RECIPE_HASH
      || ['checkpoint', 'transform', 'executed_config'].some(key => pre.model?.artifact_hashes?.[manifest.paths?.[key]] !== manifest.hashes?.[key])
      || canonical(projectBindings(pre.windows)) !== canonical(windows)) throw fail('technical_scope_preregistration_mismatch');
  return { authority_profile: TECHNICAL_AUTHORITY, scientific_promotion: false,
    academic_scope_status: scope.academic_scope_status, scientific_freeze_status: scope.scientific_freeze_status };
}
function validateAuthorityScope(root, manifest, grant, now = Date.now()) {
  if (authorityProfile(manifest) === SCIENTIFIC_AUTHORITY) {
    validateScientificApprovals(root, manifest);
    return { authority_profile: SCIENTIFIC_AUTHORITY, scientific_promotion: true };
  }
  return validateTechnicalScope(root, manifest, grant, now);
}
function readAuthority(repoRoot, configPath, fixtureOnly = false, now = Date.now()) {
  if (!configPath) throw fail('FCN_EXECUTOR_CONFIGURATION_MISSING');
  const location = safePath(repoRoot, configPath), stat = fs.statSync(location);
  if (stat.size > 65536 || (stat.mode & 0o077)) throw fail('private_config_required');
  const config = JSON.parse(fs.readFileSync(location, 'utf8'));
  if (config.schema !== 'issue142_fcn_executor_config/1.0.0') throw fail('executor_config_schema');
  const manifest = JSON.parse(bytes(repoRoot, config.manifest_path, config.manifest_sha256, true));
  const grant = JSON.parse(bytes(repoRoot, config.authorization_path, config.authorization_sha256, true));
  if (manifest.schema !== 'issue142_fcn_operational/1.0.0' || manifest.approved !== true
      || canonical(manifest.profile) !== canonical(PROFILE) || manifest.temporal_policy_ref !== TEMPORAL_POLICY
      || manifest.checkpoint_epoch !== 14) throw fail('manifest_or_profile_not_approved');
  if (!['real', 'fixture'].includes(manifest.kind) || fixtureOnly !== (manifest.kind === 'fixture')) throw fail('fixture_real_boundary');
  let authorityMetadata = { authority_profile: 'fixture_only/1.0.0', scientific_promotion: false };
  if (manifest.kind === 'real') {
    if (authorityProfile(manifest) === TECHNICAL_AUTHORITY) {
      // Scope receipts do not permit duplicate-key reinterpretation in any
      // enclosing configuration, manifest or GO. Historical semantics remain.
      strictJson(fs.readFileSync(location));
      strictJson(bytes(repoRoot, config.manifest_path, config.manifest_sha256, true));
      strictJson(bytes(repoRoot, config.authorization_path, config.authorization_sha256, true));
    }
    if (manifest.model_id !== FCN_MODEL.id || manifest.model_version !== FCN_MODEL.version
        || manifest.hashes?.checkpoint !== FCN_MODEL.hash || manifest.hashes?.transform !== FCN_MODEL.transform_sha256
        || manifest.hashes?.executed_config !== FCN_MODEL.executed_config_sha256) throw fail('historical_selection_mismatch');
    const base = 'ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/';
    if (canonical(manifest.paths) !== canonical({ checkpoint: `${base}checkpoint.pt`, transform: `${base}transform.json`, executed_config: `${base}executed_config.json` })) throw fail('historical_paths_mismatch');
    if (manifest.recipe_sha256 !== REAL_RECIPE_HASH || canonical(Object.keys(manifest.runtime_sources || {}).sort()) !== canonical(RUNTIME_FILES.slice().sort())) throw fail('frozen_recipe_or_runtime_missing');
    for (const source of RUNTIME_FILES) bytes(repoRoot, source, manifest.runtime_sources[source]);
    authorityMetadata = validateAuthorityScope(repoRoot, manifest, grant, now);
  }
  // The technical path already checked exact UTC microseconds; do not round
  // an otherwise valid final microsecond down to expiry in this shared guard.
  const preciseDates = authorityMetadata.authority_profile === TECHNICAL_AUTHORITY;
  const created = preciseDates ? Number(utcTimestamp(grant.created_at)) / 1000 : Date.parse(grant.created_at);
  const expiry = preciseDates ? Number(utcTimestamp(grant.expires_at)) / 1000 : Date.parse(grant.expires_at);
  if (grant.schema !== 'issue142_bounded_inference/1.0.0' || grant.approved !== true || grant.revoked === true
      || grant.operation !== 'bounded_fcn_equivalence' || !grant.author || typeof grant.authorization_id !== 'string' || !grant.authorization_id
      || grant.manifest_sha256 !== config.manifest_sha256 || grant.model_id !== manifest.model_id || grant.model_version !== manifest.model_version
      || grant.max_forwards !== 8 || canonical(grant.routes) !== '["offline","web"]'
      || canonical(grant.tolerances) !== '{"atol":0,"rtol":0}' || !Number.isFinite(created) || !Number.isFinite(expiry)
      || created > now || expiry <= now || expiry - created > 86400000) throw fail('inference_authorization_invalid');
  const seen = new Set(), windowIds = new Set();
  if (!Array.isArray(grant.windows) || grant.windows.length !== 4) throw fail('four_fixed_windows_required');
  for (const w of grant.windows) {
    const pair = `${w.record_id}/${w.start_tick}`;
    if (!['100', '203'].includes(w.record_id) || w.split !== (w.record_id === '100' ? 'train' : 'validation')
        || ![0, 3600].includes(w.start_tick) || w.end_tick !== w.start_tick + 3600 || seen.has(pair)
        || ['window_id', 'source_ref', 'clock_id', 'signal_epoch_id'].some(k => typeof w[k] !== 'string' || !w[k])
        || windowIds.has(w.window_id) || !HASH.test(w.x_sha256 || '') || !HASH.test(w.tensor_sha256 || '')) throw fail('window_scope_invalid');
    seen.add(pair); windowIds.add(w.window_id);
  }
  const stateDir = safePath(repoRoot, config.state_dir, false);
  if (manifest.kind === 'real' && stateDir !== path.resolve(repoRoot, 'ml/reports/rhythm_v1/issue142_private', `fcn-operations-${sha256(grant.authorization_id)}`)) throw fail('state_root_invalid');
  const blobs = Object.fromEntries(['checkpoint', 'transform', 'executed_config'].map(name => [name, bytes(repoRoot, manifest.paths?.[name], manifest.hashes?.[name])]));
  const recipe = JSON.parse(bytes(repoRoot, manifest.kind === 'real' ? 'ml/configs/rhythm_v1/fcn_inicial_v1.json' : manifest.recipe_path, manifest.recipe_sha256));
  const executed = JSON.parse(blobs.executed_config);
  if (canonical(executed.design) !== canonical(recipe) || ![16, 8, 4].includes(executed.batch) || recipe.seed !== 42) throw fail('executed_recipe_mismatch');
  return { config, manifest, grant, stateDir, authorityMetadata, identity: sha256(canonical(config)) };
}
function inputHash(values) {
  if (!Array.isArray(values) || values.length !== 3600 || values.some(v => typeof v !== 'number' || !Number.isFinite(v))) throw fail('invalid_amplitude_tensor', 400);
  const data = Buffer.alloc(values.length * 8);
  values.forEach((v, i) => data.writeDoubleLE(v, i * 8));
  return sha256(data);
}
function atomicJson(file, value) {
  const temporary = `${file}.${crypto.randomUUID()}.tmp`;
  const fd = fs.openSync(temporary, 'wx', 0o600);
  try { fs.writeFileSync(fd, JSON.stringify(value)); fs.fsyncSync(fd); } finally { fs.closeSync(fd); }
  fs.renameSync(temporary, file);
  const directory = fs.openSync(path.dirname(file), 'r');
  try { fs.fsyncSync(directory); } finally { fs.closeSync(directory); }
}
function createRpc(repoRoot, { timeoutMs, fixtureOnly }) {
  const python = path.join(repoRoot, '.venv-ritmos/bin/python');
  const child = spawn(python, ['-B', '-m', 'rhythm.web_fcn_worker'], { cwd: repoRoot,
    env: { ...process.env, PYTHONPATH: path.join(repoRoot, 'ml/src'), PYTHONDONTWRITEBYTECODE: '1', OMP_NUM_THREADS: '4', OPENBLAS_NUM_THREADS: '4', CUDA_VISIBLE_DEVICES: '' },
    stdio: ['pipe', 'pipe', 'pipe'] });
  let pending = null, output = '', closed = false;
  const stop = () => { closed = true; child.kill('SIGKILL'); };
  const finish = (error, value) => {
    const current = pending; if (!current) return; pending = null;
    clearTimeout(current.timer); current.signal?.removeEventListener('abort', current.abort);
    error ? current.reject(error) : current.resolve(value);
  };
  child.stderr.resume();
  child.on('error', () => { closed = true; finish(fail('fcn_worker_unavailable', 503)); });
  child.on('close', () => { closed = true; finish(fail('fcn_worker_closed', 502)); });
  child.stdin.on('error', () => { stop(); finish(fail('fcn_worker_input_error', 502)); });
  child.stdout.on('data', data => {
    output += data;
    if (Buffer.byteLength(output) > 65536) { stop(); return finish(fail('fcn_response_limit', 502)); }
    let boundary;
    while ((boundary = output.indexOf('\n')) >= 0) {
      const line = output.slice(0, boundary); output = output.slice(boundary + 1);
      if (!pending) { stop(); continue; }
      try {
        const value = JSON.parse(line);
        if (value.ok !== true) { stop(); finish(fail(`fcn_worker_${value.error || 'rejected'}`, 422)); }
        else finish(null, value.result);
      } catch { stop(); finish(fail('fcn_invalid_response', 502)); }
    }
  });
  return {
    call(request, signal) {
      if (closed || pending || signal?.aborted) return Promise.reject(fail(signal?.aborted ? 'fcn_cancelled' : 'fcn_worker_unavailable', 503));
      return new Promise((resolve, reject) => {
        const abort = () => { stop(); finish(fail('fcn_cancelled', 499)); };
        const timer = setTimeout(() => { stop(); finish(fail('fcn_timeout', 504)); }, timeoutMs);
        pending = { resolve, reject, timer, signal, abort };
        signal?.addEventListener('abort', abort, { once: true });
        child.stdin.write(`${JSON.stringify({ ...request, fixture_only: fixtureOnly })}\n`);
      });
    },
    close() { stop(); finish(fail('fcn_cancelled', 499)); },
    get alive() { return !closed; }
  };
}
function createFcnExecutor({ repoRoot, configPath = process.env.ECG_FCN_EXECUTOR_CONFIG,
  fixtureOnly = false, timeoutMs = 30000, now = Date.now, workerFactory = createRpc } = {}) {
  if (!repoRoot || !Number.isSafeInteger(timeoutMs) || timeoutMs < 1 || timeoutMs > 120000) throw new TypeError('invalid_executor_options');
  let rpc = null, loadedIdentity = null, loading = null, loadingDetails = null;
  let lastAuthority = null;
  const authority = () => { const value = readAuthority(repoRoot, configPath, fixtureOnly, now()); lastAuthority = value; return value; };
  const operationKey = (a, binding, route) => sha256(canonical({ authorization_id: a.grant.authorization_id,
    authorization_sha256: a.config.authorization_sha256, artifacts: a.manifest.hashes,
    model_id: a.manifest.model_id, model_version: a.manifest.model_version, binding, route }));
  const fixedBinding = row => Object.fromEntries(BINDING.map(k => [k, row[k]]));
  function validResult(a, result, binding, route) {
    return result?.status === 'COMPLETED' && result.model_id === a.manifest.model_id
      && result.model_version === a.manifest.model_version && result.checkpoint_sha256 === a.manifest.hashes.checkpoint
      && canonical(result.binding) === canonical(binding) && result.tensor_sha256 === binding.tensor_sha256
      && result.route === route && canonical(result.class_order) === '["N","AFIB"]'
      && ['N', 'AFIB'].includes(result.predicted_class) && Array.isArray(result.scores) && result.scores.length === 2
      && result.scores.every(v => typeof v === 'number' && Number.isFinite(v) && v >= 0 && v <= 1)
      && Math.abs(result.scores[0] + result.scores[1] - 1) <= 1e-6
      && Array.isArray(result.logits) && result.logits.length === 2 && result.logits.every(v => typeof v === 'number' && Number.isFinite(v))
      && result.predicted_class === (result.logits[1] > result.logits[0] ? 'AFIB' : 'N')
      && Math.abs(result.scores[1] - softmaxAfib(result.logits)) <= 1e-6
      && result.device === 'cpu' && result.precision === 'float32' && result.batch === 1 && result.threads === 4
      && result.batchnorm_unchanged === true;
  }
  function comparison(a, state) {
    const pairs = a.grant.windows.map(row => {
      const binding = fixedBinding(row), pair_id = sha256(canonical(binding));
      const operations = Object.fromEntries(a.grant.routes.map(route => [route, state.operations[operationKey(a, binding, route)]]));
      const proof = { pair_id, window_id: row.window_id, binding, atol: 0, rtol: 0,
        routes: Object.fromEntries(a.grant.routes.map(route => [route, operations[route]?.status || 'NOT_PERFORMED'])) };
      if (!a.grant.routes.every(route => operations[route]?.status === 'COMPLETED')) {
        return { ...proof, status: a.grant.routes.some(route => operations[route]?.status === 'FAILED') ? 'FAILED' : 'PENDING_PAIR',
          max_scores_difference: null, max_logits_difference: null };
      }
      const offline = operations.offline.result, web = operations.web.result;
      const identities_match = canonical(offline.binding) === canonical(web.binding)
        && ['model_id', 'model_version', 'checkpoint_sha256', 'tensor_sha256', 'device', 'precision', 'batch', 'threads']
          .every(k => offline[k] === web[k]) && canonical(offline.class_order) === canonical(web.class_order);
      const max_scores_difference = Math.max(...offline.scores.map((v, i) => Math.abs(v - web.scores[i])));
      const max_logits_difference = Math.max(...offline.logits.map((v, i) => Math.abs(v - web.logits[i])));
      const classes_match = offline.predicted_class === web.predicted_class;
      return { ...proof, status: identities_match && classes_match && max_scores_difference === 0 && max_logits_difference === 0 ? 'PASS' : 'FAILED',
        identities_match, classes_match, max_scores_difference, max_logits_difference,
        result_hashes: { offline: operations.offline.result_sha256, web: operations.web.result_sha256 } };
    });
    return { ...a.authorityMetadata, schema: 'issue142_equivalence/1.0.0', authorization_id: a.grant.authorization_id,
      authorization_sha256: a.config.authorization_sha256, manifest_sha256: a.config.manifest_sha256,
      model_id: a.manifest.model_id, model_version: a.manifest.model_version, artifact_hashes: a.manifest.hashes,
      recipe_sha256: a.manifest.recipe_sha256, temporal_policy_ref: a.manifest.temporal_policy_ref,
      atol: 0, rtol: 0, pairs, completed_pairs: pairs.filter(p => p.status === 'PASS').length,
      status: state.stopped ? 'STOPPED' : pairs.some(p => p.status === 'FAILED') ? 'FAILED'
        : pairs.every(p => p.status === 'PASS') ? 'COMPLETED' : 'PENDING' };
  }
  function privateJson(file) {
    safePath(repoRoot, file);
    if (fs.statSync(file).mode & 0o077) throw fail('private_state_file_required');
    try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { throw fail('fcn_state_integrity_failed'); }
  }
  // One observational validator is shared by capabilities, history and execution.
  // It never initializes, reconciles, deletes a lock or rewrites the campaign.
  function inspectState(a, { ownLock = false } = {}) {
    const file = path.join(a.stateDir, 'state.json'), anchor = path.join(a.stateDir, 'initialized');
    const empty = { schema: 'issue142_forward_ledger/1.0.0', authorization_id: a.grant.authorization_id,
      authorization_sha256: a.config.authorization_sha256, manifest_sha256: a.config.manifest_sha256, stopped: false, operations: {} };
    const stopPath = path.join(a.stateDir, 'STOP_REQUESTED.json');
    const lockPath = path.join(a.stateDir, '.execution.lock');
    const hasDir = fs.existsSync(a.stateDir);
    if (hasDir && (fs.lstatSync(a.stateDir).isSymbolicLink() || !fs.statSync(a.stateDir).isDirectory()
        || fs.statSync(a.stateDir).mode & 0o077)) throw fail('private_state_directory_required');
    const entries = hasDir ? fs.readdirSync(a.stateDir) : [];
    let lock = null;
    if (!ownLock && entries.includes('.execution.lock')) {
      try {
        const value = privateJson(lockPath);
        if (!Number.isSafeInteger(value.pid) || value.pid < 1 || value.authorization_id !== a.grant.authorization_id) lock = 'UNVERIFIABLE';
        else { try { process.kill(value.pid, 0); lock = 'ACTIVE'; } catch (error) { lock = error.code === 'ESRCH' ? 'STALE' : 'UNVERIFIABLE'; } }
      } catch { lock = 'UNVERIFIABLE'; }
    }
    if (!fs.existsSync(file)) {
      if (entries.some(entry => entry !== '.execution.lock')) throw fail('fcn_state_missing_no_reset');
      return { state: empty, file, exists: false, count: lock ? null : 0, stopped: false, lock, pending: false, summary: comparison(a, empty) };
    }
    if (!fs.existsSync(anchor)) throw fail('fcn_initialization_anchor_missing');
    safePath(repoRoot, anchor);
    if ((fs.statSync(anchor).mode & 0o077) || fs.readFileSync(anchor, 'utf8') !== a.config.authorization_sha256) throw fail('fcn_state_integrity_failed');
    const state = privateJson(file);
    if (state?.schema !== 'issue142_forward_ledger/1.0.0' || state.authorization_sha256 !== a.config.authorization_sha256
        || state.manifest_sha256 !== a.config.manifest_sha256 || state.authorization_id !== a.grant.authorization_id
        || typeof state.stopped !== 'boolean' || !state.operations || typeof state.operations !== 'object' || Array.isArray(state.operations)
        || Object.keys(state.operations).length > 8) throw fail('fcn_state_integrity_failed');
    let stop = null;
    if (fs.existsSync(stopPath)) {
      stop = privateJson(stopPath);
      if (stop.authorization_sha256 !== a.config.authorization_sha256 || typeof stop.error_code !== 'string' || !Number.isFinite(Date.parse(stop.at))) throw fail('fcn_state_integrity_failed');
    }
    let pending = false;
    for (const [key, operation] of Object.entries(state.operations)) {
      const fixed = a.grant.windows.find(row => canonical(fixedBinding(row)) === canonical(operation?.binding));
      if (!HASH.test(key) || !fixed || !a.grant.routes.includes(operation.route)
          || operationKey(a, operation.binding, operation.route) !== key || typeof operation.token !== 'string' || !operation.token
          || !Number.isFinite(Date.parse(operation.at)) || !['RESERVED', 'FAILED', 'COMPLETED'].includes(operation.status)) throw fail('fcn_state_integrity_failed');
      pending ||= operation.status === 'RESERVED';
      if (operation.status === 'FAILED' && !state.stopped && !stop) throw fail('fcn_state_integrity_failed');
      if (operation.status === 'COMPLETED' && (sha256(canonical(operation.result)) !== operation.result_sha256
          || !validResult(a, operation.result, operation.binding, operation.route))) throw fail('fcn_result_integrity_failed');
      const claim = path.join(a.stateDir, `forward-${key}.claim`);
      if (fs.existsSync(claim)) {
        safePath(repoRoot, claim);
        if ((fs.statSync(claim).mode & 0o077) || fs.readFileSync(claim, 'utf8') !== operation.token) throw fail('fcn_claim_integrity_failed');
      } else if (operation.status === 'COMPLETED') throw fail('fcn_completed_claim_missing');
    }
    for (const entry of entries) {
      const match = /^forward-([a-f0-9]{64})\.claim$/.exec(entry);
      if (match && !state.operations[match[1]]) throw fail('fcn_consumption_history_mismatch');
      if (!match && !['state.json', 'initialized', 'STOP_REQUESTED.json', '.execution.lock'].includes(entry)) throw fail('fcn_unrecognized_state_evidence');
    }
    const expected = comparison(a, state);
    if (expected.status === 'FAILED' && !state.stopped && !stop) throw fail('fcn_discrepancy_stop_missing');
    if (!pending && canonical(state.equivalence) !== canonical(expected)) throw fail('fcn_comparison_integrity_failed');
    const summary = comparison(a, { ...state, stopped: state.stopped || !!stop });
    return { state, file, exists: true, count: Object.keys(state.operations).length, stopped: state.stopped || !!stop,
      stop, lock, pending, summary };
  }
  function stateBlockers(observed) {
    if (observed.lock) return [observed.lock === 'ACTIVE' ? 'fcn_campaign_locked' : 'fcn_campaign_lock_unresolved'];
    if (observed.stopped) return ['fcn_consumption_not_repeatable'];
    if (observed.pending) return ['fcn_incomplete_previous_operation'];
    return [];
  }
  function capabilities() {
    let a;
    try { a = authority(); } catch (error) { return { implemented: true, artifact_verified: false, authorized: false,
      loaded: false, available: false, forwards_reserved: null, maximum_forwards: 8,
      blockers: [error.code || 'FCN_AUTHORITY_INVALID'], implicit_forwards: 0 }; }
    const loaded = loadedIdentity === a.identity && rpc?.alive === true;
    try {
      const observed = inspectState(a), blockers = stateBlockers(observed);
      return { ...a.authorityMetadata, implemented: true, artifact_verified: true, authorized: true, loaded, available: loaded && !blockers.length && observed.count < 8,
        forwards_reserved: observed.count, maximum_forwards: 8, campaign_stopped: observed.stopped,
        campaign_status: blockers.length ? (observed.stopped ? 'STOPPED' : observed.lock === 'ACTIVE' ? 'BUSY' : 'BLOCKED') : observed.summary.status,
        completed_pairs: observed.summary.completed_pairs, blockers, device: 'cpu', precision: 'float32', implicit_forwards: 0 };
    } catch (error) { return { ...a.authorityMetadata, implemented: true, artifact_verified: true, authorized: true, loaded, available: false,
      forwards_reserved: null, maximum_forwards: 8, campaign_status: 'BLOCKED', blockers: [error.code || 'fcn_state_integrity_failed'], implicit_forwards: 0 }; }
  }
  function campaignDescriptor() {
    const a = authority();
    return { ...a.authorityMetadata, schema: 'issue142_campaign_descriptor/1.0.0', kind: a.manifest.kind,
      authorization_id: a.grant.authorization_id, authorization_sha256: a.config.authorization_sha256,
      manifest_sha256: a.config.manifest_sha256, model_id: a.manifest.model_id, model_version: a.manifest.model_version,
      artifact_hashes: a.manifest.hashes, recipe_sha256: a.manifest.recipe_sha256, temporal_policy_ref: a.manifest.temporal_policy_ref,
      profile: PROFILE, created_at: a.grant.created_at, expires_at: a.grant.expires_at,
      routes: a.grant.routes, max_forwards: 8, tolerances: { atol: 0, rtol: 0 }, windows: a.grant.windows.map(fixedBinding) };
  }
  function campaignStatus() {
    const a = authority(), observed = inspectState(a), blockers = stateBlockers(observed);
    return { ...observed.summary, status: blockers.length ? (observed.stopped ? 'STOPPED' : observed.lock === 'ACTIVE' ? 'BUSY' : 'BLOCKED') : observed.summary.status,
      blockers, forwards_reserved: observed.count, maximum_forwards: 8 };
  }
  async function load({ signal } = {}) {
    const a = authority(), observed = inspectState(a), blockers = stateBlockers(observed);
    if (blockers.length) throw fail(blockers[0], observed.lock ? 429 : 403);
    if (loadedIdentity === a.identity && rpc?.alive) return loadingDetails;
    if (loading) throw fail('fcn_load_busy', 429);
    rpc?.close(); rpc = workerFactory(repoRoot, { timeoutMs, fixtureOnly });
    loading = rpc.call({ op: 'load', repo_root: repoRoot, config_path: configPath }, signal);
    try {
      const result = await loading;
      if (authority().identity !== a.identity || result.loaded !== true || result.forwards !== 0) throw fail('fcn_load_identity_mismatch');
      loadedIdentity = a.identity; loadingDetails = result; return result;
    } catch (error) { rpc.close(); loadedIdentity = null; throw error; } finally { loading = null; }
  }
  function openState(a) {
    // A held/stale lock always blocks; no ownership takeover or reconciliation.
    if (fs.existsSync(path.join(a.stateDir, '.execution.lock'))) throw fail('fcn_campaign_locked', 429);
    const observed = inspectState(a);
    if (observed.lock) throw fail('fcn_campaign_locked', 429);
    fs.mkdirSync(a.stateDir, { recursive: true, mode: 0o700 });
    const lock = path.join(a.stateDir, '.execution.lock');
    let fd;
    try { fd = fs.openSync(lock, 'wx', 0o600); } catch (error) {
      if (error.code === 'EEXIST') throw fail('fcn_campaign_locked', 429);
      throw error;
    }
    const release = () => { fs.closeSync(fd); fs.unlinkSync(lock); };
    try {
      fs.writeFileSync(fd, JSON.stringify({ pid: process.pid, authorization_id: a.grant.authorization_id })); fs.fsyncSync(fd);
      let current = inspectState(a, { ownLock: true });
      if (current.pending) throw fail('fcn_incomplete_previous_operation');
      if (!current.exists) {
        const anchorFd = fs.openSync(path.join(a.stateDir, 'initialized'), 'wx', 0o600);
        fs.writeFileSync(anchorFd, a.config.authorization_sha256); fs.fsyncSync(anchorFd); fs.closeSync(anchorFd);
        current.state.equivalence = comparison(a, current.state); atomicJson(current.file, current.state);
      }
      if (current.stop) {
        current.state.stopped = true; current.state.validation_failure = current.stop;
        current.state.equivalence = comparison(a, current.state); atomicJson(current.file, current.state);
      }
      return { state: current.state, file: current.file, release };
    } catch (error) { release(); throw error; }
  }
  function markStartedFailure(a, errorCode) {
    // Rejecting an initial request consumes nothing. For an already started
    // campaign the separate marker also reaches another client's active worker.
    const file = path.join(a.stateDir, 'state.json');
    if (fs.existsSync(file)) {
      safePath(repoRoot, file);
      const state = JSON.parse(fs.readFileSync(file));
      if (Object.keys(state.operations || {}).length) {
        const stop = path.join(a.stateDir, 'STOP_REQUESTED.json');
        if (!fs.existsSync(stop)) atomicJson(stop, { authorization_sha256: a.config.authorization_sha256,
          error_code: errorCode, at: new Date(now()).toISOString() });
        try { const held = openState(a); held.release(); } catch (stopError) {
          if (stopError.code !== 'fcn_campaign_locked') throw stopError;
        }
        return true;
      }
    }
    return false;
  }
  function stopForProtocolError(code) {
    let a;
    try { a = authority(); } catch { a = lastAuthority; }
    if (!a) return false;
    const errorCode = typeof code === 'string' && /^[a-zA-Z0-9_]{1,96}$/.test(code) ? code : 'fcn_protocol_validation_failed';
    return markStartedFailure(a, errorCode);
  }
  async function execute({ window, route, signal } = {}) {
    const a = authority();
    if (signal?.aborted) throw fail('fcn_cancelled', 499);
    // Busy second clients are refused before protocol validation can stop another writer.
    if (fs.existsSync(path.join(a.stateDir, '.execution.lock'))) throw fail('fcn_campaign_locked', 429);
    let fixed;
    try {
      if (!a.grant.routes.includes(route) || !window || canonical(window.profile) !== canonical(PROFILE)) throw fail('fcn_profile_or_route_rejected');
      const digest = inputHash(window.X);
      fixed = a.grant.windows.find(row => BINDING.filter(k => !['x_sha256', 'tensor_sha256'].includes(k)).every(k => row[k] === window[k]));
      if (!fixed || digest !== fixed.x_sha256) throw fail('fcn_window_scope_mismatch');
    } catch (error) {
      markStartedFailure(a, error.code || 'fcn_input_rejected');
      throw error;
    }
    const binding = Object.fromEntries(BINDING.map(k => [k, fixed[k]]));
    const key = operationKey(a, binding, route);
    const held = openState(a);
    let reserved = false;
    try {
      if (held.state.stopped) throw fail('fcn_consumption_not_repeatable');
      const previous = held.state.operations[key];
      if (previous?.status === 'COMPLETED') {
        if (sha256(canonical(previous.result)) !== previous.result_sha256) throw fail('fcn_result_integrity_failed');
        return { ...previous.result, reused: true, consumption_key: key, equivalence: comparison(a, held.state).pairs.find(pair => pair.window_id === binding.window_id),
          campaign_status: comparison(a, held.state).status, display_notice: 'Resultado conservado de la comprobación' };
      }
      if (previous || held.state.stopped || Object.keys(held.state.operations).length >= 8) throw fail('fcn_consumption_not_repeatable');
      if (loadedIdentity !== a.identity || !rpc?.alive) throw fail('fcn_explicit_load_required');
      const token = crypto.randomUUID();
      held.state.operations[key] = { status: 'RESERVED', binding, route, token, at: new Date(now()).toISOString() };
      held.state.equivalence = comparison(a, held.state);
      atomicJson(held.file, held.state); reserved = true;
      const stateDigest = sha256(fs.readFileSync(held.file));
      const result = await rpc.call({ op: 'predict', key, token, state_sha256: stateDigest, binding, route, X: window.X.slice() }, signal);
      if (fs.existsSync(path.join(a.stateDir, 'STOP_REQUESTED.json'))) throw fail('fcn_campaign_stopped');
      if (authority().identity !== a.identity || signal?.aborted || !validResult(a, result, binding, route)) throw fail('fcn_output_identity_mismatch', 502);
      const claim = path.join(a.stateDir, `forward-${key}.claim`);
      if (!fs.existsSync(claim)) throw fail('fcn_completed_claim_missing');
      safePath(repoRoot, claim);
      if ((fs.statSync(claim).mode & 0o077) || fs.readFileSync(claim, 'utf8') !== token) throw fail('fcn_claim_integrity_failed');
      held.state.operations[key] = { ...held.state.operations[key], status: 'COMPLETED', result,
        result_sha256: sha256(canonical(result)), finished_at: new Date(now()).toISOString() };
      held.state.equivalence = comparison(a, held.state);
      const pair = held.state.equivalence.pairs.find(row => row.window_id === binding.window_id);
      if (pair.status === 'FAILED') {
        held.state.stopped = true; held.state.equivalence = comparison(a, held.state);
        atomicJson(held.file, held.state);
        throw fail('fcn_equivalence_discrepancy', 409);
      }
      atomicJson(held.file, held.state);
      return { ...result, reused: false, consumption_key: key, equivalence: pair, campaign_status: held.state.equivalence.status };
    } catch (error) {
      if (reserved) {
        // A disagreement preserves both valid outputs and their hashes as adverse evidence.
        if (error.code !== 'fcn_equivalence_discrepancy') held.state.operations[key] = { ...held.state.operations[key], status: 'FAILED', error_code: error.code || 'fcn_execution_failed', finished_at: new Date(now()).toISOString() };
        held.state.stopped = true; held.state.equivalence = comparison(a, held.state);
        atomicJson(held.file, held.state);
        const stopFile = path.join(a.stateDir, 'STOP_REQUESTED.json');
        if (!fs.existsSync(stopFile)) atomicJson(stopFile, { authorization_sha256: a.config.authorization_sha256,
          error_code: error.code || 'fcn_execution_failed', at: new Date(now()).toISOString() });
        rpc?.close(); loadedIdentity = null;
      }
      throw error;
    } finally { held.release(); }
  }
  return { capabilities, campaignDescriptor, campaignStatus, load, execute, stopForProtocolError, close: () => { rpc?.close(); loadedIdentity = null; } };
}
module.exports = { createFcnExecutor, readAuthority, inputHash, PROFILE, BINDING, validateScientificApprovals, validateAuthorityScope };
