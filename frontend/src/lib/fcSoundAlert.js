import { MAX_RR_INTERVAL_MS, MIN_PEAK_DISTANCE_MS } from './ecgPulse.js';

// Experimental persistence for one uninterrupted source, measured in signal time.
export const FC_ALERT_MIN_ESTIMATES = 3;
export const FC_ALERT_MIN_DURATION_MS = 5000;
export const FC_ALERT_REMINDER_MS = 15000;
export const FC_ALERT_RECOVERY_ESTIMATES = 3;

export function createFcSoundAlert() {
  let lastEventId = null;
  let lastPredecessorId = null;
  let lastTimeMs = -Infinity;
  let rangeLower, rangeUpper;
  let episode = null;

  function reset(heldSupport) {
    lastEventId = heldSupport?.event_ids.at(-1) ?? null;
    lastPredecessorId = heldSupport?.event_ids.at(-2) ?? null;
    lastTimeMs = heldSupport?.end_time_ms ?? -Infinity;
    episode = null;
  }

  // eventId and timeMs identify the last accepted event supporting this estimate.
  // The caller resets on a source/clock change, seek, pause or loss of continuity.
  function update(reading, limits, realNowMs = performance.now()) {
    const { bpm, eventId, predecessorId, timeMs } = reading ?? {};
    const { lower, upper } = limits ?? {};
    if (!Number.isFinite(lower) || !Number.isFinite(upper) || lower <= 0 || upper <= lower ||
        !Number.isFinite(bpm) || bpm <= 0 || typeof eventId !== 'string' || !eventId ||
        !Number.isFinite(timeMs) || timeMs < 0 || !Number.isFinite(realNowMs)) {
      episode = null;
      return null;
    }
    if (lower !== rangeLower || upper !== rangeUpper) {
      episode = null;
      rangeLower = lower;
      rangeUpper = upper;
    }
    const side = bpm < lower ? 'low' : bpm > upper ? 'high' : null;
    // Reanalysing a growing peak can move its maximum and change its ID. A new beat must
    // be separated from the last counted maximum AND end a different inter-event interval.
    if (eventId === lastEventId || timeMs - lastTimeMs < MIN_PEAK_DISTANCE_MS ||
        (predecessorId != null && predecessorId === lastPredecessorId)) {
      if (episode?.count === 1 && timeMs < lastTimeMs && predecessorId != null && predecessorId !== lastPredecessorId) {
        // The detector withdrew the first event of this pending run. Its time no longer starts a qualification.
        episode = null;
      } else if (episode && side !== episode.side &&
          (episode.confirmedAtMs === null || timeMs < lastTimeMs || side !== null)) episode = null;
      else if (episode && side === episode.side) {
        episode.recoveryCount = 0;
        if (episode.count === 1) episode.startedAtMs = Math.max(episode.startedAtMs, timeMs);
      }
      return null;
    }
    if (timeMs - lastTimeMs > MAX_RR_INTERVAL_MS) episode = null;
    lastEventId = eventId;
    lastPredecessorId = predecessorId ?? null;
    lastTimeMs = timeMs;

    if (!side) {
      if (!episode) return null;
      episode.recoveryCount++;
      if (episode.confirmedAtMs === null || episode.recoveryCount >= FC_ALERT_RECOVERY_ESTIMATES) episode = null;
      return null;
    }
    if (episode?.side !== side) {
      episode = { side, startedAtMs: timeMs, count: 0, confirmedAtMs: null, lastEmissionRealMs: null, recoveryCount: 0 };
    }
    episode.recoveryCount = 0;
    const initial = episode.confirmedAtMs === null;
    if (initial) {
      episode.count++;
      if (episode.count < FC_ALERT_MIN_ESTIMATES || timeMs - episode.startedAtMs < FC_ALERT_MIN_DURATION_MS) return null;
      episode.confirmedAtMs = timeMs;
    } else if (realNowMs - episode.lastEmissionRealMs < FC_ALERT_REMINDER_MS) {
      return null;
    }
    // Reminders run on fresh evidence, never on a playback timer. Missed cues are not queued.
    episode.lastEmissionRealMs = realNowMs;
    return { kind: initial ? 'initial' : 'reminder', side, startedAtMs: episode.startedAtMs, confirmedAtMs: episode.confirmedAtMs, bpm };
  }

  function getConfirmedSide() {
    return episode?.confirmedAtMs != null ? episode.side : null;
  }

  return { update, reset, getConfirmedSide, getRecoveryCount: () => episode?.recoveryCount ?? 0 };
}

/** Apply exactly the same source, validity and clock boundaries in the UI and in capture replay tests. */
export function createFcSoundMonitor() {
  const detector = createFcSoundAlert();
  let tracking = null;

  function update({ context, reference, snapshot, monitoring }, realNowMs = performance.now()) {
    const support = snapshot?.support;
    if (!monitoring || !support) {
      tracking = null;
      detector.reset();
      return null;
    }
    const { lower, upper } = reference;
    const cursor = snapshot.sourceTimeMs ?? support.end_time_ms;
    if (!tracking || context !== tracking.context || lower !== tracking.lower || upper !== tracking.upper ||
        realNowMs - tracking.lastProgressRealMs > MAX_RR_INTERVAL_MS) {
      // Includes a stalled tab waking before a React invalidation could run. Only new samples renew supervision.
      tracking = { context, lower, upper, after: cursor, through: cursor, lastProgressRealMs: realNowMs };
      detector.reset();
    } else if (cursor > tracking.through) {
      tracking.through = cursor;
      tracking.lastProgressRealMs = realNowMs;
    }
    if (support.end_time_ms <= tracking.after) {
      detector.reset(support);
      return null;
    }
    return detector.update({ eventId: support.event_ids.at(-1), predecessorId: support.event_ids.at(-2),
      timeMs: support.end_time_ms, bpm: snapshot.value }, reference, realNowMs);
  }

  return { update, getConfirmedSide: detector.getConfirmedSide, getRecoveryCount: detector.getRecoveryCount };
}
