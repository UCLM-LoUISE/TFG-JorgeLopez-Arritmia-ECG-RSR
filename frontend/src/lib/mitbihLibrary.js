import { createDemoWindows } from './mitbihDemo.js';
import { createSignalObservation } from './signalObservation.js';
import { INITIAL_MONITOR_STATS } from './ecgStream.js';
import { ownLibraryWindow } from './ownModelWindow.js';
import { temporalPolicy, V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';

const integer = Number.isSafeInteger;
const PAGE_BUSY_RETRY_MS = [100, 200, 400, 800];
const isReaderBusy = error => error?.status === 429 && ['replay_busy', 'LIBRARY_BUSY'].includes(error.code);
function waitForReader(milliseconds, signal) {
  if (signal.aborted) return Promise.resolve(false);
  return new Promise(resolve => {
    const finish = ready => { clearTimeout(timer); signal.removeEventListener('abort', cancel); resolve(ready); };
    const cancel = () => finish(false);
    const timer = setTimeout(() => finish(true), milliseconds);
    signal.addEventListener('abort', cancel, { once: true });
  });
}
export function librarySeekTick(percent, scope) {
  const value=Number(percent), start=scope?.start_tick, end=scope?.end_tick;
  if(!Number.isFinite(value) || !integer(start) || !integer(end) || end<=start) return null;
  return start+Math.round(Math.max(0,Math.min(100,value))/100*(end-start));
}
export function validateCatalog(data) {
  if (data?.schema !== 'mitbih_reference_catalog/1.0.0' || data.inference_authorized !== false ||
      !Array.isArray(data.records) || data.records.length !== 48 || new Set(data.records.map(r => r.record_id)).size !== 48) throw new Error('Catálogo MIT-BIH incoherente');
  for (const r of data.records) {
    if (!/^\d{3}$/.test(r.record_id) || !['train', 'validation', 'test', 'excluded'].includes(r.split) ||
        r.fs_hz !== 360 || r.samples_per_channel !== 650000 || !Array.isArray(r.channels) || r.channels.length !== 2 ||
        r.channels.some((c, i) => c.index !== i || !['MLII', 'V1', 'V2', 'V4', 'V5'].includes(c.name) || c.unit !== 'mV') ||
        typeof r.authorized !== 'boolean' || r.inference_authorized !== false || r.authorized &&
        (!['train', 'validation'].includes(r.split) || !r.scope?.amplitudes || !integer(r.scope.start_tick) || !integer(r.scope.end_tick) ||
          r.scope.start_tick < 0 || r.scope.end_tick > r.samples_per_channel || r.scope.end_tick <= r.scope.start_tick ||
          !(r.expires_at === null && r.view_policy === 'mitbih_local_development_view/1.0.0') && !Number.isFinite(Date.parse(r.expires_at)))) throw new Error('Registro del catálogo incoherente');
  }
  return data;
}

export function validatePage(page, record, channel, start, count) {
  const s = page?.signal, sample = s?.samples;
  if (page?.kind !== 'library_page' || page.artificial !== false || page.inference_authorized !== false ||
      page.start_tick !== start || page.end_tick !== start + count || count > 7200 || count < 1 ||
      page.source_end_tick !== record.samples_per_channel || page.scope?.start_tick !== record.scope.start_tick || page.scope.end_tick !== record.scope.end_tick ||
      page.expires_at !== record.expires_at || page.end_of_scope !== (page.end_tick === record.scope.end_tick) ||
      page.end_of_source !== (page.end_tick === record.samples_per_channel) ||
      s?.identity?.record_id !== record.record_id || s.identity.group_id !== record.group_id || s.split !== record.split ||
      s.identity.source_id !== `mitbih_original/1.0.0/${record.record_id}` || s.signal_epoch_id !== s.identity.source_id + '/epoch/0' ||
      s.channel?.index !== channel || s.channel.name !== record.channels[channel].name || s.channel.unit !== 'mV' ||
      s.timebase?.clock_id !== s.identity.source_id + '/clock/source-index' || s.timebase.ticks_per_second !== 360 || s.timebase.grid_origin_tick !== 0 || s.representation !== 'raw' ||
      !Array.isArray(sample?.values) || sample.values.length !== count || sample.time_ticks?.length !== count || sample.source_indices?.length !== count ||
      sample.values.some((v, i) => v !== null && (typeof v !== 'number' || !Number.isFinite(v)) || sample.time_ticks[i] !== start + i || sample.source_indices[i] !== start + i)) throw new Error('Página rechazada: identidad, soporte o valores incoherentes');
  if (page.annotations !== null) {
    if (!record.annotations_authorized || !Array.isArray(page.annotations) || page.annotations.length > count) throw new Error('Referencia fuera de permiso');
    let frontier = start;
    for (const row of page.annotations) {
      if (row.start_tick !== frontier || !integer(row.end_tick) || row.end_tick <= frontier || row.end_tick > start + count || row.label !== null && (typeof row.label !== 'string' || !/^\([A-Z0-9]+$/.test(row.label))) throw new Error('Referencia temporal incoherente');
      frontier = row.end_tick;
    }
    if (frontier !== start + count) throw new Error('Referencia incompleta');
  }
  return page;
}

export function referenceSummary(intervals, start, end, supportEnd) {
  if (!intervals) return { label: 'Referencia no disponible', eligible: false };
  if (end > supportEnd) return { label: 'Cola incompleta · sin ventana de 10 s', eligible: false };
  const rows = intervals.filter(r => r.start_tick < end && r.end_tick > start);
  let frontier = start;
  const labels = new Set();
  for (const row of rows) {
    if (row.start_tick > frontier || row.label === null) return { label: 'Referencia desconocida', eligible: false };
    frontier = Math.max(frontier, row.end_tick); labels.add(row.label);
  }
  if (frontier < end) return { label: 'Referencia desconocida', eligible: false };
  if (labels.size > 1) return { label: 'Ventana mixta', eligible: false };
  const label = [...labels][0];
  return ['(N', '(AFIB'].includes(label) ? { label: label.slice(1), eligible: true } : { label: `Ritmo distinto de N/AFIB · ${label || 'desconocido'}`, eligible: false };
}

/** One view-only source. Classification uses a separate, explicitly activated consumer of original samples.
 * RAW visible retention <=7200, up to two 3600-sample pages including prefetch.
 * Seek reads at most 7200 values independently of distance, never the prefix.
 */
export function createLibraryReplay({ readPage, onChange = () => {}, now = Date.now, onWindow = () => {}, onAnalyticalWindow = () => {}, onExpertWindow = null, onReset = () => {}, temporalPolicyRef = V3_DEFAULT_TEMPORAL_REF } = {}) {
  let presentationContext = null, temporalRef = temporalPolicyRef, expertSignal = null;
  // E5-C consumes the same original samples with its own fixed 10/10 policy.
  // Neither the V3 profile nor the visible chart width changes this support.
  const expertWindows = typeof onExpertWindow === 'function' ? createDemoWindows((row, signal) => {
    const window = ownLibraryWindow(row, signal, hasAnnotations ? intervals : null, comparisonProvenance(signal));
    window.execution_id = `expert-library-${generation}`;
    onExpertWindow(window);
  }) : null;
  const windows = createDemoWindows((window,signal) => {
    onWindow(window);
    const analyticalWindow = ownLibraryWindow(window,signal,hasAnnotations?intervals:null, comparisonProvenance(signal));
    // The visible binding comes from the same original-window producer as
    // inference. Pausing may retire its partial accumulator, but does not
    // reassign the accepted results over the samples still on screen.
    presentationContext = {
      source_ref: analyticalWindow.source_ref,
      signal_epoch_id: analyticalWindow.signal_epoch_id,
      clock_id: analyticalWindow.clock_id,
      channel_ref: analyticalWindow.channel_ref,
      execution_id: analyticalWindow.execution_id,
      ticks_per_second: analyticalWindow.timebase.ticks_per_second,
      window_policy_ref: analyticalWindow.window_policy_ref,
      temporal_policy_ref: analyticalWindow.temporal_policy_ref
    };
    onAnalyticalWindow(analyticalWindow);
  }, { temporalPolicyRef });
  const bufferRef = { current: [] }, observation = createSignalObservation({ referenceLeads: ['MLII', 'V1', 'V2', 'V4', 'V5'] });
  let record = null, demoRange = null, channel = 0, tick = 0, status = 'idle', error = null, speed = 1, generation = 0;
  let pending = null, controller = null, seeking = null, cache = new Map(), intervals = [], hasAnnotations = false, lastFed = null;
  let requests = 0, maxRetained = 0;
  // The playback range is narrower than, and never substitutes for, the
  // catalog authorization. HTTP pages are still checked against that grant.
  const playbackRange = () => demoRange || record?.scope || null;
  // A comparison-only authority sidecar follows already validated pages. The
  // common run binds independent V3/criterion builders without conflating
  // their execution IDs; reset/pause/seek/source replacement changes this run.
  const comparisonProvenance = signal => signal && record ? {
    schema: 'mitbih_reference_provenance/1',
    verified_by: 'mitbih_reference_catalog/1.0.0+library_page',
    authorized: record.authorized === true && record.annotations_authorized === true,
    source_ref: signal.identity.source_id, record_id: record.record_id, group_id: record.group_id, split: record.split,
    signal_epoch_id: signal.signal_epoch_id, clock_id: signal.timebase.clock_id,
    channel_ref: signal.channel.channel_id, channel_name: record.channels[channel].name, ticks_per_second: signal.timebase.ticks_per_second,
    producer_run_ref: `${signal.identity.source_id}/library-run/${generation}`,
    scope: { start_tick: record.scope.start_tick, end_tick: record.scope.end_tick, channel_index: channel, channels: [...record.scope.channels] },
    expires_at: record.expires_at, view_policy: record.view_policy ?? null
  } : null;
  const state = () => ({ record, channel, observation: observation.getState(), sampleBufferRef: bufferRef,
    playbackRange: record ? { start_tick: playbackRange().start_tick, end_tick: playbackRange().end_tick } : null,
    demoRange: demoRange ? { ...demoRange } : null,
    presentationContext: presentationContext ? { ...presentationContext } : null,
    referenceContext: expertSignal && record ? { schema: 'mitbih_reference_context/1',
      provenance: comparisonProvenance(expertSignal), intervals: hasAnnotations ? intervals.map(row => ({ ...row })) : null } : null,
    expertSource: expertSignal && record ? {
      source_type: expertSignal.identity.source_type, source_ref: expertSignal.identity.source_id,
      record_id: expertSignal.identity.record_id, signal_epoch_id: expertSignal.signal_epoch_id,
      execution_id: `expert-library-${generation}`, clock_id: expertSignal.timebase.clock_id,
      channel_ref: expertSignal.channel.channel_id, channel: { ...expertSignal.channel },
      ticks_per_second: expertSignal.timebase.ticks_per_second, grid_origin_tick: expertSignal.timebase.grid_origin_tick,
      temporal_policy_ref: V3_DEFAULT_TEMPORAL_REF,
      start_tick: playbackRange().start_tick, end_tick: playbackRange().end_tick
    } : null,
    sampleCount: bufferRef.current.length, lastSample: bufferRef.current.at(-1) || null,
    monitorStats: { ...INITIAL_MONITOR_STATS, mode: 'replay' }, analyticalState: { status: 'development_windows', reason_code: 'separate_demo_authority' },
    connection: { replayConnected: Boolean(record), websocketConnected: false, mqttConnected: false },
    reference: referenceSummary(hasAnnotations ? intervals : null, Math.floor(tick / 3600) * 3600, (Math.floor(tick / 3600) + 1) * 3600, playbackRange()?.end_tick),
    referenceInterval: [Math.floor(tick / 3600) * 3600, (Math.floor(tick / 3600) + 1) * 3600],
    diagnostics: { requests, cachePages: cache.size, retained: bufferRef.current.length, maxRetained, inFlight: Boolean(pending) },
    replayState: { status, error, loading: status === 'loading', loadedCount: record ? playbackRange().end_tick - playbackRange().start_tick : 0,
      currentTimeMs: tick * 1000 / 360, startTimeMs: record ? playbackRange().start_tick * 1000 / 360 : 0,
      durationMs: record ? playbackRange().end_tick * 1000 / 360 : 0, speed,
      inferenceEndTick: playbackRange()?.end_tick ?? null,
      endReason: status !== 'finished' ? null : demoRange ? 'demo_range'
        : record?.scope.end_tick < record?.samples_per_channel ? 'permission_scope' : 'source',
      fileName: record ? `MIT-BIH original · ${record.record_id} · ${record.channels[channel].name} · ${record.split}` : null,
      fragmentLimited: Boolean(record && (playbackRange().start_tick > 0 || playbackRange().end_tick < record.samples_per_channel)), warnings: [] } });
  const emit = () => { onChange(state()); return state(); };
  function invalidate(reason = 'source_or_seek') {
    onReset(reason);
    // A second cancellation can follow clearSignal while the display cursor
    // remains fractional. Builders consume original integer sample indices.
    const nextSample = Math.floor(lastFed ?? tick) + 1;
    windows.reset(nextSample); expertWindows?.reset(nextSample);
    generation++; controller?.abort(); controller = null; pending = null; seeking = null; cache.clear();
  }
  function clearSignal() { bufferRef.current = []; observation.reset(); intervals = []; hasAnnotations = false; lastFed = null; presentationContext = null; expertSignal = null; }
  function valid() {
    if (!record) return false;
    if (Date.parse(record.expires_at) <= now()) { invalidate(); clearSignal(); record = null; demoRange = null; status = 'error'; error = 'Permiso caducado. Señal y referencia retiradas.'; emit(); return false; }
    return true;
  }
  async function fetchPage(start, count, token) {
    if (!valid() || token !== generation) return null;
    const key = `${start}:${count}`, old = cache.get(key);
    if (old) return old;
    if (pending) await pending.catch(() => {});
    if (token !== generation || !valid()) return null;
    const abort = new AbortController(); controller = abort;
    const request = { record_id: record.record_id, channel, start_tick: start, count, annotations: record.annotations_authorized };
    // An aborted browser request can settle before the backend reader process
    // closes. Retry only that explicit busy response, retaining this request's
    // generation and abort signal throughout the bounded wait.
    const promise = (async () => {
      for (let attempt = 0; ; attempt++) {
        if (token !== generation || abort.signal.aborted || !valid()) return null;
        requests++;
        try { return await readPage(request, { signal: abort.signal }); }
        catch (failure) {
          if (!isReaderBusy(failure)) throw failure;
          if (attempt >= PAGE_BUSY_RETRY_MS.length) {
            throw new Error('El lector de MIT-BIH sigue ocupado. Espera un momento y vuelve a cargar el tramo.');
          }
          if (!await waitForReader(PAGE_BUSY_RETRY_MS[attempt], abort.signal)) return null;
        }
      }
    })();
    pending = promise;
    try {
      const result = await promise;
      if (!result || token !== generation || abort.signal.aborted || !valid()) return null;
      const page = validatePage(result, record, channel, start, count);
      cache.set(key, page); while (cache.size > 2) cache.delete(cache.keys().next().value);
      return page;
    } catch (e) {
      if (token === generation && !abort.signal.aborted) { invalidate(); clearSignal(); status = 'error'; error = e.message; emit(); }
      return null;
    } finally { if (pending === promise) pending = null; }
  }
  function feed(page, until) {
    const s = page.signal;
    expertSignal = { identity: s.identity, signal_epoch_id: s.signal_epoch_id, channel: s.channel, timebase: s.timebase };
    const first = Math.max(playbackRange().start_tick, page.start_tick, lastFed === null ? page.start_tick : lastFed + 1);
    const end = Math.min(playbackRange().end_tick, page.end_tick, until + 1);
    if (end <= first) return;
    const a = first - page.start_tick, b = end - page.start_tick;
    const values = s.samples.values.slice(a, b), indices = s.samples.source_indices.slice(a, b);
    observation.ingest({ ...s, samples: { values, time_ticks: indices, source_indices: indices } });
    for (let i = 0; i < values.length; i++) bufferRef.current.push({ value: values[i] ?? NaN, time_ms: indices[i] * 1000 / 360,
      source_time_ms: indices[i] * 1000 / 360, time_ticks: indices[i], sample_index: indices[i], source: s.channel.name,
      channel_name: s.channel.name, unit: 'mV', lead: s.channel.name, mode: 'replay', acquisition_sampling_rate_hz: 360,
      device_id: s.identity.source_id, session_id: s.signal_epoch_id, time_source: 'recorded' });
    if (bufferRef.current.length > 7200) bufferRef.current.splice(0, bufferRef.current.length - 7200);
    lastFed = end - 1; maxRetained = Math.max(maxRetained, bufferRef.current.length);
    hasAnnotations = page.annotations !== null;
    if (hasAnnotations) {
      intervals = intervals.filter(r => r.start_tick < page.start_tick).concat(page.annotations).filter(r => r.end_tick > Math.max(playbackRange().start_tick, until - 7200));
    } else intervals = [];
    windows.feed(s, first, end, (a,b) => referenceSummary(hasAnnotations ? intervals : null, a,b,playbackRange().end_tick));
    expertWindows?.feed(s, first, end, (a,b) => referenceSummary(hasAnnotations ? intervals : null, a,b,playbackRange().end_tick));
  }
  function seek(target, playing = false) {
    if (seeking && seeking.target === target && seeking.generation === generation) return seeking.promise;
    const promise = performSeek(target, playing);
    const current = { target, generation, promise }; seeking = current;
    promise.finally(() => { if (seeking === current) seeking = null; });
    return promise;
  }
  async function performSeek(target, playing = false) {
    if (!valid()) return { status: 'error' };
    if (!Number.isFinite(target)) return { status: 'error', error: 'Tiempo de reproducción inválido' };
    invalidate(); clearSignal(); const token = generation;
    const range = playbackRange();
    tick = Math.max(range.start_tick, Math.min(range.end_tick, Math.floor(target)));
    windows.reset(tick);
    expertWindows?.reset(tick);
    status = 'loading'; error = null; emit();
    // Include whole current 10 s reference window, up to one previous page.
    const end = Math.min(range.end_tick, (Math.floor(Math.min(tick, range.end_tick - 1) / 3600) + 1) * 3600);
    const start = Math.max(range.start_tick, end - 7200);
    const page = await fetchPage(start, end - start, token);
    if (!page || token !== generation) return { status: 'stale' };
    feed(page, Math.min(tick, range.end_tick - 1));
    status = tick === range.end_tick ? 'finished' : playing ? 'playing' : 'paused'; emit();
    return { status: 'loaded' };
  }
  async function load(next, selectedChannel, range = null) {
    if (!next?.authorized || !next.scope?.channels.includes(selectedChannel) || !['train', 'validation'].includes(next.split)) return { status: 'error', error: 'Vista no autorizada' };
    if (range !== null && (!integer(range?.start_tick) || !integer(range?.end_tick) ||
      range.start_tick < next.scope.start_tick || range.end_tick > next.scope.end_tick || range.end_tick <= range.start_tick)) {
      return { status: 'error', error: 'Tramo fuera del intervalo autorizado' };
    }
    invalidate(); clearSignal(); record = next; channel = selectedChannel;
    demoRange = range === null ? null : { start_tick: range.start_tick, end_tick: range.end_tick,
      ...(typeof range.case_id === 'string' ? { case_id: range.case_id } : {}),
      ...(typeof range.label === 'string' ? { label: range.label } : {}) };
    if (demoRange) speed = 1;
    tick = playbackRange().start_tick;
    return seek(tick);
  }
  async function advance(deltaMs) {
    if (status !== 'playing' || !valid() || pending) return;
    const range = playbackRange();
    const token = generation, target = Math.min(range.end_tick, tick + Math.max(0, Math.min(deltaMs, 1000)) * .36 * speed);
    const need = Math.min(Math.floor(target), range.end_tick - 1);
    let page;
    // Consume the remaining old page before crossing to its successor. A
    // frame may straddle a boundary; it must not fetch overlapping prefixes.
    for (let pass = 0; pass < 3 && (lastFed ?? range.start_tick - 1) < need; pass++) {
      const start = Math.max(range.start_tick, (lastFed ?? need - 1) + 1);
      page = [...cache.values()].find(p => p.start_tick <= start && p.end_tick > start);
      if (!page) page = await fetchPage(start, Math.min(3600, range.end_tick - start), token);
      if (!page || token !== generation || status !== 'playing') return;
      feed(page, need);
    }
    if (!page) {
      // The final sample may already be displayed while the clock is still
      // inside its last period. Advance to the exclusive end without padding.
      if (lastFed === range.end_tick - 1) {
        tick = target;
        if (tick >= range.end_tick) status = 'finished';
        emit();
      }
      return;
    }
    tick = Math.min(target, page.end_tick);
    if (tick >= range.end_tick) status = 'finished';
    emit();
    // A single contiguous 10 s page, only when close to its boundary.
    if (status === 'playing' && page.end_tick - tick < 720 && page.end_tick < range.end_tick && !pending) {
      void fetchPage(page.end_tick, Math.min(3600, range.end_tick - page.end_tick), generation);
    }
  }
  return { getState: state, load, seek, advance,
    setTemporalPolicy(ref) {
      if (!temporalPolicy(ref)) throw new TypeError('Unsupported temporal policy');
      if (ref === temporalRef) return false;
      temporalRef = ref; windows.setTemporalPolicy(ref, lastFed ?? Math.floor(tick));
      presentationContext = null; emit(); return true;
    },
    play() { if (status !== 'error' && status !== 'loading' && valid()) { if (status === 'finished') return seek(playbackRange().start_tick, true); status = 'playing'; emit(); } },
    pause() { invalidate('pause'); if (record) status = 'paused'; emit(); },
    cancel() { invalidate(); clearSignal(); record = null; demoRange = null; status = 'idle'; error = null; emit(); },
    checkExpiry: valid,
    setSpeed(value) { if ([.5, 1, 2].includes(value)) { speed = value; emit(); } },
    clearVisual() { bufferRef.current = []; observation.clearVisual(); emit(); } };
}
