import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  INITIAL_MONITOR_STATS,
  appendSamples,
  buildMonitorStats,
  normalizeSample
} from "../lib/ecgStream";

const DEFAULT_WS_URL = "ws://localhost:4000/ws/ecg";
const RECONNECT_DELAY_MS = 3000;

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

const INITIAL_CONNECTION = {
  websocketConnected: false,
  websocketPhase: "disabled",
  reconnectAttempt: 0,
  mqttConnected: false,
  mqttTopic: null,
  lastMqttMessageAt: null,
  lastMqttError: null,
  error: null
};

export function useEcgWebSocket({ enabled = true } = {}) {
  const wsUrl = import.meta.env.VITE_ECG_WS_URL || DEFAULT_WS_URL;

  const sampleBufferRef = useRef([]);
  const receivedCountRef = useRef(0);
  const droppedCountRef = useRef(0);

  const [sampleCount, setSampleCount] = useState(0);
  const [lastSample, setLastSample] = useState(null);
  const [monitorStats, setMonitorStats] = useState(INITIAL_MONITOR_STATS);

  const [connection, setConnection] = useState(() => ({
    ...INITIAL_CONNECTION,
    websocketPhase: enabled ? "connecting" : "disabled"
  }));

  const wsRef = useRef(null);

  useEffect(() => {
    if (!enabled) {
      setConnection({
        ...INITIAL_CONNECTION,
        websocketPhase: "disabled"
      });
      return undefined;
    }

    let reconnectTimeoutId = null;
    let disposed = false;
    let hasConnected = false;
    let reconnectAttempt = 0;

    function clearReconnectTimer() {
      if (reconnectTimeoutId !== null) {
        window.clearTimeout(reconnectTimeoutId);
        reconnectTimeoutId = null;
      }
    }

    function scheduleReconnect() {
      if (disposed) {
        return;
      }

      reconnectAttempt += 1;

      setConnection((previous) => ({
        ...previous,
        websocketConnected: false,
        websocketPhase: hasConnected ? "reconnecting" : "unavailable",
        reconnectAttempt,
        mqttConnected: false
      }));

      clearReconnectTimer();
      reconnectTimeoutId = window.setTimeout(connect, RECONNECT_DELAY_MS);
    }

    function connect() {
      if (disposed) {
        return;
      }

      clearReconnectTimer();

      setConnection((previous) => ({
        ...previous,
        websocketConnected: false,
        websocketPhase: reconnectAttempt > 0
          ? hasConnected
            ? "reconnecting"
            : "unavailable"
          : "connecting",
        reconnectAttempt,
        mqttConnected: false
      }));

      let ws;

      try {
        ws = new WebSocket(wsUrl);
      } catch {
        setConnection((previous) => ({
          ...previous,
          error: "No se ha podido iniciar la conexión WebSocket."
        }));
        scheduleReconnect();
        return;
      }

      wsRef.current = ws;

      ws.onopen = () => {
        if (disposed || wsRef.current !== ws) {
          return;
        }

        reconnectAttempt = 0;
        hasConnected = true;

        setConnection((previous) => ({
          ...previous,
          websocketConnected: true,
          websocketPhase: "connected",
          reconnectAttempt: 0,
          error: null
        }));
      };

      ws.onmessage = (event) => {
        if (disposed || wsRef.current !== ws) {
          return;
        }

        try {
          const message = JSON.parse(event.data);

          if (message.type === "connection_status") {
            setConnection((previous) => ({
              ...previous,
              websocketConnected: Boolean(message.websocket_connected),
              websocketPhase: message.websocket_connected
                ? "connected"
                : previous.websocketPhase,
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
              lastMqttError: message.mqtt_connected
                ? null
                : previous.lastMqttError,
              error: null
            }));
            return;
          }

          if (message.type === "ecg_parse_error") {
            setConnection((previous) => ({
              ...previous,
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
        if (disposed || wsRef.current !== ws) {
          return;
        }

        setConnection((previous) => ({
          ...previous,
          error: "Error en la conexión WebSocket."
        }));
      };

      ws.onclose = () => {
        if (disposed || wsRef.current !== ws) {
          return;
        }

        wsRef.current = null;
        scheduleReconnect();
      };
    }

    connect();

    return () => {
      disposed = true;
      clearReconnectTimer();

      const ws = wsRef.current;

      if (ws) {
        ws.onopen = null;
        ws.onmessage = null;
        ws.onerror = null;
        ws.onclose = null;
        ws.close();

        if (wsRef.current === ws) {
          wsRef.current = null;
        }
      }
    };
  }, [enabled, wsUrl]);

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
