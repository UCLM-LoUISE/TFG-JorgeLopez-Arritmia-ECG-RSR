const fs = require('node:fs');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { readReplayAuthority } = require('./replayAuthorization');
const { createFcnExecutor } = require('./fcnExecutor');
const { createOwnModelExecutor } = require('./ownModelExecutor');
const { createOwnModelV2Executor } = require('./ownModelV2Executor');
const { createOwnModelV3Executor, ID: OWN_V3_ID, SERVICE: OWN_V3_SERVICE } = require('./ownModelV3Executor');
const { validateV3Output } = require('./ownV3InferenceValidation');
const v3Temporal=require('./v3TemporalPolicy');
const v3Context=require('./v3ContextPolicy');
const { validateOwnOutput } = require('./ownInferenceValidation');
const { createEquivalenceCoordinator } = require('./equivalenceCoordinator');
const { CONTRACT, TEMPORAL_POLICY, FIXTURE_MODEL, FCN_MODEL, canonical, sha256, predictFixture } = require('./artifactRegistry');

const EXAMPLES = Object.freeze([
  { id: 'reference-201', label: 'Referencia artificial A · MLII/mV', description: '25 s: dos ventanas completas y una cola incompleta. Referencias ficticias separadas del resultado técnico.', kind: 'reference', profile: 'MLII/mV/360 Hz', record_id: '201' },
  { id: 'reference-202', label: 'Referencia artificial B · reloj independiente', description: '25 s: otro origen y reloj; permite comprobar que los resultados no se mezclan entre registros.', kind: 'reference', profile: 'MLII/mV/360 Hz', record_id: '202' },
  { id: 'adc-pulse', label: 'Captura artificial · picos periódicos', description: '25 s de picos gaussianos fabricados cada 800 ms; permite probar FC experimental sin ECG clínico.', kind: 'capture', profile: 'A0/ADC_count' },
  { id: 'adc-clean', label: 'Captura artificial · ADC', description: '25 s de cuentas ADC con reloj original. Reproducción visual y abstención de clasificación.', kind: 'capture', profile: 'A0/ADC_count' },
  { id: 'adc-gap', label: 'Captura artificial · hueco temporal', description: 'Faltan diez muestras desde el segundo 10. El hueco se conserva, sin interpolación.', kind: 'capture', profile: 'A0/ADC_count' },
  { id: 'adc-no-clock', label: 'Captura artificial · sin reloj acreditado', description: 'CSV sin marcas originales: se puede visualizar, pero no acredita ventanas analíticas.', kind: 'capture', profile: 'A0/ADC_count' }
]);
const BINDING = ['execution_id', 'window_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref',
  'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'];
const REASONS = new Set(['warming_up', 'insufficient_data', 'gap', 'invalid_data', 'incompatible_input', 'source_changed', 'reset', 'inference_error']);
const PROTOCOL_FAILURES = new Set(['invalid_request_identity', 'invalid_window_contract',
  'window_identity_mismatch', 'window_policy_hash_mismatch', 'invalid_window_availability',
  'invalid_model_window', 'model_samples_mismatch', 'model_support_mismatch', 'model_provenance_mismatch']);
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
    const value = id === 'adc-pulse' ? 500 + 200 * Math.exp(-(((i % 160 - 60) / 4) ** 2)) : 512 + (i % 80) - 40;
    rows.push(`ARTIFICIAL_DEVICE,ARTIFICIAL_CAPTURE,,artificial-v1,A0,unknown,${i},${id === 'adc-no-clock' ? '' : i * 5},200,${value}`);
  }
  const csv = `${header}\n${rows.join('\n')}\n`;
  return { kind: 'capture', csv, manifest: { id, label: EXAMPLES.find(example => example.id === id)?.label,
    dataset: 'issue142-artificial-capture-v1',
    version: '1.0.0', artificial: true, clinical_data: false, sample_count: rows.length,
    csv_sha256: sha256(csv), generation: id === 'adc-pulse' ? 'value=500+200*exp(-((i%160-60)/4)^2); clock=i*5ms; fabricated 800ms periods' : 'value=512+(i%80)-40; original clock=i*5ms (unless missing/gap fixture)',
    annotation_notice: 'Sin referencia clínica ni clasificación ADC habilitada.' } };
}

