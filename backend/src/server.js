const http = require("http");

const cors = require("cors");
const express = require("express");

const { config } = require("./config/env");
const { createMqttBridge } = require("./mqtt/mqttClient");
const { createEcgWebSocketServer } = require("./websocket/websocketServer");

const app = express();

app.use(cors());
app.use(express.json());

const runtimeStatus = {
  mqttConnected: false,
  lastMqttMessageAt: null,
  lastMqttError: null
};

function updateStatus(partialStatus) {
  Object.assign(runtimeStatus, partialStatus);
}

function getStatus() {
  return {
    mqtt_connected: runtimeStatus.mqttConnected,
    mqtt_topic: config.mqtt.topic,
    last_mqtt_message_at: runtimeStatus.lastMqttMessageAt,
    last_mqtt_error: runtimeStatus.lastMqttError
  };
}

app.get("/", (_req, res) => {
  res.json({
    service: "ecg-backend",
    status: "ok",
    websocket_path: config.server.wsPath,
    mqtt_topic: config.mqtt.topic
  });
});

let websocketServer;

app.get("/health", (_req, res) => {
  res.json({
    status: "ok",
    mqtt: {
      connected: runtimeStatus.mqttConnected,
      host: config.mqtt.host,
      port: config.mqtt.port,
      topic: config.mqtt.topic,
      last_message_at: runtimeStatus.lastMqttMessageAt,
      last_error: runtimeStatus.lastMqttError
    },
    websocket: {
      path: config.server.wsPath,
      clients: websocketServer ? websocketServer.clients.size : 0
    }
  });
});

const server = http.createServer(app);

let mqttClient = null;

function shutdown() {
  console.log("[backend] Cerrando backend...");

  function closeServer() {
    server.close(() => {
      console.log("[backend] Servidor cerrado.");
      process.exit(0);
    });
  }

  if (mqttClient) {
    mqttClient.end(true, closeServer);
    return;
  }

  closeServer();
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);

server.on("error", (error) => {
  if (error.code === "EADDRINUSE") {
    console.error(`[backend] El puerto ${config.server.port} ya está en uso.`);
    console.error("[backend] Probablemente hay otro backend antiguo ejecutándose.");
    console.error(`[backend] Comprueba el proceso con: lsof -nP -iTCP:${config.server.port} -sTCP:LISTEN`);
    console.error("[backend] Detén ese proceso o cambia PORT en backend/.env.");
    process.exit(1);
  }

  console.error("[backend] Error al iniciar el servidor:", error.message);
  process.exit(1);
});

server.listen(config.server.port, () => {
  websocketServer = createEcgWebSocketServer(
    server,
    config.server.wsPath,
    getStatus
  );

  mqttClient = createMqttBridge({
    mqttConfig: config.mqtt,
    websocketServer,
    updateStatus
  });

  console.log("[backend] Backend ECG iniciado.");
  console.log(`[backend] HTTP: http://localhost:${config.server.port}`);
  console.log(`[backend] WebSocket: ws://localhost:${config.server.port}${config.server.wsPath}`);
});
