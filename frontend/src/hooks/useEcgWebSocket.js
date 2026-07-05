import { useCallback, useEffect, useMemo, useRef, useState } from "react";

const DEFAULT_WS_URL = "ws://localhost:4000/ws/ecg";
const MAX_BUFFER_SIZE = 12000;
const RECENT_STATS_WINDOW = 800;

const INITIAL_MONITOR_STATS = {
  bufferCount: 0,
  receivedCount: 0,
  droppedCount: 0,
  minValue: null,
  maxValue: null,
  spread: null,
  acquisitionSamplingRateHz: null,
  publishIntervalMs: null,
  bufferDurationMs: 0,
  mode: "live",
  lastReceivedAt: null
};

function toFiniteNumber(value, fallback = null) {
  const numericValue = Number(value);

  return Number.isFinite(numericValue) ? numericValue : fallback;
}

function normalizeSample(rawSample, inheritedFields = {}) {
  const sample = {
    ...inheritedFields,
    ...rawSample
  };

  const value = toFiniteNumber(sample.value);

  if (value === null) {
    return null;
  }

  return {
    ...sample,
    type: "ecg_sample",
    mode: sample.mode || inheritedFields.mode || "live",
    value,
    sample_index: toFiniteNumber(sample.sample_index),
    time_ms: toFiniteNumber(sample.time_ms),
    acquisition_sampling_rate_hz: toFiniteNumber(sample.acquisition_sampling_rate_hz),
    publish_interval_ms: toFiniteNumber(sample.publish_interval_ms)
  };
}

function trimBuffer(buffer) {
  if (buffer.length <= MAX_BUFFER_SIZE) {
    return 0;
  }

  const droppedCount = buffer.length - MAX_BUFFER_SIZE;
  buffer.splice(0, droppedCount);

  return droppedCount;
}

function appendSamples(bufferRef, samples) {
  const buffer = bufferRef.current;
  buffer.push(...samples);

  return trimBuffer(buffer);
}

function buildMonitorStats(buffer, receivedCount, droppedCount) {
  if (buffer.length === 0) {
    return {
      ...INITIAL_MONITOR_STATS,
      receivedCount,
      droppedCount
    };
  }

  const latestSample = buffer[buffer.length - 1];
  const firstSample = buffer[0];
  const recentStart = Math.max(0, buffer.length - RECENT_STATS_WINDOW);

  let minValue = Infinity;
  let maxValue = -Infinity;

  for (let index = recentStart; index < buffer.length; index += 1) {
    const { value } = buffer[index];

    if (Number.isFinite(value)) {
      minValue = Math.min(minValue, value);
      maxValue = Math.max(maxValue, value);
    }
  }

  const hasRange = Number.isFinite(minValue) && Number.isFinite(maxValue);
  const hasDuration =
    Number.isFinite(latestSample.time_ms) && Number.isFinite(firstSample.time_ms);

  return {
    bufferCount: buffer.length,
    receivedCount,
    droppedCount,
    minValue: hasRange ? Math.round(minValue) : null,
    maxValue: hasRange ? Math.round(maxValue) : null,
    spread: hasRange ? Math.round(maxValue - minValue) : null,
    acquisitionSamplingRateHz: latestSample.acquisition_sampling_rate_hz,
    publishIntervalMs: latestSample.publish_interval_ms,
    bufferDurationMs: hasDuration ? latestSample.time_ms - firstSample.time_ms : 0,
    mode: latestSample.mode || "live",
    lastReceivedAt: latestSample.received_at || null
  };
}

function samplesFromMessage(message) {
  if (message.type === "ecg_sample") {
    const normalizedSample = normalizeSample(message);
    return normalizedSample ? [normalizedSample] : [];
  }

  if (message.type !== "ecg_batch" || !Array.isArray(message.samples)) {
    return [];
  }

  const {
    samples: _samples,
    type: _type,
    ...batchFields
  } = message;

  return message.samples
    .map((sample) => normalizeSample(sample, batchFields))
    .filter(Boolean);
}

