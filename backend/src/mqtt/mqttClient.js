const mqtt = require("mqtt");

const { loadCaCertificate } = require("../config/env");
const { normalizeEcgMessage } = require("../utils/normalizeEcgMessage");
const { broadcastJson } = require("../websocket/websocketServer");

function buildMqttUrl(mqttConfig) {
  return `${mqttConfig.protocol}://${mqttConfig.host}:${mqttConfig.port}`;
}

function createMqttBridge({
  mqttConfig,
  websocketServer,
  updateStatus,
  onEcgMessage
}) {
  const mqttOptions = {
    clientId: `ecg-backend-${Date.now()}`,
    clean: true,
    reconnectPeriod: 5000,
    connectTimeout: 10000,
    protocolVersion: 4,
    username: mqttConfig.username || undefined,
    password: mqttConfig.password || undefined,
    rejectUnauthorized: mqttConfig.rejectUnauthorized
  };

  const ca = loadCaCertificate();

  if (ca) {
    mqttOptions.ca = ca;
  }

  const mqttUrl = buildMqttUrl(mqttConfig);

  console.log(`[mqtt] Broker: ${mqttUrl}`);
  console.log(`[mqtt] Topic: ${mqttConfig.topic}`);

  const mqttClient = mqtt.connect(mqttUrl, mqttOptions);
  let retainedWarningActive = false;

  mqttClient.on("connect", () => {
    console.log("[mqtt] Conectado al broker MQTT.");
    retainedWarningActive = false;

    updateStatus({
      mqttConnected: true,
      lastMqttError: null
    });

    mqttClient.subscribe(mqttConfig.topic, { qos: 0 }, (error) => {
      if (error) {
        console.error("[mqtt] Error al suscribirse:", error.message);
        retainedWarningActive = false;

        updateStatus({
          lastMqttError: error.message
        });

        return;
      }

      console.log(`[mqtt] Suscrito al topic: ${mqttConfig.topic}`);

      broadcastJson(websocketServer, {
        type: "mqtt_status",
        mqtt_connected: true,
        topic: mqttConfig.topic,
        timestamp: new Date().toISOString()
      });
    });
  });

  mqttClient.on("message", (topic, payload, packet) => {
    // Retention is transport metadata, not a field trusted from the payload.
    // A retained delivery is not new acquisition, reception freshness or capture.
    if (packet?.retain === true) {
      const warning = "Mensaje MQTT retenido ignorado: no acredita adquisición en directo.";
      retainedWarningActive = true;
      updateStatus({ lastMqttError: warning });
      broadcastJson(websocketServer, {
        type: "mqtt_status",
        mqtt_connected: mqttClient.connected === true,
        topic,
        error: warning,
        error_code: "MQTT_RETAINED_IGNORED",
        timestamp: new Date().toISOString()
      });
      console.warn(`[mqtt] ${warning}`);
      return;
    }

    const receivedAt = new Date().toISOString();
    const rawPayload = payload.toString("utf8");

    updateStatus({
      lastMqttMessageAt: receivedAt,
      ...(retainedWarningActive ? { lastMqttError: null } : {})
    });
    retainedWarningActive = false;

    const normalizedMessage = normalizeEcgMessage(payload, topic);
    broadcastJson(websocketServer, normalizedMessage);
    onEcgMessage?.(normalizedMessage, rawPayload);

    if (normalizedMessage.type === "ecg_sample") {
      console.log(
        `[mqtt] sample_index=${normalizedMessage.sample_index}, time_ms=${normalizedMessage.time_ms}, value=${normalizedMessage.value}`
      );
    } else if (normalizedMessage.type === "ecg_batch") {
      console.log(`[mqtt] batch recibido con ${normalizedMessage.samples.length} muestras.`);
    } else {
      console.warn("[mqtt] Mensaje recibido con formato no esperado.");
    }
  });

  mqttClient.on("reconnect", () => {
    console.log("[mqtt] Reintentando conexión MQTT...");
  });

  mqttClient.on("close", () => {
    updateStatus({
      mqttConnected: false
    });

    broadcastJson(websocketServer, {
      type: "mqtt_status",
      mqtt_connected: false,
      topic: mqttConfig.topic,
      timestamp: new Date().toISOString()
    });

    console.warn("[mqtt] Conexión MQTT cerrada.");
  });

  mqttClient.on("error", (error) => {
    console.error("[mqtt] Error:", error.message);
    retainedWarningActive = false;

    updateStatus({
      mqttConnected: false,
      lastMqttError: error.message
    });
  });

  return mqttClient;
}

module.exports = {
  createMqttBridge
};
