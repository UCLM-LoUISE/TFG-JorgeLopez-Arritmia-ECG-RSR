import { lazy, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AppDialog } from "./components/AppDialog";
import { AppHeader } from "./components/AppHeader";
import { CaptureControls } from "./components/CaptureControls";
import { InferencePanel } from "./components/InferencePanel";
import { ReplaySourceControls } from "./components/ReplaySourceControls";
import { useInferenceService } from "./hooks/useInferenceService";
import { useExpertCriterion } from './hooks/useExpertCriterion';
import { ExpertCriterionPanel } from './components/ExpertCriterionPanel';
import { expertSourceKey } from './lib/expertCriterion';
import { useReferenceReplay } from "./hooks/useReferenceReplay";
import { useMitbihLibrary } from './hooks/useMitbihLibrary';
import { LibraryRhythmPanel } from './components/LibraryRhythmPanel';
import { fetchExample, requestResearchJson } from "./lib/apiConfig";
import { MITBIH_DEMO_CASES, resolveDemoCase } from './lib/mitbihDemoCases';
import { isOwnModelId, recognizedExampleSources } from './lib/inferenceClient';
import { arrhythmiaContextKey, selectArrhythmiaOverlays } from './lib/arrhythmiaOverlay';
import { OWN_V3_ID } from './lib/ownV3Contract';
import { V3_DEFAULT_TEMPORAL_REF } from './lib/v3TemporalPolicy';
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
import { resolveObservationPulse } from "./lib/signalObservation";
import { fcPresentationContext } from "./lib/fcVisualRetention";
import { deriveRuntimeState } from "./lib/ecgStatus";
import "./styles/tokens.css";
import "./styles/app.css";

const DEFAULT_WINDOW_SECONDS = 8;
const EMPTY_VISUAL_BUFFER = { current: [] };
const CommitteeArchiveDialog = lazy(() => import('./components/CommitteeArchiveDialog').then(module => ({ default: module.CommitteeArchiveDialog })));

