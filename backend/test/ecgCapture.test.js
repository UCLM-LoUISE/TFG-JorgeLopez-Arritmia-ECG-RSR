const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { test } = require("node:test");

const { CaptureStore } = require("../src/captures/captureStore");
const { normalizeEcgMessage } = require("../src/utils/normalizeEcgMessage");

const topic = "ecg/test/samples";

function createCapture(t) {
  const outputRoot = fs.mkdtempSync(path.join(os.tmpdir(), "ecg-capture-test-"));
  t.after(() => fs.rmSync(outputRoot, { recursive: true, force: true }));
  const store = new CaptureStore({ outputRoot, repoRoot: outputRoot });
  store.startCapture({ subjectId: "test", sessionId: "session_001", topic });
  return { store, outputRoot };
}

function readReceipts(outputRoot, metadata) {
  return fs.readFileSync(path.join(outputRoot, metadata.files.diagnostic_receipts_jsonl), "utf8")
    .split("\n").filter(Boolean).map((line) => JSON.parse(line));
}

test("historical sample keeps ADC, zero timestamp and the existing CSV format", (t) => {
  const { store, outputRoot } = createCapture(t);
  const raw = JSON.stringify({
    device_id: "test-device", source: "A0", lead: "unknown",
    sample_index: 0, time_ms: 0, value: 0,
    acquisition_sampling_rate_hz: 200, publish_interval_ms: 100
  });
  const normalized = normalizeEcgMessage(Buffer.from(raw), topic);
  assert.equal(normalized.type, "ecg_sample");
  assert.equal(normalized.value, 0);
  store.recordMessage(normalized, raw);
  const metadata = store.stopCapture();
  assert.equal(store.readSessionCsv("test", "session_001"),
    "device_id,session_id,subject_id,protocol,source,lead,sample_index,time_ms,time_s,acquisition_sampling_rate_hz,publish_interval_ms,value,topic\n" +
    "test-device,session_001,test,web_capture,A0,unknown,0,0,0,200,100,0,ecg/test/samples\n");
  assert.equal(fs.readFileSync(path.join(outputRoot, metadata.files.raw_txt), "utf8"), `${raw}\n`);
  assert.equal(metadata.capture.valid_messages, 1);
  assert.equal(metadata.files.diagnostic_receipts_jsonl, "raw/test/session_001/receipts.jsonl");
  assert.deepEqual(readReceipts(outputRoot, metadata), [{
    raw_line_1based: 1, received_at: normalized.received_at, topic,
    publish_attempt_id: null, attempt_epoch: null,
    device_id: "test-device", device_session_id: null
  }]);
});

