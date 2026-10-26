import { useCallback, useEffect, useRef, useState } from "react";
import { createInferenceClient } from "../lib/inferenceClient.js";
import { requestResearchJson } from "../lib/apiConfig.js";
import { ANALYTICAL_CONTRACT_VERSION } from "../lib/analyticalConsumer.js";

export function useInferenceService() {
  const [serviceState, setServiceState] = useState({ status: "loading", capabilities: null, error: null });
  const [modelId, setModelIdState] = useState("fixture-v1");
  const [state, setState] = useState({ results: [], pending: 0, inFlight: 0, dropped: 0, discardedHistory: 0 });
  const clientRef = useRef(null), refreshRef = useRef(0), mountedRef = useRef(true);
  if (!clientRef.current) clientRef.current = createInferenceClient({ onChange: (next) => {
    if (mountedRef.current) setState(next);
  }, onServiceError: (error) => {
    if (mountedRef.current) setServiceState((previous) => ({ ...previous, status: error.code, error: error.message }));
  } });
  const refresh = useCallback(async () => {
    const id = ++refreshRef.current;
    setServiceState((previous) => ({ ...previous, status: "loading", error: null }));
    try {
      const capabilities = await requestResearchJson("/api/inference/capabilities");
      if (!mountedRef.current || id !== refreshRef.current) return;
      if (capabilities.contract_version !== ANALYTICAL_CONTRACT_VERSION || capabilities.service_version !== "issue142/1.0.0" ||
        capabilities.status !== "operational" || !Array.isArray(capabilities.models) || capabilities.models.some((model) =>
        !model.id || !model.version || !/^[a-f0-9]{64}$/.test(model.hash))) {
        throw Object.assign(new Error("Versión del servicio incompatible. Reinicia el backend actualizado."), { code: "incompatible_service" });
      }
      setServiceState({ status: "ready", capabilities, error: null });
    } catch (error) {
      if (mountedRef.current && id === refreshRef.current) setServiceState({ status: error.code || "service_error", capabilities: null, error: error.message });
    }
  }, []);
  useEffect(() => {
    mountedRef.current = true;
    void refresh();
    return () => { mountedRef.current = false; refreshRef.current += 1; clientRef.current.reset("unmount", { clearExample: true }); };
  }, [refresh]);
  useEffect(() => {
    const model = serviceState.capabilities?.models.find((item) => item.id === modelId) ?? null;
    clientRef.current.configure(model, serviceState.status === "ready");
  }, [modelId, serviceState]);
  const reset = useCallback((reason, options) => clientRef.current.reset(reason, options), []);
  const submitWindow = useCallback((window, context) => clientRef.current.submitWindow(window, context), []);
  const setExample = useCallback((example) => clientRef.current.setExample(example), []);
  const setModelId = useCallback((id) => { clientRef.current.reset("model_changed"); setModelIdState(id); }, []);
  return { serviceState, modelId, setModelId, refresh, state, submitWindow, reset, setExample };
}
