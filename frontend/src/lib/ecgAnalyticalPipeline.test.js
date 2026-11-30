import assert from "node:assert/strict";
import { createRequire } from "node:module";
import test from "node:test";
import { createEcgIngestion } from "./ecgIngestion.js";

// Real backend normalizer and the production frontend fork; no transport,
// acquisition, scientific dataset, model or network is started by these tests.
const require = createRequire(import.meta.url);
const { normalizeEcgMessage } = require("../../../backend/src/utils/normalizeEcgMessage.js");
const samples = (count) => Array.from({ length: count }, (_, index) => ({
  sample_index: index, time_ms: index * 5, value: 400 + (index % 29)
}));
function normalized(rows, extra = {}) {
  return normalizeEcgMessage(Buffer.from(JSON.stringify({
    device_id: "FABRICATED-DEVICE", session_id: "FABRICATED-SESSION", source: "A0",
    lead: "unknown", acquisition_sampling_rate_hz: 200, publish_interval_ms: 100,
    ...extra, samples: rows
  })), "fixture/ecg");
}
function semantics(window) {
  const { execution_id: _execution, ...rest } = window;
  return rest;
}

test("real backend normalization -> production ingestion analyzes every row before visual eviction", () => {
  const rows = samples(12401);
  let expected;
  for (const [batch, capacity] of [[1, 7], [10, 12000], [32, 31], [12401, 127]]) {
    const buffer = { current: [] }, outputs = [];
    const pipeline = createEcgIngestion({ bufferRef: buffer, visualCapacity: capacity,
      sourceId: "fixture/backend-production-fork", onWindow: (window) => outputs.push(window) });
    for (let start = 0; start < rows.length; start += batch) {
      const raw = normalized(rows.slice(start, start + batch));
      const immutable = JSON.stringify(raw);
      pipeline.ingestMessage(raw);
      assert.equal(JSON.stringify(raw), immutable);
    }
    const result = outputs.map(semantics);
    assert.equal(result.length, 6);
    assert.ok(result.every((window) => window.availability === "ready" && window.X.length === 2000));
    assert.deepEqual(result.flatMap((window) => window.samples.source_indices),
      Array.from({ length: 12000 }, (_, index) => index));
    assert.equal(pipeline.getState().total_samples_received, rows.length);
    assert.equal(buffer.current.length, capacity);
    assert.equal(buffer.current[0].sample_index, rows.length - capacity);
    if (expected) assert.deepEqual(result, expected);
    else expected = result;
    pipeline.dispose();
    assert.equal(pipeline.getState().retained_samples, 0);
  }
});

test("an invalid original value omitted by the visual normalizer still invalidates its analytical window", () => {
  const rows = samples(2001); rows[500] = { ...rows[500], value: "not-numeric" };
  const pipeline = createEcgIngestion({ sourceId: "fixture/invalid-original-value" });
  const result = pipeline.ingestMessage(normalized(rows));
  assert.equal(result.incomingSamples.length, 2000);
  assert.equal(result.windows.length, 1);
  assert.equal(result.windows[0].raw_sample_count, 2000);
  assert.equal(result.windows[0].samples.values[500], null);
  assert.equal(result.windows[0].availability, "not_ready");
  assert.equal(result.windows[0].reason_code, "invalid_data");
  assert.equal(result.windows[0].X, null);
  pipeline.dispose();
});

test("whitespace original values and timestamps are not coerced to zero by the analytical adapter", () => {
  const badValue = samples(2001); badValue[500] = { ...badValue[500], value: "  " };
  const pipeline = createEcgIngestion({ sourceId: "fixture/whitespace-original-value" });
  const result = pipeline.ingestMessage(normalized(badValue));
  assert.equal(result.incomingSamples.length, 2000);
  assert.equal(result.windows[0].availability, "not_ready");
  assert.equal(result.windows[0].samples.values[500], null);
  assert.equal(result.windows[0].X, null);
  pipeline.dispose();
  const missingTime = createEcgIngestion({ sourceId: "fixture/whitespace-original-time" });
  const state = missingTime.ingestMessage(normalized([{ sample_index: 0, time_ms: " ", value: 400 }])).analysis;
  assert.equal(state.availability, "not_ready");
  assert.equal(state.reason_code, "invalid_data");
  missingTime.dispose();
});

test("original source changes and reconnection executions cannot be completed by obsolete deliveries", () => {
  const pipeline = createEcgIngestion({ sourceId: "fixture/reconnection" });
  pipeline.ingestMessage(normalized(samples(1000)));
  const oldExecution = pipeline.getState().execution_id;
  const oldObservedEpoch = pipeline.getState().signal_epoch_id;
  pipeline.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  const retainedVisualBeforeStale = pipeline.bufferRef.current.length;
  const old = pipeline.ingestMessage(normalized(samples(2001)), { executionId: oldExecution });
  assert.deepEqual(old.windows, []);
  assert.equal(old.analysis.total_samples_received, 0);
  assert.equal(pipeline.bufferRef.current.length, retainedVisualBeforeStale);
  const fresh = pipeline.ingestMessage(normalized(samples(2001)));
  assert.equal(fresh.windows.length, 1);
  assert.equal(fresh.windows[0].availability, "ready");
  assert.equal(fresh.windows[0].start_tick, 0);
  assert.notEqual(fresh.windows[0].signal_epoch_id, oldObservedEpoch);
  const untouched = createEcgIngestion({ sourceId: "fixture/reconnection" });
  // The control has the same observed source history and reconnect. Only the
  // rejected obsolete delivery differs; reconnect epochs must not be reused.
  untouched.ingestMessage(normalized(samples(1000)));
  untouched.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  const reference = untouched.ingestMessage(normalized(samples(2001)));
  assert.deepEqual(fresh.windows.map(semantics), reference.windows.map(semantics));
  pipeline.dispose();
  untouched.dispose();
});
