import { useEffect, useRef, useState } from "react";
import { advanceLivePlayout, expectedSampleIntervalMs, isSampleDiscontinuity, latestTimelineStart } from "../lib/ecgStream";
import { traceClockLabel } from "../lib/monitorPresentation.js";
import { resolveEventOverlay } from "../lib/eventPresentation.js";
import { projectSignalArrhythmiaOverlays } from "../lib/arrhythmiaOverlay.js";
import { formatOriginalInterval } from "../lib/inferencePresentation.js";

const EMPTY_CANDIDATES = [];

const ADC_MIN = 0;
const ADC_MAX = 1023;
const MIN_AUTO_RANGE = 80;

const MONITOR_PALETTE_FALLBACK = {
  background: "#061014",
  gridMajor: "rgba(64, 190, 166, 0.16)",
  gridMinor: "rgba(64, 190, 166, 0.05)",
  axis: "rgba(194, 211, 216, 0.7)",
  baseline: "rgba(194, 211, 216, 0.14)",
  signal: "#54e6a5",
  glow: "rgba(84, 230, 165, 0.26)",
  peak: "#f0bf5a",
  candidate: "#ff7e8c"
};

function readMonitorPalette(element) {
  const styles = window.getComputedStyle(element);
  const read = (property, fallback) => styles.getPropertyValue(property).trim() || fallback;

  return {
    background: read("--monitor-background", MONITOR_PALETTE_FALLBACK.background),
    gridMajor: read("--monitor-grid-major", MONITOR_PALETTE_FALLBACK.gridMajor),
    gridMinor: read("--monitor-grid-minor", MONITOR_PALETTE_FALLBACK.gridMinor),
    axis: read("--monitor-axis", MONITOR_PALETTE_FALLBACK.axis),
    baseline: read("--monitor-baseline", MONITOR_PALETTE_FALLBACK.baseline),
    signal: read("--monitor-signal", MONITOR_PALETTE_FALLBACK.signal),
    glow: read("--monitor-glow", MONITOR_PALETTE_FALLBACK.glow),
    peak: read("--monitor-peak", MONITOR_PALETTE_FALLBACK.peak),
    candidate: read("--color-error", MONITOR_PALETTE_FALLBACK.candidate)
  };
}

function resolveSampleTime(sample) {
  // Missing source time is a discontinuity, never an invented 100 ms grid.
  return Number.isFinite(sample?.time_ms) ? sample.time_ms : NaN;
}

function findVisibleStart(samples, latestTime, windowMs) {
  const timelineStart = latestTimelineStart(samples);
  for (let index = samples.length - 1; index >= timelineStart; index -= 1) {
    if (resolveSampleTime(samples[index]) < latestTime - windowMs) {
      return index + 1;
    }
  }

  return timelineStart;
}

function getEmptyState(dataSourceMode, replayState, runtimeState, referenceProfile) {
  if (dataSourceMode === "replay" && referenceProfile) {
    if (replayState?.error) return { title: "No se pudo cargar la referencia", detail: replayState.error, action: "Vuelve a consultar el catálogo de ejemplos." };
    if (replayState?.loading) return { title: "Preparando referencia", detail: "Validando el transporte y la identidad del registro.", action: "Espera a que termine la carga." };
    if (replayState?.loadedCount > 0) return { title: "Referencia preparada", detail: "MLII · mV · 360 Hz · reloj del registro", action: "Pulsa reproducir para iniciar el replay." };
    return { title: "Selecciona una referencia", detail: "Puedes cargar un registro real de desarrollo autorizado o un ejemplo artificial.", action: "Pulsa «Registros reales de desarrollo» en los controles superiores." };
  }
  if (dataSourceMode === "replay") {
    if (replayState?.status === "error") {
      return {
        title: "No se ha podido preparar el CSV",
        detail: replayState.error || "Revisa que exista una columna value con datos numéricos.",
        action: "Selecciona otro archivo o revisa su formato."
      };
    }

    if (replayState?.status === "loading") {
      return {
        title: "Leyendo captura CSV",
        detail: "El archivo se valida localmente antes de entrar en el buffer.",
        action: "Espera a que finalice la carga."
      };
    }

    if (replayState?.loadedCount > 0) {
      return {
        title: replayState.status === "finished" ? "Replay finalizado" : "Captura preparada",
        detail: replayState.status === "finished"
          ? "La captura ha llegado a su última muestra."
          : "El archivo es válido y todavía no hay dos muestras visibles.",
        action: replayState.status === "finished" ? "Reinicia o desplaza el progreso." : "Pulsa reproducir para iniciar el replay."
      };
    }

    return {
      title: "Carga una captura experimental",
      detail: "El replay funciona en el navegador sin dispositivo, MQTT ni WebSocket.",
      action: "Arrastra un CSV al panel inferior o selecciónalo desde tu equipo."
    };
  }

  return {
    title: runtimeState?.label || "Preparando conexión",
    detail: runtimeState?.description || "El visor está preparando el canal de datos.",
    action: runtimeState?.action || "Comprueba el backend si el estado no cambia."
  };
}

