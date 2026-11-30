import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createReferenceReplay } from "../lib/referenceReplay.js";
import { fetchExample, fetchDevelopment } from "../lib/apiConfig.js";

const INITIAL_REPLAY = { status: "idle", loading: false, fileName: null, fileSize: null, totalRows: 0,
  loadedCount: 0, ignoredRows: 0, headers: [], recognizedFields: [], warnings: [], durationMs: 0,
  detectedSamplingRateHz: 360, previewSample: null, currentTimeMs: 0, playedCount: 0, speed: 1, error: null };

export function useReferenceReplay({ enabled = false, onWindow, onReset, onExample, onExpired, temporalPolicyRef } = {}) {
  const callbacks = useRef({ onWindow, onReset, onExample, onExpired }); callbacks.current = { onWindow, onReset, onExample, onExpired };
  const sampleBufferRef = useRef([]), controllerRef = useRef(null), requestIdRef = useRef(0), loadControllerRef = useRef(null);
  if (!controllerRef.current) controllerRef.current = createReferenceReplay({ bufferRef: sampleBufferRef,
    onWindow: (window) => callbacks.current.onWindow?.(window), onReset: (reason) => callbacks.current.onReset?.(reason) });
  const [stream, setStream] = useState(() => controllerRef.current.getState());
  useEffect(() => {
    if (temporalPolicyRef && controllerRef.current.getConsumer().setTemporalPolicy(temporalPolicyRef))
      setStream(controllerRef.current.getState());
  }, [temporalPolicyRef]);
  const [replayState, setReplayState] = useState(INITIAL_REPLAY);
  const replayRef = useRef(replayState); replayRef.current = replayState;
  const playbackClockRef = useRef(null);
  const enabledRef = useRef(enabled); enabledRef.current = enabled;
  const mountedRef = useRef(true);
  const expiryHandledRef = useRef(false);
  const expireSource = useCallback(() => {
    if (expiryHandledRef.current || !mountedRef.current) return;
    expiryHandledRef.current = true;
    requestIdRef.current += 1; loadControllerRef.current?.abort();
    setStream(controllerRef.current.expire());
    // Retained sources expire even when hidden. Only the current owner may
    // update the shared client; onExpired only retires this source in App.
    if (enabledRef.current) callbacks.current.onExample?.(null);
    callbacks.current.onExpired?.();
    setReplayState(previous => ({ ...INITIAL_REPLAY, speed: previous.speed, status: "error",
      error: "Permiso de lectura caducado. La señal se ha retirado; se necesita una nueva autorización del responsable." }));
  }, []);
  const cancelPendingLoad = useCallback(() => {
    requestIdRef.current += 1; loadControllerRef.current?.abort(); loadControllerRef.current = null;
    setReplayState((previous) => previous.loading ? { ...previous, loading: false, status: "idle", error: null } : previous);
  }, []);
  const loadSource = useCallback(async (read, label) => {
    cancelPendingLoad();
    const requestId = ++requestIdRef.current;
    const controller = new AbortController(); loadControllerRef.current = controller;
    setStream(controllerRef.current.unload());
    setReplayState((previous) => ({ ...INITIAL_REPLAY, speed: previous.speed, loading: true, status: "loading" }));
    try {
      const payload = await read({ signal: controller.signal });
      if (!mountedRef.current || !enabledRef.current || requestId !== requestIdRef.current) return { status: "stale" };
      const next = controllerRef.current.load(payload); setStream(next);
      expiryHandledRef.current = false;
      callbacks.current.onExample?.(payload);
      setReplayState((previous) => ({ ...INITIAL_REPLAY, speed: previous.speed, status: "ready",
        loadedCount: next.loadedCount, totalRows: next.loadedCount, durationMs: next.durationMs,
        fragmentLimited: next.fragmentLimited, visibleScope: next.visibleScope, auxiliaryScope: next.auxiliaryScope,
        expiresAt: payload.manifest?.artificial === false ? payload.manifest.expires_at : null,
        fileName: payload.manifest?.label || label }));
      return { status: "loaded", payload };
    } catch (error) {
      if (!mountedRef.current || requestId !== requestIdRef.current || error.name === "AbortError") return { status: "stale" };
      setReplayState((previous) => ({ ...previous, loading: false, status: "error", error: error.message }));
      return { status: "error", error: error.message };
    } finally { if (requestId === requestIdRef.current) loadControllerRef.current = null; }
  }, [cancelPendingLoad]);
  const loadExample = useCallback((id) => loadSource((options) => fetchExample(id, options), `Ejemplo artificial ${id}`), [loadSource]);
  // Prepared transport only: endpoint revalidates a local development grant on
  // every call. This path is never executed by the artificial example controls.
  const loadDevelopment = useCallback((record) => loadSource((options) => fetchDevelopment(record, options),
    `MIT-BIH de desarrollo · ${record.record_id}`), [loadSource]);
  // The same verified controller/consumer owns comparison deliveries. The
  // response is supplied by the campaign endpoint; this never invokes a model.
  const loadPreparedSource = useCallback((payload) => loadSource(() => Promise.resolve(payload),
    payload.manifest?.label || "Referencia de comparación"), [loadSource]);
  const pause = useCallback(() => setReplayState((previous) => ({ ...previous,
    status: previous.status === "playing" ? "paused" : previous.status })), []);
  const restart = useCallback(() => {
    controllerRef.current.reset("reset"); setStream(controllerRef.current.getState());
    setReplayState((previous) => ({ ...previous, currentTimeMs: 0, playedCount: 0,
      status: previous.loadedCount ? "ready" : "idle" }));
  }, []);
  const play = useCallback(() => {
    if (!enabledRef.current || !replayRef.current.loadedCount || replayRef.current.loading) return;
    if (replayRef.current.status === "finished") { controllerRef.current.reset("reset"); setStream(controllerRef.current.getState()); }
    setReplayState((previous) => ({ ...previous, status: "playing", error: null,
      ...(previous.status === "finished" ? { currentTimeMs: 0, playedCount: 0 } : {}) }));
  }, []);
  const seekToTime = useCallback((milliseconds) => {
    if (!replayRef.current.loadedCount) return;
    const next = controllerRef.current.seek(milliseconds); setStream(next);
    if (next.authorizationExpired) { expireSource(); return; }
    // The pending RAF reads this anchor, including a seek performed while
    // status remains playing. It must never advance from the pre-seek cursor.
    if (playbackClockRef.current) {
      playbackClockRef.current.start = next.currentTimeMs;
      playbackClockRef.current.anchor = performance.now();
    }
    setReplayState((previous) => ({ ...previous, currentTimeMs: next.currentTimeMs, playedCount: next.playedCount,
      status: next.currentTimeMs >= next.durationMs ? "finished" : previous.status === "playing" ? "playing" : next.currentTimeMs ? "paused" : "ready" }));
  }, [expireSource]);
  const seekToPercent = useCallback((percent) => seekToTime(replayRef.current.durationMs * Number(percent) / 100), [seekToTime]);
  const skipByMs = useCallback((delta) => seekToTime(controllerRef.current.getState().currentTimeMs + Number(delta)), [seekToTime]);
  const setSpeed = useCallback((speed) => { if ([0.5, 1, 2].includes(Number(speed))) setReplayState((previous) => ({ ...previous, speed: Number(speed) })); }, []);
  const clearSamples = useCallback(() => setStream(controllerRef.current.clearVisual()), []);
  useEffect(() => {
    if (!enabled || replayState.status !== "playing") return undefined;
    let stopped = false, raf;
    const clock = { anchor: performance.now(), start: controllerRef.current.getState().currentTimeMs };
    playbackClockRef.current = clock;
    function step(now) {
      if (stopped || playbackClockRef.current !== clock) return;
      const next = controllerRef.current.advanceTo(clock.start + (now - clock.anchor) * replayState.speed); setStream(next);
      if (next.authorizationExpired) { expireSource(); return; }
      const finished = next.currentTimeMs >= next.durationMs;
      setReplayState((previous) => ({ ...previous, currentTimeMs: next.currentTimeMs, playedCount: next.playedCount,
        status: finished ? "finished" : "playing" }));
      if (!finished) raf = window.requestAnimationFrame(step);
    }
    raf = window.requestAnimationFrame(step);
    return () => {
      stopped = true; window.cancelAnimationFrame(raf);
      if (playbackClockRef.current === clock) playbackClockRef.current = null;
    };
  }, [enabled, replayState.status, replayState.speed, expireSource]);
  useEffect(() => {
    if (!replayState.expiresAt) return undefined;
    let timer;
    const check = () => {
      const remaining = Date.parse(replayState.expiresAt) - Date.now();
      if (remaining <= 0) expireSource();
      else timer = setTimeout(check, Math.min(remaining, 2147483647));
    };
    check();
    return () => clearTimeout(timer);
  }, [replayState.expiresAt, expireSource]);
  useEffect(() => {
    if (!enabled) { cancelPendingLoad(); pause(); setStream(controllerRef.current.suspend()); }
    else setStream(controllerRef.current.resume());
  }, [enabled, cancelPendingLoad, pause]);
  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; requestIdRef.current += 1; loadControllerRef.current?.abort(); controllerRef.current.suspend(); };
  }, []);
  const connection = useMemo(() => ({ websocketConnected: false, mqttConnected: false, mqttTopic: null,
    lastMqttMessageAt: null, lastMqttError: null, error: null, replayConnected: replayState.loadedCount > 0 }), [replayState.loadedCount]);
  return { ...stream, sampleBufferRef, connection, replayState, loadExample, loadDevelopment, loadPreparedSource, cancelPendingLoad,
    play, pause, restart, setSpeed, seekToPercent, skipByMs, clearSamples };
}
