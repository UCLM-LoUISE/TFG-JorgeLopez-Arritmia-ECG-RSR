import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { parseEcgCsv } from "../lib/ecgCsv";
import {
  INITIAL_MONITOR_STATS,
  appendSamples,
  buildMonitorStats
} from "../lib/ecgStream";

const MIN_REPLAY_DELAY_MS = 8;
const DEFAULT_REPLAY_DELAY_MS = 100;

const INITIAL_REPLAY_STATE = {
  status: "idle",
  fileName: null,
  loadedCount: 0,
  ignoredRows: 0,
  playedCount: 0,
  speed: 1,
  error: null
};

function getDelayMs(samples, index, speed) {
  const currentSample = samples[index];
  const nextSample = samples[index + 1];

  if (!nextSample) {
    return 0;
  }

  const rawDelay =
    Number.isFinite(nextSample.time_ms) && Number.isFinite(currentSample.time_ms)
      ? nextSample.time_ms - currentSample.time_ms
      : currentSample.publish_interval_ms || DEFAULT_REPLAY_DELAY_MS;
  const normalizedDelay = rawDelay > 0 ? rawDelay : DEFAULT_REPLAY_DELAY_MS;

  return Math.max(MIN_REPLAY_DELAY_MS, normalizedDelay / speed);
}

