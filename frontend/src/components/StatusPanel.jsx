import { useState } from "react";
import { AppDialog } from "./AppDialog";
import { isPulseEstimateStale } from "../lib/ecgPulse";
import { heartRatePresentation } from "../lib/heartRatePresentation";
import { eventTimeLabel, resolveFcSupport } from "../lib/eventPresentation.js";

export function StatusPanel({ connection, children, referenceProfile = false, dataSourceMode = "live",
  lastSample, monitorStats, pulseEstimate, replayState, now = Date.now(), sourceKey = null }) {
  const [profile, setProfile] = useState(null);
  const [draft, setDraft] = useState(null);
  const replay = dataSourceMode === "replay";
  const stale = !replay && isPulseEstimateStale(monitorStats.lastReceivedAt, now);
  const disconnected = !replay && (!connection.websocketConnected || !connection.mqttConnected);
  const integrationError = pulseEstimate?.integrationStatus === "error";
  const quality = pulseEstimate?.quality?.sufficient === true && !integrationError;
  const unverifiedTime = lastSample?.time_source === "unverified";
  const usable = !referenceProfile && !stale && !disconnected && !unverifiedTime && quality;
  const activeProfile = Boolean(sourceKey && profile?.sourceKey === sourceKey && profile?.value === "adult-rest");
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
  const reading = heartRatePresentation(pulseEstimate?.pulseBpm, { usable, profile: activeProfile, reason });
  const incident = !replay && (connection.error || connection.lastMqttError);
  const rr = usable && Number.isFinite(pulseEstimate?.latestIntervalMs) ? Math.round(pulseEstimate.latestIntervalMs) : null;
  const instantaneous = usable && Number.isFinite(pulseEstimate?.instantaneousBpm)
    ? pulseEstimate.instantaneousBpm.toLocaleString('es-ES', { maximumFractionDigits: 1 }) : '—';
  const support = resolveFcSupport(pulseEstimate);
  const context = `${activeProfile ? 'Adulto en reposo · ' : ''}${replay ? 'Replay' : 'Directo'}`;
  const replayStatus = { ready: 'Captura preparada', paused: 'Reproducción pausada', finished: 'Reproducción finalizada', loading: 'Preparando la captura', error: 'Captura no disponible' }[replayState?.status];
  // Association has no epoch/seek generation: it belongs to the identified source.
  // Switching away remounts this panel (App key), retiring the old confirmation.
  return <aside className="metrics-panel" aria-label="Análisis y contexto de la señal">
    <section className={`pulse-metric fc-${reading.tone}`} aria-labelledby="pulse-title">
      <div className="metric-section-heading"><h2 id="pulse-title" aria-label="Frecuencia cardíaca estimada">FC estimada</h2><span className="fc-tag" title="Estimador de máximos no validado: puede omitir o duplicar eventos. No acredita pulso mecánico.">Experimental</span></div>
      {!referenceProfile && <div className="fc-reading"><strong>{reading.value}</strong><span>lpm</span></div>}
      <p className="fc-state">{reading.label}</p>
      {!referenceProfile && <p className="fc-method">Eventos provisionales · R no identificada</p>}
      {incident && <p className="fc-incident" role="alert">{incident}</p>}
      <div className="fc-context"><span>{context}{replay && replayStatus ? ` · ${replayStatus}` : ''}</span>
        <button className="tool-button" type="button" disabled={!sourceKey || referenceProfile}
          onClick={() => setDraft({ sourceKey, value: activeProfile ? "adult-rest" : "none" })}>Ajustar FC</button></div>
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
    <AppDialog open={draft !== null} onClose={() => setDraft(null)} title="Ajustar FC" eyebrow="Referencia contextual" className="fc-dialog">
      <p>El color describe una referencia en reposo; no determina el ritmo ni la salud. Metodología en Información técnica.</p>
      <label className="inference-model-select">Perfil para esta fuente
        <select value={draft?.value ?? 'none'} onChange={event => setDraft(previous => previous && ({ ...previous, value: event.target.value }))}>
          <option value="none">Sin perfil de referencia</option><option value="adult-rest">Adulto en reposo (confirmado para esta fuente)</option>
        </select>
      </label>
      {draft && draft.sourceKey !== sourceKey && <p role="alert">La fuente ha cambiado. Cierra y vuelve a ajustar.</p>}
      <div className="example-actions"><button className="tool-button" type="button" onClick={() => setDraft(null)}>Cancelar</button>
        <button className="tool-button" type="button" disabled={!sourceKey || draft?.sourceKey !== sourceKey} onClick={() => {
          if (sourceKey && draft?.sourceKey === sourceKey) setProfile({ ...draft, revision: (profile?.revision || 0) + 1 }); setDraft(null);
        }}>Aplicar</button></div>
    </AppDialog>
  </aside>;
}
