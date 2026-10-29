/** Trace the existing estimator without changing its numerical result.
 * This is NOT a new detector. Window-based decisions remain explicitly provisional.
 * Bounded revisions expose removals instead of pretending the past is immutable. */
export const PULSE_EVIDENCE_SCHEMA = 'pulse_evidence/1.0.0';
export const HISTORICAL_ALGORITHM = 'historical_positive_maxima/1.0.0';
const finite = Number.isFinite;
const id = (...parts) => JSON.stringify(parts);

export function createPulseEvidenceTracker() {
  let previous = null;
  let revisions = [];
  let withdrawn = [];
  let counters = { snapshots: 0, added: 0, withdrawn: 0, expired: 0 };
  function reset() {
    previous = null; revisions = []; withdrawn = [];
    counters = { snapshots: 0, added: 0, withdrawn: 0, expired: 0 };
  }
  function update(estimate, { sourceKey, segmentId, revision, lastTime, firstTime, identity = null, channel = null, resetReason = null }) {
    segmentId = String(segmentId);
    if (previous?.sourceKey !== sourceKey || previous?.segmentId !== segmentId) reset();
    if (previous?.revision === revision) return previous.result;
    const oldEvents = new Map((previous?.result.events || []).map(e => [e.event_id, e]));
    const events = (estimate.peaks || []).map(peak => {
      const eventId = id(HISTORICAL_ALGORITHM, sourceKey, segmentId, peak.sample_index ?? null, peak.time_ms);
      return { ...peak, event_id: eventId, source_key: sourceKey, segment_id: segmentId,
        identity, channel, revision, algorithm_version: HISTORICAL_ALGORITHM,
        status: 'algorithm_accepted', finality: 'provisional', t_event: peak.time_ms,
        available_time_ms: oldEvents.get(eventId)?.available_time_ms ?? lastTime,
        fiducial_kind: 'historical_positive_maximum',
        quality_reason: 'Máximo aceptado por el detector histórico; no identifica una R anatómica y puede revisarse.' };
    });
    const bySample = new Map(events.map(e => [id(e.sample_index ?? null, e.time_ms), e]));
    const rrIntervals = (estimate.rrIntervals || []).map(interval => {
      const a = bySample.get(id(interval.start_sample_index ?? null, interval.start_time_ms));
      const b = bySample.get(id(interval.end_sample_index ?? null, interval.end_time_ms));
      // A provenance mismatch must not masquerade as a valid measured interval.
      const linked = Boolean(a && b && b.time_ms - a.time_ms === interval.interval_ms);
      const accepted = linked && interval.accepted === true;
      return { ...interval, interval_id: id(a?.event_id ?? null, b?.event_id ?? null),
        start_event_id: a?.event_id ?? null, end_event_id: b?.event_id ?? null,
        source_key: sourceKey, segment_id: segmentId, revision,
        event_revisions: [revision, revision], continuity: linked ? 'same_segment' : 'unverified',
        accepted, state: !linked ? 'invalid_link' : accepted ? 'accepted' : 'out_of_scope',
        reason: !linked ? 'Extremos no verificables' : accepted
          ? 'Aceptado por el rango técnico histórico; no validación fisiológica'
          : 'Fuera del alcance técnico de 300–2200 ms',
        instantaneous_bpm: accepted ? 60000 / interval.interval_ms : null };
    });
    const support = finite(estimate.pulseBpm) && estimate.intervalsUsed > 0
      ? rrIntervals.slice(-estimate.intervalsUsed) : [];
    const supportValid = support.length > 0 && support.every(i => i.accepted);
    const mean = supportValid ? support.reduce((s, i) => s + i.interval_ms, 0) / support.length : null;
    const supportConsistent = !finite(estimate.pulseBpm) || supportValid &&
      Math.abs(60000 / mean - estimate.pulseBpm) <= 1e-9;
    const newest = rrIntervals.at(-1);
    const currentInterval = newest?.accepted && finite(lastTime) && lastTime >= newest.end_time_ms &&
      lastTime - newest.end_time_ms <= 2200;
    const lastEvent = events.at(-1);
    const availability = !estimate.quality?.sufficient
      ? { state: 'quality_unavailable', reason: estimate.quality?.reason || 'Calidad no acreditada para el estimador' }
      : lastEvent && lastTime - lastEvent.time_ms > 2200
        ? { state: 'no_recent_event', reason: 'Último evento no reciente; estimación caducada.' }
        : newest && !newest.accepted
          ? { state: 'out_of_scope', reason: 'Último intervalo fuera del alcance técnico de 300–2200 ms.' }
          : !lastEvent
            ? { state: 'no_events', reason: 'No se han localizado eventos utilizables.' }
            : finite(estimate.pulseBpm)
              ? { state: 'available', reason: 'Estimación experimental con tres intervalos enlazados.' }
              : { state: 'collecting_intervals', reason: 'Reuniendo tres intervalos consecutivos aceptados.' };
    const currentIds = new Set(events.map(e => e.event_id));
    const removed = [...oldEvents.values()].filter(e => !currentIds.has(e.event_id));
    const added = events.filter(e => !oldEvents.has(e.event_id));
    counters.snapshots++;
    counters.added += added.length;
    for (const event of removed) {
      const expired = finite(firstTime) && event.time_ms < firstTime;
      counters[expired ? 'expired' : 'withdrawn']++;
      withdrawn.push({ ...event, status: expired ? 'expired' : 'rejected',
        previous_revision: event.revision, revision, changed_at_time_ms: lastTime,
        quality_reason: expired ? 'Fuera del horizonte retenido'
          : 'Retirado por reevaluación de la ventana o sus guardas; no prueba de ausencia de latido' });
    }
    withdrawn = withdrawn.slice(-32);
    revisions.push({ revision, previous_revision: previous?.revision ?? null,
      source_time_ms: lastTime, added: added.length, removed: removed.length });
    revisions = revisions.slice(-16);
    const result = { ...estimate, evidenceSchema: PULSE_EVIDENCE_SCHEMA,
      algorithmVersion: HISTORICAL_ALGORITHM, revision, events, peaks: events, rrIntervals, availability,
      latestIntervalMs: currentInterval ? newest.interval_ms : null,
      instantaneousBpm: currentInterval ? newest.instantaneous_bpm : null,
      fcSupport: { interval_ids: supportConsistent ? support.map(i => i.interval_id) : [],
        event_ids: supportConsistent ? [...new Set(support.flatMap(i => [i.start_event_id, i.end_event_id]))] : [],
        start_time_ms: supportValid ? support[0].start_time_ms : null,
        end_time_ms: supportValid ? support.at(-1).end_time_ms : null,
        mean_rr_ms: mean, rule: '60000 / media de los tres últimos intervalos consecutivos aceptados', revision },
      diagnostics: { counters: { ...counters }, last_reset_reason: resetReason, revisions: revisions.map(r => ({ ...r })),
        events: withdrawn.map(e => ({ ...e })),
        scope: 'Revisiones publicadas: no incluye todos los máximos internos rechazados por el detector histórico.' } };
    if (!supportConsistent) {
      Object.assign(result, { pulseBpm: null, latestRrMs: null, intervalsUsed: 0, integrationStatus: 'error',
        latestIntervalMs: null, instantaneousBpm: null,
        availability: { state: 'integration_error', reason: 'El soporte de la FC no coincide con sus intervalos.' },
        quality: { sufficient: false, reason: 'El soporte de la FC no coincide con sus intervalos.' } });
    }
    previous = { sourceKey, segmentId, revision, result };
    return result;
  }
  return { update, reset };
}
