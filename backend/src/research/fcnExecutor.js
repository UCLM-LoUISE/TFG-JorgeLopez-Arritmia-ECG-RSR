// #142 private resident FCN boundary. No process/model/forward at construction.
// The browser supplies no path or authority; local operator configuration does.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawn } = require('node:child_process');
const { canonical, sha256, FCN_MODEL, TEMPORAL_POLICY } = require('./artifactRegistry');
const REAL_RECIPE_HASH = 'e52b2db1ac22d59203ba50a2ea3da7287870d2f0a80c668a4c2550dc0325d241';
const RUNTIME_FILES = ['ml/src/rhythm/fcn_model.py', 'ml/src/rhythm/web_fcn_worker.py',
  'backend/src/research/fcnExecutor.js', 'backend/src/research/artifactRegistry.js'];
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
function validateScientificApprovals(root, manifest) {
  let academicHash;
  const expectedPaths = { academic_manifest: 'docs/ml/issue_139_finalistas_estabilidad_freeze.md',
    temporal_policy: 'docs/architecture/temporal_policy_10s_nonoverlap_v1.md' };
  for (const [key, expectedPath] of Object.entries(expectedPaths)) {
    const ref = manifest.approvals?.[key];
    const approval = JSON.parse(bytes(root, ref?.path, ref?.sha256, true));
    if (approval.schema !== 'issue142_scientific_acceptance/1.0.0' || approval.approved !== true || !approval.author || !approval.approved_at
        || approval.subject_path !== expectedPath || approval.subject_sha256 !== manifest.approved_subjects?.[key]
        || approval.decision !== (key === 'academic_manifest' ? 'ACCEPT_COMPLETE_MANIFEST' : 'ACCEPT_TEMPORAL_POLICY')) throw fail('scientific_approval_missing');
    const document = bytes(root, expectedPath, approval.subject_sha256, false, 4 * 1024 * 1024).toString('utf8');
    const candidates = [...document.matchAll(/```json\s*\n([\s\S]*?)\n```/g)].map(match => ({ block: match[1], value: JSON.parse(match[1]) }))
      .filter(({ value }) => key === 'academic_manifest'
        ? value.issue === 139 && value.proposed_schema_label === 'rhythm_freeze_draft/1.0.0'
        : value.temporal_policy_id === 'rhythm_nonoverlap_10s');
    if (candidates.length !== 1) throw fail('scientific_subject_not_identified');
    const { block, value: subject } = candidates[0];
    if (key === 'temporal_policy') {
      const hash = TEMPORAL_POLICY.split('sha256:')[1];
      if (sha256(canonical(subject)) !== hash || approval.subject_object_sha256 !== hash
          || approval.subject_object_hash_algorithm !== 'sha256_canonical_issue120') throw fail('temporal_subject_mismatch');
    } else {
      academicHash = sha256(block);
      if (approval.subject_object_sha256 !== academicHash || approval.subject_object_hash_algorithm !== 'sha256_utf8_json_block'
          || approval.freeze_decision !== 'APPROVED') throw fail('academic_subject_mismatch');
      const selected = subject.limited_author_decisions, recipe = subject.recipe;
      if (subject.scenario !== 'A' || selected?.selected_attempt !== FCN_MODEL.version || selected?.selected_seed !== 42
          || selected?.selected_checkpoint_epoch !== 14 || selected?.refit !== 'NO_REFIT_THIS_VERSION'
          || subject.artifact?.selected_checkpoint?.path !== manifest.paths.checkpoint || subject.artifact?.selected_checkpoint?.sha256 !== FCN_MODEL.hash
          || subject.preparation?.normalizer?.path !== manifest.paths.transform || subject.preparation?.normalizer?.sha256 !== FCN_MODEL.transform_sha256
          || recipe?.executed_config?.path !== manifest.paths.executed_config || recipe?.executed_config?.sha256 !== FCN_MODEL.executed_config_sha256
          || recipe?.source_config?.sha256 !== REAL_RECIPE_HASH || recipe?.seed !== 42 || recipe?.checkpoint_epoch !== 14) throw fail('academic_operational_mapping_mismatch');
    }
  }
  const ref = manifest.academic_resolution;
  const resolution = JSON.parse(bytes(root, ref?.path, ref?.sha256, true));
  if (resolution.schema !== 'issue142_academic_applicability/1.0.0' || !resolution.author || !resolution.decided_at || !resolution.rationale
      || resolution.academic_object_sha256 !== academicHash || !['NOT_APPLICABLE', 'REQUIREMENT_SATISFIED'].includes(resolution.decision)
      || !Array.isArray(resolution.evidence) || !resolution.evidence.length) throw fail('academic_dependency_not_resolved');
  for (const evidence of resolution.evidence) bytes(root, evidence.path, evidence.sha256, false, 4 * 1024 * 1024);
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
  if (manifest.kind === 'real') {
    if (manifest.model_id !== FCN_MODEL.id || manifest.model_version !== FCN_MODEL.version
        || manifest.hashes?.checkpoint !== FCN_MODEL.hash || manifest.hashes?.transform !== FCN_MODEL.transform_sha256
        || manifest.hashes?.executed_config !== FCN_MODEL.executed_config_sha256) throw fail('historical_selection_mismatch');
    const base = 'ml/models/rhythm_v1/issue123_fcn_v1/issue123_fcn_screening_01/';
    if (canonical(manifest.paths) !== canonical({ checkpoint: `${base}checkpoint.pt`, transform: `${base}transform.json`, executed_config: `${base}executed_config.json` })) throw fail('historical_paths_mismatch');
    if (manifest.recipe_sha256 !== REAL_RECIPE_HASH || canonical(Object.keys(manifest.runtime_sources || {}).sort()) !== canonical(RUNTIME_FILES.slice().sort())) throw fail('frozen_recipe_or_runtime_missing');
    for (const source of RUNTIME_FILES) bytes(repoRoot, source, manifest.runtime_sources[source]);
    validateScientificApprovals(repoRoot, manifest);
  }
  const created = Date.parse(grant.created_at), expiry = Date.parse(grant.expires_at);
  if (grant.schema !== 'issue142_bounded_inference/1.0.0' || grant.approved !== true
      || grant.operation !== 'bounded_fcn_equivalence' || !grant.author || typeof grant.authorization_id !== 'string' || !grant.authorization_id
      || grant.manifest_sha256 !== config.manifest_sha256 || grant.model_id !== manifest.model_id || grant.model_version !== manifest.model_version
      || grant.max_forwards !== 8 || canonical(grant.routes) !== '["offline","web"]'
      || canonical(grant.tolerances) !== '{"atol":0,"rtol":0}' || !Number.isFinite(created) || !Number.isFinite(expiry)
      || created > now || expiry <= now || expiry - created > 86400000) throw fail('inference_authorization_invalid');
  const seen = new Set();
  if (!Array.isArray(grant.windows) || grant.windows.length !== 4) throw fail('four_fixed_windows_required');
  for (const w of grant.windows) {
    const pair = `${w.record_id}/${w.start_tick}`;
    if (!['100', '203'].includes(w.record_id) || w.split !== (w.record_id === '100' ? 'train' : 'validation')
        || ![0, 3600].includes(w.start_tick) || w.end_tick !== w.start_tick + 3600 || seen.has(pair)
        || ['window_id', 'source_ref', 'clock_id', 'signal_epoch_id'].some(k => typeof w[k] !== 'string' || !w[k])
        || !HASH.test(w.x_sha256 || '') || !HASH.test(w.tensor_sha256 || '')) throw fail('window_scope_invalid');
    seen.add(pair);
  }
  const stateDir = safePath(repoRoot, config.state_dir, false);
  if (manifest.kind === 'real' && stateDir !== path.resolve(repoRoot, 'ml/reports/rhythm_v1/issue142_private', `fcn-operations-${sha256(grant.authorization_id)}`)) throw fail('state_root_invalid');
  const blobs = Object.fromEntries(['checkpoint', 'transform', 'executed_config'].map(name => [name, bytes(repoRoot, manifest.paths?.[name], manifest.hashes?.[name])]));
  const recipe = JSON.parse(bytes(repoRoot, manifest.kind === 'real' ? 'ml/configs/rhythm_v1/fcn_inicial_v1.json' : manifest.recipe_path, manifest.recipe_sha256));
  const executed = JSON.parse(blobs.executed_config);
  if (canonical(executed.design) !== canonical(recipe) || ![16, 8, 4].includes(executed.batch) || recipe.seed !== 42) throw fail('executed_recipe_mismatch');
  return { config, manifest, grant, stateDir, identity: sha256(canonical(config)) };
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
  function capabilities() {
    try {
      const a = authority(), loaded = loadedIdentity === a.identity && rpc?.alive === true;
      const file = path.join(a.stateDir, 'state.json');
      let count = 0, stopped = false;
      if (fs.existsSync(file)) { const state = JSON.parse(fs.readFileSync(file)); count = Object.keys(state.operations).length; stopped = state.stopped !== false || fs.existsSync(path.join(a.stateDir, 'STOP_REQUESTED.json')); }
      return { implemented: true, artifact_verified: true, authorized: true, loaded, available: loaded && !stopped && count < 8,
        forwards_reserved: count, maximum_forwards: 8, campaign_stopped: stopped, blockers: [], device: 'cpu', precision: 'float32', implicit_forwards: 0 };
    } catch (error) { return { implemented: true, artifact_verified: false, authorized: false, loaded: false, available: false,
      blockers: [error.code || 'FCN_AUTHORITY_INVALID'], implicit_forwards: 0 }; }
  }
  async function load({ signal } = {}) {
    const a = authority();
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
    fs.mkdirSync(a.stateDir, { recursive: true, mode: 0o700 });
    if (fs.statSync(a.stateDir).mode & 0o077) throw fail('private_state_directory_required');
    const lock = path.join(a.stateDir, '.execution.lock');
    let fd;
    try { fd = fs.openSync(lock, 'wx', 0o600); } catch (error) {
      if (error.code === 'EEXIST') throw fail('fcn_campaign_locked', 429);
      throw error;
    }
    const release = () => { fs.closeSync(fd); fs.unlinkSync(lock); };
    try {
      fs.writeFileSync(fd, JSON.stringify({ pid: process.pid, authorization_id: a.grant.authorization_id })); fs.fsyncSync(fd);
      const file = path.join(a.stateDir, 'state.json'), anchor = path.join(a.stateDir, 'initialized');
      if (!fs.existsSync(file)) {
        if (fs.existsSync(anchor)) throw fail('fcn_state_missing_no_reset');
        const anchorFd = fs.openSync(anchor, 'wx', 0o600);
        fs.writeFileSync(anchorFd, a.config.authorization_sha256); fs.fsyncSync(anchorFd); fs.closeSync(anchorFd);
        atomicJson(file, { schema: 'issue142_forward_ledger/1.0.0', authorization_id: a.grant.authorization_id,
          authorization_sha256: a.config.authorization_sha256, manifest_sha256: a.config.manifest_sha256, stopped: false, operations: {} });
      }
      safePath(repoRoot, file); safePath(repoRoot, anchor);
      if ((fs.statSync(file).mode & 0o077) || (fs.statSync(anchor).mode & 0o077)) throw fail('private_state_file_required');
      const state = JSON.parse(fs.readFileSync(file));
      if (!state.operations || typeof state.operations !== 'object' || Array.isArray(state.operations)) throw fail('fcn_state_integrity_failed');
      if (state.schema !== 'issue142_forward_ledger/1.0.0' || state.authorization_sha256 !== a.config.authorization_sha256
          || state.manifest_sha256 !== a.config.manifest_sha256 || state.authorization_id !== a.grant.authorization_id
          || Object.keys(state.operations).length > 8 || fs.readFileSync(anchor, 'utf8') !== a.config.authorization_sha256) throw fail('fcn_state_integrity_failed');
      const stopPath = path.join(a.stateDir, 'STOP_REQUESTED.json');
      if (fs.existsSync(stopPath)) {
        safePath(repoRoot, stopPath);
        const stop = JSON.parse(fs.readFileSync(stopPath));
        if (stop.authorization_sha256 !== a.config.authorization_sha256) throw fail('fcn_state_integrity_failed');
        state.stopped = true; state.validation_failure = stop; atomicJson(file, state);
      }
      for (const [key, operation] of Object.entries(state.operations)) {
        if (!HASH.test(key) || !['RESERVED', 'FAILED', 'COMPLETED'].includes(operation.status)) throw fail('fcn_state_integrity_failed');
        if (operation.status === 'RESERVED') throw fail('fcn_incomplete_previous_operation');
        if (operation.status === 'FAILED' && state.stopped !== true) throw fail('fcn_state_integrity_failed');
        if (operation.status === 'COMPLETED' && sha256(canonical(operation.result)) !== operation.result_sha256) throw fail('fcn_result_integrity_failed');
      }
      // A consumed Python claim cannot disappear by editing the count/state file.
      for (const entry of fs.readdirSync(a.stateDir)) {
        const match = /^forward-([a-f0-9]{64})\.claim$/.exec(entry);
        if (match && !state.operations[match[1]]) throw fail('fcn_consumption_history_mismatch');
      }
      return { state, file, release };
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
    const key = sha256(canonical({ authorization_id: a.grant.authorization_id, authorization_sha256: a.config.authorization_sha256,
      artifacts: a.manifest.hashes, model_id: a.manifest.model_id, model_version: a.manifest.model_version, binding, route }));
    const held = openState(a);
    let reserved = false;
    try {
      const previous = held.state.operations[key];
      if (previous?.status === 'COMPLETED') {
        if (sha256(canonical(previous.result)) !== previous.result_sha256) throw fail('fcn_result_integrity_failed');
        return { ...previous.result, reused: true, display_notice: 'Resultado conservado de la comprobación' };
      }
      if (previous || held.state.stopped || Object.keys(held.state.operations).length >= 8) throw fail('fcn_consumption_not_repeatable');
      if (loadedIdentity !== a.identity || !rpc?.alive) throw fail('fcn_explicit_load_required');
      const token = crypto.randomUUID();
      held.state.operations[key] = { status: 'RESERVED', binding, route, token, at: new Date(now()).toISOString() };
      atomicJson(held.file, held.state); reserved = true;
      const stateDigest = sha256(fs.readFileSync(held.file));
      const result = await rpc.call({ op: 'predict', key, token, state_sha256: stateDigest, binding, route, X: window.X.slice() }, signal);
      if (fs.existsSync(path.join(a.stateDir, 'STOP_REQUESTED.json'))) throw fail('fcn_campaign_stopped');
      if (authority().identity !== a.identity || signal?.aborted || result?.status !== 'COMPLETED'
          || result.model_id !== a.manifest.model_id || result.model_version !== a.manifest.model_version
          || result.checkpoint_sha256 !== a.manifest.hashes.checkpoint || canonical(result.binding) !== canonical(binding)
          || result.tensor_sha256 !== binding.tensor_sha256 || result.route !== route || canonical(result.class_order) !== '["N","AFIB"]'
          || !['N', 'AFIB'].includes(result.predicted_class) || !Array.isArray(result.scores) || result.scores.length !== 2
          || result.scores.some(v => !Number.isFinite(v) || v < 0 || v > 1)
          || Math.abs(result.scores[0] + result.scores[1] - 1) > 1e-6
          || !Array.isArray(result.logits) || result.logits.length !== 2 || result.logits.some(v => !Number.isFinite(v))
          || result.predicted_class !== (result.logits[1] > result.logits[0] ? 'AFIB' : 'N')
          || Math.abs(result.scores[1] - softmaxAfib(result.logits)) > 1e-6
          || result.device !== 'cpu' || result.precision !== 'float32' || result.batch !== 1 || result.threads !== 4
          || result.batchnorm_unchanged !== true) throw fail('fcn_output_identity_mismatch', 502);
      held.state.operations[key] = { ...held.state.operations[key], status: 'COMPLETED', result,
        result_sha256: sha256(canonical(result)), finished_at: new Date(now()).toISOString() };
      atomicJson(held.file, held.state);
      return { ...result, reused: false, consumption_key: key };
    } catch (error) {
      if (reserved) {
        held.state.operations[key] = { ...held.state.operations[key], status: 'FAILED', error_code: error.code || 'fcn_execution_failed', finished_at: new Date(now()).toISOString() };
        held.state.stopped = true; atomicJson(held.file, held.state); rpc?.close(); loadedIdentity = null;
      }
      throw error;
    } finally { held.release(); }
  }
  return { capabilities, load, execute, stopForProtocolError, close: () => { rpc?.close(); loadedIdentity = null; } };
}
module.exports = { createFcnExecutor, readAuthority, inputHash, PROFILE, BINDING, validateScientificApprovals };
