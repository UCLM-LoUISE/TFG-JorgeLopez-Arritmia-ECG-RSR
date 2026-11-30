function normalizeEcgMessage(rawPayload, topic) {
  let parsedPayload;

  try {
    parsedPayload = JSON.parse(rawPayload.toString("utf8"));

    if (!parsedPayload || typeof parsedPayload !== "object" || Array.isArray(parsedPayload)) {
      throw new Error("Se esperaba un objeto JSON.");
    }
  } catch (_error) {
    return {
      type: "ecg_parse_error",
      mode: "live",
      topic,
      received_at: new Date().toISOString(),
      error: "El payload MQTT no es un objeto JSON válido.",
      raw_payload: rawPayload.toString("utf8")
    };
  }

  const isBatch = Array.isArray(parsedPayload.samples);

  return {
    ...parsedPayload,
    type: isBatch ? "ecg_batch" : "ecg_sample",
    mode: "live",
    topic,
    received_at: new Date().toISOString()
  };
}

module.exports = {
  normalizeEcgMessage
};