test("batch retains order with one RAW, one receipt and one CSV append", (t) => {
  const { store, outputRoot } = createCapture(t);
  const append = fs.appendFileSync;
  const writes = [];
  t.mock.method(fs, "appendFileSync", (...args) => {
    writes.push(args);
    return append(...args);
  });
  const message = {
    type: "ecg_batch", device_id: "test-device", protocol: "mqtt_tls",
    source: "A0", lead: "unknown", acquisition_sampling_rate_hz: 200,
    publish_interval_ms: 100, dropped_samples: 17,
    queue_capacity: 512, queue_depth: 300, queue_high_watermark: 438,
    free_heap_bytes: 12000, oldest_sample_age_ms: 1500,
    samples: [
      { sample_index: 40, time_ms: 1000, value: 512 },
      { sample_index: 41, time_ms: 1005, value: 1023, protocol: 'custom,"quoted"' },
      { sample_index: 42, time_ms: 1010, value: 0 }
    ]
  };
  const before = JSON.stringify(message);
  const normalized = normalizeEcgMessage(Buffer.from(before), topic);
  for (const field of ["queue_capacity", "queue_depth", "queue_high_watermark",
    "free_heap_bytes", "oldest_sample_age_ms"]) assert.equal(normalized[field], message[field]);
  store.recordMessage(normalized, before);
  assert.equal(writes.length, 3);
  assert.ok(writes[0][0].endsWith("captura_mqtt_original.txt"));
  assert.ok(writes[1][0].endsWith("receipts.jsonl"));
  assert.ok(writes[2][0].endsWith("samples.csv"));
  assert.equal(writes[2][1],
    "test-device,session_001,test,mqtt_tls,A0,unknown,40,1000,1,200,100,512,ecg/test/samples\n" +
    'test-device,session_001,test,"custom,""quoted""",A0,unknown,41,1005,1.005,200,100,1023,ecg/test/samples\n' +
    "test-device,session_001,test,mqtt_tls,A0,unknown,42,1010,1.01,200,100,0,ecg/test/samples\n");
  const metadata = store.stopCapture();
  assert.equal(metadata.capture.total_lines_received, 1);
  assert.equal(metadata.capture.valid_messages, 3);
  assert.equal(metadata.sample_range.first_sample_index, 40);
  assert.equal(metadata.sample_range.last_sample_index, 42);
  assert.equal(metadata.device.acquisition_sampling_rate_hz, 200);
  assert.equal(fs.readFileSync(path.join(outputRoot, metadata.files.raw_txt), "utf8"), `${before}\n`);
  assert.equal(store.readSessionCsv("test", "session_001").trim().split("\n").length, 4);
  assert.equal(JSON.stringify(message), before);
  const [receipt] = readReceipts(outputRoot, metadata);
  assert.equal(receipt.raw_line_1based, 1);
  assert.equal(receipt.received_at, normalized.received_at);
  assert.equal(receipt.publish_attempt_id, null);
  assert.equal(receipt.attempt_epoch, null);
});

test("normalization derives batch type and trusted transport fields without changing samples", () => {
  const samples = [{ sample_index: 8, time_ms: 55, value: 0 }];
  const normalized = normalizeEcgMessage(Buffer.from(JSON.stringify({
    type: "ecg_sample", mode: "replay", topic: "untrusted", received_at: "old",
    dropped_samples: 5, samples
  })), topic);
  assert.equal(normalized.type, "ecg_batch");
  assert.equal(normalized.mode, "live");
  assert.equal(normalized.topic, topic);
  assert.ok(Number.isFinite(Date.parse(normalized.received_at)));
  assert.deepEqual(normalized.samples, samples);
  assert.equal(normalized.dropped_samples, 5);
});

test("malformed and non-object JSON is preserved as RAW without crashing or CSV rows", (t) => {
  const { store, outputRoot } = createCapture(t);
  const payloads = ["{broken", "null", "[]", "42", '"text"'];
  for (const raw of payloads) {
    const normalized = normalizeEcgMessage(Buffer.from(raw), topic);
    assert.equal(normalized.type, "ecg_parse_error");
    assert.equal(normalized.raw_payload, raw);
    store.recordMessage(normalized, raw);
  }
  const metadata = store.stopCapture();
  assert.equal(metadata.capture.valid_messages, 0);
  assert.equal(metadata.capture.invalid_lines, payloads.length);
  assert.equal(store.readSessionCsv("test", "session_001").trim().split("\n").length, 1);
  assert.equal(fs.readFileSync(path.join(outputRoot, metadata.files.raw_txt), "utf8"), `${payloads.join("\n")}\n`);
  const receipts = readReceipts(outputRoot, metadata);
  assert.equal(receipts.length, payloads.length);
  assert.deepEqual(receipts.map((receipt) => receipt.raw_line_1based), [1, 2, 3, 4, 5]);
  for (const receipt of receipts) {
    assert.ok(Number.isFinite(Date.parse(receipt.received_at)));
    assert.equal(receipt.topic, topic);
    assert.equal(receipt.publish_attempt_id, null);
    assert.equal(receipt.device_id, null);
    assert.equal(receipt.device_session_id, null);
    assert.equal(Object.hasOwn(receipt, "raw_payload"), false);
  }
});

