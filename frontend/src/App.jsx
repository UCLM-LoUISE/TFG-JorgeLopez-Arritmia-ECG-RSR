import { lazy, Suspense, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { AppDialog } from "./components/AppDialog";
import { AppHeader } from "./components/AppHeader";
import { OperationalViewNav } from './components/OperationalViewNav';
import { ReviewWorkspace } from './components/ReviewWorkspace';
import { CaptureControls } from "./components/CaptureControls";
import { InferencePanel } from "./components/InferencePanel";
import { ReplaySourceControls } from "./components/ReplaySourceControls";
import { useInferenceService } from "./hooks/useInferenceService";
import { useExpertCriterion } from './hooks/useExpertCriterion';
import { useAutomaticAnalysis } from './hooks/useAutomaticAnalysis';
import { originalSourceAdvancing } from './lib/automaticAnalysis';
import { ExpertCriterionPanel } from './components/ExpertCriterionPanel';
import { useReferenceReplay } from "./hooks/useReferenceReplay";
import { useMitbihLibrary } from './hooks/useMitbihLibrary';
import { LibraryRhythmPanel } from './components/LibraryRhythmPanel';
import { fetchExample, requestResearchJson } from "./lib/apiConfig";
import { MITBIH_DEMO_CASES, resolveDemoCase } from './lib/mitbihDemoCases';
import { isOwnModelId, recognizedExampleSources } from './lib/inferenceClient';
import { arrhythmiaContextKey, selectArrhythmiaOverlays } from './lib/arrhythmiaOverlay';
import { OWN_V3_ID } from './lib/ownV3Contract';
import { V3_DEFAULT_TEMPORAL_REF, temporalPolicyAllowed } from './lib/v3TemporalPolicy';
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
import { useFcReference } from "./hooks/useFcReference";
import { deriveRuntimeState } from "./lib/ecgStatus";
import "./styles/tokens.css";
import "./styles/app.css";
import './styles/operationalViews.css';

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
  // A visual preference, deliberately absent from all acquisition/session keys.
  const [operationalView, setOperationalView] = useState('monitor');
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
  const [playGeneration, setPlayGeneration] = useState(0);

  const inference = useInferenceService();
  const expertCriterion = useExpertCriterion();
  const temporalPolicyRef = inference.modelId === OWN_V3_ID ? inference.temporalPolicyRef : V3_DEFAULT_TEMPORAL_REF;
  const capture = useEcgCapture();
  const liveStream = useEcgWebSocket({ temporalPolicyRef, enabled: dataSourceMode === "live", onWindow: window => {
    if (dataSourceMode === "live") {
      inference.submitWindow(window);
    }
  }, onReset: reason => { if (dataSourceMode === "live") { inference.reset(reason); void expertCriterion.resetSource(reason); } } });
  const replayStream = useEcgReplay({ temporalPolicyRef, enabled: dataSourceMode === "replay" && replaySource === "capture", onWindow: (window, context) => {
    if (dataSourceMode === "replay" && replaySource === "capture") {
      if (!(isOwnModelId(inference.modelId) && context?.reconstruction)) inference.submitWindow(window);
    }
  }, onReset: reason => { if (dataSourceMode === "replay" && replaySource === "capture") { inference.reset(reason); void expertCriterion.resetSource(reason); } } });
  const libraryActive = dataSourceMode === 'replay' && replaySource === 'reference' && referenceOrigin === 'library';
  const ownModelSelected = isOwnModelId(inference.modelId);
  const libraryStream = useMitbihLibrary({ temporalPolicyRef, enabled: libraryActive,
    onWindow: window => {if(libraryActive && ownModelSelected)inference.submitWindow(window);},
    onExpertWindow: window => { if (libraryActive) expertCriterion.submit(window); },
    onExpertReset: reason => { if (libraryActive) {
      if (reason === 'pause') void expertCriterion.stop('stop');
      else void expertCriterion.resetSource('seek');
    } },
    onReset: reason => {if(libraryActive && ownModelSelected)inference.reset(reason);} });
  const referenceStream = useReferenceReplay({ temporalPolicyRef, enabled: dataSourceMode === "replay" && replaySource === "reference" && referenceOrigin !== 'library', onWindow: window => { if (dataSourceMode === "replay" && replaySource === "reference" && referenceOrigin !== 'library') inference.submitWindow(window); }, onReset: reason => { if (dataSourceMode === "replay" && replaySource === "reference" && referenceOrigin !== 'library') inference.reset(reason); }, onExpired: () => setLoadedExamples(previous => ({ ...previous, reference: null })) });
  const activeReplay = replaySource === "reference" ? referenceOrigin === 'library' ? libraryStream : referenceStream : replayStream;
  const activeStream = dataSourceMode === "live" ? liveStream : activeReplay;
  const activeReplayState = dataSourceMode === "replay" ? activeReplay.replayState : {};
  const libraryCompatible = !!libraryStream.expertSource && libraryActive && libraryStream.expertSource.channel?.name === 'MLII' &&
    libraryStream.expertSource.channel?.lead === 'MLII' && libraryStream.expertSource.channel?.unit === 'mV' && libraryStream.expertSource.ticks_per_second === 360;
  // E5-D decision B: the operative committee is restricted to the original
  // MIT-BIH library. Device adapters remain isolated research infrastructure.
  const activeExpertSource = libraryActive ? libraryStream.expertSource : null;
  const expertCursorTick = libraryActive ? activeReplayState.currentTimeMs * 360 / 1000 : null;
  const expertSourceCompatible = libraryCompatible;
  // Continue invalidating the shared lifecycle even when its card is unmounted.
  // resetSource keeps the exact remote identity until STOP is acknowledged.
  const visibleIdentity = activeExpertSource || activeStream.analyticalState;
  const visibleExpertSourceKey = JSON.stringify([dataSourceMode,
    dataSourceMode === 'replay' ? replaySource : null,
    dataSourceMode === 'replay' && replaySource === 'reference' ? referenceOrigin : null,
    ...['source_ref', 'signal_epoch_id', 'clock_id', 'channel_ref'].map(key => visibleIdentity?.[key] ?? null)]);
  const previousExpertSource = useRef(visibleExpertSourceKey);
  const resetExpertSource = expertCriterion.resetSource, finishExpertCriterion = expertCriterion.finish;
  useLayoutEffect(() => {
    if (previousExpertSource.current !== visibleExpertSourceKey) {
      previousExpertSource.current = visibleExpertSourceKey;
      void resetExpertSource('source_changed');
    }
  }, [visibleExpertSourceKey, resetExpertSource]);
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
      liveBacklog: activeStream.monitorStats.liveBacklog,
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
      activeStream.monitorStats.liveBacklog,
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

    void resetExpertSource('source_changed');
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
    void resetExpertSource('source_changed');
    invalidatePendingSelection();
    inference.reset("source_changed", { clearExample: true });
    setLoadedExamples(previous => ({ ...previous, capture: null }));
    await replayStream.loadCsvFile(file);
  }

  async function handleLoadSavedCapture(session) {
    // Selection identity starts before the API request, not only when Replay
    // eventually receives CSV. It spans fetch, parse/hash and the mode change.
    void resetExpertSource('source_changed');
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
    void resetExpertSource('source_changed');
    invalidatePendingSelection();
    replayStream.pause();
    referenceStream.pause();
    inference.reset("source_changed", { clearExample: true });
    setReplaySource(source);
    setVisualizationPaused(false);
  }

  async function handleLoadExample(id) {
    void resetExpertSource('source_changed');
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
    void resetExpertSource('source_changed');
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
    void resetExpertSource('source_changed');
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
    void resetExpertSource('source_changed');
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
    void resetExpertSource('source_changed');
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
    // Classify only supports acquired after this session starts. Library pages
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
    void expertCriterion.stop('stop');
    if (inference.modelId === OWN_V3_ID) inference.stopOwnSession('replay_paused');
    activeReplay.pause();
  }

  const automaticIdentity = activeExpertSource || analyticalContext;
  const sourceIdentified = ['source_ref', 'signal_epoch_id', 'clock_id', 'execution_id', 'channel_ref']
    .every(key => typeof automaticIdentity?.[key] === 'string' && automaticIdentity[key].length > 0);
  const sourceType = dataSourceMode === 'live' ? 'live' : referenceProfile ? 'annotated_reference' : 'capture_replay';
  const automaticRunKey = JSON.stringify([visibleExpertSourceKey, automaticIdentity?.execution_id,
    dataSourceMode === 'replay' ? playGeneration : null, temporalPolicyRef]);
  const advancing = originalSourceAdvancing({ mode: dataSourceMode, replayStatus: activeReplayState.status,
    connected: activeStream.connection?.websocketPhase === 'connected', hasOriginalInput,
    receivedAt: activeStream.monitorStats.lastReceivedAt, now });
  const sourceFinished = dataSourceMode === 'replay' && activeReplayState.status === 'finished';
  const v3Model = inference.serviceState.capabilities?.models?.find(model => model.id === OWN_V3_ID);
  const v3Eligible = inference.modelId === OWN_V3_ID && sourceIdentified && v3Model?.authorized &&
    temporalPolicyAllowed(v3Model, sourceType, temporalPolicyRef);
  const v3Automatic = useAutomaticAnalysis({
    eligible: v3Eligible, sourceKey: visibleExpertSourceKey, runKey: automaticRunKey,
    ready: inference.serviceState.status === 'ready' && v3Model?.loaded && v3Model?.preparation_state === 'READY',
    advancing, finished: sourceFinished, active: ['ARMED', 'STARTING', 'ACTIVE'].includes(inference.state.v3Session?.status),
    starting: ['ARMED', 'STARTING'].includes(inference.state.v3Session?.status), busy: inference.state.inFlight > 0,
    armed: inference.state.v3Session?.status === 'ARMED',
    stopPending: inference.state.v3StopPending, stopUnconfirmed: inference.state.v3StopUnconfirmed,
    blocked: inference.state.v3StopPending || inference.state.v3StopUnconfirmed,
    error: inference.state.v3Session?.error || inference.ownPreparation?.status === 'ERROR'
  }, { start: handleStartOwnSession, stop: () => inference.stopOwnSession('author_stop'),
    retryStop: inference.retryOwnStop,
    retry: async () => { inference.stopOwnSession('author_retry'); if (!v3Model?.loaded) await inference.loadOwnModel(); } });
  const criterionState = expertCriterion.state;
  const criterionAutomatic = useAutomaticAnalysis({
    eligible: expertSourceCompatible, incompatible: sourceIdentified && !expertSourceCompatible,
    sourceKey: visibleExpertSourceKey, runKey: JSON.stringify([visibleExpertSourceKey, activeExpertSource?.execution_id, playGeneration]),
    prepare: true, ready: ['READY', 'ACTIVE', 'DRAINING'].includes(criterionState),
    advancing, finished: sourceFinished, active: ['STARTING', 'ACTIVE', 'DRAINING'].includes(criterionState),
    starting: criterionState === 'STARTING', busy: expertCriterion.busy && criterionState === 'ACTIVE',
    blocked: ['PREPARING', 'STARTING', 'STOPPING', 'STOP_UNCONFIRMED'].includes(criterionState),
    stopPending: criterionState === 'STOPPING', stopUnconfirmed: criterionState === 'STOP_UNCONFIRMED',
    error: criterionState === 'ERROR'
  }, {
    prepare: () => expertCriterion.prepare(activeExpertSource, expertCursorTick),
    start: () => expertCriterion.start(activeExpertSource, expertCursorTick),
    stop: () => expertCriterion.stop('stop'), retryStop: () => expertCriterion.stop('stop'),
    retry: () => expertCriterion.prepare(activeExpertSource, expertCursorTick, { retry: true })
  });

  const modeContextLabel = dataSourceMode === "live"
    ? "Directo · adquisición"
    : libraryActive ? "Replay · MIT-BIH original" : referenceProfile ? "Replay · referencia MLII" : "Replay · revisión de captura";
  const leadLabel = activeStream.lastSample?.lead && activeStream.lastSample.lead !== "unknown"
    ? activeStream.lastSample.lead
    : "Derivación no confirmada";
  const profileSource = observation?.profileKey || null;
  const captureToken = dataSourceMode === 'replay' && !referenceProfile ? activeReplayState.previewSample : null;
  const rangeSource = dataSourceMode === 'live' ? 'live' : captureToken || (referenceProfile ? 'reference' : 'empty-replay');
  const rangeIdentity = profileSource ?? observation?.sourceKey ?? null;
  const fcRange = useFcReference(rangeSource, rangeIdentity);
  const liveSessionId = liveStream.analyticalState?.device_session_id;
  const sourceIdentityLabel = dataSourceMode === "replay"
    ? activeReplay.replayState.fileName || "Sin archivo seleccionado"
    : liveSessionId
      ? `Sesión ${liveSessionId}`
      : "Dispositivo · sesión aún no identificada";
  const historySourceLabel = libraryActive
    ? libraryStream.record ? `MIT-BIH · Registro ${libraryStream.record.record_id}` : 'MIT-BIH · Sin registro seleccionado'
    : `${dataSourceMode === 'live' ? 'Directo' : 'Replay'} · ${sourceIdentityLabel}`;

  return (
    <div
      ref={appRef}
      data-operational-view={operationalView}
      className={`research-monitor mode-${dataSourceMode} ${colorMode === "light" ? "light-theme" : "dark-theme"} ${presentationMode ? "presentation-mode" : ""}`}
    >
      <AppHeader
        viewNavigation={<OperationalViewNav view={operationalView} onViewChange={setOperationalView} />}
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

          <div className="signal-controls">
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
          </div>

          <EcgMonitor
            liveBacklog={activeStream.monitorStats.liveBacklog}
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
              onPlay={() => {
                setPlayGeneration(value => value + 1);
                if (activeReplayState.status === 'finished') void resetExpertSource('seek');
                activeReplay.play();
                if (['ready', 'paused'].includes(activeReplayState.status)) {
                  void v3Automatic.advance(); void criterionAutomatic.advance();
                }
              }}
              onRestart={() => { void resetExpertSource('seek'); activeReplay.restart(); }}
              onSeek={position => { void resetExpertSource('seek'); activeReplay.seekToPercent(position); }}
              onSkip={offset => { void resetExpertSource('seek'); activeReplay.skipByMs(offset); }}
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

        <ReviewWorkspace visible={operationalView === 'review'} inference={inference}
          criterion={expertCriterion} context={overlayContext} analyticalState={activeStream.analyticalState}
          referenceContext={libraryActive ? libraryStream.referenceContext : null}
          example={activeExample} libraryActive={libraryActive} />

        <StatusPanel
          key={fcRange.sessionRevision}
          libraryActive={libraryActive}
          referenceProfile={referenceProfile}
          presentationContext={fcPresentationContext({ mode: dataSourceMode, referenceProfile, observation,
            analyticalState: activeStream.analyticalState, pulseEstimate })}
          fcReference={fcRange.reference}
          fcReferenceContext={fcRange.context}
          onSaveFcReference={dataSourceMode === 'live' || captureToken ? fcRange.save : undefined}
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
              ? 'own-nafib-multiscale-v2' : 'own-nafib-multiscale-v1')} /> : <InferencePanel compact inference={inference} onLoadComparisonSource={handleLoadComparisonSource} mode={dataSourceMode} sourceKind={replaySource}
            referenceProfile={referenceProfile} historySourceLabel={historySourceLabel} example={activeExample} analyticalState={activeStream.analyticalState}
            cadenceSourceIssue={libraryActive && libraryStream.record && libraryStream.record.channels[libraryStream.channel]?.name !== 'MLII'
              ? 'El análisis cada 5 s requiere el canal MLII. Selecciona ese canal en la biblioteca.' : null}
            overlaySelection={overlaySelection} visibleCandidates={visibleCandidates}
            automation={inference.modelId === OWN_V3_ID ? v3Automatic : null}
            referenceContext={libraryActive ? libraryStream.referenceContext : null} criterionRows={libraryActive ? expertCriterion.rows : []}
            replayState={activeReplayState} sampleCount={activeStream.sampleCount} onStartOwnSession={handleStartOwnSession} />}
          {libraryActive && <ExpertCriterionPanel criterion={expertCriterion} replayStatus={activeReplayState.status}
            automation={criterionAutomatic}
            visibleSourceRef={activeExpertSource?.source_ref || null}
            visibleSourceKey={visibleExpertSourceKey} visibleSourceIdentity={activeExpertSource}
            sourceCompatible={expertSourceCompatible}
            onStart={() => expertCriterion.start(activeExpertSource, expertCursorTick)} />}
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
        expertCriterion={libraryActive ? expertCriterion : null}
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
