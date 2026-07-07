import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  INITIAL_MONITOR_STATS,
  appendSamples,
  buildMonitorStats,
  normalizeSample
} from "../lib/ecgStream";

const DEFAULT_WS_URL = "ws://localhost:4000/ws/ecg";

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

  const [connection, setConnection] = useState(INITIAL_CONNECTION);

  const wsRef = useRef(null);

  useEffect(() => {
    if (!enabled) {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }

      setConnection(INITIAL_CONNECTION);
      return undefined;
    }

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
