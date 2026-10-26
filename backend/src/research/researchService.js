const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { CONTRACT, TEMPORAL_POLICY, FIXTURE_MODEL, FCN_MODEL, canonical, sha256, predictFixture } = require('./artifactRegistry');

const EXAMPLES = Object.freeze([
  { id: 'reference-201', label: 'Referencia artificial A · MLII/mV', description: '25 s: dos ventanas completas y una cola incompleta. Referencias ficticias separadas del resultado técnico.', kind: 'reference', profile: 'MLII/mV/360 Hz', record_id: '201' },
  { id: 'reference-202', label: 'Referencia artificial B · reloj independiente', description: '25 s: otro origen y reloj; permite comprobar que los resultados no se mezclan entre registros.', kind: 'reference', profile: 'MLII/mV/360 Hz', record_id: '202' },
  { id: 'adc-clean', label: 'Captura artificial · ADC', description: '25 s de cuentas ADC con reloj original. Reproducción visual y abstención de clasificación.', kind: 'capture', profile: 'A0/ADC_count' },
  { id: 'adc-gap', label: 'Captura artificial · hueco temporal', description: 'Faltan diez muestras desde el segundo 10. El hueco se conserva, sin interpolación.', kind: 'capture', profile: 'A0/ADC_count' },
  { id: 'adc-no-clock', label: 'Captura artificial · sin reloj acreditado', description: 'CSV sin marcas originales: se puede visualizar, pero no acredita ventanas analíticas.', kind: 'capture', profile: 'A0/ADC_count' }
]);
const BINDING = ['execution_id', 'window_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref',
  'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'];
const REASONS = new Set(['warming_up', 'insufficient_data', 'gap', 'invalid_data', 'incompatible_input', 'source_changed', 'reset', 'inference_error']);
const BUILD_SHA = '22e5a08a7bcd01e95cb4ccd105bc4e886f749cab5c80f28a1a841f31e4841607';
// Development membership only, transcribed from #120 evaluation_guards; the
// authentic adapter independently checks the same authorization before reads.
const DEVELOPMENT_RECORDS = {
  train: new Set('100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234'.split(' ')),
  validation: new Set('108 116 118 203 209 212 217 233'.split(' '))
};
function problem(code, status = 400) { return Object.assign(new Error(code), { statusCode: status, code }); }

function adcExample(id) {
  const header = 'device_id,session_id,subject_id,protocol,source,lead,sample_index,time_ms,acquisition_sampling_rate_hz,value';
  const rows = [];
  for (let i = 0; i < 5000; i += 1) {
    if (id === 'adc-gap' && i >= 2000 && i < 2010) continue;
    rows.push(`ARTIFICIAL_DEVICE,ARTIFICIAL_CAPTURE,,artificial-v1,A0,unknown,${i},${id === 'adc-no-clock' ? '' : i * 5},200,${512 + (i % 80) - 40}`);
  }
  const csv = `${header}\n${rows.join('\n')}\n`;
  return { kind: 'capture', csv, manifest: { id, label: EXAMPLES.find(example => example.id === id)?.label,
    dataset: 'issue142-artificial-capture-v1',
    version: '1.0.0', artificial: true, clinical_data: false, sample_count: rows.length,
    csv_sha256: sha256(csv), generation: 'value=512+(i%80)-40; original clock=i*5ms (unless missing/gap fixture)',
    annotation_notice: 'Sin referencia clínica ni clasificación ADC habilitada.' } };
}

