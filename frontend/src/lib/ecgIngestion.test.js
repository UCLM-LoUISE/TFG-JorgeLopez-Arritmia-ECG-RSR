import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";
import { parseEcgCsv } from "./ecgCsv.js";
import { createEcgIngestion, csvTextSha256 } from "./ecgIngestion.js";

const rows = (count = 4001) => Array.from({ length: count }, (_, index) => ({
  value: 450 + index % 17, sample_index: index, time_ms: index * 5,
  source: "A0", lead: "unknown", acquisition_sampling_rate_hz: 200
}));
const batch = (samples) => ({ type: "ecg_batch", device_id: "FABRICATED-141",
  session_id: "FIXTURE-ONLY", samples });
const csv = (samples) => "value,time_ms,sample_index,source,lead,acquisition_sampling_rate_hz\n" +
  samples.map((r) => `${r.value},${r.time_ms},${r.sample_index},${r.source},${r.lead},${r.acquisition_sampling_rate_hz}`).join("\n");
const analysisProjection = (w) => ({ window_id: w.window_id, start_tick: w.start_tick, end_tick: w.end_tick,
  source_ref: w.source_ref, signal_epoch_id: w.signal_epoch_id, clock_id: w.clock_id,
  X: w.X, samples: w.samples, availability: w.availability, reason_code: w.reason_code,
  technical_quality: w.technical_quality, expected: w.expected });

// These numerical rows are fabricated transport fixtures, not ECG or AFIB simulations.
test("original CSV rows retain invalid values, missing acquired indices and unrepaired clocks", () => {
  const parsed = parseEcgCsv("value,time_ms,sample_index,device_session_id\n500,100,7,ORIGINAL\nbad,105,8,ORIGINAL\n510,5,,ORIGINAL\n520,,,ORIGINAL");
  assert.equal(parsed.samples.length, 3);
  assert.equal(parsed.analyticalRows.length, 4);
  assert.deepEqual(parsed.analyticalEndOffsets, [1, 3, 4]);
  assert.equal(parsed.analyticalRows[1].value, null);
  assert.equal(parsed.analyticalRows[2].sample_index, null);
  assert.equal(parsed.analyticalRows[2].time_ms, 5);
  assert.equal(parsed.analyticalRows[3].time_ms, null);
  assert.equal(parsed.analyticalRows[0].device_session_id, "ORIGINAL");
  assert.equal(parsed.samples[1].time_source, "adjusted");
  assert.notEqual(parsed.samples[1].time_ms, parsed.analyticalRows[2].time_ms);
});

test("CSV text SHA-256 is a content identity using the platform implementation", async () => {
  assert.equal(await csvTextSha256("abc"), createHash("sha256").update("abc").digest("hex"));
});

test("live ingestion forks before visual eviction and is invariant to batches 1/10/32/irregular", () => {
  const input = rows();
  const runs = [];
  for (const sizes of [[1], [10], [32], [7, 113, 2, 19]]) {
    const output = [];
    const bufferRef = { current: [] };
    const ingress = createEcgIngestion({ sourceId: "FIXTURE-LIVE", bufferRef,
      visualCapacity: 11, onWindow: (w) => output.push(analysisProjection(w)) });
    let cursor = 0, position = 0, dropped = 0;
    while (cursor < input.length) {
      const n = sizes[position++ % sizes.length];
      const r = ingress.ingestMessage(batch(input.slice(cursor, cursor + n)));
      dropped += r.droppedCount;
      cursor += n;
    }
    assert.equal(ingress.getState().total_samples_received, 4001);
    assert.equal(bufferRef.current.length, 11);
    assert.equal(dropped, 3990);
    assert.equal(output.length, 2);
    assert.ok(output.every((w) => w.availability === "ready"));
    runs.push(output);
  }
  for (const run of runs.slice(1)) assert.deepEqual(run, runs[0]);
});

