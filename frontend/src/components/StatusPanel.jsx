import { useState } from "react";
import { AppDialog } from "./AppDialog";
import { isPulseEstimateStale } from "../lib/ecgPulse";
import { heartRatePresentation } from "../lib/heartRatePresentation";

export function StatusPanel({ connection, children, referenceProfile = false, dataSourceMode = "live",
  lastSample, monitorStats, pulseEstimate, replayState, now = Date.now(), sourceKey = null }) {
  const [profile, setProfile] = useState(null);
  const [draft, setDraft] = useState(null);
  const replay = dataSourceMode === "replay";
  const stale = !replay && isPulseEstimateStale(monitorStats.lastReceivedAt, now);
  const disconnected = !replay && (!connection.websocketConnected || !connection.mqttConnected);
  const quality = pulseEstimate?.quality?.sufficient === true;
  const unverifiedTime = lastSample?.time_source === "unverified";
  const usable = !referenceProfile && !stale && !disconnected && !unverifiedTime && quality;
  const activeProfile = Boolean(sourceKey && profile?.sourceKey === sourceKey && profile?.value === "adult-rest");
  const reason = referenceProfile ? "FC no disponible para este perfil" : disconnected ? "Señal interrumpida"
    : stale ? "Lectura no reciente" : unverifiedTime ? "Tiempo no verificable" : quality ? "Faltan intervalos R-R" : pulseEstimate?.quality?.reason || "Faltan intervalos R-R";
  const reading = heartRatePresentation(pulseEstimate?.pulseBpm, { usable, profile: activeProfile, reason });
  const incident = !replay && (connection.error || connection.lastMqttError);
  const rr = usable && Number.isFinite(pulseEstimate?.latestRrMs) ? Math.round(pulseEstimate.latestRrMs) : null;
  const context = `${activeProfile ? 'Adulto en reposo · ' : ''}${replay ? 'Replay' : 'Directo'}`;
  const replayStatus = { ready: 'Captura preparada', paused: 'Reproducción pausada', finished: 'Reproducción finalizada', loading: 'Preparando la captura', error: 'Captura no disponible' }[replayState?.status];
  // Association has no epoch/seek generation: it belongs to the identified source.
  // Switching away remounts this panel (App key), retiring the old confirmation.
  return <aside className="metrics-panel" aria-label="Análisis y contexto de la señal">
    <section className={`pulse-metric fc-${reading.tone}`} aria-labelledby="pulse-title">
      <div className="metric-section-heading"><h2 id="pulse-title" aria-label="Frecuencia cardíaca estimada">FC estimada</h2><span className="fc-tag">Experimental</span></div>
      {!referenceProfile && <div className="fc-reading"><strong>{reading.value}</strong><span>lpm</span></div>}
      <p className="fc-state">{reading.label}</p>
      {incident && <p className="fc-incident" role="alert">{incident}</p>}
      <div className="fc-context"><span>{context}{replay && replayStatus ? ` · ${replayStatus}` : ''}</span>
        <button className="tool-button" type="button" disabled={!sourceKey || referenceProfile}
          onClick={() => setDraft({ sourceKey, value: activeProfile ? "adult-rest" : "none" })}>Ajustar FC</button></div>
    </section>
    {children}
    {!referenceProfile && <section className="paired-metrics" aria-label="Intervalo R-R y valor ADC actuales">
      <div className="compact-reading"><span>R-R reciente</span><strong>{rr ?? '—'}<small> ms</small></strong></div>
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
