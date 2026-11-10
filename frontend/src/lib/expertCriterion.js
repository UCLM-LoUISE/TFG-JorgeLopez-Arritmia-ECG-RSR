import { canonicalJson } from './analyticalIdentity.js';
import { V3_DEFAULT_TEMPORAL_REF } from './v3TemporalPolicy.js';

export const EXPERT_API = '/api/research/expert-criterion';
const BINDING = ['window_id', 'execution_id', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref',
  'start_tick', 'end_tick', 'window_policy_ref', 'temporal_policy_ref'];
const SOURCE = ['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id'];
const clone = value => JSON.parse(JSON.stringify(value));
const integer = Number.isSafeInteger;
const text = value => typeof value === 'string' && value.length > 0;
const validPolicy = policy => text(policy?.id) && /^[a-f0-9]{64}$/.test(policy.sha256 || '') &&
  policy.context_seconds === 10 && policy.stride_seconds === 10 && Array.isArray(policy.members) &&
  policy.members.length >= 2 && new Set(policy.members.map(member => member.id)).size === policy.members.length &&
  policy.members.every(member => text(member.id) && Number.isFinite(member.weight) && member.weight >= 0);

export function expertSourceKey(scope) {
  return scope ? canonicalJson(SOURCE.map(key => scope[key] ?? null)) : null;
}

export function expertScope(source, cursorTick) {
  if (!source || source.source_type !== 'annotated_reference' ||
      !/^mitbih_original\/1\.0\.0\/\d{3}$/.test(source.source_ref || '') ||
      SOURCE.some(key => !text(source[key])) || source.channel?.name !== 'MLII' ||
      source.channel.lead !== 'MLII' || source.channel.unit !== 'mV' ||
      source.channel.channel_id !== source.channel_ref || source.ticks_per_second !== 360 ||
      source.grid_origin_tick !== 0 || !integer(source.start_tick) || !integer(source.end_tick) ||
      !Number.isFinite(cursorTick)) {
    throw new Error('Disponible para Replay de la biblioteca MIT-BIH, canal MLII en mV. Esta fuente no admite el criterio; el monitor y V3 siguen disponibles.');
  }
  const start = Math.ceil(Math.max(source.start_tick, cursorTick) / 3600) * 3600;
  if (start + 3600 > source.end_tick) throw new Error('No queda un segmento completo de 10 s. Retrocede en Replay y vuelve a pulsar Criterio de expertos.');
  const keys = ['source_type', 'source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref', 'execution_id',
    'record_id', 'start_tick', 'end_tick', 'ticks_per_second', 'grid_origin_tick', 'channel'];
  return { ...Object.fromEntries(keys.map(key => [key, clone(source[key])])), start_tick: start };
}

export function expertWindowMatches(window, scope) {
  return !!scope && SOURCE.every(key => window?.[key] === scope[key]) &&
    window.identity?.source_type === 'annotated_reference' && window.identity.record_id === scope.record_id &&
    window.channel?.name === 'MLII' && window.channel.unit === 'mV' &&
    window.timebase?.ticks_per_second === 360 && window.timebase.grid_origin_tick === 0 &&
    window.temporal_policy_ref === V3_DEFAULT_TEMPORAL_REF &&
    window.window_policy?.duration_ticks === 3600 && window.window_policy.stride_ticks === 3600 &&
    integer(window.start_tick) && integer(window.end_tick) && window.start_tick % 3600 === 0 &&
    window.end_tick - window.start_tick === 3600 && window.start_tick >= scope.start_tick && window.end_tick <= scope.end_tick;
}

// Explicitly exclude labels: the reference stays local, outside the HTTP input.
export function expertRequestWindow(window) {
  const { annotations: _annotations, expected: _expected, reference: _reference, ...input } = window;
  return clone(input);
}

export function validateExpertResponse(response, request, session, policy) {
  const result = response?.result;
  return response?.request_id === request.request_id && response.generation === request.generation &&
    response.session_id === session.session_id && BINDING.every(key => response.binding?.[key] === request.window[key]) &&
    ['available', 'inconclusive', 'unavailable'].includes(result?.status) &&
    (result.status === 'available' ? ['N', 'AFIB'].includes(result.decision) : result.decision === null) &&
    result.session_id === session.session_id && result.policy_id === policy?.id && result.policy_sha256 === policy?.sha256 &&
    BINDING.every(key => result.binding?.[key] === request.window[key]) &&
    result.interval?.start_tick === request.window.start_tick && result.interval.end_tick === request.window.end_tick && result.interval.ticks_per_second === 360 &&
    result.execution?.kind === 'real' && text(result.execution.receipt_ref) &&
    Array.isArray(policy?.members) && Array.isArray(result.experts) && result.experts.length === policy.members.length &&
    result.experts.every((expert, index) => expert.id === policy.members[index].id && expert.weight === policy.members[index].weight);
}

