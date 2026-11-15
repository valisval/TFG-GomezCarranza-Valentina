import api from "./axios";

export const uploadAttachment = (absenceId, file) => {
  const form = new FormData();
  form.append("file", file);
  return api.post(`/absences/${absenceId}/attachments`, form).then((res) => res.data);
};

export const deleteAttachment = (absenceId, attachmentId) =>
  api.delete(`/absences/${absenceId}/attachments/${attachmentId}`);

/** La descarga exige el token, asi que se pide como archivo y se guarda desde el navegador (no es un enlace directo). */
export async function downloadAttachment(absenceId, attachment) {
  const response = await api.get(`/absences/${absenceId}/attachments/${attachment.id}`, { responseType: "blob" });
  const url = URL.createObjectURL(response.data);
  const link = document.createElement("a");
  link.href = url;
  link.download = attachment.filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

// Mismos limites que el back (backend/app/config.py): se avisa antes de subir, pero el back vuelve a validar.
export const ATTACHMENT_MAX_MB = 3;
export const ATTACHMENT_MAX_COUNT = 3;
export const ATTACHMENT_ACCEPT = ".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png";

export const formatSize = (bytes) =>
  bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;

/** Chequeo rapido en el navegador (extension y tamano). El tipo real lo verifica el back por el contenido. */
export function validateFile(file) {
  if (!/\.(pdf|jpe?g|png)$/i.test(file.name)) return `"${file.name}": solo se admiten PDF, JPG o PNG`;
  if (file.size > ATTACHMENT_MAX_MB * 1024 * 1024) return `"${file.name}": supera el máximo de ${ATTACHMENT_MAX_MB} MB`;
  if (file.size === 0) return `"${file.name}" está vacío`;
  return null;
}
