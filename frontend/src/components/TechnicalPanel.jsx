import { useEffect, useRef } from "react";
import { AppDialog } from "./AppDialog";
import { InferenceTechnicalDetails } from "./InferenceTechnicalDetails";
import { ExpertTechnicalDetails } from "./ExpertCriterionDetails.jsx";
import { LIVE_PLAYOUT_DELAY_MS } from "../lib/ecgStream";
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

export function TechnicalPanel({
  pulseEstimate, observation, visualFilter = false, library = null,
  open, onClose, mode, runtimeState, connection, monitorStats, analyticalState, lastSample,
  replayState, wsUrl, apiUrl, referenceProfile = false, example = null, sourceKind = "capture",
  sampleCount = 0, inference, expertCriterion, scaleMode, windowSeconds, visualizationPaused = false, initialSection = null, onOpenCommitteeArchive
}) {
  const isReplay = mode === "replay";
  const libraryLead = library?.record?.channels[library.channel]?.name;
  referenceProfile = isReplay && referenceProfile;
  const imported = isReplay && replayState.loadedCount > 0 && ["ready", "playing", "paused", "finished"].includes(replayState.status);
  const referenceMetadata = referenceProfile && imported;
  const referenceExample = referenceMetadata ? example : null;
  const activeExample = isReplay && (referenceProfile ? imported : example?.kind === "capture") ? example : null;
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
  const importHeadingRef = useRef(null);
  useEffect(() => {
    if (!open || initialSection !== "import") return;
    const frame = requestAnimationFrame(() => {
      importHeadingRef.current?.focus({ preventScroll: true });
      importHeadingRef.current?.scrollIntoView({ block: "start" });
    });
    return () => cancelAnimationFrame(frame);
  }, [open, initialSection]);

  return (
    <AppDialog className="technical-dialog" eyebrow="Inspección del sistema" open={open}
      title="Información técnica" onClose={onClose}>
      <section className="technical-summary" aria-label="Resumen técnico">
        <span className={`status-dot ${runtimeState.tone}`} aria-hidden="true" />
        <div><strong>{runtimeState.label}</strong><p>{runtimeState.description}</p></div>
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
          { label: "Fuente", value: library ? libraryLead || "Sin canal" : referenceProfile ? "MLII" : contextSample?.source || "A0" },
          { label: "Derivación", value: library ? libraryLead || "Sin canal" : referenceProfile ? "MLII" : contextSample?.lead && contextSample.lead !== "unknown" ? contextSample.lead : "No confirmada" },
          { label: "Unidades", value: referenceProfile ? "mV" : "ADC crudo · sin calibrar" },
          { label: "Dispositivo", value: field("device_id"), code: true },
          { label: "Sesión", value: field("session_id"), code: true },
          { label: "Sujeto declarado", value: field("subject_id"), code: true },
          { label: "Protocolo", value: field("protocol") }
        ]} />
        {!contextSample && <p className="technical-section-note">Identidad de sesión aún no disponible. Seleccionar un archivo no acredita sus metadatos hasta validarlo.</p>}
      </section>

      {isReplay && <section className="technical-section" aria-labelledby="technical-import-title">
        <h3 id="technical-import-title" ref={importHeadingRef} tabIndex={-1}>Archivo e importación</h3>
        <TechnicalValues rows={[
          { label: "Archivo", value: replayState.fileName, code: true },
          { label: "Estado de Replay", value: replayState.status },
          { label: "Tamaño del archivo", value: measurement(replayState.fileSize, "bytes") },
          { label: "Filas", value: replayState.totalRows },
          { label: library ? "Muestras del alcance autorizado" : "Muestras válidas", value: replayState.loadedCount },
          { label: "Filas ignoradas", value: replayState.ignoredRows },
          { label: "Muestras reproducidas", value: replayState.playedCount },
          { label: "Frecuencia temporal detectada en el archivo", value: measurement(replayState.detectedSamplingRateHz, "Hz") },
          { label: "Campos reconocidos", value: replayState.recognizedFields?.join(", "), code: true },
          { label: "Columnas originales", value: replayState.headers?.join(", "), code: true },
          { label: "Velocidad de reproducción", value: measurement(replayState.speed, "×") },
          { label: "Tiempo transcurrido de reproducción", value: measurement(replayState.currentTimeMs, "ms") },
          { label: "Duración de reproducción", value: measurement(replayState.durationMs, "ms") }
        ]} />
        <p className="technical-section-note">La frecuencia detectada describe los tiempos del archivo; no es una medición de recepción ni acredita continuidad. El tiempo transcurrido de Replay no sustituye el reloj original.</p>
        {replayState.error && <p className="replay-error" role="alert">{replayState.error}</p>}
        {replayState.warnings?.length > 0 && <div className="technical-import-warnings">
          <h4>Advertencias de importación</h4>
          <ul>{replayState.warnings.map((warning, index) => <li key={`${index}:${warning}`}>{warning}</li>)}</ul>
        </div>}
        {!library && !(replayState.warnings?.length > 0) && !replayState.error && imported && <p className="technical-section-note">El parser no emitió advertencias. Esto no acredita calidad clínica ni compatibilidad con un modelo.</p>}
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
          { label: "Discontinuidades recientes", value: monitorStats.gapCount },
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

      <section className="technical-section" aria-labelledby="technical-connections-title">
        <h3 id="technical-connections-title">Transporte y conexiones</h3>
        <p className="technical-section-note">{library ? "WFDB local → páginas originales → visor y ventanas; FCN requiere GO de demostración y activación. Referencias separadas de X." : isReplay ? referenceProfile
          ? "Adaptador de referencia → consumidor analítico → servicio y visualización."
          : "CSV original → analítica y visualización independientes. MQTT y WebSocket no intervienen en el Replay local."
          : "Dispositivo → MQTT/TLS → backend → WebSocket → analítica y visualización."}</p>
        <TechnicalValues rows={[
          { label: "URL WebSocket configurada", value: wsUrl, code: true },
          { label: "API de capturas y análisis", value: apiUrl, code: true },
          ...(!isReplay ? [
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
      </section>

      <section className="technical-section" aria-labelledby="technical-visualization-title">
        <h3 id="technical-visualization-title">Visualización</h3>
        <TechnicalValues rows={[
          { label: "Escala visual", value: scaleMode === "auto" ? "Automática" : scaleMode === "full" ? referenceProfile ? "Referencia ±2 mV" : "ADC completa 0–1023" : null },
          { label: "Ventana visible", value: measurement(windowSeconds, "s") },
          { label: "Trazado", value: !isReplay && visualizationPaused ? "Congelado: instantánea visual" : "Sin congelación visual" },
          { label: "Retardo visual objetivo (Directo)", value: `${LIVE_PLAYOUT_DELAY_MS} ms` }
        ]} />
        <p className="technical-section-note">El retardo objetivo es configuración del visor en Directo, no latencia extremo a extremo medida. Escala y ventana visible no alteran las muestras ni los intervalos analíticos de 10 s. La cuadrícula no tiene calibración clínica.</p>
      </section>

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
      <section className="technical-section" aria-labelledby="technical-fc-title">
        <h3 id="technical-fc-title">FC experimental y filtro visual</h3>
        <p className="technical-section-note">FC sobre RAW original, independiente del canvas. FC agregada = 60 000 / media de los tres últimos intervalos consecutivos aceptados; requiere cuatro eventos. FC instantánea = 60 000 / último intervalo. Son operaciones distintas. El alcance técnico histórico es 300–2200 ms (27,27–200 lpm), no un criterio universal de validez fisiológica.</p>
        <p className="technical-section-note">Estimador histórico de máximos positivos: puede omitir complejos invertidos y contar dos veces ondas adicionales. Recalcula los últimos 10 s; sus eventos son provisionales y pueden cambiar entre revisiones. Los marcadores E y los corchetes enlazan los mismos eventos utilizados por la tarjeta. No identifican R anatómica ni acreditan QRS, R-R clínico o pulso mecánico.</p>
        <p className="technical-section-note">E1, E2… numeran los eventos de la revisión visible. La identidad completa de cada extremo se consulta en «Cálculo y actualización de FC». Al congelar, el trazado y sus eventos permanecen históricos; la tarjeta conserva la estimación actual de Directo.</p>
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
        <p className="technical-section-note">y += (1−exp(−dt/5))·(x−y), dt original en ms. Deforma amplitud y desplaza máximos sin compensar timestamps; sin calibración ni garantía morfológica. Gaps, cambio de reloj/época e invalidez reinician calentamiento. No alimenta FC ni IA.</p>
        <p className="technical-section-note">El color compara cada lectura válida con el rango elegido en «FC estimada». El rango inicial es de 60–100 lpm y sus extremos están incluidos. El aviso sonoro opcional utiliza esos mismos límites. Las consignas del proyecto por debajo de 25 y por encima de 200 lpm son fijas y quedan fuera de la cobertura del detector. Una lectura en verde puede coexistir con una predicción AFIB. Si falta una FC válida, se muestra «—». En Directo la lectura caduca tras 2200 ms sin recepción o al perder la conexión WebSocket o MQTT. En Replay se conserva al pausar.</p>
        <p className="technical-section-note">La cifra principal usa un periodo visual fijo de 1 s, elegido para facilitar la lectura. «Última estimación» muestra la salida más reciente del mismo cálculo, sin otro promedio. El color y los intervalos de soporte de «Cálculo y actualización de FC» corresponden a la cifra principal; el último intervalo sigue siendo el más reciente. La primera lectura válida es inmediata. La retención usa tiempo real del navegador, independiente de la velocidad de Replay, y se cancela si la lectura deja de ser válida. No cambia la señal ni la ventana de análisis de ritmo.</p>
      </section>
      {inference && !library && <InferenceTechnicalDetails inference={inference} mode={mode} sourceKind={sourceKind}
        referenceProfile={referenceProfile} example={activeExample} analyticalState={analyticalState}
        replayState={replayState} sampleCount={sampleCount} />}
      <p className="technical-caveat">Prototipo académico sin finalidad diagnóstica. {referenceProfile
        ? "La referencia usa el canal declarado en mV y el reloj del registro; los ejemplos artificiales no son ECG clínicos."
        : "La señal ADC es cruda y no está calibrada clínicamente en mV. La FC y los eventos estimados son experimentales."} No se mide latencia de adquisición extremo a extremo ni se atribuye validez clínica al servicio técnico.</p>
    </AppDialog>
  );
}
