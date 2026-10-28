import { useEffect, useRef, useState } from 'react';
import { AppDialog } from './AppDialog';
import { requestResearchJson } from '../lib/apiConfig.js';
import { validateCatalog } from '../lib/mitbihLibrary.js';

export function MitbihLibrarySelector({ onLoad, onCancel }) {
  const [open, setOpen] = useState(false), [data, setData] = useState(null), [query, setQuery] = useState('');
  const [selected, setSelected] = useState('100'), [channel, setChannel] = useState(0), [error, setError] = useState(null);
  const [availableOnly, setAvailableOnly] = useState(true);
  const [busy, setBusy] = useState(false), [revision, setRevision] = useState(0);
  const request = useRef(0), loading = useRef(false), cancelRef = useRef(onCancel); cancelRef.current = onCancel;
  useEffect(() => {
    if (!open) return undefined;
    const id = ++request.current, controller = new AbortController(); setError(null);
    requestResearchJson('/api/replay/library/catalog', { signal: controller.signal }).then(value => {
      if (request.current === id) setData(validateCatalog(value));
    }).catch(e => { if (!controller.signal.aborted && request.current === id) setError(e.message); });
    return () => { controller.abort(); request.current = id + 1; if (loading.current) { loading.current = false; cancelRef.current?.(); } };
  }, [open, revision]);
  const record = data?.records.find(r => r.record_id === selected);
  const close = () => { request.current++; if (loading.current) cancelRef.current?.(); loading.current = false; setBusy(false); setOpen(false); };
  async function load() {
    if (loading.current || !record?.authorized) return;
    const id = request.current; loading.current = true; setBusy(true); setError(null);
    try {
      const result = await onLoad(record, channel);
      if (id !== request.current) return;
      if (result?.status === 'loaded') { loading.current = false; setOpen(false); }
      else setError(result?.error || 'La carga no se ha completado. Selecciona de nuevo el registro.');
    } catch (e) { if (id === request.current) setError(e.message); }
    finally { if (id === request.current) { loading.current = false; setBusy(false); } }
  }
  return <>
    <button className="tool-button replay-real-action" onClick={() => setOpen(true)}>Elegir registro (48)</button>
    <AppDialog open={open} onClose={close} title="Biblioteca MIT-BIH original" eyebrow="48 registros · 47 sujetos" className="library-dialog">
      <p className="dialog-introduction">36 registros de desarrollo disponibles para lectura local. Test y excluidos se conservan como metadatos. Clasificar requiere una activación independiente.</p>
      {error && <p role="alert" className="replay-error">{error}</p>}
      {!data && !error && <p role="status">Consultando metadatos…</p>}
      <div className="library-search"><label>Buscar ID<input type="search" value={query} onChange={e => setQuery(e.target.value)} placeholder="Ej.: 203" maxLength={3} /></label>
        <label><input type="checkbox" checked={availableOnly} onChange={e => setAvailableOnly(e.target.checked)} /> Disponibles para demostración</label>
        <button className="tool-button" disabled={busy} onClick={() => setRevision(r => r + 1)}>Actualizar catálogo</button></div>
      {data && <>
        <p role="status">{data.records.length} registros canónicos · {data.records.filter(r => r.authorized).length} disponibles para visualización.</p>
        <p>{data.reason === 'ISOLATED_FIXTURE_ONLY' ? 'Modo de pruebas: las señales reales están bloqueadas.' : data.reason === 'EXPIRED' ? 'Permiso de biblioteca caducado.' : data.reason ? 'Vista no autorizada: falta un permiso de biblioteca válido.' : 'Lectura local de desarrollo disponible. El modelo requiere su GO de demostración.'}</p>
        {!data.records.some(r => (!availableOnly || r.authorized) && r.record_id.includes(query.trim())) && <p>No hay registros que coincidan con estos filtros.</p>}
        {data.reason && <details className="catalog-help"><summary>Motivo técnico de acceso</summary><p>Código: <code>{data.reason}</code>. Este permiso es independiente del recorrido histórico de #142; no se renueva automáticamente.</p></details>}
        <div className="library-table" role="group" aria-label="Registros MIT-BIH">
          {data.records.filter(r => (!availableOnly || r.authorized) && r.record_id.includes(query.trim())).map(r => <label className={`library-row ${r.record_id === selected ? 'is-selected' : ''}`} key={r.record_id}>
            <input type="radio" name="mitbih-record" value={r.record_id} checked={selected === r.record_id} disabled={busy}
              onChange={() => { setSelected(r.record_id); setChannel(r.scope?.channels[0] ?? 0); }} />
            <strong>{r.record_id}</strong><span>{r.channels.map(c => c.name).join(' / ')}</span>
            <span>{r.split === 'test' ? 'Test reservado' : r.split === 'excluded' ? 'Excluido del protocolo' : r.split}</span>
            <span>{r.status}{!r.source_present ? ' · Archivo ausente' : ''}{r.mlii_index === null ? ' · MLII ausente' : ''}</span>
          </label>)}
        </div>
        {record && <section className="library-selection" aria-label="Registro seleccionado">
          <h3>Registro {record.record_id}</h3>
          <label>Canal para visualizar<select value={channel} onChange={e => setChannel(Number(e.target.value))} disabled={busy}>
            {record.channels.map(c => <option key={c.index} value={c.index} disabled={record.authorized && !record.scope.channels.includes(c.index)}>{c.name} · canal {c.index + 1} · mV</option>)}
          </select></label>
          <p>{record.status}. {record.annotations_authorized ? 'Referencia original autorizada.' : 'Referencia sin permisos.'}</p>
          <p>{record.mlii_index === null ? 'Derivación MLII no disponible; clasificación N/AFIB incompatible con este modelo.' : 'FCN-Wang requiere MLII y un GO independiente. Sin predicción disponible.'}</p>
          {record.authorized && <p>Alcance {record.scope.start_tick / 360}–{(record.scope.end_tick / 360).toFixed(3)} s · lectura local de desarrollo sin caducidad diaria.</p>}
          <button className="transport-button primary" disabled={!record.authorized} aria-disabled={busy} aria-busy={busy} onClick={load}>{busy ? 'Cargando página…' : 'Abrir registro'}</button>
        </section>}
        <p className="catalog-help">PhysioNet · MIT-BIH Arrhythmia Database 1.0.0 · DOI <a href="https://doi.org/10.13026/C2F305" target="_blank" rel="noreferrer">10.13026/C2F305</a> · Open Data Commons Attribution 1.0.</p>
      </>}
    </AppDialog>
  </>;
}
