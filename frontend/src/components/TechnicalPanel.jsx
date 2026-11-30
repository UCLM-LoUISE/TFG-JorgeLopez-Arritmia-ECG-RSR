import { useEffect, useRef } from "react";
import { AppDialog } from "./AppDialog";
import { InferenceTechnicalDetails } from "./InferenceTechnicalDetails";
import { ExpertTechnicalDetails } from "./ExpertCriterionDetails.jsx";
import { LIVE_PLAYOUT_DELAY_MS } from "../lib/ecgStream";
import { formatReplayClock } from "../lib/monitorPresentation.js";
import { eventTimeLabel } from "../lib/eventPresentation.js";

function formatTimestamp(value) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleString("es-ES", { hour: "2-digit", minute: "2-digit", second: "2-digit", day: "2-digit", month: "short" });
}

function TechnicalValues({ rows, empty = "No se han recibido estos datos." }) {
  const present = rows.filter(row => row.value !== undefined && row.value !== null && row.value !== "");
  return present.length ? <dl className="technical-grid">
    {present.map(row => <div className="technical-value" key={row.label}>
      <dt>{row.label}</dt><dd className={row.code ? "technical-code" : undefined}>{row.value}</dd>
    </div>)}
  </dl> : <p className="technical-section-note">{empty}</p>;
}
const measurement = (value, unit) => Number.isFinite(value) ? `${value} ${unit}` : null;

function recentContinuity(stats) {
  if (!Number.isFinite(stats.maxGapMs) || !Number.isFinite(stats.gapCount)) return null;
  if (stats.gapCount === 0) return "Sin saltos detectados";
  return stats.gapCount === 1 ? "1 discontinuidad detectada" : `${stats.gapCount} discontinuidades detectadas`;
}

export function TechnicalPanel({ open, onClose, ...props }) {
  return (
    <AppDialog className="technical-dialog" open={open} title="Información técnica" onClose={onClose}>
      {open && <SignalInformation {...props} />}
    </AppDialog>
  );
}

