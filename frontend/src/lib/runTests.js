import "./inferencePresentation.test.js";
import "./signalHierarchy.test.js";
import "./monitorPresentation.test.js";
import "./replaySourceControls.test.js";
import "./analyticalIdentity.test.js";
import "./inferenceClient.test.js";
import "./inferenceServiceStatus.test.js";
import "./referenceReplayClock.test.js";
import "./issue142Mode.test.js";
import "./analyticalConsumer.test.js";
import "./ecgIngestion.test.js";
import "./ecgAnalyticalPipeline.test.js";
import "./ecgHooksIntegration.test.js";
import "./ecgCaptureSelection.test.js";
import "./ecgCsv.test.js";
import "./ecgStatus.test.js";
import "./ecgUiPolicy.test.js";
import assert from "node:assert/strict";
import test from "node:test";
import {
  advanceLivePlayout, appendSamples, buildMonitorStats, expectedSampleIntervalMs,
  isSampleDiscontinuity, latestTimelineStart, LIVE_PLAYOUT_DELAY_MS, MAX_BUFFER_SIZE, samplesFromMessage
} from "./ecgStream.js";
import { estimateExperimentalPulse, estimateRrIntervals, isPulseEstimateStale } from "./ecgPulse.js";
import { parseEcgCsv } from "./ecgCsv.js";

function syntheticSamples(length = 1600) {
  // Señal sintética reproducible para regresión lógica, sin pretensión de validación ECG.
  return Array.from({ length }, (_, index) => ({
    value: 500 + 200 * Math.exp(-(((index % 160 - 60) / 4) ** 2)),
    sample_index: index,
    time_ms: index * 5,
    acquisition_sampling_rate_hz: 200,
    source: "A0",
    lead: "unknown"
  }));
}

function assertFiniteNumbers(value) {
  if (typeof value === "number") assert.ok(Number.isFinite(value));
  else if (value && typeof value === "object") Object.values(value).forEach(assertFiniteNumbers);
}

test("ecg_batch conserva todas las muestras válidas, orden, tiempo y herencia sin mutar RAW", () => {
  const message = Object.freeze({
    type: "ecg_batch", device_id: "test", session_id: "synthetic", lead: "unknown",
    source: "A0", acquisition_sampling_rate_hz: 200, publish_interval_ms: 100,
    dropped_samples: 7, received_at: "2026-01-01T00:00:00Z",
    queue_capacity: 512, queue_depth: 300, queue_high_watermark: 438,
    free_heap_bytes: 12000, oldest_sample_age_ms: 1500,
    samples: Object.freeze([Object.freeze({ value: 501, sample_index: 20, time_ms: 105 }),
      Object.freeze({ value: 502, sample_index: 21, time_ms: 111, lead: "unknown" })])
  });
  const samples = samplesFromMessage(message);
  assert.deepEqual(samples.map(({ value, sample_index, time_ms }) => [value, sample_index, time_ms]),
    [[501, 20, 105], [502, 21, 111]]);
  assert.ok(samples.every((sample) => sample.device_id === "test" && sample.dropped_samples === 7 &&
    sample.received_at === message.received_at && sample.type === "ecg_sample"));
  assert.equal(message.type, "ecg_batch");
  assert.equal(samplesFromMessage({ type: "ecg_sample", value: 0, time_ms: 0 })[0].value, 0);
  assert.deepEqual(samplesFromMessage({ type: "ecg_batch", samples: [null, { value: "" }, { value: null }] }), []);
  assert.equal(samplesFromMessage({ type: "ecg_sample", value: 500, time_ms: null })[0].time_ms, null);
});

test("la continuidad admite jitter y corta huecos, índices perdidos, reinicios y cambios de sesión", () => {
  const samples = syntheticSamples(4);
  samples[1] = { ...samples[1], time_ms: 7 };
  samples[2] = { ...samples[2], time_ms: 14 };
  samples[3] = { ...samples[3], time_ms: 105 };
  const step = expectedSampleIntervalMs(samples);
  assert.equal(step, 5);
  // Este booleano selecciona moveTo/lineTo en el canvas: el gap inicia otro segmento.
  assert.deepEqual(samples.map((sample, index) => isSampleDiscontinuity(samples[index - 1], sample, step)),
    [true, false, false, true]);
  assert.equal(isSampleDiscontinuity(samples[0], { ...samples[1], sample_index: 9 }, step), true);
  assert.equal(isSampleDiscontinuity(samples[0], { ...samples[1], time_ms: 0 }, step), true);
  assert.equal(isSampleDiscontinuity(samples[0], { ...samples[1], session_id: "new" }, step), true);
  assert.equal(isSampleDiscontinuity(samples[0], { ...samples[1], time_ms: null }, step), true);
  const historical = samples.map((sample, index) => ({ ...sample, time_ms: index * 100 }));
  assert.equal(expectedSampleIntervalMs(historical), 5);
  assert.equal(isSampleDiscontinuity(historical[0], historical[1], 5), true);
  assert.equal(latestTimelineStart(samples), 0);
  const restarted = [...samples, ...syntheticSamples(4)];
  assert.equal(latestTimelineStart(restarted), samples.length);
  assert.equal(latestTimelineStart([...samples, { ...samples.at(-1), time_ms: 110, session_id: "new" }]), samples.length);
  assert.equal(buildMonitorStats(restarted, restarted.length, 0).bufferDurationMs, 15);
});

