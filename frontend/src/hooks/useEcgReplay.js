import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { parseEcgCsv } from "../lib/ecgCsv";
import { createEcgIngestion, csvTextSha256 } from "../lib/ecgIngestion";
import {
  INITIAL_MONITOR_STATS,
  buildMonitorStats
} from "../lib/ecgStream";

const INITIAL_REPLAY_STATE = {
  status: "idle",
  loading: false,
  fileName: null,
  fileSize: null,
  totalRows: 0,
  loadedCount: 0,
  ignoredRows: 0,
  headers: [],
  recognizedFields: [],
  warnings: [],
  durationMs: 0,
  detectedSamplingRateHz: null,
  previewSample: null,
  currentTimeMs: 0,
  lastSamplePositionMs: null,
  playedCount: 0,
  speed: 1,
  error: null
};

const INITIAL_REPLAY_MONITOR_STATS = {
  ...INITIAL_MONITOR_STATS,
  mode: "replay"
};

function getTextSize(text) {
  if (typeof TextEncoder === "function") {
    return new TextEncoder().encode(text).byteLength;
  }

  return text.length;
}

function clamp(value, minimum, maximum) {
  return Math.min(maximum, Math.max(minimum, value));
}

function findFirstIndexAfter(timeline, targetTimeMs) {
  let left = 0;
  let right = timeline.length;

  while (left < right) {
    const middle = Math.floor((left + right) / 2);

    if (timeline[middle] <= targetTimeMs) {
      left = middle + 1;
    } else {
      right = middle;
    }
  }

  return left;
}

function decorateReplaySamples(samples, startIndex, total) {
  const receivedAt = new Date().toISOString();

  return samples.map((sample, offset) => ({
    ...sample,
    received_at: receivedAt,
    replay_position: startIndex + offset + 1,
    replay_total: total
  }));
}

function makeInitialStreamState() {
  return {
    sampleCount: 0,
    lastSample: null,
    monitorStats: INITIAL_REPLAY_MONITOR_STATS,
    replayState: INITIAL_REPLAY_STATE
  };
}