test("real CSV parser to ingestion to consumer is invariant to delivery speed, canvas retention and decoration", () => {
  const parsed = parseEcgCsv(csv(rows(8001)));
  const variants = [
    { step: 1, cap: 3, offset: 0 }, { step: 37, cap: 800, offset: 7000 },
    { step: 8001, cap: 12000, offset: -1200 }
  ];
  const runs = [];
  for (const { step, cap, offset } of variants) {
    const output = [];
    const bufferRef = { current: [] };
    const ingress = createEcgIngestion({ sourceType: "capture_replay", bufferRef,
      visualCapacity: cap, onWindow: (w) => output.push(analysisProjection(w)) });
    ingress.loadReplay(parsed, { sourceId: "FIXTURE-CSV", artifactHash: "a".repeat(64) });
    for (let end = step; end < parsed.samples.length + step; end += step) {
      ingress.deliverReplayThrough(Math.min(end, parsed.samples.length), {
        visualTransform: (points) => points.map((p) => ({ ...p, time_ms: p.time_ms + offset,
          received_at: "FABRICATED-VISUAL-TIME" }))
      });
    }
    assert.equal(output.length, 4);
    assert.equal(ingress.getState().total_samples_received, 8001);
    assert.equal(bufferRef.current.length, Math.min(cap, parsed.samples.length));
    assert.equal(output[0].samples.time_ticks[0], 0);
    assert.equal(output[0].expected, null);
    runs.push(output);
  }
  for (const run of runs.slice(1)) assert.deepEqual(run, runs[0]);
});

test("invalid CSV row is not silently removed from the analytical window", () => {
  const input = rows(2001); input[400] = { ...input[400], value: "not-a-number" };
  const parsed = parseEcgCsv(csv(input));
  const ingress = createEcgIngestion(); ingress.loadReplay(parsed, { sourceId: "FIXTURE-INVALID" });
  const result = ingress.deliverReplayThrough(parsed.samples.length);
  assert.equal(parsed.ignoredRows, 1);
  assert.equal(result.windows[0].availability, "not_ready");
  assert.equal(result.windows[0].reason_code, "invalid_data");
  assert.equal(result.windows[0].X, null);
  assert.equal(result.windows[0].raw_sample_count, 2000);
});

test("irregular original ADC marks do not become 2000 nominally reconstructed samples", () => {
  const input = rows(1501).map((row, i) => ({ ...row, time_ms: i * 7 }));
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-IRREGULAR" });
  const result = ingress.ingestMessage(batch(input));
  assert.equal(result.windows.length, 1);
  assert.equal(result.windows[0].availability, "ready");
  assert.equal(result.windows[0].raw_sample_count, 1429);
  assert.deepEqual(result.windows[0].samples.time_ticks, input.slice(0, 1429).map((r) => r.time_ms));
  assert.equal(result.windows[0].timebase.uniform_period_ticks, null);
});

test("CSV seek reconstructs the original prefix, not the last visual buffer", () => {
  const parsed = parseEcgCsv(csv(rows(6001)));
  const output = [];
  const ingress = createEcgIngestion({ visualCapacity: 3, onWindow: (w) => output.push(w) });
  ingress.loadReplay(parsed, { sourceId: "FIXTURE-SEEK" });
  ingress.deliverReplayThrough(6001);
  const first = output.map(analysisProjection);
  const oldExecution = ingress.getState().execution_id;
  output.length = 0;
  ingress.rebuildReplay(2001);
  assert.notEqual(ingress.getState().execution_id, oldExecution);
  assert.deepEqual(output.map(analysisProjection), first.slice(0, 1));
  ingress.deliverReplayThrough(6001);
  assert.deepEqual(output.map(analysisProjection), first);
  assert.equal(ingress.bufferRef.current.length, 3);
  output.length = 0;
  ingress.rebuildReplay(0);
  assert.equal(ingress.getState().retained_samples, 0);
  ingress.deliverReplayThrough(6001);
  assert.deepEqual(output.map(analysisProjection), first);
});

test("EOF retains the final incomplete window without extending the device clock", () => {
  const parsed = parseEcgCsv(csv(rows(2010)));
  const ingress = createEcgIngestion(); ingress.loadReplay(parsed, { sourceId: "FIXTURE-EOF" });
  ingress.deliverReplayThrough(2010);
  const finished = ingress.finishReplay();
  assert.equal(finished.windows.length, 1);
  assert.equal(finished.windows[0].reason_code, "insufficient_data");
  assert.equal(finished.windows[0].decision_time, null);
  assert.equal(finished.state.data_complete_until_tick, 10045);
  assert.equal(finished.windows[0].raw_sample_count, 10);
  assert.equal(ingress.finishReplay().windows.length, 0);
});

