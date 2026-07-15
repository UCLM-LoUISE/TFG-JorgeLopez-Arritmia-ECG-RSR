import { useEffect, useRef } from "react";
import { Icon } from "./Icons";

export function AppDialog({ open, title, eyebrow, onClose, className = "", children }) {
  const dialogRef = useRef(null);

  useEffect(() => {
    const dialog = dialogRef.current;

    if (!dialog) {
      return;
    }

    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  function handleBackdropClick(event) {
    if (event.target === dialogRef.current) {
      onClose();
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className={`app-dialog ${className}`}
      aria-labelledby={`${className || "app"}-dialog-title`}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={handleBackdropClick}
    >
      <div className="dialog-surface">
        <header className="dialog-header">
          <div>
            {eyebrow && <span className="section-eyebrow">{eyebrow}</span>}
            <h2 id={`${className || "app"}-dialog-title`}>{title}</h2>
          </div>
          <button className="icon-button" type="button" aria-label={`Cerrar ${title}`} onClick={onClose}>
            <Icon name="close" size={20} />
          </button>
        </header>
        <div className="dialog-body">{children}</div>
      </div>
    </dialog>
  );
}
