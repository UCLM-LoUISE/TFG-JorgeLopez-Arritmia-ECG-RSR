import { toFiniteNumber } from "./ecgStream.js";

const DEFAULT_REPLAY_INTERVAL_MS = 100;
const DEFAULT_TOPIC = "replay/csv";

const RECOGNIZED_FIELDS = [
  "device_id",
  "session_id",
  "subject_id",
  "protocol",
  "source",
  "lead",
  "sample_index",
  "time_ms",
  "time_s",
  "acquisition_sampling_rate_hz",
  "publish_interval_ms",
  "value",
  "topic"
];

function detectDelimiter(headerLine) {
  let commaCount = 0;
  let semicolonCount = 0;
  let insideQuotes = false;

  for (let index = 0; index < headerLine.length; index += 1) {
    const character = headerLine[index];
    const nextCharacter = headerLine[index + 1];

    if (character === '"' && insideQuotes && nextCharacter === '"') {
      index += 1;
      continue;
    }

    if (character === '"') {
      insideQuotes = !insideQuotes;
    } else if (!insideQuotes && character === ",") {
      commaCount += 1;
    } else if (!insideQuotes && character === ";") {
      semicolonCount += 1;
    }
  }

  return semicolonCount > commaCount ? ";" : ",";
}

function getFirstNonEmptyLine(text) {
  return text
    .split(/\r?\n/)
    .find((line) => line.trim() !== "") || "";
}

function parseCsvRecords(text, delimiter) {
  const records = [];
  let cells = [];
  let current = "";
  let insideQuotes = false;

  function finishCell() {
    cells.push(current.trim());
    current = "";
  }

  function finishRecord() {
    finishCell();

    if (cells.length > 1 || cells.some((cell) => cell !== "")) {
      records.push(cells);
    }

    cells = [];
  }

  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    const nextCharacter = text[index + 1];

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
      finishCell();
      continue;
    }

    if ((character === "\n" || character === "\r") && !insideQuotes) {
      if (character === "\r" && nextCharacter === "\n") {
        index += 1;
      }

      finishRecord();
      continue;
    }

    current += character;
  }

  if (current !== "" || cells.length > 0) {
    finishRecord();
  }

  return {
    records,
    unclosedQuote: insideQuotes
  };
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

function getFallbackIntervalMs(row) {
  const publishIntervalMs = toOptionalNumber(row.publish_interval_ms);

  if (publishIntervalMs !== null && publishIntervalMs > 0) {
    return publishIntervalMs;
  }

  const samplingRateHz = toOptionalNumber(row.acquisition_sampling_rate_hz);

  if (samplingRateHz !== null && samplingRateHz > 0) {
    return 1000 / samplingRateHz;
  }

  return DEFAULT_REPLAY_INTERVAL_MS;
}

function resolveSourceTime(row, previousSourceTimeMs) {
  const explicitTimeMs = toOptionalNumber(row.time_ms);

  if (explicitTimeMs !== null) {
    return {
      generated: false,
      timeMs: explicitTimeMs
    };
  }

  const explicitTimeS = toOptionalNumber(row.time_s);

  if (explicitTimeS !== null) {
    return {
      generated: false,
      timeMs: explicitTimeS * 1000
    };
  }

  return {
    generated: true,
    timeMs: Number.isFinite(previousSourceTimeMs)
      ? previousSourceTimeMs + getFallbackIntervalMs(row)
      : 0
  };
}

function median(values) {
  if (values.length === 0) {
    return null;
  }

  const sorted = [...values].sort((left, right) => left - right);
  const middle = Math.floor(sorted.length / 2);

  if (sorted.length % 2 === 1) {
    return sorted[middle];
  }

  return (sorted[middle - 1] + sorted[middle]) / 2;
}

function buildWarnings({
  duplicateHeaders,
  generatedTimeCount,
  ignoredRows,
  malformedColumnCount,
  normalizedGapCount,
  outOfRangeCount,
  unclosedQuote
}) {
  const warnings = [];

  if (ignoredRows > 0) {
    warnings.push(`${ignoredRows} filas se ignoraron porque value no era numérico.`);
  }

  if (generatedTimeCount > 0) {
    warnings.push(
      `${generatedTimeCount} muestras no incluían tiempo válido; se generó una línea temporal.`
    );
  }

  if (normalizedGapCount > 0) {
    warnings.push(
      `${normalizedGapCount} saltos temporales no positivos se sustituyeron por un intervalo seguro.`
    );
  }

  if (malformedColumnCount > 0) {
    warnings.push(
      `${malformedColumnCount} filas tenían un número de columnas distinto al de la cabecera.`
    );
  }

  if (outOfRangeCount > 0) {
    warnings.push(
      `${outOfRangeCount} valores quedan fuera del rango ADC esperado 0-1023 y se conservaron sin alterar.`
    );
  }

  if (duplicateHeaders.length > 0) {
    warnings.push(`Cabeceras duplicadas: ${duplicateHeaders.join(", ")}.`);
  }

  if (unclosedQuote) {
    warnings.push("El CSV contiene una comilla abierta sin cierre; revisa el archivo original.");
  }

  return warnings;
}