export function EcgMonitor({
  visualFilter = false, filterReason = null,
  sampleBufferRef,
  sampleCount,
  lastSample,
  runtimeState,
  colorMode = "dark",
  dataSourceMode = "live",
  referenceProfile = false,
  replayState = null,
  windowSeconds = 8,
  scaleMode = "auto",
  showGrid = true,
  showPeakMarkers = true,
  visualizationPaused = false,
  peaks = [],
  intervals = [],
  eventRevision = null,
  overlaySelection = null,
  onInspectInterval
}) {
  const canvasRef = useRef(null);
  const scheduleDrawRef = useRef(null);
  const frozenSamplesRef = useRef(null);
  const frozenLastSampleRef = useRef(null);
  const frozenPeaksRef = useRef([]);
  const frozenIntervalsRef = useRef([]);
  const frozenEventRevisionRef = useRef(null);
  const playoutClockRef = useRef(null);
  const frozenViewTimeRef = useRef(null);
  const frozenCandidateContextRef = useRef(null);
  const [visibleCandidates, setVisibleCandidates] = useState([]);
  const visibleCandidateSignatureRef = useRef('');
  const [frozenMeta, setFrozenMeta] = useState(null);
  const latestSampleRef = useRef(lastSample);
  const latestSampleCountRef = useRef(sampleCount);
  const latestPeaksRef = useRef(peaks);
  const latestIntervalsRef = useRef(intervals);
  const latestEventRevisionRef = useRef(eventRevision);
  const latestRuntimeStateRef = useRef(runtimeState);
  const configRef = useRef({});
  const freezeActive = dataSourceMode === "live" && visualizationPaused;

  latestSampleRef.current = lastSample;
  latestSampleCountRef.current = sampleCount;
  latestPeaksRef.current = peaks;
  latestIntervalsRef.current = intervals;
  latestEventRevisionRef.current = eventRevision;
  latestRuntimeStateRef.current = runtimeState;

  configRef.current = {
    colorMode,
    referenceProfile,
    replayClock: dataSourceMode === "replay",
    lastSample,
    peaks,
    intervals,
    eventRevision,
    candidateIntervals: overlaySelection?.intervals || EMPTY_CANDIDATES,
    candidateContextKey: overlaySelection?.contextKey ?? null,
    scaleMode,
    showGrid,
    showPeakMarkers,
    windowSeconds,
    livePlayout: dataSourceMode === "live" && !freezeActive
  };

  useEffect(() => {
    if (freezeActive) {
      frozenSamplesRef.current = sampleBufferRef.current.slice();
      frozenLastSampleRef.current = latestSampleRef.current;
      frozenPeaksRef.current = latestPeaksRef.current.map(event => ({ ...event }));
      frozenIntervalsRef.current = latestIntervalsRef.current.map(interval => ({ ...interval }));
      frozenEventRevisionRef.current = latestEventRevisionRef.current;
      frozenViewTimeRef.current = playoutClockRef.current?.timeMs ?? null;
      frozenCandidateContextRef.current = configRef.current.candidateContextKey;
      setFrozenMeta({
        lastSample: latestSampleRef.current,
        sampleCount: latestSampleCountRef.current,
        runtimeState: latestRuntimeStateRef.current
      });
    } else {
      frozenSamplesRef.current = null;
      frozenLastSampleRef.current = null;
      frozenPeaksRef.current = [];
      frozenIntervalsRef.current = [];
      frozenEventRevisionRef.current = null;
      frozenViewTimeRef.current = null;
      frozenCandidateContextRef.current = null;
      setFrozenMeta(null);
    }

    scheduleDrawRef.current?.();
  }, [freezeActive, sampleBufferRef]);

  useEffect(() => {
    const canvas = canvasRef.current;

    if (!canvas) {
      return undefined;
    }

    const surface = canvas.parentElement;
    const context = canvas.getContext("2d");
    let frameId = null;
    let paletteMode = null;
    let palette = null;

    function draw() {
      frameId = null;
      const width = Math.max(1, surface.clientWidth);
      const height = Math.max(1, surface.clientHeight);

      resizeCanvas(canvas, width, height);
      const dpr = window.devicePixelRatio || 1;
      context.setTransform(dpr, 0, 0, dpr, 0, 0);

      const samples = frozenSamplesRef.current || sampleBufferRef.current;
      const config = configRef.current;
      let viewTimeMs = frozenSamplesRef.current ? frozenViewTimeRef.current : null;
      if (config.livePlayout && samples.length > 0) {
        playoutClockRef.current = advanceLivePlayout(
          playoutClockRef.current, samples[samples.length - 1], performance.now()
        );
        viewTimeMs = playoutClockRef.current?.timeMs ?? null;
      } else if (!frozenSamplesRef.current) {
        playoutClockRef.current = null;
      }

      if (!palette || paletteMode !== config.colorMode) {
        palette = readMonitorPalette(surface);
        paletteMode = config.colorMode;
      }

      const projected = drawMonitor(context, width, height, samples, {
        ...config,
        viewTimeMs,
        palette,
        candidateIntervals: !frozenSamplesRef.current || frozenCandidateContextRef.current === config.candidateContextKey
          ? config.candidateIntervals : EMPTY_CANDIDATES,
        peaks: frozenSamplesRef.current
          ? frozenPeaksRef.current
          : config.peaks,
        intervals: frozenSamplesRef.current ? frozenIntervalsRef.current : config.intervals,
        eventRevision: frozenSamplesRef.current ? frozenEventRevisionRef.current : config.eventRevision,
        lastSample: frozenSamplesRef.current
          ? frozenLastSampleRef.current
          : config.lastSample
      });
      // This is only the visible projection of the client's bounded history.
      // Pixels update on canvas; React updates only when visible keys change.
      const visible = [...new Map(projected.map(item => [item.key, item])).values()];
      const signature = JSON.stringify(visible.map(item => [item.key, item.continuesLeft, item.continuesRight]));
      if (signature !== visibleCandidateSignatureRef.current) {
        visibleCandidateSignatureRef.current = signature;
        setVisibleCandidates(visible);
      }
      if (config.livePlayout && playoutClockRef.current &&
          playoutClockRef.current.timeMs < playoutClockRef.current.latestTime) {
        scheduleDraw();
      }
    }

    function scheduleDraw() {
      if (frameId === null) {
        frameId = window.requestAnimationFrame(draw);
      }
    }

    scheduleDrawRef.current = scheduleDraw;
    const resizeObserver = typeof ResizeObserver === "function"
      ? new ResizeObserver(scheduleDraw)
      : null;

    resizeObserver?.observe(surface);
    window.addEventListener("resize", scheduleDraw);
    scheduleDraw();

    return () => {
      scheduleDrawRef.current = null;
      resizeObserver?.disconnect();
      window.removeEventListener("resize", scheduleDraw);

      if (frameId !== null) {
        window.cancelAnimationFrame(frameId);
      }
    };
  }, [sampleBufferRef]);

  useEffect(() => {
    if (!freezeActive) {
      scheduleDrawRef.current?.();
    } else if (sampleCount === 0) {
      frozenSamplesRef.current = [];
      frozenLastSampleRef.current = null;
      frozenPeaksRef.current = [];
      frozenIntervalsRef.current = [];
      setFrozenMeta((previous) => previous
        ? { ...previous, lastSample: null, sampleCount: 0 }
        : previous);
      scheduleDrawRef.current?.();
    }
  }, [freezeActive, lastSample, sampleCount]);

  useEffect(() => {
    scheduleDrawRef.current?.();
  }, [colorMode, referenceProfile, dataSourceMode, scaleMode, showGrid, showPeakMarkers, windowSeconds]);

  useEffect(() => {
    scheduleDrawRef.current?.();
  }, [overlaySelection]);

  useEffect(() => {
    if (!freezeActive) {
      scheduleDrawRef.current?.();
    }
  }, [freezeActive, peaks, intervals, eventRevision]);

  const hasFrozenMeta = freezeActive && frozenMeta;
  const displayedSample = hasFrozenMeta ? frozenMeta.lastSample : lastSample;
  const displayedSampleCount = hasFrozenMeta ? frozenMeta.sampleCount : sampleCount;
  const displayedRuntimeState = hasFrozenMeta ? frozenMeta.runtimeState : runtimeState;
  const currentValue = Number.isFinite(displayedSample?.value)
    ? referenceProfile ? displayedSample.value.toFixed(3) : Math.round(displayedSample.value)
    : "—";
  const emptyState = getEmptyState(dataSourceMode, replayState, displayedRuntimeState, referenceProfile);
  const ariaLabel = displayedSampleCount > 1
    ? `Trazado de señal ECG ${visualFilter ? filterReason || "filtrado visual, derivado" : "RAW"}. Buffer de ${displayedSampleCount} muestras originales. Último valor original ${currentValue} ${referenceProfile ? "mV" : "ADC crudo"}.${freezeActive ? " Trazado y eventos históricos congelados; indicadores actuales." : ""}${showPeakMarkers && !visualFilter ? " Eventos provisionales del detector experimental; los corchetes muestran intervalos entre eventos, no R anatómica validada." : ""}`
    : `${emptyState.title}. ${emptyState.detail}`;

  return (
    <div className="ecg-monitor">
      {freezeActive && (
        <div className="visual-pause-badge" role="status">
          Trazado y eventos históricos · indicadores actuales
        </div>
      )}
      <div className="ecg-monitor-surface">
        <canvas
          ref={canvasRef}
          className="ecg-canvas"
          role="img"
          aria-label={ariaLabel}
        >
          {ariaLabel}
        </canvas>

        {displayedSampleCount < 2 && (
          <div className="ecg-empty-state" role="status">
            <span className={`empty-state-indicator ${displayedRuntimeState?.tone || "standby"}`} aria-hidden="true" />
            <strong>{emptyState.title}</strong>
            <p>{emptyState.detail}</p>
            <small>{emptyState.action}</small>
          </div>
        )}
      </div>
      {visibleCandidates.length > 0 && displayedSampleCount > 1 && <div className="candidate-strip" aria-label="Ventanas candidatas visibles">
        <div className="candidate-actions">{visibleCandidates.map(item => <button type="button" className="candidate-button"
          key={item.key} onClick={() => onInspectInterval?.(item.key)}
          data-start-ms={item.startMs} data-end-ms={item.endMs}
          aria-label={`Ver detalle: Posible AFIB, ${formatOriginalInterval(item.entry.window)}${item.continuesLeft || item.continuesRight ? ', parcialmente visible' : ''}`}>
          <span aria-hidden="true">▧</span> Posible AFIB · {formatOriginalInterval(item.entry.window)}
          {item.continuesLeft || item.continuesRight ? ' · vista parcial' : ''}
        </button>)}</div>
      </div>}
      <div className="signal-plot-caption">
        <span>{visualFilter ? filterReason || "Filtrado visual · derivado" : "RAW"}</span>
        <span>{traceClockLabel({ dataSourceMode, referenceProfile,
          sample: displayedSample || replayState?.previewSample })}</span>
        <span className="grid-calibration-note">
          {showGrid ? "Cuadrícula visual sin calibración clínica" : "Cuadrícula oculta"}
        </span>
      </div>
      {showPeakMarkers && !visualFilter && !referenceProfile && <p className="signal-event-legend">
        Eventos estimados · provisionales · detector experimental. Corchetes: intervalos entre eventos.
        {freezeActive ? " Instantánea histórica congelada." : dataSourceMode === "replay" ? " Tiempos originales de la captura." : ""}
      </p>}
      {overlaySelection && <p className="signal-candidate-legend">Posible AFIB: ventana candidata, no episodio delimitado. Sin resaltado no significa ritmo normal ni análisis realizado.</p>}
    </div>
  );
}

