import { useMemo, useState } from "react";
import { CaptureControls } from "./components/CaptureControls";
import { DataSourceControls } from "./components/DataSourceControls";
import { EcgMonitor } from "./components/EcgMonitor";
import { StatusPanel } from "./components/StatusPanel";
import { useEcgCapture } from "./hooks/useEcgCapture";
import { useEcgReplay } from "./hooks/useEcgReplay";
import { useEcgWebSocket } from "./hooks/useEcgWebSocket";
import { estimateExperimentalPulse } from "./lib/ecgPulse";
import "./styles/app.css";

const WINDOW_SECONDS = 8;

const LIVE_SIGNAL_FLOW = [
  "Captación",
  "Entrada A0",
  "Transmisión",
  "Monitor web"
];

const REPLAY_SIGNAL_FLOW = [
  "Captura CSV",
  "Validación",
  "Replay",
  "Monitor web"
];

function getRuntimeState(dataSourceMode, connection, replayState) {
  if (dataSourceMode === "replay") {
    if (replayState.status === "playing") {
      return {
        label: "REPLAY",
        tone: "replay"
      };
    }

    if (replayState.status === "finished") {
      return {
        label: "FIN CSV",
        tone: "standby"
      };
    }

    if (replayState.status === "error") {
      return {
        label: "CSV ERROR",
        tone: "offline"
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
      tone: "offline"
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
    tone: "live"
  };
}

function App() {
  const [dataSourceMode, setDataSourceMode] = useState("live");
  const [colorMode, setColorMode] = useState("dark");
  const capture = useEcgCapture();
  const liveStream = useEcgWebSocket({ enabled: dataSourceMode === "live" });
  const replayStream = useEcgReplay();
  const activeStream = dataSourceMode === "live" ? liveStream : replayStream;
  const isLightMode = colorMode === "light";
  const signalFlow =
    dataSourceMode === "live" ? LIVE_SIGNAL_FLOW : REPLAY_SIGNAL_FLOW;

  const runtimeState = getRuntimeState(
    dataSourceMode,
    activeStream.connection,
    replayStream.replayState
  );
  const modeLabel = dataSourceMode === "live" ? "Directo" : "Replay CSV";
  const pulseEstimate = useMemo(
    () => ({
      ...estimateExperimentalPulse(activeStream.sampleBufferRef.current, {
        lookbackMs: WINDOW_SECONDS * 1000
      }),
      inputMode: dataSourceMode,
      inputSampleCount: activeStream.sampleCount
    }),
    [activeStream.sampleBufferRef, activeStream.sampleCount, dataSourceMode]
  );

  function handleDataSourceModeChange(nextMode) {
    if (nextMode === "replay" && capture.captureState.activeCapture) {
      return;
    }

    if (nextMode === "live") {
      replayStream.pause();
    }

    setDataSourceMode(nextMode);
  }

  async function handleLoadSavedCapture(session) {
    const loadedCapture = await capture.loadSessionCsv(session);

    if (!loadedCapture) {
      return;
    }

    replayStream.loadCsvText(loadedCapture.csvText, loadedCapture.fileName);
    setDataSourceMode("replay");
  }

  return (
    <main className={`app-shell ${isLightMode ? "light-theme" : "dark-theme"}`}>
      <section
        className={`monitor-console ${isLightMode ? "light-mode" : "dark-mode"}`}
        aria-label="Monitor ECG experimental"
      >
        {capture.captureState.lastAction && (
          <div className="app-toast success" role="status" aria-live="polite">
            <span className="toast-dot" />
            <strong>{capture.captureState.lastAction}</strong>
          </div>
        )}

        <header className="console-header">
          <div className="brand-block">
            <span className="eyebrow">TFG ECG Monitor</span>
            <h1>Monitor web de señal ECG experimental</h1>
            <p>
              Visualización académica de señal ECG experimental. La lectura se
              presenta como valor digital A0 en rango 0-1023, sin calibración
              clínica en mV.
            </p>
          </div>

          <div className="header-readouts" aria-label="Estado operativo">
            <div className={`live-badge ${runtimeState.tone}`}>
              <span className="pulse-dot" />
              {runtimeState.label}
            </div>
            <button
              className={`theme-toggle ${isLightMode ? "light" : "dark"}`}
              type="button"
              aria-label={`Cambiar a modo ${isLightMode ? "oscuro" : "claro"}`}
              onClick={() => setColorMode(isLightMode ? "dark" : "light")}
            >
              <span>Modo visual</span>
              <strong>{isLightMode ? "Claro" : "Oscuro"}</strong>
            </button>
            <div className="header-metric">
              <span>Buffer</span>
              <strong>{activeStream.sampleCount}</strong>
            </div>
            <div className="header-metric">
              <span>Ventana</span>
              <strong>{WINDOW_SECONDS}s</strong>
            </div>
          </div>
        </header>

        <div className="system-strip" aria-label="Resumen operativo del sistema">
          <div className="workflow-rail" aria-label="Flujo de señal">
            {signalFlow.map((step, index) => (
              <div className="flow-step" key={step}>
                <span>{step}</span>
                {index < signalFlow.length - 1 && <b aria-hidden="true" />}
              </div>
            ))}
          </div>

          <div className="source-context" aria-label="Contexto de visualización">
            <div className="context-metric">
              <span>Fuente activa</span>
              <strong>{modeLabel}</strong>
            </div>
            <div className="context-metric">
              <span>Canal</span>
              <strong>A0 digital</strong>
            </div>
            <div className="context-metric accent">
              <span>Uso</span>
              <strong>No diagnóstico</strong>
            </div>
          </div>
        </div>

        <DataSourceControls
          mode={dataSourceMode}
          replayState={replayStream.replayState}
          captureActive={Boolean(capture.captureState.activeCapture)}
          onModeChange={handleDataSourceModeChange}
          onLoadCsv={replayStream.loadCsvFile}
          onPlay={replayStream.play}
          onPause={replayStream.pause}
          onRestart={replayStream.restart}
          onSpeedChange={replayStream.setSpeed}
        />

        <CaptureControls
          mode={dataSourceMode}
          captureState={capture.captureState}
          onStartCapture={capture.startCapture}
          onStopCapture={capture.stopCapture}
          onLoadSavedCapture={handleLoadSavedCapture}
          onDeleteSession={capture.deleteSession}
          onDeleteSubject={capture.deleteSubject}
          onRefresh={capture.refreshCaptures}
        />

        <section className="monitor-layout">
          <div className="wave-column">
            <div className="wave-toolbar">
              <div>
                <span className="lead-label">Canal principal</span>
                <strong>ECG experimental / entrada A0</strong>
              </div>
              <div className="toolbar-tags">
                <span>Escala adaptativa</span>
                <span>A0 crudo 0-1023</span>
                <span>{modeLabel}</span>
              </div>
            </div>

            <EcgMonitor
              sampleBufferRef={activeStream.sampleBufferRef}
              sampleCount={activeStream.sampleCount}
              lastSample={activeStream.lastSample}
              connection={activeStream.connection}
              colorMode={colorMode}
              dataSourceMode={dataSourceMode}
              replayState={replayStream.replayState}
              windowSeconds={WINDOW_SECONDS}
            />

            <div className="clinical-disclaimer">
              Prototipo académico sin finalidad diagnóstica. La derivación clínica
              no está confirmada y A0 no está calibrado en mV.
            </div>
          </div>

          <StatusPanel
            connection={activeStream.connection}
            dataSourceMode={dataSourceMode}
            lastSample={activeStream.lastSample}
            monitorStats={activeStream.monitorStats}
            pulseEstimate={pulseEstimate}
            replayState={replayStream.replayState}
            wsUrl={liveStream.wsUrl}
            windowSeconds={WINDOW_SECONDS}
            onClear={activeStream.clearSamples}
          />
        </section>
      </section>
    </main>
  );
}

export default App;
