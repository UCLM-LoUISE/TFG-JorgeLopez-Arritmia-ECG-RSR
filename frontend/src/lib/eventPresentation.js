// Presentation validates links; it never detects, relocates or invents events.
const finite = Number.isFinite;
const sameTime = (a, b) => finite(a) && finite(b) && Math.abs(a - b) <= 1e-6;
const named = value => typeof value === 'string' && value.length > 0;

export function resolveEventOverlay(events = [], intervals = [], revision = null) {
  const counts = new Map();
  for (const event of events) counts.set(event?.event_id, (counts.get(event?.event_id) || 0) + 1);
  const accepted = events.filter(event => named(event?.event_id) && counts.get(event.event_id) === 1 &&
    event.status === 'algorithm_accepted' && named(event.source_key) && named(event.segment_id) &&
    finite(event.time_ms) && sameTime(event.t_event, event.time_ms) && finite(event.value) &&
    (revision === null || event.revision === revision)).slice().sort((a, b) => a.time_ms - b.time_ms)
    .map((event, index) => ({ ...event, display_label: `E${index + 1}` }));
  const byId = new Map(accepted.map(event => [event.event_id, event]));
  const validIntervals = [];
  const intervalIds = new Set();
  for (const interval of intervals) {
    const start = byId.get(interval?.start_event_id), end = byId.get(interval?.end_event_id);
    if (!named(interval?.interval_id) || intervalIds.has(interval.interval_id) || !start || !end ||
        start.source_key !== end.source_key || start.segment_id !== end.segment_id ||
        start.source_key !== interval.source_key || start.segment_id !== interval.segment_id ||
        start.revision !== end.revision || start.revision !== interval.revision ||
        !(end.time_ms > start.time_ms) || !sameTime(interval.start_time_ms, start.time_ms) ||
        !sameTime(interval.end_time_ms, end.time_ms) || !sameTime(interval.interval_ms, end.time_ms - start.time_ms) ||
        accepted.some(event => event.source_key === start.source_key && event.segment_id === start.segment_id &&
          event.time_ms > start.time_ms && event.time_ms < end.time_ms)) continue;
    const usable = interval.accepted === true && interval.state === 'accepted';
    if (!usable && interval.state !== 'out_of_scope') continue;
    intervalIds.add(interval.interval_id);
    validIntervals.push({ ...interval, start, end, usable,
      provisional: start.finality === 'provisional' || end.finality === 'provisional' });
  }
  return { events: accepted, intervals: validIntervals };
}

export function resolveFcSupport(pulse) {
  const support = pulse?.fcSupport;
  if (!support || !Array.isArray(support.interval_ids) || support.interval_ids.length !== 3 ||
      new Set(support.interval_ids).size !== 3 || !Array.isArray(support.event_ids)) return null;
  const overlay = resolveEventOverlay(pulse.peaks, pulse.rrIntervals, support.revision);
  const byId = new Map(overlay.intervals.map(interval => [interval.interval_id, interval]));
  const intervals = support.interval_ids.map(id => byId.get(id));
  if (intervals.some(interval => !interval?.usable) ||
      intervals[0].end_event_id !== intervals[1].start_event_id ||
      intervals[1].end_event_id !== intervals[2].start_event_id) return null;
  const eventIds = [intervals[0].start_event_id, ...intervals.map(interval => interval.end_event_id)];
  const mean = intervals.reduce((sum, interval) => sum + interval.interval_ms, 0) / 3;
  if (support.event_ids.length !== 4 || eventIds.some((id, index) => id !== support.event_ids[index]) ||
      !sameTime(support.mean_rr_ms, mean) || !sameTime(support.start_time_ms, intervals[0].start_time_ms) ||
      !sameTime(support.end_time_ms, intervals[2].end_time_ms) ||
      !sameTime(pulse.pulseBpm, 60000 / mean)) return null;
  return { ...support, intervals, mean_rr_ms: mean };
}

export function eventTimeLabel(time) {
  return finite(time) ? `${(time / 1000).toLocaleString('es-ES', { maximumFractionDigits: 3 })} s` : '—';
}
