import { useEffect, useRef } from "react";

const ADC_MIN = 0;
const ADC_MAX = 1023;
const DEFAULT_SAMPLE_STEP_MS = 100;
const MIN_VISIBLE_RANGE = 90;

const MONITOR_PALETTES = {
  dark: {
    backgroundStops: ["#07100d", "#020504", "#000201"],
    gridMajor: "rgba(41, 255, 126, 0.2)",
    gridMinor: "rgba(41, 255, 126, 0.065)",
    panelSeparator: "rgba(111, 232, 255, 0.18)",
    text: "rgba(236, 255, 245, 0.72)",
    textMuted: "rgba(236, 255, 245, 0.58)",
    axisText: "rgba(236, 255, 245, 0.56)",
    midline: "rgba(236, 255, 245, 0.18)",
    mainSignal: "#35ff86",
    mainGlow: "rgba(53, 255, 134, 0.58)",
    trendSignal: "#63d8ff",
    trendGlow: "rgba(99, 216, 255, 0.42)",
    signalOutline: null,
    trendOutline: null,
    mainLineWidth: 2.35,
    trendLineWidth: 1.6,
    idleTrace: "rgba(53, 255, 134, 0.46)",
    sweep: "rgba(255, 255, 255, 0.18)",
    currentGlow: "rgba(53, 255, 134, 0.45)"
  },
  light: {
    backgroundStops: ["#edf6f1", "#dcece4", "#cde2d7"],
    gridMajor: "rgba(0, 83, 58, 0.28)",
    gridMinor: "rgba(0, 83, 58, 0.1)",
    panelSeparator: "rgba(5, 70, 65, 0.34)",
    text: "rgba(7, 28, 23, 0.9)",
    textMuted: "rgba(24, 57, 48, 0.82)",
    axisText: "rgba(14, 61, 51, 0.84)",
    midline: "rgba(4, 59, 46, 0.26)",
    mainSignal: "#003f2b",
    mainGlow: "rgba(0, 63, 43, 0.26)",
    trendSignal: "#004b75",
    trendGlow: "rgba(0, 75, 117, 0.22)",
    signalOutline: "rgba(244, 255, 249, 0.72)",
    trendOutline: "rgba(244, 251, 255, 0.68)",
    mainLineWidth: 3,
    trendLineWidth: 2,
    idleTrace: "rgba(0, 63, 43, 0.54)",
    sweep: "rgba(10, 36, 28, 0.16)",
    currentGlow: "rgba(0, 95, 57, 0.12)"
  }
};

function getVisibleSamples(samples, windowSeconds) {
  if (samples.length === 0) {
    return [];
  }

  const latest = samples[samples.length - 1];
  const latestTime = Number.isFinite(latest.time_ms)
    ? latest.time_ms
    : samples.length * DEFAULT_SAMPLE_STEP_MS;
  const minVisibleTime = latestTime - windowSeconds * 1000;
  let startIndex = 0;

  for (let index = samples.length - 1; index >= 0; index -= 1) {
    const sampleTime = resolveSampleTime(samples[index], index, samples, latestTime);

    if (sampleTime < minVisibleTime) {
      startIndex = index + 1;
      break;
    }
  }

  return samples.slice(startIndex);
}

function resolveSampleTime(sample, index, samples, latestTime) {
  if (Number.isFinite(sample.time_ms)) {
    return sample.time_ms;
  }

  const distanceFromEnd = samples.length - 1 - index;

  return latestTime - distanceFromEnd * DEFAULT_SAMPLE_STEP_MS;
}

