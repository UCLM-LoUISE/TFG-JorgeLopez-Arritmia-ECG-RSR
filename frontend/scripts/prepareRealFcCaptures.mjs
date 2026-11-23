import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import captureBackend from '../../backend/src/captures/captureStore.js';
import { parseEcgCsv } from '../../frontend/src/lib/ecgCsv.js';
import { expectedSampleIntervalMs, isSampleDiscontinuity } from '../../frontend/src/lib/ecgStream.js';

// Inputs and results stay outside version control. Only the four RAW files
// are mandatory. With the original archive, also verify its receipts and CSV.
const root = fileURLToPath(new URL('../../', import.meta.url));
const directory = path.resolve(process.argv[3] || path.join(root, 'private/avisos-fc-reales'));
const rawRoot = path.resolve(process.argv[2] || path.join(root, 'ml/data/real'));
const hash = bytes => createHash('sha256').update(bytes).digest('hex');
function optionalBytes(file) {
  try { return fs.readFileSync(file); } catch (error) {
    if (error.code === 'ENOENT') return null;
    throw error;
  }
}
const variants = [
  ['session_020', 'original', 6215, 32792], ['session_021', '(1)', 27534, 152735],
  ['session_019', '(2)', 5266, 27765], ['session_022', '(3)', 17141, 90486]
];
const deviceFields = ['type', 'device_id', 'session_id', 'subject_id', 'protocol', 'source', 'lead',
  'acquisition_sampling_rate_hz', 'publish_interval_ms', 'queue_capacity'];
const stats = values => ({first: values[0], last: values.at(-1), min: Math.min(...values), max: Math.max(...values)});
const diagFields = ['dropped_samples', 'max_sample_gap_ms', 'max_publish_duration_ms',
  'last_publish_duration_ms', 'queue_depth', 'queue_high_watermark', 'free_heap_bytes', 'oldest_sample_age_ms'];

function publish(file, bytes) {
  const tmp = file + '.tmp-' + process.pid;
  fs.writeFileSync(tmp, bytes, {mode: 0o600});
  fs.renameSync(tmp, file);
}

