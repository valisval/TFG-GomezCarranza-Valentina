import { useEffect, useRef } from "react";

import Card from "./Card.jsx";

/** Dialogo de confirmacion explicita. Se cierra con Esc o con "Cancelar". */
export default function ConfirmDialog({ title, children, confirmLabel, cancelLabel = "Cancelar", busy = false, onConfirm, onCancel }) {
  const cancelRef = useRef(null);

  useEffect(() => {
    cancelRef.current?.focus();
    const onKey = (event) => event.key === "Escape" && onCancel();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onCancel]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-prussian/45 px-4" role="presentation">
      <Card className="w-full max-w-md p-6" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title">
        <h2 id="confirm-title" className="font-display text-h3 text-ink">
          {title}
        </h2>
        <div className="mt-2 text-body text-ink-muted">{children}</div>
        <div className="mt-6 flex flex-wrap justify-end gap-3">
          <button ref={cancelRef} type="button" onClick={onCancel} className="btn-secondary">
            {cancelLabel}
          </button>
          <button type="button" onClick={onConfirm} disabled={busy} className="btn-primary">
            {busy ? "Procesando..." : confirmLabel}
          </button>
        </div>
      </Card>
    </div>
  );
}
