import { FileText, Paperclip, Trash2 } from "lucide-react";
import { useRef, useState } from "react";

import {
  ATTACHMENT_ACCEPT,
  ATTACHMENT_MAX_COUNT,
  ATTACHMENT_MAX_MB,
  deleteAttachment,
  downloadAttachment,
  formatSize,
  uploadAttachment,
  validateFile,
} from "../../api/attachments";
import { formatDateTime } from "../../constants/absences.js";
import { apiErrorMessage } from "../../utils/errors.js";
import Alert from "../ui/Alert.jsx";
import Card from "../ui/Card.jsx";

const TYPE_LABEL = { "application/pdf": "PDF", "image/jpeg": "JPG", "image/png": "PNG" };

/** Documentacion adjunta de una ausencia: lista, descarga controlada, carga y baja segun los permisos del detalle. */
export default function AttachmentsCard({ absence, onChanged }) {
  const inputRef = useRef(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const canAddMore = absence.can_upload && absence.attachments_count < ATTACHMENT_MAX_COUNT;

  const handleFile = async (event) => {
    const file = event.target.files?.[0];
    event.target.value = ""; // permite elegir el mismo archivo de nuevo
    if (!file) return;
    const problem = validateFile(file);
    if (problem) {
      setError(problem);
      return;
    }
    setBusy(true);
    setError("");
    try {
      await uploadAttachment(absence.id, file);
      await onChanged();
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo adjuntar el archivo"));
    } finally {
      setBusy(false);
    }
  };

  const handleDownload = async (attachment) => {
    setError("");
    try {
      await downloadAttachment(absence.id, attachment);
    } catch (err) {
      // la respuesta es un blob: se lee el texto para mostrar el mensaje del back
      const text = err.response?.data instanceof Blob ? await err.response.data.text().catch(() => "") : "";
      let detail = "";
      try {
        detail = JSON.parse(text).detail;
      } catch {
        // sin detalle legible
      }
      setError(detail || "No se pudo descargar el archivo");
    }
  };

  const handleDelete = async (attachment) => {
    if (!window.confirm(`¿Quitar "${attachment.filename}"?`)) return;
    setError("");
    try {
      await deleteAttachment(absence.id, attachment.id);
      await onChanged();
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo quitar el archivo"));
    }
  };

  return (
    <Card className="p-6">
      <div className="mb-3.5 flex items-center justify-between gap-3">
        <h2 className="text-body-l font-bold text-ink">Documentación adjunta</h2>
        {absence.absence_type.requires_certificate && (
          <span className="rounded-full bg-cyan px-2.5 py-0.5 text-label normal-case tracking-normal text-prussian">
            Requiere certificado
          </span>
        )}
      </div>

      {absence.certificate_missing && (
        <Alert variant="warning" className="mb-3">
          <strong>Falta el certificado.</strong>{" "}
          {absence.can_upload ? "Se puede adjuntar hasta que se resuelva la solicitud." : "Todavía no se adjuntó ninguno."}
        </Alert>
      )}

      {absence.attachments.length > 0 && (
        <ul className="space-y-2.5">
          {absence.attachments.map((attachment) => (
            <li key={attachment.id} className="flex items-center gap-3.5 rounded-xl border border-line bg-ivory p-3.5">
              <span className="flex h-[52px] w-11 shrink-0 flex-col items-center justify-center rounded-md border border-line bg-white font-mono text-[10px] font-bold text-rejected-fg">
                <FileText size={16} aria-hidden="true" />
                {TYPE_LABEL[attachment.content_type] ?? "ARCH"}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-body font-bold text-ink">{attachment.filename}</p>
                <p className="text-small text-ink-muted">
                  {formatSize(attachment.size_bytes)} · {formatDateTime(attachment.uploaded_at)} · {attachment.uploaded_by_name}
                </p>
              </div>
              <button type="button" onClick={() => handleDownload(attachment)} className="btn-secondary h-9 px-3.5 text-small">
                Descargar
              </button>
              {attachment.can_delete && (
                <button
                  type="button"
                  onClick={() => handleDelete(attachment)}
                  aria-label={`Quitar ${attachment.filename}`}
                  title="Quitar"
                  className="flex h-9 w-9 items-center justify-center rounded-control text-ink-muted transition-colors hover:bg-rejected-bg hover:text-rejected-fg"
                >
                  <Trash2 size={17} aria-hidden="true" />
                </button>
              )}
            </li>
          ))}
        </ul>
      )}

      {absence.attachments.length === 0 && absence.has_attachments && (
        <p className="text-body text-ink-muted">Tiene documentación adjunta. Solo la ven el empleado, HR Manager y Coordinador.</p>
      )}
      {!absence.has_attachments && !absence.certificate_missing && <p className="text-body text-ink-muted">Sin documentación adjunta.</p>}

      {error && (
        <Alert variant="error" className="mt-3">
          {error}
        </Alert>
      )}

      {absence.can_upload && (
        <div className="mt-4 border-t border-line pt-4">
          <input ref={inputRef} type="file" accept={ATTACHMENT_ACCEPT} onChange={handleFile} className="sr-only" id="attachment-input" />
          <button type="button" disabled={!canAddMore || busy} onClick={() => inputRef.current?.click()} className="btn-secondary">
            <Paperclip size={16} aria-hidden="true" />
            {busy ? "Subiendo..." : "Adjuntar archivo"}
          </button>
          <p className="mt-2 text-small text-ink-muted">
            PDF, JPG o PNG · hasta {ATTACHMENT_MAX_MB} MB · máximo {ATTACHMENT_MAX_COUNT} archivos
            {!canAddMore && absence.attachments_count >= ATTACHMENT_MAX_COUNT ? " (ya se alcanzó el máximo)" : ""}
          </p>
        </div>
      )}
    </Card>
  );
}