test("legacy CSV session_id remains capture context, not an invented device session", () => {
  const parsed = parseEcgCsv(csv(rows(2001)).replace('value,time_ms,', 'session_id,value,time_ms,').replaceAll('\n', '\nBACKEND-CAPTURE,'));
  const ingress = createEcgIngestion();
  ingress.loadReplay(parsed, { sourceId: "FIXTURE-CAPTURE", captureId: "fixture-backend:subject/session" });
  const window = ingress.deliverReplayThrough(parsed.samples.length).windows[0];
  assert.equal(window.identity.capture_id, "fixture-backend:subject/session");
  assert.equal(window.identity.device_session_id, null);
  assert.equal(window.expected, null);
});

test("stale execution is rejected before it can mutate adapter origin or visual state", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-STALE" });
  const stale = ingress.beginExecution({ reason: "reset" });
  const current = ingress.beginExecution({ reason: "source_changed" });
  const rejected = ingress.ingestMessage(batch(rows(1).map((r) => ({ ...r, time_ms: 9999 }))), { executionId: stale });
  assert.deepEqual(rejected.incomingSamples, []);
  assert.equal(ingress.bufferRef.current.length, 0);
  const accepted = ingress.ingestMessage(batch(rows(2001)), { executionId: current });
  assert.equal(accepted.windows[0].start_tick, 0);
  assert.equal(accepted.windows[0].availability, "ready");
});

test("generated presentation timestamps without original evidence remain unavailable", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-PRESENTATION" });
  const input = rows(2001).map((r) => ({ ...r, time_source: "generated", source_time_ms: null }));
  const r = ingress.ingestMessage(batch(input));
  assert.equal(r.analysis.reason_code, "invalid_data");
  assert.equal(r.analysis.flags.includes("reconstruction_not_verified"), true);
  assert.equal(r.windows.length, 0);
});

test("missing original timestamps/unsupported source policy never become a ready input", () => {
  for (const input of [rows(2001).map((r) => ({ ...r, time_ms: null })),
    rows(2001).map((r) => ({ ...r, acquisition_sampling_rate_hz: 100 }))]) {
    const ingress = createEcgIngestion(); const r = ingress.ingestMessage(batch(input));
    assert.equal(r.windows.length, 0);
    assert.ok(["invalid_data", "incompatible_input"].includes(r.analysis.reason_code));
  }
});

test("anchor provenance declared on the first row is retained across later rows and batches", () => {
  const input = rows(2001); input[0] = { ...input[0], grid_origin_tick: 0 };
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-FIRST-ANCHOR" });
  ingress.ingestMessage(batch(input.slice(0, 17)));
  const r = ingress.ingestMessage(batch(input.slice(17)));
  assert.equal(r.windows.length, 1);
  assert.equal(r.windows[0].availability, "ready");
  assert.equal(r.windows[0].timebase.grid_origin_tick, 0);
  assert.equal(r.windows[0].provenance.identity_mapping.grid_origin_tick, "original explicit anchor");
});

test("large replay prefix reconstruction is bounded visually without a spread-argument overflow", () => {
  const input = rows(130001);
  const parsed = parseEcgCsv(csv(input));
  const ingress = createEcgIngestion({ visualCapacity: 9 });
  ingress.loadReplay(parsed, { sourceId: "FIXTURE-LARGE-PREFIX" });
  const result = ingress.rebuildReplay(parsed.samples.length);
  assert.equal(result.windows.length, 65);
  assert.equal(ingress.bufferRef.current.length, 9);
  assert.equal(ingress.getState().total_samples_received, 130001);
  assert.ok(ingress.getState().retained_samples <= 12000);
  assert.equal(result.windows[0].start_tick, 0);
  assert.equal(result.windows.at(-1).end_tick, 650000);
});

test("absent original channel metadata is not silently asserted as A0/ADC", () => {
  const input = rows(2001).map(({ source: _source, ...sample }) => sample);
  const ingress = createEcgIngestion();
  const result = ingress.ingestMessage(batch(input));
  assert.equal(result.windows.length, 0);
  assert.equal(result.analysis.reason_code, "invalid_data");
});

test("a contradictory explicit anchor in the source is not silently replaced by the observed anchor", () => {
  const input = rows(2001); input[100] = { ...input[100], grid_origin_tick: 700000 };
  const ingress = createEcgIngestion();
  const result = ingress.ingestMessage(batch(input));
  assert.ok(result.windows.every((window) => window.availability !== "ready"));
  assert.equal(result.analysis.reason_code, "invalid_data");
});

