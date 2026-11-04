import { heartRatePresentation } from "../lib/heartRatePresentation.js";
import { MitbihLibrarySelector } from './MitbihLibrarySelector';
import { useEffect, useRef, useState } from "react";
import { AppDialog } from "./AppDialog";
import { fetchExamples, fetchDevelopmentCatalog } from "../lib/apiConfig";

const EMPTY_SELECTION = { id: "", initialized: false, missing: false };
const recordKey = (record) => `${record.split}:${record.record_id}:${record.start_tick}:${record.end_tick}`;
const shortText = (value, max) => typeof value === "string" && value.trim().length > 0 && value.length <= max;

function validateExamples(payload) {
  const items = Array.isArray(payload) ? payload : payload?.examples;
  if (!Array.isArray(items) || items.length > 100 || items.some(item => !item ||
    !shortText(item.id, 128) || !["capture", "reference"].includes(item.kind) ||
    !shortText(item.label, 200) || (item.description != null && !shortText(item.description, 600))) ||
    new Set(items.map(item => item.id)).size !== items.length) {
    throw new Error("catalog_format");
  }
  return items;
}

function validateDevelopment(payload) {
  if (!payload || payload.kind !== "development" || typeof payload.authorized !== "boolean" ||
    (payload.expires_at != null && (typeof payload.expires_at !== "string" || !Number.isFinite(Date.parse(payload.expires_at)))) ||
    !Array.isArray(payload.records) || payload.records.length > 100 || payload.records.some(record => !record ||
      typeof record.record_id !== "string" || !/^\d{3}$/.test(record.record_id) || !["train", "validation"].includes(record.split) ||
      !Number.isSafeInteger(record.start_tick) || !Number.isSafeInteger(record.end_tick) ||
      record.start_tick < 0 || record.end_tick <= record.start_tick) ||
    new Set(payload.records.map(recordKey)).size !== payload.records.length ||
    (!payload.authorized && payload.records.length > 0)) {
    throw new Error("catalog_format");
  }
  return payload;
}

function preserveSelection(previous, ids) {
  if (ids.includes(previous.id)) return { ...previous, missing: false };
  if (previous.initialized) return { id: "", initialized: true, missing: previous.missing || Boolean(previous.id) };
  return { id: ids[0] || "", initialized: ids.length > 0, missing: false };
}

function catalogError(error, development = false) {
  const subject = development ? "la disponibilidad de los registros reales" : "la lista de ejemplos";
  if (error?.message === "catalog_format" || error?.code === "invalid_response") {
    return `La respuesta de ${development ? "registros reales" : "ejemplos"} no tiene el formato esperado. Reintenta la consulta.`;
  }
  if (error?.code === "timeout") return `Se agotó el tiempo para consultar ${subject}. Puedes reintentar.`;
  return `No se pudo consultar ${subject}. Comprueba la conexión y reintenta.`;
}

