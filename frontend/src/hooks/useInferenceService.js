import { useCallback, useEffect, useRef, useState } from "react";
import { createInferenceClient, isOwnModelId } from "../lib/inferenceClient.js";
import { requestResearchJson } from "../lib/apiConfig.js";
import { ANALYTICAL_CONTRACT_VERSION } from "../lib/analyticalConsumer.js";
import { OWN_V3_ID } from '../lib/ownV3Contract.js';
import { V3_DEFAULT_TEMPORAL_REF, temporalPolicy, temporalPolicyAllowed } from '../lib/v3TemporalPolicy.js';
import { configuredInferenceModel, initialInferenceModel, preparationIdentity } from '../lib/inferencePreparation.js';

export function useInferenceService() {
  const [serviceState, setServiceState] = useState({ status: "loading", capabilities: null, error: null });
  const [modelId, setModelIdState] = useState(initialInferenceModel);
  const [ownPreparation, setOwnPreparation] = useState({ status: 'NOT_PREPARED', identity: null, error: null });
  const [stopWarning, setStopWarning] = useState(null);
  const [temporalPolicyRef, setTemporalPolicyState] = useState(V3_DEFAULT_TEMPORAL_REF);
  const temporalSelectionRef = useRef(V3_DEFAULT_TEMPORAL_REF);
  const [state, setState] = useState({ results: [], pending: 0, inFlight: 0, dropped: 0, discardedHistory: 0 });
  const [comparison, setComparison] = useState({ descriptor: null, campaign: { status: "NOT_PREPARED" }, activated: false, sources: [], model: null });
  const [comparisonOperation, setComparisonOperation] = useState({ busy: false, error: null, action: null });
  const clientRef = useRef(null), refreshRef = useRef(0), mountedRef = useRef(true), operationRef = useRef(null);
  const comparisonContextRef = useRef(0), comparisonQueryRef = useRef(0);
  const selectionRef = useRef(modelId), explicitSelectionRef = useRef(!!configuredInferenceModel());
  const ownLoadRef = useRef(null), ownLoadGeneration = useRef(0), automaticAttempts = useRef(new Set());
  const stopWarningRef = useRef(null);
  // A newer GET supersedes older GETs. An action/effect lifetime supersedes all
  // earlier observations, including transports which ignore cancellation.
  const invalidateComparison = useCallback(() => {
    comparisonQueryRef.current += 1;
    refreshRef.current += 1;
    return ++comparisonContextRef.current;
  }, []);
  const comparisonCallbacks = useRef({});
  if (!clientRef.current) clientRef.current = createInferenceClient({ onChange: (next) => {
    if (mountedRef.current) setState(next);
  }, onServiceError: (error) => {
    if (error.code === 'own_v3_stop_unconfirmed') {
      stopWarningRef.current = error.message;
      if (mountedRef.current) setStopWarning(error.message);
      return;
    }
    if (mountedRef.current) setServiceState((previous) => ({ ...previous, status: error.code, error: error.message }));
  }, onProtocolError: reason => comparisonCallbacks.current.stop?.(reason),
    onCampaignChange: () => comparisonCallbacks.current.refresh?.(),
    onModelStateChange: () => comparisonCallbacks.current.refreshService?.() });
  const refreshComparison = useCallback(async () => {
    if (!mountedRef.current) return null;
    const context = comparisonContextRef.current, query = ++comparisonQueryRef.current;
    const current = () => mountedRef.current && context === comparisonContextRef.current && query === comparisonQueryRef.current;
    try {
      const result = await requestResearchJson("/api/inference/equivalence/status");
      if (!current()) return null;
      setComparison(previous => ({ ...result,
        sources: result.sources?.length ? result.sources : result.activated && result.descriptor?.authorization_sha256 && result.descriptor?.manifest_sha256 &&
          result.descriptor.authorization_sha256 === previous.descriptor?.authorization_sha256 && result.descriptor.manifest_sha256 === previous.descriptor?.manifest_sha256
          ? previous.sources : [] }));
      return result;
    } catch (error) {
      if (current()) setComparisonOperation(previous => ({ ...previous, error: error.message }));
      return null;
    }
  }, []);
  const stopComparison = useCallback(async (reason = "author_stop") => {
    if (!mountedRef.current) return null;
    const context = invalidateComparison();
    operationRef.current?.abort();
    setComparisonOperation({ busy: true, error: null, action: "stop" });
    try {
      await requestResearchJson("/api/inference/equivalence/stop", { method: "POST", body: JSON.stringify({ reason }) });
    } catch (error) {
      if (mountedRef.current && context === comparisonContextRef.current)
        setComparisonOperation({ busy: false, error: error.message, action: "stop" });
      throw error;
    } finally {
      if (mountedRef.current && context === comparisonContextRef.current) {
        const nextContext = invalidateComparison();
        await refreshComparison();
        if (mountedRef.current && nextContext === comparisonContextRef.current)
          setComparisonOperation(previous => ({ ...previous, busy: false }));
      }
    }
  }, [refreshComparison, invalidateComparison]);
  comparisonCallbacks.current = { stop: stopComparison, refresh: refreshComparison };
  const refresh = useCallback(async ({ includeComparison = true, background = false } = {}) => {
    if (!mountedRef.current) return;
    const id = ++refreshRef.current, context = comparisonContextRef.current;
    const observation = selectionRef.current === OWN_V3_ID ? clientRef.current.captureV3Observation() : null;
    const current = () => mountedRef.current && id === refreshRef.current && context === comparisonContextRef.current &&
      (!observation || clientRef.current.isV3ObservationCurrent(observation));
    setServiceState((previous) => ({ ...previous, status: previous.capabilities ? previous.status : "loading", error: null }));
    try {
      const capabilities = await requestResearchJson("/api/inference/capabilities");
      // Ignore the whole old observation, not just its session: stale loaded=false
      // must not disable a newly armed/started session (even in one generation).
      if (!current()) return;
      if (capabilities.contract_version !== ANALYTICAL_CONTRACT_VERSION || !['issue142/1.0.0','own-nafib-service/2.0.0','own-nafib-service/3.0.0'].includes(capabilities.service_version) ||
        capabilities.status !== "operational" || !Array.isArray(capabilities.models) || capabilities.models.some((model) =>
        !model.id || !model.version || !["fixture", "real", "fixture_fcn", "own_experimental"].includes(model.kind) || !/^[a-f0-9]{64}$/.test(model.hash))) {
        throw Object.assign(new Error("Versión del servicio incompatible. Reinicia el backend actualizado."), { code: "incompatible_service" });
      }
      clientRef.current.reconcileV3Session(capabilities.models.find(item => item.id === selectionRef.current), observation);
      setServiceState({ status: "ready", capabilities, error: null });
      if (!explicitSelectionRef.current && capabilities.default_model_id) {
        selectionRef.current = capabilities.default_model_id;
        setModelIdState(capabilities.default_model_id);
      }
      if (includeComparison) await refreshComparison();
    } catch (error) {
      if (current())
        setServiceState(previous => ({ status: error.code || "service_error",
          capabilities: background ? previous.capabilities : null, error: error.message }));
    }
  }, [refreshComparison]);
  comparisonCallbacks.current.refreshService = refresh;
  useEffect(() => {
    mountedRef.current = true;
    const attempts = automaticAttempts.current;
    void refresh();
    const leavePage = () => {
      if (['ARMED','STARTING','ACTIVE'].includes(clientRef.current.getState().v3Session?.status)) clientRef.current.stopV3Session('page_closed');
    };
    globalThis.addEventListener?.('pagehide', leavePage);
    return () => { globalThis.removeEventListener?.('pagehide', leavePage);
      mountedRef.current = false; invalidateComparison(); operationRef.current?.abort();
      ownLoadGeneration.current += 1; ownLoadRef.current?.controller.abort(); ownLoadRef.current = null;
      // StrictMode cleanup cancels only this wait, never the shared server load.
      attempts.clear(); clientRef.current.reset("unmount", { clearExample: true }); };
  }, [refresh, invalidateComparison]);
  useEffect(() => {
    if (modelId !== OWN_V3_ID) return undefined;
    let observing = false, cancelled = false;
    const observe = async () => {
      if (cancelled || observing || !mountedRef.current || selectionRef.current !== OWN_V3_ID ||
        globalThis.document?.visibilityState === 'hidden') return;
      observing = true;
      try { await refresh({ includeComparison: false, background: true }); }
      finally { observing = false; }
    };
    // Read-only observation: losing a worker must not leave READY indefinitely.
    // Hidden tabs wait until visible; this never starts/reloads a model/session.
    const timer = globalThis.setInterval(observe, 5000);
    globalThis.document?.addEventListener?.('visibilitychange', observe);
    return () => {
      cancelled = true; globalThis.clearInterval(timer);
      globalThis.document?.removeEventListener?.('visibilitychange', observe);
    };
  }, [modelId, refresh]);
  useEffect(() => {
    const model = serviceState.capabilities?.models.find((item) => item.id === modelId) ?? null;
    clientRef.current.configure(model, serviceState.status === "ready");
    clientRef.current.setCampaign(comparison);
  }, [modelId, serviceState, comparison]);
  const reset = useCallback((reason, options) => {
    const cancelledOwnRequest = isOwnModelId(modelId) && clientRef.current.getState().inFlight > 0;
    clientRef.current.reset(reason, options);
    // Cancellation may terminate the resident process. Observe its state, but
    // never reload trained weights automatically. A later unavailable reply
    // refreshes again if the server cancellation raced this observation.
    if (cancelledOwnRequest && mountedRef.current) void refresh();
  }, [modelId, refresh]);
  const submitWindow = useCallback((window, context) => clientRef.current.submitWindow(window, context), []);
  const setExample = useCallback((example) => clientRef.current.setExample(example), []);
  const startOwnSession = useCallback(plan => {
    const selected = serviceState.capabilities?.models?.find(item => item.id === selectionRef.current);
    return !stopWarningRef.current && serviceState.status === 'ready' && selected?.id === OWN_V3_ID &&
      selected.preparation_state === 'READY' && temporalPolicyAllowed(selected, plan?.source_type || 'annotated_reference', temporalSelectionRef.current) &&
      clientRef.current.armV3Session({ ...plan, ...(selected.temporal_runtime_revision
        ? { temporal_policy_ref: temporalSelectionRef.current } : {}) });
  }, [serviceState]);
  const setTemporalPolicyRef = useCallback((ref, sourceType) => {
    const current = clientRef.current.getState();
    const model = serviceState.capabilities?.models?.find(item => item.id === selectionRef.current);
    if (selectionRef.current !== OWN_V3_ID || !temporalPolicy(ref) ||
        ['ARMED','STARTING','ACTIVE'].includes(current.v3Session?.status) || current.v3StopPending ||
        current.v3StopUnconfirmed || stopWarningRef.current || !temporalPolicyAllowed(model, sourceType, ref)) return false;
    temporalSelectionRef.current = ref; setTemporalPolicyState(ref); return true;
  }, [serviceState.capabilities]);
  const stopOwnSession = useCallback((reason, options) => clientRef.current.stopV3Session(reason, options), []);
  const retryOwnStop = useCallback(async () => {
    const confirmed = await clientRef.current.retryV3Stop();
    if (confirmed) { stopWarningRef.current = null; if (mountedRef.current) setStopWarning(null); }
    return confirmed;
  }, []);
  const finishOwnSession = useCallback(() => clientRef.current.finishV3Session(), []);
  const setModelId = useCallback((id) => {
    explicitSelectionRef.current = true; selectionRef.current = id;
    ownLoadGeneration.current += 1; ownLoadRef.current?.controller.abort(); ownLoadRef.current = null;
    setOwnPreparation({ status: 'NOT_PREPARED', identity: null, error: null });
    clientRef.current.reset("model_changed");
    // Align the client before observing the new selection: a delayed HTTP reply
    // must not be invalidated merely by the following React configure effect.
    clientRef.current.configure(serviceState.capabilities?.models.find(item => item.id === id) ?? null, serviceState.status === 'ready');
    setModelIdState(id);
    if (isOwnModelId(id) || isOwnModelId(modelId)) void refresh();
  }, [modelId, serviceState, refresh]);
  async function comparisonAction(action, path, body, timeoutMs = 8000) {
    if (!mountedRef.current || operationRef.current) return null;
    const controller = new AbortController(); operationRef.current = controller;
    let context = invalidateComparison();
    const current = () => mountedRef.current && context === comparisonContextRef.current && !controller.signal.aborted;
    setComparisonOperation({ busy: true, error: null, action });
    try {
      const response = await requestResearchJson(path, { method: "POST", body: JSON.stringify(body), signal: controller.signal, timeoutMs });
      if (!current()) return null;
      context = invalidateComparison();
      if (action === "prepare") {
        setComparison(response);
        if (response.model?.id) {
          explicitSelectionRef.current = true; selectionRef.current = response.model.id;
          setModelIdState(response.model.id);
        }
      }
      await refresh();
      return response;
    } catch (error) {
      if (current()) {
        setComparisonOperation({ busy: false, error: error.message, action });
        await refreshComparison();
      }
      return null;
    } finally {
      if (operationRef.current === controller) operationRef.current = null;
      if (current()) setComparisonOperation(previous => ({ ...previous, busy: false }));
    }
  }
  const prepareComparison = mode => comparisonAction("prepare", "/api/inference/equivalence/start", { mode }, 60000);
  const loadComparisonModel = () => comparison?.model?.id && comparisonAction("load", "/api/inference/model/load", { model_id: comparison.model.id }, 60000);
  const runOfflineComparison = () => comparisonAction("offline", "/api/inference/equivalence/offline", {}, 180000);
  const prepareV3 = useCallback(async () => {
    const model = serviceState.capabilities?.models?.find(item => item.id === selectionRef.current);
    if (!mountedRef.current || model?.id !== OWN_V3_ID || ownLoadRef.current) return null;
    const identity = preparationIdentity(model), generation = ++ownLoadGeneration.current;
    const controller = new AbortController(), token = { controller, generation };
    ownLoadRef.current = token;
    const current = () => mountedRef.current && ownLoadRef.current === token &&
      ownLoadGeneration.current === generation && selectionRef.current === model.id;
    setOwnPreparation({ status: 'PREPARING', identity, error: null });
    try {
      const response = await requestResearchJson('/api/inference/model/load', { method: 'POST',
        body: JSON.stringify({ model_id: model.id }), signal: controller.signal, timeoutMs: 60000 });
      if (!current()) return null;
      if (preparationIdentity(response?.model) !== identity) throw new Error('La identidad del modelo preparado ha cambiado. Actualiza el estado antes de reintentar.');
      // The POST alone never sets loaded/ready: re-observe the real resident.
      await refresh();
      if (current()) setOwnPreparation({ status: 'NOT_PREPARED', identity, error: null });
      return response;
    } catch (error) {
      if (current()) {
        setOwnPreparation({ status: 'ERROR', identity, error: error.message });
        await refresh();
      }
      return null;
    } finally { if (ownLoadRef.current === token) ownLoadRef.current = null; }
  }, [serviceState.capabilities, refresh]);
  useEffect(() => {
    if (serviceState.status !== 'ready' || modelId !== OWN_V3_ID) return;
    const model = serviceState.capabilities?.models?.find(item => item.id === modelId);
    if (!model) return;
    const identity = preparationIdentity(model);
    if (model.preparation_state === 'PREPARING') {
      // A caller may leave and return before the shared server load has ended.
      // Rejoin that preparation; do not turn ERROR into an automatic retry.
      if (!ownLoadRef.current) void prepareV3();
      return;
    }
    if (automaticAttempts.current.has(identity)) return;
    automaticAttempts.current.add(identity);
    // Observe warm/error identities once too: a later worker loss or STOP must
    // offer an explicit retry, not silently reload in an effect loop.
    if (model.loaded || !model.authorized || model.load_allowed === false || model.preparation_state === 'ERROR') return;
    void prepareV3();
  }, [modelId, serviceState, prepareV3]);
  const loadOwnModel = () => modelId === OWN_V3_ID ? prepareV3()
    : isOwnModelId(modelId) && comparisonAction("load-own", "/api/inference/model/load", {model_id:modelId}, 60000);
  return { serviceState, modelId, setModelId, refresh, state, submitWindow, reset, setExample,
    ownPreparation, stopWarning, retryOwnStop, temporalPolicyRef, setTemporalPolicyRef,
    comparison, comparisonOperation, prepareComparison, loadComparisonModel, loadOwnModel, startOwnSession, stopOwnSession, finishOwnSession,
    runOfflineComparison, stopComparison, refreshComparison };
}
