import { useMemo, useState } from "react";
import { DEFAULT_FC_REFERENCE, fcColorLegend, formatFcRange, heartRatePresentation } from "../lib/heartRatePresentation";
import { FcReferenceDialog } from "./FcReferenceDialog";
import { FcSoundControl } from "./FcSoundControl";
import { eventTimeLabel } from "../lib/eventPresentation.js";
import { createFcSnapshot, isFcReplayGap, resolveFcValidity, DEFAULT_FC_VISUAL_PERIOD_MS } from "../lib/fcVisualRetention.js";
import { useFcVisualRetention } from "../hooks/useFcVisualRetention.js";

function ReferenceControl({ reference, replay, onSave }) {
  const [open, setOpen] = useState(false);
  return <>
    <button type="button" className="fc-reference-trigger" aria-haspopup="dialog"
      onClick={() => setOpen(true)}>Ajustar rango</button>
    <FcReferenceDialog open={open} reference={reference} replay={replay} onClose={() => setOpen(false)}
      onSave={next => { onSave(next); setOpen(false); }} />
  </>;
}

export function StatusPanel({ connection, children, referenceProfile = false, libraryActive = false, dataSourceMode = "live",
  lastSample, monitorStats, pulseEstimate, replayState, presentationContext = null, now = Date.now(),
  fcReference = DEFAULT_FC_REFERENCE, fcReferenceContext, onSaveFcReference }) {
  const replay = dataSourceMode === "replay";
  // Only the original MIT-BIH library suppresses the unavailable FC card.
  // Other reference examples keep their existing availability presentation;
  // Directo and captures always retain FC, even without usable samples.
  const showFc = !(replay && libraryActive);
  const replayGap = replay && !referenceProfile && isFcReplayGap(replayState, lastSample?.acquisition_sampling_rate_hz);
  const legend = useMemo(() => fcColorLegend(fcReference), [fcReference]);
  const input = useMemo(() => {
    const current = { contextKey: presentationContext, referenceProfile, dataSourceMode, replayGap,
      connection: { websocketConnected: connection.websocketConnected, mqttConnected: connection.mqttConnected },
      monitorStats: { lastReceivedAt: monitorStats.lastReceivedAt, liveBacklog: monitorStats.liveBacklog },
      lastSample: { time_ms: lastSample?.time_ms, time_source: lastSample?.time_source }, pulseEstimate };
    return { ...current, snapshot: createFcSnapshot(current) };
  }, [presentationContext, referenceProfile, dataSourceMode, replayGap, connection.websocketConnected, connection.mqttConnected,
    monitorStats.lastReceivedAt, monitorStats.liveBacklog, lastSample?.time_ms, lastSample?.time_source, pulseEstimate]);
  const { snapshot: main, checkedAt } = useFcVisualRetention(input, DEFAULT_FC_VISUAL_PERIOD_MS, now);
  const { usable, reason, availabilityMessage, delayedEstimate } = resolveFcValidity(input, checkedAt);
  const reading = heartRatePresentation(main?.value, { usable, profile: true, reason, reference: fcReference });
  const latest = heartRatePresentation(pulseEstimate?.pulseBpm, { usable: usable || delayedEstimate, profile: true, reason, reference: fcReference });
  const delayedBatch = !replay && monitorStats.liveBacklog;
  const incident = !replay && (connection.error || connection.lastMqttError);
  const rr = usable && Number.isFinite(pulseEstimate?.latestIntervalMs) ? Math.round(pulseEstimate.latestIntervalMs) : null;
  const instantaneous = usable && Number.isFinite(pulseEstimate?.instantaneousBpm)
    ? pulseEstimate.instantaneousBpm.toLocaleString('es-ES', { maximumFractionDigits: 1 }) : '—';
  const support = main?.support;
  const context = replay ? 'Replay' : 'Directo';
  const replayStatus = { ready: 'Captura preparada', paused: 'Reproducción pausada', finished: 'Reproducción finalizada', loading: 'Preparando la captura', error: 'Captura no disponible' }[replayState?.status];
  return <aside className={`metrics-panel${showFc ? '' : ' metrics-panel-library'}`} aria-label="Análisis y contexto de la señal">
    {showFc && <section className={`pulse-metric fc-${reading.tone}`} aria-labelledby="pulse-title">
      <div className="metric-section-heading"><h2 id="pulse-title" aria-label="Frecuencia cardíaca estimada">FC estimada</h2><span className="fc-tag" title="Estimador de máximos no validado: puede omitir o duplicar eventos. No acredita pulso mecánico.">Experimental</span></div>
      {!referenceProfile && <div className="fc-values">
        <div className="fc-reading"><strong>{reading.value}</strong><span>lpm</span></div>
        <p className="fc-latest"><span>{delayedEstimate ? `FC del lote atrasado · ${eventTimeLabel(lastSample.time_ms)}` : 'Última estimación:'}</span><span><strong>{latest.value}</strong> lpm</span></p>
      </div>}
      <p className="fc-state">{reading.label}</p>
      {incident && <p className="fc-incident" role="alert">{incident}</p>}
      <div className="fc-context"><span>{replay && replayStatus ? replayStatus : context}</span>
        {!referenceProfile && <span className="fc-cadence-current">Visual: 1 s</span>}
      </div>
      {!referenceProfile && <>
        <div className="fc-color-legend">
          <div className="fc-reference-bar">
            <p className="fc-method">Rango de referencia <strong>{formatFcRange(fcReference)}</strong></p>
            {onSaveFcReference && <ReferenceControl key={fcReferenceContext} reference={fcReference}
              replay={replay} onSave={onSaveFcReference} />}
          </div>
          <ul aria-label="Colores y umbrales de la FC estimada">
            {legend.map(item => <li key={item.tone} className="fc-legend-cell" data-tone={item.tone}
              data-active={reading.tone === item.tone} aria-current={reading.tone === item.tone ? 'true' : undefined}>
              <span className="fc-color-swatch" data-tone={item.tone} aria-hidden="true" />
              <div><strong>{item.range}</strong><span>{item.meaning}</span></div>
            </li>)}
          </ul>
          <p>Los colores de FC no clasifican N/AFIB.</p>
        </div>
        {onSaveFcReference && <FcSoundControl context={presentationContext} reference={fcReference}
          snapshot={input.snapshot} replay={replay}
          monitoring={usable && pulseEstimate?.availability?.state === 'available' &&
            (!replay || replayState?.status === 'playing')} />}
      </>}
      {!referenceProfile && <details className="fc-support">
        <summary>Cálculo y actualización de FC</summary>
        <p>Eventos provisionales · R no identificada.</p>
        {onSaveFcReference && <p>Con el sonido activo, dos pitidos avisan si la FC permanece fuera del rango durante al menos cinco segundos de señal con tres estimaciones válidas o más. Si persiste, el aviso se repite con al menos 15 segundos reales de separación. Tres estimaciones consecutivas dentro del rango confirman la recuperación. En Replay se evalúa la grabación.</p>}
        <p>La primera estimación válida aparece de inmediato. Después, la cifra grande se actualiza como máximo una vez por segundo y se retira si deja de ser válida. La lectura pequeña muestra la estimación más reciente; el ECG sigue su propia cadencia.</p>
        <p>Intervalos entre máximos detectados; no son R-R anatómicos verificados. La estimación eléctrica no confirma pulso mecánico.</p>
        <p>Último intervalo recibido (independiente de la cifra retenida): <strong>{rr ?? '—'} ms</strong>. FC de ese intervalo: <strong>{instantaneous} lpm</strong>.</p>
        {main && support ? <>
          <p>La cifra principal usa la media de estos tres intervalos: {Math.round(support.mean_rr_ms)} ms.
            {' '}Tramo utilizado: {eventTimeLabel(support.start_time_ms)}–{eventTimeLabel(support.end_time_ms)} · revisión {support.revision}.</p>
          <ol className="fc-support-intervals" aria-label="Intervalos usados para calcular la FC">
            {support.intervals.map(interval => <li key={interval.interval_id} data-interval-id={interval.interval_id}
              data-start-event-id={interval.start_event_id} data-end-event-id={interval.end_event_id}>
              <strong>{Math.round(interval.interval_ms)} ms</strong> · {eventTimeLabel(interval.start_time_ms)} → {eventTimeLabel(interval.end_time_ms)}
              <details><summary>Identidad de {interval.start.display_label} → {interval.end.display_label}</summary>
                <small>{interval.start_event_id} → {interval.end_event_id}</small>
              </details>
            </li>)}
          </ol>
        </> : <p>{!usable ? 'La FC no está disponible en este tramo.' : Number.isFinite(main?.value)
          ? 'No se pueden comprobar los intervalos usados. Consulta Información técnica.'
          : availabilityMessage || 'Para calcular la FC hacen falta cuatro eventos consecutivos que formen tres intervalos válidos.'}</p>}
        <p>{replay ? 'Los tiempos corresponden a la grabación y se conservan al pausar o terminar la reproducción.'
          : 'En Directo estos indicadores siguen actualizándose al congelar el trazado.'}</p>
      </details>}
    </section>}
    {children}
    {!referenceProfile && <section className="paired-metrics" aria-label={delayedBatch ? 'Intervalo entre eventos y ADC del lote atrasado' : 'Intervalo entre eventos y valor ADC actuales'}>
      <div className="compact-reading"><span title="Tiempo entre los últimos eventos aceptados; no R-R anatómico verificado">Último intervalo</span><strong>{rr ?? '—'}<small> ms</small></strong></div>
      <div className="compact-reading"><span>{delayedBatch ? 'ADC del lote atrasado' : 'ADC actual'}</span><strong>{Number.isFinite(lastSample?.value) ? Math.round(lastSample.value) : '—'}<small> ADC</small></strong></div>
    </section>}
  </aside>;
}