export function EcgMonitor({
  sampleBufferRef,
  sampleCount,
  lastSample,
  connection,
  colorMode = "dark",
  dataSourceMode = "live",
  replayState = null,
  windowSeconds = 8
}) {
  const canvasRef = useRef(null);
  const lastSampleRef = useRef(lastSample);
  const emptyState = getEmptyState(connection, dataSourceMode, replayState);

  useEffect(() => {
    lastSampleRef.current = lastSample;
  }, [lastSample]);

  useEffect(() => {
    const canvas = canvasRef.current;

    if (!canvas) {
      return undefined;
    }

    const parent = canvas.parentElement;
    const context = canvas.getContext("2d");
    let animationFrameId = null;

    function renderFrame(timestamp) {
      const width = parent.clientWidth;
      const height = parent.clientHeight;

      resizeCanvas(canvas, width, height);

      const dpr = window.devicePixelRatio || 1;
      context.setTransform(dpr, 0, 0, dpr, 0, 0);

      const visibleSamples = getVisibleSamples(
        sampleBufferRef.current,
        windowSeconds
      );
      const palette = getMonitorPalette(colorMode);

      drawMonitor(
        context,
        width,
        height,
        visibleSamples,
        windowSeconds,
        lastSampleRef.current,
        timestamp,
        palette
      );

      animationFrameId = window.requestAnimationFrame(renderFrame);
    }

    animationFrameId = window.requestAnimationFrame(renderFrame);

    return () => {
      if (animationFrameId) {
        window.cancelAnimationFrame(animationFrameId);
      }
    };
  }, [colorMode, sampleBufferRef, windowSeconds]);

  return (
    <div className="ecg-monitor" aria-label="Trazado ECG en tiempo real">
      <canvas ref={canvasRef} className="ecg-canvas" />

      <div className="monitor-overlay top-right">
        <span>Ventana</span>
        <strong>{windowSeconds}s</strong>
      </div>

      {sampleCount < 2 && (
        <div className="ecg-empty-state">
          <strong>{emptyState.title}</strong>
          <span>{emptyState.detail}</span>
        </div>
      )}
    </div>
  );
}

function getMonitorPalette(colorMode) {
  return MONITOR_PALETTES[colorMode] || MONITOR_PALETTES.dark;
}

function getEmptyState(connection, dataSourceMode, replayState) {
  if (dataSourceMode === "replay") {
    if (replayState?.status === "error") {
      return {
        title: "CSV no válido",
        detail: replayState.error || "Selecciona una captura CSV con columna value."
      };
    }

    if (replayState?.status === "ready" || replayState?.status === "paused") {
      return {
        title: "Replay CSV listo",
        detail: "Pulsa Play para reproducir la captura en la ventana temporal."
      };
    }

    if (replayState?.status === "finished") {
      return {
        title: "Replay finalizado",
        detail: "Reinicia la captura para volver a visualizarla desde el inicio."
      };
    }

    return {
      title: "Carga una captura CSV",
      detail: "El modo replay no requiere backend, broker MQTT ni dispositivo conectado."
    };
  }

  if (!connection?.websocketConnected) {
    return {
      title: "Backend WebSocket sin conexion",
      detail: "Arranca el backend en el puerto 4000 y recarga el visor."
    };
  }

  if (!connection.mqttConnected) {
    return {
      title: "Backend conectado, MQTT sin señal",
      detail:
        connection.lastMqttError ||
        "Comprueba Mosquitto, la IP del broker, TLS y que el ecg-device publique en el topic esperado."
    };
  }

  return {
    title: "Esperando primeras muestras",
    detail: "El canal está conectado; esperando lecturas de A0 desde el dispositivo ECG."
  };
}

function resizeCanvas(canvas, width, height) {
  const dpr = window.devicePixelRatio || 1;
  const targetWidth = Math.max(1, Math.floor(width * dpr));
  const targetHeight = Math.max(1, Math.floor(height * dpr));

  if (canvas.width !== targetWidth || canvas.height !== targetHeight) {
    canvas.width = targetWidth;
    canvas.height = targetHeight;
    canvas.style.width = `${width}px`;
    canvas.style.height = `${height}px`;
  }
}

