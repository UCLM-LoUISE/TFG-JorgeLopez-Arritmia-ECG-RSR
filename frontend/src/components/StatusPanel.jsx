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

function formatMilliseconds(milliseconds) {
  if (!Number.isFinite(milliseconds) || milliseconds <= 0) {
    return "--";
  }

  return `${Math.round(milliseconds)} ms`;
}

function formatPulseValue(value) {
  if (!Number.isFinite(value) || value <= 0) {
    return "--";
  }

  return Math.round(value);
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

function getSignalQuality(monitorStats, peakCount) {
  if (!Number.isFinite(monitorStats.bufferCount) || monitorStats.bufferCount < 6) {
    return {
      label: "Esperando señal",
      tone: "standby"
    };
  }

  if (!Number.isFinite(monitorStats.spread) || monitorStats.spread < 12) {
    return {
      label: "Baja variación",
      tone: "warning"
    };
  }

  if (!Number.isFinite(peakCount) || peakCount < 2) {
    return {
      label: "Sin picos suficientes",
      tone: "standby"
    };
  }

  return {
    label: "Señal útil",
    tone: "ok"
  };
}

export function StatusPanel({
  connection,
  dataSourceMode = "live",
  lastSample,
  monitorStats,
  pulseEstimate,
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
  const hasExperimentalThreshold = Number.isFinite(pulseEstimate?.detection?.threshold);
  const peakCount = hasExperimentalThreshold && Number.isFinite(pulseEstimate?.peakCount)
    ? pulseEstimate.peakCount
    : null;
  const detectedPeaks = Number.isFinite(peakCount)
    ? peakCount
    : "--";
  const communicationAlert = connection.error || connection.lastMqttError;
  const signalQuality = getSignalQuality(monitorStats, peakCount);
  const sourceTone =
    streamState.tone === "ok"
      ? "ok"
      : streamState.tone === "error"
        ? "error"
        : "standby";
  const sourceTitle = isReplay ? "Captura CSV local" : "Transmisión en vivo";
  const contextTitle = lastSample?.session_id || "Sesión no iniciada";

  return (
    <aside className="status-panel" aria-label="Telemetría de la señal ECG">
      <div className="status-content">
        <section className="clinical-card pulse-card" aria-label="Pulso experimental">
          <div className="clinical-card-header">
            <div>
              <span>Pulso cardíaco estimado</span>
              <strong>Referencia rápida</strong>
            </div>
            <span className="non-diagnostic-pill">No diagnóstica</span>
          </div>

          <div className="pulse-reading">
            <strong>{formatPulseValue(pulseEstimate?.pulseBpm)}</strong>
            <span>bpm</span>
          </div>

          <div className="pulse-support-grid">
            <StatusMetric
              compact
              label="R-R aprox."
              value={formatMilliseconds(pulseEstimate?.latestRrMs)}
            />
            <StatusMetric compact label="Picos R" value={detectedPeaks} />
            <StatusMetric compact label="Confianza" value="Experimental" />
          </div>

          <p className="clinical-card-note">
            Estimación experimental sobre A0 crudo. No equivale a medición clínica.
          </p>
        </section>

        <section className="clinical-card signal-card" aria-label="Estado de señal A0">
          <div className="clinical-card-header">
            <div>
              <span>Señal A0</span>
              <strong>Entrada digital cruda</strong>
            </div>
            <span className={`quality-pill ${signalQuality.tone}`}>
              {signalQuality.label}
            </span>
          </div>

          <div className="signal-reading-row">
            <div className="main-value compact-value">
              {currentValue}
              <span>0-1023</span>
            </div>
            <ConnectionPill label={streamState.label} tone={streamState.tone} />
          </div>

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

        <section className="clinical-card data-source-card" aria-label="Fuente de datos">
          <div className="clinical-card-header">
            <div>
              <span>Fuente de datos</span>
              <strong>{sourceTitle}</strong>
            </div>
            <span className={`quality-pill ${sourceTone}`}>{streamState.label}</span>
          </div>

          {isReplay ? (
            <div className="source-card-body">
              <StatusMetric
                compact
                label="Archivo"
                value={replayState.fileName || "--"}
              />
              <div className="source-kpi-grid">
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
            </div>
          ) : (
            <div className="source-card-body">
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
              <div className="source-kpi-grid live-kpi-grid">
                <StatusMetric compact label="WS URL" value={wsUrl} />
                <StatusMetric compact label="Topic" value={connection.mqttTopic || "--"} />
                <StatusMetric
                  compact
                  label="Últ. muestra"
                  value={formatTimestamp(monitorStats.lastReceivedAt)}
                />
                <StatusMetric
                  compact
                  label="Últ. MQTT"
                  value={formatTimestamp(connection.lastMqttMessageAt)}
                />
              </div>
              {communicationAlert && (
                <p className="connection-alert">{communicationAlert}</p>
              )}
            </div>
          )}
        </section>

        <section className="clinical-card capture-card" aria-label="Contexto de captura">
          <div className="clinical-card-header">
            <div>
              <span>Contexto de captura</span>
              <strong>{contextTitle}</strong>
            </div>
            <span className="quality-pill standby">A0 digital</span>
          </div>

          <div className="capture-identity-grid">
            <StatusMetric compact label="Dispositivo" value={lastSample?.device_id} />
            <StatusMetric compact label="Sujeto" value={lastSample?.subject_id} />
            <StatusMetric
              compact
              label="Derivación"
              value={formatLead(lastSample?.lead)}
            />
          </div>

          <div className="capture-kpi-grid">
            <StatusMetric
              compact
              label="Modo"
              value={isReplay ? "Replay CSV" : "Directo"}
            />
            <StatusMetric compact label="Fuente" value={sourceValue} />
            <StatusMetric
              compact
              label="Frecuencia"
              value={formatNumber(monitorStats.acquisitionSamplingRateHz, " Hz")}
            />
            <StatusMetric
              compact
              label={isReplay ? "Intervalo" : "Recepción"}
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
          </div>
        </section>

      </div>

      <button className="clear-button" type="button" onClick={onClear}>
        Limpiar ventana
      </button>
    </aside>
  );
}
