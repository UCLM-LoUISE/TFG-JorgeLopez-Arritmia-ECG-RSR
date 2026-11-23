import { useState } from 'react';
import { AppDialog } from './AppDialog';
import { rhythmModelName } from '../lib/rhythmModelNames.js';
import { demoComparison } from '../lib/mitbihDemo';
const interval = row => `${row.record_id} · ${row.start_tick/360}–${row.end_tick/360} s`;
export function LibraryRhythmPanel({ stream, onSelectOwn }) {
  const [open,setOpen]=useState(false);
  const {record,channel,reference,referenceInterval,demo}=stream;
  const compatible=record?.channels[channel]?.name==='MLII';
  const rows=demo?.rows||[], latest=rows.filter(r=>r.record_id===record?.record_id&&r.channel===channel).at(-1);
  return <section className="inference-panel" aria-labelledby="library-rhythm-title">
    <div className="metric-section-heading"><h2 id="library-rhythm-title">Análisis de ritmo</h2><span className="fc-tag">Experimental</span></div>
    <strong className="inference-model-name">{rhythmModelName('fcn-wang-seed42')}</strong>
    <p className="rhythm-state">{compatible?(demo?.status||'Modelo no ejecutado'):'Derivación no compatible con la FCN'}</p>
    <dl className="library-reference"><div><dt>Referencia MIT-BIH · {referenceInterval.map(v=>(v/360).toFixed(0)).join('–')} s</dt><dd>{reference.label}</dd></div>
      <div><dt>Última predicción {latest?.result?`· ${interval(latest)}`:''}</dt><dd>{latest?.result?.predicted_class||'Sin predicción disponible'}</dd></div></dl>
    {latest?.result&&<p>{demoComparison(latest.result,latest.reference)} · resultado conservado de esa ventana.</p>}
    <p className="catalog-help">{demo?.busy?'Una operación en curso. ':''}{demo?.queued?`${demo.queued} ventanas en cola.`:''} FC en rango no descarta AFIB.</p>
    <div className="library-demo-actions">{onSelectOwn&&<button className="tool-button" onClick={()=>{stream.deactivateDemo();onSelectOwn();}}>Cambiar a CNN multiescala</button>}<button className="tool-button" disabled={!compatible||!demo?.capabilities?.available||demo?.busy} onClick={demo?.active?stream.deactivateDemo:stream.activateDemo}>{demo?.active?'Desactivar clasificación':'Activar clasificación'}</button>
      {!demo?.capabilities?.available&&<button className="tool-button" onClick={stream.refreshDemo}>Comprobar GO</button>}
      <button className="tool-button" onClick={()=>setOpen(true)}>Historial y detalles ({rows.length})</button></div>
    {!demo?.capabilities?.available&&<p className="catalog-help">GO de demostración pendiente. Su aprobación habilitará «Activar clasificación».</p>}
    <AppDialog open={open} onClose={()=>setOpen(false)} title="Historial de ventanas y procedencia" className="library-history-dialog">
      <p>{rhythmModelName('fcn-wang-seed42')} · semilla 42 · época 14</p>
      <p>Referencia y predicción son independientes. Los resultados conservan su intervalo; seek y cambios de fuente desactivan el análisis. Máximo 60 entradas visibles. No se identifican episodios clínicos.</p>
      {rows.length===0&&<p>No se ha ejecutado el modelo en esta sesión.</p>}
      <ol className="library-history">{[...rows].reverse().map(row=><li key={row.key}><strong>MIT-BIH {interval(row)}</strong><br/>Referencia: {row.reference.label} · Predicción: {row.result?.predicted_class||'No evaluable'}<br/>{row.result?demoComparison(row.result,row.reference):row.reason}</li>)}</ol>
      <p>Notas de ritmo originales, no símbolos de latido. Las ventanas mixtas, desconocidas o de otros ritmos no entran en la comparación binaria. El modelo solo recibe amplitudes originales normalizadas con su transformación congelada.</p>
      <p>Campaña histórica C142: 4/4 parejas equivalentes, 8/8 operaciones consumidas. Sus cuatro salidas fueron N; en 203, 10–20 s, la referencia AFIB se clasificó N. Este antecedente no es una inferencia nueva.</p>
      <p>D02 sigue pendiente, #139 FREEZE_BLOCKED y #122 NOT_PERFORMED/BLOCKED. Uso experimental sin eficacia clínica acreditada.</p>
    </AppDialog>
  </section>;
}