test("las métricas diferencian frecuencia nominal, recibida, huecos y overflow del límite visual", () => {
  const samples = [0, 5, 10, 110].map((time_ms, sample_index) => ({
    time_ms, sample_index, value: 500, acquisition_sampling_rate_hz: 200, dropped_samples: 12
  }));
  const stats = buildMonitorStats(samples, 4, 0);
  assert.equal(stats.acquisitionSamplingRateHz, 200);
  assert.equal(stats.effectiveSamplingRateHz, 3000 / 110);
  assert.equal(stats.gapCount, 1);
  assert.equal(stats.maxGapMs, 100);
  assert.equal(stats.deviceDroppedSamples, 12);
  assert.equal(stats.droppedCount, 0);
  const buffer = { current: [] };
  const input = Array.from({ length: MAX_BUFFER_SIZE + 3 }, (_, sample_index) => ({ value: 500, sample_index }));
  assert.equal(appendSamples(buffer, input), 3);
  assert.equal(buffer.current.length, MAX_BUFFER_SIZE);
  assert.equal(buffer.current[0].sample_index, 3);
});

test("el reloj visual convierte lotes de 100 ms en refrescos a 60 Hz sin fabricar muestras", () => {
  let clock = null;
  const times = [];
  const arrivalTimes = [];
  for (let frame = 0; frame < 60; frame += 1) {
    const now = frame * 1000 / 60;
    const latest = Object.freeze({ time_ms: Math.floor(now / 100) * 100 + 95 });
    clock = advanceLivePlayout(clock, latest, now);
    assert.ok(clock.timeMs <= latest.time_ms);
    assert.ok(latest.time_ms - clock.timeMs <= LIVE_PLAYOUT_DELAY_MS + 1e-9);
    times.push(clock.timeMs);
    arrivalTimes.push(latest.time_ms);
  }
  assert.equal(new Set(arrivalTimes).size, 10);
  assert.equal(new Set(times).size, 60);
  assert.ok(times.slice(1).every((time, index) => time > times[index] && time - times[index] < 17));
  const stalled = advanceLivePlayout(clock, { time_ms: clock.latestTime }, 10_000);
  assert.equal(stalled.timeMs, stalled.latestTime);
  const reset = advanceLivePlayout(stalled, { time_ms: 5, session_id: "new" }, 10_001);
  assert.equal(reset.timeMs, 5 - LIVE_PLAYOUT_DELAY_MS);
  const backlog = advanceLivePlayout(reset, { time_ms: 50_000, session_id: "new" }, 10_002);
  assert.equal(backlog.timeMs, 50_000 - LIVE_PLAYOUT_DELAY_MS);
  assert.equal(advanceLivePlayout(null, { time_ms: null }, 0), null);
});

test("el pulso experimental conserva RAW y requiere varios intervalos de un tramo continuo", () => {
  const samples = syntheticSamples().map(Object.freeze);
  const before = JSON.stringify(samples);
  const result = estimateExperimentalPulse(Object.freeze(samples));
  assert.equal(result.label, "experimental");
  assert.equal(result.nonDiagnostic, true);
  assert.equal(result.pulseBpm, 75);
  assert.equal(result.intervalsUsed, 3);
  assertFiniteNumbers(result);
  assert.equal(JSON.stringify(samples), before);
  assert.equal(estimateExperimentalPulse(samples.slice(0, 200)).pulseBpm, null);
  const receivedAt = "2026-01-01T00:00:00Z";
  assert.equal(isPulseEstimateStale(receivedAt, Date.parse(receivedAt) + 2200), false);
  assert.equal(isPulseEstimateStale(receivedAt, Date.parse(receivedAt) + 2201), true);
  assert.equal(isPulseEstimateStale(null, Date.parse(receivedAt)), true);
});

test("ningún R-R atraviesa un hueco ni se rescata un pulso anterior a una discontinuidad", () => {
  const samples = syntheticSamples();
  const gapAt = 1200;
  const gapped = samples.map((sample, index) => ({ ...sample, time_ms: sample.time_ms + (index >= gapAt ? 500 : 0) }));
  const result = estimateExperimentalPulse(gapped);
  assert.equal(result.pulseBpm, null);
  assert.ok(result.rrIntervals.every((interval) => interval.start_time_ms >= gapped[gapAt].time_ms));
  assert.deepEqual(estimateRrIntervals([
    { time_ms: 1000, segment_start_time_ms: 0 },
    { time_ms: 1800, segment_start_time_ms: 1500 }
  ]), []);
  const frequentGaps = samples.filter((_, index) => index % 160 < 65 || index % 160 > 145);
  assert.equal(estimateExperimentalPulse(frequentGaps).pulseBpm, null);
});

