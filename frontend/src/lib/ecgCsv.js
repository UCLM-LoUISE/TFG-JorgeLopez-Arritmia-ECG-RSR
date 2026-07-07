import { toFiniteNumber } from "./ecgStream.js";

const DEFAULT_REPLAY_INTERVAL_MS = 100;
const DEFAULT_TOPIC = "replay/csv";

function detectDelimiter(headerLine) {
  const commaCount = (headerLine.match(/,/g) || []).length;
  const semicolonCount = (headerLine.match(/;/g) || []).length;

  return semicolonCount > commaCount ? ";" : ",";
}

function parseCsvLine(line, delimiter) {
  const cells = [];
  let current = "";
  let insideQuotes = false;

  for (let index = 0; index < line.length; index += 1) {
    const character = line[index];
    const nextCharacter = line[index + 1];

    if (character === '"' && insideQuotes && nextCharacter === '"') {
      current += '"';
      index += 1;
      continue;
    }

    if (character === '"') {
      insideQuotes = !insideQuotes;
      continue;
    }

    if (character === delimiter && !insideQuotes) {
      cells.push(current.trim());
      current = "";
      continue;
    }

    current += character;
  }

  cells.push(current.trim());

  return cells;
}

function normalizeHeader(value) {
  return value.replace(/^\uFEFF/, "").trim();
}

function toOptionalNumber(value) {
  if (value === undefined || value === null || String(value).trim() === "") {
    return null;
  }

  return toFiniteNumber(value);
}

function resolveTimeMs(row, generatedIndex, previousTimeMs) {
  const explicitTimeMs = toOptionalNumber(row.time_ms);

  if (explicitTimeMs !== null) {
    return explicitTimeMs;
  }

  const explicitTimeS = toOptionalNumber(row.time_s);

  if (explicitTimeS !== null) {
    return explicitTimeS * 1000;
  }

  const publishIntervalMs =
    toOptionalNumber(row.publish_interval_ms) ?? DEFAULT_REPLAY_INTERVAL_MS;

  if (Number.isFinite(previousTimeMs)) {
    return previousTimeMs + publishIntervalMs;
  }

  return generatedIndex * publishIntervalMs;
}

export function parseEcgCsv(text) {
  const lines = text
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);

  if (lines.length === 0) {
    throw new Error("El CSV está vacío.");
  }

  const delimiter = detectDelimiter(lines[0]);
  const headers = parseCsvLine(lines[0], delimiter).map(normalizeHeader);

  if (!headers.includes("value")) {
    throw new Error("El CSV debe incluir al menos la columna obligatoria value.");
  }

  const samples = [];
  let ignoredRows = 0;
  let previousTimeMs = null;

  for (let rowIndex = 1; rowIndex < lines.length; rowIndex += 1) {
    const values = parseCsvLine(lines[rowIndex], delimiter);
    const row = {};

    headers.forEach((header, index) => {
      row[header] = values[index] ?? "";
    });

    const value = toOptionalNumber(row.value);

    if (value === null) {
      ignoredRows += 1;
      continue;
    }

    const generatedIndex = samples.length;
    const sampleIndex = toOptionalNumber(row.sample_index) ?? generatedIndex;
    const timeMs = resolveTimeMs(row, generatedIndex, previousTimeMs);
    const acquisitionSamplingRateHz =
      toOptionalNumber(row.acquisition_sampling_rate_hz) ?? null;
    const publishIntervalMs =
      toOptionalNumber(row.publish_interval_ms) ??
      (Number.isFinite(previousTimeMs) ? timeMs - previousTimeMs : null);

    previousTimeMs = timeMs;

    samples.push({
      type: "ecg_sample",
      mode: "replay",
      protocol: row.protocol || "replay_csv",
      device_id: row.device_id || undefined,
      session_id: row.session_id || undefined,
      subject_id: row.subject_id || undefined,
      source: row.source || "A0",
      lead: row.lead || "unknown",
      sample_index: sampleIndex,
      time_ms: timeMs,
      time_s: Number.isFinite(timeMs) ? timeMs / 1000 : null,
      acquisition_sampling_rate_hz: acquisitionSamplingRateHz,
      publish_interval_ms: publishIntervalMs,
      value,
      topic: row.topic || DEFAULT_TOPIC
    });
  }

  if (samples.length === 0) {
    throw new Error("No se ha encontrado ninguna fila con value numerico.");
  }

  return {
    samples,
    ignoredRows,
    delimiter,
    headers
  };
}
