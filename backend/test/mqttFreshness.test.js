const assert = require("node:assert/strict");
const { EventEmitter } = require("node:events");
const fs = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");
const { normalizeEcgMessage } = require("../src/utils/normalizeEcgMessage");

// Execute the real bridge with in-process dependencies. No broker, sockets,
// credentials, capture files or real ECG are accessed by these fixtures.
function bridgeFixture() {
  const client = new EventEmitter();
  client.connected = true;
  client.subscribe = (_topic, _options, callback) => callback(null);
  const broadcasts = [], captures = [], updates = [], connections = [];
  const status = { mqttConnected: true, lastMqttMessageAt: "2000-01-01T00:00:00.000Z", lastMqttError: null };
  const ca = Buffer.from("artificial-ca-fixture");
  const dependencies = {
    mqtt: { connect: (url, options) => { connections.push({ url, options }); return client; } },
    "../config/env": { loadCaCertificate: () => ca },
    "../utils/normalizeEcgMessage": { normalizeEcgMessage },
    "../websocket/websocketServer": { broadcastJson: (_server, message) => broadcasts.push(message) }
  };
  const module = { exports: {} };
  const filename = path.resolve(__dirname, "../src/mqtt/mqttClient.js");
  vm.runInNewContext(fs.readFileSync(filename, "utf8"), {
    module,
    require(name) {
      assert.ok(Object.hasOwn(dependencies, name), `Unexpected dependency: ${name}`);
      return dependencies[name];
    },
    console: { log() {}, warn() {}, error() {} }
  }, { filename });
  module.exports.createMqttBridge({
    mqttConfig: { protocol: "mqtts", host: "fixture.invalid", port: 8883, topic: "ecg/fixture/samples", rejectUnauthorized: true },
    websocketServer: {},
    updateStatus: (update) => { updates.push(update); Object.assign(status, update); },
    onEcgMessage: (message, raw) => captures.push({ message, raw })
  });
  return { client, broadcasts, captures, updates, connections, status, ca };
}

function artificialBatch(extra = {}) {
  return Buffer.from(JSON.stringify({
    type: "ecg_batch", device_id: "fixture", session_id: "fixture-session",
    source: "A0", lead: "unknown", acquisition_sampling_rate_hz: 200,
    samples: [
      { sample_index: 0, time_ms: 0, value: 500 },
      { sample_index: 1, time_ms: 5, value: 501 }
    ], ...extra
  }));
}

test("retained MQTT cannot enter Directo, current captures or sample freshness", () => {
  const f = bridgeFixture();
  const payload = artificialBatch({ retain: false });
  const before = Buffer.from(payload);
  f.client.emit("message", "ecg/fixture/samples", payload, { retain: true });
  assert.equal(f.captures.length, 0);
  assert.equal(f.broadcasts.length, 1);
  assert.equal(f.broadcasts[0].type, "mqtt_status");
  assert.equal(f.broadcasts[0].mqtt_connected, true);
  assert.equal(f.broadcasts[0].error_code, "MQTT_RETAINED_IGNORED");
  assert.match(f.broadcasts[0].error, /retenido ignorado/);
  assert.equal(Object.hasOwn(f.broadcasts[0], "samples"), false);
  assert.equal(Object.hasOwn(f.broadcasts[0], "received_at"), false);
  assert.equal(f.status.lastMqttMessageAt, "2000-01-01T00:00:00.000Z");
  assert.equal(f.status.mqttConnected, true);
  assert.ok(f.updates.every((update) => !Object.hasOwn(update, "lastMqttMessageAt")));
  assert.deepEqual(payload, before);
});

test("normal delivery after retained warning preserves RAW and restores reception", () => {
  const f = bridgeFixture();
  f.client.emit("message", "ecg/fixture/samples", artificialBatch(), { retain: true });
  const payload = artificialBatch({ samples: [{ sample_index: 2000, time_ms: 10000, value: 502 }] });
  const raw = payload.toString("utf8");
  f.client.emit("message", "ecg/fixture/samples", payload, { retain: false });
  assert.equal(f.captures.length, 1);
  assert.equal(f.captures[0].raw, raw);
  assert.equal(payload.toString("utf8"), raw);
  assert.deepEqual(f.captures[0].message.samples, JSON.parse(raw).samples);
  assert.equal(f.captures[0].message.mode, "live");
  assert.equal(f.broadcasts[1].type, "ecg_batch");
  assert.equal(f.status.lastMqttError, null);
  assert.notEqual(f.status.lastMqttMessageAt, "2000-01-01T00:00:00.000Z");
  assert.ok(Number.isFinite(Date.parse(f.status.lastMqttMessageAt)));
  assert.equal(f.status.mqttConnected, true);
});

test("payload cannot spoof the transport retain flag; normal legacy messages remain supported", () => {
  const f = bridgeFixture();
  const payload = artificialBatch({ retain: true, mqtt_retained: true, packet: { retain: true } });
  f.client.emit("message", "ecg/fixture/samples", payload, { retain: false });
  f.client.emit("message", "ecg/fixture/samples", payload);
  assert.equal(f.captures.length, 2);
  assert.equal(f.broadcasts.length, 2);
  assert.ok(f.broadcasts.every((message) => message.type === "ecg_batch"));
  assert.ok(f.captures.every((capture) => capture.raw === payload.toString("utf8")));
});

test("retained malformed data is not relabelled as a current parse error or capture", () => {
  const f = bridgeFixture();
  const payload = Buffer.from("{not-json");
  f.client.emit("message", "ecg/fixture/samples", payload, { retain: true });
  assert.equal(f.captures.length, 0);
  assert.equal(f.broadcasts.length, 1);
  assert.equal(f.broadcasts[0].error_code, "MQTT_RETAINED_IGNORED");
  assert.equal(f.status.lastMqttMessageAt, "2000-01-01T00:00:00.000Z");
  assert.equal(payload.toString(), "{not-json");
});

test("retained-warning recovery does not clear a subsequent connection error", () => {
  const f = bridgeFixture();
  f.client.emit("message", "ecg/fixture/samples", artificialBatch(), { retain: true });
  f.client.connected = false;
  f.client.emit("error", new Error("artificial transport failure"));
  f.client.emit("message", "ecg/fixture/samples", artificialBatch(), { retain: false });
  assert.equal(f.status.lastMqttError, "artificial transport failure");
  assert.equal(f.status.mqttConnected, false);
});

test("fresh normal messages do not modify unrelated error state or weaken MQTT TLS", () => {
  const f = bridgeFixture();
  f.status.lastMqttError = "independent warning";
  f.client.emit("message", "ecg/fixture/samples", artificialBatch(), { retain: false });
  assert.equal(f.status.lastMqttError, "independent warning");
  const [{ url, options }] = f.connections;
  assert.equal(url, "mqtts://fixture.invalid:8883");
  assert.equal(options.rejectUnauthorized, true);
  assert.strictEqual(options.ca, f.ca);
  assert.equal(options.clean, true);
  assert.equal(options.protocolVersion, 4);
});
