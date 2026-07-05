function formatNumber(value, unit = "") {
  if (!Number.isFinite(value)) {
    return "--";
  }

  return `${Math.round(value)}${unit}`;
}

function formatDuration(milliseconds) {
  if (!Number.isFinite(milliseconds) || milliseconds <= 0) {
    return "--";
  }

  return `${(milliseconds / 1000).toFixed(1)}s`;
}

function formatTimestamp(value) {
  if (!value) {
    return "--";
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "--";
  }

  return date.toLocaleTimeString("es-ES", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit"
  });
}

function ConnectionPill({ connected, label }) {
  return (
    <span className={connected ? "connection-pill ok" : "connection-pill error"}>
      <span className="status-light" />
      {label}
    </span>
  );
}

function StatusRow({ label, value, tone = "default" }) {
  return (
    <div className={`status-row ${tone}`}>
      <span>{label}</span>
      <strong>{value ?? "--"}</strong>
    </div>
  );
}

export function StatusPanel({
  connection,
  lastSample,
  monitorStats,
  wsUrl,
  onClear
}) {
  const currentValue = Number.isFinite(lastSample?.value)
    ? Math.round(lastSample.value)
    : "--";
  const publishRate = Number.isFinite(monitorStats.publishIntervalMs)
    ? 1000 / monitorStats.publishIntervalMs
    : null;
  const spreadTone =
    Number.isFinite(monitorStats.spread) && monitorStats.spread < 12
      ? "warning"
      : "default";

  return (
    <aside className="status-panel" aria-label="Telemetría de la señal ECG">
      <section className="panel-section vital-section">
        <div className="section-title-row">
          <h2>Lectura actual</h2>
          <ConnectionPill
            connected={connection.websocketConnected && connection.mqttConnected}
            label={connection.websocketConnected && connection.mqttConnected ? "LIVE" : "PAUSA"}
          />
        </div>

        <div className="main-value">
          {currentValue}
          <span>ADC</span>
        </div>

        <div className="range-meter">
          <div>
            <span>Rango reciente</span>
            <strong>
              {formatNumber(monitorStats.minValue)} - {formatNumber(monitorStats.maxValue)}
            </strong>
          </div>
          <div>
            <span>Variación</span>
            <strong className={spreadTone}>
              {formatNumber(monitorStats.spread, " ADC")}
            </strong>
          </div>
        </div>
      </section>

      <section className="panel-section">
        <h2>Conectividad</h2>
        <div className="connection-grid">
          <ConnectionPill
            connected={connection.websocketConnected}
            label="WebSocket"
          />
          <ConnectionPill connected={connection.mqttConnected} label="MQTT" />
        </div>
        <StatusRow label="Topic" value={connection.mqttTopic || "--"} />
        <StatusRow label="WS URL" value={wsUrl} />
        <StatusRow
          label="Ultimo mensaje"
          value={formatTimestamp(connection.lastMqttMessageAt)}
        />
      </section>

      <section className="panel-section">
        <h2>Sesion</h2>
        <StatusRow label="device_id" value={lastSample?.device_id} />
        <StatusRow label="session_id" value={lastSample?.session_id} />
        <StatusRow label="subject_id" value={lastSample?.subject_id} />
        <StatusRow label="source" value={lastSample?.source} />
        <StatusRow label="lead" value={lastSample?.lead || "unknown"} />
      </section>

      <section className="panel-section">
        <h2>Adquisicion</h2>
        <StatusRow
          label="Modo"
          value={monitorStats.mode === "live" ? "Directo" : monitorStats.mode}
        />
        <StatusRow
          label="Adquisicion"
          value={formatNumber(monitorStats.acquisitionSamplingRateHz, " Hz")}
        />
        <StatusRow
          label="Publicacion"
          value={
            Number.isFinite(publishRate)
              ? `${publishRate.toFixed(1)} msg/s`
              : "--"
          }
        />
        <StatusRow
          label="Buffer visible"
          value={`${monitorStats.bufferCount} muestras`}
        />
        <StatusRow
          label="Duracion buffer"
          value={formatDuration(monitorStats.bufferDurationMs)}
        />
        <StatusRow
          label="sample_index"
          value={formatNumber(lastSample?.sample_index)}
        />
        <StatusRow label="time_ms" value={formatNumber(lastSample?.time_ms, " ms")} />
      </section>

      {(connection.error || connection.lastMqttError) && (
        <section className="panel-section alert-section">
          <h2>Aviso</h2>
          <p>{connection.error || connection.lastMqttError}</p>
        </section>
      )}

      <section className="panel-section safety-section">
        <h2>Uso experimental</h2>
        <p>
          Visualizacion academica sin finalidad diagnostica. La escala vertical
          representa valores ADC crudos de A0.
        </p>
      </section>

      <button className="clear-button" type="button" onClick={onClear}>
        Limpiar ventana
      </button>
    </aside>
  );
}
