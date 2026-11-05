import { useEffect, useRef, useState } from 'react';
import { AppDialog } from './AppDialog';
import { Icon } from './Icons';
import { requestResearchJson } from '../lib/apiConfig.js';
import { validateCatalog } from '../lib/mitbihLibrary.js';
import { resolveDemoCase } from '../lib/mitbihDemoCases.js';

const SPLIT_LABELS = { train: 'Entrenamiento', validation: 'Validación', test: 'Test reservado', excluded: 'Excluido del protocolo' };

const clockLabel = tick => {
  const centiseconds = Math.round(tick * 100 / 360);
  return `${String(Math.floor(centiseconds / 6000)).padStart(2, '0')}:${((centiseconds % 6000) / 100).toLocaleString('es-ES', { minimumIntegerDigits: 2, maximumFractionDigits: 2 })}`;
};
const demoRangeLabel = preset => `${clockLabel(preset.start_tick)}–${clockLabel(preset.end_tick)}`;

export function MitbihLibrarySelector({ onLoad, onCancel, demoCases = [], onLoadDemoCase, loading: externalLoading = false }) {
  const [open, setOpen] = useState(false), [data, setData] = useState(null), [query, setQuery] = useState('');
  const [selected, setSelected] = useState(null), [channel, setChannel] = useState(0), [error, setError] = useState(null);
  const [view, setView] = useState('available');
  const [busy, setBusy] = useState(false), [revision, setRevision] = useState(0);
  const [catalogLoading, setCatalogLoading] = useState(false);
  const [selectedDemo, setSelectedDemo] = useState(null);
  const catalogReady = useRef(false), catalogAbort = useRef(null);
  const selectionKey = useRef(null);
  const request = useRef(0), loading = useRef(false), cancelRef = useRef(onCancel); cancelRef.current = onCancel;
  useEffect(() => {
    if (!open) return undefined;
    catalogReady.current = false; setData(null);
    const id = ++request.current, controller = new AbortController(); setError(null); setCatalogLoading(true);
    catalogAbort.current = controller;
    requestResearchJson('/api/replay/library/catalog', { signal: controller.signal }).then(value => {
      if (!controller.signal.aborted && request.current === id) {
        const catalog = validateCatalog(value);
        catalogReady.current = true; setData(catalog);
      }
    }).catch(e => { if (!controller.signal.aborted && request.current === id) setError(e.message); })
      .finally(() => { if (request.current === id) setCatalogLoading(false); });
    return () => { controller.abort(); catalogReady.current = false; request.current = id + 1; if (loading.current) { loading.current = false; cancelRef.current?.(); } };
  }, [open, revision]);
  const demoOptions = demoCases.map(preset => {
    try { return { preset, selection: data ? resolveDemoCase(data, preset.id) : null }; }
    catch (e) { return { preset, selection: null, reason: e.message }; }
  });
  const isDemoView = view === 'demos';
  const search = query.trim().toLocaleLowerCase('es-ES');
  const visibleDemos = isDemoView ? demoOptions.filter(({ preset }) =>
    `${preset.record_id} ${preset.name} MLII ${demoRangeLabel(preset)} ${preset.reference}`.toLocaleLowerCase('es-ES').includes(search)) : [];
  const visibleRecords = isDemoView ? [] : data?.records.filter(r => (view === 'all' || r.authorized) && r.record_id.includes(search)) ?? [];
  const demo = visibleDemos.find(item => item.preset.id === selectedDemo);
  const record = isDemoView ? demo && data?.records.find(r => r.record_id === demo.preset.record_id)
    : visibleRecords.find(r => r.record_id === selected);
  const restrictedRange = record?.authorized && (record.scope.start_tick !== 0 || record.scope.end_tick !== record.samples_per_channel);
  const selectedRange = demo?.preset || record?.scope;
  const availableCount = data?.records.filter(r => r.authorized).length;
  const blocked = busy || externalLoading;
  const canLoad = Boolean(catalogReady.current && !catalogLoading && record?.authorized &&
    record.scope?.channels.includes(channel) && (isDemoView ? demo?.selection && onLoadDemoCase : !selectedDemo));
  function clearSelection() {
    selectionKey.current = null; setSelected(null); setSelectedDemo(null); setChannel(0);
  }
  function changeView(next) {
    if (blocked || loading.current || next === view) return;
    clearSelection(); setView(next);
  }
  const close = () => {
    request.current++; catalogReady.current = false; selectionKey.current = null; catalogAbort.current?.abort();
    if (loading.current) cancelRef.current?.();
    loading.current = false; setBusy(false); setOpen(false);
  };
  function openLibrary() {
    catalogReady.current = false; setData(null); setError(null);
    clearSelection(); setView('available'); setQuery(''); setOpen(true);
  }
  async function load() {
    if (!open || !catalogReady.current || loading.current || externalLoading || !canLoad ||
        selectionKey.current !== (isDemoView ? `demo:${selectedDemo}` : `record:${selected}`)) return;
    const id = request.current; loading.current = true; setBusy(true); setError(null);
    try {
      const result = selectedDemo ? await onLoadDemoCase(selectedDemo) : await onLoad(record, channel);
      if (id !== request.current) return;
      if (result?.status === 'loaded') { loading.current = false; setOpen(false); }
      else if (result?.status !== 'stale') setError(result?.error || 'La carga no se ha completado. Selecciona de nuevo el registro.');
    } catch (e) { if (id === request.current) setError(e.message); }
    finally { if (id === request.current) { loading.current = false; setBusy(false); } }
  }
  return <>
    <button className="tool-button replay-real-action" onClick={openLibrary}>Elegir registro (48)</button>
    <AppDialog open={open} onClose={close} title="Biblioteca MIT-BIH" className="library-dialog">
      <div className="library-catalog-scroll">
        <p className="library-catalog-summary">Base original · 48 registros de 47 participantes</p>
        <div className="library-search">
          <label className="library-search-field">Buscar registro
            <input type="search" value={query} onChange={e => { clearSelection(); setQuery(e.target.value); }}
              placeholder={isDemoView ? 'Registro, caso o referencia' : 'Número de registro, p. ej. 203'} maxLength={80} disabled={blocked} />
          </label>
          <div className="library-filter" role="group" aria-label="Vistas de la biblioteca" aria-describedby="library-filter-help">
            <button type="button" aria-pressed={view === 'available'} disabled={blocked} onClick={() => changeView('available')}>Disponibles <span>({availableCount ?? '…'})</span></button>
            <button type="button" aria-pressed={view === 'all'} disabled={blocked} onClick={() => changeView('all')}>Todos <span>({data?.records.length ?? '…'})</span></button>
            <button type="button" aria-pressed={isDemoView} disabled={blocked} onClick={() => changeView('demos')}>Demostraciones <span>({demoOptions.length})</span></button>
          </div>
          <button type="button" className="tool-button library-refresh" disabled={blocked || catalogLoading} onClick={() => { clearSelection(); catalogReady.current = false; setData(null); setRevision(r => r + 1); }} aria-label="Actualizar catálogo" title="Volver a consultar la disponibilidad local">
            <Icon name="refresh" size={16} /><span>{catalogLoading ? 'Actualizando…' : 'Actualizar'}</span>
          </button>
        </div>
        <p id="library-filter-help" className="library-filter-help">{isDemoView ? 'Elige un tramo y confirma su apertura. El análisis se inicia por separado.'
          : view === 'all' ? 'Catálogo completo. Test reservado y excluidos se muestran solo como metadatos.' : 'Registros disponibles para abrir. Selecciona uno para elegir el canal.'}</p>
        {error && <p role="alert" className="replay-error">{error}</p>}
        {!data && !error && <p role="status" className="catalog-status">Consultando metadatos…</p>}
        {data && <>
          {data.reason && <div className="library-access-notice">
            <p>{data.reason === 'ISOLATED_FIXTURE_ONLY' ? 'Modo de pruebas: las señales reales están bloqueadas.' : data.reason === 'EXPIRED' ? 'Permiso de biblioteca caducado.' : 'Vista no autorizada: falta un permiso de biblioteca válido.'}</p>
            <details className="catalog-help"><summary>Motivo técnico de acceso</summary><p>Código: <code>{data.reason}</code>. El acceso no se renueva automáticamente.</p></details>
          </div>}
        </>}
        {isDemoView ? <section className="library-demos" aria-labelledby="library-demos-title" aria-describedby="library-demos-help">
          <h3 id="library-demos-title">Tramos de demostración <span>· Referencia anotada</span></h3>
          <p id="library-demos-help">Tramos de entrenamiento. La referencia describe las anotaciones, no el resultado de la IA. Nodal (NOD) es un ritmo distinto de N.</p>
          <p className="library-results-count" role="status">{visibleDemos.length} de {demoOptions.length} demostraciones{query.trim() && ` para «${query.trim()}»`}</p>
          {!visibleDemos.length && <p className="library-empty">No hay demostraciones que coincidan con la búsqueda.</p>}
          <div className="library-table" role="group" aria-label="Demostraciones MIT-BIH">
            {visibleDemos.map(({ preset, selection, reason }) => <label key={preset.id}
              className={`library-row library-demo-row ${selectedDemo === preset.id ? 'is-selected' : ''} ${!selection ? 'is-unavailable' : ''}`}>
              <input type="radio" name="mitbih-selection" value={`demo:${preset.id}`} checked={selectedDemo === preset.id}
                disabled={blocked || catalogLoading || !selection || !onLoadDemoCase}
                onChange={() => { selectionKey.current = `demo:${preset.id}`; setSelected(preset.record_id); setChannel(selection.channel); setSelectedDemo(preset.id); setError(null); }} />
              <span className="library-demo-identity"><strong>{preset.name}</strong><small>Registro {preset.record_id} · MLII</small></span>
              <span className="library-demo-range">{demoRangeLabel(preset)}</span>
              <span className="library-demo-reference">{preset.reference}{!selection && <small>{catalogLoading || !data && !error ? 'Consultando disponibilidad…' : 'Tramo no disponible'}</small>}
                {!selection && reason && <span className="visually-hidden">{reason}</span>}
              </span>
            </label>)}
          </div>
        </section> : data && <>
          <p className="library-results-count" role="status">{visibleRecords.length} {visibleRecords.length === 1 ? 'registro mostrado' : 'registros mostrados'}{query.trim() && ` para «${query.trim()}»`}</p>
          {!visibleRecords.length && <p className="library-empty">No hay registros que coincidan con estos filtros.</p>}
          <div className="library-table" role="group" aria-label="Registros MIT-BIH">
            {visibleRecords.map(r => <label className={`library-row ${!selectedDemo && r.record_id === selected ? 'is-selected' : ''} ${!r.authorized ? 'is-unavailable' : ''}`} key={r.record_id}>
              <input type="radio" name="mitbih-selection" value={`record:${r.record_id}`} checked={!selectedDemo && selected === r.record_id} disabled={blocked || !r.authorized}
                onChange={() => { selectionKey.current = `record:${r.record_id}`; setSelectedDemo(null); setSelected(r.record_id); setChannel(r.scope?.channels[0] ?? 0); setError(null); }} />
              <strong>{r.record_id}</strong>
              <span className="library-row-channels">{r.channels.map(c => c.name).join(' / ')}</span>
              <span className="library-row-split">{SPLIT_LABELS[r.split]}</span>
              <span className={`library-row-availability ${r.authorized ? 'is-available' : ''}`}>
                {r.authorized ? 'Disponible' : r.split === 'test' || r.split === 'excluded' ? 'Solo metadatos' : r.status}
                {!r.source_present ? ' · Archivo ausente' : ''}{r.mlii_index === null ? ' · Sin MLII' : ''}
              </span>
            </label>)}
          </div>
        </>}
        {data && <p className="library-attribution">PhysioNet · MIT-BIH Arrhythmia Database 1.0.0 · <a href="https://doi.org/10.13026/C2F305" target="_blank" rel="noreferrer">Fuente y licencia</a> · ODC Attribution 1.0.</p>}
      </div>
      <section className="library-selection" aria-label="Selección para abrir">
        <div className="library-selected-record"><span>{isDemoView ? 'Tramo de demostración' : restrictedRange ? 'Intervalo autorizado' : 'Registro completo'}</span>
          <h3>{record ? `Registro ${record.record_id}` : 'Sin selección'}</h3><p>{selectedRange ? `${demoRangeLabel(selectedRange)} · ` : ''}{record ? SPLIT_LABELS[record.split] : isDemoView ? 'Elige una demostración de la lista' : 'Elige un registro de la lista'}</p></div>
        <label>Canal para visualizar{isDemoView ? <span className="library-fixed-channel">{demo ? 'MLII · canal 1 · mV' : 'Selecciona un tramo'}</span> : <select value={channel} onChange={e => setChannel(Number(e.target.value))} disabled={blocked || !record?.authorized}>
          {!record && <option value={channel}>Selecciona un registro</option>}
          {record?.channels.map(c => <option key={c.index} value={c.index} disabled={record.authorized && !record.scope.channels.includes(c.index)}>{c.name} · canal {c.index + 1} · mV</option>)}
        </select>}</label>
        <div className="library-selection-actions">
          <button className="tool-button" type="button" onClick={close}>Cancelar</button>
          <button className="transport-button primary" disabled={blocked || !canLoad} aria-busy={busy} onClick={load}>{busy ? 'Cargando…' : isDemoView ? 'Abrir tramo' : 'Abrir registro'}</button>
        </div>
        <p className="library-selection-note">{catalogLoading ? 'Consultando disponibilidad local…' : !selected ? 'Selecciona una fila visible para habilitar la apertura.' : !canLoad ? (demo?.reason || 'Esta selección no está disponible para lectura.') : record?.mlii_index === null ? 'Sin MLII: este registro no es compatible con los modelos N/AFIB actuales.' : 'Se abrirá en pausa. Iniciar sesión y reproducir son acciones independientes.'}</p>
      </section>
    </AppDialog>
  </>;
}