function runBridge(repoRoot, request, { timeoutMs = 20000, signal } = {}) {
  if (signal?.aborted) throw problem('replay_cancelled', 499);
  const python = path.join(repoRoot, '.venv-ritmos/bin/python');
  if (!fs.existsSync(python)) throw problem('python_environment_unavailable', 503);
  return new Promise((resolve, reject) => {
    const child = spawn(python, ['-B', '-m', 'rhythm.web_replay_bridge'], {
      cwd: repoRoot, stdio: ['pipe', 'pipe', 'pipe'],
      env: { ...process.env, PYTHONPATH: path.join(repoRoot, 'ml/src'),
        PYTHONDONTWRITEBYTECODE: '1', OMP_NUM_THREADS: '4', OPENBLAS_NUM_THREADS: '4' }
    });
    let output = '', done = false;
    const finish = (error, result) => { if (done) return; done = true; clearTimeout(timer); signal?.removeEventListener('abort', abort); error ? reject(error) : resolve(result); };
    const abort = () => { child.kill('SIGKILL'); finish(problem('replay_cancelled', 499)); };
    const timer = setTimeout(() => { child.kill('SIGKILL'); finish(problem('replay_timeout', 504)); }, timeoutMs);
    signal?.addEventListener('abort', abort, { once: true });
    if (signal?.aborted) abort();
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
  bridge = (request, options) => runBridge(repoRoot, request, options), fixtureEngine = predictFixture,
  fcnExecutor = null, ownExecutor = null, ownV2Executor = null, ownV3Executor = null, equivalenceOptions = {} } = {}) {
  if (!repoRoot) throw new TypeError('repoRoot required');
  const executor = fcnExecutor || createFcnExecutor({ repoRoot, fixtureOnly: isolated });
  const own = ownExecutor || createOwnModelExecutor({repoRoot, isolated});
  const ownV2 = ownV2Executor || createOwnModelV2Executor({repoRoot, isolated});
  const ownV3 = ownV3Executor || createOwnModelV3Executor({repoRoot, isolated});
  const ownExecutors = [own,ownV2,ownV3];
  const comparison = createEquivalenceCoordinator({ repoRoot, realExecutor: executor,
    developmentSource: (...args) => development(...args), now, ...equivalenceOptions });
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
    return readReplayAuthority({ repoRoot, isolated, now });
  }
  function developmentCatalog() {
    const authority = developmentAuthority();
    return { kind: 'development', authorized: authority.authorized, blockers: authority.blockers || [],
      records: authority.authorized ? authority.grant.records.map(row => ({ record_id: row.record_id,
        split: row.split, start_tick: row.start_tick, end_tick: row.visible_end_tick,
        auxiliary_context: { start_tick: row.visible_end_tick, end_tick: row.end_tick, purpose: row.auxiliary_purpose } })) : [],
      expires_at: authority.authorized ? authority.grant.expires_at : null,
      message: authority.authorized ? 'Lectura de desarrollo delimitada: primeros 20 s. No autoriza inferencia.'
        : 'MIT-BIH real necesita un permiso local vigente de lectura para 100 y 203 y el bundle identificado de #125.',
      configuration: { authorization: 'ECG_REPLAY_AUTHORIZATION',
        default_authorization: 'private/issue142/replay_development_authorization.json',
        adapter: 'mitbih_replay_adapter/1.0.0' } };
  }
  async function development(recordId, input, { signal } = {}) {
    const authority = developmentAuthority();
    if (!authority.authorized) throw problem('development_replay_not_authorized', 403);
    const row = authority.grant.records.find(entry => entry.record_id === recordId && entry.split === input?.split);
    // Only the complete approved prefix is exposed; pagination is not a grant.
    if (!row || !input || Object.keys(input).some(k => !['split', 'start_tick', 'count'].includes(k))
        || input.start_tick !== 0 || input.count !== 7200) throw problem('development_scope_rejected', 403);
    if (signal?.aborted) throw problem('replay_cancelled', 499);
    if (pending) throw problem('replay_busy', 429);
    const promise = bridge({ mode: 'development', record_id: recordId, ...input,
      count: row.end_tick, authorization: authority.grant }, { signal });
    pending = { key: `development:${authority.authorization_hash}:${recordId}`, promise };
    try {
      const value = await promise;
      if (signal?.aborted) throw problem('replay_cancelled', 499);
      if (developmentAuthority().authorization_hash !== authority.authorization_hash) throw problem('development_authorization_changed', 403);
      return value;
    } finally { pending = null; }
  }
  function capabilities() {
    return { contract_version: CONTRACT, service_version: OWN_V3_SERVICE, status: 'operational', isolated, default_model_id: OWN_V3_ID,
      models: [FIXTURE_MODEL, { ...FCN_MODEL, ...executor.capabilities(), kind: 'real' }, ...comparison.models(), ...ownExecutors.map(item=>item.capabilities())], examples_available: true,
      replay_read_review: process.env.ECG_REPLAY_READ_REVIEW === 'true',
      reference_adapter: { environment_available: fs.existsSync(path.join(repoRoot, '.venv-ritmos/bin/python')),
        requirement: 'Entorno .venv-ritmos con NumPy; no carga modelos al arrancar.' },
      phase_c: 'NOT_PERFORMED / BLOCKED_MANIFEST_AND_TEMPORAL_POLICY', development: developmentCatalog(),
      limits: { max_request_bytes: 4194304, reference_samples: 3600, cache_entries: 2,
        cache_ttl_ms: 60000, fixture_bridge_timeout_ms: 20000, max_parallel_bridge: 1 } };
  }
  async function loadModel(request, { signal } = {}) {
    if (!request || Object.keys(request).length !== 1) throw problem('invalid_model_load_request', 400);
    const selectedOwn=ownExecutors.find(item=>item.capabilities().id===request.model_id);
    if (selectedOwn) {
      await selectedOwn.load({signal});
      return {model:selectedOwn.capabilities()};
    }
    const selected = comparison.executorFor(request.model_id);
    if (!selected?.capabilities().authorized) throw problem('model_not_authorized', 403);
    comparison.requireActive(request.model_id);
    await selected.load({ signal });
    return comparison.snapshot();
  }
  async function infer(request, options = {}) {
    try { return await inferWindow(request, options); }
    catch (error) {
      const selected = comparison.executorFor(request?.model_id);
      if (selected && PROTOCOL_FAILURES.has(error.code) && selected.capabilities().campaign_status !== 'BUSY')
        selected.stopForProtocolError?.(error.code);
      throw error;
    }
  }
  async function inferWindow(request, { signal } = {}) {
    if (signal?.aborted) throw problem('inference_cancelled', 499);
    if (!request || typeof request.request_id !== 'string' || !request.request_id || request.request_id.length > 256
        || !Number.isSafeInteger(request.generation) || request.generation < 0) throw problem('invalid_request_identity');
    const model = [FIXTURE_MODEL, FCN_MODEL, ...comparison.models(), ...ownExecutors.map(item=>item.capabilities())].find(item => item.id === request.model_id);
    if (!model) throw problem('unknown_model', 404);
    const w = request.window;
    if (!w || w.contract_version !== CONTRACT || BINDING.some(key => w[key] == null)
        || !Number.isSafeInteger(w.start_tick) || !Number.isSafeInteger(w.end_tick) || w.start_tick >= w.end_tick
        || BINDING.filter(k => !['start_tick', 'end_tick'].includes(k)).some(k => typeof w[k] !== 'string' || !w[k])
        || !w.timebase || !Number.isFinite(w.timebase.ticks_per_second) || w.timebase.ticks_per_second <= 0) throw problem('invalid_window_contract');
    const binding = Object.fromEntries(BINDING.map(key => [key, w[key]]));
    const modelRef = `${model.id}/${model.version}/sha256:${model.hash}`;
    const versionedOwn = ['own-nafib-multiscale-v2',OWN_V3_ID].includes(model.id);
    const decisionIdentity = versionedOwn ? {
      decision_policy_id:model.decision_policy_id,decision_policy_sha256:model.decision_policy_sha256,
      service_revision:model.service_revision,preparation_sha256:model.preparation_sha256,
      ...(model.id===OWN_V3_ID?{ensemble_sha256:model.ensemble_sha256,manifest_sha256:model.manifest_sha256,session_id:request.session_id}:{})} : {};
    if (versionedOwn && Object.entries(decisionIdentity).some(([key,value])=>request[key]!==value))
      throw problem('own_decision_identity_mismatch',403);
    const temporalIdentity=model.id===OWN_V3_ID?{temporal_policy_ref:w.temporal_policy_ref,
      ...(v3Context.hasProfile(w)?Object.fromEntries(v3Context.PROFILE_KEYS.map(key=>[key,w[key]])): {})}:{};
    const response = (status, reason, detail, label = null) => ({
      contract_version: CONTRACT, request_id: request.request_id, generation: request.generation,
      model_id: model.id, model_version: model.version, model_hash: model.hash, ...decisionIdentity, ...temporalIdentity, binding,
      result: { contract_version: CONTRACT, ...decisionIdentity, ...temporalIdentity, result_id: `result:${sha256(canonical([request.request_id, request.generation, modelRef, binding, decisionIdentity]))}`,
        execution_id: w.execution_id, window_ref: w.window_id, source_ref: w.source_ref,
        signal_epoch_id: w.signal_epoch_id, clock_id: w.clock_id, channel_ref: w.channel_ref,
        interval: { start_tick: w.start_tick, end_tick: w.end_tick, ticks_per_second: w.timebase.ticks_per_second },
        start_tick: w.start_tick, end_tick: w.end_tick, decision_time: w.decision_time,
        model_ref: modelRef, preparation_ref: model.kind === 'fixture' ? 'issue142_fixture_identity_projection/1.0.0' : null,
        representation_ref: model.kind === 'fixture' ? 'issue142_fixture_sequence/1.0.0' : null,
        technical_quality: w.technical_quality, status, reason_code: reason, detail_code: detail,
        predicted_class: label, scores: null, technical_label: label, result_kind: model.kind === 'fixture' ? 'technical_example' : 'model' }
    });
    if ((model.id===OWN_V3_ID?false:w.temporal_policy_ref !== TEMPORAL_POLICY || w.window_policy?.temporal_policy_ref !== TEMPORAL_POLICY)
        || w.window_policy?.clock_id !== w.clock_id || w.timebase.clock_id !== w.clock_id
        || w.window_policy?.signal_epoch_id !== w.signal_epoch_id || w.identity?.source_id !== w.source_ref
        || w.channel?.channel_id !== w.channel_ref) throw problem('window_identity_mismatch');
    const { ref, sha256: policyHash, ...policy } = w.window_policy;
    if (sha256(canonical(policy)) !== policyHash || ref !== w.window_policy_ref
        || ref !== `${policy.window_policy_id}/${policy.revision}/sha256:${policyHash}`) throw problem('window_policy_hash_mismatch');
    if(model.id===OWN_V3_ID && (typeof request.session_id!=='string'||!(/^[a-f0-9]{32}$/).test(request.session_id)))throw problem('own_v3_session_required',403);
    if(model.id===OWN_V3_ID){
      const supported=model.temporal_policy_sources?.[w.identity?.source_type]||[v3Temporal.contract.default_ref];
      if(Object.hasOwn(request,'temporal_policy_ref')&&request.temporal_policy_ref!==w.temporal_policy_ref)throw problem('own_v3_temporal_window_invalid',403);
      v3Context.validateTemporalWindow(w,{supportedRefs:supported});
      const hasContext=v3Context.hasProfile(w)||v3Context.hasProfile(request)||v3Context.policyFor(w.temporal_policy_ref).context_seconds!==10;
      if(hasContext){
        if(!model.context_profiles?.some(p=>p.ref===w.temporal_policy_ref))throw problem('own_v3_context_profile_unsupported',403);
        v3Context.validateProfile(w,model,{required:true});
        if(v3Context.PROFILE_KEYS.some(key=>request[key]!==w[key]))throw problem('own_v3_context_profile_binding',403);
        v3Context.validateSource(w);
      }
      if(model.session?.session_id===request.session_id)v3Context.bindTemporalScope(model.session.scope,w);
    }
    if (w.availability !== 'ready') {
      if (w.availability !== 'not_ready' || !REASONS.has(w.reason_code)) throw problem('invalid_window_availability');
      return response('unavailable', w.reason_code, 'input_not_ready');
    }
    if (model.kind === 'own_experimental') {
      if (!model.authorized) return response('unavailable', 'inference_error', 'model_not_authorized');
      if (model.load_allowed === false && model.state?.startsWith('OWN_V2_BUDGET_'))
        return response('unavailable', 'inference_error', model.state);
      if (!model.loaded) return response('unavailable', 'inference_error', 'own_explicit_load_required');
      const native = w.identity?.source_type === 'annotated_reference';
      if (native && !Object.values(DEVELOPMENT_RECORDS).some(records => records.has(w.identity.record_id))) throw problem('own_reserved_or_excluded_record',403);
      if (!native && !['capture_replay','live'].includes(w.identity?.source_type)) throw problem('own_source_profile',403);
      const durationSeconds=model.id===OWN_V3_ID?v3Context.policyFor(w.temporal_policy_ref).context_seconds:10;
      const endAligned=model.id===OWN_V3_ID&&durationSeconds!==10;
      if (w.decision_time !== w.end_tick || w.end_tick - w.start_tick !== durationSeconds * w.timebase.ticks_per_second ||
          policy.duration_ticks !== w.end_tick - w.start_tick || (model.id!==OWN_V3_ID&&policy.stride_ticks !== policy.duration_ticks) ||
          policy.ticks_per_second !== w.timebase.ticks_per_second || !Number.isSafeInteger(policy.grid_origin_tick) ||
          policy.first_decision_tick !== policy.grid_origin_tick + (endAligned?Math.ceil(policy.duration_ticks/policy.stride_ticks)*policy.stride_ticks:policy.duration_ticks) ||
          policy.context_before_ticks !== 0 || policy.context_after_ticks !== 0 || policy.warmup_ticks !== 0 ||
          policy.grid_origin_tick !== w.timebase.grid_origin_tick || ((endAligned?w.end_tick:w.start_tick) - policy.grid_origin_tick) % (model.id===OWN_V3_ID?policy.stride_ticks:policy.duration_ticks) !== 0 ||
          w.technical_quality?.status !== 'pass' || w.continuity_events?.length !== 0 ||
          w.preparation_ref !== null || w.representation_ref !== null || !Array.isArray(w.X) || w.X.length < 2 || w.X.length > 12000 ||
          canonical(w.X) !== canonical(w.samples?.values) || w.raw_sample_count !== w.X.length ||
          w.samples?.time_ticks?.length !== w.X.length || w.samples?.source_indices?.length !== w.X.length)
        throw problem('own_raw_projection_mismatch',403);
      const {annotations:_annotations,expected:_expected,...original} = w;
      const selectedOwn=ownExecutors.find(item=>item.capabilities().id===model.id);
      const candidate = await selectedOwn.execute(original,{signal,session_id:request.session_id});
      const output = model.id===OWN_V3_ID?validateV3Output(candidate,model,w,request.session_id):validateOwnOutput(candidate,model,w);
      if (output.status === 'UNAVAILABLE') {
        const reason = output.reason === 'left_context_missing' ? 'warming_up' :
          ['time_gap','index_gap','left_context_discontinuous','right_edge_unsupported'].includes(output.reason) ? 'gap' : 'invalid_data';
        const unavailable=response('unavailable',reason,output.reason);
        if(model.id===OWN_V3_ID)unavailable.result.execution_evidence=output;
        return unavailable;
      }
      const envelope = response('available',null,'own_experimental_inference',output.predicted_class);
      envelope.result.scores = output.scores;
      envelope.result.preparation_ref = output.preparation_ref||model.preparation_ref;
      envelope.result.representation_ref = `own_sequence/derived360Hz/${durationSeconds*360}/float32`;
      envelope.result.technical_label = null;
      envelope.result.execution_evidence = output;
      envelope.result.clinical_confidence = false;
      return envelope;
    }
    if (w.channel.name !== 'MLII' || w.channel.unit !== 'mV' || w.channel.lead !== 'MLII'
        || w.identity.source_type !== 'annotated_reference') return response('unavailable', 'incompatible_input', 'adc_profile_not_authorized');
    if (w.start_tick < 0 || w.start_tick % 3600 !== 0 || w.end_tick - w.start_tick !== 3600 || w.end_tick > (model.kind !== 'fixture' ? 7200 : 9000)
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
        || w.samples.source_indices?.length !== 3600) throw problem(model.kind !== 'fixture' ? 'invalid_model_window' : 'invalid_fixture_window');
    if (model.kind !== 'fixture') {
      const capabilities = comparison.executorFor(model.id)?.capabilities();
      if (!capabilities?.authorized) return response('unavailable', 'inference_error', 'model_not_authorized');
      for (let i = 0; i < 3600; i += 1) {
        if (!Number.isFinite(w.X[i]) || w.X[i] !== w.samples.values[i]
            || w.samples.time_ticks[i] !== w.start_tick + i || w.samples.source_indices[i] !== w.start_tick + i) throw problem('model_samples_mismatch', 403);
        if (w.raw_support_refs?.[i] !== canonical([w.source_ref, w.signal_epoch_id, 'MLII', 'source_index', w.start_tick + i])) throw problem('model_support_mismatch', 403);
      }
      if (w.raw_support_refs?.length !== 3600 || w.context_support_refs?.length !== 0
          || w.first_sample_ref !== w.raw_support_refs[0] || w.last_sample_ref !== w.raw_support_refs.at(-1)) throw problem('model_support_mismatch', 403);
      const contextKey = canonical({ identity: w.identity, channel: w.channel,
        timebase: w.timebase, signal_epoch_id: w.signal_epoch_id, representation: 'raw', processing_ref: null,
        continuity_policy_ref: 'reference_uniform_v1', nominal_sampling_rate_hz: 360, raw_ref: w.raw_ref, provenance: w.provenance });
      if (w.window_id !== `window:${canonical([contextKey, w.start_tick, w.end_tick, TEMPORAL_POLICY])}`) throw problem('model_provenance_mismatch', 403);
      // Loading is deliberately separate: Replay, catalogs and this endpoint
      // cannot deserialize weights as a side effect of viewing a source.
      const output = await comparison.executeWeb({ model_id: model.id,
        profile: { channel: w.channel.name, unit: w.channel.unit, fs_hz: w.timebase.ticks_per_second,
          shape: [1,3600,1], class_order: ['N','AFIB'] }, window_id: w.window_id, record_id: w.identity.record_id,
        split: ({ '100': 'train', '203': 'validation' })[w.identity.record_id], source_ref: w.source_ref, clock_id: w.clock_id,
        signal_epoch_id: w.signal_epoch_id, start_tick: w.start_tick, end_tick: w.end_tick, X: w.X,
        time_ticks: w.samples.time_ticks, source_indices: w.samples.source_indices
      }, { signal });
      const envelope = response('available', null, output.reused ? 'conserved_comparison_result' : 'authorized_bounded_comparison', output.predicted_class);
      envelope.result.scores = output.scores;
      envelope.result.display_notice = output.reused ? 'Resultado conservado de la comprobación' : null;
      envelope.result.preparation_ref = `train_global_zscore_v1/sha256:${model.transform_sha256}`;
      envelope.result.representation_ref = 'sequence/MLII/mV/360Hz/3600/float32';
      envelope.result.technical_label = null;
      envelope.result.execution_evidence = output;
      envelope.result.result_kind = model.kind === 'fixture_fcn' ? 'artificial_fcn' : 'model';
      return envelope;
    }
    if (!model.authorized) return response('unavailable', 'inference_error', 'model_not_authorized');
    const rid = w.identity.record_id;
    const source = `issue142-artificial-reference-v1/${rid}`;
    if (!['201', '202'].includes(rid) || w.source_ref !== source || w.signal_epoch_id !== `${source}/epoch/0`
        || w.clock_id !== `${source}/clock/source-index` || w.channel_ref !== 'MLII') throw problem('fixture_source_not_registered', 403);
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
    async startSession(request,{signal}={}){
      if(!request||request.model_id!==OWN_V3_ID||Object.keys(request).some(key=>!['model_id','scope'].includes(key)))throw problem('own_v3_session_request',400);
      const session=await ownV3.startSession(request.scope,{signal});return{model:ownV3.capabilities(),session};
    },
    async stopSession(request){
      if(!request||request.model_id!==OWN_V3_ID||Object.keys(request).some(key=>!['model_id','session_id','reason'].includes(key))||(request.reason!==undefined&&(typeof request.reason!=='string'||request.reason.length>120)))throw problem('own_v3_session_request',400);
      const session=await ownV3.stopSession(request.session_id);return{model:ownV3.capabilities(),session};
    },
    loadModel, comparisonStatus: comparison.snapshot, startComparison: comparison.start,
    runOfflineComparison: comparison.offline, stopComparison: comparison.stop,
    close: () => { executor.close(); comparison.close(); own.close(); ownV2.close(); ownV3.close(); },
    examples: () => ({ examples: EXAMPLES }), diagnostics: () => ({ ...counters, cache_entries: cache.size }),
    clearCache: () => cache.clear() };
}
module.exports = { createResearchService, runBridge, adcExample, EXAMPLES, problem, BINDING, DEVELOPMENT_RECORDS };
