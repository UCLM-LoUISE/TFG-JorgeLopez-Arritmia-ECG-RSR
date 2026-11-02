import { createDemoWindows } from './mitbihDemo.js';
import { createSignalObservation } from './signalObservation.js';
import { INITIAL_MONITOR_STATS } from './ecgStream.js';
import { ownLibraryWindow } from './ownModelWindow.js';

const integer = Number.isSafeInteger;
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
export function createLibraryReplay({ readPage, onChange = () => {}, now = Date.now, onWindow = () => {}, onAnalyticalWindow = () => {}, onReset = () => {} } = {}) {
  let presentationContext = null;
  const windows = createDemoWindows((window,signal) => {
    onWindow(window);
    const analyticalWindow = ownLibraryWindow(window,signal,hasAnnotations?intervals:null);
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
  });
  const bufferRef = { current: [] }, observation = createSignalObservation({ referenceLeads: ['MLII', 'V1', 'V2', 'V4', 'V5'] });
  let record = null, channel = 0, tick = 0, status = 'idle', error = null, speed = 1, generation = 0;
  let pending = null, controller = null, seeking = null, cache = new Map(), intervals = [], hasAnnotations = false, lastFed = null;
  let requests = 0, maxRetained = 0;
  const state = () => ({ record, channel, observation: observation.getState(), sampleBufferRef: bufferRef,
    presentationContext: presentationContext ? { ...presentationContext } : null,
    sampleCount: bufferRef.current.length, lastSample: bufferRef.current.at(-1) || null,
    monitorStats: { ...INITIAL_MONITOR_STATS, mode: 'replay' }, analyticalState: { status: 'development_windows', reason_code: 'separate_demo_authority' },
    connection: { replayConnected: Boolean(record), websocketConnected: false, mqttConnected: false },
    reference: referenceSummary(hasAnnotations ? intervals : null, Math.floor(tick / 3600) * 3600, (Math.floor(tick / 3600) + 1) * 3600, record?.samples_per_channel),
    referenceInterval: [Math.floor(tick / 3600) * 3600, (Math.floor(tick / 3600) + 1) * 3600],
    diagnostics: { requests, cachePages: cache.size, retained: bufferRef.current.length, maxRetained, inFlight: Boolean(pending) },
    replayState: { status, error, loading: status === 'loading', loadedCount: record ? record.scope.end_tick - record.scope.start_tick : 0,
      currentTimeMs: tick * 1000 / 360, startTimeMs: record ? record.scope.start_tick * 1000 / 360 : 0,
      durationMs: record ? record.scope.end_tick * 1000 / 360 : 0, speed,
      fileName: record ? `MIT-BIH original · ${record.record_id} · ${record.channels[channel].name} · ${record.split}` : null,
      fragmentLimited: Boolean(record && record.scope.end_tick < record.samples_per_channel), warnings: [] } });
  const emit = () => { onChange(state()); return state(); };
  function invalidate(reason = 'source_or_seek') { onReset(reason); windows.reset((lastFed ?? tick) + 1); generation++; controller?.abort(); controller = null; pending = null; seeking = null; cache.clear(); }
  function clearSignal() { bufferRef.current = []; observation.reset(); intervals = []; hasAnnotations = false; lastFed = null; presentationContext = null; }
  function valid() {
    if (!record) return false;
    if (Date.parse(record.expires_at) <= now()) { invalidate(); clearSignal(); record = null; status = 'error'; error = 'Permiso caducado. Señal y referencia retiradas.'; emit(); return false; }
    return true;
  }
  async function fetchPage(start, count, token) {
    if (!valid() || token !== generation) return null;
    const key = `${start}:${count}`, old = cache.get(key);
    if (old) return old;
    if (pending) await pending.catch(() => {});
    if (token !== generation || !valid()) return null;
    const abort = new AbortController(); controller = abort;
    requests++;
    const promise = readPage({ record_id: record.record_id, channel, start_tick: start, count, annotations: record.annotations_authorized }, { signal: abort.signal });
    pending = promise;
    try {
      const result = await promise;
      if (token !== generation || abort.signal.aborted || !valid()) return null;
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
    const first = Math.max(page.start_tick, lastFed === null ? page.start_tick : lastFed + 1);
    const end = Math.min(page.end_tick, until + 1);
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
      intervals = intervals.filter(r => r.start_tick < page.start_tick).concat(page.annotations).filter(r => r.end_tick > Math.max(record.scope.start_tick, until - 7200));
    } else intervals = [];
    windows.feed(s, first, end, (a,b) => referenceSummary(hasAnnotations ? intervals : null, a,b,record.samples_per_channel));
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
    invalidate(); clearSignal(); const token = generation;
    tick = Math.max(record.scope.start_tick, Math.min(record.scope.end_tick, Math.floor(target)));
    windows.reset(tick);
    status = 'loading'; error = null; emit();
    // Include whole current 10 s reference window, up to one previous page.
    const end = Math.min(record.scope.end_tick, (Math.floor(Math.min(tick, record.scope.end_tick - 1) / 3600) + 1) * 3600);
    const start = Math.max(record.scope.start_tick, end - 7200);
    const page = await fetchPage(start, end - start, token);
    if (!page || token !== generation) return { status: 'stale' };
    feed(page, Math.min(tick, record.scope.end_tick - 1));
    status = tick === record.scope.end_tick ? 'finished' : playing ? 'playing' : 'paused'; emit();
    return { status: 'loaded' };
  }
  async function load(next, selectedChannel) {
    if (!next?.authorized || !next.scope?.channels.includes(selectedChannel) || !['train', 'validation'].includes(next.split)) return { status: 'error', error: 'Vista no autorizada' };
    invalidate(); clearSignal(); record = next; channel = selectedChannel; tick = next.scope.start_tick;
    return seek(tick);
  }
  async function advance(deltaMs) {
    if (status !== 'playing' || !valid() || pending) return;
    const token = generation, target = Math.min(record.scope.end_tick, tick + Math.max(0, Math.min(deltaMs, 1000)) * .36 * speed);
    const need = Math.min(Math.floor(target), record.scope.end_tick - 1);
    let page;
    // Consume the remaining old page before crossing to its successor. A
    // frame may straddle a boundary; it must not fetch overlapping prefixes.
    for (let pass = 0; pass < 3 && (lastFed ?? record.scope.start_tick - 1) < need; pass++) {
      const start = Math.max(record.scope.start_tick, (lastFed ?? need - 1) + 1);
      page = [...cache.values()].find(p => p.start_tick <= start && p.end_tick > start);
      if (!page) page = await fetchPage(start, Math.min(3600, record.scope.end_tick - start), token);
      if (!page || token !== generation || status !== 'playing') return;
      feed(page, need);
    }
    if (!page) {
      // The final sample may already be displayed while the clock is still
      // inside its last period. Advance to the exclusive end without padding.
      if (lastFed === record.scope.end_tick - 1) {
        tick = target;
        if (tick >= record.scope.end_tick) status = 'finished';
        emit();
      }
      return;
    }
    tick = Math.min(target, page.end_tick);
    if (tick >= record.scope.end_tick) status = 'finished';
    emit();
    // A single contiguous 10 s page, only when close to its boundary.
    if (status === 'playing' && page.end_tick - tick < 720 && page.end_tick < record.scope.end_tick && !pending) {
      void fetchPage(page.end_tick, Math.min(3600, record.scope.end_tick - page.end_tick), generation);
    }
  }
  return { getState: state, load, seek, advance,
    play() { if (status !== 'error' && status !== 'loading' && valid()) { if (status === 'finished') return seek(record.scope.start_tick, true); status = 'playing'; emit(); } },
    pause() { invalidate('pause'); if (record) status = 'paused'; emit(); },
    cancel() { invalidate(); clearSignal(); record = null; status = 'idle'; error = null; emit(); },
    checkExpiry: valid,
    setSpeed(value) { if ([.5, 1, 2].includes(value)) { speed = value; emit(); } },
    clearVisual() { bufferRef.current = []; observation.clearVisual(); emit(); } };
}
