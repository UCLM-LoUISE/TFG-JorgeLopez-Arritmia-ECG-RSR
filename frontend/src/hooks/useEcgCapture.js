import { useCallback, useEffect, useMemo, useRef, useState } from "react";

const DEFAULT_API_URL = "http://localhost:4000";

const INITIAL_CAPTURE_STATE = {
  loading: false,
  error: null,
  activeCapture: null,
  subjects: [],
  lastAction: null
};

async function requestJson(apiUrl, path, options = {}) {
  const response = await fetch(`${apiUrl}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {})
    },
    ...options
  });

  const payload = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      payload.error || "API de capturas no disponible. Reinicia el backend actualizado."
    );
  }

  return payload;
}

async function requestText(apiUrl, path) {
  const response = await fetch(`${apiUrl}${path}`);
  const payload = await response.text();

  if (!response.ok) {
    throw new Error(payload || "No se pudo leer la captura guardada.");
  }

  return payload;
}

function encodePath(value) {
  return encodeURIComponent(value);
}

function flattenSessions(subjects) {
  return subjects.flatMap((subject) =>
    subject.sessions.map((session) => ({
      ...session,
      subject_id: subject.subject_id
    }))
  );
}

export function useEcgCapture() {
  const apiUrl = import.meta.env.VITE_ECG_API_URL || DEFAULT_API_URL;
  const [captureState, setCaptureState] = useState(INITIAL_CAPTURE_STATE);
  const mountedRef = useRef(true);
  const sessionLoadIdRef = useRef(0);
  const sessionLoadStateRef = useRef(null);

  const invalidateSessionLoad = useCallback(() => {
    sessionLoadIdRef.current += 1;
    const load = sessionLoadStateRef.current;
    sessionLoadStateRef.current = null;
    if (!mountedRef.current || !load) return;
    // Clear only status owned by this selection; do not erase an unrelated
    // capture-management action or publish an obsolete success/error.
    setCaptureState((previous) => ({
      ...previous,
      loading: load.pending ? false : previous.loading,
      error: load.error && previous.error === load.error ? null : previous.error,
      lastAction: load.lastAction && previous.lastAction === load.lastAction ? null : previous.lastAction
    }));
  }, []);

  const completeSessionLoad = useCallback((requestId, outcome) => {
    const load = sessionLoadStateRef.current;
    if (!mountedRef.current || requestId !== sessionLoadIdRef.current || !load?.pending) return false;
    // HTTP success only downloads text. Confirm a loaded capture after the
    // current Replay parser/hash has accepted it; stale work publishes neither.
    if (outcome?.status === "stale") {
      sessionLoadStateRef.current = null;
      setCaptureState((previous) => ({ ...previous, loading: false }));
      return false;
    }
    const loaded = outcome?.status === "loaded";
    const message = loaded ? null : outcome?.error || "No se pudo validar el CSV de la captura.";
    const lastAction = loaded ? `Captura cargada correctamente: ${load.subjectId}/${load.sessionId}` : null;
    sessionLoadStateRef.current = { pending: false, error: message, lastAction };
    setCaptureState((previous) => ({ ...previous, loading: false, error: message, lastAction }));
    return loaded;
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      sessionLoadIdRef.current += 1;
      sessionLoadStateRef.current = null;
    };
  }, []);

  const refreshCaptures = useCallback(async () => {
    setCaptureState((previous) => ({
      ...previous,
      loading: true,
      error: null
    }));

    try {
      const payload = await requestJson(apiUrl, "/api/captures");

      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        subjects: payload.subjects || [],
        activeCapture: payload.active_capture || null,
        error: null
      }));
    } catch (error) {
      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        error: error instanceof Error
          ? error.message
          : "Capturas locales no disponibles. Revisa el backend."
      }));
    }
  }, [apiUrl]);

  const startCapture = useCallback(async ({ subjectId, sessionId }) => {
    setCaptureState((previous) => ({
      ...previous,
      loading: true,
      error: null
    }));

    try {
      const payload = await requestJson(apiUrl, "/api/captures/start", {
        method: "POST",
        body: JSON.stringify({
          subject_id: subjectId,
          session_id: sessionId || undefined
        })
      });

      const activeCapture = payload.active_capture || null;

      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        activeCapture,
        lastAction: activeCapture
          ? `Sesión creada correctamente: ${activeCapture.subject_id}/${activeCapture.session_id}`
          : "Sesión creada correctamente",
        error: null
      }));
    } catch (error) {
      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        error: error instanceof Error ? error.message : "No se pudo iniciar captura."
      }));
    }
  }, [apiUrl]);

  const stopCapture = useCallback(async () => {
    setCaptureState((previous) => ({
      ...previous,
      loading: true,
      error: null
    }));

    try {
      await requestJson(apiUrl, "/api/captures/stop", {
        method: "POST"
      });
      await refreshCaptures();

      setCaptureState((previous) => ({
        ...previous,
        activeCapture: null,
        lastAction: "Captura finalizada correctamente"
      }));
    } catch (error) {
      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        error: error instanceof Error ? error.message : "No se pudo finalizar captura."
      }));
    }
  }, [apiUrl, refreshCaptures]);

  const deleteSession = useCallback(async ({ subjectId, sessionId }) => {
    setCaptureState((previous) => ({
      ...previous,
      loading: true,
      error: null
    }));

    try {
      await requestJson(
        apiUrl,
        `/api/captures/subjects/${subjectId}/sessions/${sessionId}`,
        {
          method: "DELETE",
          body: JSON.stringify({
            confirm: "ELIMINAR"
          })
        }
      );
      await refreshCaptures();

      setCaptureState((previous) => ({
        ...previous,
        lastAction: `Sesión eliminada correctamente: ${subjectId}/${sessionId}`
      }));
    } catch (error) {
      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        error: error instanceof Error ? error.message : "No se pudo eliminar sesión."
      }));
    }
  }, [apiUrl, refreshCaptures]);

  const deleteSubject = useCallback(async (subjectId) => {
    setCaptureState((previous) => ({
      ...previous,
      loading: true,
      error: null
    }));

    try {
      await requestJson(apiUrl, `/api/captures/subjects/${subjectId}`, {
        method: "DELETE",
        body: JSON.stringify({
          confirm: "ELIMINAR"
        })
      });
      await refreshCaptures();

      setCaptureState((previous) => ({
        ...previous,
        lastAction: `Sujeto eliminado correctamente: ${subjectId}`
      }));
    } catch (error) {
      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        error: error instanceof Error ? error.message : "No se pudo eliminar sujeto."
      }));
    }
  }, [apiUrl, refreshCaptures]);

  const loadSessionCsv = useCallback(async ({ subjectId, sessionId }) => {
    const requestId = ++sessionLoadIdRef.current;
    const isCurrent = () => mountedRef.current && requestId === sessionLoadIdRef.current;
    if (!mountedRef.current) return null;
    sessionLoadStateRef.current = { pending: true, error: null, lastAction: null, subjectId, sessionId };
    setCaptureState((previous) => ({
      ...previous,
      loading: true,
      error: null,
      lastAction: null
    }));

    try {
      const csvText = await requestText(
        apiUrl,
        `/api/captures/subjects/${encodePath(subjectId)}/sessions/${encodePath(sessionId)}/csv`
      );

      if (!isCurrent()) return null;
      return {
        requestId,
        csvText,
        fileName: `${subjectId}_${sessionId}_samples.csv`,
        analyticalDescriptor: { captureId: `local-capture:${subjectId}/${sessionId}` }
      };
    } catch (error) {
      if (!isCurrent()) return null;
      const message = error instanceof Error ? error.message : "No se pudo cargar la captura.";
      sessionLoadStateRef.current = { pending: false, error: message, lastAction: null };
      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        error: message
      }));

      return null;
    }
  }, [apiUrl]);

  useEffect(() => {
    refreshCaptures();
  }, [refreshCaptures]);

  useEffect(() => {
    if (!captureState.error && !captureState.lastAction) {
      return undefined;
    }

    const timeoutId = window.setTimeout(() => {
      setCaptureState((previous) => ({
        ...previous,
        error: null,
        lastAction: null
      }));
    }, captureState.error ? 7000 : 4500);

    return () => window.clearTimeout(timeoutId);
  }, [captureState.error, captureState.lastAction]);

  return useMemo(() => ({
    apiUrl,
    captureState: {
      ...captureState,
      sessions: flattenSessions(captureState.subjects)
    },
    refreshCaptures,
    startCapture,
    stopCapture,
    deleteSession,
    deleteSubject,
    loadSessionCsv,
    completeSessionLoad,
    invalidateSessionLoad
  }), [
    apiUrl,
    captureState,
    refreshCaptures,
    startCapture,
    stopCapture,
    deleteSession,
    deleteSubject,
    loadSessionCsv,
    completeSessionLoad,
    invalidateSessionLoad
  ]);
}
