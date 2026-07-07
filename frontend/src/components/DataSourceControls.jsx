const SPEED_OPTIONS = [0.5, 1, 2];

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

export function DataSourceControls({
  mode,
  onModeChange,
  replayState,
  captureActive = false,
  onLoadCsv,
  onPlay,
  onPause,
  onRestart,
  onSpeedChange
}) {
  const replayEnabled = replayState.loadedCount > 0;
  const isReplayMode = mode === "replay";
  const isPlaying = replayState.status === "playing";

  function handleFileChange(event) {
    const file = event.target.files?.[0];

    if (file) {
      onLoadCsv(file);
    }

    event.target.value = "";
  }

  return (
    <section className="data-source-panel" aria-label="Fuente de datos ECG">
      <div className="source-tabs" role="group" aria-label="Modo de visualización">
        <button
          className={mode === "live" ? "source-tab active" : "source-tab"}
          type="button"
          onClick={() => onModeChange("live")}
        >
          <strong>Directo</strong>
          <span>Dispositivo</span>
        </button>
        <button
          className={isReplayMode ? "source-tab active" : "source-tab"}
          disabled={captureActive}
          title={captureActive ? "Finaliza el guardado local antes de abrir replay." : undefined}
          type="button"
          onClick={() => onModeChange("replay")}
        >
          <strong>Replay CSV</strong>
          <span>Captura local</span>
        </button>
      </div>

      {isReplayMode ? (
        <div className="replay-controls">
          <div className="control-cluster">
            <span className="control-label">Captura</span>
            <label className="file-picker">
              <span>Cargar CSV</span>
              <input accept=".csv,text/csv" type="file" onChange={handleFileChange} />
            </label>
          </div>

          <div className="control-cluster">
            <span className="control-label">Reproducción</span>
            <div className="replay-actions" role="group" aria-label="Controles replay">
              <button
                className="control-button primary"
                disabled={!replayEnabled || isPlaying}
                type="button"
                onClick={onPlay}
              >
                Reproducir
              </button>
              <button
                className="control-button"
                disabled={!isPlaying}
                type="button"
                onClick={onPause}
              >
                Pausar
              </button>
              <button
                className="control-button"
                disabled={!replayEnabled}
                type="button"
                onClick={onRestart}
              >
                Reiniciar
              </button>
            </div>
          </div>

          <div className="control-cluster speed-picker">
            <span className="control-label">Velocidad</span>
            <div className="speed-segmented" role="group" aria-label="Velocidad replay">
              {SPEED_OPTIONS.map((speed) => (
                <button
                  className={
                    replayState.speed === speed
                      ? "speed-button active"
                      : "speed-button"
                  }
                  key={speed}
                  type="button"
                  onClick={() => onSpeedChange(speed)}
                >
                  {speed}x
                </button>
              ))}
            </div>
          </div>

          <div className="replay-summary" aria-live="polite">
            <strong>{formatReplayStatus(replayState.status)}</strong>
            <span>
              {replayState.fileName || "Selecciona un samples.csv"} ·{" "}
              {replayState.playedCount}/{replayState.loadedCount} muestras
            </span>
            {replayState.ignoredRows > 0 && (
              <span>{replayState.ignoredRows} filas ignoradas sin value numérico</span>
            )}
            {replayState.error && <span className="warning">{replayState.error}</span>}
          </div>
        </div>
      ) : (
        <div className="source-hint">
          <strong>Entrada en vivo preparada</strong>
          <span>
            Requiere dispositivo ECG, broker MQTT y backend WebSocket activos.
          </span>
        </div>
      )}
    </section>
  );
}
