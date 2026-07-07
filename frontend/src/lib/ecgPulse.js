const DEFAULT_OPTIONS = {
  lookbackMs: 10000,
  minPeakDistanceMs: 300,
  maxRrIntervalMs: 2200,
  minRrIntervalMs: 300,
  minSignalRange: 35,
  thresholdRatio: 0.65,
  averageWindow: 3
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

function getRecentTimedSamples(samples, options) {
  const timedSamples = Array.isArray(samples) ? samples.filter(isValidSample) : [];

  if (timedSamples.length === 0 || !Number.isFinite(options.lookbackMs)) {
    return timedSamples;
  }

  const latestSample = timedSamples[timedSamples.length - 1];
  const minTimeMs = latestSample.time_ms - options.lookbackMs;

  return timedSamples.filter((sample) => sample.time_ms >= minTimeMs);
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

export function detectExperimentalPeaks(samples, options = {}) {
  const resolvedOptions = getOptions(options);
  const timedSamples = getRecentTimedSamples(samples, resolvedOptions);
  const range = getSignalRange(timedSamples);

  if (
    timedSamples.length < 3 ||
    !Number.isFinite(range.spread) ||
    range.spread < resolvedOptions.minSignalRange
  ) {
    return {
      label: "experimental",
      threshold: null,
      signalRange: range,
      peaks: []
    };
  }

  const threshold = range.min + range.spread * resolvedOptions.thresholdRatio;
  const peaks = [];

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

    const peak = {
      label: "experimental",
      type: "experimental_r_peak",
      sample_index: current.sample_index,
      time_ms: current.time_ms,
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
    peaks
  };
}

export function estimateRrIntervals(peaks, options = {}) {
  const resolvedOptions = getOptions(options);
  const intervals = [];

  for (let index = 1; index < peaks.length; index += 1) {
    const previous = peaks[index - 1];
    const current = peaks[index];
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
  const acceptedIntervals = rrIntervals.filter((interval) => interval.accepted);
  const recentIntervals = acceptedIntervals.slice(-resolvedOptions.averageWindow);
  const latestInterval = acceptedIntervals[acceptedIntervals.length - 1] || null;

  if (recentIntervals.length === 0 || !latestInterval) {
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

  return {
    label: "experimental",
    nonDiagnostic: true,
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
