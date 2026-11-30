const fs = require("fs");
const path = require("path");

const CSV_COLUMNS = [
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

const ID_PATTERN = /^[a-zA-Z0-9_-]+$/;

function validateIdentifier(value, fieldName) {
  if (!value || !ID_PATTERN.test(value)) {
    const error = new Error(
      `${fieldName} no válido. Usa solo letras, números, guiones y guiones bajos.`
    );
    error.statusCode = 400;
    throw error;
  }
}

function csvEscape(value) {
  if (value === undefined || value === null) {
    return "";
  }

  const text = String(value);

  if (/[",\n\r]/.test(text)) {
    return `"${text.replaceAll('"', '""')}"`;
  }

  return text;
}

function serializeCsvRow(row) {
  return `${CSV_COLUMNS.map((column) => csvEscape(row[column])).join(",")}\n`;
}

function ensureDir(directoryPath) {
  fs.mkdirSync(directoryPath, {
    recursive: true
  });
}

function readJsonFile(filePath) {
  try {
    return JSON.parse(fs.readFileSync(filePath, "utf8"));
  } catch (_error) {
    return null;
  }
}

function getNextSessionId(outputRoot, subjectId) {
  const subjectRawDir = path.join(outputRoot, "raw", subjectId);

  if (!fs.existsSync(subjectRawDir)) {
    return "session_001";
  }

  let maxSessionNumber = 0;

  for (const entry of fs.readdirSync(subjectRawDir, { withFileTypes: true })) {
    if (!entry.isDirectory()) {
      continue;
    }

    const match = /^session_(\d{3})$/.exec(entry.name);

    if (match) {
      maxSessionNumber = Math.max(maxSessionNumber, Number(match[1]));
    }
  }

  return `session_${String(maxSessionNumber + 1).padStart(3, "0")}`;
}

function buildPaths(outputRoot, subjectId, sessionId) {
  return {
    rawDir: path.join(outputRoot, "raw", subjectId, sessionId),
    processedDir: path.join(outputRoot, "processed", subjectId, sessionId),
    metadataDir: path.join(outputRoot, "metadata", subjectId),
    rawTxt: path.join(outputRoot, "raw", subjectId, sessionId, "captura_mqtt_original.txt"),
    diagnosticReceipts: path.join(outputRoot, "raw", subjectId, sessionId, "receipts.jsonl"),
    csv: path.join(outputRoot, "processed", subjectId, sessionId, "samples.csv"),
    metadata: path.join(outputRoot, "metadata", subjectId, `${sessionId}.json`)
  };
}

function optionalLiteral(value) {
  return typeof value === "string" && value.trim() ? value : null;
}

function optionalUint32(value) {
  return Number.isInteger(value) && value >= 0 && value <= 0xffffffff ? value : null;
}

function buildDiagnosticReceipt(message, rawLine1based) {
  const diagnostics = message.acquisition_diagnostics;
  const recognized = diagnostics?.schema === "acq108/1";
  const receivedAt = optionalLiteral(message.received_at);

  // Use normalized transport metadata, never a timestamp from the original RAW.
  // Current attempt IDs identify this carrier, not diagnostics.previous.
  return {
    raw_line_1based: rawLine1based,
    received_at: receivedAt && Number.isFinite(Date.parse(receivedAt)) ? receivedAt : null,
    topic: optionalLiteral(message.topic),
    publish_attempt_id: recognized ? optionalUint32(diagnostics.publish_attempt_id) : null,
    attempt_epoch: recognized ? optionalUint32(diagnostics.attempt_epoch) : null,
    device_id: optionalLiteral(message.device_id),
    device_session_id: optionalLiteral(message.session_id)
  };
}

function toSeconds(timeMs) {
  const numericTime = Number(timeMs);

  if (!Number.isFinite(numericTime)) {
    return "";
  }

  return Number((numericTime / 1000).toFixed(3));
}

function normalizeRow(sample, context) {
  return {
    device_id: sample.device_id || context.deviceId || "",
    session_id: context.sessionId,
    subject_id: context.subjectId,
    protocol: sample.protocol || "web_capture",
    source: sample.source || context.source || "A0",
    lead: sample.lead || "unknown",
    sample_index: sample.sample_index ?? "",
    time_ms: sample.time_ms ?? "",
    time_s: sample.time_s ?? toSeconds(sample.time_ms),
    acquisition_sampling_rate_hz: sample.acquisition_sampling_rate_hz ?? "",
    publish_interval_ms: sample.publish_interval_ms ?? "",
    value: sample.value ?? "",
    topic: context.topic || sample.topic || ""
  };
}

function extractSamples(message) {
  if (message.type === "ecg_batch" && Array.isArray(message.samples)) {
    const {
      samples: _samples,
      type: _type,
      ...inheritedFields
    } = message;

    return message.samples.map((sample) => ({
      ...inheritedFields,
      ...sample
    }));
  }

  if (message.type === "ecg_sample") {
    return [message];
  }

  return [];
}

function buildMetadata(activeCapture, finishedAt = null) {
  const now = new Date().toISOString();
  const finishedAtUtc = finishedAt || now;
  const durationMs =
    new Date(finishedAtUtc).getTime() - new Date(activeCapture.startedAtUtc).getTime();

  return {
    subject_id: activeCapture.subjectId,
    session_id: activeCapture.sessionId,
    topic: activeCapture.topic,
    capture: {
      source: "backend_web",
      status: finishedAt ? "finished" : "recording",
      started_at_utc: activeCapture.startedAtUtc,
      finished_at_utc: finishedAt,
      duration_s_actual: Number.isFinite(durationMs)
        ? Number((durationMs / 1000).toFixed(3))
        : null,
      total_lines_received: activeCapture.totalLines,
      valid_messages: activeCapture.validMessages,
      invalid_lines: activeCapture.invalidLines
    },
    files: {
      raw_txt: activeCapture.relativePaths.rawTxt,
      diagnostic_receipts_jsonl: activeCapture.relativePaths.diagnosticReceipts,
      processed_csv: activeCapture.relativePaths.csv,
      metadata_json: activeCapture.relativePaths.metadata
    },
    device: {
      device_id: activeCapture.firstSample?.device_id || null,
      protocol: activeCapture.firstSample?.protocol || null,
      source: activeCapture.firstSample?.source || "A0",
      lead: activeCapture.firstSample?.lead || "unknown",
      acquisition_sampling_rate_hz:
        activeCapture.firstSample?.acquisition_sampling_rate_hz || null,
      publish_interval_ms: activeCapture.firstSample?.publish_interval_ms || null
    },
    sample_range: {
      first_sample_index: activeCapture.firstSample?.sample_index ?? null,
      last_sample_index: activeCapture.lastSample?.sample_index ?? null,
      first_time_ms: activeCapture.firstSample?.time_ms ?? null,
      last_time_ms: activeCapture.lastSample?.time_ms ?? null
    },
    notes: [
      "Captura iniciada desde el dashboard web local.",
      "Los datos se almacenan bajo ml/data/real/ y no deben versionarse.",
      "Usar identificadores anonimizados; no introducir datos personales.",
      "La captura es académica y experimental, no diagnóstica."
    ]
  };
}

class CaptureStore {
  constructor({ outputRoot, repoRoot }) {
    this.outputRoot = outputRoot;
    this.repoRoot = repoRoot;
    this.activeCapture = null;
  }

  getActiveCapture() {
    if (!this.activeCapture) {
      return null;
    }

    return {
      subject_id: this.activeCapture.subjectId,
      session_id: this.activeCapture.sessionId,
      status: "recording",
      started_at_utc: this.activeCapture.startedAtUtc,
      valid_messages: this.activeCapture.validMessages,
      raw_txt: this.activeCapture.relativePaths.rawTxt,
      diagnostic_receipts_jsonl: this.activeCapture.relativePaths.diagnosticReceipts,
      processed_csv: this.activeCapture.relativePaths.csv,
      metadata_json: this.activeCapture.relativePaths.metadata
    };
  }

  startCapture({ subjectId, sessionId, topic }) {
    validateIdentifier(subjectId, "subject_id");

    if (this.activeCapture) {
      const error = new Error("Ya hay una captura activa. Finalízala antes de iniciar otra.");
      error.statusCode = 409;
      throw error;
    }

    const resolvedSessionId = sessionId || getNextSessionId(this.outputRoot, subjectId);
    validateIdentifier(resolvedSessionId, "session_id");

    const paths = buildPaths(this.outputRoot, subjectId, resolvedSessionId);

    if (fs.existsSync(paths.rawDir) || fs.existsSync(paths.processedDir) || fs.existsSync(paths.metadata)) {
      const error = new Error(
        `La sesión ${subjectId}/${resolvedSessionId} ya existe. Usa otra sesión o elimínala primero.`
      );
      error.statusCode = 409;
      throw error;
    }

    ensureDir(paths.rawDir);
    ensureDir(paths.processedDir);
    ensureDir(paths.metadataDir);

    fs.writeFileSync(paths.rawTxt, "", {
      encoding: "utf8",
      flag: "wx"
    });
    fs.writeFileSync(paths.diagnosticReceipts, "", {
      encoding: "utf8",
      flag: "wx"
    });
    fs.writeFileSync(paths.csv, `${CSV_COLUMNS.join(",")}\n`, {
      encoding: "utf8",
      flag: "wx"
    });

    const relativePaths = {
      rawTxt: path.relative(this.repoRoot, paths.rawTxt),
      diagnosticReceipts: path.relative(this.repoRoot, paths.diagnosticReceipts),
      csv: path.relative(this.repoRoot, paths.csv),
      metadata: path.relative(this.repoRoot, paths.metadata)
    };

    this.activeCapture = {
      subjectId,
      sessionId: resolvedSessionId,
      topic,
      startedAtUtc: new Date().toISOString(),
      totalLines: 0,
      validMessages: 0,
      invalidLines: 0,
      firstSample: null,
      lastSample: null,
      paths,
      relativePaths
    };

    this.writeMetadata();

    return this.getActiveCapture();
  }

  recordMessage(message, rawPayload) {
    if (!this.activeCapture) {
      return;
    }

    const capture = this.activeCapture;
    capture.totalLines += 1;
    fs.appendFileSync(capture.paths.rawTxt, `${rawPayload}\n`, "utf8");
    // Persist the same receipt policy for CONTROL, instrumented and parse-error messages.
    const receipt = buildDiagnosticReceipt(message, capture.totalLines);
    fs.appendFileSync(capture.paths.diagnosticReceipts, JSON.stringify(receipt) + "\n", "utf8");

    const samples = extractSamples(message);

    if (samples.length === 0) {
      capture.invalidLines += 1;
      return;
    }

    const rows = [];
    const validSamples = [];

    for (const sample of samples) {
      if (sample.value === undefined || sample.value === null || sample.value === "") {
        capture.invalidLines += 1;
        continue;
      }

      const row = normalizeRow(sample, {
        subjectId: capture.subjectId,
        sessionId: capture.sessionId,
        topic: capture.topic
      });

      rows.push(serializeCsvRow(row));
      validSamples.push(sample);
    }

    if (rows.length > 0) {
      // One CSV append per MQTT message, even when it contains many samples.
      fs.appendFileSync(capture.paths.csv, rows.join(""), "utf8");
      capture.validMessages += rows.length;
      capture.firstSample ??= validSamples[0];
      capture.lastSample = validSamples[validSamples.length - 1];
    }
  }

  writeMetadata(finishedAt = null) {
    if (!this.activeCapture) {
      return null;
    }

    const metadata = buildMetadata(this.activeCapture, finishedAt);
    fs.writeFileSync(
      this.activeCapture.paths.metadata,
      JSON.stringify(metadata, null, 2),
      "utf8"
    );

    return metadata;
  }

  stopCapture() {
    if (!this.activeCapture) {
      const error = new Error("No hay ninguna captura activa.");
      error.statusCode = 409;
      throw error;
    }

    const finishedAt = new Date().toISOString();
    const metadata = this.writeMetadata(finishedAt);

    this.activeCapture = null;

    return metadata;
  }

  listCaptures() {
    const metadataRoot = path.join(this.outputRoot, "metadata");

    if (!fs.existsSync(metadataRoot)) {
      return {
        subjects: [],
        active_capture: this.getActiveCapture()
      };
    }

    const subjects = fs.readdirSync(metadataRoot, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => {
        const subjectId = entry.name;
        const subjectMetadataDir = path.join(metadataRoot, subjectId);
        const sessions = fs.readdirSync(subjectMetadataDir, { withFileTypes: true })
          .filter((file) => file.isFile() && file.name.endsWith(".json"))
          .map((file) => {
            const metadata = readJsonFile(path.join(subjectMetadataDir, file.name));

            return {
              subject_id: subjectId,
              session_id: metadata?.session_id || file.name.replace(/\.json$/, ""),
              status: metadata?.capture?.status || "unknown",
              started_at_utc: metadata?.capture?.started_at_utc || null,
              finished_at_utc: metadata?.capture?.finished_at_utc || null,
              valid_messages: metadata?.capture?.valid_messages || 0,
              processed_csv: metadata?.files?.processed_csv || null,
              metadata_json: metadata?.files?.metadata_json || null
            };
          })
          .sort((a, b) => a.session_id.localeCompare(b.session_id));

        return {
          subject_id: subjectId,
          sessions
        };
      })
      .sort((a, b) => a.subject_id.localeCompare(b.subject_id));

    return {
      subjects,
      active_capture: this.getActiveCapture()
    };
  }

  deleteSession(subjectId, sessionId) {
    validateIdentifier(subjectId, "subject_id");
    validateIdentifier(sessionId, "session_id");

    if (
      this.activeCapture &&
      this.activeCapture.subjectId === subjectId &&
      this.activeCapture.sessionId === sessionId
    ) {
      const error = new Error("No se puede eliminar una sesión que se está guardando.");
      error.statusCode = 409;
      throw error;
    }

    const paths = buildPaths(this.outputRoot, subjectId, sessionId);
    fs.rmSync(paths.rawDir, { recursive: true, force: true });
    fs.rmSync(paths.processedDir, { recursive: true, force: true });
    fs.rmSync(paths.metadata, { force: true });

    this.removeEmptySubjectDirs(subjectId);

    return {
      deleted: true,
      subject_id: subjectId,
      session_id: sessionId
    };
  }

  readSessionCsv(subjectId, sessionId) {
    validateIdentifier(subjectId, "subject_id");
    validateIdentifier(sessionId, "session_id");

    const paths = buildPaths(this.outputRoot, subjectId, sessionId);

    if (!fs.existsSync(paths.csv)) {
      const error = new Error(`No existe el CSV de la sesión ${subjectId}/${sessionId}.`);
      error.statusCode = 404;
      throw error;
    }

    return fs.readFileSync(paths.csv, "utf8");
  }

  deleteSubject(subjectId) {
    validateIdentifier(subjectId, "subject_id");

    if (this.activeCapture && this.activeCapture.subjectId === subjectId) {
      const error = new Error("No se puede eliminar un sujeto con una captura activa.");
      error.statusCode = 409;
      throw error;
    }

    fs.rmSync(path.join(this.outputRoot, "raw", subjectId), {
      recursive: true,
      force: true
    });
    fs.rmSync(path.join(this.outputRoot, "processed", subjectId), {
      recursive: true,
      force: true
    });
    fs.rmSync(path.join(this.outputRoot, "metadata", subjectId), {
      recursive: true,
      force: true
    });

    return {
      deleted: true,
      subject_id: subjectId
    };
  }

  removeEmptySubjectDirs(subjectId) {
    for (const group of ["raw", "processed", "metadata"]) {
      const subjectDir = path.join(this.outputRoot, group, subjectId);

      try {
        fs.rmdirSync(subjectDir);
      } catch (_error) {
        // La carpeta puede no existir o no estar vacía.
      }
    }
  }
}

module.exports = {
  CaptureStore
};