test("saturación, planitud, ruido extremo e impulsos no producen BPM aparentemente válidos", () => {
  const samples = syntheticSamples();
  const cases = [
    samples.map((sample, index) => ({ ...sample, value: index % 160 === 60 ? 1023 : 0 })),
    samples.map((sample, index) => ({ ...sample, value: index % 160 === 60 ? 950 : 500 })),
    samples.map((sample) => ({ ...sample, value: 500 })),
    samples.map((sample, index) => ({ ...sample, value: index > samples.length - 400 ? 500 : sample.value })),
    samples.map((sample, index) => ({ ...sample, value: index % 2 ? 900 : 100 })),
    samples.map((sample, index) => ({ ...sample, time_ms: index * 100 })),
    [...samples.slice(0, -1), { ...samples.at(-1), time_ms: NaN }]
  ];
  for (const data of cases) {
    const result = estimateExperimentalPulse(data);
    assert.equal(result.pulseBpm, null);
    assert.equal(result.quality.sufficient, false);
    assertFiniteNumbers(result);
  }
});

test("el ruido extremo reciente invalida el pulso aunque el historial conserve intervalos aceptables", () => {
  const samples = syntheticSamples();
  assert.equal(estimateExperimentalPulse(samples).pulseBpm, 75);
  for (const noisySampleCount of [200, 300]) {
    const noisyTail = samples.map((sample, index) => Object.freeze({
      ...sample,
      value: index >= samples.length - noisySampleCount ? (index % 2 ? 900 : 100) : sample.value
    }));
    const before = JSON.stringify(noisyTail);
    const result = estimateExperimentalPulse(Object.freeze(noisyTail));
    assert.equal(result.quality.sufficient, false);
    assert.equal(result.pulseBpm, null);
    assert.equal(result.intervalsUsed, 0);
    assert.deepEqual(result.peaks, []);
    assertFiniteNumbers(result);
    assert.equal(JSON.stringify(noisyTail), before);
  }
});

test("un lote atrasado no presenta pulso actual y la recepción fresca recupera el análisis", () => {
  const samples = syntheticSamples();
  const batch = (rawSamples, age) => samplesFromMessage({
    type: "ecg_batch", oldest_sample_age_ms: age, samples: rawSamples
  }).map(Object.freeze);
  const delayed = Object.freeze([
    ...samples.slice(0, -32), ...batch(samples.slice(-32), 2201)
  ]);
  const before = JSON.stringify(delayed);
  const result = estimateExperimentalPulse(delayed);
  assert.equal(result.quality.sufficient, false);
  assert.match(result.quality.reason, /Datos recibidos con retraso/);
  assert.equal(result.pulseBpm, null);
  assert.equal(result.intervalsUsed, 0);
  assert.equal(JSON.stringify(delayed), before);
  const recovered = [...delayed, ...batch(syntheticSamples(1632).slice(1600), 160)];
  assert.equal(estimateExperimentalPulse(recovered).pulseBpm, 75);
  const atAgeLimit = [...samples.slice(0, -32), ...batch(samples.slice(-32), 2200)];
  assert.equal(estimateExperimentalPulse(atAgeLimit).pulseBpm, 75);
  assert.equal(estimateExperimentalPulse(samples).pulseBpm, 75);
  const replay = delayed.map((sample) => ({ ...sample, mode: "replay", time_source: "recorded" }));
  assert.equal(estimateExperimentalPulse(replay).pulseBpm, 75);
});

test("Replay conserva valores y gaps; los tiempos generados o reajustados no justifican pulso", () => {
  const replay = parseEcgCsv("value,time_ms,acquisition_sampling_rate_hz\n500,0,200\n600,5,200\n510,110,200");
  assert.deepEqual(replay.timelineMs, [0, 5, 110]);
  assert.deepEqual(replay.samples.map((sample) => sample.source_time_ms), [0, 5, 110]);
  assert.equal(isSampleDiscontinuity(replay.samples[1], replay.samples[2], 5), true);
  const reset = parseEcgCsv("value,time_ms\n500,100\n510,5\n520,10");
  assert.equal(reset.samples[1].source_time_ms, 5);
  assert.equal(reset.samples[1].time_source, "adjusted");
  assert.equal(isSampleDiscontinuity(reset.samples[0], reset.samples[1], 5), true);
  const generated = parseEcgCsv("value,acquisition_sampling_rate_hz\n" +
    syntheticSamples().map((sample) => `${sample.value},200`).join("\n"));
  assert.equal(generated.samples[0].time_source, "generated");
  assert.equal(estimateExperimentalPulse(generated.samples).pulseBpm, null);
  const generatedStats = buildMonitorStats(generated.samples, generated.samples.length, 0);
  assert.equal(generatedStats.effectiveSamplingRateHz, null);
  assert.equal(generatedStats.maxGapMs, null);
});