// Only metadata is requested here. Reading samples is always an explicit action
// delegated to App, whose generation/cancellation guards remain authoritative.
export function ReplaySourceControls({ sourceKind, onSourceChange, onLoadExample, onLoadDevelopment, onLoadLibrary,
  onCancelPendingLoad, example, loading, demoCases = [], activeDemoCase, onLoadDemoCase, demoError }) {
  const [open, setOpen] = useState(false);
  const [previewFc, setPreviewFc] = useState(null);
  const [dialogKind, setDialogKind] = useState("examples");
  const [catalog, setCatalog] = useState({ status: "unqueried", items: [], error: null });
  const [development, setDevelopment] = useState({ status: "unqueried", data: null, error: null });
  const [selections, setSelections] = useState({ capture: EMPTY_SELECTION, reference: EMPTY_SELECTION });
  const [recordSelection, setRecordSelection] = useState(EMPTY_SELECTION);
  const [loadState, setLoadState] = useState(null);
  const [loadError, setLoadError] = useState(null);
  const [revision, setRevision] = useState(0);
  const requestRef = useRef(0), catalogAbortRef = useRef(null), pendingLoadRef = useRef(null);
  const cancelRef = useRef(onCancelPendingLoad), activeKind = useRef(sourceKind);
  cancelRef.current = onCancelPendingLoad;
  activeKind.current = sourceKind;

  useEffect(() => {
    setLoadState(null);
    setLoadError(null);
    // Source changes and unmount cancel only a load started by this dialog.
    // Refreshing metadata never invokes this cleanup or resets the Replay.
    return () => {
      const pending = pendingLoadRef.current;
      pendingLoadRef.current = null;
      if (pending) cancelRef.current?.();
    };
  }, [sourceKind]);

  useEffect(() => {
    if (!open) return;
    const request = ++requestRef.current;
    const controller = new AbortController();
    catalogAbortRef.current = controller;
    const current = () => request === requestRef.current && !controller.signal.aborted;
    setCatalog(previous => ({ ...previous, status: "loading", error: null }));
    if (sourceKind === "reference") setDevelopment(previous => ({ ...previous, status: "loading", error: null }));

    async function queryExamples() {
      try {
        const items = validateExamples(await fetchExamples({ signal: controller.signal }));
        if (!current()) return;
        setCatalog({ status: "ready", items, error: null });
        setSelections(previous => ({ ...previous,
          [sourceKind]: preserveSelection(previous[sourceKind], items.filter(item => item.kind === sourceKind).map(item => item.id)) }));
      } catch (error) {
        if (current()) setCatalog(previous => ({ ...previous, status: "error", error: catalogError(error) }));
      }
    }
    async function queryDevelopment() {
      try {
        const data = validateDevelopment(await fetchDevelopmentCatalog({ signal: controller.signal }));
        if (!current()) return;
        setDevelopment({ status: "ready", data, error: null });
        setRecordSelection(previous => preserveSelection(previous, data.records.map(recordKey)));
      } catch (error) {
        if (current()) setDevelopment(previous => ({ ...previous, status: "error", error: catalogError(error, true) }));
      }
    }
    queryExamples();
    if (sourceKind === "reference") queryDevelopment();
    return () => {
      controller.abort();
      catalogAbortRef.current = null;
    };
  }, [open, sourceKind, revision]);

  function cancelLoad() {
    const pending = pendingLoadRef.current;
    pendingLoadRef.current = null;
    if (pending) cancelRef.current?.();
    setLoadState(null);
  }

  function close() {
    // Invalidate synchronously, before the next render/effect cleanup.
    ++requestRef.current;
    catalogAbortRef.current?.abort();
    cancelLoad();
    setLoadError(null);
    setOpen(false);
  }

  function changeSource(kind) {
    if (kind === sourceKind) return;
    ++requestRef.current;
    catalogAbortRef.current?.abort();
    cancelLoad();
    onSourceChange(kind);
  }

  async function load(type) {
    if (loading || pendingLoadRef.current || !open) return;
    const selected = selections[sourceKind].id;
    const record = development.data?.records.find(item => recordKey(item) === recordSelection.id);
    if (type === "example" && (catalog.status !== "ready" || !catalog.items.some(item => item.id === selected && item.kind === sourceKind))) return;
    if (type === "development" && (sourceKind !== "reference" || development.status !== "ready" || !development.data?.authorized || !record)) return;
    const operation = { kind: sourceKind };
    pendingLoadRef.current = operation;
    setLoadState(type);
    setLoadError(null);
    const current = () => pendingLoadRef.current === operation && activeKind.current === operation.kind;
    try {
      const outcome = type === "example" ? await onLoadExample(selected) : await onLoadDevelopment(record);
      if (!current()) return;
      pendingLoadRef.current = null;
      setLoadState(null);
      if (outcome?.status === "loaded") setOpen(false);
      else if (outcome?.status !== "stale") setLoadError(typeof outcome?.error === "string" ? outcome.error : "No se pudo cargar la selección. Comprueba su disponibilidad y vuelve a intentarlo.");
    } catch {
      if (current()) {
        pendingLoadRef.current = null;
        setLoadState(null);
        setLoadError("No se pudo cargar la selección. Comprueba su disponibilidad y vuelve a intentarlo.");
      }
    }
  }

  const chosenRecord = development.data?.records.find(item => recordKey(item) === recordSelection.id);
  const selected = selections[sourceKind];
  const examples = catalog.items.filter(item => item.kind === sourceKind);
  const querying = catalog.status === "loading" || (sourceKind === "reference" && development.status === "loading");
  const busy = Boolean(loading || loadState);
  const queryFailed = catalog.status === "error" || (sourceKind === "reference" && development.status === "error");
  const permission = development.status === "unqueried" ? "Disponibilidad de registros reales sin consultar."
    : development.status === "loading" ? "Consultando disponibilidad de registros reales…"
      : development.status === "error" ? "No se ha podido comprobar la disponibilidad de registros reales."
        : development.data.authorized ? "Lectura habilitada para los registros indicados; análisis del modelo independiente."
          : "Registros MIT-BIH no habilitados en este entorno. La reproducción real requiere configuración y autorización del responsable.";

  return (
    <>
      <section className="replay-source-controls" aria-label="Fuente del Replay">
        <div className="segmented-control" role="group" aria-label="Tipo de fuente Replay">
          <button type="button" className={sourceKind === "capture" ? "is-active" : ""}
            aria-pressed={sourceKind === "capture"} onClick={() => changeSource("capture")}>Capturas / CSV</button>
          <button type="button" className={sourceKind === "reference" ? "is-active" : ""}
            aria-pressed={sourceKind === "reference"} onClick={() => changeSource("reference")}>MIT-BIH</button>
        </div>

        {sourceKind === "reference" && <MitbihLibrarySelector onLoad={onLoadLibrary} onCancel={onCancelPendingLoad} />}
        {sourceKind === 'reference' && demoCases.length > 0 && <div className="library-demo-presets" role="group" aria-label="Casos con referencia anotada">
          <span>Demostraciones</span>
          {demoCases.map(item => <button key={item.id} type="button" className={`tool-button${activeDemoCase === item.id ? ' is-active' : ''}`}
            aria-pressed={activeDemoCase === item.id} disabled={loading}
            title={`Referencia anotada: ${item.reference} · Registro ${item.record_id} · ${item.rangeLabel}. Carga en pausa; el análisis se inicia por separado.`}
            onClick={() => onLoadDemoCase(item.id)}>{item.name}</button>)}
        </div>}
        <button className="tool-button replay-example-action" type="button" onClick={() => { setDialogKind("examples"); setOpen(true); }}>
          Probar con datos de ejemplo
        </button>
        {sourceKind === 'reference' && demoError && <p role="alert" className="replay-error library-demo-error">{demoError}</p>}
        {example?.manifest?.artificial === true && <p className="artificial-source-notice" role="status">
          <strong>Datos artificiales</strong>

        </p>}
        {example?.manifest?.artificial === false && <p className="artificial-source-notice real-source-notice" role="status">
          <strong>MIT-BIH original · {example.fragments?.[0]?.signal?.identity?.record_id} · {example.manifest.split}</strong>
          <span>MLII · mV · 360 Hz · Fragmento autorizado: 0–20 s</span>
        </p>}
      </section>
      <AppDialog open={open} onClose={close} className="examples-dialog"
        eyebrow={dialogKind === "development" ? "Replay de desarrollo" : "Pruebas de integración"}
        title={dialogKind === "development" ? "Registros reales de desarrollo" : "Datos de ejemplo"}>
        {dialogKind === "examples" && <><p className="dialog-introduction">Señales artificiales para probar la aplicación. No son ECG clínicos ni se guardan en tus capturas. Cargar un ejemplo conserva el análisis seleccionado.</p>
        {sourceKind === 'reference' && <details><summary>Recorrido histórico delimitado de #142</summary><p>Permiso independiente para los primeros 20 segundos de 100 y 203. No habilita la biblioteca completa.</p><button className="tool-button" onClick={() => { setDialogKind('development'); setOpen(true); }}>Registros reales de desarrollo</button></details>}
        <details className="color-preview"><summary>Prueba de colores</summary>
          <p>Valores fabricados. Esta previsualización no representa la FC observada ni cambia la fuente.</p>
          <div className="example-actions">{[null, 45, 72, 120, 20, 210].map(value => <button className="tool-button" key={value ?? "absent"} onClick={() => setPreviewFc(value)}>{value ?? "Ausencia"}</button>)}</div>
          <p className={`fc-preview fc-${heartRatePresentation(previewFc, { profile: true }).tone}`}>
            {heartRatePresentation(previewFc, { profile: true }).value} lpm · {heartRatePresentation(previewFc, { profile: true }).label} · Artificial
          </p>
        </details>
        <section aria-label="Ejemplos artificiales">
          <p className="catalog-status" role="status">{catalog.status === "loading" ? "Consultando la lista de ejemplos…"
            : catalog.status === "ready" ? `${examples.length} ejemplos disponibles para esta fuente.` : ""}</p>
          <label className="example-selector">Ejemplo {sourceKind === "reference" ? "de referencia" : "ADC"}
            <select value={selected.id} onChange={event => setSelections(previous => ({ ...previous,
              [sourceKind]: { id: event.target.value, initialized: true, missing: false } }))}
              disabled={busy || catalog.status !== "ready"}>
              {!selected.id && <option value="">Selecciona un ejemplo</option>}
              {examples.map(item => <option value={item.id} key={item.id}>{item.label}</option>)}
            </select>
          </label>
          {selected.missing && <p role="status">El ejemplo seleccionado ya no está disponible. Selecciona otro; la reproducción actual se conserva.</p>}
          <p className="example-description">{examples.find(item => item.id === selected.id)?.description}</p>
          {catalog.error && <p className="replay-error" role="alert">{catalog.error}</p>}
          <div className="example-actions">
            <button type="button" className="transport-button primary" aria-disabled={busy} aria-busy={loadState === "example"}
              disabled={!selected.id || busy && loadState !== "example" || catalog.status !== "ready"} onClick={() => load("example")}>
              {loadState === "example" ? "Cargando ejemplo…" : "Cargar ejemplo"}
            </button>
            <button type="button" className="tool-button" disabled={busy || querying} onClick={() => setRevision(n => n + 1)}>
              {queryFailed ? "Reintentar" : "Actualizar lista"}
            </button>
          </div>
          <p className="catalog-help">Actualiza los ejemplos y su disponibilidad; no modifica la reproducción.</p>
        </section></>}
        {loadError && <p className="replay-error" role="alert">{loadError}</p>}
        {sourceKind === "reference" && dialogKind === "development" && <section className="example-real-details" aria-label="Registros originales autorizados">
          <p className="dialog-introduction">Señal y anotaciones originales, en el fragmento de desarrollo autorizado. La lectura es independiente del permiso del modelo.</p>
          <p role="status">{permission}</p>
          {development.error && <p className="replay-error" role="alert">{development.error} Los ejemplos artificiales verificados siguen disponibles.</p>}
          {development.status === "ready" && !development.data.authorized && <p>Los ejemplos artificiales pueden usarse sin abrir registros reales.</p>}
          {development.status === "ready" && development.data.authorized && development.data.records.length === 0 && <p>No hay registros disponibles en esta consulta.</p>}
          {development.status === "ready" && development.data.authorized && development.data.records.length > 0 && <>
            <label className="example-selector">Registro autorizado
              <select value={recordSelection.id} disabled={busy} onChange={event => setRecordSelection({ id: event.target.value, initialized: true, missing: false })}>
                {!recordSelection.id && <option value="">Selecciona un registro</option>}
                {development.data.records.map(record => <option key={recordKey(record)} value={recordKey(record)}>
                  {record.record_id} · {record.split === "train" ? "entrenamiento" : "validación"} · MLII
                </option>)}
              </select>
            </label>
            {recordSelection.missing && <p role="status">El intervalo seleccionado ya no está disponible. Selecciona de nuevo un registro.</p>}
            <p>Origen MIT-BIH · MLII · mV · 360 Hz</p>
            <p><strong>Fragmento autorizado: {chosenRecord ? `${chosenRecord.start_tick / 360}–${chosenRecord.end_tick / 360} s` : "selecciona un registro"}</strong></p>
            <p>El final del fragmento no es el final del registro. La carga no habilita el modelo ni permite acceder al conjunto reservado.</p>
            <button type="button" className="tool-button" aria-disabled={busy} aria-busy={loadState === "development"}
              disabled={busy && loadState !== "development" || !recordSelection.id} onClick={() => load("development")}>
              {loadState === "development" ? "Cargando registro…" : "Cargar registro"}
            </button>
          </>}
          {development.data?.expires_at && <p>Permiso de lectura hasta {new Date(development.data.expires_at).toLocaleString("es-ES")}. Al caducar se rechazan nuevas cargas; no se renueva automáticamente.</p>}
          <div className="example-actions"><button type="button" className="tool-button" disabled={busy || querying} onClick={() => setRevision(n => n + 1)}>
            {queryFailed ? "Reintentar" : "Actualizar lista"}
          </button></div>
        </section>}
      </AppDialog>
    </>
  );
}
