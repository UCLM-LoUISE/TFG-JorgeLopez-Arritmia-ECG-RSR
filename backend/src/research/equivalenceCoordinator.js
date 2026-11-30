// Explicit, bounded offline / browser comparison. No model loads at startup.
const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { pathToFileURL } = require('node:url');
const { createFcnExecutor, inputHash, PROFILE, BINDING } = require('./fcnExecutor');
const { FCN_MODEL, TEMPORAL_POLICY, sha256, canonical } = require('./artifactRegistry');
const fail = (code, statusCode = 409) => Object.assign(new Error(code), { code, statusCode });
const ARTIFICIAL_DIRECTORY = 'private/issue142/artificial-equivalence-v1';

function runInputs(repoRoot, request, { signal, timeoutMs = 30000 } = {}) {
  if (signal?.aborted) throw fail('comparison_cancelled', 499);
  return new Promise((resolve, reject) => {
    const child = spawn(path.join(repoRoot, '.venv-ritmos/bin/python'), ['-B', '-m', 'rhythm.web_fcn_inputs'], {
      cwd: repoRoot, stdio: ['pipe', 'pipe', 'pipe'], env: { ...process.env,
        PYTHONPATH: path.join(repoRoot, 'ml/src'), PYTHONDONTWRITEBYTECODE: '1', OMP_NUM_THREADS: '4', OPENBLAS_NUM_THREADS: '4' }
    });
    let done = false, output = '';
    const finish = (error, value) => { if (done) return; done = true; clearTimeout(timer);
      signal?.removeEventListener('abort', abort); error ? reject(error) : resolve(value); };
    const abort = () => { child.kill('SIGKILL'); finish(fail('comparison_cancelled', 499)); };
    const timer = setTimeout(() => { child.kill('SIGKILL'); finish(fail('comparison_input_timeout', 504)); }, timeoutMs);
    signal?.addEventListener('abort', abort, { once: true });
    if (signal?.aborted) abort();
    child.stdout.on('data', bytes => { output += bytes; if (Buffer.byteLength(output) > 8 * 1024 * 1024) {
      child.kill('SIGKILL'); finish(fail('comparison_input_limit', 413)); } });
    child.stderr.resume();
    child.on('error', () => finish(fail('comparison_input_worker_unavailable', 503)));
    child.on('close', code => { if (code !== 0) return finish(fail('comparison_inputs_rejected', 422));
      try { finish(null, JSON.parse(output)); } catch { finish(fail('comparison_input_response_invalid', 502)); } });
    child.stdin.on('error', () => finish(fail('comparison_input_worker_unavailable', 503)));
    child.stdin.end(JSON.stringify(request));
  });
}

function writeNew(root, relative, value) {
  const bytes = Buffer.from(JSON.stringify(value));
  fs.writeFileSync(path.join(root, relative), bytes, { flag: 'wx', mode: 0o600 });
  return sha256(bytes);
}

