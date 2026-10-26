import { useEffect, useRef, useState } from "react";
import { AppDialog } from "./AppDialog";
import { getApiUrl } from "../lib/apiConfig";

// Cataloguing examples is explicit; no personal capture or real dataset is read.
export function ReplaySourceControls({ sourceKind, onSourceChange, onLoadExample, onLoadDevelopment, example, loading }) {
  const [open, setOpen] = useState(false);
  const [catalog, setCatalog] = useState([]);
  const [development, setDevelopment] = useState(null);
  const [selectedRecord, setSelectedRecord] = useState("");
  const [selected, setSelected] = useState("");
  const [error, setError] = useState(null);
  const [fetching, setFetching] = useState(false);
  const [revision, setRevision] = useState(0);
  const requestRef = useRef(0);
  const activeKind = useRef(sourceKind);
  activeKind.current = sourceKind;

  useEffect(() => {
    if (!open) return;
    const request = ++requestRef.current;
    const controller = new AbortController();
    setFetching(true);
    setError(null);
    const timeout = setTimeout(() => controller.abort(), 8000);
    async function loadCatalog() {
      try {
        const response = await fetch(`${getApiUrl()}/api/replay/examples`, { signal: controller.signal });
        if (!response.ok) throw new Error(response.status === 404
          ? "Este backend todavía no tiene el catálogo de ejemplos. Reinicia backend con npm start."
          : "No se pudo consultar el catálogo de ejemplos.");
        const payload = await response.json();
        const examples = Array.isArray(payload) ? payload : payload.examples;
        if (!Array.isArray(examples)) throw new Error("El catálogo recibido no tiene el formato esperado.");
        if (request !== requestRef.current) return;
        setCatalog(examples);
        const first = examples.find(item => item.kind === sourceKind);
        setSelected(first?.id || "");
        if (sourceKind === "reference") {
          const realResponse = await fetch(`${getApiUrl()}/api/replay/development/catalog`, { signal: controller.signal });
          const real = await realResponse.json();
          if (request === requestRef.current) { setDevelopment(real); setSelectedRecord(real.records?.[0]?.record_id || ""); }
        }
      } catch (err) {
        if (request === requestRef.current) setError(err.name === "AbortError"
          ? "El backend no respondió a tiempo. Comprueba npm start y vuelve a consultar."
          : err instanceof TypeError ? "No hay conexión con el backend. Arráncalo con npm start y vuelve a consultar." : err.message);
      } finally {
        clearTimeout(timeout);
        if (request === requestRef.current) setFetching(false);
      }
    }
    loadCatalog();
    // The ref is an async request generation, not a DOM reference.
    // oxlint-disable-next-line react-hooks/exhaustive-deps
    return () => { ++requestRef.current; clearTimeout(timeout); controller.abort(); };
  }, [open, sourceKind, revision]);

  async function load() {
    const kind = sourceKind;
    setError(null);
    const outcome = await onLoadExample(selected);
    if (kind !== activeKind.current) return;
    if (outcome?.status === "loaded") setOpen(false);
    else if (outcome?.status !== "stale") setError(outcome?.error || "No se pudo cargar el ejemplo.");
  }

  return (
    <>
      <section className="replay-source-controls" aria-label="Fuente del Replay">
        <div className="segmented-control" role="group" aria-label="Tipo de fuente Replay">
          <button type="button" className={sourceKind === "capture" ? "is-active" : ""}
            aria-pressed={sourceKind === "capture"} onClick={() => onSourceChange("capture")}>Capturas / CSV</button>
          <button type="button" className={sourceKind === "reference" ? "is-active" : ""}
            aria-pressed={sourceKind === "reference"} onClick={() => onSourceChange("reference")}>MIT-BIH</button>
        </div>
        <span className="replay-profile">{sourceKind === "reference" ? "MLII · mV · 360 Hz" : "A0 · ADC crudo · reloj de la captura"}</span>
        <button className="tool-button replay-example-action" type="button" onClick={() => setOpen(true)}>
          Probar con datos de ejemplo
        </button>
        {sourceKind === "reference" && <span className="replay-real-gate">MIT-BIH real: {development?.authorized ? "registros delimitados por autorización de lectura" : "pendiente de autorización de lectura"}</span>}
        {example && <p className="artificial-source-notice" role="status">
          <strong>Datos artificiales · prueba de integración · sin inferencia clínica</strong>
          <span>{example.manifest?.label || example.label || "Ejemplo reproducible"}</span>
        </p>}
      </section>
      <AppDialog open={open} onClose={() => { if (!loading) setOpen(false); }}
        className="examples-dialog" eyebrow="Pruebas de integración" title="Datos de ejemplo">
        <p className="dialog-introduction">Señales numéricas artificiales y reproducibles. No son ECG clínicos ni se guardan en tu biblioteca de capturas.</p>
        {fetching ? <p role="status">Consultando el catálogo…</p> : <>
          <label className="example-selector">Ejemplo {sourceKind === "reference" ? "de referencia" : "ADC"}
            <select value={selected} onChange={e => setSelected(e.target.value)} disabled={loading}>
              {catalog.filter(item => item.kind === sourceKind).map(item => <option value={item.id} key={item.id}>{item.label || item.id}</option>)}
            </select>
          </label>
          <p className="example-description">{catalog.find(item => item.id === selected)?.description}</p>
          <div className="example-actions">
            <button type="button" className="transport-button primary" disabled={!selected || loading || Boolean(error)} onClick={load}>
              {loading ? "Cargando ejemplo…" : "Cargar ejemplo"}
            </button>
            <button type="button" className="tool-button" disabled={loading} onClick={() => setRevision(n => n + 1)}>Volver a consultar</button>
          </div>
        </>}
        {error && <p className="replay-error" role="alert">{error}</p>}
        {sourceKind === "reference" && <details className="example-real-details">
          <summary>MIT-BIH de desarrollo · permisos y configuración</summary>
          <p>El ZIP original y los registros de desarrollo necesitan una ruta configurada en el servidor, identidades verificadas y permiso específico de lectura. El test permanece excluido. Cargar el modelo y ejecutar inferencia requieren autorizaciones adicionales.</p>
          {development?.authorized && development.records?.length > 0 && <>
            <label className="example-selector">Registro autorizado
              <select value={selectedRecord} onChange={e => setSelectedRecord(e.target.value)}>
                {development.records.map(record => <option key={record.record_id} value={record.record_id}>{record.record_id} · {record.split} · MLII</option>)}
              </select>
            </label>
            <button type="button" className="tool-button" disabled={loading || !selectedRecord} onClick={async () => {
              const result = await onLoadDevelopment(development.records.find(record => record.record_id === selectedRecord));
              if (result?.status === "loaded") setOpen(false);
              else if (result?.status !== "stale") setError(result?.error || "No se pudo cargar el registro autorizado.");
            }}>Cargar referencia de desarrollo</button>
          </>}
          {development && <pre>{JSON.stringify(development, null, 2)}</pre>}
        </details>}
      </AppDialog>
    </>
  );
}
