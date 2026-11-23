import { useState } from "react";
import { analysisPresentation, technicalClipboardText, technicalMetadata } from "../lib/inferencePresentation.js";

export function InferenceTechnicalDetails({ inference, mode, sourceKind, referenceProfile, example,
  analyticalState, replayState, sampleCount }) {
  const [copyState, setCopyState] = useState(null);
  const presentation = analysisPresentation({ inference, mode, sourceKind, referenceProfile, example,
    analyticalState, replayState, sampleCount });
  const rows = technicalMetadata(inference, analyticalState);
  async function copyMetadata() {
    try {
      await navigator.clipboard.writeText(technicalClipboardText(rows));
      setCopyState("Ficha copiada: solo metadata técnica y huellas de identidad.");
    } catch {
      setCopyState("No se pudo copiar la ficha. La metadata sigue disponible en este diálogo.");
    }
  }
  return <section className="technical-section inference-technical-details" aria-labelledby="inference-technical-title">
    <h3 id="inference-technical-title">Análisis por intervalos y trazabilidad</h3>
    <p className="technical-section-note">{inference?.modelId && <>{presentation.model.name} · </>}{presentation.source.label}. {presentation.service.label}.</p>
    <dl className="technical-grid inference-technical-grid">
      {rows.map(row => <div key={row.key} className="technical-value" data-technical-field={row.key}>
        <dt>{row.label}</dt>
        <dd className={row.key.includes("fingerprint") || row.key.includes("hash") ? "technical-fingerprint" : undefined}
          data-technical-value={row.value ?? ""} title={row.value == null ? undefined : String(row.value)}>
          {row.value == null ? "No disponible" : (row.key.includes("fingerprint") || row.key.includes("hash")) && String(row.value).length > 30
            ? `${String(row.value).slice(0, 14)}…${String(row.value).slice(-10)}` : String(row.value)}
        </dd>
      </div>)}
    </dl>
    <p className="technical-section-note">Las huellas identifican los valores completos conservados internamente; no cambian la correlación de resultados. No contienen señales ni identificadores personales en texto. La ficha describe el último resultado recibido.</p>
    <button className="tool-button technical-metadata-copy" type="button" onClick={copyMetadata}>Copiar ficha técnica</button>
    {copyState && <p role="status" className="technical-section-note">{copyState}</p>}
    <p className="technical-section-note">Las anotaciones permanecen separadas de la entrada del análisis. El simulador produce códigos de prueba A/B; la presencia de una referencia N/AFIB no equivale a una predicción.</p>
  </section>;
}
