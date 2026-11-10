const http = require("http");
const path = require("path");

const cors = require("cors");
const express = require("express");

const { CaptureStore } = require("./captures/captureStore");
const { config } = require("./config/env");
const { createMqttBridge } = require("./mqtt/mqttClient");
const { createEcgWebSocketServer } = require("./websocket/websocketServer");
const { createResearchRouter } = require("./research/researchRouter");
const { createCommitteeArchiveRouter } = require("./research/committeeArchive");
const { createExpertCriterionRouter } = require("./research/expertCriterionRouter");

const app = express();
const repoRoot = path.resolve(__dirname, "../..");
const captureIsolation = config.isolated || config.replayReview;
const captureStore = captureIsolation ? {
  getActiveCapture: () => null,
  listCaptures: () => ({ subjects: [], captures: [], active_capture: null, isolated: true })
} : new CaptureStore({
  outputRoot: config.captures.outputRoot,
  repoRoot
});

app.use(cors({ origin: (origin, callback) => callback(null, !origin || config.server.frontendOrigins.includes(origin)) }));
app.use(express.json({ limit: "4mb" }));
const researchRouter = createResearchRouter({ repoRoot, isolated: config.isolated });
app.use("/api", researchRouter);
const committeeArchiveRouter = createCommitteeArchiveRouter({ repoRoot });
app.use("/api/research/committee-archive", committeeArchiveRouter);
const expertCriterionRouter = createExpertCriterionRouter({ repoRoot, isolated: config.isolated });
app.use("/api/research/expert-criterion", expertCriterionRouter);
// Isolation is process-local and never changes the author's .env or library.
app.use("/api/captures", (req, res, next) => {
  if (captureIsolation && !(req.method === "GET" && ["/", "/active"].includes(req.path))) {
    return res.status(403).json({ error: "Capturas deshabilitadas en este entorno de revisión aislado." });
  }
  next();
});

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
    mqtt_disabled: Boolean(config.mqttDisabled || captureIsolation),
    mqtt_topic: config.mqtt.topic,
    last_mqtt_message_at: runtimeStatus.lastMqttMessageAt,
    last_mqtt_error: runtimeStatus.lastMqttError,
    active_capture: captureStore.getActiveCapture()
  };
}

function requireDeleteConfirmation(req) {
  if (req.body?.confirm !== "ELIMINAR") {
    const error = new Error("Confirmación requerida. Envía confirm: \"ELIMINAR\".");
    error.statusCode = 400;
    throw error;
  }
}

function handleApiError(error, res) {
  const statusCode = error.statusCode || 500;

  res.status(statusCode).json({
    error: error.message || "Error interno del backend."
  });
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
    },
    captures: {
      output_root: config.captures.outputRoot,
      active_capture: captureStore.getActiveCapture()
    }
  });
});

app.get("/api/captures", (_req, res) => {
  res.json(captureStore.listCaptures());
});

app.get("/api/captures/active", (_req, res) => {
  res.json({
    active_capture: captureStore.getActiveCapture()
  });
});

app.post("/api/captures/start", (req, res) => {
  try {
    const activeCapture = captureStore.startCapture({
      subjectId: req.body?.subject_id,
      sessionId: req.body?.session_id || null,
      topic: config.mqtt.topic
    });

    res.status(201).json({
      active_capture: activeCapture
    });
  } catch (error) {
    handleApiError(error, res);
  }
});

app.post("/api/captures/stop", (_req, res) => {
  try {
    const metadata = captureStore.stopCapture();

    res.json({
      capture: metadata
    });
  } catch (error) {
    handleApiError(error, res);
  }
});

app.get("/api/captures/subjects/:subjectId/sessions/:sessionId/csv", (req, res) => {
  try {
    const csv = captureStore.readSessionCsv(
      req.params.subjectId,
      req.params.sessionId
    );

    res
      .type("text/csv")
      .send(csv);
  } catch (error) {
    handleApiError(error, res);
  }
});

app.delete("/api/captures/subjects/:subjectId/sessions/:sessionId", (req, res) => {
  try {
    requireDeleteConfirmation(req);

    res.json(captureStore.deleteSession(
      req.params.subjectId,
      req.params.sessionId
    ));
  } catch (error) {
    handleApiError(error, res);
  }
});

app.delete("/api/captures/subjects/:subjectId", (req, res) => {
  try {
    requireDeleteConfirmation(req);

    res.json(captureStore.deleteSubject(req.params.subjectId));
  } catch (error) {
    handleApiError(error, res);
  }
});

const server = http.createServer(app);

let mqttClient = null;

function shutdown() {
  researchRouter.close();
  void committeeArchiveRouter.close();
  expertCriterionRouter.close();
  console.log("[backend] Cerrando backend...");

  try {
    if (captureStore.getActiveCapture()) {
      captureStore.stopCapture();
      console.log("[backend] Captura activa finalizada.");
    }
  } catch (error) {
    console.error("[backend] Error al finalizar la captura activa:", error.message);
  }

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

server.listen(config.server.port, config.server.host, () => {
  websocketServer = createEcgWebSocketServer(
    server,
    config.server.wsPath,
    getStatus
  );

  mqttClient = captureIsolation || config.mqttDisabled ? null : createMqttBridge({
    mqttConfig: config.mqtt,
    websocketServer,
    updateStatus,
    onEcgMessage: (message, rawPayload) => {
      captureStore.recordMessage(message, rawPayload);
    }
  });

  console.log("[backend] Backend ECG iniciado.");
  console.log(`[backend] HTTP: http://localhost:${config.server.port}`);
  console.log(`[backend] WebSocket: ws://localhost:${config.server.port}${config.server.wsPath}`);
  console.log(`[backend] Capturas ECG: ${config.captures.outputRoot}`);
  if (config.mqttDisabled) console.log("[backend] MQTT desactivado explícitamente; biblioteca de capturas disponible.");
  if (config.isolated) console.log("[backend] Aislamiento artificial: sin MQTT, dispositivo ni biblioteca real.");
  if (config.replayReview) console.log("[backend] Revisión Replay con permiso: sin MQTT, dispositivo ni capturas personales.");
});
