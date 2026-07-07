const fs = require("fs");
const os = require("os");
const path = require("path");
const dotenv = require("dotenv");

dotenv.config({
  path: path.resolve(__dirname, "../../.env"),
  quiet: true
});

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
  server: {
    port: Number(process.env.PORT || 4000),
    wsPath: process.env.WS_PATH || "/ws/ecg"
  },
  captures: {
    outputRoot: resolveBackendPath(process.env.ECG_CAPTURE_ROOT || "../ml/data/real")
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
