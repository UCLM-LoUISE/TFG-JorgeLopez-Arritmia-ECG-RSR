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

function StatusMetric({ label, value, tone = "default", compact = false }) {
  return (
    <div className={`status-metric ${tone} ${compact ? "compact" : ""}`}>
      <span>{label}</span>
      <strong title={typeof value === "string" ? value : undefined}>
        {value ?? "--"}
      </strong>
    </div>
  );
}

function formatLead(value) {
  if (!value || value === "unknown") {
    return "No confirmada";
  }

  return value;
}

function formatReplayStatus(status) {
  const labels = {
    idle: "Sin CSV",
    ready: "CSV listo",
    playing: "Reproduciendo",
    paused: "Pausado",
    finished: "Finalizado",
    error: "Error CSV"
  };

  return labels[status] || status;
}

function getStreamState(connection, dataSourceMode, replayState) {
  if (dataSourceMode === "replay") {
    if (replayState.status === "playing") {
      return {
        label: "REPLAY",
        tone: "ok"
      };
    }

    if (replayState.status === "error") {
      return {
        label: "CSV ERROR",
        tone: "error"
      };
    }

    return {
      label: replayState.loadedCount > 0 ? "CSV LISTO" : "REPLAY CSV",
      tone: "standby"
    };
  }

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
  dataSourceMode = "live",
  lastSample,
  monitorStats,
  replayState,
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
  const streamState = getStreamState(connection, dataSourceMode, replayState);
  const isReplay = dataSourceMode === "replay";
  const replayProgress = `${replayState.playedCount}/${replayState.loadedCount} muestras`;
  const sourceValue = lastSample?.source || "A0";

  return (
    <aside className="status-panel" aria-label="Telemetría de la señal ECG">
      <div className="status-content">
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

        {!isReplay && (connection.error || connection.lastMqttError) && (
          <section className="panel-section alert-section">
            <h2>Aviso de comunicación</h2>
            <p>{connection.error || connection.lastMqttError}</p>
          </section>
        )}

        {isReplay ? (
          <section className="panel-section">
            <h2>Replay CSV</h2>
            <div className="status-mosaic replay-mosaic">
              <StatusMetric
                compact
                label="Archivo"
                value={replayState.fileName || "--"}
              />
              <StatusMetric
                compact
                label="Estado"
                value={formatReplayStatus(replayState.status)}
              />
              <StatusMetric compact label="Progreso" value={replayProgress} />
              <StatusMetric
                compact
                label="Velocidad"
                value={`${replayState.speed}x`}
              />
            </div>
          </section>
        ) : (
          <section className="panel-section">
            <h2>Comunicación</h2>
            <div className="connection-grid compact">
              <ConnectionPill
                label="WebSocket"
                tone={connection.websocketConnected ? "ok" : "error"}
              />
              <ConnectionPill
                label="MQTT"
                tone={connection.mqttConnected ? "ok" : "error"}
              />
            </div>
            <div className="status-mosaic communication-mosaic">
              <StatusMetric compact label="WS URL" value={wsUrl} />
              <StatusMetric compact label="Topic MQTT" value={connection.mqttTopic || "--"} />
              <StatusMetric
                compact
                label="Últ. MQTT"
                value={formatTimestamp(connection.lastMqttMessageAt)}
              />
              <StatusMetric
                compact
                label="Últ. muestra"
                value={formatTimestamp(monitorStats.lastReceivedAt)}
              />
            </div>
          </section>
        )}

        <section className="panel-section">
          <h2>Identificación</h2>
          <div className="status-mosaic identity-mosaic">
            <StatusMetric compact label="Dispositivo" value={lastSample?.device_id} />
            <StatusMetric compact label="Sesión" value={lastSample?.session_id} />
            <StatusMetric compact label="Sujeto" value={lastSample?.subject_id} />
            <StatusMetric compact label="Fuente" value={sourceValue} />
            <StatusMetric
              compact
              label="Derivación"
              value={formatLead(lastSample?.lead)}
            />
          </div>
        </section>

        <section className="panel-section">
          <h2>Captura</h2>
          <div className="status-mosaic capture-mosaic">
            <StatusMetric
              compact
              label="Modo"
              value={isReplay ? "Replay CSV" : "Directo"}
            />
            <StatusMetric
              compact
              label="Frecuencia"
              value={formatNumber(monitorStats.acquisitionSamplingRateHz, " Hz")}
            />
            <StatusMetric
              compact
              label={isReplay ? "Intervalo" : "Ritmo"}
              value={
                Number.isFinite(publishRate)
                  ? `${publishRate.toFixed(1)} msg/s`
                  : "--"
              }
            />
            <StatusMetric
              compact
              label="Ventana"
              value={Number.isFinite(windowSeconds) ? `${windowSeconds}s` : "--"}
            />
            <StatusMetric
              compact
              label="Muestras"
              value={`${monitorStats.bufferCount} muestras`}
            />
            <StatusMetric
              compact
              label="Tiempo"
              value={formatDuration(monitorStats.bufferDurationMs)}
            />
            <StatusMetric
              compact
              label="N. muestra"
              value={formatNumber(lastSample?.sample_index)}
            />
            <StatusMetric
              compact
              label="T. dispositivo"
              value={formatNumber(lastSample?.time_ms, " ms")}
            />
          </div>
        </section>

        <section className="panel-section safety-section">
          <h2>Uso experimental</h2>
          <p>
            Visualización académica sin finalidad diagnóstica. La escala vertical
            representa el valor digital de A0, no una señal calibrada en mV.
          </p>
        </section>
      </div>

      <button className="clear-button" type="button" onClick={onClear}>
        Limpiar ventana
      </button>
    </aside>
  );
}
