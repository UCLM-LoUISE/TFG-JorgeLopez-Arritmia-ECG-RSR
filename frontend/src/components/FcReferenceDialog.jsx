import { useId, useRef, useState } from "react";
import { AppDialog } from "./AppDialog";
import { Icon } from "./Icons";
import { DEFAULT_FC_REFERENCE, formatFcRange, parseFcReferenceDraft } from "../lib/heartRatePresentation.js";

function draftFrom(reference) {
  return { lower: String(reference.lower), upper: String(reference.upper) };
}

function RangeForm({ reference, lowerRef, onSave, onClose }) {
  const id = useId();
  const [draft, setDraft] = useState(() => draftFrom(reference));
  const { reference: parsed, errors } = parseFcReferenceDraft(draft);
  const isDefault = parsed?.lower === DEFAULT_FC_REFERENCE.lower && parsed.upper === DEFAULT_FC_REFERENCE.upper;

  function submit(event) {
    event.preventDefault();
    if (!parsed) {
      event.currentTarget.elements.namedItem(errors.lower ? "lower" : "upper")?.focus();
      return;
    }
    onSave(parsed);
  }

  function restoreDefaults() {
    setDraft(draftFrom(DEFAULT_FC_REFERENCE));
    lowerRef.current?.focus();
  }

  return <form className="fc-reference-form" onSubmit={submit} noValidate>
    <div className="fc-reference-fields">
      {["lower", "upper"].map(name => {
        const inputId = `${id}-${name}`;
        const error = errors[name];
        return <div className="fc-reference-field" key={name}>
          <label htmlFor={inputId}>{name === "lower" ? "Límite inferior" : "Límite superior"} (lpm)</label>
          <input id={inputId} name={name} type="text" inputMode="numeric" autoComplete="off" required
            ref={name === "lower" ? lowerRef : undefined} value={draft[name]}
            aria-invalid={Boolean(error)} aria-describedby={error ? `${inputId}-error` : undefined}
            onChange={event => setDraft({ ...draft, [name]: event.target.value })} />
          {error && <span className="fc-reference-error" id={`${inputId}-error`}>{error}</span>}
        </div>;
      })}
    </div>
    <div className="fc-reference-actions">
      <button type="button" className="control-button fc-reference-reset" disabled={isDefault} onClick={restoreDefaults}>
        <Icon name="refresh" size={16} />
        Restablecer valores por defecto
      </button>
      <div className="fc-reference-confirm">
        <button type="button" className="control-button" onClick={onClose}>Cancelar</button>
        <button type="submit" className="control-button primary" disabled={!parsed}>Guardar</button>
      </div>
    </div>
  </form>;
}

export function FcReferenceDialog({ open, reference, replay, onSave, onClose }) {
  const lowerRef = useRef(null);
  const descriptionId = useId();
  return <AppDialog open={open} onClose={onClose} title="Rango de referencia de FC"
    className="fc-reference-dialog" initialFocusRef={lowerRef} descriptionId={descriptionId}>
    {open && <>
      <p className="fc-reference-description" id={descriptionId}>
        Este rango determina el color de la FC y los límites del aviso sonoro para {replay ? "esta captura" : "esta sesión en directo"}.
        El valor por defecto es <strong>{formatFcRange()}</strong>.
      </p>
      <RangeForm reference={reference} lowerRef={lowerRef} onSave={onSave} onClose={onClose} />
    </>}
  </AppDialog>;
}