function resizeCanvas(canvas, width, height) {
  const dpr = window.devicePixelRatio || 1;
  const targetWidth = Math.max(1, Math.round(width * dpr));
  const targetHeight = Math.max(1, Math.round(height * dpr));

  if (canvas.width !== targetWidth || canvas.height !== targetHeight) {
    canvas.width = targetWidth;
    canvas.height = targetHeight;
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;
  }
}

function drawMonitor(ctx, width, height, samples, options) {
  const palette = options.palette || MONITOR_PALETTE_FALLBACK;

  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = palette.background;
  ctx.fillRect(0, 0, width, height);

  const plot = {
    x: width < 520 ? 42 : 56,
    y: 10,
    width: Math.max(80, width - (width < 520 ? 58 : 76)),
    height: Math.max(100, height - 40)
  };

  if (samples.length < 2) {
    if (options.showGrid) drawGrid(ctx, plot, palette);
    return [];
  }

  let latestIndex = samples.length - 1;
  while (latestIndex >= 0 && !Number.isFinite(resolveSampleTime(samples[latestIndex]))) latestIndex -= 1;
  if (latestIndex < 0) return [];
  const latestTime = Number.isFinite(options.viewTimeMs)
    ? options.viewTimeMs
    : samples[latestIndex].time_ms;
  const windowMs = options.windowSeconds * 1000;
  const startTime = latestTime - windowMs;
  const startIndex = findVisibleStart(samples, latestTime, windowMs);
  let endIndex = latestIndex + 1;
  while (endIndex > startIndex &&
         (!Number.isFinite(resolveSampleTime(samples[endIndex - 1])) ||
          resolveSampleTime(samples[endIndex - 1]) > latestTime)) {
    endIndex -= 1;
  }
  const range = options.scaleMode === "full"
    ? referenceProfileRange(options.referenceProfile)
    : computeAdaptiveRange(samples, startIndex, endIndex, options.referenceProfile);

  const candidates = projectSignalArrhythmiaOverlays(options.candidateIntervals, {
    samples, startIndex, endIndex, startMs: startTime, endMs: latestTime, x: plot.x, width: plot.width
  });
  // Dedicated label lane keeps both the waveform and event/R-R labels legible.
  if (candidates.length) { plot.y += 28; plot.height = Math.max(60, plot.height - 28); }
  if (options.showGrid) drawGrid(ctx, plot, palette);
  drawCandidateWindows(ctx, plot, candidates, palette);

  drawAxes(ctx, plot, range, options.windowSeconds, palette, options.referenceProfile, options.replayClock ? latestTime : null);
  drawSignal(ctx, plot, samples, startIndex, endIndex, startTime, windowMs, range, palette);

  if (options.showPeakMarkers && options.peaks.length > 0) {
    const overlay = resolveEventOverlay(options.peaks, options.intervals, options.eventRevision);
    drawEventIntervals(ctx, plot, overlay.intervals, startTime, windowMs, palette);
    drawPeakMarkers(ctx, plot, overlay.events, startTime, windowMs, range, palette);
  }
  return candidates;
}