function SignalInformation({
  pulseEstimate, observation, visualFilter = false, library = null,
  mode, runtimeState, connection, monitorStats, analyticalState, lastSample,
  replayState, wsUrl, apiUrl, referenceProfile = false, example = null, sourceKind = "capture",
  sampleCount = 0, inference, expertCriterion, scaleMode, windowSeconds, visualizationPaused = false, initialSection = null, onOpenCommitteeArchive
}) {
  const isReplay = mode === "replay";
  const libraryLead = library?.record?.channels?.[library.channel]?.name;
  referenceProfile = isReplay && referenceProfile;
  const imported = isReplay && replayState.loadedCount > 0 && ["ready", "playing", "paused", "finished"].includes(replayState.status);
  const referenceMetadata = referenceProfile && imported;
  const referenceExample = referenceMetadata && !library ? example : null;
  const activeExample = referenceProfile ? referenceExample : imported && example?.kind === "capture" ? example : null;
  const contextSample = isReplay ? imported ? lastSample || replayState.previewSample : null : lastSample;
  const field = name => !isReplay || replayState.recognizedFields?.includes(name) ? contextSample?.[name] : null;
  const originalTimeMs = Number.isFinite(contextSample?.source_time_ms) ? contextSample.source_time_ms
    : (referenceProfile || contextSample?.time_source === "recorded") && Number.isFinite(contextSample?.time_ms)
      ? contextSample.time_ms : null;
  const timeProvenance = contextSample?.time_source === "recorded" ? "Registrado en el archivo"
    : contextSample?.time_source === "generated" ? "Generado para visualización; sin marca original"
      : contextSample?.time_source === "adjusted" ? "Ajustado para visualización; la marca original se conserva por separado si existe"
        : referenceProfile && contextSample ? "Reloj original de la referencia"
          : !isReplay && Number.isFinite(contextSample?.time_ms) ? "Marca declarada por el dispositivo"
            : "No acreditada";
  const publicationFieldIncluded = replayState.recognizedFields?.includes("publish_interval_ms");
  const publicationInterval = field("publish_interval_ms") ?? monitorStats.publishIntervalMs;
  const publicationLabel = !isReplay ? "Publicación declarada"
    : publicationFieldIncluded ? "Intervalo de publicación (campo del CSV)" : "Intervalo derivado por el parser";
  const lead = field("lead");
  const declaredLead = lead === "unknown" ? null : lead;
  const artificial = activeExample?.manifest?.artificial === true;
  const sourceLabel = !isReplay ? "Directo"
    : artificial ? "Replay · Ejemplo artificial"
      : library || referenceExample?.manifest?.artificial === false ? "Replay · MIT-BIH"
        : referenceProfile ? "Replay · Referencia" : "Replay · Captura CSV";
  const recordId = referenceMetadata && (library?.record?.record_id || referenceExample?.fragments?.[0]?.signal?.identity?.record_id);
  const sourceIdentity = isReplay ? replayState.fileName : analyticalState?.device_session_id ?? field("session_id");
  const channel = library ? libraryLead : "MLII";
  const warnings = isReplay && !library ? replayState.warnings || [] : [];
  const hasWarnings = warnings.length > 0 || (isReplay && !library && replayState.ignoredRows > 0);
  const referenceRate = replayState.detectedSamplingRateHz ?? contextSample?.acquisition_sampling_rate_hz;
  const signal = referenceProfile
    ? [channel, "mV", measurement(referenceRate, "Hz")].filter(Boolean).join(" · ")
    : `ADC sin calibrar · ${declaredLead || "derivación no confirmada"}`;
  const hasSignal = isReplay ? imported : Boolean(contextSample);
  const continuity = hasSignal ? recentContinuity(monitorStats) : null;
  const sourceRows = [
    { label: isReplay ? recordId ? "Registro" : "Archivo" : "Sesión",
      value: recordId || sourceIdentity },
    { label: "Señal", value: hasSignal ? signal : null },
    { label: "Última recepción", value: isReplay ? null : formatTimestamp(monitorStats.lastReceivedAt) },
    { label: "Continuidad reciente", value: continuity ?? (hasSignal && !referenceProfile ? "Aún no evaluable" : null),
      warning: continuity && monitorStats.gapCount > 0 }
  ];
  const showStatusDetail = isReplay
    ? !imported || (replayState.status === "finished" && (replayState.fragmentLimited || replayState.endReason === "demo_range"))
    : runtimeState.tone !== "live";
  const statusDetail = isReplay && replayState.error ? replayState.error : showStatusDetail ? runtimeState.description : null;
  const importHeadingRef = useRef(null);
  useEffect(() => {
    if (initialSection !== "import") return;
    const frame = requestAnimationFrame(() => {
      importHeadingRef.current?.focus({ preventScroll: true });
      importHeadingRef.current?.scrollIntoView({ block: "start" });
    });
    return () => cancelAnimationFrame(frame);
  }, [initialSection]);

  return (
    <>
      <section className="technical-summary" aria-label="Estado de la señal">
        <span className={`status-dot ${runtimeState.tone}`} aria-hidden="true" />
        <div>
          <p className="technical-mode">{sourceLabel}</p>
          <strong>{runtimeState.label}</strong>
          {statusDetail && <p>{statusDetail}</p>}
        </div>
      </section>
      <dl className="signal-facts">
        {sourceRows.filter(row => row.value != null && row.value !== "").map(row => (
          <div key={row.label}><dt>{row.label}</dt><dd className={row.warning ? "signal-gap" : undefined}>{row.value}</dd></div>
        ))}
      </dl>
      {!isReplay && visualizationPaused && <p className="signal-notice">Trazado congelado. La recepción puede continuar.</p>}
      {hasWarnings && <details className="signal-notice import-notice" key={replayState.fileName}
        open={initialSection === "import" || undefined}>
        <summary id="technical-import-title" ref={importHeadingRef}>Advertencias de importación{warnings.length > 0 && ` (${warnings.length})`}</summary>
        {warnings.length > 0
          ? <ul>{warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul>
          : <p>Filas ignoradas al importar el archivo: {replayState.ignoredRows}.</p>}
      </details>}
      <p className="technical-caveat">Uso experimental · sin finalidad diagnóstica</p>
      <details className="technical-diagnostics" key={JSON.stringify([sourceLabel, sourceIdentity, field("session_id")])}>
        <summary>Diagnóstico técnico</summary>
        <details className="technical-group">
          <summary>Fuente y adquisición</summary>
          {library && <section className="technical-section" aria-labelledby="technical-library-title">
            <h3 id="technical-library-title">Biblioteca MIT-BIH · lectura por páginas</h3>
            <TechnicalValues rows={[
              { label: "Registro", value: library.record?.record_id },
              { label: "Partición", value: library.record?.split },
              { label: "Grupo", value: library.record?.group_id },
              { label: "Canal original", value: libraryLead },
              { label: "Política visual", value: "Desarrollo local · sin caducidad diaria" },
              { label: "Soporte autorizado (ticks)", value: library.record ? `[${library.record.scope.start_tick}, ${library.record.scope.end_tick})` : null },
              { label: "Referencia", value: library.record?.annotations_authorized ? "Autorizada, separada de X" : "Sin permiso" },
              { label: "Peticiones de página", value: library.diagnostics.requests },
              { label: "Páginas en caché (máximo 2)", value: library.diagnostics.cachePages },
              { label: "Muestras retenidas (máximo 7200)", value: library.diagnostics.retained },
              { label: "Inferencia", value: library.demo?.status || "GO de demostración pendiente" }
            ]} />
            <p className="technical-section-note">Reloj e índices del registro original, origen cero. Lectura WFDB del rango solicitado y comprobación de integridad del archivo: no es streaming físico exclusivo de ese rango. El número de muestras del alcance no significa que todas estén cargadas.</p>
          </section>}

          <section className="technical-section" aria-labelledby="technical-source-title">
            <h3 id="technical-source-title">Fuente, sesión y perfil</h3>
            <TechnicalValues rows={[
              { label: "Origen del registro", value: referenceExample?.manifest?.artificial === false ? "MIT-BIH original de desarrollo" : null },
              { label: "Registro", value: referenceExample?.manifest?.artificial === false ? referenceExample.fragments?.[0]?.signal?.identity?.record_id : null },
              { label: "Partición", value: referenceExample?.manifest?.split },
              { label: "Fragmento visible autorizado", value: referenceMetadata && replayState.visibleScope ? `${replayState.visibleScope.start_tick / 360}–${replayState.visibleScope.end_tick / 360} s` : null },
              { label: "Contexto causal separado", value: referenceMetadata && replayState.auxiliaryScope ? `Tick ${replayState.auxiliaryScope.start_tick}; no se dibuja ni se incluye en X` : null },
              { label: "Límite de reproducción", value: referenceMetadata && replayState.fragmentLimited ? "Fragmento autorizado; no es EOF del registro" : null },
              { label: "Modo", value: isReplay ? referenceProfile ? "Replay de referencia" : "Replay CSV" : "Directo" },
              { label: "Fuente", value: referenceMetadata ? channel : field("source") },
              { label: "Derivación", value: referenceMetadata ? channel : declaredLead || "No confirmada" },
              { label: "Unidades", value: referenceProfile ? "mV" : "ADC crudo · sin calibrar" },
              { label: "Dispositivo", value: field("device_id"), code: true },
              { label: "Sesión", value: field("session_id"), code: true },
              { label: "Sujeto declarado", value: field("subject_id"), code: true },
              { label: "Protocolo", value: field("protocol") }
            ]} />
            {!contextSample && <p className="technical-section-note">Identidad de sesión aún no disponible. Seleccionar un archivo no acredita sus metadatos hasta validarlo.</p>}
          </section>

          {isReplay && !library && <section className="technical-section" aria-labelledby="technical-file-title">
            <h3 id="technical-file-title">Archivo e importación</h3>
            <TechnicalValues rows={[
              { label: "Archivo", value: replayState.fileName, code: true },
              { label: "Tamaño del archivo", value: measurement(replayState.fileSize, "bytes") },
              { label: "Filas", value: replayState.totalRows },
              { label: "Muestras válidas", value: replayState.loadedCount },
              { label: "Filas ignoradas", value: replayState.ignoredRows },
              { label: "Muestras reproducidas", value: replayState.playedCount },
              { label: "Frecuencia temporal detectada en el archivo", value: measurement(replayState.detectedSamplingRateHz, "Hz") },
              { label: "Campos reconocidos", value: replayState.recognizedFields?.join(", "), code: true },
              { label: "Columnas originales", value: replayState.headers?.join(", "), code: true },
              { label: "Velocidad de reproducción", value: measurement(replayState.speed, "×") },
              { label: "Tiempo transcurrido de reproducción", value: imported ? formatReplayClock(replayState.currentTimeMs) : null },
              { label: "Fin de reproducción", value: imported ? formatReplayClock(replayState.durationMs) : null }
            ]} />
            <p className="technical-section-note">La frecuencia detectada describe los tiempos del archivo; no es una medición de recepción ni acredita continuidad. El tiempo transcurrido de Replay no sustituye el reloj original.</p>
          </section>}

          <section className="technical-section" aria-labelledby="technical-buffer-title">
            <h3 id="technical-buffer-title">Adquisición y continuidad</h3>
            <TechnicalValues rows={[
              { label: isReplay ? "Muestras entregadas al visor" : "Muestras recibidas", value: monitorStats.receivedCount },
              { label: "Muestras en buffer visual", value: monitorStats.bufferCount },
              { label: "Retiradas del visor por límite", value: monitorStats.droppedCount },
              { label: isReplay ? "Última entrega al visor" : "Última recepción", value: formatTimestamp(monitorStats.lastReceivedAt) },
              { label: "Adquisición nominal declarada", value: measurement(field("acquisition_sampling_rate_hz") ?? monitorStats.acquisitionSamplingRateHz, "Hz") },
              { label: "Cadencia del buffer según marcas de muestra", value: Number.isFinite(monitorStats.effectiveSamplingRateHz) ? `${monitorStats.effectiveSamplingRateHz.toFixed(1)} Hz` : null },
              { label: "Discontinuidades recientes", value: continuity ? monitorStats.gapCount : null },
              { label: "Mayor dt reciente", value: measurement(monitorStats.maxGapMs, "ms") },
              { label: "Mayor dt dispositivo", value: measurement(contextSample?.max_sample_gap_ms, "ms") },
              { label: "Índice de muestra en el visor", value: contextSample?.sample_index },
              { label: "Tiempo original de la muestra", value: measurement(originalTimeMs, "ms") },
              { label: isReplay ? "Tiempo de visualización de la muestra" : "Marca temporal declarada por dispositivo", value: measurement(contextSample?.time_ms, "ms") },
              { label: "Procedencia del tiempo de la muestra", value: timeProvenance },
              { label: "Reloj analítico", value: analyticalState?.clock_id, code: true },
              { label: "Época analítica", value: analyticalState?.signal_epoch_id, code: true }
            ]} />
            <p className="technical-section-note">La cadencia del buffer se calcula con marcas de muestra; no mide frecuencia de recepción por reloj de pared ni demuestra adquisición uniforme. La frecuencia nominal es declarada. Los descartes del buffer visual no indican por sí mismos pérdida de entrada analítica. Las magnitudes ausentes no se han medido o no fueron declaradas.</p>
          </section>

          {!referenceProfile && <section className="technical-section" aria-labelledby="technical-connections-title">
            <h3 id="technical-connections-title">Transporte y conexiones</h3>
            <p className="technical-section-note">{isReplay ? "El visor reproduce el CSV local."
              : "Dispositivo → MQTT/TLS → backend → WebSocket → analítica y visualización."}</p>
            <TechnicalValues rows={[
              { label: "API de capturas y análisis", value: apiUrl, code: true },
              ...(!isReplay ? [
                { label: "URL WebSocket configurada", value: wsUrl, code: true },
                { label: "WebSocket", value: connection.websocketConnected ? "Conectado" : "No conectado" },
                { label: "Fase WS", value: connection.websocketPhase },
                { label: "MQTT", value: connection.mqttConnected ? "Conectado" : "No conectado" },
                { label: "Último MQTT", value: formatTimestamp(connection.lastMqttMessageAt) },
                { label: "Topic MQTT", value: connection.mqttTopic, code: true },
                { label: "Reintentos WS", value: connection.reconnectAttempt }
              ] : []),
              { label: publicationLabel, value: measurement(publicationInterval, "ms") },
              { label: "Overflow acumulado dispositivo", value: monitorStats.deviceDroppedSamples },
              { label: "Máximo envío local dispositivo", value: measurement(contextSample?.max_publish_duration_ms, "ms") }
            ]} />
            {isReplay && Number.isFinite(publicationInterval) && <p className="technical-section-note">{publicationFieldIncluded
              ? "El CSV incluye el campo de publicación; si una fila lo omite, el parser deriva el valor del intervalo entre muestras. Esta metadata no permite distinguir ambas procedencias por fila."
              : "El CSV no incluye un campo de publicación: este valor procede del intervalo entre muestras calculado por el parser."} No es una medición del transporte ni acredita la cadencia real de publicación del dispositivo.</p>}
            {(connection.error || connection.lastMqttError) && !isReplay && <div className="technical-error" role="status">
              <strong>Error técnico reciente</strong><p>{connection.error || connection.lastMqttError}</p>
            </div>}
          </section>}
        </details>
        <details className="technical-group">
          <summary>{referenceProfile ? "Visualización" : "Visualización y frecuencia cardíaca"}</summary>
          <section className="technical-section" aria-labelledby="technical-visualization-title">
            <h3 id="technical-visualization-title">Visualización</h3>
            <TechnicalValues rows={[
              { label: "Escala visual", value: scaleMode === "auto" ? "Automática" : scaleMode === "full" ? referenceProfile ? "Referencia ±2 mV" : "ADC completa 0–1023" : null },
              { label: "Ventana visible", value: measurement(windowSeconds, "s") },
              { label: "Trazado", value: !isReplay && visualizationPaused ? "Congelado: instantánea visual" : "Sin congelación visual" },
              { label: "Retardo visual objetivo (Directo)", value: isReplay ? null : `${LIVE_PLAYOUT_DELAY_MS} ms` }
            ]} />
            <p className="technical-section-note">{!isReplay && "El retardo objetivo corresponde al visor, no a la latencia extremo a extremo. "}La escala y la ventana solo afectan al trazado.</p>
          </section>

          {!referenceProfile && <section className="technical-section" aria-labelledby="technical-fc-title">
            <h3 id="technical-fc-title">FC experimental y filtro visual</h3>
            <TechnicalValues rows={[
              { label: "Algoritmo", value: pulseEstimate?.algorithmVersion, code: true },
              { label: "Revisión de eventos", value: pulseEstimate?.revision },
              { label: "Eventos seleccionados", value: pulseEstimate?.peakCount },
              { label: "Intervalos usados en la FC", value: pulseEstimate?.intervalsUsed },
              { label: "Calidad experimental", value: pulseEstimate?.quality?.reason },
              { label: "Retención FC original", value: observation?.retainedPulse },
              { label: "Representación", value: visualFilter ? "Derivado visual" : "RAW" },
              { label: "Filtro", value: "visual_observed_exp/1.0.0 · tau 5 ms · warmup 25 ms" },
              { label: "Estado del derivado", value: observation?.filterReason || "Disponible" }
            ]} />
            {pulseEstimate?.diagnostics && <details className="event-diagnostics">
              <summary>Diagnóstico de eventos y revisiones</summary>
              <p className="technical-section-note">Aceptado significa seleccionado por el algoritmo, no confirmado clínicamente. Los rechazos no aparecen como eventos válidos en el trazado. Se muestra un extracto acotado del estado.</p>
              {pulseEstimate.diagnostics.scope && <p className="technical-section-note">{pulseEstimate.diagnostics.scope}</p>}
              <TechnicalValues rows={Object.entries(pulseEstimate.diagnostics.counters || {}).slice(0, 12)
                .map(([label, value]) => ({ label, value }))} />
              {pulseEstimate.diagnostics.last_reset_reason && <p className="technical-section-note">Último reinicio: {pulseEstimate.diagnostics.last_reset_reason}</p>}
              <ol className="event-diagnostic-list" aria-label="Últimos eventos diagnosticados">
                {(pulseEstimate.diagnostics.events || []).slice(-8).map((event, index) => <li key={`${event.event_id || 'candidate'}-${index}`}>
                  <strong>{event.status || event.state || 'candidato'}</strong> · {eventTimeLabel(event.t_event ?? event.time_ms)}
                  <small>{event.event_id || 'Sin evento aceptado'} · muestra {event.sample_index ?? '—'}</small>
                  <span>{event.quality_reason || event.reason || 'Sin motivo registrado'}</span>
                </li>)}
              </ol>
              <details><summary>Últimas revisiones registradas</summary>
                <pre className="event-diagnostic-json">{JSON.stringify((pulseEstimate.diagnostics.revisions || []).slice(-4), null, 2)}</pre>
              </details>
            </details>}
            <p className="technical-section-note">El filtro solo modifica el trazado. La estimación utiliza los eventos de la señal original. Los intervalos que sustentan cada lectura están en «Cálculo y actualización de FC».</p>
          </section>}
        </details>
        <details className="technical-group">
          <summary>Análisis y trazabilidad</summary>
          <section className="technical-section" aria-labelledby="technical-analysis-title">
            <h3 id="technical-analysis-title">Ventanas analíticas</h3>
            <TechnicalValues rows={[
              { label: "Intervalos emitidos", value: analyticalState?.windows_emitted },
              { label: "Muestras analíticas retenidas", value: analyticalState?.retained_samples },
              { label: "Estado actual", value: analyticalState?.reason_code, code: true },
              { label: "Última ventana", value: analyticalState?.last_window ? analyticalState.last_window.availability === "ready" ? "Lista para el siguiente componente" : "No disponible" : "Pendiente" },
              { label: "Motivo de la última ventana", value: analyticalState?.last_window?.reason_code, code: true },
              { label: "Incidencias actuales", value: analyticalState?.flags?.join(", "), code: true }
            ]} />
            <p className="technical-section-note">Estos estados describen la construcción de ventanas sobre datos originales. No son predicciones N/AFIB ni confirman compatibilidad con un modelo.</p>
          </section>
          {!library && <details className="technical-section"><summary>Criterio de expertos · alcance</summary>
            <p>Disponible únicamente en la biblioteca MIT-BIH, con canal MLII en mV. La caracterización del dispositivo no acredita la entrada de los cuatro expertos.</p>
            <p>En Directo y Capturas/CSV se conservan la adquisición, la visualización, la FC estimada y el análisis experimental con el ensemble de CNN en fuentes compatibles.</p>
          </details>}
          {expertCriterion && <details className="technical-section"><summary>Criterio de expertos · trazabilidad</summary>
            <p>Último recibo conservado. Consultarlo no ejecuta modelos ni representa necesariamente la fuente visible.</p>
            <ExpertTechnicalDetails row={expertCriterion.rows?.at(-1)} />
            <p className="technical-section-note">Revisión sanitaria pendiente. La explicación de regiones ECG permanece sin habilitar: el control de aleatorización del estudio de atribución no se superó.</p>
          </details>}
          {onOpenCommitteeArchive && <details className="technical-section"><summary>Investigación histórica E5-B</summary>
            <p>Archivo de decisiones anteriores. Consultarlo no analiza la señal activa.</p>
            <button type="button" className="tool-button" onClick={onOpenCommitteeArchive}>Abrir archivo histórico E5-B</button>
          </details>}

          {inference && !library && <InferenceTechnicalDetails inference={inference} mode={mode} sourceKind={sourceKind}
            referenceProfile={referenceProfile} example={activeExample} analyticalState={analyticalState}
            replayState={replayState} sampleCount={sampleCount} />}
        </details>
      </details>
    </>
  );
}