test("empty or invalid samples keep the historical skipped-row behavior", (t) => {
  const { store, outputRoot } = createCapture(t);
  const message = { type: "ecg_batch", samples: [
    { sample_index: 1, time_ms: 5, value: null },
    { sample_index: 2, time_ms: 10, value: "" },
    { sample_index: 3, time_ms: 15, value: 500 }
  ] };
  store.recordMessage(message, JSON.stringify(message));
  const metadata = store.stopCapture();
  assert.equal(metadata.capture.valid_messages, 1);
  assert.equal(metadata.capture.invalid_lines, 2);
  assert.equal(metadata.sample_range.first_sample_index, 3);
  assert.equal(metadata.sample_range.last_sample_index, 3);
  assert.deepEqual(readReceipts(outputRoot, metadata), [{
    raw_line_1based: 1, received_at: null, topic: null,
    publish_attempt_id: null, attempt_epoch: null,
    device_id: null, device_session_id: null
  }]);
});

test("receipt records the current attempt and trusted reception without copying signal or other payload fields", (t) => {
  const { store, outputRoot } = createCapture(t);
  const active = store.getActiveCapture();
  assert.equal(active.diagnostic_receipts_jsonl, "raw/test/session_001/receipts.jsonl");
  const message = {
    device_id: "test-device", session_id: "device-boot-literal", topic: "untrusted",
    received_at: "2000-01-01T00:00:00.000Z", password: "fixture-not-a-secret",
    acquisition_diagnostics: {
      schema: "acq108/1", publish_attempt_id: 0, attempt_epoch: 2,
      previous: [1, 0xffffffff, ...Array(29).fill(0)]
    },
    samples: [{ sample_index: 7, time_ms: 35, value: 501 }]
  };
  const raw = JSON.stringify(message);
  const normalized = normalizeEcgMessage(Buffer.from(raw), topic);
  store.recordMessage(normalized, raw);
  const metadata = store.stopCapture();
  const [receipt] = readReceipts(outputRoot, metadata);
  assert.deepEqual(receipt, {
    raw_line_1based: 1, received_at: normalized.received_at, topic,
    publish_attempt_id: 0, attempt_epoch: 2,
    device_id: "test-device", device_session_id: "device-boot-literal"
  });
  assert.notEqual(receipt.received_at, message.received_at);
  assert.equal(fs.readFileSync(path.join(outputRoot, metadata.files.raw_txt), "utf8"), `${raw}\n`);
  assert.equal(store.readSessionCsv("test", "session_001"),
    "device_id,session_id,subject_id,protocol,source,lead,sample_index,time_ms,time_s,acquisition_sampling_rate_hz,publish_interval_ms,value,topic\n" +
    "test-device,session_001,test,web_capture,A0,unknown,7,35,0.035,,,501,ecg/test/samples\n");
  assert.equal(metadata.capture.valid_messages, 1);
  assert.equal(JSON.stringify(message), raw);
});

test("missing or invalid receipt metadata stays null and unrecognized schemas cannot supply attempt IDs", (t) => {
  const { store, outputRoot } = createCapture(t);
  const variants = [
    { acquisition_diagnostics: { schema: "other", publish_attempt_id: 1, attempt_epoch: 1 } },
    { received_at: "not-a-time", acquisition_diagnostics: { schema: "acq108/1", publish_attempt_id: -1, attempt_epoch: 1.5 } },
    { received_at: "", acquisition_diagnostics: { schema: "acq108/1", publish_attempt_id: "1", attempt_epoch: 0x100000000 } }
  ];
  const payloads = variants.map((variant, index) => ({
    type: "ecg_sample", sample_index: index, time_ms: index * 5, value: 500,
    ...variant
  }));
  for (const message of payloads) store.recordMessage(message, JSON.stringify(message));
  const metadata = store.stopCapture();
  const receipts = readReceipts(outputRoot, metadata);
  assert.deepEqual(receipts.map((receipt) => receipt.raw_line_1based), [1, 2, 3]);
  for (const receipt of receipts) {
    assert.equal(receipt.received_at, null);
    assert.equal(receipt.publish_attempt_id, null);
    assert.equal(receipt.attempt_epoch, null);
  }
  assert.equal(metadata.capture.valid_messages, payloads.length);
});
