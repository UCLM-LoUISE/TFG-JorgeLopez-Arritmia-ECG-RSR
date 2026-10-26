import { useId, useState } from "react";
import { Icon } from "./Icons";

const SPEED_OPTIONS = [0.5, 1, 2];

function formatBytes(bytes) {
  if (!Number.isFinite(bytes)) {
    return "Tamaño desconocido";
  }

  if (bytes < 1024) {
    return `${bytes} B`;
  }

  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatClock(milliseconds) {
  if (!Number.isFinite(milliseconds) || milliseconds < 0) {
    return "00:00.0";
  }

  const totalSeconds = milliseconds / 1000;
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds - minutes * 60;

  return `${String(minutes).padStart(2, "0")}:${seconds.toFixed(1).padStart(4, "0")}`;
}

function formatReplayStatus(status) {
  const labels = {
    idle: "Sin archivo",
    loading: "Validando CSV",
    ready: "Preparado",
    playing: "Reproduciendo",
    paused: "Pausado",
    finished: "Finalizado",
    error: "Archivo no válido"
  };

  return labels[status] || status;
}

export function DataSourceControls({
  replayState,
  sourceKind = "capture",
  onLoadCsv,
  onPlay,
  onPause,
  onRestart,
  onSpeedChange,
  onSeek,
  onSkip
}) {
  const inputId = useId();
  const [dragging, setDragging] = useState(false);
  const hasFile = replayState.loadedCount > 0;
  const isPlaying = replayState.status === "playing";
  const progress = hasFile && replayState.durationMs > 0
    ? Math.min(100, replayState.currentTimeMs / replayState.durationMs * 100)
    : replayState.status === "finished"
      ? 100
      : 0;

  function handleFileChange(event) {
    const file = event.target.files?.[0];

    if (file) {
      onLoadCsv(file);
    }

    event.target.value = "";
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files?.[0];

    if (file) {
      onLoadCsv(file);
    }
  }

  return (
    <section
      className="source-workbench replay-workbench"
      aria-busy={replayState.loading}
      aria-labelledby="replay-workbench-title"
    >
      {sourceKind === "reference" ? (
        <div className="reference-file-summary">
          <strong id="replay-workbench-title">{replayState.fileName || "Referencia MIT-BIH"}</strong>
          <span>{replayState.loadedCount > 0 ? `${replayState.loadedCount} muestras · MLII · mV · 360 Hz` : "Selecciona una referencia desde los controles superiores"}</span>
        </div>
      ) : <div
        className={`csv-dropzone ${dragging ? "is-dragging" : ""} ${replayState.status === "error" ? "has-error" : ""}`}
        onDragEnter={(event) => {
          event.preventDefault();
          setDragging(true);
        }}
        onDragLeave={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) {
            setDragging(false);
          }
        }}
        onDragOver={(event) => event.preventDefault()}
        onDrop={handleDrop}
      >
        <Icon name="upload" size={22} />
        <div>
          <h2 id="replay-workbench-title">
            {replayState.fileName || "Abrir una captura CSV"}
          </h2>
          <p>
            {replayState.fileName
              ? `${formatBytes(replayState.fileSize)} · ${replayState.loadedCount} muestras válidas`
              : "Arrastra el archivo aquí o selecciónalo desde tu equipo"}
          </p>
        </div>
        <label className="file-button" htmlFor={inputId}>
          Seleccionar CSV
          <input
            className="visually-hidden"
            id={inputId}
            accept=".csv,text/csv"
            type="file"
            onChange={handleFileChange}
          />
        </label>
      </div>}

      <div className="replay-transport">
        <div className="transport-buttons" role="group" aria-label="Controles de reproducción">
          <button
            className="transport-button"
            disabled={!hasFile}
            type="button"
            aria-label="Retroceder 5 segundos"
            onClick={() => onSkip(-5000)}
          >
            <Icon name="back" size={18} />
            <span>5 s</span>
          </button>
          <button
            aria-label={isPlaying
              ? "Pausar reproducción"
              : replayState.status === "paused"
                ? "Reanudar reproducción"
                : "Iniciar reproducción"}
            className="transport-button primary"
            disabled={!hasFile}
            type="button"
            onClick={isPlaying ? onPause : onPlay}
          >
            <Icon name={isPlaying ? "pause" : "play"} size={18} />
            <span>{isPlaying ? "Pausar" : replayState.status === "paused" ? "Reanudar" : "Reproducir"}</span>
          </button>
          <button
            aria-label="Reiniciar replay desde el principio"
            className="transport-button"
            disabled={!hasFile}
            type="button"
            onClick={onRestart}
          >
            <Icon name="refresh" size={18} />
            <span>Reiniciar</span>
          </button>
          <button
            className="transport-button"
            disabled={!hasFile}
            type="button"
            aria-label="Avanzar 5 segundos"
            onClick={() => onSkip(5000)}
          >
            <span>5 s</span>
            <Icon name="forward" size={18} />
          </button>
        </div>

        <div className="replay-timeline">
          <span>{formatClock(replayState.currentTimeMs)}</span>
          <label>
            <span className="visually-hidden">Posición del replay</span>
            <input
              disabled={!hasFile}
              max="100"
              min="0"
              step="0.1"
              type="range"
              value={progress}
              aria-valuetext={`${formatClock(replayState.currentTimeMs)} de ${formatClock(replayState.durationMs)}`}
              onChange={(event) => onSeek(Number(event.target.value))}
            />
          </label>
          <span>{formatClock(replayState.durationMs)}</span>
        </div>

        <div className="replay-speed" role="group" aria-label="Velocidad del replay">
          {SPEED_OPTIONS.map((speed) => (
            <button
              className={replayState.speed === speed ? "is-active" : ""}
              key={speed}
              type="button"
              aria-pressed={replayState.speed === speed}
              onClick={() => onSpeedChange(speed)}
            >
              {speed}×
            </button>
          ))}
        </div>
      </div>

      <div className={`replay-file-details ${hasFile || replayState.status === "error" ? "" : "is-empty"}`}>
        {(hasFile || replayState.status === "error") && (
          <div className="replay-state-line">
            <span className={`status-dot ${replayState.status === "error" ? "offline" : isPlaying ? "replay" : "standby"}`} aria-hidden="true" />
            <strong>{formatReplayStatus(replayState.status)}</strong>
            <span>{replayState.playedCount}/{replayState.loadedCount} muestras</span>
          </div>
        )}

        {hasFile && (
          <dl>
            <div>
              <dt>Filas</dt>
              <dd>{replayState.totalRows}</dd>
            </div>
            <div>
              <dt>Válidas</dt>
              <dd>{replayState.loadedCount}</dd>
            </div>
            <div>
              <dt>Ignoradas</dt>
              <dd>{replayState.ignoredRows}</dd>
            </div>
            <div>
              <dt>Frecuencia temporal</dt>
              <dd>{Number.isFinite(replayState.detectedSamplingRateHz) ? `${replayState.detectedSamplingRateHz.toFixed(1)} Hz` : "No detectada"}</dd>
            </div>
            <div className="recognized-fields">
              <dt>Campos reconocidos</dt>
              <dd>{replayState.recognizedFields.join(", ") || "value"}</dd>
            </div>
          </dl>
        )}

        {replayState.error && <p className="replay-error" role="alert">{replayState.error}</p>}
        {replayState.warnings?.length > 0 && (
          <details className="replay-warnings">
            <summary>{replayState.warnings.length} advertencias de parseo</summary>
            <ul>
              {replayState.warnings.map((warning) => <li key={warning}>{warning}</li>)}
            </ul>
          </details>
        )}
      </div>
    </section>
  );
}
