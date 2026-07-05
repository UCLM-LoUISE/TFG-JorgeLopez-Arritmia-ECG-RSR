import { useEffect, useMemo, useRef, useState } from "react";

const DEFAULT_WS_URL = "ws://localhost:4000/ws/ecg";
const MAX_BUFFER_SIZE = 5000;

export function useEcgWebSocket() {
  const wsUrl = import.meta.env.VITE_ECG_WS_URL || DEFAULT_WS_URL;

  const [samples, setSamples] = useState([]);
  const [lastSample, setLastSample] = useState(null);

  const [connection, setConnection] = useState({
    websocketConnected: false,
    mqttConnected: false,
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
              error: null
            }));
            return;
          }

          if (message.type === "ecg_sample") {
            const normalizedSample = {
              ...message,
              value: Number(message.value),
              sample_index: Number(message.sample_index),
              time_ms: Number(message.time_ms)
            };

            setLastSample(normalizedSample);

            setConnection((previous) => ({
              ...previous,
              mqttConnected: true,
              lastMqttMessageAt: message.received_at || new Date().toISOString(),
              lastMqttError: null,
              error: null
            }));

            setSamples((previousSamples) => {
              const nextSamples = [...previousSamples, normalizedSample];

              if (nextSamples.length > MAX_BUFFER_SIZE) {
                return nextSamples.slice(nextSamples.length - MAX_BUFFER_SIZE);
              }

              return nextSamples;
            });
          }
        } catch (_error) {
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

  const clearSamples = () => {
    setSamples([]);
    setLastSample(null);
  };

  return useMemo(
    () => ({
      wsUrl,
      samples,
      lastSample,
      connection,
      clearSamples
    }),
    [wsUrl, samples, lastSample, connection]
  );
}
