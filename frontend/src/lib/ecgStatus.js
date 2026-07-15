const DEFAULT_STALE_AFTER_MS = 3000;
const STALE_INTERVAL_MULTIPLIER = 5;

const REPLAY_STATES = {
  idle: {
    label: "Replay sin captura",
    shortLabel: "SIN CSV",
    tone: "standby",
    description: "Selecciona un archivo CSV o una captura local para preparar el replay."
  },
  loading: {
    label: "Cargando captura CSV",
    shortLabel: "CARGANDO",
    tone: "standby",
    description: "La captura se está leyendo y validando antes de reproducirse."
  },
  ready: {
    label: "Captura lista para reproducir",
    shortLabel: "CSV LISTO",
    tone: "replay",
    description: "La captura se ha validado y está preparada para iniciar el replay."
  },
  playing: {
    label: "Reproduciendo captura",
    shortLabel: "REPLAY",
    tone: "replay",
    description: "Las muestras del CSV se están enviando al visor ECG."
  },
  paused: {
    label: "Reproducción pausada",
    shortLabel: "PAUSADO",
    tone: "standby",
    description: "El replay conserva su posición y puede reanudarse."
  },
  finished: {
    label: "Reproducción finalizada",
    shortLabel: "FINALIZADO",
    tone: "standby",
    description: "Se han reproducido todas las muestras de la captura."
  },
  error: {
    label: "Error en la captura CSV",
    shortLabel: "CSV ERROR",
    tone: "offline",
    description: "La captura no se ha podido leer o validar. Revisa el archivo seleccionado."
  }
};

function toTimestamp(value) {
  if (value instanceof Date) {
    return value.getTime();
  }

  if (typeof value === "number") {
    return Number.isFinite(value) ? value : null;
  }

  if (typeof value !== "string" || value.trim() === "") {
    return null;
  }

  const timestamp = new Date(value).getTime();
  return Number.isFinite(timestamp) ? timestamp : null;
}

function replayRuntimeState(replayState = {}) {
  const status = replayState.status || "idle";
  const state = REPLAY_STATES[status] || REPLAY_STATES.idle;

  if (status !== "error" || !replayState.error) {
    return state;
  }

  return {
    ...state,
    description: replayState.error
  };
}

function disconnectedRuntimeState(connection) {
  const phase = connection.websocketPhase;

  if (phase === "disabled") {
    return {
      label: "Fuente directa desactivada",
      shortLabel: "DIRECTO OFF",
      tone: "standby",
      description: "La conexión directa está desactivada mientras se utiliza otra fuente."
    };
  }

  if (phase === "connecting") {
    return {
      label: "Conectando con el backend",
      shortLabel: "CONECTANDO",
      tone: "standby",
      description: "El navegador está abriendo la conexión WebSocket con el backend."
    };
  }

  if (phase === "reconnecting") {
    const attempt = Number.isFinite(connection.reconnectAttempt)
      ? connection.reconnectAttempt
      : null;

    return {
      label: "Reconectando con el backend",
      shortLabel: "RECONECTANDO",
      tone: "standby",
      description: attempt && attempt > 0
        ? `La conexión WebSocket se ha interrumpido. Reintento automático ${attempt}.`
        : "La conexión WebSocket se ha interrumpido y se reintentará automáticamente."
    };
  }

  if (phase === "unavailable") {
    return {
      label: "Backend no disponible",
      shortLabel: "SIN BACKEND",
      tone: "offline",
      description: connection.error ||
        "No se puede establecer la conexión WebSocket con el backend. Se reintentará automáticamente."
    };
  }

  return {
    label: "Backend no disponible",
    shortLabel: "SIN BACKEND",
    tone: "offline",
    description: connection.error ||
      "No se puede establecer la conexión WebSocket con el backend."
  };
}

function liveRuntimeState({
  connection = {},
  sampleCount = 0,
  lastReceivedAt,
  now,
  publishIntervalMs
}) {
  if (!connection.websocketConnected) {
    return disconnectedRuntimeState(connection);
  }

  if (!connection.mqttConnected) {
    return {
      label: "MQTT no disponible",
      shortLabel: "SIN MQTT",
      tone: "standby",
      description: "El WebSocket está conectado, pero el backend no confirma conexión MQTT."
    };
  }

  const lastReceivedTimestamp = toTimestamp(lastReceivedAt);

  if (!Number.isFinite(sampleCount) || sampleCount <= 0 || lastReceivedTimestamp === null) {
    return {
      label: "Esperando muestras",
      shortLabel: "ESPERANDO",
      tone: "standby",
      description: "WebSocket y MQTT están disponibles. Esperando la primera muestra válida."
    };
  }

  const currentTimestamp = toTimestamp(now) ?? Date.now();
  const interval = Number(publishIntervalMs);
  const staleAfterMs = Number.isFinite(interval) && interval > 0
    ? Math.max(DEFAULT_STALE_AFTER_MS, interval * STALE_INTERVAL_MULTIPLIER)
    : DEFAULT_STALE_AFTER_MS;
  const sampleAgeMs = Math.max(0, currentTimestamp - lastReceivedTimestamp);

  if (sampleAgeMs > staleAfterMs) {
    return {
      label: "Sin muestras recientes",
      shortLabel: "SIN DATOS",
      tone: "standby",
      description: "WebSocket y MQTT siguen disponibles, pero no han llegado muestras recientes. La causa no puede atribuirse al dispositivo desde la web."
    };
  }

  return {
    label: "Recibiendo muestras",
    shortLabel: "DIRECTO",
    tone: "live",
    description: "WebSocket y MQTT están disponibles y el visor recibe muestras ECG experimentales."
  };
}

export function deriveRuntimeState({
  mode = "live",
  connection = {},
  replayState = {},
  sampleCount = 0,
  lastReceivedAt = null,
  now = Date.now(),
  publishIntervalMs = null
} = {}) {
  if (mode === "replay") {
    return replayRuntimeState(replayState);
  }

  return liveRuntimeState({
    connection,
    sampleCount,
    lastReceivedAt,
    now,
    publishIntervalMs
  });
}
