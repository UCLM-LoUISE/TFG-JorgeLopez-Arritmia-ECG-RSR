import { useEffect, useRef } from "react";
import { Icon } from "./Icons";

let scrollLocks = 0, previousOverflow;

export function AppDialog({ open, title, eyebrow, onClose, className = "", descriptionId, initialFocusRef, children }) {
  const dialogRef = useRef(null);
  const openerRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    if (scrollLocks++ === 0) {
      previousOverflow = document.documentElement.style.overflow;
      document.documentElement.style.overflow = 'hidden';
    }
    return () => { if (--scrollLocks === 0) document.documentElement.style.overflow = previousOverflow; };
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;

    if (!dialog) {
      return;
    }

    if (open && !dialog.open) {
      openerRef.current = document.activeElement;
      dialog.showModal();
      initialFocusRef?.current?.focus({ preventScroll: true });
    } else if (!open && dialog.open) {
      dialog.close();
      if (openerRef.current?.isConnected) openerRef.current.focus();
    }
  }, [open, initialFocusRef]);

  function keepFocusInDialog(event) {
    if (event.key !== "Tab") return;
    const dialog = dialogRef.current;
    const controls = [...dialog.querySelectorAll(
      'button, a[href], input, select, textarea, summary, [tabindex]'
    )].filter(element => !element.disabled && element.tabIndex >= 0 && element.getClientRects().length);
    const first = controls[0], last = controls.at(-1);
    if (!first) { event.preventDefault(); dialog.focus(); return; }
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault(); last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault(); first.focus();
    }
  }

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
      aria-describedby={descriptionId}
      onKeyDown={keepFocusInDialog}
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
