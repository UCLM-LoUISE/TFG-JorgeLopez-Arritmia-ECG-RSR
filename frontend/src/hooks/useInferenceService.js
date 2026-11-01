import { useCallback, useEffect, useRef, useState } from "react";
import { createInferenceClient, isOwnModelId } from "../lib/inferenceClient.js";
import { requestResearchJson } from "../lib/apiConfig.js";
import { ANALYTICAL_CONTRACT_VERSION } from "../lib/analyticalConsumer.js";

export function useInferenceService() {
  const [serviceState, setServiceState] = useState({ status: "loading", capabilities: null, error: null });
  const [modelId, setModelIdState] = useState("fixture-v1");
  const [state, setState] = useState({ results: [], pending: 0, inFlight: 0, dropped: 0, discardedHistory: 0 });
  const [comparison, setComparison] = useState({ descriptor: null, campaign: { status: "NOT_PREPARED" }, activated: false, sources: [], model: null });
  const [comparisonOperation, setComparisonOperation] = useState({ busy: false, error: null, action: null });
  const clientRef = useRef(null), refreshRef = useRef(0), mountedRef = useRef(true), operationRef = useRef(null);
  const comparisonContextRef = useRef(0), comparisonQueryRef = useRef(0);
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
  const refresh = useCallback(async () => {
    if (!mountedRef.current) return;
    const id = ++refreshRef.current, context = comparisonContextRef.current;
    setServiceState((previous) => ({ ...previous, status: "loading", error: null }));
    try {
      const capabilities = await requestResearchJson("/api/inference/capabilities");
      if (!mountedRef.current || id !== refreshRef.current || context !== comparisonContextRef.current) return;
      if (capabilities.contract_version !== ANALYTICAL_CONTRACT_VERSION || !['issue142/1.0.0','own-nafib-service/2.0.0','own-nafib-service/3.0.0'].includes(capabilities.service_version) ||
        capabilities.status !== "operational" || !Array.isArray(capabilities.models) || capabilities.models.some((model) =>
        !model.id || !model.version || !["fixture", "real", "fixture_fcn", "own_experimental"].includes(model.kind) || !/^[a-f0-9]{64}$/.test(model.hash))) {
        throw Object.assign(new Error("Versión del servicio incompatible. Reinicia el backend actualizado."), { code: "incompatible_service" });
      }
      setServiceState({ status: "ready", capabilities, error: null });
      await refreshComparison();
    } catch (error) {
      if (mountedRef.current && id === refreshRef.current && context === comparisonContextRef.current)
        setServiceState({ status: error.code || "service_error", capabilities: null, error: error.message });
    }
  }, [refreshComparison]);
  comparisonCallbacks.current.refreshService = refresh;
  useEffect(() => {
    mountedRef.current = true;
    void refresh();
    const leavePage = () => {
      if (['ARMED','STARTING','ACTIVE'].includes(clientRef.current.getState().v3Session?.status)) clientRef.current.stopV3Session('page_closed');
    };
    globalThis.addEventListener?.('pagehide', leavePage);
    return () => { globalThis.removeEventListener?.('pagehide', leavePage);
      mountedRef.current = false; invalidateComparison(); operationRef.current?.abort(); clientRef.current.reset("unmount", { clearExample: true }); };
  }, [refresh, invalidateComparison]);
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
  const startOwnSession = useCallback(plan => clientRef.current.armV3Session(plan), []);
  const stopOwnSession = useCallback((reason, options) => clientRef.current.stopV3Session(reason, options), []);
  const finishOwnSession = useCallback(() => clientRef.current.finishV3Session(), []);
  const setModelId = useCallback((id) => {
    clientRef.current.reset("model_changed"); setModelIdState(id);
    if (isOwnModelId(id) || isOwnModelId(modelId)) void refresh();
  }, [modelId, refresh]);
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
        if (response.model?.id) setModelIdState(response.model.id);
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
  const loadOwnModel = () => isOwnModelId(modelId) && comparisonAction("load-own", "/api/inference/model/load", {model_id:modelId}, 60000);
  return { serviceState, modelId, setModelId, refresh, state, submitWindow, reset, setExample,
    comparison, comparisonOperation, prepareComparison, loadComparisonModel, loadOwnModel, startOwnSession, stopOwnSession, finishOwnSession,
    runOfflineComparison, stopComparison, refreshComparison };
}