function drawCandidateWindows(ctx, plot, candidates, palette) {
  ctx.save();
  for (const item of candidates) {
    ctx.fillStyle = palette.candidate;
    ctx.globalAlpha = 0.08;
    ctx.fillRect(item.x, plot.y, item.width, plot.height);
    ctx.globalAlpha = 1;
    ctx.strokeStyle = palette.candidate;
    ctx.lineWidth = 1.5;
    ctx.setLineDash([5, 4]);
    drawLine(ctx, item.x, plot.y, item.x + item.width, plot.y);
    drawLine(ctx, item.x, plot.y + plot.height, item.x + item.width, plot.y + plot.height);
    // Clipping is not an episode boundary: open edges and arrows indicate
    // that the original result continues beyond the drawable signal.
    if (!item.continuesLeft) drawLine(ctx, item.x, plot.y, item.x, plot.y + plot.height);
    if (!item.continuesRight) drawLine(ctx, item.x + item.width, plot.y, item.x + item.width, plot.y + plot.height);
    ctx.save();
    ctx.beginPath(); ctx.rect(item.x, 0, item.width, plot.y - 3); ctx.clip();
    ctx.font = '600 12px system-ui, sans-serif';
    ctx.textAlign = 'left';
    ctx.fillText(`${item.continuesLeft ? '‹ ' : ''}Posible AFIB${item.continuesRight ? ' ›' : ''}`, item.x + 5, 23);
    ctx.restore();
  }
  ctx.restore();
}

