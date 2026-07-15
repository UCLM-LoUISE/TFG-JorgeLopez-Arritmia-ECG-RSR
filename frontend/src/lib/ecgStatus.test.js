import assert from "node:assert/strict";
import test from "node:test";
import { deriveRuntimeState } from "./ecgStatus.js";

test("distingue conexión inicial, reconexión y backend no disponible", () => {
  assert.equal(deriveRuntimeState({ connection: { websocketPhase: "connecting" } }).shortLabel, "CONECTANDO");
  assert.equal(deriveRuntimeState({ connection: { websocketPhase: "unavailable", error: "fallo" } }).shortLabel, "SIN BACKEND");
  assert.equal(deriveRuntimeState({ connection: { websocketPhase: "reconnecting", reconnectAttempt: 2 } }).shortLabel, "RECONECTANDO");
  assert.equal(deriveRuntimeState({ connection: { websocketPhase: "reconnecting", error: "fallo" } }).shortLabel, "RECONECTANDO");
});

test("distingue MQTT, espera, recepción reciente y ausencia reciente de datos", () => {
  const base = { websocketConnected: true, websocketPhase: "connected" };

  assert.equal(deriveRuntimeState({ connection: base }).shortLabel, "SIN MQTT");
  assert.equal(deriveRuntimeState({ connection: { ...base, mqttConnected: true } }).shortLabel, "ESPERANDO");
  assert.equal(deriveRuntimeState({
    connection: { ...base, mqttConnected: true },
    sampleCount: 4,
    lastReceivedAt: 9_900,
    now: 10_000,
    publishIntervalMs: 100
  }).shortLabel, "DIRECTO");
  assert.equal(deriveRuntimeState({
    connection: { ...base, mqttConnected: true },
    sampleCount: 4,
    lastReceivedAt: 1_000,
    now: 10_000,
    publishIntervalMs: 100
  }).shortLabel, "SIN DATOS");
});

test("los estados replay no dependen de WebSocket ni MQTT", () => {
  assert.equal(deriveRuntimeState({ mode: "replay", replayState: { status: "ready" } }).shortLabel, "CSV LISTO");
  assert.equal(deriveRuntimeState({ mode: "replay", replayState: { status: "playing" } }).shortLabel, "REPLAY");
  assert.equal(deriveRuntimeState({ mode: "replay", replayState: { status: "error", error: "CSV inválido" } }).description, "CSV inválido");
});
