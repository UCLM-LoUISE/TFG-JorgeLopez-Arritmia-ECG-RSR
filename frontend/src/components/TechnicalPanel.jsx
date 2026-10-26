import { AppDialog } from "./AppDialog";

function formatTimestamp(value) {
  if (!value) {
    return "Sin datos";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Sin datos";
  }

  return date.toLocaleString("es-ES", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    day: "2-digit",
    month: "short"
  });
}

function TechnicalValue({ label, value, code = false }) {
  return (
    <div className="technical-value">
      <dt>{label}</dt>
      <dd className={code ? "technical-code" : undefined}>{value ?? "Sin datos"}</dd>
    </div>
  );
}

export function TechnicalPanel({
  open,
  onClose,
  mode,
  runtimeState,
  connection,
  monitorStats,
  analyticalState,
  lastSample,
  replayState,
  wsUrl,
  apiUrl,
  referenceProfile = false,
  artificial = false,
  inference
}) {
  const isReplay = mode === "replay";

  return (
    <AppDialog
      className="technical-dialog"
      eyebrow="Inspección del sistema"
      open={open}
      title="Información técnica"
      onClose={onClose}
    >
      <section className="technical-summary" aria-label="Resumen técnico">
        <span className={`status-dot ${runtimeState.tone}`} aria-hidden="true" />
        <div>
          <strong>{runtimeState.label}</strong>
          <p>{runtimeState.description}</p>
        </div>
      </section>

      <section className="technical-section" aria-labelledby="technical-route-title">
        <div className="section-heading compact">
          <div>
            <span className="section-eyebrow">Ruta de datos</span>
            <h3 id="technical-route-title">
              {isReplay ? referenceProfile ? "Adaptador #125 → consumidor #141 → servicio / visualización" : "CSV original → analítica y visualización independientes" : "Dispositivo → MQTT/TLS → backend → WebSocket → analítica y visualización"}
            </h3>
          </div>
        </div>

        <dl className="technical-grid">
          <TechnicalValue label="Modo" value={isReplay ? referenceProfile ? "Replay de referencia" : "Replay CSV" : "Directo"} />
          <TechnicalValue label="Fuente" value={referenceProfile ? "MLII" : lastSample?.source || "A0"} />
          <TechnicalValue
            label="Derivación"
            value={referenceProfile ? "MLII" : lastSample?.lead && lastSample.lead !== "unknown" ? lastSample.lead : "No confirmada"}
          />
          <TechnicalValue label="Protocolo" value={lastSample?.protocol} />
        </dl>
      </section>

      {isReplay ? (
        <>
          <section className="technical-section" aria-labelledby="technical-replay-title">
            <h3 id="technical-replay-title">Motor de replay</h3>
            <dl className="technical-grid">
              <TechnicalValue label="Archivo" value={replayState.fileName} code />
              <TechnicalValue label="Estado" value={replayState.status} />
              <TechnicalValue label="Muestras válidas" value={replayState.loadedCount} />
              <TechnicalValue label="Filas ignoradas" value={replayState.ignoredRows} />
              <TechnicalValue label="Velocidad" value={`${replayState.speed}x`} />
              <TechnicalValue label="Buffer" value={`${monitorStats.bufferCount} muestras`} />
            </dl>
          </section>
          <section className="technical-section" aria-labelledby="technical-live-config-title">
            <h3 id="technical-live-config-title">Configuración del modo directo</h3>
            <dl className="technical-grid">
              <TechnicalValue label="URL WebSocket" value={wsUrl} code />
              <TechnicalValue label="API de capturas" value={apiUrl} code />
            </dl>
            <p className="technical-section-note">
              Estas conexiones no son necesarias para reproducir un CSV local.
            </p>
          </section>
        </>
      ) : (
        <section className="technical-section" aria-labelledby="technical-connections-title">
          <h3 id="technical-connections-title">Conexiones</h3>
          <dl className="technical-grid">
            <TechnicalValue label="WebSocket" value={connection.websocketConnected ? "Conectado" : "No conectado"} />
            <TechnicalValue label="Fase WS" value={connection.websocketPhase || "Sin datos"} />
            <TechnicalValue label="MQTT" value={connection.mqttConnected ? "Conectado" : "No conectado"} />
            <TechnicalValue label="Último MQTT" value={formatTimestamp(connection.lastMqttMessageAt)} />
            <TechnicalValue label="URL WebSocket" value={wsUrl} code />
            <TechnicalValue label="API de capturas" value={apiUrl} code />
            <TechnicalValue label="Topic MQTT" value={connection.mqttTopic} code />
            <TechnicalValue label="Reintentos WS" value={connection.reconnectAttempt || 0} />
          </dl>
        </section>
      )}

      <section className="technical-section" aria-labelledby="technical-buffer-title">
        <h3 id="technical-buffer-title">Adquisición y buffer</h3>
        <dl className="technical-grid">
          <TechnicalValue label="Muestras recibidas" value={monitorStats.receivedCount} />
          <TechnicalValue label="Muestras en buffer" value={monitorStats.bufferCount} />
          <TechnicalValue label="Descartadas por límite" value={monitorStats.droppedCount} />
          <TechnicalValue label="Última recepción" value={formatTimestamp(monitorStats.lastReceivedAt)} />
          <TechnicalValue
            label="Adquisición declarada"
            value={Number.isFinite(monitorStats.acquisitionSamplingRateHz) ? `${monitorStats.acquisitionSamplingRateHz} Hz` : "Sin datos"}
          />
          <TechnicalValue
            label="Publicación declarada"
            value={Number.isFinite(monitorStats.publishIntervalMs) ? `${monitorStats.publishIntervalMs} ms` : "Sin datos"}
          />
        </dl>
      </section>

      <section className="technical-section" aria-labelledby="technical-analysis-title">
        <h3 id="technical-analysis-title">Ventanas analíticas</h3>
        <dl className="technical-grid">
          <TechnicalValue label="Intervalos emitidos" value={analyticalState?.windows_emitted ?? 0} />
          <TechnicalValue label="Muestras analíticas retenidas" value={analyticalState?.retained_samples ?? 0} />
          <TechnicalValue label="Estado actual" value={analyticalState?.reason_code || "Sin datos"} code />
          <TechnicalValue label="Última ventana" value={analyticalState?.last_window
            ? analyticalState.last_window.availability === "ready" ? "Lista para el siguiente componente" : "No disponible"
            : "Pendiente"} />
          <TechnicalValue label="Motivo de la última ventana" value={analyticalState?.last_window?.reason_code || "—"} code />
          <TechnicalValue label="Incidencias actuales" value={analyticalState?.flags?.join(", ") || "—"} code />
        </dl>
        <p className="technical-section-note">
          Estos estados describen la construcción de ventanas sobre datos originales. No son predicciones N/AFIB ni confirman compatibilidad con un modelo.
        </p>
      </section>

      {(connection.error || connection.lastMqttError) && !isReplay && (
        <section className="technical-error" role="status">
          <strong>Error técnico reciente</strong>
          <p>{connection.error || connection.lastMqttError}</p>
        </section>
      )}

      {inference && <section className="technical-section">
        <h3>Servicio de resultados por intervalo</h3>
        <dl className="technical-grid">
          <TechnicalValue label="Transporte" value={inference.serviceState.status} />
          <TechnicalValue label="Motor seleccionado" value={inference.modelId} code />
          <TechnicalValue label="Origen" value={artificial ? "Artificial · prueba de integración" : "Fuente del autor · sin permiso de inferencia"} />
          <TechnicalValue label="Inferencia real" value="NOT_PERFORMED / PENDING_SPECIFIC_GO" />
          <TechnicalValue label="En curso / cola" value={`${inference.state.inFlight} / ${inference.state.pending}`} />
          <TechnicalValue label="Retirados por historial / saturación" value={`${inference.state.discardedHistory} / ${inference.state.dropped}`} />
        </dl>
        <p className="technical-section-note">Modelo real pendiente de autorización. Las salidas FIXTURE_A/B solo comprueban la integración y no son clases clínicas. Las anotaciones se mantienen fuera de X.</p>
      </section>}
      <p className="technical-caveat">
        Prototipo académico sin finalidad diagnóstica. {referenceProfile ? "La referencia usa MLII/mV y el reloj del registro; los ejemplos artificiales no son ECG clínicos." : "La señal ADC es cruda y no está calibrada clínicamente en mV. El pulso y los marcadores R? son experimentales."} No se mide latencia de adquisición extremo a extremo ni se atribuye validez clínica al servicio técnico.
      </p>
    </AppDialog>
  );
}
