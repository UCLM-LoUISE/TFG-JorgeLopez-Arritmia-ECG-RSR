import { useEffect, useMemo, useRef, useState } from "react";

const ID_PATTERN = /^[a-zA-Z0-9_-]+$/;

function formatSessionOption(session) {
  const count = Number.isFinite(session.valid_messages)
    ? `${session.valid_messages} muestras`
    : "sin contador";

  return `${session.subject_id}/${session.session_id} · ${count}`;
}

function parseSelectedSession(value) {
  const [subjectId, sessionId] = value.split("/");

  if (!subjectId || !sessionId) {
    return null;
  }

  return {
    subjectId,
    sessionId
  };
}

export function CaptureControls({
  mode = "live",
  captureState,
  onStartCapture,
  onStopCapture,
  onLoadSavedCapture,
  onDeleteSession,
  onDeleteSubject,
  onRefresh
}) {
  const [subjectId, setSubjectId] = useState("subject_001");
  const [sessionId, setSessionId] = useState("");
  const [selectedSession, setSelectedSession] = useState("");
  const [confirmDialog, setConfirmDialog] = useState(null);
  const confirmDialogRef = useRef(null);
  const confirmTriggerRef = useRef(null);
  const panelRef = useRef(null);

  useEffect(() => {
    const dialog = confirmDialogRef.current;

    if (confirmDialog && dialog && !dialog.open) {
      dialog.showModal();
    }
  }, [confirmDialog]);

  const selected = useMemo(
    () => parseSelectedSession(selectedSession),
    [selectedSession]
  );
  const isReplayMode = mode === "replay";
  const canStart =
    !isReplayMode && !captureState.activeCapture && ID_PATTERN.test(subjectId) &&
    (sessionId === "" || ID_PATTERN.test(sessionId));
  const hasSessions = captureState.sessions.length > 0;

  function handleStartCapture() {
    onStartCapture({
      subjectId,
      sessionId
    });
  }

  function handleDeleteSession() {
    if (!selected) {
      return;
    }

    confirmTriggerRef.current = document.activeElement;
    setConfirmDialog({
      tone: "danger",
      title: "Eliminar sesión guardada",
      body: `Se borrará la sesión ${selected.subjectId}/${selected.sessionId} de ml/data/real/.`,
      detail: "Esta acción elimina raw, CSV procesado y metadatos de la sesión.",
      confirmLabel: "Eliminar sesión",
      onConfirm: () => {
        onDeleteSession(selected);
        setSelectedSession("");
      }
    });
  }

  function handleDeleteSubject() {
    if (!selected) {
      return;
    }

    confirmTriggerRef.current = document.activeElement;
    setConfirmDialog({
      tone: "danger",
      title: "Eliminar sujeto anonimizado",
      body: `Se borrarán todas las sesiones de ${selected.subjectId}.`,
      detail: "Úsalo solo si el sujeto lo solicita o si la captura no debe conservarse.",
      confirmLabel: "Eliminar sujeto",
      onConfirm: () => {
        onDeleteSubject(selected.subjectId);
        setSelectedSession("");
      }
    });
  }

  function handleLoadSavedCapture() {
    if (!selected || !onLoadSavedCapture) {
      return;
    }

    onLoadSavedCapture(selected);
  }

  function handleConfirmDialog() {
    confirmDialog?.onConfirm();
    closeConfirmDialog();
  }

  function closeConfirmDialog() {
    const dialog = confirmDialogRef.current;

    if (dialog?.open) {
      dialog.close();
    } else {
      handleConfirmClosed();
    }
  }

  function handleConfirmClosed() {
    setConfirmDialog(null);

    window.requestAnimationFrame(() => {
      const trigger = confirmTriggerRef.current;

      if (trigger instanceof HTMLElement && !trigger.matches(":disabled")) {
        trigger.focus();
      } else {
        panelRef.current?.querySelector("select, button:not(:disabled), input:not(:disabled)")?.focus();
      }
    });
  }

  return (
    <section
      ref={panelRef}
      className={`capture-panel ${isReplayMode ? "library-mode" : "record-mode"}`}
      aria-busy={captureState.loading}
      aria-label={isReplayMode ? "Biblioteca local de capturas ECG" : "Guardado local de capturas ECG"}
    >
      <div className="capture-heading">
        <span>{isReplayMode ? "Biblioteca local" : "Guardado local"}</span>
        <strong>
          {isReplayMode
            ? "Carga una sesión guardada"
            : captureState.activeCapture
              ? `Guardando ${captureState.activeCapture.subject_id}/${captureState.activeCapture.session_id}`
              : "Sin captura activa"}
        </strong>
      </div>

      {!isReplayMode && (
        <div className="capture-form">
          <label className="capture-field">
            <span>Sujeto anonimizado</span>
            <input
              pattern="[a-zA-Z0-9_-]+"
              placeholder="subject_001"
              type="text"
              value={subjectId}
              onChange={(event) => setSubjectId(event.target.value.trim())}
            />
          </label>

          <label className="capture-field">
            <span>Sesión opcional</span>
            <input
              pattern="[a-zA-Z0-9_-]+"
              placeholder="auto: session_001"
              type="text"
              value={sessionId}
              onChange={(event) => setSessionId(event.target.value.trim())}
            />
          </label>

          <div className="capture-actions" role="group" aria-label="Acciones de guardado">
            <button
              className="control-button primary"
              disabled={!canStart || captureState.loading}
              type="button"
              onClick={handleStartCapture}
            >
              Iniciar guardado
            </button>
            <button
              className="control-button"
              disabled={!captureState.activeCapture || captureState.loading}
              type="button"
              onClick={onStopCapture}
            >
              Finalizar
            </button>
          </div>
        </div>
      )}

      <div className="capture-management">
        <label className="capture-field">
          <span>{isReplayMode ? "Sesión para replay" : "Captura guardada"}</span>
          <select
            disabled={!hasSessions || captureState.loading}
            value={selectedSession}
            onChange={(event) => setSelectedSession(event.target.value)}
          >
            <option value="">
              {hasSessions ? "Seleccionar sesión" : "Sin capturas locales"}
            </option>
            {captureState.sessions.map((session) => (
              <option
                key={`${session.subject_id}/${session.session_id}`}
                value={`${session.subject_id}/${session.session_id}`}
              >
                {formatSessionOption(session)}
              </option>
            ))}
          </select>
        </label>

        <div className="capture-actions danger" role="group" aria-label="Borrado de capturas">
          {isReplayMode && (
            <button
              className="control-button primary"
              disabled={!selected || captureState.loading}
              type="button"
              onClick={handleLoadSavedCapture}
            >
              Cargar en replay
            </button>
          )}
          <button
            className="control-button danger"
            disabled={!selected || captureState.loading}
            type="button"
            onClick={handleDeleteSession}
          >
            Eliminar sesión
          </button>
          <button
            className="control-button danger"
            disabled={!selected || captureState.loading}
            type="button"
            onClick={handleDeleteSubject}
          >
            Eliminar sujeto
          </button>
          <button
            className="control-button"
            disabled={captureState.loading}
            type="button"
            onClick={onRefresh}
          >
            Actualizar
          </button>
        </div>
      </div>

      {captureState.error && (
        <p className={`capture-message ${isReplayMode ? "notice" : "error"}`} role="alert">
          {isReplayMode
            ? "Biblioteca local no disponible. Puedes cargar un CSV manual."
            : captureState.error}
        </p>
      )}

      {captureState.lastAction && (
        <p className="capture-message success" role="status">
          {captureState.lastAction}
        </p>
      )}

      <dialog
        ref={confirmDialogRef}
        className="confirm-native-dialog"
        aria-describedby="capture-confirm-description"
        aria-labelledby="capture-confirm-title"
        role="alertdialog"
        onCancel={(event) => {
          event.preventDefault();
          closeConfirmDialog();
        }}
        onClose={handleConfirmClosed}
        onClick={(event) => {
          if (event.target === confirmDialogRef.current) {
            closeConfirmDialog();
          }
        }}
      >
        {confirmDialog && (
          <div
            className={`confirm-dialog ${confirmDialog.tone}`}
          >
            <span className="confirm-eyebrow">Confirmación requerida</span>
            <h2 id="capture-confirm-title">{confirmDialog.title}</h2>
            <p id="capture-confirm-description">{confirmDialog.body}</p>
            <small>{confirmDialog.detail}</small>
            <div className="confirm-actions">
              <button
                autoFocus
                className="control-button"
                type="button"
                onClick={closeConfirmDialog}
              >
                Cancelar
              </button>
              <button
                className="control-button danger"
                type="button"
                onClick={handleConfirmDialog}
              >
                {confirmDialog.confirmLabel}
              </button>
            </div>
          </div>
        )}
      </dialog>
    </section>
  );
}