export function parseEcgCsv(text) {
  if (typeof text !== "string" || text.trim() === "") {
    throw new Error("El CSV está vacío.");
  }

  const delimiter = detectDelimiter(getFirstNonEmptyLine(text));
  const { records, unclosedQuote } = parseCsvRecords(text, delimiter);

  if (records.length === 0) {
    throw new Error("El CSV está vacío.");
  }

  const headers = records[0].map(normalizeHeader);

  if (!headers.includes("value")) {
    throw new Error("El CSV debe incluir al menos la columna obligatoria value.");
  }

  const recognizedFields = headers.filter((header) =>
    RECOGNIZED_FIELDS.includes(header)
  );
  const duplicateHeaders = [
    ...new Set(
      headers.filter((header, index) => header && headers.indexOf(header) !== index)
    )
  ];
  const samples = [];
  // Independent original-row channel for #141. Presentation may repair its
  // own timeline or omit a row, but the analytical consumer must see neither
  // repaired timestamps nor a silently filtered sequence.
  const analyticalRows = [];
  const analyticalEndOffsets = [];
  const timelineMs = [];
  let generatedTimeCount = 0;
  let ignoredRows = 0;
  let malformedColumnCount = 0;
  let normalizedGapCount = 0;
  let outOfRangeCount = 0;
  let sourceTimeCursorMs = null;
  let previousValidSourceTimeMs = null;
  let previousNormalizedTimeMs = null;
  let timelineOriginMs = null;

  for (let rowIndex = 1; rowIndex < records.length; rowIndex += 1) {
    const values = records[rowIndex];
    const row = {};

    if (values.length !== headers.length) {
      malformedColumnCount += 1;
    }

    headers.forEach((header, index) => {
      row[header] = values[index] ?? "";
    });

    analyticalRows.push({
      ...row,
      original_row_1based: rowIndex + 1,
      original_column_count_valid: values.length === headers.length,
      value: toOptionalNumber(row.value),
      sample_index: toOptionalNumber(row.sample_index),
      time_ms: toOptionalNumber(row.time_ms) ??
        (toOptionalNumber(row.time_s) === null ? null : toOptionalNumber(row.time_s) * 1000)
    });

    const sourceTime = resolveSourceTime(row, sourceTimeCursorMs);
    sourceTimeCursorMs = sourceTime.timeMs;
    const value = toOptionalNumber(row.value);

    if (value === null) {
      ignoredRows += 1;
      continue;
    }

    if (value < 0 || value > 1023) {
      outOfRangeCount += 1;
    }

    const generatedIndex = samples.length;
    const sampleIndex = toOptionalNumber(row.sample_index) ?? generatedIndex;
    const acquisitionSamplingRateHz =
      toOptionalNumber(row.acquisition_sampling_rate_hz) ?? null;
    const fallbackIntervalMs = getFallbackIntervalMs(row);
    let normalizedTimeMs = sourceTime.timeMs;
    let timeSource = sourceTime.generated ? "generated" : "recorded";

    if (sourceTime.generated) {
      generatedTimeCount += 1;
    }

    if (Number.isFinite(previousNormalizedTimeMs)) {
      const sourceGapMs = sourceTime.timeMs - previousValidSourceTimeMs;

      if (!Number.isFinite(sourceGapMs) || sourceGapMs <= 0) {
        normalizedTimeMs = previousNormalizedTimeMs + fallbackIntervalMs;
        timeSource = "adjusted";
        normalizedGapCount += 1;
      } else {
        normalizedTimeMs = previousNormalizedTimeMs + sourceGapMs;
      }
    }

    if (!Number.isFinite(timelineOriginMs)) {
      timelineOriginMs = normalizedTimeMs;
    }

    const elapsedTimeMs = normalizedTimeMs - timelineOriginMs;
    const publishIntervalMs =
      toOptionalNumber(row.publish_interval_ms) ??
      (Number.isFinite(previousNormalizedTimeMs)
        ? normalizedTimeMs - previousNormalizedTimeMs
        : null);

    previousValidSourceTimeMs = sourceTime.timeMs;
    previousNormalizedTimeMs = normalizedTimeMs;
    timelineMs.push(elapsedTimeMs);
    analyticalEndOffsets.push(analyticalRows.length);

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
      time_ms: normalizedTimeMs,
      source_time_ms: sourceTime.generated ? null : sourceTime.timeMs,
      time_source: timeSource,
      time_s: Number.isFinite(normalizedTimeMs) ? normalizedTimeMs / 1000 : null,
      acquisition_sampling_rate_hz: acquisitionSamplingRateHz,
      publish_interval_ms: publishIntervalMs,
      value,
      topic: row.topic || DEFAULT_TOPIC
    });
  }

  if (samples.length === 0) {
    throw new Error("No se ha encontrado ninguna fila con value numérico.");
  }

  const positiveGaps = timelineMs
    .slice(1)
    .map((timeMs, index) => timeMs - timelineMs[index])
    .filter((gapMs) => Number.isFinite(gapMs) && gapMs > 0);
  const medianGapMs = median(positiveGaps);
  const durationMs = timelineMs[timelineMs.length - 1] || 0;
  const detectedSamplingRateHz = Number.isFinite(medianGapMs) && medianGapMs > 0
    ? Number((1000 / medianGapMs).toFixed(3))
    : null;
  const warnings = buildWarnings({
    duplicateHeaders,
    generatedTimeCount,
    ignoredRows,
    malformedColumnCount,
    normalizedGapCount,
    outOfRangeCount,
    unclosedQuote
  });

  return {
    samples,
    analyticalRows,
    analyticalEndOffsets,
    timelineMs,
    totalRows: Math.max(0, records.length - 1),
    ignoredRows,
    delimiter,
    headers,
    recognizedFields,
    warnings,
    durationMs,
    detectedSamplingRateHz
  };
}
