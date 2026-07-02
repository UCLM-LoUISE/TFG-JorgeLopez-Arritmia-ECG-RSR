function normalizeEcgMessage(rawPayload, topic) {
  let parsedPayload;

  try {
    parsedPayload = JSON.parse(rawPayload.toString("utf8"));
  } catch (_error) {
    return {
      type: "ecg_parse_error",
      mode: "live",
      topic,
      received_at: new Date().toISOString(),
      error: "No se ha podido parsear el payload MQTT como JSON.",
      raw_payload: rawPayload.toString("utf8")
    };
  }

  const isBatch = Array.isArray(parsedPayload.samples);

  return {
    type: isBatch ? "ecg_batch" : "ecg_sample",
    mode: "live",
    topic,
    received_at: new Date().toISOString(),
    ...parsedPayload
  };
}

module.exports = {
  normalizeEcgMessage
};