function drawMonitor(
  ctx,
  width,
  height,
  samples,
  windowSeconds,
  lastSample,
  timestamp,
  palette
) {
  ctx.clearRect(0, 0, width, height);
  drawBackground(ctx, width, height, palette);
  drawGrid(ctx, width, height, palette);
  drawPanelSeparators(ctx, width, height, palette);
  drawCanvasReadouts(ctx, width, height, samples, lastSample, timestamp, palette);

  if (samples.length < 2) {
    drawIdleTrace(ctx, width, height, timestamp, palette);
    return;
  }

  const latestSample = samples[samples.length - 1];
  const latestTime = Number.isFinite(latestSample.time_ms)
    ? latestSample.time_ms
    : samples.length * DEFAULT_SAMPLE_STEP_MS;
  const startTime = latestTime - windowSeconds * 1000;
  const range = computeAdaptiveRange(samples);
  const mainRect = {
    x: 58,
    y: 56,
    width: Math.max(120, width - 92),
    height: Math.max(170, height * 0.58)
  };
  const trendRect = {
    x: 58,
    y: mainRect.y + mainRect.height + 46,
    width: mainRect.width,
    height: Math.max(72, height - mainRect.height - 140)
  };

  drawAxisLabels(ctx, mainRect, range, "ECG A0", palette);
  drawSignal(ctx, mainRect, samples, startTime, windowSeconds, range, {
    color: palette.mainSignal,
    glow: palette.mainGlow,
    lineWidth: palette.mainLineWidth,
    outline: palette.signalOutline
  });

  drawAxisLabels(ctx, trendRect, { min: ADC_MIN, max: ADC_MAX }, "A0 0-1023", palette);
  drawSignal(ctx, trendRect, samples, startTime, windowSeconds, {
    min: ADC_MIN,
    max: ADC_MAX
  }, {
    color: palette.trendSignal,
    glow: palette.trendGlow,
    lineWidth: palette.trendLineWidth,
    outline: palette.trendOutline
  });

  drawSweep(ctx, mainRect, timestamp, palette);
  drawSweep(ctx, trendRect, timestamp, palette);
}

function drawBackground(ctx, width, height, palette) {
  const gradient = ctx.createLinearGradient(0, 0, 0, height);
  gradient.addColorStop(0, palette.backgroundStops[0]);
  gradient.addColorStop(0.54, palette.backgroundStops[1]);
  gradient.addColorStop(1, palette.backgroundStops[2]);

  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, width, height);
}

function drawGrid(ctx, width, height, palette) {
  const minorStep = 16;
  const majorStep = minorStep * 5;

  ctx.lineWidth = 1;

  for (let x = 0; x <= width; x += minorStep) {
    ctx.strokeStyle =
      x % majorStep === 0
        ? palette.gridMajor
        : palette.gridMinor;
    drawLine(ctx, x, 0, x, height);
  }

  for (let y = 0; y <= height; y += minorStep) {
    ctx.strokeStyle =
      y % majorStep === 0
        ? palette.gridMajor
        : palette.gridMinor;
    drawLine(ctx, 0, y, width, y);
  }
}

function drawPanelSeparators(ctx, width, height, palette) {
  ctx.strokeStyle = palette.panelSeparator;
  ctx.lineWidth = 1;
  drawLine(ctx, 42, 42, width - 22, 42);
  drawLine(ctx, 42, height - 44, width - 22, height - 44);
}

