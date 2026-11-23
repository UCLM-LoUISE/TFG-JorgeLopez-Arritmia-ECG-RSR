import { toFiniteNumber } from "./ecgStream.js";

const DEFAULT_STALE_AFTER_MS = 3000;
const STALE_INTERVAL_MULTIPLIER = 5;
const MIN_BACKLOG_MS = 500;

// One timing baseline per WebSocket. Source millis and receipt time are compared
// as elapsed intervals, so their absolute origins do not have to match.
export function createLiveBacklogTracker() {
  let previous = null;
  let transportLagMs = 0;
  let steadyDeliveryMs = 0;
  return function hasLiveBacklog(first, last = first) {
    const interval = toFiniteNumber(first.publish_interval_ms);
    const threshold = Math.max(MIN_BACKLOG_MS, 2 * (interval ?? 0));
    const oldestAge = toFiniteNumber(first.oldest_sample_age_ms);
    const depth = toFiniteNumber(first.queue_depth);
    const hz = toFiniteNumber(first.acquisition_sampling_rate_hz);
    const queueAge = oldestAge !== null && oldestAge >= 0 ? oldestAge
      : depth > 0 && hz > 0 ? (depth - 1) * 1000 / hz : null;
    const prior = previous;
    previous = last;
    const arrival = toTimestamp(last.received_at);
    const priorArrival = toTimestamp(prior?.received_at);
    const continuous = prior && first.device_id && first.session_id &&
      prior.device_id === first.device_id && prior.session_id === first.session_id &&
      last.device_id === first.device_id && last.session_id === first.session_id &&
      Number.isSafeInteger(prior.sample_index) && first.sample_index === prior.sample_index + 1 &&
      Number.isFinite(prior.time_ms) && Number.isFinite(first.time_ms) && first.time_ms > prior.time_ms &&
      Number.isFinite(last.time_ms) && last.time_ms >= first.time_ms &&
      arrival !== null && priorArrival !== null && arrival >= priorArrival;
    if (!continuous || queueAge === null) {
      transportLagMs = 0;
      steadyDeliveryMs = 0;
      return queueAge > threshold;
    }

    const deliveryMs = arrival - priorArrival;
    const delta = deliveryMs - (last.time_ms - prior.time_ms);
    // A batch can already be in TCP when its small queue snapshot is delivered.
    // Carry the measured delay until subsequent original samples catch up.
    if (transportLagMs > 0 || delta > threshold) {
      transportLagMs = Math.max(0, transportLagMs + delta);
    }
    // Fresh FIFO snapshots at ordinary cadence over a full second (or two
    // thresholds) establish a new baseline after a wall-clock step/suspension.
    // Never accumulate steady-state clock drift into a new incident.
    const nearCadence = Math.abs(delta) <= (interval > 0 ? interval : 100) / 2 && deliveryMs <= threshold;
    steadyDeliveryMs = transportLagMs > threshold && queueAge <= threshold && nearCadence
      ? steadyDeliveryMs + deliveryMs : 0;
    if (transportLagMs <= threshold || steadyDeliveryMs >= 2 * threshold) {
      transportLagMs = 0;
      steadyDeliveryMs = 0;
    }
    return queueAge > threshold || transportLagMs > threshold;
  };
}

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
  publishIntervalMs,
  liveBacklog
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

  if (liveBacklog) {
    return {
      label: "Recuperando el directo",
      shortLabel: "RECUPERANDO",
      tone: "standby",
      description: "Están llegando muestras con retraso. El trazado se reanudará cuando se alcance el directo."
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
  publishIntervalMs = null,
  liveBacklog = false
} = {}) {
  if (mode === "replay") {
    return replayRuntimeState(replayState);
  }

  return liveRuntimeState({
    connection,
    sampleCount,
    lastReceivedAt,
    now,
    publishIntervalMs,
    liveBacklog
  });
}
