import { useEffect, useMemo, useRef } from "react";

const ADC_MIN = 0;
const ADC_MAX = 1023;

function getVisibleSamples(samples, windowSeconds) {
  if (samples.length === 0) {
    return [];
  }

  const latest = samples[samples.length - 1];
  const latestTime = Number.isFinite(latest.time_ms)
    ? latest.time_ms
    : samples.length;

  const minVisibleTime = latestTime - windowSeconds * 1000;

  return samples.filter((sample) => {
    if (!Number.isFinite(sample.time_ms)) {
      return true;
    }

    return sample.time_ms >= minVisibleTime;
  });
}

export function EcgMonitor({ samples, windowSeconds = 10 }) {
  const canvasRef = useRef(null);

  const visibleSamples = useMemo(
    () => getVisibleSamples(samples, windowSeconds),
    [samples, windowSeconds]
  );

  useEffect(() => {
    const canvas = canvasRef.current;

    if (!canvas) {
      return;
    }

    const parent = canvas.parentElement;
    const dpr = window.devicePixelRatio || 1;

    function render() {
      const width = parent.clientWidth;
      const height = parent.clientHeight;

      canvas.width = width * dpr;
      canvas.height = height * dpr;
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;

      const ctx = canvas.getContext("2d");
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      drawMonitor(ctx, width, height, visibleSamples, windowSeconds);
    }

    render();

    const resizeObserver = new ResizeObserver(render);
    resizeObserver.observe(parent);

    return () => resizeObserver.disconnect();
  }, [visibleSamples, windowSeconds]);

  return (
    <div className="ecg-monitor">
      <canvas ref={canvasRef} className="ecg-canvas" />
      {visibleSamples.length === 0 && (
        <div className="ecg-empty-state">
          Esperando muestras ECG en tiempo real...
        </div>
      )}
    </div>
  );
}

function drawMonitor(ctx, width, height, samples, windowSeconds) {
  ctx.clearRect(0, 0, width, height);

  drawBackground(ctx, width, height);
  drawGrid(ctx, width, height);

  if (samples.length < 2) {
    return;
  }

  drawEcgSignal(ctx, width, height, samples, windowSeconds);
}

function drawBackground(ctx, width, height) {
  const gradient = ctx.createLinearGradient(0, 0, 0, height);
  gradient.addColorStop(0, "#07110d");
  gradient.addColorStop(1, "#020504");

  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, width, height);
}

function drawGrid(ctx, width, height) {
  const minorStep = 20;
  const majorStep = minorStep * 5;

  ctx.lineWidth = 1;

  for (let x = 0; x <= width; x += minorStep) {
    ctx.strokeStyle =
      x % majorStep === 0
        ? "rgba(0, 255, 120, 0.16)"
        : "rgba(0, 255, 120, 0.06)";

    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, height);
    ctx.stroke();
  }

  for (let y = 0; y <= height; y += minorStep) {
    ctx.strokeStyle =
      y % majorStep === 0
        ? "rgba(0, 255, 120, 0.16)"
        : "rgba(0, 255, 120, 0.06)";

    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(width, y);
    ctx.stroke();
  }
}

function drawEcgSignal(ctx, width, height, samples, windowSeconds) {
  const latestTime = samples[samples.length - 1].time_ms;
  const startTime = latestTime - windowSeconds * 1000;

  ctx.lineWidth = 2;
  ctx.strokeStyle = "#27ff7a";
  ctx.shadowColor = "rgba(39, 255, 122, 0.55)";
  ctx.shadowBlur = 8;

  ctx.beginPath();

  samples.forEach((sample, index) => {
    const time = Number.isFinite(sample.time_ms)
      ? sample.time_ms
      : startTime + index;

    const x = ((time - startTime) / (windowSeconds * 1000)) * width;
    const normalizedValue = (sample.value - ADC_MIN) / (ADC_MAX - ADC_MIN);
    const y = height - normalizedValue * height;

    if (index === 0) {
      ctx.moveTo(x, y);
    } else {
      ctx.lineTo(x, y);
    }
  });

  ctx.stroke();
  ctx.shadowBlur = 0;
}
