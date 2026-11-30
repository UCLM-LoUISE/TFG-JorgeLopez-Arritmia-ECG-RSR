const fs = require("fs");
const os = require("os");
const path = require("path");
const dotenv = require("dotenv");

// Tests use the ordinary server without reading private credentials/configuration.
const isolated = process.env.ECG_ISOLATED_TEST === "true";
// Positive authorized Replay checks must never open the personal capture
// library or connect MQTT. This profile still enforces the real read grant.
const replayReview = process.env.ECG_REPLAY_READ_REVIEW === "true";
if (!isolated && !replayReview) {
  dotenv.config({ path: path.resolve(__dirname, "../../.env"), quiet: true });
}

function expandHome(filePath) {
  if (!filePath) {
    return filePath;
  }

  if (filePath === "~") {
    return os.homedir();
  }

  if (filePath.startsWith("~/")) {
    return path.join(os.homedir(), filePath.slice(2));
  }

  return filePath;
}

function readBoolean(value, defaultValue = true) {
  if (value === undefined || value === null || value === "") {
    return defaultValue;
  }

  return String(value).toLowerCase() === "true";
}

const backendRoot = path.resolve(__dirname, "../..");

function resolveBackendPath(filePath) {
  const expandedPath = expandHome(filePath);

  if (!expandedPath) {
    return expandedPath;
  }

  if (path.isAbsolute(expandedPath)) {
    return expandedPath;
  }

  return path.resolve(backendRoot, expandedPath);
}

const config = {
  isolated,
  replayReview,
  mqttDisabled: process.env.ECG_MQTT_DISABLED === "true",
  server: {
    port: Number(process.env.PORT || 4000),
    wsPath: process.env.WS_PATH || "/ws/ecg",
    host: process.env.HOST || "127.0.0.1",
    frontendOrigins: ["http://localhost:5173", "http://127.0.0.1:5173",
      ...(process.env.ECG_FRONTEND_ORIGIN ? [process.env.ECG_FRONTEND_ORIGIN] : [])]
  },
  captures: {
    outputRoot: isolated || replayReview ? null : resolveBackendPath(process.env.ECG_CAPTURE_ROOT || "../ml/data/real")
  },
  mqtt: {
    protocol: process.env.MQTT_PROTOCOL || "mqtts",
    host: process.env.MQTT_HOST || "127.0.0.1",
    port: Number(process.env.MQTT_PORT || 8883),
    username: process.env.MQTT_USERNAME || "",
    password: process.env.MQTT_PASSWORD || "",
    topic: process.env.MQTT_TOPIC || "ecg/devices/ecg_001/samples",
    caPath: expandHome(process.env.MQTT_CA_PATH || ""),
    rejectUnauthorized: readBoolean(process.env.MQTT_REJECT_UNAUTHORIZED, true)
  }
};

function loadCaCertificate() {
  if (!config.mqtt.caPath) {
    return undefined;
  }

  if (!fs.existsSync(config.mqtt.caPath)) {
    console.warn(`[mqtt] No se ha encontrado el certificado CA en: ${config.mqtt.caPath}`);
    return undefined;
  }

  return fs.readFileSync(config.mqtt.caPath);
}

module.exports = {
  config,
  loadCaCertificate
};
