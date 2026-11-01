import { useEffect, useRef, useState } from 'react';
import { AppDialog } from './AppDialog';
import { Icon } from './Icons';
import { requestResearchJson } from '../lib/apiConfig.js';
import { validateCatalog } from '../lib/mitbihLibrary.js';

const SPLIT_LABELS = { train: 'Entrenamiento', validation: 'Validación', test: 'Test reservado', excluded: 'Excluido del protocolo' };

export function MitbihLibrarySelector({ onLoad, onCancel }) {
  const [open, setOpen] = useState(false), [data, setData] = useState(null), [query, setQuery] = useState('');
  const [selected, setSelected] = useState('100'), [channel, setChannel] = useState(0), [error, setError] = useState(null);
  const [availableOnly, setAvailableOnly] = useState(true);
  const [busy, setBusy] = useState(false), [revision, setRevision] = useState(0);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const request = useRef(0), loading = useRef(false), cancelRef = useRef(onCancel); cancelRef.current = onCancel;
  useEffect(() => {
    if (!open) return undefined;
    const id = ++request.current, controller = new AbortController(); setError(null); setCatalogLoading(true);
    requestResearchJson('/api/replay/library/catalog', { signal: controller.signal }).then(value => {
      if (request.current === id) setData(validateCatalog(value));
    }).catch(e => { if (!controller.signal.aborted && request.current === id) setError(e.message); })
      .finally(() => { if (request.current === id) setCatalogLoading(false); });
    return () => { controller.abort(); request.current = id + 1; if (loading.current) { loading.current = false; cancelRef.current?.(); } };
  }, [open, revision]);
  const record = data?.records.find(r => r.record_id === selected);
  const availableCount = data?.records.filter(r => r.authorized).length;
  const visibleRecords = data?.records.filter(r => (!availableOnly || r.authorized) && r.record_id.includes(query.trim())) ?? [];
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
    <AppDialog open={open} onClose={close} title="Biblioteca MIT-BIH" className="library-dialog">
      <div className="library-catalog-scroll">
        <p className="library-catalog-summary">Base original · 48 registros de 47 participantes</p>
        <div className="library-search">
          <label className="library-search-field">Buscar registro
            <input type="search" value={query} onChange={e => setQuery(e.target.value)} placeholder="Número de registro, p. ej. 203" maxLength={3} disabled={busy} />
          </label>
          <div className="library-filter" role="group" aria-label="Filtrar registros" aria-describedby="library-filter-help">
            <button type="button" aria-pressed={availableOnly} disabled={busy} onClick={() => setAvailableOnly(true)}>Disponibles <span>({availableCount ?? '…'})</span></button>
            <button type="button" aria-pressed={!availableOnly} disabled={busy} onClick={() => setAvailableOnly(false)}>Todos <span>({data?.records.length ?? 48})</span></button>
          </div>
          <button type="button" className="tool-button library-refresh" disabled={busy || catalogLoading} onClick={() => setRevision(r => r + 1)} aria-label="Actualizar catálogo" title="Volver a consultar la disponibilidad local">
            <Icon name="refresh" size={16} /><span>{catalogLoading ? 'Actualizando…' : 'Actualizar'}</span>
          </button>
        </div>
        <p id="library-filter-help" className="library-filter-help">Disponibles muestra los registros que puedes abrir. Todos incluye test reservado y excluidos, solo como metadatos. El análisis se activa por separado.</p>
        {error && <p role="alert" className="replay-error">{error}</p>}
        {!data && !error && <p role="status" className="catalog-status">Consultando metadatos…</p>}
        {data && <>
          {data.reason && <div className="library-access-notice">
            <p>{data.reason === 'ISOLATED_FIXTURE_ONLY' ? 'Modo de pruebas: las señales reales están bloqueadas.' : data.reason === 'EXPIRED' ? 'Permiso de biblioteca caducado.' : 'Vista no autorizada: falta un permiso de biblioteca válido.'}</p>
            <details className="catalog-help"><summary>Motivo técnico de acceso</summary><p>Código: <code>{data.reason}</code>. El acceso no se renueva automáticamente.</p></details>
          </div>}
          <p className="library-results-count" role="status">{visibleRecords.length} {visibleRecords.length === 1 ? 'registro mostrado' : 'registros mostrados'}{query.trim() && ` para «${query.trim()}»`}</p>
          {!visibleRecords.length && <p className="library-empty">No hay registros que coincidan con estos filtros.</p>}
          <div className="library-table" role="group" aria-label="Registros MIT-BIH">
            {visibleRecords.map(r => <label className={`library-row ${r.record_id === selected ? 'is-selected' : ''} ${!r.authorized ? 'is-unavailable' : ''}`} key={r.record_id}>
              <input type="radio" name="mitbih-record" value={r.record_id} checked={selected === r.record_id} disabled={busy || !r.authorized}
                onChange={() => { setSelected(r.record_id); setChannel(r.scope?.channels[0] ?? 0); }} />
              <strong>{r.record_id}</strong>
              <span className="library-row-channels">{r.channels.map(c => c.name).join(' / ')}</span>
              <span className="library-row-split">{SPLIT_LABELS[r.split]}</span>
              <span className={`library-row-availability ${r.authorized ? 'is-available' : ''}`}>
                {r.authorized ? 'Disponible' : r.split === 'test' || r.split === 'excluded' ? 'Solo metadatos' : r.status}
                {!r.source_present ? ' · Archivo ausente' : ''}{r.mlii_index === null ? ' · Sin MLII' : ''}
              </span>
            </label>)}
          </div>
          <p className="library-attribution">PhysioNet · MIT-BIH Arrhythmia Database 1.0.0 · <a href="https://doi.org/10.13026/C2F305" target="_blank" rel="noreferrer">Fuente y licencia</a> · ODC Attribution 1.0.</p>
        </>}
      </div>
      {record && <section className="library-selection" aria-label="Registro seleccionado">
        <div className="library-selected-record"><span>Selección actual</span><h3>Registro {record.record_id}</h3><p>{SPLIT_LABELS[record.split]}</p></div>
        <label>Canal para visualizar<select value={channel} onChange={e => setChannel(Number(e.target.value))} disabled={busy || !record.authorized}>
          {record.channels.map(c => <option key={c.index} value={c.index} disabled={record.authorized && !record.scope.channels.includes(c.index)}>{c.name} · canal {c.index + 1} · mV</option>)}
        </select></label>
        <button className="transport-button primary" disabled={busy || !record.authorized} aria-busy={busy} onClick={load}>{busy ? 'Cargando página…' : 'Abrir registro'}</button>
        <p className="library-selection-note">{!record.authorized ? 'Este registro no está disponible para lectura.' : record.mlii_index === null ? 'Sin MLII: este registro no es compatible con los modelos N/AFIB actuales.' : 'Abrir el registro permite visualizar su señal. La clasificación se inicia desde Configurar análisis.'}</p>
      </section>}
    </AppDialog>
  </>;
}