/** Independent E5-C lifecycle. No V3 mutation, clock synthesis or frontend vote. */
export function createExpertCriterion({ call, onChange = () => {}, requestId = () => globalThis.crypto.randomUUID() } = {}) {
  let generation = 0, controller = null, session = null, policy = null, queue = [], busy = false;
  let finishing = false, state = 'IDLE', message = '', rows = [], seen = new Set(), disposed = false;
  let stopPromise = null;
  const snapshot = () => ({ state, message, session, policy, rows: [...rows], queued: queue.length, busy, finishing });
  const emit = () => { if (!disposed) onChange(snapshot()); };
  const publish = row => { rows = [...rows, row].slice(-100); emit(); };
  const scopeRow = window => ({ binding: Object.fromEntries(BINDING.map(key => [key, window[key]])),
    record_id: window.identity?.record_id, session_id: session?.session_id, reference: clone(window.annotations ?? null) });
  async function deleteSession(id, reason) {
    const response = await call(`/sessions/${encodeURIComponent(id)}`, { method: 'DELETE', body: JSON.stringify({ reason }) });
    if (response.session?.session_id !== id || !['STOPPED', 'COMPLETED'].includes(response.session.status)) {
      throw new Error('El servicio no confirmó la parada de esta sesión.');
    }
    return response;
  }
  async function stop(reason = 'stop') {
    if (stopPromise) return stopPromise;
    if (state === 'IDLE' && !session && !busy) return true;
    const old = session; generation++; controller?.abort(); controller = null;
    queue = []; busy = false; finishing = false;
    state = old ? 'STOPPING' : 'STOPPED'; message = 'Análisis detenido. El historial se conserva.'; emit();
    if (!old) return true;
    const operation = (async () => {
      try { await deleteSession(old.session_id, reason); session = null; state = 'STOPPED'; return true; }
      catch (error) { state = 'STOP_UNCONFIRMED'; message = `Parada sin confirmar: ${error.message}`; return false; }
      finally { stopPromise = null; emit(); }
    })();
    stopPromise = operation; return operation;
  }
  async function start(source, cursorTick) {
    if (disposed || busy || stopPromise || ['ACTIVE', 'DRAINING', 'STOP_UNCONFIRMED'].includes(state)) return false;
    let scope;
    try { scope = expertScope(source, cursorTick); }
    catch (error) { state = 'INCOMPATIBLE'; message = error.message; emit(); return false; }
    const token = ++generation; controller = new AbortController(); const signal = controller.signal;
    busy = true; finishing = false; state = 'PREPARING'; message = 'Preparando los expertos…'; emit();
    try {
      const prepared = await call('/prepare', { method: 'POST', body: JSON.stringify({ scope }), signal });
      if (token !== generation || disposed) return false;
      if (!validPolicy(prepared.policy)) throw new Error('La configuración fija de expertos no está acreditada.');
      policy = prepared.policy;
      state = 'STARTING'; message = 'Iniciando el análisis…'; emit();
      const response = await call('/sessions', { method: 'POST', body: JSON.stringify({ scope }), signal });
      if (token !== generation || disposed) {
        if (response.session?.session_id) {
          try { await deleteSession(response.session.session_id, 'stop'); }
          catch (error) { if (!disposed) { session = response.session; state = 'STOP_UNCONFIRMED'; message = `Parada sin confirmar: ${error.message}`; emit(); } }
        }
        return false;
      }
      if (response.state !== 'ACTIVE' || !text(response.session?.session_id) ||
          SOURCE.some(key => response.session.scope?.[key] !== scope[key]) ||
          response.session.scope.start_tick !== scope.start_tick || response.session.scope.end_tick !== scope.end_tick ||
          !validPolicy(response.policy) || canonicalJson(response.policy) !== canonicalJson(policy)) {
        if (response.session?.session_id) {
          session = response.session;
          try { await deleteSession(response.session.session_id, 'stop'); session = null; }
          catch (error) { state = 'STOP_UNCONFIRMED'; message = error.message; return false; }
        }
        throw new Error('El servicio no confirmó la identidad del segmento y la sesión.');
      }
      session = response.session; policy = response.policy; seen = new Set();
      state = finishing ? 'DRAINING' : 'ACTIVE';
      message = finishing ? 'Fin de Replay durante la preparación; cerrando la sesión.' : 'Esperando un segmento completo de 10 s.'; return true;
    } catch (error) {
      if (token === generation) { state = 'ERROR'; message = error.message; } return false;
    } finally { if (token === generation) { busy = false; controller = null; emit(); if (finishing) void drain(); } }
  }
  async function drain() {
    if (busy || !session || !['ACTIVE', 'DRAINING'].includes(state)) return;
    if (!queue.length) {
      if (!finishing) return;
      const token = generation; busy = true; state = 'DRAINING'; message = 'Finalizando los segmentos completos…';
      controller = new AbortController(); emit();
      try {
        const current = session;
        const response = await call(`/sessions/${encodeURIComponent(current.session_id)}/eof`, { method: 'POST', body: '{}', signal: controller.signal });
        if (token === generation && (response.session?.session_id !== current.session_id || response.session.status !== 'COMPLETED')) {
          throw new Error('El servicio no confirmó el final de esta sesión.');
        }
        if (token === generation) {
          state = 'FINISHED';
          message = rows.some(row => row.session_id === current.session_id)
            ? 'Fin de Replay. Los segmentos aceptados han terminado.' : 'Fin de Replay. No hubo segmentos aceptados en esta sesión.';
          session = null;
        }
      } catch (error) {
        if (token === generation) {
          state = 'ERROR'; message = error.message;
          try { await deleteSession(session.session_id, 'stop'); session = null; }
          catch (stopError) { state = 'STOP_UNCONFIRMED'; message += ` Parada sin confirmar: ${stopError.message}`; }
        }
      }
      finally { if (token === generation) { busy = false; controller = null; emit(); } }
      return;
    }
    const window = queue.shift(), token = generation, current = session, metadata = scopeRow(window);
    const request = { request_id: requestId(), generation: token, window: expertRequestWindow(window) };
    busy = true; controller = new AbortController(); message = 'Analizando el segmento…'; emit();
    try {
      const response = await call(`/sessions/${encodeURIComponent(current.session_id)}/windows`,
        { method: 'POST', body: JSON.stringify(request), signal: controller.signal });
      if (token !== generation || disposed) return;
      if (!validateExpertResponse(response, request, current, policy)) throw new Error('Respuesta rechazada: identidad o resultado no verificable.');
      publish({ ...metadata, result: response.result, policy, response, status: response.result.status });
      message = finishing ? 'Finalizando los segmentos completos…' : 'Esperando el siguiente segmento de 10 s.';
    } catch (error) {
      if (token !== generation || disposed) return;
      publish({ ...metadata, status: 'unavailable', error: error.message });
      message = `Análisis detenido: ${error.message}`; queue = []; state = 'ERROR';
      try { await deleteSession(current.session_id, 'stop'); session = null; }
      catch (stopError) { state = 'STOP_UNCONFIRMED'; message += ` Parada sin confirmar: ${stopError.message}`; }
    } finally {
      if (token === generation) { busy = false; controller = null; emit(); void drain(); }
    }
  }
  return { getState: snapshot, start, stop,
    submit(window) {
      if (state !== 'ACTIVE' || finishing || !session || !expertWindowMatches(window, session.scope) || seen.has(window.window_id)) return false;
      seen.add(window.window_id);
      if (window.availability !== 'ready' || !Array.isArray(window.X) || window.X.length !== 3600 || window.X.some(x => !Number.isFinite(x))) {
        publish({ ...scopeRow(window), status: 'unavailable', error: 'Segmento incompleto o con calidad insuficiente; no se ha enviado a los modelos.' }); return false;
      }
      if (queue.length >= 1) { publish({ ...scopeRow(window), status: 'unavailable', error: 'Segmento omitido: límite de cola alcanzado.' }); return false; }
      queue.push(window); void drain(); return true;
    },
    finish() {
      if (!['PREPARING', 'STARTING', 'ACTIVE'].includes(state) || finishing) return;
      finishing = true;
      if (state === 'ACTIVE') state = 'DRAINING';
      emit(); void drain();
    },
    mount() { disposed = false; },
    dispose() { disposed = true; void stop('stop'); }
  };
}
