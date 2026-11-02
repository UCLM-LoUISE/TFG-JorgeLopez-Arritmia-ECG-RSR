import { isPulseEstimateStale } from "../lib/ecgPulse";
import { heartRatePresentation } from "../lib/heartRatePresentation";
import { eventTimeLabel, resolveFcSupport } from "../lib/eventPresentation.js";

const FC_COLOR_LEGEND = [
  { tone: 'cyan', range: '25 a <60 lpm', meaning: 'Cian · Por debajo de referencia' },
  { tone: 'green', range: '60–100 lpm', meaning: 'Verde · Dentro de referencia' },
  { tone: 'orange', range: '>100 a 200 lpm', meaning: 'Naranja · Por encima de referencia' },
  { tone: 'red', range: '<25 o >200 lpm', meaning: 'Rojo · Consignas extremas del proyecto' },
  { tone: 'neutral', range: 'Sin estimación válida', meaning: 'Neutro · FC no disponible (—)' }
];

export function StatusPanel({ connection, children, referenceProfile = false, dataSourceMode = "live",
  lastSample, monitorStats, pulseEstimate, replayState, now = Date.now() }) {
  const replay = dataSourceMode === "replay";
  const stale = !replay && isPulseEstimateStale(monitorStats.lastReceivedAt, now);
  const disconnected = !replay && (!connection.websocketConnected || !connection.mqttConnected);
  const integrationError = pulseEstimate?.integrationStatus === "error";
  const quality = pulseEstimate?.quality?.sufficient === true && !integrationError;
  const unverifiedTime = lastSample?.time_source === "unverified";
  const usable = !referenceProfile && !stale && !disconnected && !unverifiedTime && quality;
  const availabilityMessage = {
    no_recent_event: "No hay eventos recientes para estimar la FC en este punto.",
    out_of_scope: "El último intervalo queda fuera del rango del estimador.",
    no_events: "No se han detectado eventos suficientes en este tramo.",
    collecting_intervals: "Faltan eventos consecutivos para calcular la FC."
  }[pulseEstimate?.availability?.state];
  const reason = referenceProfile ? "FC no disponible para este perfil" : integrationError ? pulseEstimate.quality.reason : disconnected ? "Señal interrumpida"
    : stale ? "Lectura no reciente" : unverifiedTime ? "Tiempo no verificable" : quality
      ? availabilityMessage || pulseEstimate?.availability?.reason || "Faltan eventos consecutivos para calcular la FC."
      : pulseEstimate?.quality?.reason || "Faltan eventos consecutivos para calcular la FC.";
  // A fixed visual reference, not a confirmed patient profile. Availability
  // checks still suppress both the number and its colour when unusable.
  const reading = heartRatePresentation(pulseEstimate?.pulseBpm, { usable, profile: true, reason });
  const incident = !replay && (connection.error || connection.lastMqttError);
  const rr = usable && Number.isFinite(pulseEstimate?.latestIntervalMs) ? Math.round(pulseEstimate.latestIntervalMs) : null;
  const instantaneous = usable && Number.isFinite(pulseEstimate?.instantaneousBpm)
    ? pulseEstimate.instantaneousBpm.toLocaleString('es-ES', { maximumFractionDigits: 1 }) : '—';
  const support = resolveFcSupport(pulseEstimate);
  const context = replay ? 'Replay' : 'Directo';
  const replayStatus = { ready: 'Captura preparada', paused: 'Reproducción pausada', finished: 'Reproducción finalizada', loading: 'Preparando la captura', error: 'Captura no disponible' }[replayState?.status];
  return <aside className="metrics-panel" aria-label="Análisis y contexto de la señal">
    <section className={`pulse-metric fc-${reading.tone}`} aria-labelledby="pulse-title">
      <div className="metric-section-heading"><h2 id="pulse-title" aria-label="Frecuencia cardíaca estimada">FC estimada</h2><span className="fc-tag" title="Estimador de máximos no validado: puede omitir o duplicar eventos. No acredita pulso mecánico.">Experimental</span></div>
      {!referenceProfile && <div className="fc-reading"><strong>{reading.value}</strong><span>lpm</span></div>}
      <p className="fc-state">{reading.label}</p>
      {!referenceProfile && <p className="fc-method">Eventos provisionales · R no identificada</p>}
      {incident && <p className="fc-incident" role="alert">{incident}</p>}
      {!referenceProfile && <p className="fc-method" title="El color compara la FC con una referencia fija; no determina el ritmo ni la salud.">Referencia de color: adulto en reposo</p>}
      <div className="fc-context"><span>{context}{replay && replayStatus ? ` · ${replayStatus}` : ''}</span></div>
      {!referenceProfile && <details className="fc-color-legend">
        <summary>Qué significan los colores</summary>
        <ul aria-label="Colores y umbrales de la FC estimada">
          {FC_COLOR_LEGEND.map(item => <li key={item.tone}>
            <span className="fc-color-swatch" data-tone={item.tone} aria-hidden="true" />
            <div><strong>{item.range}</strong><span>{item.meaning}</span></div>
          </li>)}
        </ul>
        <p>Referencia visual de adulto en reposo. Los límites 25 y 200 son consignas del proyecto, no umbrales clínicos. El color no diagnostica el ritmo; verde no descarta AFIB.</p>
      </details>}
      {!referenceProfile && <details className="fc-support">
        <summary>Cómo se calcula la FC</summary>
        <p>Intervalos entre máximos detectados; no son R-R anatómicos verificados. La estimación eléctrica no confirma pulso mecánico.</p>
        <p>Último intervalo: <strong>{rr ?? '—'} ms</strong>. FC de ese intervalo: <strong>{instantaneous} lpm</strong>.</p>
        {usable && support ? <>
          <p>La FC mostrada se calcula con la media de estos tres intervalos: {Math.round(support.mean_rr_ms)} ms.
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
        </> : <p>{!usable ? 'La FC no está disponible en este tramo.' : Number.isFinite(pulseEstimate?.pulseBpm)
          ? 'No se pueden comprobar los intervalos usados. Consulta Información técnica.'
          : availabilityMessage || 'Para calcular la FC hacen falta cuatro eventos consecutivos que formen tres intervalos válidos.'}</p>}
        <p>{replay ? 'Los tiempos corresponden a la grabación y se conservan al pausar o terminar la reproducción.'
          : 'En Directo estos indicadores siguen actualizándose al congelar el trazado.'}</p>
      </details>}
    </section>
    {children}
    {!referenceProfile && <section className="paired-metrics" aria-label="Intervalo entre eventos y valor ADC actuales">
      <div className="compact-reading"><span title="Tiempo entre los últimos eventos aceptados; no R-R anatómico verificado">Último intervalo</span><strong>{rr ?? '—'}<small> ms</small></strong></div>
      <div className="compact-reading"><span>ADC actual</span><strong>{Number.isFinite(lastSample?.value) ? Math.round(lastSample.value) : '—'}<small> ADC</small></strong></div>
    </section>}
  </aside>;
}
