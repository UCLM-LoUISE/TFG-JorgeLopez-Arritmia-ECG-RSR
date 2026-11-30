export const MAX_BUFFER_SIZE = 12000;
export const RECENT_STATS_WINDOW = 800;
// Un periodo MQTT de 100 ms y 50 ms de margen visual. No es latencia extremo a extremo.
export const LIVE_PLAYOUT_DELAY_MS = 150;

export const INITIAL_MONITOR_STATS = {
  bufferCount: 0,
  receivedCount: 0,
  droppedCount: 0,
  minValue: null,
  maxValue: null,
  spread: null,
  acquisitionSamplingRateHz: null,
  effectiveSamplingRateHz: null,
  gapCount: 0,
  maxGapMs: null,
  deviceDroppedSamples: null,
  publishIntervalMs: null,
  bufferDurationMs: 0,
  mode: "live",
  lastReceivedAt: null
};

export function toFiniteNumber(value, fallback = null) {
  if ((typeof value !== "number" && typeof value !== "string") ||
      (typeof value === "string" && value.trim() === "")) {
    return fallback;
  }

  const numericValue = Number(value);

  return Number.isFinite(numericValue) ? numericValue : fallback;
}

export function normalizeSample(rawSample, inheritedFields = {}) {
  if (!rawSample || typeof rawSample !== "object" || Array.isArray(rawSample)) {
    return null;
  }

  const sample = {
    ...inheritedFields,
    ...rawSample
  };
  const value = toFiniteNumber(sample.value);

  if (value === null) {
    return null;
  }

  return {
    ...sample,
    type: "ecg_sample",
    mode: sample.mode || inheritedFields.mode || "live",
    value,
    sample_index: toFiniteNumber(sample.sample_index),
    time_ms: toFiniteNumber(sample.time_ms),
    acquisition_sampling_rate_hz: toFiniteNumber(sample.acquisition_sampling_rate_hz),
    publish_interval_ms: toFiniteNumber(sample.publish_interval_ms)
  };
}

export function samplesFromMessage(message) {
  if (message?.type === "ecg_sample") {
    const sample = normalizeSample(message);
    return sample ? [sample] : [];
  }

  if (message?.type !== "ecg_batch" || !Array.isArray(message.samples)) {
    return [];
  }

  const { samples, type: _type, ...batchFields } = message;
  return samples.map((sample) => normalizeSample(sample, batchFields)).filter(Boolean);
}

function median(values) {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return (sorted[middle] + sorted[Math.floor((sorted.length - 1) / 2)]) / 2;
}

export function expectedSampleIntervalMs(samples) {
  const latest = samples[samples.length - 1];
  const nominalHz = toFiniteNumber(latest?.acquisition_sampling_rate_hz);
  const nominalMs = nominalHz > 0 ? 1000 / nominalHz : null;
  const deltas = [];

  for (let index = Math.max(1, samples.length - RECENT_STATS_WINDOW); index < samples.length; index += 1) {
    const previous = samples[index - 1];
    const current = samples[index];
    if (Number.isFinite(previous?.time_ms) && Number.isFinite(current?.time_ms)) {
      const delta = current.time_ms - previous.time_ms;
      if (delta > 0) deltas.push(delta);
    }
  }

  const observedMs = median(deltas);
  // La mediana puede afinar a la baja; nunca convierte 100 ms recibidos en continuidad a 200 Hz.
  return nominalMs === null ? observedMs : Math.min(nominalMs, observedMs ?? nominalMs);
}

export function isSampleDiscontinuity(previous, current, expectedIntervalMs) {
  if (!previous || !current || !Number.isFinite(previous.time_ms) ||
      !Number.isFinite(current.time_ms) || current.time_source === "adjusted" ||
      previous.time_source === "adjusted") return true;

  for (const field of ["device_id", "session_id"]) {
    if (previous[field] !== current[field]) return true;
  }

  const delta = current.time_ms - previous.time_ms;
  // Hasta tres intervalos toleran jitter; mayores huecos no se unen ni sirven para R-R.
  if (delta <= 0 || !(expectedIntervalMs > 0) || delta > expectedIntervalMs * 3) return true;

  return Number.isFinite(previous.sample_index) && Number.isFinite(current.sample_index) &&
    current.sample_index !== previous.sample_index + 1;
}

// El buffer conserva RAW de épocas anteriores, pero sus tiempos no comparten el eje actual.
export function latestTimelineStart(samples) {
  for (let index = samples.length - 1; index > 0; index -= 1) {
    const previous = samples[index - 1];
    const current = samples[index];
    if (previous.device_id !== current.device_id || previous.session_id !== current.session_id ||
        (Number.isFinite(previous.time_ms) && Number.isFinite(current.time_ms) &&
         current.time_ms <= previous.time_ms)) return index;
  }
  return 0;
}