function drawCanvasReadouts(ctx, width, height, samples, lastSample, timestamp, palette) {
  const currentValue = Number.isFinite(lastSample?.value)
    ? Math.round(lastSample.value)
    : "--";
  const sampleIndex = Number.isFinite(lastSample?.sample_index)
    ? lastSample.sample_index
    : "--";
  const blinkAlpha = 0.62 + Math.sin(timestamp / 220) * 0.26;

  ctx.save();
  ctx.font = "700 12px Inter, system-ui, sans-serif";
  ctx.fillStyle = palette.text;
  ctx.fillText("A0", width - 150, height - 22);

  ctx.font = "900 28px Inter, system-ui, sans-serif";
  ctx.fillStyle = palette.mainSignal;
  ctx.shadowColor = palette.currentGlow;
  ctx.shadowBlur = 14;
  ctx.fillText(String(currentValue), width - 96, height - 20);

  ctx.shadowBlur = 0;
  ctx.font = "700 11px Inter, system-ui, sans-serif";
  ctx.fillStyle = palette.textMuted;
  ctx.fillText(`idx ${sampleIndex}`, 18, height - 20);
  ctx.fillText(`${samples.length} muestras visibles`, 18, 28);

  ctx.globalAlpha = blinkAlpha;
  ctx.fillStyle = palette.mainSignal;
  ctx.beginPath();
  ctx.arc(width - 21, 24, 5, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawIdleTrace(ctx, width, height, timestamp, palette) {
  const y = height * 0.52;
  const amplitude = 8;

  ctx.save();
  ctx.strokeStyle = palette.idleTrace;
  ctx.lineWidth = 2;
  ctx.setLineDash([8, 14]);
  ctx.beginPath();

  for (let x = 0; x <= width; x += 8) {
    const offset = Math.sin((x + timestamp / 18) / 34) * amplitude;

    if (x === 0) {
      ctx.moveTo(x, y + offset);
    } else {
      ctx.lineTo(x, y + offset);
    }
  }

  ctx.stroke();
  ctx.restore();
}

function drawAxisLabels(ctx, rect, range, label, palette) {
  ctx.save();
  ctx.font = "800 12px Inter, system-ui, sans-serif";
  ctx.fillStyle = label === "ECG A0" ? palette.mainSignal : palette.trendSignal;
  ctx.fillText(label, 14, rect.y + 16);

  ctx.font = "700 10px Inter, system-ui, sans-serif";
  ctx.fillStyle = palette.axisText;
  ctx.fillText(`${Math.round(range.max)}`, 14, rect.y + 36);
  ctx.fillText(`${Math.round(range.min)}`, 14, rect.y + rect.height - 8);

  ctx.strokeStyle = palette.midline;
  ctx.lineWidth = 1;
  drawLine(ctx, rect.x, rect.y + rect.height / 2, rect.x + rect.width, rect.y + rect.height / 2);
  ctx.restore();
}

function drawSignal(ctx, rect, samples, startTime, windowSeconds, range, style) {
  const durationMs = windowSeconds * 1000;
  const points = samples
    .map((sample, index) => {
      const latestTime = startTime + durationMs;
      const time = resolveSampleTime(sample, index, samples, latestTime);
      const x = rect.x + ((time - startTime) / durationMs) * rect.width;
      const y = mapValueToY(sample.value, rect, range);

      return { x, y };
    })
    .filter((point) => point.x >= rect.x - 4 && point.x <= rect.x + rect.width + 4);

  if (points.length < 2) {
    return;
  }

  ctx.save();
  ctx.beginPath();
  ctx.rect(rect.x, rect.y, rect.width, rect.height);
  ctx.clip();

  ctx.lineJoin = "round";
  ctx.lineCap = "round";

  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);

  for (let index = 1; index < points.length; index += 1) {
    ctx.lineTo(points[index].x, points[index].y);
  }

  if (style.outline) {
    ctx.lineWidth = style.lineWidth + 2.6;
    ctx.strokeStyle = style.outline;
    ctx.shadowBlur = 0;
    ctx.stroke();
  }

  ctx.lineWidth = style.lineWidth;
  ctx.strokeStyle = style.color;
  ctx.shadowColor = style.glow;
  ctx.shadowBlur = 12;
  ctx.stroke();
  ctx.shadowBlur = 0;

  const latestPoint = points[points.length - 1];
  ctx.fillStyle = style.color;
  ctx.beginPath();
  ctx.arc(latestPoint.x, latestPoint.y, 3.5, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawSweep(ctx, rect, timestamp, palette) {
  const sweepProgress = (timestamp % 1800) / 1800;
  const x = rect.x + rect.width * sweepProgress;
  const gradient = ctx.createLinearGradient(x - 18, 0, x + 8, 0);
  gradient.addColorStop(0, "rgba(255, 255, 255, 0)");
  gradient.addColorStop(0.72, palette.sweep);
  gradient.addColorStop(1, "rgba(255, 255, 255, 0)");

  ctx.save();
  ctx.fillStyle = gradient;
  ctx.fillRect(x - 18, rect.y, 26, rect.height);
  ctx.restore();
}

function computeAdaptiveRange(samples) {
  let minValue = Infinity;
  let maxValue = -Infinity;

  for (const sample of samples) {
    if (Number.isFinite(sample.value)) {
      minValue = Math.min(minValue, sample.value);
      maxValue = Math.max(maxValue, sample.value);
    }
  }

  if (!Number.isFinite(minValue) || !Number.isFinite(maxValue)) {
    return { min: ADC_MIN, max: ADC_MAX };
  }

  const center = (minValue + maxValue) / 2;
  const halfRange = Math.max((maxValue - minValue) * 0.72, MIN_VISIBLE_RANGE / 2);

  return {
    min: Math.max(ADC_MIN, center - halfRange),
    max: Math.min(ADC_MAX, center + halfRange)
  };
}

function mapValueToY(value, rect, range) {
  const normalized = (value - range.min) / Math.max(1, range.max - range.min);
  const clamped = Math.min(1, Math.max(0, normalized));

  return rect.y + rect.height - clamped * rect.height;
}

function drawLine(ctx, startX, startY, endX, endY) {
  ctx.beginPath();
  ctx.moveTo(startX, startY);
  ctx.lineTo(endX, endY);
  ctx.stroke();
}