function runBridge(repoRoot, request, { timeoutMs = 20000 } = {}) {
  const python = path.join(repoRoot, '.venv-ritmos/bin/python');
  if (!fs.existsSync(python)) throw problem('python_environment_unavailable', 503);
  return new Promise((resolve, reject) => {
    const child = spawn(python, ['-B', '-m', 'rhythm.web_replay_bridge'], {
      cwd: repoRoot, stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, PYTHONPATH: path.join(repoRoot, 'ml/src'),
        PYTHONDONTWRITEBYTECODE: '1', OMP_NUM_THREADS: '4', OPENBLAS_NUM_THREADS: '4' }
    });
    let output = '', done = false;
    const finish = (error, result) => { if (done) return; done = true; clearTimeout(timer); error ? reject(error) : resolve(result); };
    const timer = setTimeout(() => { child.kill('SIGKILL'); finish(problem('replay_timeout', 504)); }, timeoutMs);
    child.stdout.on('data', bytes => {
      output += bytes;
      if (Buffer.byteLength(output) > 4 * 1024 * 1024) { child.kill('SIGKILL'); finish(problem('replay_response_limit', 413)); }
    });
    // Drain but do not publish private paths or stderr payloads.
    child.stderr.resume();
    child.on('error', () => finish(problem('replay_worker_unavailable', 503)));
    child.on('close', code => {
      if (code !== 0) return finish(problem('replay_bridge_rejected', 422));
      try { finish(null, JSON.parse(output)); } catch { finish(problem('replay_invalid_response', 502)); }
    });
    child.stdin.on('error', () => finish(problem('replay_worker_input_error', 502)));
    child.stdin.end(JSON.stringify(request));
  });
}

