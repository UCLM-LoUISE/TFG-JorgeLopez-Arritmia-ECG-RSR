export const MAX_BUFFER_SIZE = 12000;
export const RECENT_STATS_WINDOW = 800;

export const INITIAL_MONITOR_STATS = {
  bufferCount: 0,
  receivedCount: 0,
  droppedCount: 0,
  minValue: null,
  maxValue: null,
  spread: null,
  acquisitionSamplingRateHz: null,
  publishIntervalMs: null,
  bufferDurationMs: 0,
  mode: "live",
  lastReceivedAt: null
};

export function toFiniteNumber(value, fallback = null) {
  const numericValue = Number(value);

  return Number.isFinite(numericValue) ? numericValue : fallback;
}

export function normalizeSample(rawSample, inheritedFields = {}) {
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
  const firstSample = buffer[0];
  const recentStart = Math.max(0, buffer.length - RECENT_STATS_WINDOW);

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

  return {
    bufferCount: buffer.length,
    receivedCount,
    droppedCount,
    minValue: hasRange ? Math.round(minValue) : null,
    maxValue: hasRange ? Math.round(maxValue) : null,
    spread: hasRange ? Math.round(maxValue - minValue) : null,
    acquisitionSamplingRateHz: latestSample.acquisition_sampling_rate_hz,
    publishIntervalMs: latestSample.publish_interval_ms,
    bufferDurationMs: hasDuration ? latestSample.time_ms - firstSample.time_ms : 0,
    mode: latestSample.mode || "live",
    lastReceivedAt: latestSample.received_at || null
  };
}
