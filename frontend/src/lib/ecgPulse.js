import { expectedSampleIntervalMs, isSampleDiscontinuity } from "./ecgStream.js";

export const MAX_RR_INTERVAL_MS = 2200;
export const MIN_PEAK_DISTANCE_MS = 300;

const DEFAULT_OPTIONS = {
  lookbackMs: 10000,
  minPeakDistanceMs: MIN_PEAK_DISTANCE_MS,
  maxRrIntervalMs: MAX_RR_INTERVAL_MS,
  minRrIntervalMs: 300,
  minSignalRange: 35,
  thresholdRatio: 0.65,
  averageWindow: 3,
  minIntervals: 3,
  minAnalysisDurationMs: 2000,
  recentQualityWindowMs: 1000,
  // Guardas conservadoras del prototipo, no criterios QRS ni un SQI clínico validado.
  maxSampleIntervalMs: 20,
  minPeakWidthMs: 20,
  maxPeakWidthMs: 180,
  saturationMargin: 2,
  maxRoughnessRatio: 0.25
};

function isValidSample(sample) {
  return Number.isFinite(sample?.value) && Number.isFinite(sample?.time_ms);
}

function getOptions(options = {}) {
  return {
    ...DEFAULT_OPTIONS,
    ...options
  };
}

export function isPulseEstimateStale(lastReceivedAt, now) {
  const receivedAt = typeof lastReceivedAt === "string" && lastReceivedAt.trim()
    ? Date.parse(lastReceivedAt) : null;
  return !Number.isFinite(receivedAt) || !Number.isFinite(now) ||
    now - receivedAt > DEFAULT_OPTIONS.maxRrIntervalMs;
}

// Expose the existing receipt policy to presentation timers; no detector change.
export function pulseReceiptExpiryAt(lastReceivedAt) {
  const receivedAt = typeof lastReceivedAt === "string" && lastReceivedAt.trim()
    ? Date.parse(lastReceivedAt) : NaN;
  return Number.isFinite(receivedAt) ? receivedAt + DEFAULT_OPTIONS.maxRrIntervalMs + 1 : null;
}

function getRecentTimedSamples(samples, options) {
  if (!Array.isArray(samples) || !isValidSample(samples[samples.length - 1])) return [];
  const minTimeMs = samples[samples.length - 1].time_ms - options.lookbackMs;
  let start = samples.length - 1;
  while (start >= 0 && isValidSample(samples[start]) && samples[start].time_ms >= minTimeMs) start -= 1;
  const recent = samples.slice(start + 1);
  const expectedIntervalMs = expectedSampleIntervalMs(recent);
  let segmentStart = 0;
  for (let index = 1; index < recent.length; index += 1) {
    if (isSampleDiscontinuity(recent[index - 1], recent[index], expectedIntervalMs)) segmentStart = index;
  }
  // Solo el último segmento permite un pulso actual. No se reutilizan R-R anteriores a un gap.
  return recent.slice(segmentStart);
}

function getSignalRange(samples) {
  let min = Infinity;
  let max = -Infinity;

  samples.forEach((sample) => {
    min = Math.min(min, sample.value);
    max = Math.max(max, sample.value);
  });

  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return {
      min: null,
      max: null,
      spread: null
    };
  }

  return {
    min,
    max,
    spread: max - min
  };
}

function getSignalVariation(samples) {
  const sortedValues = samples.map((sample) => sample.value).sort((a, b) => a - b);
  const robustRange = sortedValues[Math.floor((sortedValues.length - 1) * 0.95)] -
    sortedValues[Math.floor((sortedValues.length - 1) * 0.05)];
  let totalVariation = 0;
  for (let index = 1; index < samples.length; index += 1) {
    totalVariation += Math.abs(samples[index].value - samples[index - 1].value);
  }
  return { robustRange, meanVariation: totalVariation / (samples.length - 1) };
}

