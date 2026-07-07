import { useCallback, useEffect, useMemo, useState } from "react";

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
    setCaptureState((previous) => ({
      ...previous,
      loading: true,
      error: null
    }));

    try {
      const csvText = await requestText(
        apiUrl,
        `/api/captures/subjects/${encodePath(subjectId)}/sessions/${encodePath(sessionId)}/csv`
      );

      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        lastAction: `Captura cargada correctamente: ${subjectId}/${sessionId}`,
        error: null
      }));

      return {
        csvText,
        fileName: `${subjectId}_${sessionId}_samples.csv`
      };
    } catch (error) {
      setCaptureState((previous) => ({
        ...previous,
        loading: false,
        error: error instanceof Error ? error.message : "No se pudo cargar la captura."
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
    loadSessionCsv
  }), [
    apiUrl,
    captureState,
    refreshCaptures,
    startCapture,
    stopCapture,
    deleteSession,
    deleteSubject,
    loadSessionCsv
  ]);
}