test("an invalid initial source cannot poison a different later identified source", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-SOURCE-ISOLATION" });
  const invalid = ingress.ingestMessage({ type: "ecg_sample", device_id: "FABRICATED-A",
    time_ms: 0, value: 1, acquisition_sampling_rate_hz: 200 });
  assert.equal(invalid.analysis.reason_code, "invalid_data");
  const accepted = ingress.ingestMessage({ ...batch(rows(2001)), device_id: "FABRICATED-B" });
  assert.equal(accepted.windows.length, 1);
  assert.equal(accepted.windows[0].availability, "ready");
  assert.equal(accepted.windows[0].identity.device_id, "FABRICATED-B");
  assert.equal(accepted.analysis.total_samples_received, 2001);
});

const originalEpochRows = (start, count, origin = 0, epoch = "R3-original-epoch") =>
  rows(count).map((row, index) => ({ ...row, sample_index: start + index,
    time_ms: origin + (start + index) * 5, device_id: "R3-FABRICATED-DEVICE",
    device_session_id: "R3-FABRICATED-SESSION", signal_epoch_id: epoch, clock_id: "R3-original-clock",
    // This fixture declares the real original anchor; index zero alone is not
    // evidence of an epoch beginning in the production adapter.
    ...(start === 0 && index === 0 ? { grid_origin_tick: origin } : {}) }));

test("a transport reset cannot reanchor the same original device epoch at its first new packet", () => {
  for (const origin of [0, 12345]) {
    const ingress = createEcgIngestion({ sourceId: "FIXTURE-R3-ORIGINAL" });
    ingress.ingestRows(originalEpochRows(0, 1001, origin));
    const before = ingress.getState();
    ingress.beginExecution({ reason: "reset", reconstruction: "from_origin" });
    const continued = ingress.ingestRows(originalEpochRows(1001, 2001, origin));
    assert.equal(continued.analysis.window_policy.grid_origin_tick, origin);
    assert.equal(continued.analysis.signal_epoch_id, before.signal_epoch_id);
    assert.equal(continued.analysis.reconstruction_verified, false);
    assert.equal(continued.analysis.reason_code, "invalid_data");
    assert.ok(continued.analysis.flags.includes("reconstruction_not_verified"));
    assert.ok(continued.windows.every((window) => window.availability === "not_ready"));
    const final = ingress.getConsumer().finish({ end_of_source: true });
    assert.ok(final.windows.every((window) => window.availability === "not_ready"));
  }
});

test("an original epoch anchor survives another source and returning to its incomplete prefix", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R3-RETURN" });
  const first = originalEpochRows(0, 101, 17000, "R3-original-A");
  first[0].grid_origin_tick = 17000;
  ingress.ingestRows(first);
  ingress.ingestRows(originalEpochRows(0, 101, 45000, "R3-original-B"));
  const returned = ingress.ingestRows(originalEpochRows(101, 2001, 17000, "R3-original-A"));
  assert.equal(returned.analysis.window_policy.grid_origin_tick, 17000);
  assert.equal(returned.analysis.reconstruction_verified, false);
  assert.ok(returned.windows.every((window) => window.availability !== "ready"));
});

test("a contradictory declared replacement origin cannot make the same original epoch ready after reset", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R3-CONTRADICTORY" });
  ingress.ingestRows(originalEpochRows(0, 101));
  ingress.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  const changed = originalEpochRows(101, 2001).map((row) => ({ ...row, grid_origin_tick: 505 }));
  const result = ingress.ingestRows(changed);
  assert.equal(result.analysis.reason_code, "invalid_data");
  assert.ok(result.windows.every((window) => window.availability !== "ready"));
  assert.ok(result.analysis.flags.includes("reconstruction_not_verified"));
});

test("a reconnect without an original epoch gets a new observed segment identity without asserting a physical boot", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R3-OBSERVED" });
  const initial = ingress.ingestMessage(batch(rows(1001)));
  ingress.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  const later = rows(2001).map((row, index) => ({ ...row,
    time_ms: 5005 + index * 5, sample_index: 1001 + index }));
  const observed = ingress.ingestMessage(batch(later));
  assert.notEqual(observed.analysis.signal_epoch_id, initial.analysis.signal_epoch_id);
  assert.equal(observed.windows[0].start_tick, 5005);
  assert.equal(observed.windows[0].availability, "ready");
  assert.equal(observed.windows[0].provenance.identity_mapping.signal_epoch_id,
    "adapter-observed segment, not a physical boot claim");
});

