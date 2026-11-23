import assert from "node:assert/strict";
import test from "node:test";
import { deriveRuntimeState, createLiveBacklogTracker } from "./ecgStatus.js";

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

test("la recuperación usa la edad del lote o la cola actual y respeta la cadencia", () => {
  const hasLiveBacklog = createLiveBacklogTracker();
  const baseline = { oldest_sample_age_ms: 92, queue_depth: 19, acquisition_sampling_rate_hz: 200, publish_interval_ms: 100 };
  assert.equal(hasLiveBacklog(baseline), false);
  assert.equal(hasLiveBacklog({ ...baseline, oldest_sample_age_ms: 9750 }), true);
  assert.equal(hasLiveBacklog({ queue_depth: 1885, acquisition_sampling_rate_hz: 200 }), true);
  assert.equal(hasLiveBacklog({ oldest_sample_age_ms: 1000, publish_interval_ms: 1000 }), false);
  assert.equal(hasLiveBacklog({ queue_high_watermark: 4096, dropped_samples: 500 }), false);
  assert.equal(hasLiveBacklog({ queue_depth: null, oldest_sample_age_ms: " " }), false);
});

test("una pausa de entrega tiene prioridad mientras dejan de llegar lotes", () => {
  const state = { sampleCount: 20, lastReceivedAt: 1000, now: 1100, liveBacklog: true,
    connection: { mqttConnected: true, websocketConnected: true } };
  assert.equal(deriveRuntimeState(state).label, "Recuperando el directo");
  assert.equal(deriveRuntimeState({ ...state, now: 5000 }).label, "Sin muestras recientes");
  assert.equal(deriveRuntimeState({ ...state, sampleCount: 0 }).label, "Esperando muestras");
  assert.equal(deriveRuntimeState({ ...state, mode: "replay", replayState: { status: "playing" } }).shortLabel, "REPLAY");
});

test("los lotes de las 19:21 ya en tránsito mantienen la recuperación hasta alcanzar el frente", () => {
  // Relative device/receipt times and counts from 2026-11-23. No signal values.
  const hasLiveBacklog = createLiveBacklogTracker();
  const rows = [
    // Receipt, first/last device time, batch size, FIFO age, expected state.
    [0, 0, 91, 19, 92, false], [1424, 100, 190, 19, 92, true],
    [1441, 200, 357, 32, 358, true], [1467, 362, 517, 32, 1190, true],
    [1523, 522, 691, 32, 1080, true], [1569, 696, 853, 32, 956, true],
    [1661, 858, 1017, 32, 844, true], [1695, 1022, 1188, 32, 750, true],
    [1736, 1193, 1351, 32, 629, true], [1803, 1356, 1515, 32, 516, true],
    [1837, 1520, 1700, 32, 402, false]
  ];
  let index = 0;
  for (const [arrival, from, through, count, age, recovering] of rows) {
    const common = { device_id: 'fixture', session_id: 'A', oldest_sample_age_ms: age, received_at: arrival };
    assert.equal(hasLiveBacklog({ ...common, sample_index: index, time_ms: from },
      { ...common, sample_index: index + count - 1, time_ms: through }), recovering, `receipt ${arrival}`);
    index += count;
  }
});

test("la demora inferida se reinicia en un salto de índice y se reancla con cadencia y FIFO normales", () => {
  const hasLiveBacklog = createLiveBacklogTracker();
  const send = (i, arrival) => hasLiveBacklog({ device_id: 'fixture', session_id: 'A',
    sample_index: i, time_ms: i * 100, received_at: arrival, oldest_sample_age_ms: 90, publish_interval_ms: 100 });
  assert.equal(send(0, 0), false);
  assert.equal(send(1, 60100), true);
  for (let i = 2; i <= 10; i++) assert.equal(send(i, 60000 + i * 100), true);
  assert.equal(send(11, 61100), false, 'un segundo de adquisición y recepción al día');
  assert.equal(send(12, 65000), true);
  assert.equal(send(15, 65100), false, 'tras un salto de índice la telemetría del nuevo lote establece la referencia');
});