function audit(work, [archive, alias, expectedCount, expectedDuration]) {
  const subject = 'subject_001';
  const rawFile = path.join(rawRoot, 'raw', subject, archive, 'captura_mqtt_original.txt');
  const receiptsFile = path.join(path.dirname(rawFile), 'receipts.jsonl');
  const csvFile = path.join(rawRoot, 'processed', subject, archive, 'samples.csv');
  const metaFile = path.join(rawRoot, 'metadata', subject, archive + '.json');
  const raw = fs.readFileSync(rawFile);
  const receiptsBytes = optionalBytes(receiptsFile);
  const receipts = receiptsBytes?.toString().trimEnd().split('\n').map(line => JSON.parse(line));
  const metaBytes = optionalBytes(metaFile);
  const metadata = metaBytes ? JSON.parse(metaBytes) : null;
  const originalCsv = optionalBytes(csvFile);
  const lines = raw.toString().trimEnd().split('\n');
  const messages = lines.map(line => JSON.parse(line));
  const store = new captureBackend.CaptureStore({ outputRoot: work, repoRoot: root });
  // Without a sidecar, the topic may be absent from the RAW MQTT payload.
  const archivedTopic = originalCsv ? parseEcgCsv(originalCsv.toString()).analyticalRows[0]?.topic : null;
  const topic = metadata?.topic ?? receipts?.[0]?.topic ?? messages[0].topic ?? archivedTopic ?? '';
  store.startCapture({subjectId: subject, sessionId: archive, topic});
  if (receipts) assert.equal(lines.length, receipts.length);
  if (metadata) {
    assert.equal(metadata.capture.total_lines_received, lines.length);
    assert.equal(metadata.capture.invalid_lines, 0);
  }
  for (const [index, batch] of messages.entries()) {
    assert.equal(batch.type, 'ecg_batch');
    if (receipts) {
      assert.equal(receipts[index].raw_line_1based, index + 1);
      assert.equal(receipts[index].device_id, batch.device_id);
      assert.equal(receipts[index].device_session_id, batch.session_id);
      assert.equal(receipts[index].topic, topic);
    }
    store.recordMessage(batch, lines[index]);
  }
  store.stopCapture();
  const regenerated = fs.readFileSync(path.join(work, 'processed', subject, archive, 'samples.csv'));
  if (originalCsv) assert.ok(regenerated.equals(originalCsv), 'Reexportación byte a byte del backend');
  const samples = messages.flatMap(batch => batch.samples.map(sample => ({...sample, deviceSession: batch.session_id})));
  const exportedLines = regenerated.toString().trimEnd().split('\n');
  assert.equal(exportedLines.length, samples.length + 1);
  // Production export stores the archival session in session_id. Replay uses
  // device_session_id for the original per-device session on its analytical path.
  const derived = Buffer.from(exportedLines.map((line, index) => {
    if (index === 0) return line + ',device_session_id';
    const id = samples[index - 1].deviceSession;
    assert.match(id, /^[a-zA-Z0-9_-]+$/);
    return line + ',' + id;
  }).join('\n') + '\n');
  const parsed = parseEcgCsv(derived.toString());
  assert.equal(parsed.samples.length, expectedCount);
  assert.equal(parsed.durationMs, expectedDuration);
  assert.equal(parsed.totalRows, samples.length);
  assert.equal(parsed.ignoredRows, 0);
  assert.deepEqual(parsed.warnings, []);
  const histogram = {};
  const breaks = [];
  let contiguousMs = 0;
  const expectedMs = expectedSampleIntervalMs(parsed.samples);
  for (const [index, sample] of parsed.samples.entries()) {
    for (const key of ['sample_index', 'time_ms', 'value']) {
      assert.equal(sample[key], samples[index][key]);
      assert.equal(parsed.analyticalRows[index][key], samples[index][key]);
    }
    assert.equal(parsed.analyticalRows[index].device_session_id, samples[index].deviceSession);
    assert.equal(sample.time_source, 'recorded');
    assert.equal(parsed.timelineMs[index], samples[index].time_ms - samples[0].time_ms);
    if (!index) continue;
    const previous = parsed.samples[index - 1];
    const ms = sample.time_ms - previous.time_ms;
    const step = sample.sample_index - previous.sample_index;
    assert.ok(ms > 0 && step > 0);
    histogram[ms] = (histogram[ms] ?? 0) + 1;
    if (isSampleDiscontinuity(previous, sample, expectedMs)) {
      breaks.push({from_index: previous.sample_index, to_index: sample.sample_index, missing_indices: step - 1,
        from_time_ms: previous.time_ms, to_time_ms: sample.time_ms,
        from_elapsed_ms: previous.time_ms - samples[0].time_ms, to_elapsed_ms: parsed.timelineMs[index], separation_ms: ms});
    } else {
      assert.equal(step, 1);
      contiguousMs += ms;
    }
  }
  const filename = archive + '.csv';
  publish(path.join(directory, filename), derived);
  return { archive, alias, filename,
    raw: path.relative(root, rawFile), sha256_raw: hash(raw),
    production_csv: originalCsv ? path.relative(root, csvFile) : null,
    sha256_production_csv: originalCsv ? hash(originalCsv) : null, production_reexport_sha256: hash(regenerated),
    sha256_csv: hash(derived), sha256_receipts: receiptsBytes ? hash(receiptsBytes) : null,
    sha256_archive_metadata: metaBytes ? hash(metaBytes) : null,
    mqtt_batches: messages.length, samples: samples.length, samples_per_batch: stats(messages.map(b => b.samples.length)),
    device_metadata: Object.fromEntries(deviceFields.map(field => [field, [...new Set(messages.map(b => b[field]))]])),
    device_reports: Object.fromEntries(diagFields.map(field => [field, stats(messages.map(b => b[field]))])),
    adc: stats(samples.map(s => s.value)), sample_index: stats(samples.map(s => s.sample_index)),
    time_ms: stats(samples.map(s => s.time_ms)), duration_ms: parsed.durationMs, elapsed_between_consecutive_samples_ms: histogram,
    net_dropped_samples_counter_change: messages.at(-1).dropped_samples - messages[0].dropped_samples,
    missing_indices_in_fragment: breaks.reduce((n, b) => n + b.missing_indices, 0),
    segments_using_production_continuity_rule: breaks.length + 1, discontinuities: breaks,
    within_segment_duration_ms: contiguousMs, all_checked_samples_preserved: true,
    expected_interval_for_continuity_rule_ms: expectedMs, replay_import_warnings: parsed.warnings,
    archive_capture_metadata: metadata?.capture ?? null};
}

fs.mkdirSync(directory, {recursive: true, mode: 0o700});
const work = fs.mkdtempSync(path.join(os.tmpdir(), 'fc-reexport-'));
try {
  const captures = variants.map(entry => audit(work, entry));
  publish(path.join(directory, 'manifiesto-capturas.json'), JSON.stringify({
    method: 'Re-export each RAW through CaptureStore, compare any accompanying production CSV byte-for-byte, and verify any available receipts and metadata. Derived CSV adds original device_session_id per row; session_id is the archive ID. Verified original index, time and ADC in visual and analytical production CSV import. No resampling, joining, or filtering.',
    sources: ['backend/src/captures/captureStore.js', 'frontend/src/lib/ecgCsv.js', 'frontend/src/lib/ecgStream.js'].map(file =>
      ({ file, sha256: hash(fs.readFileSync(path.join(root, file))) })),
    clock: 'Measured first-to-last device timestamps. within_segment_duration_ms excludes the intervals between samples classified as discontinuous; valid FC coverage must be computed separately.',
    captures
  }, null, 2) + '\n');
  for (const c of captures) console.log(c.archive, c.samples, c.duration_ms, c.within_segment_duration_ms, c.missing_indices_in_fragment, c.sha256_csv);
} finally {
  fs.rmSync(work, {recursive: true, force: true});
}
