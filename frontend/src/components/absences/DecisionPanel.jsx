import { Check, X } from "lucide-react";
import { useState } from "react";

import { approveValidation, rejectValidation } from "../../api/validations";
import { TEXTAREA } from "../common/ui.js";
import Alert from "../ui/Alert.jsx";
import Card from "../ui/Card.jsx";
import ConfirmDialog from "../ui/ConfirmDialog.jsx";
import { apiErrorMessage } from "../../utils/errors.js";

const COMMENT_MAX = 500;

/**
 * Panel de decision del validador. El comentario es opcional al aprobar y obligatorio al rechazar. Aprobar una ausencia
 * cuyo tipo exige certificado y no lo tiene pide una confirmacion explicita.
 */
export default function DecisionPanel({ absence, onDecided }) {
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmingMissingCertificate, setConfirmingMissingCertificate] = useState(false);

  const run = async (action, successText) => {
    setBusy(true);
    setError("");
    try {
      await action();
      setConfirmingMissingCertificate(false);
      await onDecided(successText);
    } catch (err) {
      // El back tambien exige la confirmacion (por si el certificado se quito mientras tanto)
      if (err.response?.status === 409 && err.response.headers?.["x-error-code"] === "certificate_missing") {
        setConfirmingMissingCertificate(true);
      } else {
        setError(apiErrorMessage(err, "No se pudo registrar la decisión"));
        setConfirmingMissingCertificate(false);
      }
    } finally {
      setBusy(false);
    }
  };

  const approve = (confirmed = false) => {
    if (absence.certificate_missing && !confirmed) {
      setConfirmingMissingCertificate(true);
      return;
    }
    run(() => approveValidation(absence.id, comment.trim(), confirmed), "La ausencia quedó aprobada.");
  };

  const reject = () => {
    if (!comment.trim()) {
      setCommentError("Indicá el motivo del rechazo");
      return;
    }
    run(() => rejectValidation(absence.id, comment.trim()), "La ausencia quedó rechazada.");
  };

  return (
    <Card className="p-[22px]">
      <h2 className="mb-3 text-body-l font-bold text-ink">Comentario del validador</h2>
      <label htmlFor="decision-comment" className="sr-only">
        Comentario del validador
      </label>
      <textarea
        id="decision-comment"
        rows={4}
        maxLength={COMMENT_MAX}
        value={comment}
        onChange={(event) => {
          setComment(event.target.value);
          setCommentError("");
        }}
        aria-invalid={Boolean(commentError)}
        aria-describedby="decision-comment-hint"
        placeholder="Agregá una nota sobre tu decisión…"
        className={`${TEXTAREA} ${commentError ? "!border-error-fg" : ""}`}
      />
      <p id="decision-comment-hint" className={`mt-1.5 text-small ${commentError ? "font-bold text-error-fg" : "text-ink-muted"}`} role={commentError ? "alert" : undefined}>
        {commentError || "Opcional al aprobar. Obligatorio al rechazar."} <span className="float-right tabular-nums">{comment.length}/{COMMENT_MAX}</span>
      </p>

      {absence.certificate_missing && (
        <Alert variant="warning" className="mt-3">
          Falta el certificado que exige este tipo de ausencia.
        </Alert>
      )}
      {error && (
        <Alert variant="error" className="mt-3">
          {error}
        </Alert>
      )}

      <button
        type="button"
        onClick={() => approve(false)}
        disabled={busy}
        className="mt-4 inline-flex h-[46px] w-full items-center justify-center gap-2 rounded-control bg-approved-fg font-bold text-white transition-colors hover:bg-[#165a3a] disabled:cursor-not-allowed disabled:opacity-45"
      >
        <Check size={17} strokeWidth={2.4} aria-hidden="true" />
        Aprobar
      </button>
      <button
        type="button"
        onClick={reject}
        disabled={busy}
        className="mt-2.5 inline-flex h-[46px] w-full items-center justify-center gap-2 rounded-control border border-rejected-fg bg-white font-bold text-rejected-fg transition-colors hover:bg-rejected-bg disabled:cursor-not-allowed disabled:opacity-45"
      >
        <X size={16} strokeWidth={2.4} aria-hidden="true" />
        Rechazar
      </button>

      {confirmingMissingCertificate && (
        <ConfirmDialog
          title="Aprobar sin certificado"
          confirmLabel="Aprobar sin certificado"
          busy={busy}
          onCancel={() => setConfirmingMissingCertificate(false)}
          onConfirm={() => approve(true)}
        >
          Este tipo de ausencia exige certificado y todavía no hay ninguno adjunto. ¿Querés aprobarla igual? Conviene dejar
          el motivo en el comentario.
        </ConfirmDialog>
      )}
    </Card>
  );
}