function App() {
  const appRef = useRef(null);
  const selectionRequestIdRef = useRef(0);
  const mountedRef = useRef(true);
  const [dataSourceMode, setDataSourceMode] = useState("live");
  const [replaySource, setReplaySource] = useState("capture");
  const [referenceOrigin, setReferenceOrigin] = useState('examples');
  const [loadedExamples, setLoadedExamples] = useState({ capture: null, reference: null });
  const [exampleLoading, setExampleLoading] = useState(false);
  const exampleAbortRef = useRef(null);
  const [colorMode, setColorMode] = useState("dark");
  const [windowSeconds, setWindowSeconds] = useState(DEFAULT_WINDOW_SECONDS);
  const [scaleMode, setScaleMode] = useState("auto");
  const [showGrid, setShowGrid] = useState(true);
  const [showPeakMarkers, setShowPeakMarkers] = useState(true);
  const [visualizationPaused, setVisualizationPaused] = useState(false);
  const [visualFilter, setVisualFilter] = useState(false);
  const [visibleCandidates, setVisibleCandidates] = useState(null);
  const [presentationMode, setPresentationMode] = useState(false);
  const [captureDialogOpen, setCaptureDialogOpen] = useState(false);
  const [technicalDialogOpen, setTechnicalDialogOpen] = useState(false);
  const [committeeArchiveOpen, setCommitteeArchiveOpen] = useState(false);
  const [technicalSection, setTechnicalSection] = useState(null);
  const [now, setNow] = useState(() => Date.now());

  const inference = useInferenceService();
  const expertCriterion = useExpertCriterion();
  const temporalPolicyRef = inference.modelId === OWN_V3_ID ? inference.temporalPolicyRef : V3_DEFAULT_TEMPORAL_REF;
  const capture = useEcgCapture();
  const liveStream = useEcgWebSocket({ temporalPolicyRef, enabled: dataSourceMode === "live", onWindow: window => { if (dataSourceMode === "live") inference.submitWindow(window); }, onReset: reason => { if (dataSourceMode === "live") inference.reset(reason); } });
  const replayStream = useEcgReplay({ temporalPolicyRef, enabled: dataSourceMode === "replay" && replaySource === "capture", onWindow: (window, context) => { if (dataSourceMode === "replay" && replaySource === "capture" &&
    !(isOwnModelId(inference.modelId) && context?.reconstruction)) inference.submitWindow(window); }, onReset: reason => { if (dataSourceMode === "replay" && replaySource === "capture") inference.reset(reason); } });
  const libraryActive = dataSourceMode === 'replay' && replaySource === 'reference' && referenceOrigin === 'library';
  const ownModelSelected = isOwnModelId(inference.modelId);
  const libraryStream = useMitbihLibrary({ temporalPolicyRef, enabled: libraryActive,
    onWindow: window => {if(libraryActive && ownModelSelected)inference.submitWindow(window);},
    onExpertWindow: window => { if (libraryActive) expertCriterion.submit(window); },
    onExpertReset: reason => { if (libraryActive) void expertCriterion.stop(reason === 'pause' ? 'stop' : 'seek'); },
    onReset: reason => {if(libraryActive && ownModelSelected)inference.reset(reason);} });
  const referenceStream = useReferenceReplay({ temporalPolicyRef, enabled: dataSourceMode === "replay" && replaySource === "reference" && referenceOrigin !== 'library', onWindow: window => { if (dataSourceMode === "replay" && replaySource === "reference" && referenceOrigin !== 'library') inference.submitWindow(window); }, onReset: reason => { if (dataSourceMode === "replay" && replaySource === "reference" && referenceOrigin !== 'library') inference.reset(reason); }, onExpired: () => setLoadedExamples(previous => ({ ...previous, reference: null })) });
  const activeReplay = replaySource === "reference" ? referenceOrigin === 'library' ? libraryStream : referenceStream : replayStream;
  const activeStream = dataSourceMode === "live" ? liveStream : activeReplay;
  const activeReplayState = dataSourceMode === "replay" ? activeReplay.replayState : {};
  const activeExpertSource = libraryActive ? libraryStream.expertSource : null;
  const expertSourceBinding = expertSourceKey(activeExpertSource);
  const previousExpertSource = useRef(expertSourceBinding);
  const stopExpertCriterion = expertCriterion.stop, finishExpertCriterion = expertCriterion.finish;
  useEffect(() => {
    if (previousExpertSource.current !== expertSourceBinding) {
      previousExpertSource.current = expertSourceBinding;
      void stopExpertCriterion('source_changed');
    }
  }, [expertSourceBinding, stopExpertCriterion]);
  useEffect(() => {
    if (libraryActive && activeReplayState.status === 'finished') finishExpertCriterion();
  }, [libraryActive, activeReplayState.status, finishExpertCriterion]);
  const referenceProfile = dataSourceMode === "replay" && replaySource === "reference";
  const setInferenceExample = inference.setExample;
  const activeExample = dataSourceMode === "replay" ? loadedExamples[replaySource] : null;
  const finishOwnSession = inference.finishOwnSession;
  useEffect(() => {
    if (inference.modelId === OWN_V3_ID && dataSourceMode === 'replay' && activeReplayState.status === 'finished') finishOwnSession();
  }, [inference.modelId, dataSourceMode, activeReplayState.status, finishOwnSession]);
  const v3Scope = inference.state.v3Session?.session?.scope;
  const analyticalContext = activeStream.analyticalState;
  const resetInference = inference.reset;
  useEffect(() => {
    if (inference.modelId === OWN_V3_ID && v3Scope && analyticalContext?.source_ref &&
      ['source_ref', 'signal_epoch_id', 'clock_id', 'execution_id'].some(key => analyticalContext[key] !== v3Scope[key])) {
      resetInference('source_or_clock_changed');
    }
  }, [inference.modelId, v3Scope, analyticalContext, resetInference]);
  // Restore only the explicitly loaded proof belonging to the selected source.
  // It is not permission to send an arbitrary CSV to the example engine.
  useLayoutEffect(() => {
    setInferenceExample(activeExample);
  }, [activeExample, setInferenceExample]);
  const invalidateSessionLoad = capture.invalidateSessionLoad;
  const invalidateReplayLoad = replayStream.invalidatePendingLoad;

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      selectionRequestIdRef.current += 1;
      invalidateSessionLoad();
      invalidateReplayLoad();
      exampleAbortRef.current?.abort();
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
    themeMeta?.setAttribute("content", isLightMode ? "#edf2f5" : "#081216");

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
    () => { const state = deriveRuntimeState({
      mode: dataSourceMode,
      connection: activeStream.connection,
      replayState: activeReplay.replayState,
      sampleCount: activeStream.sampleCount,
      lastReceivedAt: activeStream.monitorStats.lastReceivedAt,
      now,
      publishIntervalMs: activeStream.monitorStats.publishIntervalMs
    });
      if (!referenceProfile) return state;
      return { ...state, shortLabel: activeReplay.replayState.status === "ready" ? "LISTO" : activeReplay.replayState.status === "idle" ? "SIN FUENTE" : state.shortLabel,
        label: activeReplay.replayState.endReason === 'demo_range' ? 'Demostración finalizada'
          : activeReplay.replayState.status === "finished" && activeReplay.replayState.fragmentLimited ? "Fragmento autorizado finalizado" : activeReplay.replayState.status === "ready" ? "Referencia preparada" : state.label.replace(/captura CSV|captura/g, "referencia"),
        description: activeReplay.replayState.endReason === 'demo_range'
          ? 'Se ha completado el tramo de demostración. El registro original continúa.'
          : activeReplay.replayState.status === "finished" && activeReplay.replayState.fragmentLimited
          ? "Se ha alcanzado el fin del alcance autorizado. El registro original continúa; no se ha alcanzado su final."
          : state.description.replace(/archivo CSV o una captura local/g, "un registro autorizado o un ejemplo de referencia").replace(/CSV/g, "registro").replace(/captura/g, "referencia") };
    },
    [
      activeStream.connection,
      activeStream.monitorStats.lastReceivedAt,
      activeStream.monitorStats.publishIntervalMs,
      activeStream.sampleCount,
      dataSourceMode,
      referenceProfile,
      now,
      activeReplay.replayState
    ]
  );

  const observer = activeStream.analyticalIngestionRef?.current?.observation;
  const overlayContext = activeStream.presentationContext || activeStream.analyticalState;
  const overlayModel = inference.serviceState.capabilities?.models?.find(model => model.id === inference.modelId);
  const overlayBindingKey = arrhythmiaContextKey(overlayContext, overlayModel);
  const artificialSources = useMemo(() => recognizedExampleSources(activeExample), [activeExample]);
  const overlaySelection = useMemo(() => selectArrhythmiaOverlays({
    results: inference.state.results, context: overlayContext, model: overlayModel,
    session: inference.state.v3Session?.session,
    artificial: artificialSources.has(overlayContext?.source_ref)
  // The key contains all identity/model/policy fields used by the selector.
  // Sample counters/frontier updates do not rebuild the retained-result view.
  // oxlint-disable-next-line react-hooks/exhaustive-deps
  }), [inference.state.results, overlayBindingKey, inference.state.v3Session?.session, artificialSources]);
  const observation = typeof observer?.getState === "function" ? observer.getState() : activeStream.observation;
  const hasOriginalInput = Boolean(activeStream.lastSample || activeStream.sampleCount > 0 ||
    activeStream.monitorStats.receivedCount > 0 || observation?.lastSample);
  const pulseEstimate = useMemo(() => referenceProfile
    ? { pulseBpm: null, peaks: [], quality: { sufficient: false, reason: "FC no disponible para este perfil" } }
    : resolveObservationPulse(observation, { hasRaw: hasOriginalInput, estimate: estimateExperimentalPulse }),
    // Observation revision advances only on original ingestion/reset, not canvas controls.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    [referenceProfile, hasOriginalInput, observation?.schema, observation?.inputIssue, observation?.sourceKey, observation?.revision]);

  function handleDataSourceModeChange(nextMode) {
    if (nextMode === dataSourceMode) return;

    if (nextMode === "replay" && capture.captureState.activeCapture) {
      setCaptureDialogOpen(true);
      return;
    }

    invalidatePendingSelection();
    if (nextMode === "live") {
      replayStream.pause();
      referenceStream.pause();
    }

    setVisualizationPaused(false);
    inference.reset("source_changed");
    setDataSourceMode(nextMode);
  }

  function invalidatePendingSelection() {
    selectionRequestIdRef.current += 1;
    capture.invalidateSessionLoad();
    replayStream.invalidatePendingLoad();
    referenceStream.cancelPendingLoad();
    libraryStream.cancelPendingLoad();
    exampleAbortRef.current?.abort();
    setExampleLoading(false);
    return selectionRequestIdRef.current;
  }

  async function handleLoadLocalCsv(file) {
    if (!file) return;
    invalidatePendingSelection();
    inference.reset("source_changed", { clearExample: true });
    setLoadedExamples(previous => ({ ...previous, capture: null }));
    await replayStream.loadCsvFile(file);
  }

  async function handleLoadSavedCapture(session) {
    // Selection identity starts before the API request, not only when Replay
    // eventually receives CSV. It spans fetch, parse/hash and the mode change.
    const requestId = invalidatePendingSelection();
    inference.reset("source_changed", { clearExample: true });
    setLoadedExamples(previous => ({ ...previous, capture: null }));
    const isCurrent = () => mountedRef.current && requestId === selectionRequestIdRef.current;
    const loadedCapture = await capture.loadSessionCsv(session);

    if (!loadedCapture || !isCurrent()) {
      return;
    }

    const outcome = await replayStream.loadCsvText(loadedCapture.csvText, loadedCapture.fileName, null, loadedCapture.analyticalDescriptor);
    if (!isCurrent()) return;
    if (!capture.completeSessionLoad(loadedCapture.requestId, outcome)) return;
    setVisualizationPaused(false);
    setReplaySource("capture");
    setDataSourceMode("replay");
    setCaptureDialogOpen(false);
  }

  function handleReplaySourceChange(source) {
    if (source === replaySource) return;
    invalidatePendingSelection();
    replayStream.pause();
    referenceStream.pause();
    inference.reset("source_changed", { clearExample: true });
    setReplaySource(source);
    setVisualizationPaused(false);
  }

  async function handleLoadExample(id) {
    const requestId = invalidatePendingSelection();
    const isCurrent = () => mountedRef.current && requestId === selectionRequestIdRef.current;
    inference.reset("source_changed", { clearExample: true });
    setReferenceOrigin('examples');
    setLoadedExamples(previous => ({ ...previous, [replaySource]: null }));
    setExampleLoading(true);
    try {
      if (replaySource === "reference") {
        const outcome = await referenceStream.loadExample(id);
        if (!isCurrent()) return { status: "stale" };
        if (outcome.status === "loaded") setLoadedExamples(previous => ({ ...previous, reference: outcome.payload }));
        return outcome;
      }
      const controller = new AbortController();
      exampleAbortRef.current = controller;
      const payload = await fetchExample(id, { signal: controller.signal });
      if (!isCurrent()) return { status: "stale" };
      if (payload.kind !== "capture" || typeof payload.csv !== "string") throw new Error("El ejemplo no corresponde al recorrido CSV.");
      const outcome = await replayStream.loadCsvText(payload.csv, payload.manifest?.label || "Ejemplo artificial ADC", null, payload.descriptor || {});
      if (!isCurrent()) return { status: "stale" };
      if (outcome.status === "loaded") {
        inference.setExample(payload);
        setLoadedExamples(previous => ({ ...previous, capture: payload }));
      }
      return outcome;
    } catch (error) {
      return isCurrent() ? { status: "error", error: error.message } : { status: "stale" };
    } finally { if (isCurrent()) setExampleLoading(false); }
  }

  async function handleLoadDevelopment(record) {
    const requestId = invalidatePendingSelection();
    inference.reset("source_changed", { clearExample: true });
    setReferenceOrigin('examples');
    setLoadedExamples(previous => ({ ...previous, reference: null }));
    setExampleLoading(true);
    try {
      const outcome = await referenceStream.loadDevelopment(record);
      if (!mountedRef.current || requestId !== selectionRequestIdRef.current) return { status: "stale" };
      if (outcome.status === "loaded") setLoadedExamples(previous => ({ ...previous, reference: outcome.payload }));
      return outcome;
    } finally {
      if (mountedRef.current && requestId === selectionRequestIdRef.current) setExampleLoading(false);
    }
  }

  async function handleLoadComparisonSource(payload) {
    if (dataSourceMode !== "replay" || replaySource !== "reference") return { status: "inactive" };
    const requestId = invalidatePendingSelection();
    inference.reset("source_changed", { clearExample: true });
    setReferenceOrigin('examples');
    setLoadedExamples(previous => ({ ...previous, reference: null }));
    setExampleLoading(true);
    try {
      const outcome = await referenceStream.loadPreparedSource(payload);
      if (!mountedRef.current || requestId !== selectionRequestIdRef.current) return { status: "stale" };
      if (outcome.status === "loaded") setLoadedExamples(previous => ({ ...previous, reference: outcome.payload }));
      return outcome;
    } finally { if (mountedRef.current && requestId === selectionRequestIdRef.current) setExampleLoading(false); }
  }

  async function handleLoadLibrary(record, channel) {
    const requestId = invalidatePendingSelection();
    referenceStream.pause();
    inference.reset('source_changed', { clearExample: true });
    setLoadedExamples(previous => ({ ...previous, reference: null }));
    setReferenceOrigin('library');
    setVisualizationPaused(false);
    setVisualFilter(false);
    const outcome = await libraryStream.load(record, channel);
    return mountedRef.current && requestId === selectionRequestIdRef.current ? outcome : { status: 'stale' };
  }

  async function handleLoadDemoCase(caseId) {
    if (dataSourceMode !== 'replay' || replaySource !== 'reference') return { status: 'stale' };
    const requestId = invalidatePendingSelection();
    const controller = new AbortController();
    exampleAbortRef.current = controller;
    const current = () => mountedRef.current && requestId === selectionRequestIdRef.current && !controller.signal.aborted;
    referenceStream.pause();
    inference.reset('source_changed', { clearExample: true });
    setLoadedExamples(previous => ({ ...previous, reference: null }));
    setReferenceOrigin('library');
    setVisualizationPaused(false);
    setVisualFilter(false);
    setExampleLoading(true);
    try {
      const catalog = await requestResearchJson('/api/replay/library/catalog', { signal: controller.signal });
      if (!current()) return { status: 'stale' };
      const { record, channel, range } = resolveDemoCase(catalog, caseId);
      const outcome = await libraryStream.load(record, channel, range);
      if (!current()) return { status: 'stale' };
      return outcome || { status: 'error', error: 'No se ha podido abrir el caso. Comprueba su disponibilidad.' };
    } catch (error) {
      return current() ? { status: 'error', error: error.message } : { status: 'stale' };
    } finally {
      if (current()) setExampleLoading(false);
    }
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
      return;
    }

    if (activeStream.sampleCount < 2) {
      return;
    }

    setVisualizationPaused(true);
  }

  function handleClearSignal() {
    setVisualizationPaused(false);
    activeStream.clearSamples();
  }

  async function handleStartOwnSession() {
    const selection = selectionRequestIdRef.current;
    const endTick = libraryActive ? libraryStream.replayState.inferenceEndTick
      : referenceProfile ? activeExample?.visible_scope?.end_tick
        ?? activeExample?.fragments?.at(-1)?.reader_state?.data_complete_until_tick
        : activeReplayState.inferenceEndTick;
    if (dataSourceMode === 'replay' && !Number.isSafeInteger(endTick)) {
      inference.stopOwnSession('source_scope_unavailable', { error: 'No se puede acreditar el límite de la grabación en su reloj original. Selecciona una captura con tiempos originales válidos.' });
      return false;
    }
    if (dataSourceMode === 'replay' && activeReplayState.status === 'finished') {
      await activeReplay.restart();
      if (!mountedRef.current || selection !== selectionRequestIdRef.current) return false;
    }
    // Classify only supports acquired after this manual start. Library pages
    // may be prefetched, so its playback clock (not the page end) is the gate.
    const prospectiveTick = activeReplayState.status === 'finished' && dataSourceMode === 'replay' ? null
      : libraryActive ? Math.ceil(activeReplayState.currentTimeMs * 360 / 1000)
        : activeStream.analyticalState?.data_complete_until_tick;
    return inference.startOwnSession({ source_type: dataSourceMode === 'live' ? 'live' : referenceProfile ? 'annotated_reference' : 'capture_replay', ...(dataSourceMode === 'live' ? { duration_seconds: 1800 } : { end_tick: endTick }),
      ...(Number.isSafeInteger(prospectiveTick) ? { start_tick: prospectiveTick } : {}),
      source_label: dataSourceMode === 'live' ? 'Directo · sesión delimitada a 30 min'
        : activeReplayState.fileName || 'Grabación archivada' });
  }

  function handlePauseReplay() {
    if (inference.modelId === OWN_V3_ID) inference.stopOwnSession('replay_paused');
    activeReplay.pause();
  }

  const modeContextLabel = dataSourceMode === "live"
    ? "Directo · adquisición"
    : libraryActive ? "Replay · MIT-BIH original" : referenceProfile ? "Replay · referencia MLII" : "Replay · revisión de captura";
  const leadLabel = activeStream.lastSample?.lead && activeStream.lastSample.lead !== "unknown"
    ? activeStream.lastSample.lead
    : "Derivación no confirmada";
  const profileSource = observation?.profileKey || null;
  const sourceIdentityLabel = dataSourceMode === "replay"
    ? activeReplay.replayState.fileName || "Sin archivo seleccionado"
    : activeStream.lastSample?.session_id
      ? `Sesión ${activeStream.lastSample.session_id}`
      : "Dispositivo · sesión aún no identificada";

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
        onOpenTechnical={() => { setTechnicalSection(null); setTechnicalDialogOpen(true); }}
        onToggleColorMode={() => setColorMode(colorMode === "light" ? "dark" : "light")}
        onTogglePresentation={togglePresentationMode}
      />

      <main className="monitor-workspace">
        <section className="signal-workspace" aria-labelledby="signal-workspace-title">
          <header className="signal-heading">
            <div>
              <span className="section-eyebrow">{modeContextLabel}</span>
              <h2 id="signal-workspace-title">Señal ECG</h2>
              <p className="signal-source-label">{sourceIdentityLabel}</p>
            </div>
            <div className="signal-context" aria-label="Contexto de la señal">
              <span className="context-caution">Uso experimental · no diagnóstico</span>
              <span>{referenceProfile ? `${libraryActive ? libraryStream.record?.channels[libraryStream.channel]?.name || 'Sin canal' : 'MLII'} · mV · 360 Hz` : "ADC crudo · 0–1023 · sin calibrar"}</span>
              <span>{referenceProfile ? "Reloj del registro" : leadLabel}</span>
            </div>
          </header>

          {dataSourceMode === "replay" && <ReplaySourceControls sourceKind={replaySource} onSourceChange={handleReplaySourceChange}
            onLoadExample={handleLoadExample} onLoadDevelopment={handleLoadDevelopment} onLoadLibrary={handleLoadLibrary} example={activeExample} loading={exampleLoading} onCancelPendingLoad={invalidatePendingSelection}
            demoCases={MITBIH_DEMO_CASES} onLoadDemoCase={handleLoadDemoCase} />}
          {libraryActive && <p className="library-source-notice">{libraryStream.record ? <>
            {libraryStream.demoRange && <><strong>{libraryStream.demoRange.label}</strong> · Referencia anotada: {MITBIH_DEMO_CASES.find(item => item.id === libraryStream.demoRange.case_id)?.reference} · </>}
            Señal real · Registro {libraryStream.record.record_id} · {libraryStream.record.channels[libraryStream.channel].name} · {libraryStream.record.split}
          </> : 'Biblioteca MIT-BIH · vista no autorizada o sin registro cargado'}</p>}

          <EcgToolbar
            visualFilter={visualFilter}
            onToggleFilter={() => setVisualFilter(value => !value)}
            referenceProfile={referenceProfile}
            dataSourceMode={dataSourceMode}
            freezeAvailable={activeStream.sampleCount > 1}
            scaleMode={scaleMode}
            showGrid={showGrid}
            showPeakMarkers={!referenceProfile && !visualFilter && showPeakMarkers}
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
            overlaySelection={overlaySelection}
            onVisibleCandidatesChange={setVisibleCandidates}
            visualFilter={visualFilter}
            filterReason={visualFilter && !Array.isArray(observation?.filteredBufferRef?.current)
              ? "Filtro no disponible: observación no inicializada. Recarga la página."
              : observation?.filterReason}
            referenceProfile={referenceProfile}
            colorMode={colorMode}
            dataSourceMode={dataSourceMode}
            lastSample={activeStream.lastSample}
            peaks={pulseEstimate.peaks}
            intervals={pulseEstimate.rrIntervals}
            eventRevision={pulseEstimate.revision}
            replayState={activeReplay.replayState}
            runtimeState={runtimeState}
            sampleBufferRef={visualFilter
              ? Array.isArray(observation?.filteredBufferRef?.current) ? observation.filteredBufferRef : EMPTY_VISUAL_BUFFER
              : activeStream.sampleBufferRef}
            sampleCount={activeStream.sampleCount}
            scaleMode={scaleMode}
            showGrid={showGrid}
            showPeakMarkers={!referenceProfile && !visualFilter && showPeakMarkers}
            visualizationPaused={dataSourceMode === "live" && visualizationPaused}
            windowSeconds={windowSeconds}
          />

          {dataSourceMode === "replay" ? (
            <DataSourceControls
              sourceKind={replaySource}
              replayState={activeReplay.replayState}
              onLoadCsv={handleLoadLocalCsv}
              onPause={handlePauseReplay}
              onPlay={activeReplay.play}
              onRestart={activeReplay.restart}
              onSeek={activeReplay.seekToPercent}
              onSkip={activeReplay.skipByMs}
              onSpeedChange={activeReplay.setSpeed}
              onOpenImportDetails={() => { setTechnicalSection("import"); setTechnicalDialogOpen(true); }}
            />
          ) : (
            <LiveSourceBar
              runtimeState={runtimeState}
              connection={activeStream.connection}
              monitorStats={activeStream.monitorStats}
            />
          )}
        </section>

        <StatusPanel
          key={`${dataSourceMode}:${profileSource}`}
          referenceProfile={referenceProfile}
          presentationContext={fcPresentationContext({ mode: dataSourceMode, referenceProfile, observation,
            analyticalState: activeStream.analyticalState, pulseEstimate })}
          sourceLabel={activeReplayState.fileName}
          connection={activeStream.connection}
          dataSourceMode={dataSourceMode}
          lastSample={observation?.lastSample ?? activeStream.lastSample}
          monitorStats={{ ...activeStream.monitorStats, lastReceivedAt: observation?.lastReceivedAt ?? activeStream.monitorStats.lastReceivedAt }}
          now={now}
          pulseEstimate={pulseEstimate}
          replayState={activeReplay.replayState}
        >
          {libraryActive && !ownModelSelected ? <LibraryRhythmPanel stream={libraryStream} onSelectOwn={() => inference.setModelId(
            inference.serviceState.capabilities?.models.some(model=>model.id===OWN_V3_ID && model.authorized) ? OWN_V3_ID
            : inference.serviceState.capabilities?.models.some(model=>model.id==='own-nafib-multiscale-v2' && model.authorized)
              ? 'own-nafib-multiscale-v2' : 'own-nafib-multiscale-v1')} /> : <InferencePanel inference={inference} onLoadComparisonSource={handleLoadComparisonSource} mode={dataSourceMode} sourceKind={replaySource}
            referenceProfile={referenceProfile} example={activeExample} analyticalState={activeStream.analyticalState}
            cadenceSourceIssue={libraryActive && libraryStream.record && libraryStream.record.channels[libraryStream.channel]?.name !== 'MLII'
              ? 'El análisis cada 5 s requiere el canal MLII. Selecciona ese canal en la biblioteca.' : null}
            overlaySelection={overlaySelection} visibleCandidates={visibleCandidates}
            replayState={activeReplayState} sampleCount={activeStream.sampleCount} onStartOwnSession={handleStartOwnSession} />}
          <ExpertCriterionPanel criterion={expertCriterion} replayStatus={activeReplayState.status}
            onStart={() => expertCriterion.start(activeExpertSource, libraryActive ? activeReplayState.currentTimeMs * 360 / 1000 : null)} />
        </StatusPanel>
      </main>

      <Suspense fallback={null}><CommitteeArchiveDialog open={committeeArchiveOpen} onClose={() => setCommitteeArchiveOpen(false)} /></Suspense>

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
        library={libraryActive ? libraryStream : null}
        pulseEstimate={pulseEstimate}
        observation={observation}
        visualFilter={visualFilter}
        initialSection={technicalSection}
        scaleMode={scaleMode}
        windowSeconds={windowSeconds}
        visualizationPaused={visualizationPaused}
        referenceProfile={referenceProfile}
        example={activeExample}
        sourceKind={replaySource}
        sampleCount={activeStream.sampleCount}
        inference={inference}
        onOpenCommitteeArchive={() => { setTechnicalDialogOpen(false); setCommitteeArchiveOpen(true); }}
        analyticalState={activeStream.analyticalState}
        apiUrl={capture.apiUrl}
        connection={activeStream.connection}
        lastSample={activeStream.lastSample}
        mode={dataSourceMode}
        monitorStats={activeStream.monitorStats}
        open={technicalDialogOpen}
        replayState={activeReplayState}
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