function assessExperimentalQuality(samples, range, options) {
  const insufficient = (reason) => ({ sufficient: false, reason });
  if (samples.length < 3) return insufficient("Continuidad insuficiente para estimar pulso.");
  if (samples.some((sample) => sample.time_source && sample.time_source !== "recorded")) {
    return insufficient("El tiempo fue generado o ajustado; solo se permite visualizarlo.");
  }
  const latestSample = samples[samples.length - 1];
  // Edad de la primera lectura del lote al prepararlo, no latencia extremo a extremo.
  // Guarda conservadora de actualidad en Directo; Replay analiza el tiempo registrado.
  if (latestSample.mode !== "replay" && Number.isFinite(latestSample.oldest_sample_age_ms) &&
      latestSample.oldest_sample_age_ms > options.maxRrIntervalMs) {
    return insufficient("Datos recibidos con retraso; no se estima pulso actual hasta recuperar el directo.");
  }
  const intervalMs = expectedSampleIntervalMs(samples);
  if (!(intervalMs > 0) || intervalMs > options.maxSampleIntervalMs) {
    return insufficient("Cadencia temporal insuficiente para este detector experimental.");
  }
  const latestTime = latestSample.time_ms;
  if (latestTime - samples[0].time_ms < options.minAnalysisDurationMs) {
    return insufficient("Se necesitan al menos 2 s continuos antes de estimar pulso.");
  }
  if (samples.some((sample) => sample.value <= options.saturationMargin ||
      sample.value >= 1023 - options.saturationMargin)) {
    return insufficient("Saturación ADC o señal fuera de rango.");
  }
  const recentSamples = samples.filter((sample) =>
    sample.time_ms >= latestTime - options.recentQualityWindowMs);
  const recentRange = getSignalRange(recentSamples);
  if (range.spread < options.minSignalRange || recentRange.spread < options.minSignalRange) {
    return insufficient("Señal reciente prácticamente plana o de amplitud insuficiente.");
  }
  const variation = getSignalVariation(samples);
  const recentVariation = getSignalVariation(recentSamples);
  // Una cola ruidosa no puede quedar diluida por los segundos anteriores de señal estable.
  if (variation.robustRange < options.minSignalRange ||
      variation.meanVariation > variation.robustRange * options.maxRoughnessRatio ||
      recentVariation.meanVariation > recentVariation.robustRange * options.maxRoughnessRatio) {
    return insufficient("Ruido o impulsos dominantes; calidad insuficiente para estimar pulso.");
  }
  return { sufficient: true, reason: "Guardas experimentales superadas; no implica calidad clínica." };
}

export function detectExperimentalPeaks(samples, options = {}) {
  const resolvedOptions = getOptions(options);
  const timedSamples = getRecentTimedSamples(samples, resolvedOptions);
  const range = getSignalRange(timedSamples);
  const quality = assessExperimentalQuality(timedSamples, range, resolvedOptions);

  if (
    !quality.sufficient
  ) {
    return {
      label: "experimental",
      threshold: null,
      signalRange: range,
      quality,
      peaks: []
    };
  }

  const threshold = range.min + range.spread * resolvedOptions.thresholdRatio;
  const peaks = [];
  const intervalMs = expectedSampleIntervalMs(timedSamples);

  for (let index = 1; index < timedSamples.length - 1; index += 1) {
    const previous = timedSamples[index - 1];
    const current = timedSamples[index];
    const next = timedSamples[index + 1];
    const isLocalMaximum =
      current.value >= previous.value &&
      current.value >= next.value &&
      (current.value > previous.value || current.value > next.value);

    if (!isLocalMaximum || current.value < threshold) {
      continue;
    }

    let left = index;
    let right = index;
    while (left > 0 && timedSamples[left - 1].value >= threshold) left -= 1;
    while (right < timedSamples.length - 1 && timedSamples[right + 1].value >= threshold) right += 1;
    const widthMs = timedSamples[right].time_ms - timedSamples[left].time_ms + intervalMs;
    if (widthMs < resolvedOptions.minPeakWidthMs || widthMs > resolvedOptions.maxPeakWidthMs) continue;

    const peak = {
      label: "experimental",
      type: "experimental_r_peak",
      sample_index: current.sample_index,
      time_ms: current.time_ms,
      segment_start_time_ms: timedSamples[0].time_ms,
      value: current.value,
      threshold,
      source: current.source || "A0",
      confidence: "low"
    };
    const previousPeak = peaks[peaks.length - 1];

    if (
      previousPeak &&
      peak.time_ms - previousPeak.time_ms < resolvedOptions.minPeakDistanceMs
    ) {
      if (peak.value > previousPeak.value) {
        peaks[peaks.length - 1] = peak;
      }

      continue;
    }

    peaks.push(peak);
  }

  return {
    label: "experimental",
    threshold,
    signalRange: range,
    quality,
    peaks
  };
}

