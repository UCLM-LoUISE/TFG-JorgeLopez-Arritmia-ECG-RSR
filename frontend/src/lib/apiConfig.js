// One HTTP base for captures, reference Replay and inference. No separate demo app.
export function getApiUrl() {
  return (import.meta.env?.VITE_ECG_API_URL || "http://localhost:4000").replace(/\/+$/, "");
}

export class ApiRequestError extends Error {
  constructor(code, message, status = null) {
    super(message);
    this.name = "ApiRequestError";
    this.code = code;
    this.status = status;
  }
}

export async function requestResearchJson(path, { apiUrl = getApiUrl(), fetchImpl = fetch,
  signal, timeoutMs = 8000, ...options } = {}) {
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  if (signal?.aborted) controller.abort();
  signal?.addEventListener("abort", cancel, { once: true });
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
  try {
    const response = await fetchImpl(`${apiUrl}${path}`, {
      ...options, signal: controller.signal,
      headers: { "Content-Type": "application/json", ...options.headers }
    });
    // Old Express versions return HTML for unknown routes. Diagnose the route,
    // not a JSON parsing failure, before trying to decode its error body.
    if (response.status === 404) throw new ApiRequestError("route_unavailable",
      "Las rutas de investigación no están disponibles. Reinicia el backend actualizado.", 404);
    let payload;
    try { payload = await response.json(); }
    catch (error) {
      if (timedOut || signal?.aborted) throw error;
      throw new ApiRequestError("invalid_response", "El backend no ha devuelto JSON válido.", response.status);
    }
    if (!response.ok) throw new ApiRequestError(payload.code || payload.error || "service_error",
      payload.error || "Servicio no disponible. Reinicia el backend actualizado.", response.status);
    return payload;
  } catch (error) {
    if (timedOut) throw new ApiRequestError("timeout", "El backend no respondió a tiempo. Comprueba su estado y pulsa Reconectar.");
    if (signal?.aborted || error instanceof ApiRequestError) throw error;
    throw new ApiRequestError("backend_unavailable", "Backend sin conexión. Comprueba npm start y pulsa Reconectar.");
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", cancel);
  }
}

export const fetchExamples = (options) => requestResearchJson("/api/replay/examples", options);
export const fetchExample = (id, options) => requestResearchJson(`/api/replay/examples/${encodeURIComponent(id)}`, options);
export const fetchDevelopmentCatalog = (options) => requestResearchJson("/api/replay/development/catalog", options);
export function fetchDevelopment(record, options) {
  if (!record || !Number.isSafeInteger(record.start_tick) || !Number.isSafeInteger(record.end_tick) || record.end_tick <= record.start_tick) {
    throw new ApiRequestError("development_scope_invalid", "La autorización debe delimitar el intervalo de desarrollo.");
  }
  if (record.start_tick !== 0) throw new ApiRequestError("reference_prefix_required",
    "Este Replay necesita el prefijo autorizado desde el origen del registro para acreditar la reconstrucción. El permiso actual empieza después.");
  return requestResearchJson(`/api/replay/development/${encodeURIComponent(record.record_id)}`, {
    ...options, method: "POST", body: JSON.stringify({ split: record.split, start_tick: 0, count: Math.min(9000, record.end_tick) })
  });
}