test("bounded original epoch anchor history never recreates an evicted origin from a resumed packet", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R3-BOUNDED" });
  for (let epoch = 0; epoch < 33; epoch++) {
    ingress.ingestRows(originalEpochRows(0, 1, epoch * 20000, `R3-original-${epoch}`));
  }
  const returned = ingress.ingestRows(originalEpochRows(1001, 2001, 0, "R3-original-0"));
  assert.equal(returned.analysis.reason_code, "invalid_data");
  assert.ok(returned.windows.every((window) => window.availability !== "ready"));
  assert.equal(returned.analysis.reconstruction_verified, false);
});

test("lead metadata changes cannot reanchor the same source clock and original epoch", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R3-ANCHOR-SCOPE" });
  ingress.ingestRows(originalEpochRows(0, 1001).map((row) => ({ ...row, lead: "unknown", unit: "ADC_count" })));
  ingress.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  const result = ingress.ingestRows(originalEpochRows(1001, 2001).map((row) => ({ ...row, lead: "I", unit: "ADC_count" })));
  assert.equal(result.analysis.window_policy.grid_origin_tick, 0);
  assert.equal(result.analysis.reason_code, "invalid_data");
  assert.equal(result.analysis.reconstruction_verified, false);
  assert.ok(result.windows.every((window) => window.availability !== "ready"));
});

test("contradictory units remain incompatible and cannot erase the original epoch clock anchor", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R3-ANCHOR-UNIT" });
  ingress.ingestRows(originalEpochRows(0, 101).map((row) => ({ ...row, unit: "ADC_count" })));
  ingress.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  const incompatible = ingress.ingestRows(originalEpochRows(101, 20).map((row) => ({ ...row, unit: "mV" })));
  assert.equal(incompatible.analysis.reason_code, "incompatible_input");
  assert.equal(incompatible.windows.length, 0);
  ingress.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  const restored = ingress.ingestRows(originalEpochRows(101, 2001).map((row) => ({ ...row, unit: "ADC_count", lead: "I" })));
  assert.equal(restored.analysis.window_policy.grid_origin_tick, 0);
  assert.equal(restored.analysis.reconstruction_verified, false);
  assert.ok(restored.windows.every((window) => window.availability !== "ready"));
});

test("an explicit original epoch with no accredited anchor cannot become reconstructed from its first observed packet", () => {
  for (const start of [0, 1001]) {
    const ingress = createEcgIngestion({ sourceId: "FIXTURE-R5-UNANCHORED" });
    const input = originalEpochRows(start, 2001).map(({ grid_origin_tick: _anchor, ...row }) => row);
    const result = ingress.ingestRows(input);
    assert.equal(result.analysis.reconstruction_verified, false);
    assert.equal(result.analysis.reason_code, "invalid_data");
    assert.ok(result.analysis.flags.includes("reconstruction_not_verified"));
    assert.equal(result.analysis.window_policy, null);
    assert.equal(result.windows.length, 0);
  }
});

test("an authentic declared ADC anchor admits nonzero acquired indices or no acquired indices", () => {
  for (const useIndices of [true, false]) {
    const ingress = createEcgIngestion({ sourceId: "FIXTURE-R5-DECLARED" });
    const input = originalEpochRows(1001, 2001).map((row) => ({ ...row,
      sample_index: useIndices ? row.sample_index : null }));
    input[0].grid_origin_tick = 5005;
    const result = ingress.ingestRows(input);
    assert.equal(result.analysis.reconstruction_verified, true);
    assert.equal(result.windows[0].availability, "ready");
    assert.equal(result.windows[0].start_tick, 5005);
    assert.equal(result.windows[0].signal_epoch_id, "R3-original-epoch");
    assert.equal(result.windows[0].provenance.identity_mapping.grid_origin_tick, "original explicit anchor");
    assert.equal(result.windows[0].samples.source_indices === null, !useIndices);
  }
});

test("a known original anchor does not credit an omitted prefix just because later acquired indices are valid", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R5-MISSING-PREFIX" });
  const input = originalEpochRows(1001, 2001);
  input[0].grid_origin_tick = 0;
  const result = ingress.ingestRows(input);
  assert.equal(result.analysis.window_policy.grid_origin_tick, 0);
  assert.equal(result.analysis.reconstruction_verified, false);
  assert.ok(result.analysis.flags.includes("reconstruction_not_verified"));
  assert.ok(result.windows.every((window) => window.availability !== "ready"));
});