export function useEcgReplay({ enabled = true, onWindow, onExpertWindow, onReset, temporalPolicyRef } = {}) {
  const callbacksRef = useRef({ onWindow, onExpertWindow, onReset });
  callbacksRef.current = { onWindow, onExpertWindow, onReset };
  const reconstructionRef = useRef(false);
  const sampleBufferRef = useRef([]);
  const ingestionRef = useRef(null);
  if (ingestionRef.current === null) {
    ingestionRef.current = createEcgIngestion({ bufferRef: sampleBufferRef, sourceType: "capture_replay",
      // Research producer is opt-in at hook construction; the operative app
      // deliberately omits it for device captures (E5-D decision B).
      onExpertWindow: onExpertWindow ? (window) => { if (!reconstructionRef.current) callbacksRef.current.onExpertWindow?.(window); } : undefined,
      onWindow: (window) => callbacksRef.current.onWindow?.(window, { reconstruction: reconstructionRef.current }) });
  }
  const [analyticalState, setAnalyticalState] = useState(() => ingestionRef.current.getState());
  useEffect(() => {
    if (temporalPolicyRef && ingestionRef.current.getConsumer().setTemporalPolicy(temporalPolicyRef))
      setAnalyticalState(ingestionRef.current.getState());
  }, [temporalPolicyRef]);
  const samplesRef = useRef([]);
  const timelineRef = useRef([]);
  const receivedCountRef = useRef(0);
  const droppedCountRef = useRef(0);
  const nextSampleIndexRef = useRef(0);
  const currentTimeRef = useRef(0);
  const playbackAnchorTimeRef = useRef(0);
  const playbackAnchorWallTimeRef = useRef(0);
  const animationFrameRef = useRef(null);
  const loadRequestIdRef = useRef(0);
  const lastUiUpdateWallTimeRef = useRef(0);
  const [streamState, setStreamState] = useState(makeInitialStreamState);
  const replayStateRef = useRef(streamState.replayState);

  replayStateRef.current = streamState.replayState;

  const cancelPlaybackFrame = useCallback(() => {
    if (animationFrameRef.current !== null) {
      window.cancelAnimationFrame(animationFrameRef.current);
      animationFrameRef.current = null;
    }
  }, []);

  const resetBufferRefs = useCallback(() => {
    sampleBufferRef.current = [];
    receivedCountRef.current = 0;
    droppedCountRef.current = 0;
  }, []);

  const clearSamples = useCallback(() => {
    ingestionRef.current.observation.clearVisual();
    resetBufferRefs();
    setStreamState((previous) => ({
      ...previous,
      sampleCount: 0,
      lastSample: null,
      monitorStats: INITIAL_REPLAY_MONITOR_STATS
    }));
  }, [resetBufferRefs]);

  const beginLoading = useCallback((fileName, fileSize) => {
    cancelPlaybackFrame();
    resetBufferRefs();
    callbacksRef.current.onReset?.("source_changed");
    ingestionRef.current.beginExecution({ reason: "source_changed", reconstruction: "unverified" });
    setAnalyticalState(ingestionRef.current.getState());
    samplesRef.current = [];
    timelineRef.current = [];
    nextSampleIndexRef.current = 0;
    currentTimeRef.current = 0;

    setStreamState((previous) => ({
      sampleCount: 0,
      lastSample: null,
      monitorStats: INITIAL_REPLAY_MONITOR_STATS,
      replayState: {
        ...INITIAL_REPLAY_STATE,
        status: "loading",
        loading: true,
        fileName,
        fileSize,
        speed: previous.replayState.speed
      }
    }));
  }, [cancelPlaybackFrame, resetBufferRefs]);

  const loadParsedText = useCallback(async (text, fileName, fileSize, requestId, descriptor = {}) => {
    try {
      const parsed = parseEcgCsv(text);
      // Metadata only: delimit an explicitly started inference session using
      // the original final row. This does not modify playback or any samples.
      const finalRow = parsed.analyticalRows.at(-1);
      const originalEnd = [finalRow?.time_ticks, finalRow?.source_time_ms, finalRow?.time_ms].find(value =>
        (typeof value === 'number' || typeof value === 'string' && value.trim() !== '') && Number.isFinite(Number(value)));
      const finalTick = originalEnd === undefined ? NaN : Number(originalEnd);
      const artifactHash = await csvTextSha256(text);
      if (requestId !== loadRequestIdRef.current) return { status: "stale" };
      ingestionRef.current.loadReplay(parsed, {
        ...descriptor,
        ...(artifactHash ? { sourceId: `local-csv-text:sha256:${artifactHash}`, artifactHash } : {})
      });
      setAnalyticalState(ingestionRef.current.getState());

      samplesRef.current = parsed.samples;
      timelineRef.current = parsed.timelineMs;
      nextSampleIndexRef.current = 0;
      currentTimeRef.current = 0;

      setStreamState((previous) => ({
        sampleCount: 0,
        lastSample: null,
        monitorStats: INITIAL_REPLAY_MONITOR_STATS,
        replayState: {
          ...INITIAL_REPLAY_STATE,
          status: "ready",
          fileName,
          fileSize,
          totalRows: parsed.totalRows,
          loadedCount: parsed.samples.length,
          ignoredRows: parsed.ignoredRows,
          headers: parsed.headers,
          recognizedFields: parsed.recognizedFields,
          warnings: parsed.warnings,
          durationMs: parsed.durationMs,
          inferenceEndTick: Number.isSafeInteger(finalTick) ? finalTick + 1 : null,
          detectedSamplingRateHz: parsed.detectedSamplingRateHz,
          previewSample: parsed.samples[0] || null,
          speed: previous.replayState.speed
        }
      }));
      return { status: "loaded" };
    } catch (error) {
      if (requestId !== loadRequestIdRef.current) return { status: "stale" };
      samplesRef.current = [];
      timelineRef.current = [];
      nextSampleIndexRef.current = 0;
      currentTimeRef.current = 0;
      const message = error instanceof Error ? error.message : "No se pudo cargar el CSV.";

      setStreamState((previous) => ({
        sampleCount: 0,
        lastSample: null,
        monitorStats: INITIAL_REPLAY_MONITOR_STATS,
        replayState: {
          ...INITIAL_REPLAY_STATE,
          status: "error",
          fileName,
          fileSize,
          speed: previous.replayState.speed,
          error: message
        }
      }));
      return { status: "error", error: message };
    }
  }, []);

  const loadCsvText = useCallback(async (text, fileName = "samples.csv", fileSize = null, descriptor = {}) => {
    const requestId = ++loadRequestIdRef.current;
    const resolvedFileSize = Number.isFinite(fileSize) ? fileSize : getTextSize(text);

    beginLoading(fileName, resolvedFileSize);
    return loadParsedText(text, fileName, resolvedFileSize, requestId, descriptor);
  }, [beginLoading, loadParsedText]);

  const loadCsvFile = useCallback(async (file) => {
    if (!file) {
      return;
    }

    const requestId = loadRequestIdRef.current + 1;
    loadRequestIdRef.current = requestId;
    beginLoading(file.name, file.size);

    try {
      const text = await file.text();

      if (requestId !== loadRequestIdRef.current) {
        return { status: "stale" };
      }

      return loadParsedText(text, file.name, file.size, requestId);
    } catch (error) {
      if (requestId !== loadRequestIdRef.current) {
        return { status: "stale" };
      }
      const message = error instanceof Error ? error.message : "No se pudo leer el archivo CSV.";

      setStreamState((previous) => ({
        sampleCount: 0,
        lastSample: null,
        monitorStats: INITIAL_REPLAY_MONITOR_STATS,
        replayState: {
          ...INITIAL_REPLAY_STATE,
          status: "error",
          fileName: file.name,
          fileSize: file.size,
          speed: previous.replayState.speed,
          error: message
        }
      }));
      return { status: "error", error: message };
    }
  }, [beginLoading, loadParsedText]);

  const invalidatePendingLoad = useCallback(() => {
    // The selection owner can invalidate file.text()/hash work from before
    // its own fetch. No new source, successful load or error is manufactured.
    loadRequestIdRef.current += 1;
    setStreamState((previous) => previous.replayState.loading ? {
      ...previous,
      replayState: { ...previous.replayState, status: "idle", loading: false, error: null }
    } : previous);
  }, []);

  const decorateVisual = useCallback((samples, { startIndex, total }) =>
    decorateReplaySamples(samples, startIndex, total), []);

  // Prefix reconstruction restores the analytical state and original timebase;
  // it is not another user request to classify already traversed intervals.
  const rebuildOriginalPrefix = useCallback((endIndex, options, finish = false) => {
    reconstructionRef.current = true;
    try {
      const rebuilt = ingestionRef.current.rebuildReplay(endIndex, options);
      if (finish) rebuilt.analysis = ingestionRef.current.finishReplay().state;
      return rebuilt;
    } finally { reconstructionRef.current = false; }
  }, []);

  const rebuildBufferAt = useCallback((targetTimeMs) => {
    const nextIndex = findFirstIndexAfter(timelineRef.current, targetTimeMs);
    callbacksRef.current.onReset?.("reset");
    // A seek to EOF also closes its original incomplete tail, as reconstruction.
    const rebuilt = rebuildOriginalPrefix(nextIndex, { visualTransform: decorateVisual }, nextIndex >= samplesRef.current.length);
    setAnalyticalState(rebuilt.analysis);
    receivedCountRef.current = nextIndex;
    droppedCountRef.current = rebuilt.droppedCount;
    nextSampleIndexRef.current = nextIndex;
    const visibleSamples = sampleBufferRef.current;
    return {
      sampleCount: visibleSamples.length,
      lastSample: visibleSamples[visibleSamples.length - 1] || null,
      monitorStats: buildMonitorStats(visibleSamples, receivedCountRef.current, droppedCountRef.current),
      playedCount: nextIndex
    };
  }, [decorateVisual, rebuildOriginalPrefix]);

  const seekToTime = useCallback((requestedTimeMs) => {
    if (samplesRef.current.length === 0) {
      return;
    }

    const durationMs = timelineRef.current[timelineRef.current.length - 1] || 0;
    const targetTimeMs = clamp(Number(requestedTimeMs) || 0, 0, durationMs);
    const rebuilt = rebuildBufferAt(targetTimeMs);

    currentTimeRef.current = targetTimeMs;
    playbackAnchorTimeRef.current = targetTimeMs;
    playbackAnchorWallTimeRef.current = performance.now();

    setStreamState((previous) => {
      const wasPlaying = previous.replayState.status === "playing";
      const nextStatus = targetTimeMs >= durationMs
        ? "finished"
        : wasPlaying
          ? "playing"
          : targetTimeMs > 0
            ? "paused"
            : "ready";

      return {
        ...previous,
        ...rebuilt,
        replayState: {
          ...previous.replayState,
          status: nextStatus,
          currentTimeMs: targetTimeMs,
          lastSamplePositionMs: timelineRef.current[rebuilt.playedCount - 1] ?? null,
          playedCount: rebuilt.playedCount,
          error: null
        }
      };
    });
  }, [rebuildBufferAt]);

  const seekToPercent = useCallback((percent) => {
    const normalizedPercent = clamp(Number(percent) || 0, 0, 100);
    const durationMs = timelineRef.current[timelineRef.current.length - 1] || 0;

    seekToTime(durationMs * normalizedPercent / 100);
  }, [seekToTime]);

  const skipByMs = useCallback((delta) => {
    const deltaMs = Number(delta);

    if (!Number.isFinite(deltaMs)) {
      return;
    }

    seekToTime(currentTimeRef.current + deltaMs);
  }, [seekToTime]);

  const play = useCallback(() => {
    if (samplesRef.current.length === 0) {
      return;
    }

    const shouldRestart = replayStateRef.current.status === "finished";

    if (shouldRestart) {
      callbacksRef.current.onReset?.("reset");
      rebuildOriginalPrefix(0);
      setAnalyticalState(ingestionRef.current.getState());
      resetBufferRefs();
      nextSampleIndexRef.current = 0;
      currentTimeRef.current = 0;
    }

    const startTimeMs = currentTimeRef.current;
    playbackAnchorTimeRef.current = startTimeMs;
    playbackAnchorWallTimeRef.current = performance.now();

    setStreamState((previous) => {

      return {
        ...previous,
        sampleCount: shouldRestart ? 0 : previous.sampleCount,
        lastSample: shouldRestart ? null : previous.lastSample,
        monitorStats: shouldRestart
          ? INITIAL_REPLAY_MONITOR_STATS
          : previous.monitorStats,
        replayState: {
          ...previous.replayState,
          status: "playing",
          loading: false,
          currentTimeMs: startTimeMs,
          lastSamplePositionMs: shouldRestart ? null : previous.replayState.lastSamplePositionMs,
          playedCount: shouldRestart ? 0 : previous.replayState.playedCount,
          error: null
        }
      };
    });
  }, [resetBufferRefs, rebuildOriginalPrefix]);

  const pause = useCallback(() => {
    cancelPlaybackFrame();
    setStreamState((previous) => ({
      ...previous,
      replayState: {
        ...previous.replayState,
        status: previous.replayState.status === "playing"
          ? "paused"
          : previous.replayState.status
      }
    }));
  }, [cancelPlaybackFrame]);

  const restart = useCallback(() => {
    callbacksRef.current.onReset?.("reset");
    cancelPlaybackFrame();
    rebuildOriginalPrefix(0);
    setAnalyticalState(ingestionRef.current.getState());
    resetBufferRefs();
    nextSampleIndexRef.current = 0;
    currentTimeRef.current = 0;

    setStreamState((previous) => ({
      ...previous,
      sampleCount: 0,
      lastSample: null,
      monitorStats: INITIAL_REPLAY_MONITOR_STATS,
      replayState: {
        ...previous.replayState,
        status: previous.replayState.loadedCount > 0 ? "ready" : "idle",
        loading: false,
        currentTimeMs: 0,
        lastSamplePositionMs: null,
        playedCount: 0,
        error: null
      }
    }));
  }, [cancelPlaybackFrame, resetBufferRefs, rebuildOriginalPrefix]);

  const setSpeed = useCallback((nextSpeed) => {
    const speed = Number(nextSpeed);

    if (!Number.isFinite(speed) || speed <= 0) {
      return;
    }

    const currentReplayState = replayStateRef.current;

    if (currentReplayState.status === "playing") {
      const elapsedWallTime = performance.now() - playbackAnchorWallTimeRef.current;
      const elapsedReplayTime = Math.max(0, elapsedWallTime) * currentReplayState.speed;
      const nextCurrentTime = clamp(
        playbackAnchorTimeRef.current + elapsedReplayTime,
        0,
        currentReplayState.durationMs
      );

      currentTimeRef.current = nextCurrentTime;
      playbackAnchorTimeRef.current = nextCurrentTime;
      playbackAnchorWallTimeRef.current = performance.now();
    }

    setStreamState((previous) => {
      return {
        ...previous,
        replayState: {
          ...previous.replayState,
          speed
        }
      };
    });
  }, []);

  useEffect(() => {
    if (!enabled || streamState.replayState.status !== "playing") {
      cancelPlaybackFrame();
      return undefined;
    }

    const samples = samplesRef.current;
    const timeline = timelineRef.current;
    const durationMs = timeline[timeline.length - 1] || 0;
    const speed = streamState.replayState.speed;

    playbackAnchorTimeRef.current = currentTimeRef.current;
    playbackAnchorWallTimeRef.current = performance.now();
    lastUiUpdateWallTimeRef.current = 0;

    function renderReplayFrame(now) {
      const elapsedWallTime = Math.max(0, now - playbackAnchorWallTimeRef.current);
      const targetTimeMs = clamp(
        playbackAnchorTimeRef.current + elapsedWallTime * speed,
        0,
        durationMs
      );
      const batchEndIndex = findFirstIndexAfter(timeline, targetTimeMs);
      const batchStartIndex = nextSampleIndexRef.current;
      let lastSample = null;
      let bufferChanged = false;

      if (batchEndIndex > batchStartIndex) {
        // All original rows traverse analysis before any visual retention or
        // received_at/replay decoration. RAF only chooses delivery grouping.
        const ingested = ingestionRef.current.deliverReplayThrough(batchEndIndex, {
          visualTransform: decorateVisual
        });
        const replaySamples = ingested.incomingSamples;
        const droppedCount = ingested.droppedCount;
        setAnalyticalState(ingested.analysis);

        receivedCountRef.current += batchEndIndex - batchStartIndex;
        droppedCountRef.current += droppedCount;
        nextSampleIndexRef.current = batchEndIndex;
        lastSample = replaySamples[replaySamples.length - 1] || null;
        bufferChanged = true;
      }

      currentTimeRef.current = targetTimeMs;
      const finished = targetTimeMs >= durationMs &&
        nextSampleIndexRef.current >= samples.length;
      const shouldUpdateUi = bufferChanged || finished ||
        now - lastUiUpdateWallTimeRef.current >= 100;

      if (shouldUpdateUi) {
        const nextSampleCount = sampleBufferRef.current.length;
        const nextPlayedCount = nextSampleIndexRef.current;
        const nextMonitorStats = bufferChanged
          ? buildMonitorStats(
              sampleBufferRef.current,
              receivedCountRef.current,
              droppedCountRef.current
            )
          : null;

        lastUiUpdateWallTimeRef.current = now;
        setStreamState((previous) => ({
          ...previous,
          sampleCount: bufferChanged ? nextSampleCount : previous.sampleCount,
          lastSample: lastSample || previous.lastSample,
          monitorStats: nextMonitorStats || previous.monitorStats,
          replayState: {
            ...previous.replayState,
            status: finished ? "finished" : "playing",
            currentTimeMs: targetTimeMs,
            lastSamplePositionMs: timeline[nextPlayedCount - 1] ?? null,
            playedCount: nextPlayedCount
          }
        }));
      }

      if (finished) {
        const final = ingestionRef.current.finishReplay();
        setAnalyticalState(final.state);
        animationFrameRef.current = null;
        return;
      }

      animationFrameRef.current = window.requestAnimationFrame(renderReplayFrame);
    }

    animationFrameRef.current = window.requestAnimationFrame(renderReplayFrame);

    return cancelPlaybackFrame;
  }, [
    cancelPlaybackFrame,
    decorateVisual,
    enabled,
    streamState.replayState.speed,
    streamState.replayState.status
  ]);

  useEffect(() => {
    callbacksRef.current.onReset?.("reset");
    if (!enabled) {
      ingestionRef.current.beginExecution({ reason: "source_changed", reconstruction: "unverified" });
    } else if (samplesRef.current.length) {
      rebuildOriginalPrefix(nextSampleIndexRef.current, { visualTransform: decorateVisual }, nextSampleIndexRef.current >= samplesRef.current.length);
    }
    setAnalyticalState(ingestionRef.current.getState());
  }, [enabled, decorateVisual, rebuildOriginalPrefix]);

  useEffect(() => () => {
    callbacksRef.current.onReset?.("reset");
    ingestionRef.current.beginExecution({ reason: "reset", reconstruction: "unverified" });
    loadRequestIdRef.current += 1;
    cancelPlaybackFrame();
  }, [cancelPlaybackFrame]);

  const connection = useMemo(
    () => ({
      websocketConnected: false,
      mqttConnected: false,
      mqttTopic: streamState.lastSample?.topic || null,
      lastMqttMessageAt: streamState.lastSample?.received_at || null,
      lastMqttError: null,
      error: null,
      replayConnected: streamState.replayState.loadedCount > 0
    }),
    [streamState.lastSample, streamState.replayState.loadedCount]
  );

  return useMemo(
    () => ({
      sampleBufferRef,
      analyticalIngestionRef: ingestionRef,
      analyticalState,
      sampleCount: streamState.sampleCount,
      lastSample: streamState.lastSample,
      monitorStats: streamState.monitorStats,
      connection,
      replayState: streamState.replayState,
      loadCsvText,
      loadCsvFile,
      invalidatePendingLoad,
      play,
      pause,
      restart,
      setSpeed,
      seekToPercent,
      skipByMs,
      clearSamples
    }),
    [
      streamState,
      analyticalState,
      connection,
      loadCsvText,
      loadCsvFile,
      invalidatePendingLoad,
      play,
      pause,
      restart,
      setSpeed,
      seekToPercent,
      skipByMs,
      clearSamples
    ]
  );
}