function createResearchService({ repoRoot, isolated = false, now = Date.now,
  bridge = request => runBridge(repoRoot, request), fixtureEngine = predictFixture } = {}) {
  if (!repoRoot) throw new TypeError('repoRoot required');
  const cache = new Map();
  let pending = null;
  const counters = { bridge_calls: 0, cache_hits: 0 };
  const codePaths = ['ml/src/rhythm/web_replay_bridge.py', 'ml/src/rhythm/mitbih_replay.py',
    'ml/src/rhythm/signal_preparation.py', 'ml/configs/rhythm_v1/preparacion_perfiles_v1.json',
    'backend/src/research/researchService.js'];
  const codeIdentity = () => sha256(codePaths.map(file => sha256(fs.readFileSync(path.join(repoRoot, file)))).join(':'));
  // Each logical access checks registry and current producer identity before cache.
  async function example(id) {
    const definition = EXAMPLES.find(entry => entry.id === id);
    if (!definition) throw problem('unknown_example', 404);
    if (definition.kind === 'capture') return adcExample(id);
    const key = `${id}:${codeIdentity()}`;
    const previous = cache.get(key);
    if (previous && now() - previous.created < 60000) {
      counters.cache_hits += 1;
      return structuredClone(previous.value);
    }
    if (pending) {
      if (pending.key !== key) throw problem('replay_busy', 429);
      return structuredClone(await pending.promise);
    }
    const promise = (async () => {
      counters.bridge_calls += 1;
      const value = await bridge({ mode: 'fixture', record_id: definition.record_id });
      if (value?.manifest?.id !== id || value?.manifest?.artificial !== true || !Array.isArray(value.fragments)) throw problem('fixture_integrity_failed', 502);
      if (Buffer.byteLength(JSON.stringify(value)) > 4 * 1024 * 1024) throw problem('replay_response_limit', 413);
      cache.delete(key);
      if (cache.size >= 2) cache.delete(cache.keys().next().value);
      cache.set(key, { created: now(), value });
      return value;
    })();
    pending = { key, promise };
    try { return structuredClone(await promise); } finally { pending = null; }
  }
  function developmentAuthority() {
    if (isolated) return { authorized: false, blockers: ['ISOLATED_FIXTURE_ONLY'] };
    const configured = process.env.ECG_REPLAY_AUTHORIZATION;
    if (!configured) return { authorized: false, blockers: ['DEVELOPMENT_REPLAY_AUTHORIZATION_MISSING', 'DEVELOPMENT_BUNDLE_IDENTIFICATION_REQUIRED'],
      zip_configured: Boolean(process.env.ECG_MITBIH_ZIP_PATH) };
    try {
      // Local operator configuration, never a browser path. Read only the grant.
      const stat = fs.lstatSync(configured);
      if (!stat.isFile() || stat.isSymbolicLink() || stat.size > 65536) throw new Error();
      const grant = JSON.parse(fs.readFileSync(configured, 'utf8'));
      if (grant.approved !== true || grant.operation !== 'replay_development' || grant.build_sha256 !== BUILD_SHA
          || !grant.author || !grant.authorization_id || !Number.isFinite(Date.parse(grant.expires_at))
          || Date.parse(grant.expires_at) <= now() || !Array.isArray(grant.records) || !grant.records.length
          || grant.records.some(row => !DEVELOPMENT_RECORDS[row.split]?.has(row.record_id)
            || !Number.isSafeInteger(row.start_tick) || !Number.isSafeInteger(row.end_tick)
            || row.start_tick < 0 || row.end_tick <= row.start_tick)) throw new Error();
      return { authorized: true, grant, authorization_hash: sha256(canonical(grant)) };
    } catch { return { authorized: false, blockers: ['DEVELOPMENT_REPLAY_AUTHORIZATION_INVALID'] }; }
  }
  function developmentCatalog() {
    const authority = developmentAuthority();
    return { kind: 'development', authorized: authority.authorized, blockers: authority.blockers || [],
      records: authority.authorized ? authority.grant.records : [],
      message: authority.authorized ? 'Lectura de desarrollo delimitada por la autorización local; no autoriza inferencia.'
        : 'MIT-BIH real requiere autorización de lectura y el bundle de desarrollo identificado de #125. El ZIP por sí solo no autoriza acceso.',
      configuration: { authorization: 'ECG_REPLAY_AUTHORIZATION', original_zip: 'ECG_MITBIH_ZIP_PATH',
        adapter: 'mitbih_replay_adapter/1.0.0', zip_configured: Boolean(process.env.ECG_MITBIH_ZIP_PATH) } };
  }
  async function development(recordId, input) {
    const authority = developmentAuthority();
    if (!authority.authorized) throw problem('development_replay_not_authorized', 403);
    if (!/^[0-9]{3}$/.test(recordId) || !input || Object.keys(input).some(k => !['split', 'start_tick', 'count'].includes(k))
        || !authority.grant.records.some(row => row.record_id === recordId && row.split === input.split
          && input.start_tick >= row.start_tick && input.start_tick + input.count <= row.end_tick)
        || !Number.isSafeInteger(input.start_tick) || input.start_tick < 0
        || !Number.isSafeInteger(input.count) || input.count < 1 || input.count > 9000
        || !Number.isSafeInteger(input.start_tick + input.count)) throw problem('development_scope_rejected', 403);
    // No cached private amplitudes. #125 independently denies reserved-test IDs.
    if (pending) throw problem('replay_busy', 429);
    const promise = bridge({ mode: 'development', record_id: recordId, ...input, authorization: authority.grant });
    pending = { key: `development:${authority.authorization_hash}:${recordId}`, promise };
    try {
      const value = await promise;
      if (developmentAuthority().authorization_hash !== authority.authorization_hash) throw problem('development_authorization_changed', 403);
      return value;
    } finally { pending = null; }
  }
  function capabilities() {
    return { contract_version: CONTRACT, service_version: 'issue142/1.0.0', status: 'operational', isolated,
      models: [FIXTURE_MODEL, FCN_MODEL], examples_available: true,
      reference_adapter: { environment_available: fs.existsSync(path.join(repoRoot, '.venv-ritmos/bin/python')),
        requirement: 'Entorno .venv-ritmos con NumPy; no carga modelos al arrancar.' },
      phase_c: 'NOT_PERFORMED / PENDING_SPECIFIC_GO', development: developmentCatalog(),
      limits: { max_request_bytes: 4194304, reference_samples: 3600, cache_entries: 2,
        cache_ttl_ms: 60000, fixture_bridge_timeout_ms: 20000, max_parallel_bridge: 1 } };
  }
  async function infer(request) {
    if (!request || typeof request.request_id !== 'string' || !request.request_id || request.request_id.length > 256
        || !Number.isSafeInteger(request.generation) || request.generation < 0) throw problem('invalid_request_identity');
    const model = [FIXTURE_MODEL, FCN_MODEL].find(item => item.id === request.model_id);
    if (!model) throw problem('unknown_model', 404);
    const w = request.window;
    if (!w || w.contract_version !== CONTRACT || BINDING.some(key => w[key] == null)
        || !Number.isSafeInteger(w.start_tick) || !Number.isSafeInteger(w.end_tick) || w.start_tick >= w.end_tick
        || BINDING.filter(k => !['start_tick', 'end_tick'].includes(k)).some(k => typeof w[k] !== 'string' || !w[k])
        || !w.timebase || !Number.isFinite(w.timebase.ticks_per_second) || w.timebase.ticks_per_second <= 0) throw problem('invalid_window_contract');
    const binding = Object.fromEntries(BINDING.map(key => [key, w[key]]));
    const modelRef = `${model.id}/${model.version}/sha256:${model.hash}`;
    const response = (status, reason, detail, label = null) => ({
      contract_version: CONTRACT, request_id: request.request_id, generation: request.generation,
      model_id: model.id, model_version: model.version, model_hash: model.hash, binding,
      result: { contract_version: CONTRACT, result_id: `result:${sha256(canonical([request.request_id, request.generation, modelRef, binding]))}`,
        execution_id: w.execution_id, window_ref: w.window_id, source_ref: w.source_ref,
        signal_epoch_id: w.signal_epoch_id, clock_id: w.clock_id, channel_ref: w.channel_ref,
        interval: { start_tick: w.start_tick, end_tick: w.end_tick, ticks_per_second: w.timebase.ticks_per_second },
        start_tick: w.start_tick, end_tick: w.end_tick, decision_time: w.decision_time,
        model_ref: modelRef, preparation_ref: model.kind === 'fixture' ? 'issue142_fixture_identity_projection/1.0.0' : null,
        representation_ref: model.kind === 'fixture' ? 'issue142_fixture_sequence/1.0.0' : null,
        technical_quality: w.technical_quality, status, reason_code: reason, detail_code: detail,
        predicted_class: label, scores: null, technical_label: label, result_kind: model.kind === 'fixture' ? 'technical_example' : 'model' }
    });
    if (w.temporal_policy_ref !== TEMPORAL_POLICY || w.window_policy?.temporal_policy_ref !== TEMPORAL_POLICY
        || w.window_policy?.clock_id !== w.clock_id || w.timebase.clock_id !== w.clock_id
        || w.window_policy?.signal_epoch_id !== w.signal_epoch_id || w.identity?.source_id !== w.source_ref
        || w.channel?.channel_id !== w.channel_ref) throw problem('window_identity_mismatch');
    const { ref, sha256: policyHash, ...policy } = w.window_policy;
    if (sha256(canonical(policy)) !== policyHash || ref !== w.window_policy_ref
        || ref !== `${policy.window_policy_id}/${policy.revision}/sha256:${policyHash}`) throw problem('window_policy_hash_mismatch');
    if (w.availability !== 'ready') {
      if (w.availability !== 'not_ready' || !REASONS.has(w.reason_code)) throw problem('invalid_window_availability');
      return response('unavailable', w.reason_code, 'input_not_ready');
    }
    if (w.channel.name !== 'MLII' || w.channel.unit !== 'mV' || w.channel.lead !== 'MLII'
        || w.identity.source_type !== 'annotated_reference') return response('unavailable', 'incompatible_input', 'adc_profile_not_authorized');
    if (!model.authorized) return response('unavailable', 'inference_error', 'model_not_authorized');
    const rid = w.identity.record_id;
    const source = `issue142-artificial-reference-v1/${rid}`;
    if (!['201', '202'].includes(rid) || w.source_ref !== source || w.signal_epoch_id !== `${source}/epoch/0`
        || w.clock_id !== `${source}/clock/source-index` || w.channel_ref !== 'MLII') throw problem('fixture_source_not_registered', 403);
    if (w.start_tick < 0 || w.start_tick % 3600 !== 0 || w.end_tick - w.start_tick !== 3600 || w.end_tick > 9000
        || w.timebase.ticks_per_second !== 360 || w.timebase.grid_origin_tick !== 0 || w.timebase.uniform_period_ticks !== 1
        || w.timebase.resolution_ticks !== 1 || w.timebase.timestamp_origin !== 'uniform_source_reconstructed'
        || w.decision_time !== w.end_tick || w.raw_sample_count !== 3600 || w.prepared_sample_count !== 3600
        || policy.duration_ticks !== 3600 || policy.stride_ticks !== 3600 || policy.grid_origin_tick !== 0
        || policy.ticks_per_second !== 360 || policy.first_decision_tick !== 3600
        || policy.context_before_ticks !== 0 || policy.context_after_ticks !== 0 || policy.warmup_ticks !== 0
        || policy.quality_policy_ref !== 'issue94_conservative_raw_window_v1'
        || w.preparation_ref != null || w.representation_ref != null
        || w.technical_quality?.status !== 'pass' || w.continuity_events?.length !== 0
        || !Array.isArray(w.X) || w.X.length !== 3600 || !Array.isArray(w.samples?.values)
        || w.samples.values.length !== 3600 || w.samples.time_ticks?.length !== 3600
        || w.samples.source_indices?.length !== 3600) throw problem('invalid_fixture_window');
    const bundle = await example(`reference-${rid}`);
    const descriptor = bundle.descriptor;
    if (w.raw_ref !== descriptor.raw_ref || canonical(w.provenance) !== canonical(descriptor.provenance)
        || canonical(w.channel) !== canonical(descriptor.channel)) throw problem('fixture_provenance_mismatch', 403);
    const contextKey = canonical({ identity: descriptor.identity, channel: descriptor.channel,
      timebase: descriptor.timebase, signal_epoch_id: descriptor.signal_epoch_id,
      representation: 'raw', processing_ref: null, continuity_policy_ref: 'reference_uniform_v1',
      nominal_sampling_rate_hz: 360, raw_ref: descriptor.raw_ref, provenance: descriptor.provenance });
    const expectedWindow = `window:${canonical([contextKey, w.start_tick, w.end_tick, TEMPORAL_POLICY])}`;
    if (w.window_id !== expectedWindow || canonical(w.identity) !== canonical(descriptor.identity)
        || w.raw_support_refs?.length !== 3600 || w.context_support_refs?.length !== 0) throw problem('fixture_support_mismatch', 403);
    const values = bundle.fragments.flatMap(fragment => fragment.signal.samples.values).slice(w.start_tick, w.end_tick);
    for (let i = 0; i < 3600; i += 1) {
      if (!Number.isFinite(w.X[i]) || w.X[i] !== values[i] || w.samples.values[i] !== values[i]
          || w.samples.time_ticks[i] !== w.start_tick + i || w.samples.source_indices[i] !== w.start_tick + i) throw problem('fixture_samples_mismatch', 403);
      if (w.raw_support_refs[i] !== canonical([source, w.signal_epoch_id, 'MLII', 'source_index', w.start_tick + i])) throw problem('fixture_support_mismatch', 403);
    }
    if (w.first_sample_ref !== w.raw_support_refs[0] || w.last_sample_ref !== w.raw_support_refs.at(-1)) throw problem('fixture_support_mismatch', 403);
    // The replaceable predictor receives only an owned amplitude vector. Never
    // annotations, expected, group, record identity or timestamps as features.
    const X = w.X.slice();
    const label = fixtureEngine(X);
    if (!FIXTURE_MODEL.class_order.includes(label)) throw problem('invalid_engine_output', 502);
    return response('available', null, 'artificial_rule_without_clinical_meaning', label);
  }
  return { capabilities, example, infer, developmentCatalog, development,
    examples: () => ({ examples: EXAMPLES }), diagnostics: () => ({ ...counters, cache_entries: cache.size }),
    clearCache: () => cache.clear() };
}
module.exports = { createResearchService, runBridge, adcExample, EXAMPLES, problem, BINDING, DEVELOPMENT_RECORDS };