function drawGrid(ctx, plot, palette) {
  const minor = 16;
  const major = minor * 5;

  ctx.save();
  ctx.lineWidth = 1;

  for (let x = plot.x; x <= plot.x + plot.width; x += minor) {
    ctx.strokeStyle = Math.round(x - plot.x) % major === 0
      ? palette.gridMajor
      : palette.gridMinor;
    drawLine(ctx, x, plot.y, x, plot.y + plot.height);
  }

  for (let y = plot.y; y <= plot.y + plot.height; y += minor) {
    ctx.strokeStyle = Math.round(y - plot.y) % major === 0
      ? palette.gridMajor
      : palette.gridMinor;
    drawLine(ctx, plot.x, y, plot.x + plot.width, y);
  }

  ctx.restore();
}


function referenceProfileRange(referenceProfile) {
  return referenceProfile ? { min: -2, max: 2 } : { min: ADC_MIN, max: ADC_MAX };
}

function drawAxes(ctx, plot, range, windowSeconds, palette, referenceProfile, replayTime) {
  ctx.save();
  ctx.fillStyle = palette.axis;
  ctx.font = "600 12px ui-monospace, SFMono-Regular, Menlo, monospace";
  ctx.textAlign = "right";
  ctx.fillText(referenceProfile ? range.max.toFixed(2) : `${Math.round(range.max)}`, plot.x - 8, plot.y + 4);
  ctx.fillText(referenceProfile ? range.min.toFixed(2) : `${Math.round(range.min)}`, plot.x - 8, plot.y + plot.height);

  ctx.textAlign = "left";
  ctx.fillText(replayTime !== null ? `${(replayTime / 1000 - windowSeconds).toFixed(1)} s` : `−${windowSeconds} s`, plot.x, plot.y + plot.height + 22);
  ctx.textAlign = "center";
  ctx.fillText(replayTime !== null ? `${(replayTime / 1000 - windowSeconds / 2).toFixed(1)} s` : `−${windowSeconds / 2} s`, plot.x + plot.width / 2, plot.y + plot.height + 22);
  ctx.textAlign = "right";
  ctx.fillText(replayTime !== null ? `${(replayTime / 1000).toFixed(1)} s` : "ahora", plot.x + plot.width, plot.y + plot.height + 22);

  ctx.strokeStyle = palette.baseline;
  ctx.setLineDash([5, 7]);
  drawLine(ctx, plot.x, plot.y + plot.height / 2, plot.x + plot.width, plot.y + plot.height / 2);
  ctx.restore();
}