export function useEcgReplay() {
  const sampleBufferRef = useRef([]);
  const samplesRef = useRef([]);
  const receivedCountRef = useRef(0);
  const droppedCountRef = useRef(0);
  const lastAppendedIndexRef = useRef(-1);

  const [sampleCount, setSampleCount] = useState(0);
  const [lastSample, setLastSample] = useState(null);
  const [monitorStats, setMonitorStats] = useState({
    ...INITIAL_MONITOR_STATS,
    mode: "replay"
  });
  const [playheadIndex, setPlayheadIndex] = useState(0);
  const [replayState, setReplayState] = useState(INITIAL_REPLAY_STATE);

  const clearSamples = useCallback(() => {
    sampleBufferRef.current = [];
    receivedCountRef.current = 0;
    droppedCountRef.current = 0;
    lastAppendedIndexRef.current = -1;
    setSampleCount(0);
    setLastSample(null);
    setMonitorStats({
      ...INITIAL_MONITOR_STATS,
      mode: "replay"
    });
  }, []);

  const loadCsvText = useCallback((text, fileName = "samples.csv") => {
    try {
      const parsed = parseEcgCsv(text);

      samplesRef.current = parsed.samples;
      clearSamples();
      setPlayheadIndex(0);
      setReplayState((previous) => ({
        ...previous,
        status: "ready",
        fileName,
        loadedCount: parsed.samples.length,
        ignoredRows: parsed.ignoredRows,
        playedCount: 0,
        error: null
      }));
    } catch (error) {
      samplesRef.current = [];
      clearSamples();
      setPlayheadIndex(0);
      setReplayState((previous) => ({
        ...previous,
        status: "error",
        fileName,
        loadedCount: 0,
        ignoredRows: 0,
        playedCount: 0,
        error: error instanceof Error ? error.message : "No se pudo cargar el CSV."
      }));
    }
  }, [clearSamples]);

  const loadCsvFile = useCallback(async (file) => {
    if (!file) {
      return;
    }

    try {
      const text = await file.text();
      loadCsvText(text, file.name);
    } catch (error) {
      samplesRef.current = [];
      clearSamples();
      setPlayheadIndex(0);
      setReplayState((previous) => ({
        ...previous,
        status: "error",
        fileName: file.name,
        loadedCount: 0,
        ignoredRows: 0,
        playedCount: 0,
        error: error instanceof Error ? error.message : "No se pudo leer el archivo CSV."
      }));
    }
  }, [clearSamples, loadCsvText]);

  const play = useCallback(() => {
    if (samplesRef.current.length === 0) {
      return;
    }

    const shouldRestart = replayState.status === "finished";

    if (shouldRestart) {
      clearSamples();
      setPlayheadIndex(0);
    }

    setReplayState((previous) => ({
      ...previous,
      status: "playing",
      playedCount: shouldRestart ? 0 : previous.playedCount,
      error: null
    }));
  }, [clearSamples, replayState.status]);

  const pause = useCallback(() => {
    setReplayState((previous) => ({
      ...previous,
      status: previous.status === "playing" ? "paused" : previous.status
    }));
  }, []);

  const restart = useCallback(() => {
    clearSamples();
    setPlayheadIndex(0);
    setReplayState((previous) => ({
      ...previous,
      status: previous.loadedCount > 0 ? "ready" : "idle",
      playedCount: 0,
      error: null
    }));
  }, [clearSamples]);

  const setSpeed = useCallback((nextSpeed) => {
    const speed = Number(nextSpeed);

    setReplayState((previous) => ({
      ...previous,
      speed: Number.isFinite(speed) ? speed : previous.speed
    }));
  }, []);

  useEffect(() => {
    if (replayState.status !== "playing") {
      return undefined;
    }

    const samples = samplesRef.current;

    if (samples.length === 0) {
      setReplayState((previous) => ({
        ...previous,
        status: "idle"
      }));
      return undefined;
    }

    if (playheadIndex >= samples.length) {
      setReplayState((previous) => ({
        ...previous,
        status: "finished",
        playedCount: samples.length
      }));
      return undefined;
    }

    const sample = samples[playheadIndex];

    if (playheadIndex > lastAppendedIndexRef.current) {
      const replaySample = {
        ...sample,
        received_at: new Date().toISOString(),
        replay_position: playheadIndex + 1,
        replay_total: samples.length
      };
      const droppedCount = appendSamples(sampleBufferRef, [replaySample]);

      lastAppendedIndexRef.current = playheadIndex;
      receivedCountRef.current += 1;
      droppedCountRef.current += droppedCount;

      setLastSample(replaySample);
      setSampleCount(sampleBufferRef.current.length);
      setMonitorStats(
        buildMonitorStats(
          sampleBufferRef.current,
          receivedCountRef.current,
          droppedCountRef.current
        )
      );
      setReplayState((previous) => ({
        ...previous,
        playedCount: playheadIndex + 1
      }));
    }

    const nextIndex = playheadIndex + 1;

    if (nextIndex >= samples.length) {
      const finishTimeout = window.setTimeout(() => {
        setPlayheadIndex(samples.length);
        setReplayState((previous) => ({
          ...previous,
          status: "finished",
          playedCount: samples.length
        }));
      }, MIN_REPLAY_DELAY_MS);

      return () => window.clearTimeout(finishTimeout);
    }

    const timeout = window.setTimeout(() => {
      setPlayheadIndex(nextIndex);
    }, getDelayMs(samples, playheadIndex, replayState.speed));

    return () => window.clearTimeout(timeout);
  }, [playheadIndex, replayState.speed, replayState.status]);

  const connection = useMemo(
    () => ({
      websocketConnected: false,
      mqttConnected: false,
      mqttTopic: lastSample?.topic || null,
      lastMqttMessageAt: lastSample?.received_at || null,
      lastMqttError: null,
      error: null,
      replayConnected: replayState.loadedCount > 0
    }),
    [lastSample, replayState.loadedCount]
  );

  return useMemo(
    () => ({
      sampleBufferRef,
      sampleCount,
      lastSample,
      monitorStats,
      connection,
      replayState,
      loadCsvText,
      loadCsvFile,
      play,
      pause,
      restart,
      setSpeed,
      clearSamples
    }),
    [
      sampleCount,
      lastSample,
      monitorStats,
      connection,
      replayState,
      loadCsvText,
      loadCsvFile,
      play,
      pause,
      restart,
      setSpeed,
      clearSamples
    ]
  );
}