export function useEcgWebSocket() {
  const wsUrl = import.meta.env.VITE_ECG_WS_URL || DEFAULT_WS_URL;

  const sampleBufferRef = useRef([]);
  const receivedCountRef = useRef(0);
  const droppedCountRef = useRef(0);

  const [sampleCount, setSampleCount] = useState(0);
  const [lastSample, setLastSample] = useState(null);
  const [monitorStats, setMonitorStats] = useState(INITIAL_MONITOR_STATS);

  const [connection, setConnection] = useState({
    websocketConnected: false,
    mqttConnected: false,
    mqttTopic: null,
    lastMqttMessageAt: null,
    lastMqttError: null,
    error: null
  });

  const wsRef = useRef(null);

  useEffect(() => {
    let reconnectTimeout = null;
    let manuallyClosed = false;

    function connect() {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnection((previous) => ({
          ...previous,
          websocketConnected: true,
          error: null
        }));
      };

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);

          if (message.type === "connection_status") {
            setConnection((previous) => ({
              ...previous,
              websocketConnected: Boolean(message.websocket_connected),
              mqttConnected: Boolean(message.mqtt_connected),
              mqttTopic: message.mqtt_topic || previous.mqttTopic,
              lastMqttMessageAt: message.last_mqtt_message_at || null,
              lastMqttError: message.last_mqtt_error || null,
              error: null
            }));
            return;
          }

          if (message.type === "mqtt_status") {
            setConnection((previous) => ({
              ...previous,
              mqttConnected: Boolean(message.mqtt_connected),
              mqttTopic: message.topic || previous.mqttTopic,
              error: null
            }));
            return;
          }

          if (message.type === "ecg_parse_error") {
            setConnection((previous) => ({
              ...previous,
              mqttConnected: false,
              lastMqttError: message.error,
              error: message.error
            }));
            return;
          }

          const incomingSamples = samplesFromMessage(message);

          if (incomingSamples.length > 0) {
            const droppedCount = appendSamples(sampleBufferRef, incomingSamples);
            receivedCountRef.current += incomingSamples.length;
            droppedCountRef.current += droppedCount;

            const nextLastSample = incomingSamples[incomingSamples.length - 1];

            setLastSample(nextLastSample);
            setSampleCount(sampleBufferRef.current.length);
            setMonitorStats(
              buildMonitorStats(
                sampleBufferRef.current,
                receivedCountRef.current,
                droppedCountRef.current
              )
            );

            setConnection((previous) => ({
              ...previous,
              mqttConnected: true,
              mqttTopic: message.topic || previous.mqttTopic,
              lastMqttMessageAt:
                nextLastSample.received_at || message.received_at || new Date().toISOString(),
              lastMqttError: null,
              error: null
            }));
          }
        } catch {
          setConnection((previous) => ({
            ...previous,
            error: "No se ha podido interpretar un mensaje WebSocket."
          }));
        }
      };

      ws.onerror = () => {
        setConnection((previous) => ({
          ...previous,
          error: "Error en la conexión WebSocket."
        }));
      };

      ws.onclose = () => {
        setConnection((previous) => ({
          ...previous,
          websocketConnected: false
        }));

        if (!manuallyClosed) {
          reconnectTimeout = setTimeout(connect, 3000);
        }
      };
    }

    connect();

    return () => {
      manuallyClosed = true;

      if (reconnectTimeout) {
        clearTimeout(reconnectTimeout);
      }

      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [wsUrl]);

  const clearSamples = useCallback(() => {
    sampleBufferRef.current = [];
    receivedCountRef.current = 0;
    droppedCountRef.current = 0;
    setSampleCount(0);
    setLastSample(null);
    setMonitorStats(INITIAL_MONITOR_STATS);
  }, []);

  return useMemo(
    () => ({
      wsUrl,
      sampleBufferRef,
      sampleCount,
      lastSample,
      monitorStats,
      connection,
      clearSamples
    }),
    [wsUrl, sampleCount, lastSample, monitorStats, connection, clearSamples]
  );
}