// Reloj visual acotado sobre el buffer RAW existente: ni cola adicional ni muestras nuevas.
// El consumidor omite las muestras futuras respecto al cursor y conserva sus valores originales.
export function advanceLivePlayout(clock, latestSample, now) {
  const latestTime = latestSample?.time_ms;
  if (!Number.isFinite(latestTime) || !Number.isFinite(now)) return null;

  const reset = !clock || latestTime < clock.latestTime ||
    latestSample.device_id !== clock.deviceId || latestSample.session_id !== clock.sessionId;
  const projected = reset ? latestTime - LIVE_PLAYOUT_DELAY_MS : clock.timeMs + Math.max(0, now - clock.wallMs);
  // Reanclar tras suspensión/backlog mantiene el retraso local acotado; nunca interpola el hueco.
  const timeMs = Math.min(latestTime, Math.max(projected, latestTime - LIVE_PLAYOUT_DELAY_MS));

  return {
    timeMs,
    wallMs: now,
    latestTime,
    deviceId: latestSample.device_id,
    sessionId: latestSample.session_id
  };
}

export function trimBuffer(buffer) {
  if (buffer.length <= MAX_BUFFER_SIZE) {
    return 0;
  }

  const droppedCount = buffer.length - MAX_BUFFER_SIZE;
  buffer.splice(0, droppedCount);

  return droppedCount;
}

export function appendSamples(bufferRef, samples) {
  const buffer = bufferRef.current;
  buffer.push(...samples);

  return trimBuffer(buffer);
}

export function buildMonitorStats(buffer, receivedCount, droppedCount) {
  if (buffer.length === 0) {
    return {
      ...INITIAL_MONITOR_STATS,
      receivedCount,
      droppedCount
    };
  }

  const latestSample = buffer[buffer.length - 1];
  const timelineStart = latestTimelineStart(buffer);
  const firstSample = buffer[timelineStart];
  const recentStart = Math.max(timelineStart, buffer.length - RECENT_STATS_WINDOW);

  let minValue = Infinity;
  let maxValue = -Infinity;

  for (let index = recentStart; index < buffer.length; index += 1) {
    const { value } = buffer[index];

    if (Number.isFinite(value)) {
      minValue = Math.min(minValue, value);
      maxValue = Math.max(maxValue, value);
    }
  }

  const hasRange = Number.isFinite(minValue) && Number.isFinite(maxValue);
  const hasDuration =
    Number.isFinite(latestSample.time_ms) && Number.isFinite(firstSample.time_ms);
  const expectedIntervalMs = expectedSampleIntervalMs(buffer);
  let gapCount = 0;
  let maxGapMs = null;
  let timingStart = recentStart;
  for (let index = recentStart + 1; index < buffer.length; index += 1) {
    const previous = buffer[index - 1];
    const current = buffer[index];
    const delta = Number.isFinite(previous.time_ms) && Number.isFinite(current.time_ms)
      ? current.time_ms - previous.time_ms : null;
    if (delta === null || delta <= 0 || previous.device_id !== current.device_id ||
        previous.session_id !== current.session_id ||
        (previous.time_source && previous.time_source !== "recorded") ||
        (current.time_source && current.time_source !== "recorded")) {
      timingStart = index;
      gapCount = 0;
      maxGapMs = null;
    } else {
      maxGapMs = Math.max(maxGapMs, delta);
      if (isSampleDiscontinuity(previous, current, expectedIntervalMs)) gapCount += 1;
    }
  }
  const recentDurationMs = latestSample.time_ms - buffer[timingStart].time_ms;

  return {
    bufferCount: buffer.length,
    receivedCount,
    droppedCount,
    minValue: hasRange ? Math.round(minValue) : null,
    maxValue: hasRange ? Math.round(maxValue) : null,
    spread: hasRange ? Math.round(maxValue - minValue) : null,
    acquisitionSamplingRateHz: latestSample.acquisition_sampling_rate_hz,
    effectiveSamplingRateHz: Number.isFinite(recentDurationMs) && recentDurationMs > 0
      ? (buffer.length - timingStart - 1) * 1000 / recentDurationMs : null,
    gapCount,
    maxGapMs,
    deviceDroppedSamples: toFiniteNumber(latestSample.dropped_samples),
    publishIntervalMs: latestSample.publish_interval_ms,
    bufferDurationMs: hasDuration ? latestSample.time_ms - firstSample.time_ms : 0,
    mode: latestSample.mode || "live",
    lastReceivedAt: latestSample.received_at || null
  };
}
