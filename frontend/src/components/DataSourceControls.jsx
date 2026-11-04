import { useId, useState } from "react";
import { Icon } from "./Icons";

const SPEED_OPTIONS = [0.5, 1, 2];

function formatClock(milliseconds) {
  if (!Number.isFinite(milliseconds) || milliseconds < 0) {
    return "00:00.0";
  }

  const totalTenths = Math.round(milliseconds / 100);
  const minutes = Math.floor(totalTenths / 600);
  const seconds = Math.floor((totalTenths % 600) / 10);
  const tenths = totalTenths % 10;

  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}.${tenths}`;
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
  onSkip,
  onOpenImportDetails
}) {
  const inputId = useId();
  const [dragging, setDragging] = useState(false);
  const hasFile = replayState.loadedCount > 0;
  const isPlaying = replayState.status === "playing";
  const warnings = replayState.warnings || [];
  const hasWarnings = warnings.length > 0 || replayState.ignoredRows > 0;
  const warningSummary = warnings[0] || (replayState.ignoredRows > 0 ? "Hay filas ignoradas durante la importación." : null);
  const shortWarning = /tiempo|temporal|reloj/i.test(warningSummary || "") ? "Tiempo no acreditado" : "Revisar importación";
  const identity = replayState.fileName || (sourceKind === "reference" ? "Referencia MIT-BIH" : "Abrir una captura CSV");
  const fileIdentity = replayState.fileName ? (
    <details className="replay-file-identity">
      <summary aria-label={`Consultar nombre completo: ${identity}`}><strong id="replay-workbench-title">{identity}</strong></summary>
      <p><span>Nombre completo: </span>{identity}</p>
    </details>
  ) : <h2 id="replay-workbench-title">{identity}</h2>;
  const startTimeMs = replayState.startTimeMs ?? 0;
  const progress = hasFile && replayState.durationMs > startTimeMs
    ? Math.max(0,Math.min(100, (replayState.currentTimeMs-startTimeMs) / (replayState.durationMs-startTimeMs) * 100))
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
      className={`source-workbench replay-workbench${hasWarnings && !replayState.error && onOpenImportDetails ? " has-compact-warning" : ""}`}
      aria-busy={replayState.loading}
      aria-labelledby="replay-workbench-title"
    >
      {sourceKind === "reference" ? (
        <div className="reference-file-summary">
          {fileIdentity}
          <span className="replay-source-status">{hasFile ? replayState.endReason === 'demo_range' ? 'Demostración finalizada · el registro continúa' : replayState.status === "finished" && replayState.fragmentLimited ? "Fin del fragmento autorizado · el registro continúa" : formatReplayStatus(replayState.status) : "Selecciona una referencia arriba"}</span>
        </div>
      ) : <div
        className={`csv-dropzone ${hasFile ? "has-file" : ""} ${dragging ? "is-dragging" : ""} ${replayState.status === "error" ? "has-error" : ""}`}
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
          {fileIdentity}
          <p className="replay-source-status">{replayState.fileName
            ? formatReplayStatus(replayState.status)
            : "Arrastra o selecciona un CSV"}</p>
        </div>
        <label className="file-button" htmlFor={inputId} aria-label="Seleccionar CSV" title="Seleccionar CSV">
          CSV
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

        <div className="replay-timeline" aria-label="Tiempo transcurrido de reproducción">
          <span>{formatClock(replayState.currentTimeMs)}</span>
          <label>
            <span className="visually-hidden">Posición del replay · tiempo transcurrido</span>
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

      {(replayState.error || hasWarnings) && <div className="replay-import-notice">
        {replayState.error && <p className="replay-error" role="alert">{replayState.error}</p>}
        {hasWarnings && <p className="replay-warning-summary" role="status">{warningSummary}
          {warnings.length > 1 && <span> Hay {warnings.length - 1} avisos adicionales.</span>}
        </p>}
        {hasWarnings && onOpenImportDetails && <button type="button" className="tool-button" title={warningSummary}
          aria-label={`Ver advertencias: ${warningSummary}`} onClick={onOpenImportDetails}>
          <span className="import-notice-short">{shortWarning}</span><span className="import-notice-full">Ver advertencias</span>
        </button>}
      </div>}
    </section>
  );
}
