import { canonicalJson, sha256Hex } from "./analyticalIdentity.js";
import { ANALYTICAL_CONTRACT_VERSION } from "./analyticalConsumer.js";
import { requestResearchJson } from "./apiConfig.js";
import { temporalPolicy, temporalPolicyAllowed, eligibleTemporalWindows, contextProfile, CONTEXT_BINDING_FIELDS, V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';
import { OWN_V3_ID, OWN_V3_IDENTITY_FIELDS, validateOwnV3Response, v3SessionScope, windowMatchesV3Session, validV3TemporalWindow, v3EofTailMatchesScope } from './ownV3Contract.js';
import { createReferenceEvidence } from './referenceComparison.js';

export const INFERENCE_LIMITS = Object.freeze({ queue: 8, history: 30, timeoutMs: 8000 });
const BINDING_FIELDS = ["execution_id", "window_id", "source_ref", "signal_epoch_id", "clock_id", "channel_ref",
  "start_tick", "end_tick", "window_policy_ref", "temporal_policy_ref"];
// Numeric sanity across JSON/FP32 softmax only. It is NOT the equivalence
// tolerance: the campaign still requires atol=0 and rtol=0 between routes.
export const SCORE_CONSISTENCY_TOLERANCE = 1e-6;
const HASH = /^[a-f0-9]{64}$/;
const isFcn = model => ["real", "fixture_fcn"].includes(model?.kind);
export const isOwnModelId = id => ['own-nafib-multiscale-v1','own-nafib-multiscale-v2',OWN_V3_ID].includes(id);
const isOwn = model => model?.kind === "own_experimental" && isOwnModelId(model.id);
const OWN_DECISION_FIELDS = ['decision_policy_id','decision_policy_sha256','service_revision','preparation_sha256'];
const MODEL_IDENTITY_FIELDS = ['id','version','hash','manifest_sha256','ensemble_sha256',...OWN_DECISION_FIELDS,'temporal_runtime_revision','temporal_runtime_sha256'];
const retainedContext = window => Object.fromEntries(CONTEXT_BINDING_FIELDS.filter(key => Object.hasOwn(window, key)).map(key => [key, window[key]]));
const decisionIdentity = model => model?.id === OWN_V3_ID
  ? Object.fromEntries(OWN_V3_IDENTITY_FIELDS.map(key=>[key,model[key]])) : model?.id === 'own-nafib-multiscale-v2'
  ? Object.fromEntries(OWN_DECISION_FIELDS.map(key=>[key,model[key]])) : {};
const finitePair = value => Array.isArray(value) && value.length === 2 && value.every(Number.isFinite);
const clone = (value) => JSON.parse(JSON.stringify(value));
const labels = new Map([["(N", "N"], ["(AFIB", "AFIB"], ["N", "N"], ["AFIB", "AFIB"]]);

// Annotation alignment is a sidecar. Neither this target nor annotations leave
// the browser on the predictor path, and they never change technical eligibility.
export function alignExpected(window, annotations) {
  const expected = alignExpectedLabel(window, annotations);
  const evidence = createReferenceEvidence(window, annotations);
  return evidence ? { ...expected, reference_evidence: evidence } : expected;
}

function alignExpectedLabel(window, annotations) {
  const absent = { expected_label: null, eligible: false, reason: "no_reference" };
  if (window.identity?.source_type !== "annotated_reference" || !annotations) return absent;
  if (annotations.source_id !== window.source_ref || annotations.signal_epoch_id !== window.signal_epoch_id ||
      annotations.clock_id !== window.clock_id || annotations.record_id !== window.identity.record_id ||
      !["rhythm", "RHYTHM"].includes(annotations.annotation_type) || !Array.isArray(annotations.intervals)) {
    return { ...absent, reason: "reference_identity_mismatch" };
  }
  let frontier = window.start_tick;
  const classes = new Set();
  for (const interval of annotations.intervals) {
    if (interval.end_tick <= window.start_tick || interval.start_tick >= window.end_tick) continue;
    const start = Math.max(window.start_tick, interval.start_tick), end = Math.min(window.end_tick, interval.end_tick);
    if (start !== frontier || !(end > start)) return { ...absent, reason: "incomplete_or_overlapping_reference" };
    frontier = end;
    classes.add(labels.get(interval.label) || (interval.label == null || ["UNKNOWN", "unknown", "?", "(UNK", ""].includes(interval.label) ? "unknown" : `outside_target:${interval.label}`));
  }
  if (frontier !== window.end_tick) return { ...absent, reason: "incomplete_reference" };
  if (classes.size > 1) return { ...absent, reason: "reference_transition" };
  if (classes.has("unknown")) return { ...absent, reason: "reference_unknown" };
  if ([...classes].some(label => label.startsWith("outside_target:"))) return { ...absent, reason: "outside_target" };
  return { expected_label: [...classes][0], eligible: window.availability === "ready", reason: window.reason_code,
    annotation_set_ref: annotations.annotation_set_id, purity: 1 };
}

export function windowBinding(window) {
  return Object.fromEntries(BINDING_FIELDS.map((key) => [key, window[key]]));
}

export function projectWindow(window) {
  // Explicit feature projection: X contains only original amplitudes. Keep
  // identity, clocks and support as envelope metadata for contract validation.
  const { annotations: _annotations, expected: _expected, ...metadata } = window;
  return clone({ ...metadata, X: window.availability === "ready" ? window.X : null });
}

export function validateInferenceResponse(response, request, model, fixedWindow = null) {
  if (!response || response.request_id !== request.request_id || response.generation !== request.generation ||
      response.model_id !== model.id || response.model_version !== model.version || response.model_hash !== model.hash ||
      !response.binding || BINDING_FIELDS.some((key) => response.binding[key] !== request.window[key])) return false;
  const result = response.result;
  if (!result || result.contract_version !== ANALYTICAL_CONTRACT_VERSION || typeof result.result_id !== "string" ||
      result.execution_id !== request.window.execution_id || result.window_ref !== request.window.window_id ||
      result.source_ref !== request.window.source_ref || result.signal_epoch_id !== request.window.signal_epoch_id ||
      result.clock_id !== request.window.clock_id || result.interval?.start_tick !== request.window.start_tick ||
      result.interval?.end_tick !== request.window.end_tick || result.decision_time !== request.window.decision_time ||
      result.model_ref !== `${model.id}/${model.version}/sha256:${model.hash}` ||
      !["available", "unavailable"].includes(result.status)) return false;
  if (model.id === 'own-nafib-multiscale-v2' && OWN_DECISION_FIELDS.some(key=>
    request[key]!==model[key] || response[key]!==model[key] || result[key]!==model[key])) return false;
  if (result.status === "unavailable" && (result.predicted_class !== null || result.scores !== null || result.technical_label != null || !result.reason_code)) return false;
  if (result.status === "available" && (request.window.availability !== "ready" || result.reason_code != null)) return false;
  // Technical fixture never supplies a clinical score or N/AFIB prediction.
  if (model.id === "fixture-v1" && (result.scores !== null ||
      (result.status === "available" && (!["FIXTURE_A", "FIXTURE_B"].includes(result.technical_label) ||
        result.predicted_class !== result.technical_label)))) return false;
  if (isFcn(model)) {
    if (result.technical_label !== null || result.result_kind !== (model.kind === "fixture_fcn" ? "artificial_fcn" : "model")) return false;
    if (result.status === "unavailable") return result.execution_evidence == null;
    const proof = result.execution_evidence, scores = result.scores, w = request.window;
    if (!["N", "AFIB"].includes(result.predicted_class) || !finitePair(scores) || scores.some(value => value < 0 || value > 1) ||
        Math.abs(scores[0] + scores[1] - 1) > SCORE_CONSISTENCY_TOLERANCE ||
        !proof || proof.status !== "COMPLETED" || proof.model_id !== model.id || proof.model_version !== model.version ||
        proof.checkpoint_sha256 !== model.hash || JSON.stringify(proof.class_order) !== '["N","AFIB"]' ||
        proof.predicted_class !== result.predicted_class || !finitePair(proof.scores) || proof.scores.some((value, index) => value !== scores[index]) ||
        !finitePair(proof.logits) || proof.predicted_class !== (proof.logits[1] > proof.logits[0] ? "AFIB" : "N") ||
        proof.route !== "web" || proof.device !== "cpu" || proof.precision !== "float32" || proof.batch !== 1 || proof.threads !== 4 ||
        proof.batchnorm_unchanged !== true || !proof.binding ||
        ["window_id", "source_ref", "signal_epoch_id", "clock_id", "start_tick", "end_tick"].some(key => proof.binding[key] !== w[key]) ||
        proof.binding.record_id !== w.identity?.record_id || !["train", "validation"].includes(proof.binding.split) ||
        !HASH.test(proof.binding.x_sha256 || "") || !HASH.test(proof.binding.tensor_sha256 || "") ||
        proof.tensor_sha256 !== proof.binding.tensor_sha256 || !HASH.test(proof.consumption_key || "") ||
        typeof proof.reused !== "boolean" || result.detail_code !== (proof.reused ? "conserved_comparison_result" : "authorized_bounded_comparison") ||
        !proof.equivalence || !["PENDING_PAIR", "PASS"].includes(proof.equivalence.status) ||
        proof.equivalence.window_id !== w.window_id || proof.equivalence.atol !== 0 || proof.equivalence.rtol !== 0 ||
        !["PENDING", "COMPLETED"].includes(proof.campaign_status)) return false;
    if (result.channel_ref !== w.channel_ref || result.interval.ticks_per_second !== w.timebase.ticks_per_second ||
        result.preparation_ref !== `train_global_zscore_v1/sha256:${model.transform_sha256}` ||
        result.representation_ref !== "sequence/MLII/mV/360Hz/3600/float32") return false;
    if (proof.equivalence.status === "PASS" && (proof.equivalence.max_scores_difference !== 0 || proof.equivalence.max_logits_difference !== 0 ||
        proof.equivalence.identities_match !== true || proof.equivalence.classes_match !== true ||
        proof.equivalence.routes?.offline !== "COMPLETED" || proof.equivalence.routes?.web !== "COMPLETED")) return false;
    if (fixedWindow && Object.keys(fixedWindow).some(key => proof.binding[key] !== fixedWindow[key])) return false;
    const peak = Math.max(...proof.logits), n = Math.exp(proof.logits[0] - peak), a = Math.exp(proof.logits[1] - peak);
    if (Math.abs(scores[1] - a / (n + a)) > SCORE_CONSISTENCY_TOLERANCE) return false;
  }
  if (model.id === OWN_V3_ID) return validateOwnV3Response(response, request, model);
  if (isOwn(model)) {
    if (result.technical_label !== null || result.result_kind !== 'model') return false;
    if (result.status === 'unavailable') return result.execution_evidence == null;
    const p=result.execution_evidence, w=request.window, scores=result.scores;
    if (!p || p.status !== 'COMPLETED' || p.model_id !== model.id || p.model_version !== model.version ||
      p.checkpoint_sha256 !== model.hash || p.manifest_sha256 !== model.manifest_sha256 ||
      p.campaign_id !== (model.id === 'own-nafib-multiscale-v2' ? 'own-nafib-20261030-v2' : 'own-nafib-20261030-v1') || !HASH.test(p.tensor_sha256 || '') ||
      !/^[a-f0-9]{32}$/.test(p.operation_id || '') || !finitePair(p.logits) || !finitePair(scores) ||
      scores.some(v=>v<0||v>1) || Math.abs(scores[0]+scores[1]-1)>SCORE_CONSISTENCY_TOLERANCE ||
      JSON.stringify(p.class_order)!=='["N","AFIB"]' || !finitePair(p.scores) || scores.some((v,i)=>v!==p.scores[i]) ||
      !['N','AFIB'].includes(p.predicted_class) || result.predicted_class!==p.predicted_class ||
      !p.binding || BINDING_FIELDS.some(k=>p.binding[k]!==w[k]) || p.route!=='web' || p.device!=='cpu' ||
      p.precision!=='float32' || p.threads!==4 || p.batch!==1 || p.model_state_unchanged!==true || p.clinical_confidence!==false || result.clinical_confidence!==false ||
      result.preparation_ref!==model.preparation_ref || p.preparation_ref!==model.preparation_ref ||
      p.preparation_sha256!==model.preparation_sha256 || result.representation_ref!=='own_sequence/derived360Hz/3600/float32' ||
      result.detail_code!=='own_experimental_inference' || p.preparation?.tensor_sha256!==p.tensor_sha256 ||
      p.preparation?.raw_preserved!==true || result.interval.ticks_per_second!==w.timebase.ticks_per_second ||
      result.channel_ref!==w.channel_ref) return false;
    if (model.id === 'own-nafib-multiscale-v1') {
      if (p.predicted_class !== (p.logits[1]>p.logits[0]?'AFIB':'N')) return false;
    } else {
      // The Python policy is the sole decision implementation. Validate its
      // certificate and identity; never apply a second browser threshold.
      const certificate=p.decision_certificate;
      if (OWN_DECISION_FIELDS.some(key=>p[key]!==model[key]) || !certificate ||
        certificate.rule!=='float64_logit_margin_strict_gt' || certificate.tie!=='N' ||
        certificate.predicted_class!==p.predicted_class || !Number.isFinite(certificate.margin) ||
        !Number.isFinite(certificate.delta) || certificate.delta!==model.decision_delta ||
        certificate.margin!==p.decision_margin || certificate.margin!==p.logits[1]-p.logits[0]) return false;
    }
    const peak=Math.max(...p.logits), n=Math.exp(p.logits[0]-peak), a=Math.exp(p.logits[1]-peak);
    if (Math.abs(scores[1]-a/(n+a))>SCORE_CONSISTENCY_TOLERANCE) return false;
  }
  return true;
}

export function recognizedExampleSources(example) {
  if (example?.manifest?.artificial !== true || example?.manifest?.clinical_data !== false) return new Set();
  if (example?.kind === "reference" && Array.isArray(example.fragments)) {
    return new Set(example.fragments.map((fragment) => fragment.signal?.identity?.source_id).filter(Boolean));
  }
  if (example?.kind === "capture" && typeof example.csv === "string") {
    return new Set([`local-csv-text:sha256:${sha256Hex(example.csv)}`]);
  }
  return new Set();
}

/** One request in flight, bounded FIFO/history. Cancellation is an optimization;
 * generation and full identity checks remain authoritative for late responses.
 * No retry loop, and no automatic fixture fallback from a blocked real model. */
export function createInferenceClient({ request = requestResearchJson, onChange = () => {}, onServiceError = () => {},
  onProtocolError = () => {}, onCampaignChange = () => {}, onModelStateChange = () => {}, now = Date.now,
  queueLimit = INFERENCE_LIMITS.queue, historyLimit = INFERENCE_LIMITS.history,
  timeoutMs = INFERENCE_LIMITS.timeoutMs } = {}) {
  let generation = 0, serial = 0, model = null, ready = false, disposed = false;
  let queue = [], results = [], active = null, dropped = 0, discardedHistory = 0, historyGeneration = 0;
  let exampleSources = new Set(), annotations = null, campaignContext = null;
  let v3Session = { status: 'IDLE', session: null, error: null, source_label: null }, v3Plan = null;
  let previousResults = [], eofTail = null, finishing = false, v3StopsPending = 0, v3RemoteStartsPending = 0, v3StopUnconfirmed = false;
  let v3CreationUnconfirmed = false;
  let v3Transition = Promise.resolve();
  const unconfirmedStops = new Map();
  const serializeV3 = work => {
    const operation = v3Transition.then(work, work);
    v3Transition = operation.catch(() => {});
    return operation;
  };
  const seen = new Set(), deliveredFrontiers = new Map();
  const snapshot = () => ({ generation, historyGeneration, results: [...results], pending: queue.length,
    inFlight: active ? 1 : 0, dropped, discardedHistory, limits: INFERENCE_LIMITS,
    v3Session: { ...v3Session }, v3StopPending: v3StopsPending > 0 || v3RemoteStartsPending > 0 && !['ARMED','STARTING','ACTIVE'].includes(v3Session.status), v3StopUnconfirmed, v3CreationUnconfirmed, previousResults: [...previousResults], eofTail });
  const publish = () => { if (!disposed) onChange(snapshot()); };
  function captureV3Observation() {
    return { generation, modelIdentity: canonicalJson(MODEL_IDENTITY_FIELDS.map(key => model?.[key] ?? null)),
      status: v3Session.status, sessionId: v3Session.session?.session_id ?? null };
  }
  function isV3ObservationCurrent(observation) {
    const current = captureV3Observation();
    return !disposed && observation && Object.keys(current).every(key => current[key] === observation[key]);
  }
  function reconcileV3Session(nextModel, observation) {
    if (!isV3ObservationCurrent(observation) || model?.id !== OWN_V3_ID || nextModel?.id !== OWN_V3_ID ||
        MODEL_IDENTITY_FIELDS.some(key => model[key] !== nextModel[key]) ||
        !['ARMED', 'STARTING', 'ACTIVE'].includes(v3Session.status)) return false;
    const residentLost = nextModel.loaded === false || nextModel.preparation_state === 'ERROR';
    // Before the start ACK the remote session may still describe an older run.
    // BUSY/available=false alone does not mean a healthy resident was lost.
    const sessionEnded = v3Session.status === 'ACTIVE' && Object.hasOwn(nextModel, 'session') &&
      (nextModel.session?.session_id !== v3Session.session?.session_id ||
        ['STOPPED', 'COMPLETED', 'CANCELLED', 'EXPIRED', 'ERROR'].includes(nextModel.session?.status));
    if (!residentLost && !sessionEnded) return false;
    // Invalidate before cancelling: late starts retain their compensating STOP,
    // while late window replies cannot append results or drain the old queue.
    generation += 1;
    active?.controller.abort(); active?.cancel?.(); active = null; queue = [];
    v3Plan = null; finishing = false; seen.clear(); deliveredFrontiers.clear();
    v3Session = { ...v3Session, status: 'STOPPED', session: null,
      error: residentLost ? 'Análisis interrumpido. Prepara el modelo e inicia una nueva sesión.'
        : 'La sesión ya no está activa en el servidor. Inicia una nueva sesión para continuar.' };
    // Keep accepted results/counters. Do not STOP a session owned by another tab.
    publish(); return true;
  }
  function retain(item) {
    results.push(item);
    if (results.length > historyLimit) { results.shift(); discardedHistory += 1; }
    publish();
  }
  function localResult(window, expected, detailCode) {
    return { binding: windowBinding(window), ...retainedContext(window), window: { ...windowBinding(window), ...retainedContext(window),
      ticks_per_second: window.timebase.ticks_per_second, availability: window.availability,
      reason_code: window.reason_code }, expected, model_id: model?.id || null,
      model_version: model?.version, session_id: v3Session.session?.session_id, ...decisionIdentity(model),
      result: { ...retainedContext(window), status: "unavailable", reason_code: window.reason_code || "incompatible_input",
        predicted_class: null, scores: null, technical_label: null, detail_code: detailCode, ...decisionIdentity(model) } };
  }
  async function stopRemoteSession(session, reason) {
    if (!session?.session_id) return;
    try { const reply = await request('/api/inference/session/stop', { method: 'POST', keepalive: true,
      body: JSON.stringify({ model_id: OWN_V3_ID, session_id: session.session_id, reason }) });
      if (reply?.session?.session_id !== session.session_id ||
          !['STOPPED','COMPLETED','CANCELLED'].includes(reply?.session?.status)) throw new Error('La identidad de la confirmación de parada no coincide.');
      unconfirmedStops.delete(session.session_id); v3StopUnconfirmed = v3CreationUnconfirmed || unconfirmedStops.size > 0;
    }
    catch (error) { unconfirmedStops.set(session.session_id, { session, reason }); v3StopUnconfirmed = true; if (!disposed) onServiceError({ code: 'own_v3_stop_unconfirmed',
      message: `La parada local está aplicada; el servidor no confirmó el cierre: ${error.message}` }); }
    // An interrupted member can close the resident process. Observe that fact
    // only after STOP settles; never reload weights or resume inference here.
    if (!disposed) await Promise.resolve(onModelStateChange()).catch(() => {});
  }
  async function openV3Session(item, token) {
    return serializeV3(async () => {
    if (disposed || token.generation !== generation || active !== token || token.controller.signal.aborted) {
      throw Object.assign(new Error('Inicio cancelado.'), { code: 'cancelled' });
    }
    if (v3Session.status === 'ACTIVE') {
      if (!windowMatchesV3Session(item.request.window, v3Session.session)) throw Object.assign(new Error('La ventana no pertenece a la sesión activa.'), { code: 'own_v3_session_scope_mismatch' });
      return v3Session.session;
    }
    if (v3Session.status !== 'ARMED') throw Object.assign(new Error('Inicia una sesión de análisis para esta fuente.'), { code: 'own_v3_session_required' });
    const scope = v3SessionScope(item.request.window, v3Plan);
    v3Session = { ...v3Session, status: 'STARTING' }; publish();
    // Do not abandon a start reply: if cancellation wins, close the newly
    // created durable session rather than leaving it available unattended.
    let response; v3RemoteStartsPending += 1;
    try { response = await request('/api/inference/session/start', { method: 'POST',
      body: JSON.stringify({ model_id: OWN_V3_ID, scope }) }); }
    catch (error) {
      // A lost START reply may hide a remotely created session. Never retry
      // creation or stop an inferred/foreign ID. Only explicit HTTP rejection
      // before creation is definitive; transport/5xx uncertainty stays latched.
      if (![400, 401, 403, 404, 409, 422, 429].includes(error?.status)) {
        v3CreationUnconfirmed = true; v3StopUnconfirmed = true;
        throw Object.assign(new Error('Falta el identificador de la sesión del ensemble de CNN. Comprueba el servicio para poder confirmar la parada.'),
          { code: 'own_v3_start_unconfirmed' });
      }
      throw error;
    }
    finally { v3RemoteStartsPending -= 1; publish(); }
    const session = response?.session;
    if (!/^[a-f0-9]{32}$/.test(session?.session_id || '')) {
      v3CreationUnconfirmed = true; v3StopUnconfirmed = true; publish();
      throw Object.assign(new Error('El servicio devolvió un identificador de sesión inválido para el ensemble de CNN. Comprueba el servicio antes de continuar.'),
        { code: 'own_v3_start_unconfirmed' });
    }
    if (disposed || token.generation !== generation || active !== token || token.controller.signal.aborted) {
      await stopRemoteSession(session, 'stale_session_start');
      throw Object.assign(new Error('Sesión cancelada antes de iniciar.'), { code: 'cancelled' });
    }
    if (!/^[a-f0-9]{32}$/.test(session?.session_id || '') || Object.keys(scope).some(k => session.scope?.[k] !== scope[k]) ||
        session.scope.max_windows !== (scope.temporal_policy_ref ? eligibleTemporalWindows(scope)?.count : Math.ceil((scope.end_tick - scope.start_tick) / scope.ticks_per_second / 10)) ||
        !Number.isSafeInteger(session.scope.expires_at_unix_ms) || session.scope.expires_at_unix_ms <= now() ||
        session.scope.purpose !== 'manual_demo' ||
        session.status !== 'ACTIVE' || MODEL_IDENTITY_FIELDS.some(k => response.model?.[k] !== item.model[k])) {
      await stopRemoteSession(session, 'invalid_session_identity');
      throw Object.assign(new Error('El servicio devolvió una sesión incompatible.'), { code: 'own_v3_session_identity_mismatch' });
    }
    v3Session = { ...v3Session, status: 'ACTIVE', session }; publish();
    return session;
    });
  }
  function campaignWindow(window) {
    const state = campaignContext, descriptor = state?.descriptor;
    if (!state?.activated || descriptor?.schema !== "issue142_campaign_descriptor/1.0.0" ||
        descriptor.model_id !== model?.id || descriptor.model_version !== model?.version ||
        descriptor.artifact_hashes?.checkpoint !== model?.hash || !model?.authorized ||
        !(model.loaded && model.available || state.campaign?.status === "COMPLETED") ||
        !["PENDING", "COMPLETED"].includes(state.campaign?.status) ||
        !Number.isFinite(Date.parse(descriptor.expires_at)) || Date.parse(descriptor.expires_at) <= now() ||
        descriptor.tolerances?.atol !== 0 || descriptor.tolerances?.rtol !== 0 || descriptor.max_forwards !== 8 ||
        !Array.isArray(descriptor.windows) || descriptor.windows.length !== 4 ||
        !descriptor.routes?.includes("web") || window.identity?.source_type !== "annotated_reference" ||
        window.channel?.name !== "MLII" || window.channel?.lead !== "MLII" || window.channel?.unit !== "mV" ||
        window.timebase?.ticks_per_second !== 360 || window.temporal_policy_ref !== descriptor.temporal_policy_ref ||
        window.availability !== "ready" || !Array.isArray(window.X) || window.X.length !== 3600 || !window.X.every(Number.isFinite)) return null;
    return descriptor.windows.find(row => ["window_id", "source_ref", "signal_epoch_id", "clock_id", "start_tick", "end_tick"].every(key => row[key] === window[key]) &&
      row.record_id === window.identity.record_id && ["train", "validation"].includes(row.split) && HASH.test(row.x_sha256 || "") && HASH.test(row.tensor_sha256 || "")) || null;
  }
  async function verifyX(values, expected) {
    const bytes = new ArrayBuffer(values.length * 8), view = new DataView(bytes);
    values.forEach((value, index) => view.setFloat64(index * 8, value, true));
    const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(digest), value => value.toString(16).padStart(2, "0")).join("") === expected;
  }
  async function pump() {
    if (disposed || active || queue.length === 0) return;
    if (!ready) {
      for (const item of queue.splice(0)) retain(localResult(item.request.window, item.expected, "service_unavailable"));
      publish();
      return;
    }
    const item = queue.shift();
    const controller = new AbortController();
    const token = { controller, generation, request: item.request };
    active = token; publish();
    let timeout;
    try {
      if (item.model.id === OWN_V3_ID) {
        const session = await openV3Session(item, token);
        if (disposed || token.generation !== generation || active !== token) return;
        item.request.session_id = session.session_id;
      }
      if (isFcn(item.model)) {
        const current = campaignWindow(item.request.window);
        if (!current || canonicalJson(current) !== canonicalJson(item.fixedWindow) || !await verifyX(item.request.window.X, current.x_sha256)) {
          throw Object.assign(new Error("La entrada no coincide con la campaña autorizada."), { code: "fcn_input_identity_mismatch" });
        }
        if (disposed || token.generation !== generation || active !== token || controller.signal.aborted) return;
      }
      const response = await Promise.race([
        request("/api/inference/windows", { method: "POST", signal: controller.signal, body: JSON.stringify(item.request) }),
        new Promise((_, reject) => { token.cancel = () => reject(Object.assign(new Error("Cancelado."), { code: "cancelled" })); }),
        new Promise((_, reject) => { timeout = setTimeout(() => {
          controller.abort(); reject(Object.assign(new Error("Tiempo de espera agotado."), { code: "timeout" }));
        }, timeoutMs); })
      ]);
      if (disposed || token.generation !== generation || active !== token) return;
      if (!validateInferenceResponse(response, item.request, item.model, item.fixedWindow)) {
        const local = localResult(item.request.window, item.expected, "response_identity_mismatch");
        local.result.reason_code = "inference_error";
        retain(local);
        if (isFcn(item.model)) { ready = false; await Promise.resolve(onProtocolError("fcn_invalid_web_response")).catch(() => {}); }
        if (isOwn(item.model)) {ready=false;onServiceError({code:'own_invalid_response',message:'La respuesta del modelo propio no supera las comprobaciones de identidad.'});}
        if (item.model.id === OWN_V3_ID) stopV3Session('invalid_response', { preserveCurrent: true, error: 'Respuesta del ensemble de CNN descartada al comprobar su identidad o coherencia.' });
      } else { retain({ ...response, received_at_unix_ms: now(), expected: item.expected,
        window: { ...response.binding, ...retainedContext(item.request.window), ticks_per_second: item.request.window.timebase.ticks_per_second,
          availability: item.request.window.availability, reason_code: item.request.window.reason_code } });
        if (item.model.id === OWN_V3_ID && response.result.status === 'unavailable' &&
          (response.result.reason_code === 'inference_error' || response.result.execution_evidence?.member_forwards > 0 ||
            response.result.detail_code?.startsWith('own_v3_'))) {
          stopV3Session('unavailable_result', { preserveCurrent: true, error: response.result.detail_code || response.result.reason_code });
        }
        if (isFcn(item.model)) void onCampaignChange();
        if (isOwn(item.model) && (response.result.detail_code === 'own_explicit_load_required' || response.result.detail_code?.startsWith('OWN_V2_BUDGET_'))) {
          ready = false; void onModelStateChange();
        } else if (item.model.id === 'own-nafib-multiscale-v2' && response.result.status === 'available') {
          // Reobserve consumption after each completed v2 operation, including
          // BUSY cached during this RPC. Preserve the accepted result and its
          // identity/history; this refresh never retries the operation.
          await Promise.resolve(onModelStateChange()).catch(() => {});
        }
      }
    } catch (error) {
      if (!disposed && token.generation === generation && active === token) {
        const local = localResult(item.request.window, item.expected, error.code || "service_error");
        local.result.reason_code = "inference_error";
        retain(local);
        if (isFcn(item.model)) { ready = false;
          if (!["fcn_campaign_locked", "comparison_busy", "fcn_explicit_load_required"].includes(error.code))
            await Promise.resolve(onProtocolError(error.code || "fcn_web_request_failed")).catch(() => {});
        }
        if (isOwn(item.model)) {ready=false;onServiceError({code:error.code||'own_inference_error',message:error.message||'Inferencia experimental detenida.'});
          if (error.code === 'own_explicit_load_required' || error.code === 'own_worker_closed' || error.code?.startsWith('OWN_V2_BUDGET_') || error.code?.startsWith('own_v3_')) void onModelStateChange();
        }
        if (item.model.id === OWN_V3_ID) stopV3Session('inference_error', { preserveCurrent: true, error: error.message });
        if (["backend_unavailable", "route_unavailable", "invalid_response", "timeout", "incompatible_service"].includes(error.code)) {
          ready = false; onServiceError(error);
        }
      }
    } finally {
      clearTimeout(timeout);
      if (active === token) { active = null; publish();
        if (finishing && queue.length === 0) stopV3Session('source_finished', { preserveCurrent: true });
        else void pump(); }
    }
  }
  function reset(_reason = "reset", { clearExample = false, preserveCurrent = false } = {}) {
    if (model?.id === OWN_V3_ID || v3Session.session || ['ARMED','STARTING'].includes(v3Session.status)) {
      const session = v3Session.session, previousStatus = v3Session.status;
      v3Session = { ...v3Session, status: _reason === 'source_finished' ? 'FINISHED' : 'STOPPED', session: null };
      v3Plan = null; finishing = false;
      if (session?.session_id || previousStatus === 'STARTING' || active?.request) {
        v3StopsPending += 1;
        void serializeV3(() => stopRemoteSession(session, _reason)).finally(() => { v3StopsPending -= 1; publish(); });
      }
      if (!preserveCurrent && results.length) previousResults = [...previousResults, ...results].slice(-historyLimit);
    }
    generation += 1; active?.controller.abort(); active?.cancel?.(); active = null; queue = [];
    if (!preserveCurrent) {
      results = []; eofTail = null; discardedHistory = 0;
      historyGeneration += 1;
    }
    seen.clear(); deliveredFrontiers.clear(); dropped = 0;
    if (clearExample) { exampleSources.clear(); annotations = null; }
    publish();
  }
  function stopV3Session(reason = 'author_stop', { preserveCurrent = true, error = null } = {}) {
    reset(reason, { preserveCurrent });
    v3Session = { ...v3Session, status: error ? 'ERROR' : reason === 'source_finished' ? 'FINISHED' : 'STOPPED', error };
    publish();
  }
  function retryV3Stop() {
    if (v3StopsPending) return Promise.resolve(false);
    if (!unconfirmedStops.size) {
      if (v3CreationUnconfirmed && !disposed) onServiceError({ code: 'own_v3_start_unconfirmed',
        message: 'Falta el identificador de la sesión creada. Comprueba el servicio antes de continuar; no se puede reintentar STOP sobre una sesión desconocida.' });
      return Promise.resolve(false);
    }
    v3StopsPending += 1; publish();
    return serializeV3(async () => {
      for (const { session, reason } of [...unconfirmedStops.values()]) await stopRemoteSession(session, reason);
      return !v3StopUnconfirmed;
    }).finally(() => { v3StopsPending -= 1; publish(); });
  }
  function armV3Session(plan = {}) {
    if (model?.id !== OWN_V3_ID || !ready || !model.authorized || !model.loaded || model.available === false ||
        ['ARMED','STARTING','ACTIVE'].includes(v3Session.status) || v3StopsPending > 0 || v3StopUnconfirmed) return false;
    if (plan.temporal_policy_ref != null && (!temporalPolicy(plan.temporal_policy_ref) ||
        !temporalPolicyAllowed(model, plan.source_type || 'annotated_reference', plan.temporal_policy_ref))) return false;
    reset('new_session');
    v3Plan = clone({ ...plan, ...(model.temporal_runtime_revision && plan.temporal_policy_ref == null
      ? { temporal_policy_ref: V3_DEFAULT_TEMPORAL_REF } : {}) }); finishing = false;
    const profile = contextProfile(model, v3Plan.temporal_policy_ref ?? V3_DEFAULT_TEMPORAL_REF);
    if (Array.isArray(model.context_profiles) && !profile) return false;
    if (profile) v3Plan.context_profile = profile;
    v3Session = { status: 'ARMED', session: null, error: null, source_label: plan.source_label || null };
    publish(); return true;
  }
  function submitWindow(window, context = {}) {
    if (disposed) return false;
    if (model?.id === OWN_V3_ID && (!['ARMED','STARTING','ACTIVE'].includes(v3Session.status) || finishing)) return false;
    if (model?.id === OWN_V3_ID && Number.isSafeInteger(v3Plan?.start_tick) && window.start_tick < v3Plan.start_tick) return false;
    if (model?.id === OWN_V3_ID && v3Plan?.context_profile) window = { ...window, ...v3Plan.context_profile };
    if (model?.id === OWN_V3_ID && ready && model.authorized && model.loaded && model.available !== false && window.source_end) {
      const first = active?.request.window ?? queue[0]?.request.window;
      let scope = v3Session.session?.scope;
      if (!scope && first) {
        try { scope = v3SessionScope(first, v3Plan); } catch { /* Ordinary strict rejection below. */ }
      } else if (!scope && v3Session.status === 'ARMED') {
        // A file shorter than the context never opens a remote session. There
        // is no accepted request to bind, so use the same explicit source plan.
        scope = { ...windowBinding(window), source_type: v3Plan?.source_type, start_tick: window.start_tick,
          end_tick: v3Plan?.end_tick, ticks_per_second: window.timebase?.ticks_per_second,
          temporal_policy_ref: v3Plan?.temporal_policy_ref ?? V3_DEFAULT_TEMPORAL_REF,
          grid_origin_tick: window.timebase?.grid_origin_tick };
      }
      if (v3EofTailMatchesScope(window, scope, now()) &&
          temporalPolicyAllowed(model, window.identity?.source_type, window.temporal_policy_ref)) {
        if (eofTail?.binding.window_id === window.window_id) return false;
        // Keep the unclassifiable tail separate from accepted predictions: it
        // cannot replace the latest valid output, reserve work or cancel FIFO.
        eofTail = localResult(window, { expected_label: null, eligible: false, reason: 'incomplete_eof' }, 'source_finished_incomplete_tail');
        publish(); return true;
      }
    }
    if (model?.id === OWN_V3_ID && v3Session.status === 'ACTIVE' && !windowMatchesV3Session(window, v3Session.session)) {
      reset('source_or_clock_changed'); return false;
    }
    if (model?.id === OWN_V3_ID && Array.isArray(model.temporal_policies) &&
        !validV3TemporalWindow(window, v3Plan?.temporal_policy_ref ?? V3_DEFAULT_TEMPORAL_REF)) return false;
    if (model?.id === OWN_V3_ID && v3Plan?.temporal_policy_ref &&
        (window.temporal_policy_ref !== v3Plan.temporal_policy_ref ||
          !temporalPolicyAllowed(model, window.identity?.source_type, window.temporal_policy_ref))) return false;
    const identity=MODEL_IDENTITY_FIELDS.map(key=>model?.[key] ?? null);
    const key = canonicalJson([generation, identity, window.execution_id, window.window_id]);
    if (seen.has(key)) return false;
    const scope = canonicalJson([generation, identity, window.execution_id, window.source_ref,
      window.signal_epoch_id, window.clock_id, window.channel_ref]);
    // The production consumer emits monotonically ordered (possibly overlapping)
    // windows. Remember its frontier even after UI history/dedup eviction.
    if (deliveredFrontiers.has(scope) && window.start_tick <= deliveredFrontiers.get(scope)) return false;
    if (deliveredFrontiers.size >= 32 && !deliveredFrontiers.has(scope)) {
      retain(localResult(window, { expected_label: null, eligible: false, reason: "context_limit" }, "context_limit"));
      return false;
    }
    deliveredFrontiers.set(scope, window.start_tick);
    // Replay reconstruction is capped by the consumer; this second bound also
    // keeps dedup metadata finite for long Directo sessions.
    if (seen.size >= historyLimit + queueLimit + 1) seen.delete(seen.values().next().value);
    seen.add(key);
    const expected = alignExpected(window, context.annotations ?? annotations ?? window.annotations);
    if ((isFcn(model) || isOwn(model)) && model.authorized !== true) {
      retain(localResult(window, expected, "model_not_authorized"));
      return true;
    }
    const fixedWindow = isFcn(model) ? campaignWindow(window) : null;
    if (isOwn(model) && model.load_allowed === false && model.state?.startsWith('OWN_V2_BUDGET_')) {
      retain(localResult(window,expected,model.state));return true;
    }
    if (isOwn(model) && !model.loaded) {retain(localResult(window,expected,'own_explicit_load_required'));return true;}
    if (isOwn(model) && window.availability !== 'ready') {retain(localResult(window,expected,'input_not_ready'));return true;}
    if (isFcn(model) ? !fixedWindow : !isOwn(model) && (model?.id !== "fixture-v1" || !exampleSources.has(window.source_ref))) {
      retain(localResult(window, expected, window.channel?.name === "A0" ? "profile_not_authorized" : "source_not_authorized"));
      return true;
    }
    if (!ready || !model) { retain(localResult(window, expected, "service_unavailable")); return true; }
    if (queue.length >= queueLimit) {
      dropped += 1;
      const local = localResult(window, expected, "queue_full"); local.result.reason_code = "inference_error";
      retain(local); return true;
    }
    const requestEnvelope = { request_id: `web-${generation}-${++serial}`, generation, model_id: model.id,
      ...decisionIdentity(model), ...(model.id === OWN_V3_ID ? v3Plan?.context_profile : {}), window: projectWindow(window) };
    queue.push({ request: requestEnvelope, expected, model: { ...model }, fixedWindow }); publish(); void pump(); return true;
  }
  return {
    getState: snapshot, submitWindow, reset, armV3Session, stopV3Session, retryV3Stop,
    captureV3Observation, isV3ObservationCurrent, reconcileV3Session,
    finishV3Session() { if (model?.id !== OWN_V3_ID || !['ARMED','STARTING','ACTIVE'].includes(v3Session.status)) return;
      finishing = true; if (!active && queue.length === 0) stopV3Session('source_finished', { preserveCurrent: true }); },
    setCampaign(state) {
      if (["authorization_sha256", "manifest_sha256"].some(key => campaignContext?.descriptor?.[key] !== state?.descriptor?.[key])) reset("campaign_changed");
      campaignContext = state;
    },
    setExample(example) { exampleSources = recognizedExampleSources(example); annotations = example?.annotations ?? null; },
    configure(nextModel, available = true) {
      if (MODEL_IDENTITY_FIELDS.some(key => model?.[key] !== nextModel?.[key])) reset("model_changed");
      model = nextModel ? { ...nextModel } : null; ready = available; publish();
    },
    dispose() { reset("unmount", { clearExample: true }); disposed = true; }
  };
}