function drawSignal(ctx, plot, samples, startIndex, endIndex, startTime, windowMs, range, palette) {
  let started = false;
  let previousSample = null;
  let latestPoint = null;
  const expectedIntervalMs = expectedSampleIntervalMs(samples);

  ctx.save();
  ctx.beginPath();
  ctx.rect(plot.x, plot.y, plot.width, plot.height);
  ctx.clip();
  ctx.beginPath();

  ctx.fillStyle = palette.signal;
  for (let index = startIndex; index < endIndex; index += 1) {
    const sample = samples[index];

    if (!Number.isFinite(sample?.value) || !Number.isFinite(resolveSampleTime(sample))) {
      previousSample = null;
      continue;
    }

    const time = resolveSampleTime(sample);
    const x = plot.x + ((time - startTime) / windowMs) * plot.width;
    const y = mapValueToY(sample.value, plot, range);

    if (isSampleDiscontinuity(previousSample, sample, expectedIntervalMs)) {
      ctx.moveTo(x, y);
      // Un segmento de una sola muestra sigue visible sin inventar una línea hacia la siguiente.
      ctx.fillRect(x - 1, y - 1, 2, 2);
    } else {
      ctx.lineTo(x, y);
    }

    started = true;
    previousSample = sample;
    latestPoint = { x, y };
  }

  if (started) {
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    // CSS pixels: DPR is already applied by setTransform. No halo that
    // visually thickens high-frequency excursions; sample coordinates stay intact.
    ctx.lineWidth = 1.25;
    ctx.strokeStyle = palette.signal;
    ctx.shadowBlur = 0;
    ctx.stroke();
    ctx.shadowBlur = 0;

    if (latestPoint) {
      ctx.fillStyle = palette.signal;
      ctx.beginPath();
      ctx.arc(latestPoint.x, latestPoint.y, 3, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  ctx.restore();
}

function drawEventIntervals(ctx, plot, intervals, startTime, windowMs, palette) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(plot.x, plot.y, plot.width, plot.height);
  ctx.clip();
  ctx.font = "600 11px system-ui, sans-serif";
  ctx.textAlign = "center";
  for (const interval of intervals) {
    // Both original event IDs must be resolved and visible; no partial measurement.
    if (interval.start.time_ms < startTime || interval.end.time_ms > startTime + windowMs) continue;
    const x1 = plot.x + (interval.start.time_ms - startTime) / windowMs * plot.width;
    const x2 = plot.x + (interval.end.time_ms - startTime) / windowMs * plot.width;
    const y = plot.y + 36;
    ctx.strokeStyle = interval.usable ? palette.peak : palette.axis;
    ctx.fillStyle = interval.usable ? palette.peak : palette.axis;
    ctx.lineWidth = 1;
    ctx.setLineDash(interval.usable ? [] : [4, 4]);
    drawLine(ctx, x1, y - 4, x1, y + 4);
    drawLine(ctx, x1, y, x2, y);
    drawLine(ctx, x2, y - 4, x2, y + 4);
    ctx.setLineDash([]);
    const text = `${Math.round(interval.interval_ms)} ms${interval.usable ? "" : " · fuera de alcance"}`;
    // At dense zoom keep the endpoints; avoid overlapping duration labels.
    if (x2 - x1 >= text.length * 6) ctx.fillText(text, (x1 + x2) / 2, y + 17);
  }
  ctx.restore();
}

function drawPeakMarkers(ctx, plot, peaks, startTime, windowMs, range, palette) {
  ctx.save();
  ctx.beginPath();
  ctx.rect(plot.x, plot.y, plot.width, plot.height);
  ctx.clip();
  ctx.font = "700 12px system-ui, sans-serif";
  ctx.textAlign = "center";

  for (const peak of peaks) {
    if (!Number.isFinite(peak?.time_ms) || !Number.isFinite(peak?.value)) {
      continue;
    }

    if (peak.time_ms < startTime || peak.time_ms > startTime + windowMs) {
      continue;
    }

    const x = plot.x + ((peak.time_ms - startTime) / windowMs) * plot.width;
    const y = mapValueToY(peak.value, plot, range);

    ctx.strokeStyle = palette.peak;
    ctx.fillStyle = palette.peak;
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 4]);
    drawLine(ctx, x, plot.y + 58, x, Math.max(plot.y + 61, y - 7));
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.arc(x, y, 3.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillText(peak.display_label, x, plot.y + 14);
  }

  ctx.restore();
}

function computeAdaptiveRange(samples, startIndex, endIndex, referenceProfile = false) {
  let min = Infinity;
  let max = -Infinity;

  for (let index = startIndex; index < endIndex; index += 1) {
    const value = samples[index]?.value;

    if (Number.isFinite(value) && Number.isFinite(resolveSampleTime(samples[index]))) {
      min = Math.min(min, value);
      max = Math.max(max, value);
    }
  }

  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return referenceProfileRange(referenceProfile);
  }

  const center = (min + max) / 2;
  const halfRange = Math.max((max - min) * 0.68, (referenceProfile ? 0.1 : MIN_AUTO_RANGE) / 2);

  let rangeMin = center - halfRange;
  let rangeMax = center + halfRange;

  if (!referenceProfile && min >= ADC_MIN && max <= ADC_MAX) {
    if (rangeMin < ADC_MIN) {
      rangeMax += ADC_MIN - rangeMin;
      rangeMin = ADC_MIN;
    }

    if (rangeMax > ADC_MAX) {
      rangeMin -= rangeMax - ADC_MAX;
      rangeMax = ADC_MAX;
    }

    rangeMin = Math.max(ADC_MIN, rangeMin);
    rangeMax = Math.min(ADC_MAX, rangeMax);
  }

  return rangeMax > rangeMin
    ? { min: rangeMin, max: rangeMax }
    : { min: min - 1, max: max + 1 };
}

function mapValueToY(value, plot, range) {
  const normalized = (value - range.min) / Math.max(Number.EPSILON, range.max - range.min);
  const clamped = Math.min(1, Math.max(0, normalized));

  return plot.y + plot.height - clamped * plot.height;
}

function drawLine(ctx, startX, startY, endX, endY) {
  ctx.beginPath();
  ctx.moveTo(startX, startY);
  ctx.lineTo(endX, endY);
  ctx.stroke();
}