test("an identified archived capture from its retained beginning admits nonzero ADC indices as a local observed epoch", () => {
  const input = rows(2001).map((row, index) => ({ ...row,
    sample_index: 1001 + index, time_ms: 5005 + index * 5 }));
  const ingress = createEcgIngestion();
  ingress.loadReplay(parseEcgCsv(csv(input)), { sourceId: "FIXTURE-R5-ARCHIVE",
    captureId: "fixture-capture:R5/source", artifactHash: "c".repeat(64) });
  const result = ingress.deliverReplayThrough(input.length);
  assert.equal(result.windows[0].availability, "ready");
  assert.equal(result.windows[0].start_tick, 5005);
  assert.equal(result.windows[0].samples.source_indices[0], 1001);
  assert.match(result.windows[0].signal_epoch_id, /observed-segment:/);
  assert.equal(result.windows[0].identity.capture_id, "fixture-capture:R5/source");
});

test("an archived CSV beginning is not falsely equated to an explicitly named original epoch beginning without its anchor", () => {
  const input = rows(2001).map((row, index) => ({ ...row,
    sample_index: 1001 + index, time_ms: 5005 + index * 5 }));
  const text = "signal_epoch_id,clock_id," + csv(input).replaceAll("\n", "\nR5-original-epoch,R5-clock,");
  const ingress = createEcgIngestion();
  ingress.loadReplay(parseEcgCsv(text), { sourceId: "FIXTURE-R5-ORIGINAL-ARCHIVE", artifactHash: "d".repeat(64) });
  const result = ingress.deliverReplayThrough(input.length);
  assert.equal(result.analysis.reconstruction_verified, false);
  assert.ok(result.analysis.flags.includes("reconstruction_not_verified"));
  assert.equal(result.windows.length, 0);
});

test("an explicitly anchored original epoch remains valid when reconstructed from its identified CSV beginning", () => {
  const input = rows(2001).map((row, index) => ({ ...row,
    sample_index: 1001 + index, time_ms: 5005 + index * 5 }));
  const csvLines = csv(input).split("\n");
  const text = "signal_epoch_id,clock_id,grid_origin_tick," + csvLines[0] + "\n" +
    csvLines.slice(1).map((line, index) => `R5-original-epoch,R5-clock,${index === 0 ? 5005 : ""},${line}`).join("\n");
  const ingress = createEcgIngestion();
  ingress.loadReplay(parseEcgCsv(text), { sourceId: "FIXTURE-R5-ANCHORED-ARCHIVE", artifactHash: "e".repeat(64) });
  const result = ingress.deliverReplayThrough(input.length);
  assert.equal(result.analysis.reconstruction_verified, true);
  assert.equal(result.windows[0].signal_epoch_id, "R5-original-epoch");
  assert.equal(result.windows[0].start_tick, 5005);
  assert.equal(result.windows[0].availability, "ready");
});

test("a new live observed epoch can start at a nonzero index without claiming an original epoch or a physical boot", () => {
  const input = rows(2001).map((row, index) => ({ ...row,
    sample_index: 1001 + index, time_ms: 5005 + index * 5 }));
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R5-OBSERVED" });
  const result = ingress.ingestMessage(batch(input));
  assert.equal(result.windows[0].availability, "ready");
  assert.equal(result.windows[0].start_tick, 5005);
  assert.match(result.windows[0].signal_epoch_id, /observed-segment:/);
  assert.equal(result.windows[0].provenance.identity_mapping.signal_epoch_id,
    "adapter-observed segment, not a physical boot claim");
});

test("an unverified original epoch requires a new execution with authentic anchor evidence before reconstruction", () => {
  const ingress = createEcgIngestion({ sourceId: "FIXTURE-R5-ACCREDITED-RESET" });
  const input = originalEpochRows(1001, 2001);
  const unavailable = ingress.ingestRows(input);
  assert.equal(unavailable.analysis.reconstruction_verified, false);
  assert.equal(unavailable.windows.length, 0);
  ingress.beginExecution({ reason: "reset", reconstruction: "from_origin" });
  input[0].grid_origin_tick = 5005;
  const reconstructed = ingress.ingestRows(input);
  assert.equal(reconstructed.analysis.reconstruction_verified, true);
  assert.equal(reconstructed.windows[0].signal_epoch_id, "R3-original-epoch");
  assert.equal(reconstructed.windows[0].start_tick, 5005);
  assert.equal(reconstructed.windows[0].availability, "ready");
});