function createEquivalenceCoordinator({ repoRoot, realExecutor, realConfigPath = process.env.ECG_FCN_EXECUTOR_CONFIG,
  developmentSource, inputs = (request, options) => runInputs(repoRoot, request, options),
  artificialDirectory = process.env.ECG_FCN_ARTIFICIAL_DIRECTORY || ARTIFICIAL_DIRECTORY, executorFactory = createFcnExecutor, now = Date.now } = {}) {
  let active = null, fixtureExecutor = null, fixtureModel = null, preparing = false, running = false;
  const fixtureConfig = `${artificialDirectory}/config.json`;
  function restoreFixture() {
    if (!fixtureExecutor && fs.existsSync(path.join(repoRoot, fixtureConfig))) {
      fixtureExecutor = executorFactory({ repoRoot, configPath: fixtureConfig, fixtureOnly: true, now });
      try {
        const descriptor = fixtureExecutor.campaignDescriptor();
        fixtureModel = { id: descriptor.model_id, version: descriptor.model_version,
          hash: descriptor.artifact_hashes.checkpoint, transform_sha256: descriptor.artifact_hashes.transform,
          class_order: ['N', 'AFIB'], kind: 'fixture_fcn', label: 'FCN artificial · pesos fabricados · sin significado clínico' };
      } catch { fixtureModel = null; }
    }
    return fixtureExecutor;
  }
  function models() { restoreFixture(); return fixtureModel ? [{ ...fixtureModel, ...fixtureExecutor.capabilities() }] : []; }
  function executorFor(modelId) {
    if (modelId === FCN_MODEL.id) return realExecutor;
    restoreFixture();
    return fixtureModel?.id === modelId ? fixtureExecutor : null;
  }
  function snapshot({ includeSources = false } = {}) {
    if (!active) return { descriptor: null, campaign: { status: 'NOT_STARTED', completed_pairs: 0, forwards_reserved: null },
      activated: false, model: null, sources: [] };
    try {
      const capabilities = active.executor.capabilities();
      return { descriptor: active.executor.campaignDescriptor(), campaign: active.executor.campaignStatus(),
        activated: true, model: { ...active.model, ...capabilities }, sources: includeSources ? active.sources : [] };
    } catch (error) { return { descriptor: null, campaign: { status: 'BLOCKED', blockers: [error.code || 'comparison_authority_invalid'],
      forwards_reserved: null }, activated: false, model: null, sources: [] }; }
  }
  function validateInputs(descriptor, prepared) {
    if (!Array.isArray(prepared?.windows) || prepared.windows.length !== 4) throw fail('comparison_inputs_incomplete');
    for (const binding of descriptor.windows) {
      const candidates = prepared.windows.filter(w => w.record_id === binding.record_id && w.start_tick === binding.start_tick);
      const w = candidates[0];
      if (candidates.length !== 1 || !w || BINDING.filter(k => k !== 'window_id').some(k => w[k] !== binding[k])
          || (w.window_id != null && w.window_id !== binding.window_id)
          || !Array.isArray(w.X) || w.X.length !== 3600 || w.X.some(v => !Number.isFinite(v))
          || inputHash(w.X) !== binding.x_sha256 || canonical(w.shape) !== canonical(PROFILE.shape)
          || w.dtype !== 'float64' || w.tensor_dtype !== 'float32' || w.tensor_sha256 !== binding.tensor_sha256
          || w.time_ticks?.length !== 3600 || w.source_indices?.length !== 3600
          || w.time_ticks.some((v, i) => v !== binding.start_tick + i)
          || w.source_indices.some((v, i) => v !== binding.start_tick + i)) throw fail('comparison_input_identity_mismatch');
    }
  }
  async function manufacture(signal) {
    if (fs.existsSync(path.join(repoRoot, fixtureConfig))) return;
    if (fs.existsSync(path.join(repoRoot, artificialDirectory))) throw fail('artificial_preparation_incomplete_no_reset');
    const made = await inputs({ mode: 'manufacture', directory: artificialDirectory }, { signal });
    if (signal?.aborted) throw fail('comparison_cancelled', 499);
    if (made?.manifest?.kind !== 'fixture' || made.manifest.model_id !== 'manufactured-fcn'
        || made.sources?.length !== 2 || made.windows?.length !== 4) throw fail('artificial_bundle_invalid');
    const { createReferenceReplay } = await import(pathToFileURL(path.join(repoRoot, 'frontend/src/lib/referenceReplay.js')).href);
    const sources = made.sources.map(source => source.payload);
    const windows = [];
    for (const payload of sources) {
      if (payload.manifest?.artificial !== true || payload.manifest?.clinical_data !== false) throw fail('artificial_source_required');
      const webWindows = [];
      const replay = createReferenceReplay({ onWindow: w => webWindows.push(w) });
      replay.load(payload); replay.advanceTo(20000);
      for (const w of webWindows.filter(w => w.availability === 'ready')) {
        const original = made.windows.find(item => item.record_id === w.identity.record_id && item.start_tick === w.start_tick);
        if (!original || inputHash(w.X) !== original.x_sha256
            || canonical(w.samples.time_ticks) !== canonical(original.time_ticks)
            || canonical(w.samples.source_indices) !== canonical(original.source_indices)) throw fail('artificial_input_paths_disagree');
        windows.push({ window_id: w.window_id, record_id: w.identity.record_id, split: original.split,
          source_ref: w.source_ref, clock_id: w.clock_id, signal_epoch_id: w.signal_epoch_id,
          start_tick: w.start_tick, end_tick: w.end_tick, x_sha256: original.x_sha256, tensor_sha256: original.tensor_sha256 });
      }
    }
    if (windows.length !== 4) throw fail('artificial_windows_incomplete');
    const sourcePath = `${artificialDirectory}/sources.json`;
    const sourceHash = writeNew(repoRoot, sourcePath, sources);
    const manifest = { ...made.manifest, source_payloads_path: sourcePath, source_payloads_sha256: sourceHash,
      output_comparison: { fields: ['class_order', 'predicted_class', 'scores', 'logits', 'identities'], atol: 0, rtol: 0 } };
    const manifestPath = `${artificialDirectory}/manifest.json`, manifestHash = writeNew(repoRoot, manifestPath, manifest);
    const issuedAt = now();
    const grant = { schema: 'issue142_bounded_inference/1.0.0', approved: true, operation: 'bounded_fcn_equivalence',
      author: 'ARTIFICIAL ENGINEERING FIXTURE — NOT SCIENTIFIC AUTHORITY', authorization_id: `artificial-${sha256(canonical(windows))}`,
      model_id: manifest.model_id, model_version: manifest.model_version, manifest_sha256: manifestHash,
      max_forwards: 8, routes: ['offline', 'web'], tolerances: { atol: 0, rtol: 0 }, windows,
      created_at: new Date(issuedAt).toISOString(), expires_at: new Date(issuedAt + 86400000).toISOString() };
    const authorizationPath = `${artificialDirectory}/authorization.json`;
    const authorizationHash = writeNew(repoRoot, authorizationPath, grant);
    writeNew(repoRoot, fixtureConfig, { schema: 'issue142_fcn_executor_config/1.0.0', manifest_path: manifestPath,
      manifest_sha256: manifestHash, authorization_path: authorizationPath, authorization_sha256: authorizationHash,
      state_dir: `${artificialDirectory}/state` });
  }
  async function start(request, { signal } = {}) {
    if (!request || Object.keys(request).length !== 1 || !['artificial', 'real'].includes(request.mode)) throw fail('invalid_comparison_request', 400);
    if (preparing || running) throw fail('comparison_busy', 409);
    if (active && active.mode !== request.mode) throw fail('comparison_already_selected');
    preparing = true;
    try {
      if (signal?.aborted) throw fail('comparison_cancelled', 499);
      if (request.mode === 'artificial') await manufacture(signal);
      const executor = request.mode === 'artificial' ? restoreFixture() : realExecutor;
      const caps = executor.capabilities();
      if (!caps.authorized || caps.blockers?.length) throw fail('comparison_not_authorized', 403);
      const descriptor = executor.campaignDescriptor();
      const configPath = request.mode === 'artificial' ? fixtureConfig : realConfigPath;
      const prepared = await inputs({ mode: 'offline', config_path: configPath, fixture_only: request.mode === 'artificial' }, { signal });
      validateInputs(descriptor, prepared);
      let sources;
      if (request.mode === 'artificial') {
        const config = JSON.parse(fs.readFileSync(path.join(repoRoot, configPath), 'utf8'));
        const manifest = JSON.parse(fs.readFileSync(path.join(repoRoot, config.manifest_path), 'utf8'));
        if (manifest.source_payloads_path !== `${artificialDirectory}/sources.json`) throw fail('artificial_source_path_invalid');
        const bytes = fs.readFileSync(path.join(repoRoot, manifest.source_payloads_path));
        if (sha256(bytes) !== manifest.source_payloads_sha256) throw fail('artificial_source_integrity_failed');
        sources = JSON.parse(bytes);
      } else {
        sources = [];
        for (const record of [{ record_id: '100', split: 'train' }, { record_id: '203', split: 'validation' }])
          sources.push(await developmentSource(record.record_id, { split: record.split, start_tick: 0, count: 7200 }, { signal }));
      }
      if (signal?.aborted || !executor.capabilities().authorized) throw fail('comparison_authority_changed', 403);
      active = { executor, configPath, mode: request.mode, model: request.mode === 'artificial' ? fixtureModel : FCN_MODEL,
        sources, prepared, descriptor };
      return snapshot({ includeSources: true });
    } catch (error) {
      if (active && active.executor.capabilities().campaign_status !== 'BUSY')
        active.executor.stopForProtocolError(error.code || 'comparison_preparation_failed');
      throw error;
    } finally { preparing = false; }
  }
  function requireActive(modelId) {
    if (!active || active.model.id !== modelId) throw fail('comparison_activation_required', 403);
    return active;
  }
  function checkActiveIdentity(a, descriptor) {
    if (descriptor.authorization_sha256 !== a.descriptor.authorization_sha256 || descriptor.manifest_sha256 !== a.descriptor.manifest_sha256)
      throw fail('comparison_authority_changed', 403);
  }
  async function executeWeb(window, { signal } = {}) {
    const a = requireActive(window.model_id);
    if (running || preparing || a.executor.capabilities().campaign_status === 'BUSY') throw fail('comparison_busy', 429);
    try {
      if (signal?.aborted) throw fail('comparison_cancelled', 499);
      const descriptor = a.executor.campaignDescriptor(); checkActiveIdentity(a, descriptor);
      validateInputs(descriptor, a.prepared);
      const independent = a.prepared.windows.find(w => w.record_id === window.record_id && w.start_tick === window.start_tick);
      if (!independent || canonical(window.X) !== canonical(independent.X)
          || canonical(window.time_ticks) !== canonical(independent.time_ticks)
          || canonical(window.source_indices) !== canonical(independent.source_indices)) throw fail('web_offline_input_mismatch', 403);
      return await a.executor.execute({ window: { ...window, profile: PROFILE }, route: 'web', signal });
    } catch (error) {
      if (!['fcn_campaign_locked', 'comparison_busy'].includes(error.code)) a.executor.stopForProtocolError(error.code || 'web_comparison_failed');
      throw error;
    }
  }
  async function offline(request, { signal } = {}) {
    if (!request || Object.keys(request).length) throw fail('invalid_comparison_request', 400);
    if (!active) throw fail('comparison_activation_required', 403);
    if (running || preparing) throw fail('comparison_busy');
    const a = active;
    if (!a.executor.capabilities().loaded) throw fail('fcn_explicit_load_required', 409);
    running = true;
    try {
      const prepared = await inputs({ mode: 'offline', config_path: a.configPath, fixture_only: a.mode === 'artificial' }, { signal });
      const descriptor = a.executor.campaignDescriptor(); checkActiveIdentity(a, descriptor);
      validateInputs(descriptor, prepared);
      for (const binding of descriptor.windows) {
        const original = prepared.windows.find(w => w.record_id === binding.record_id && w.start_tick === binding.start_tick);
        await a.executor.execute({ route: 'offline', signal, window: { ...binding, profile: PROFILE, X: original.X } });
      }
      return snapshot();
    } catch (error) {
      if (error.code !== 'fcn_campaign_locked') a.executor.stopForProtocolError(error.code || 'offline_comparison_failed');
      throw error;
    } finally { running = false; }
  }
  function stop(request) {
    if (!request || Object.keys(request).length !== 1 || typeof request.reason !== 'string' || !request.reason || request.reason.length > 128)
      throw fail('invalid_comparison_request', 400);
    if (!active) throw fail('comparison_activation_required', 403);
    active.executor.stopForProtocolError(request.reason);
    return snapshot();
  }
  return { start, snapshot, offline, stop, executeWeb, requireActive, executorFor, models,
    close() { fixtureExecutor?.close(); } };
}
module.exports = { createEquivalenceCoordinator, runInputs, ARTIFICIAL_DIRECTORY };
