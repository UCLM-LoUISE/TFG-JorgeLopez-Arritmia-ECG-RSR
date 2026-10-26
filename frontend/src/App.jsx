import { useEffect, useMemo, useRef, useState } from "react";
import { AppDialog } from "./components/AppDialog";
import { AppHeader } from "./components/AppHeader";
import { CaptureControls } from "./components/CaptureControls";
import { DataSourceControls } from "./components/DataSourceControls";
import { EcgMonitor } from "./components/EcgMonitor";
import { EcgToolbar } from "./components/EcgToolbar";
import { LiveSourceBar } from "./components/LiveSourceBar";
import { StatusPanel } from "./components/StatusPanel";
import { TechnicalPanel } from "./components/TechnicalPanel";
import { useEcgCapture } from "./hooks/useEcgCapture";
import { useEcgReplay } from "./hooks/useEcgReplay";
import { useEcgWebSocket } from "./hooks/useEcgWebSocket";
import { estimateExperimentalPulse } from "./lib/ecgPulse";
import { deriveRuntimeState } from "./lib/ecgStatus";
import "./styles/tokens.css";
import "./styles/app.css";

const DEFAULT_WINDOW_SECONDS = 8;

function App() {
  const appRef = useRef(null);
  const selectionRequestIdRef = useRef(0);
  const mountedRef = useRef(true);
  const [dataSourceMode, setDataSourceMode] = useState("live");
  const [colorMode, setColorMode] = useState("dark");
  const [windowSeconds, setWindowSeconds] = useState(DEFAULT_WINDOW_SECONDS);
  const [scaleMode, setScaleMode] = useState("auto");
  const [showGrid, setShowGrid] = useState(true);
  const [showPeakMarkers, setShowPeakMarkers] = useState(true);
  const [visualizationPaused, setVisualizationPaused] = useState(false);
  const [frozenAnalysisSnapshot, setFrozenAnalysisSnapshot] = useState(null);
  const [presentationMode, setPresentationMode] = useState(false);
  const [captureDialogOpen, setCaptureDialogOpen] = useState(false);
  const [technicalDialogOpen, setTechnicalDialogOpen] = useState(false);
  const [now, setNow] = useState(() => Date.now());

  const capture = useEcgCapture();
  const liveStream = useEcgWebSocket({ enabled: dataSourceMode === "live" });
  const replayStream = useEcgReplay({ enabled: dataSourceMode === "replay" });
  const activeStream = dataSourceMode === "live" ? liveStream : replayStream;
  const invalidateSessionLoad = capture.invalidateSessionLoad;
  const invalidateReplayLoad = replayStream.invalidatePendingLoad;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      selectionRequestIdRef.current += 1;
      invalidateSessionLoad();
      invalidateReplayLoad();
    };
  }, [invalidateSessionLoad, invalidateReplayLoad]);

  useEffect(() => {
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000);

    return () => window.clearInterval(intervalId);
  }, []);

  useEffect(() => {
    const documentRoot = document.documentElement;
    const themeMeta = document.querySelector('meta[name="theme-color"]');
    const isLightMode = colorMode === "light";

    documentRoot.classList.toggle("light-theme", isLightMode);
    documentRoot.classList.toggle("dark-theme", !isLightMode);
    themeMeta?.setAttribute("content", isLightMode ? "#e5ecef" : "#081216");

    return () => {
      documentRoot.classList.remove("light-theme", "dark-theme");
    };
  }, [colorMode]);

  useEffect(() => {
    function handleFullscreenChange() {
      if (!document.fullscreenElement) {
        setPresentationMode(false);
      }
    }

    function handleKeyDown(event) {
      if (event.key === "Escape" && presentationMode && !document.fullscreenElement) {
        setPresentationMode(false);
      }
    }

    document.addEventListener("fullscreenchange", handleFullscreenChange);
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("fullscreenchange", handleFullscreenChange);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [presentationMode]);

  const runtimeState = useMemo(
    () => deriveRuntimeState({
      mode: dataSourceMode,
      connection: activeStream.connection,
      replayState: replayStream.replayState,
      sampleCount: activeStream.sampleCount,
      lastReceivedAt: activeStream.monitorStats.lastReceivedAt,
      now,
      publishIntervalMs: activeStream.monitorStats.publishIntervalMs
    }),
    [
      activeStream.connection,
      activeStream.monitorStats.lastReceivedAt,
      activeStream.monitorStats.publishIntervalMs,
      activeStream.sampleCount,
      dataSourceMode,
      now,
      replayStream.replayState
    ]
  );

  const pulseEstimate = useMemo(
    () => estimateExperimentalPulse(activeStream.sampleBufferRef.current, {
      lookbackMs: Math.max(windowSeconds, 10) * 1000
    }),
    // El buffer se muta in situ; ambos contadores invalidan este análisis de forma intencionada.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    [
      activeStream.monitorStats.receivedCount,
      activeStream.sampleBufferRef,
      activeStream.sampleCount,
      windowSeconds
    ]
  );

  function handleDataSourceModeChange(nextMode) {
    if (nextMode === "replay" && capture.captureState.activeCapture) {
      setCaptureDialogOpen(true);
      return;
    }

    invalidatePendingSelection();
    if (nextMode === "live") {
      replayStream.pause();
    }

    setVisualizationPaused(false);
    setFrozenAnalysisSnapshot(null);
    setDataSourceMode(nextMode);
  }

  function invalidatePendingSelection() {
    selectionRequestIdRef.current += 1;
    capture.invalidateSessionLoad();
    replayStream.invalidatePendingLoad();
    return selectionRequestIdRef.current;
  }

  async function handleLoadLocalCsv(file) {
    if (!file) return;
    invalidatePendingSelection();
    await replayStream.loadCsvFile(file);
  }

  async function handleLoadSavedCapture(session) {
    // Selection identity starts before the API request, not only when Replay
    // eventually receives CSV. It spans fetch, parse/hash and the mode change.
    const requestId = invalidatePendingSelection();
    const isCurrent = () => mountedRef.current && requestId === selectionRequestIdRef.current;
    const loadedCapture = await capture.loadSessionCsv(session);

    if (!loadedCapture || !isCurrent()) {
      return;
    }

    const outcome = await replayStream.loadCsvText(loadedCapture.csvText, loadedCapture.fileName, null, loadedCapture.analyticalDescriptor);
    if (!isCurrent()) return;
    if (!capture.completeSessionLoad(loadedCapture.requestId, outcome)) return;
    setVisualizationPaused(false);
    setFrozenAnalysisSnapshot(null);
    setDataSourceMode("replay");
    setCaptureDialogOpen(false);
  }

  async function togglePresentationMode() {
    if (presentationMode) {
      setPresentationMode(false);

      if (document.fullscreenElement) {
        await document.exitFullscreen?.().catch(() => undefined);
      }

      return;
    }

    setCaptureDialogOpen(false);
    setTechnicalDialogOpen(false);
    setPresentationMode(true);

    if (appRef.current?.requestFullscreen) {
      await appRef.current.requestFullscreen().catch(() => undefined);
    }
  }

  function handleToggleVisualization() {
    if (dataSourceMode !== "live") {
      return;
    }

    if (visualizationPaused) {
      setVisualizationPaused(false);
      setFrozenAnalysisSnapshot(null);
      return;
    }

    if (activeStream.sampleCount < 2) {
      return;
    }

    setFrozenAnalysisSnapshot({
      lastSample: activeStream.lastSample,
      monitorStats: { ...activeStream.monitorStats },
      pulseEstimate,
      now
    });
    setVisualizationPaused(true);
  }

  function handleClearSignal() {
    setVisualizationPaused(false);
    setFrozenAnalysisSnapshot(null);
    activeStream.clearSamples();
  }

  const modeContextLabel = dataSourceMode === "live"
    ? "Directo · adquisición"
    : "Replay CSV · revisión de captura";
  const leadLabel = activeStream.lastSample?.lead && activeStream.lastSample.lead !== "unknown"
    ? activeStream.lastSample.lead
    : "Derivación no confirmada";
  const frozenStatus = visualizationPaused ? frozenAnalysisSnapshot : null;

  return (
    <div
      ref={appRef}
      className={`research-monitor mode-${dataSourceMode} ${colorMode === "light" ? "light-theme" : "dark-theme"} ${presentationMode ? "presentation-mode" : ""}`}
    >
      <AppHeader
        captureActive={Boolean(capture.captureState.activeCapture)}
        colorMode={colorMode}
        mode={dataSourceMode}
        presentationMode={presentationMode}
        runtimeState={runtimeState}
        onModeChange={handleDataSourceModeChange}
        onOpenCaptures={() => setCaptureDialogOpen(true)}
        onOpenTechnical={() => setTechnicalDialogOpen(true)}
        onToggleColorMode={() => setColorMode(colorMode === "light" ? "dark" : "light")}
        onTogglePresentation={togglePresentationMode}
      />

      <main className="monitor-workspace">
        <section className="signal-workspace" aria-labelledby="signal-workspace-title">
          <header className="signal-heading">
            <div>
              <span className="section-eyebrow">{modeContextLabel}</span>
              <h2 id="signal-workspace-title">Señal ECG</h2>
            </div>
            <div className="signal-context" aria-label="Contexto de la señal">
              <span className="context-caution">Uso experimental · no diagnóstico</span>
              <span>ADC crudo · 0–1023 · sin calibrar</span>
              <span>{leadLabel}</span>
            </div>
          </header>

          <EcgToolbar
            dataSourceMode={dataSourceMode}
            freezeAvailable={activeStream.sampleCount > 1}
            scaleMode={scaleMode}
            showGrid={showGrid}
            showPeakMarkers={showPeakMarkers}
            visualizationPaused={visualizationPaused}
            windowSeconds={windowSeconds}
            onClear={handleClearSignal}
            onScaleModeChange={setScaleMode}
            onToggleGrid={() => setShowGrid((visible) => !visible)}
            onTogglePeakMarkers={() => setShowPeakMarkers((visible) => !visible)}
            onToggleVisualization={handleToggleVisualization}
            onWindowChange={setWindowSeconds}
          />

          <EcgMonitor
            colorMode={colorMode}
            dataSourceMode={dataSourceMode}
            lastSample={activeStream.lastSample}
            peaks={pulseEstimate.peaks}
            replayState={replayStream.replayState}
            runtimeState={runtimeState}
            sampleBufferRef={activeStream.sampleBufferRef}
            sampleCount={activeStream.sampleCount}
            scaleMode={scaleMode}
            showGrid={showGrid}
            showPeakMarkers={showPeakMarkers}
            visualizationPaused={dataSourceMode === "live" && visualizationPaused}
            windowSeconds={windowSeconds}
          />

          {dataSourceMode === "replay" ? (
            <DataSourceControls
              replayState={replayStream.replayState}
              onLoadCsv={handleLoadLocalCsv}
              onPause={replayStream.pause}
              onPlay={replayStream.play}
              onRestart={replayStream.restart}
              onSeek={replayStream.seekToPercent}
              onSkip={replayStream.skipByMs}
              onSpeedChange={replayStream.setSpeed}
            />
          ) : (
            <LiveSourceBar
              connection={activeStream.connection}
              monitorStats={activeStream.monitorStats}
            />
          )}
        </section>

        <StatusPanel
          connection={activeStream.connection}
          dataSourceMode={dataSourceMode}
          lastSample={frozenStatus?.lastSample ?? activeStream.lastSample}
          monitorStats={frozenStatus?.monitorStats ?? activeStream.monitorStats}
          now={frozenStatus?.now ?? now}
          pulseEstimate={frozenStatus?.pulseEstimate ?? pulseEstimate}
          replayState={replayStream.replayState}
        />
      </main>

      <AppDialog
        className="capture-dialog"
        eyebrow="Datos locales"
        open={captureDialogOpen}
        title="Capturas experimentales"
        onClose={() => setCaptureDialogOpen(false)}
      >
        <p className="dialog-introduction">
          Usa identificadores anónimos. Las capturas permanecen en el repositorio local y no deben incluir datos personales.
        </p>
        <CaptureControls
          captureState={capture.captureState}
          mode={dataSourceMode}
          onDeleteSession={capture.deleteSession}
          onDeleteSubject={capture.deleteSubject}
          onLoadSavedCapture={handleLoadSavedCapture}
          onRefresh={capture.refreshCaptures}
          onStartCapture={capture.startCapture}
          onStopCapture={capture.stopCapture}
        />
      </AppDialog>

      <TechnicalPanel
        analyticalState={activeStream.analyticalState}
        apiUrl={capture.apiUrl}
        connection={activeStream.connection}
        lastSample={activeStream.lastSample}
        mode={dataSourceMode}
        monitorStats={activeStream.monitorStats}
        open={technicalDialogOpen}
        replayState={replayStream.replayState}
        runtimeState={runtimeState}
        wsUrl={liveStream.wsUrl}
        onClose={() => setTechnicalDialogOpen(false)}
      />

      {capture.captureState.lastAction && !captureDialogOpen && (
        <div className="app-toast" role="status" aria-live="polite">
          <span aria-hidden="true" />
          {capture.captureState.lastAction}
        </div>
      )}
    </div>
  );
}

export default App;
