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

function ConnectionPill({ label, tone }) {
  return (
    <span className={`connection-pill ${tone}`}>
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

function formatLead(value) {
  if (!value || value === "unknown") {
    return "No confirmada";
  }

  return value;
}

function getStreamState(connection) {
  if (!connection.websocketConnected) {
    return {
      label: "SIN WS",
      tone: "error"
    };
  }

  if (!connection.mqttConnected) {
    return {
      label: "SIN MQTT",
      tone: "standby"
    };
  }

  return {
    label: "DIRECTO",
    tone: "ok"
  };
}

export function StatusPanel({
  connection,
  lastSample,
  monitorStats,
  wsUrl,
  windowSeconds,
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
  const streamState = getStreamState(connection);

  return (
    <aside className="status-panel" aria-label="Telemetría de la señal ECG">
      <section className="panel-section vital-section">
        <div className="section-title-row">
          <h2>Valor digital A0</h2>
          <ConnectionPill label={streamState.label} tone={streamState.tone} />
        </div>

        <div className="main-value">
          {currentValue}
          <span>0-1023</span>
        </div>
        <p className="metric-note">
          Lectura cruda de la entrada A0. No equivale a frecuencia cardiaca ni a mV.
        </p>

        <div className="range-meter">
          <div>
            <span>Rango A0</span>
            <strong>
              {formatNumber(monitorStats.minValue)} - {formatNumber(monitorStats.maxValue)}
            </strong>
          </div>
          <div>
            <span>Actividad</span>
            <strong className={spreadTone}>
              {formatNumber(monitorStats.spread, " niveles")}
            </strong>
          </div>
        </div>
      </section>

      {(connection.error || connection.lastMqttError) && (
        <section className="panel-section alert-section">
          <h2>Aviso de comunicación</h2>
          <p>{connection.error || connection.lastMqttError}</p>
        </section>
      )}

      <section className="panel-section">
        <h2>Comunicación</h2>
        <div className="connection-grid">
          <ConnectionPill
            label="WebSocket"
            tone={connection.websocketConnected ? "ok" : "error"}
          />
          <ConnectionPill
            label="MQTT"
            tone={connection.mqttConnected ? "ok" : "error"}
          />
        </div>
        <StatusRow label="Topic" value={connection.mqttTopic || "--"} />
        <StatusRow label="WS URL" value={wsUrl} />
        <StatusRow
          label="Último MQTT"
          value={formatTimestamp(connection.lastMqttMessageAt)}
        />
        <StatusRow
          label="Última muestra"
          value={formatTimestamp(monitorStats.lastReceivedAt)}
        />
      </section>

      <section className="panel-section">
        <h2>Registro</h2>
        <StatusRow label="Dispositivo" value={lastSample?.device_id} />
        <StatusRow label="Sesión" value={lastSample?.session_id} />
        <StatusRow label="Sujeto prueba" value={lastSample?.subject_id} />
        <StatusRow label="Fuente" value={lastSample?.source || "A0"} />
        <StatusRow label="Derivación" value={formatLead(lastSample?.lead)} />
      </section>

      <section className="panel-section">
        <h2>Adquisición</h2>
        <StatusRow
          label="Modo"
          value={monitorStats.mode === "live" ? "Directo" : monitorStats.mode}
        />
        <StatusRow
          label="Frecuencia entrada"
          value={formatNumber(monitorStats.acquisitionSamplingRateHz, " Hz")}
        />
        <StatusRow
          label="Envío MQTT"
          value={
            Number.isFinite(publishRate)
              ? `${publishRate.toFixed(1)} msg/s`
              : "--"
          }
        />
        <StatusRow
          label="Ventana"
          value={Number.isFinite(windowSeconds) ? `${windowSeconds}s` : "--"}
        />
        <StatusRow
          label="Muestras"
          value={`${monitorStats.bufferCount} muestras`}
        />
        <StatusRow
          label="Tiempo buffer"
          value={formatDuration(monitorStats.bufferDurationMs)}
        />
        <StatusRow
          label="Índice"
          value={formatNumber(lastSample?.sample_index)}
        />
        <StatusRow label="Tiempo firmware" value={formatNumber(lastSample?.time_ms, " ms")} />
      </section>

      <section className="panel-section safety-section">
        <h2>Uso experimental</h2>
        <p>
          Visualización académica sin finalidad diagnóstica. La escala vertical
          representa el valor digital de A0, no una señal calibrada en mV.
        </p>
      </section>

      <button className="clear-button" type="button" onClick={onClear}>
        Limpiar ventana
      </button>
    </aside>
  );
}
