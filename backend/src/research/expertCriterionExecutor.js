// Resident E5-C process only. Transport never accepts model paths from HTTP.
const path = require('node:path');
const { spawn } = require('node:child_process');
const { sha256 } = require('./artifactRegistry');
const { readChecked, strictJson } = require('./libraryAuthority');
const { fail, requireValue, near } = require('./expertCriterionContract');
const { createDeviceRegistry, devicePolicy } = require('./expertDeviceRegistry');
const { DEVICE_KINDS } = require('./expertDeviceContract');
const POLICY_PATH = 'private/e5c-criterio-expertos/revision-20261110-01/offline/policy.json';
// Local frozen scientific receipt, not a third-party signature.
const POLICY_SHA256 = 'fac5e49f361323417e23952e4e898dfa6ddcf46ab19439f786fdc4055024f487';
const LABELS = { V3: 'CNN 1D multiescala · V3', C2_42: 'CNN 1D multiescala · C2', FCN_42: 'FCN-Wang', TCN: 'Red convolucional temporal · TCN' };
function readPolicy(repoRoot) {
  const bytes = readChecked(repoRoot, POLICY_PATH, 256 * 1024);
  requireValue(sha256(bytes) === POLICY_SHA256, 'expert_policy_changed', 403);
  const p = strictJson(bytes.toString('utf8'));
  requireValue(p.schema === 'e5c_committee_policy/1' && p.policy_id === 'e5c-native-vote-p-v1' && p.calibration === null
    && JSON.stringify(p.expert_order) === '["V3","C2_42","FCN_42","TCN"]' && p.experts.length === 4
    && p.vote_threshold === 0.5 && p.tie === 'inconclusive' && p.checkpoint_invocations_per_window === 6, 'expert_policy_invalid', 403);
  const members = p.experts.map((e, i) => {
    requireValue(e.id === p.expert_order[i] && Number.isFinite(e.weight) && e.weight >= 0 && e.weight === p.weights[e.id], 'expert_policy_invalid', 403);
    return { id: e.id, family: e.family, label: LABELS[e.id], weight: e.weight,
      fit_metrics: structuredClone(e.fit_metrics), reliability: e.reliability,
      native_rule: e.id === 'V3' ? { ...e.native_rule, threshold: p.v3_threshold } : { description: e.native_rule, tie: 'N' },
      checkpoint_sha256s: e.checkpoints.map(c => c.sha256), preparation_ref: e.preparation, preparation_sha256: sha256(e.preparation) };
  });
  requireValue(near(members.reduce((s, m) => s + m.weight, 0), 1), 'expert_policy_invalid', 403);
  return { id: p.policy_id, sha256: POLICY_SHA256, members, rule: 'AFIB si su masa de voto > 0,5; N si < 0,5. Empate: no concluyente. Miembro ausente: no disponible, sin renormalizar pesos.',
    weight_fit: { cohort: 'P', participants: [...p.fit_participants], independent_test: false },
    weight_basis: 'macro-F1 × sensibilidad AFIB en ajuste P; pesos fijos normalizados', vote_threshold: p.vote_threshold };
}
function createExpertCriterionExecutor({ repoRoot, isolated = false, spawnWorker = spawn, policyReader = readPolicy, rpcTimeoutMs = 60000,
  deviceRegistry = createDeviceRegistry({ repoRoot }), researchDeviceEnabled = false } = {}) {
  let child = null, pending = null, output = '', loadedHash = null, loading = null, errorCode = null;
  function selected(scope) {
    requireValue(!isolated, 'expert_isolated_models_disabled', 403);
    requireValue(!DEVICE_KINDS.has(scope?.source_type) || researchDeviceEnabled === true, 'expert_mitbih_only', 422);
    const base = policyReader(repoRoot);
    return DEVICE_KINDS.has(scope?.source_type) ? devicePolicy(base, deviceRegistry.resolve(scope)) : base;
  }
  function capabilities(scope) {
    try { const policy = selected(scope), loaded = Boolean(child && loadedHash === policy.sha256);
      return { available: true, loaded, state: loading ? 'PREPARING' : loaded ? 'READY' : 'NOT_PREPARED', policy, error: errorCode };
    } catch (error) { return { available: false, loaded: false, state: 'UNAVAILABLE', policy: null, error: error.code || 'expert_artifact_unavailable' }; }
  }
  function close(error = fail('expert_worker_closed', 503)) {
    const old = child, token = pending; child = null; pending = null; output = ''; loadedHash = null; errorCode = error.code;
    token?.finish(error); old?.kill('SIGKILL');
  }
  function startWorker() {
    const current = spawnWorker(path.join(repoRoot, '.venv-ritmos/bin/python'), ['-B','-m','rhythm.e5c_worker'], {
      cwd: repoRoot, stdio: ['pipe','pipe','pipe'], env: { ...process.env, PYTHONPATH: path.join(repoRoot, 'ml/src'), PYTHONDONTWRITEBYTECODE: '1',
        CUDA_VISIBLE_DEVICES: '', OMP_NUM_THREADS: '2', OPENBLAS_NUM_THREADS: '2', MKL_NUM_THREADS: '2' } });
    child = current; output = '';
    current.stdout.setEncoding('utf8'); current.stderr.on('data', () => {});
    current.stdout.on('data', data => {
      if (child !== current) return; output += data;
      if (output.length > 2 * 1024 * 1024) return close(fail('expert_worker_output_limit', 502));
      let newline;
      while ((newline = output.indexOf('\n')) >= 0) {
        const line = output.slice(0, newline); output = output.slice(newline + 1);
        if (!line.trim()) continue;
        if (!pending) return close(fail('expert_worker_unsolicited', 502));
        try {
          const data = JSON.parse(line), token = pending;
          if (data.error) token.finish(fail(typeof data.code === 'string' ? data.code : typeof data.error === 'string' ? data.error : 'expert_worker_error', 503));
          else if (data.ok === true && data.result) token.finish(null, data.result);
          else token.finish(fail('expert_worker_invalid_envelope', 502));
        } catch { return close(fail('expert_worker_invalid_json', 502)); }
      }
    });
    current.on('error', () => { if (child === current) close(fail('expert_worker_start_failed', 503)); });
    current.on('exit', () => { if (child === current) close(fail('expert_worker_exited', 503)); });
  }
  function rpc(message, signal) {
    requireValue(child && !pending, 'expert_worker_busy', 409);
    requireValue(!signal?.aborted, 'expert_cancelled', 409);
    return new Promise((resolve, reject) => {
      const current = child;
      const timer = setTimeout(() => { if (child === current && pending === token) close(fail('expert_worker_timeout', 504)); }, rpcTimeoutMs);
      const token = { finish(error, value) { clearTimeout(timer); if (pending === token) pending = null;
        if (signal?.aborted) reject(fail('expert_cancelled', 409)); else if (error) reject(error); else resolve(value); } };
      pending = token;
      current.stdin.write(JSON.stringify(message) + '\n', error => { if (error && child === current && pending === token) close(fail('expert_worker_write_failed', 503)); });
    });
  }
  async function load(scope) {
    const policy = selected(scope), device = DEVICE_KINDS.has(scope?.source_type);
    if (child && loadedHash === policy.sha256) return capabilities(scope);
    if (loading) { await loading; requireValue(loadedHash === policy.sha256, 'expert_policy_changed', 409); return capabilities(scope); }
    requireValue(!pending, 'expert_worker_busy', 409);
    if (child) close();
    loading = (async () => {
      try {
        startWorker();
        const response = await rpc(device
          ? { op: 'load_device', repo_root: repoRoot, policy_path: POLICY_PATH, policy_sha256: POLICY_SHA256,
            scope, device_policy_sha256: policy.sha256 }
          : { op: 'load', repo_root: repoRoot, policy_path: POLICY_PATH, policy_sha256: policy.sha256 });
        requireValue(response.loaded === true && response.forwards === 0 && response.policy_id === policy.id
          && response.policy_sha256 === policy.sha256 && response.members_loaded === 6, 'expert_load_identity', 502);
        requireValue(selected(scope).sha256 === policy.sha256, 'expert_policy_changed', 403);
        loadedHash = policy.sha256; errorCode = null; return capabilities(scope);
      } catch (error) { close(error); throw error; }
      finally { loading = null; }
    })();
    return loading;
  }
  async function execute(window, { session_id, request_id, stop_path, signal, scope }) {
    const policy = selected(scope); requireValue(child && loadedHash === policy.sha256, 'expert_not_prepared', 503);
    return rpc({ op: DEVICE_KINDS.has(scope?.source_type) ? 'predict_device' : 'predict', session_id, request_id, window, stop_path,
      ...(DEVICE_KINDS.has(scope?.source_type) ? { scope, device_policy_sha256: policy.sha256 } : {}) }, signal);
  }
  return { capabilities, load, execute, close };
}
module.exports = { createExpertCriterionExecutor, readPolicy, POLICY_PATH, POLICY_SHA256 };