export function estimateRrIntervals(peaks, options = {}) {
  const resolvedOptions = getOptions(options);
  const intervals = [];

  for (let index = 1; index < peaks.length; index += 1) {
    const previous = peaks[index - 1];
    const current = peaks[index];
    if (previous.segment_start_time_ms !== current.segment_start_time_ms) continue;
    const intervalMs = current.time_ms - previous.time_ms;

    if (!Number.isFinite(intervalMs) || intervalMs <= 0) {
      continue;
    }

    intervals.push({
      label: "experimental",
      type: "experimental_rr_interval",
      start_time_ms: previous.time_ms,
      end_time_ms: current.time_ms,
      start_sample_index: previous.sample_index,
      end_sample_index: current.sample_index,
      interval_ms: intervalMs,
      accepted:
        intervalMs >= resolvedOptions.minRrIntervalMs &&
        intervalMs <= resolvedOptions.maxRrIntervalMs
    });
  }

  return intervals;
}

export function estimatePulseFromRr(rrIntervals, options = {}) {
  const resolvedOptions = getOptions(options);
  // Un intervalo rechazado rompe la serie usada para promediar; no se rescatan números antiguos.
  let acceptedStart = 0;
  for (let index = 0; index < rrIntervals.length; index += 1) {
    if (!rrIntervals[index].accepted || !Number.isFinite(rrIntervals[index].interval_ms) ||
        rrIntervals[index].interval_ms <= 0) acceptedStart = index + 1;
  }
  const acceptedIntervals = rrIntervals.slice(acceptedStart);
  const recentIntervals = acceptedIntervals.slice(-resolvedOptions.averageWindow);
  const latestInterval = acceptedIntervals[acceptedIntervals.length - 1] || null;

  if (recentIntervals.length < resolvedOptions.minIntervals || !latestInterval) {
    return {
      label: "experimental",
      pulse_bpm: null,
      latest_rr_ms: null,
      average_rr_ms: null,
      intervals_used: 0,
      confidence: "insufficient_data"
    };
  }

  const averageRrMs =
    recentIntervals.reduce((total, interval) => total + interval.interval_ms, 0) /
    recentIntervals.length;

  return {
    label: "experimental",
    pulse_bpm: 60000 / averageRrMs,
    latest_rr_ms: latestInterval.interval_ms,
    average_rr_ms: averageRrMs,
    intervals_used: recentIntervals.length,
    confidence: "low"
  };
}

export function estimateExperimentalPulse(samples, options = {}) {
  const detection = detectExperimentalPeaks(samples, options);
  const rrIntervals = estimateRrIntervals(detection.peaks, options);
  const pulse = estimatePulseFromRr(rrIntervals, options);
  const latestTime = samples?.[samples.length - 1]?.time_ms;
  const lastPeakTime = detection.peaks[detection.peaks.length - 1]?.time_ms;
  if (Number.isFinite(lastPeakTime) && latestTime - lastPeakTime > getOptions(options).maxRrIntervalMs) {
    Object.assign(pulse, { pulse_bpm: null, latest_rr_ms: null, average_rr_ms: null,
      intervals_used: 0, confidence: "insufficient_data" });
  }

  return {
    label: "experimental",
    nonDiagnostic: true,
    quality: detection.quality,
    detection,
    peaks: detection.peaks,
    rrIntervals,
    pulse,
    peakCount: detection.peaks.length,
    latestRrMs: pulse.latest_rr_ms,
    averageRrMs: pulse.average_rr_ms,
    pulseBpm: pulse.pulse_bpm,
    intervalsUsed: pulse.intervals_used
  };
}
