import api from "./axios";

/** Ausencias por estado: pending (por defecto), approved o rejected. */
export const listValidations = (status = "pending") =>
  api.get("/validations", { params: { status } }).then((res) => res.data);

// El comentario es obligatorio al rechazar (lo exige tambien el back) y opcional al aprobar.
// confirmMissingCertificate: confirmacion explicita para aprobar sin el certificado que el tipo exige.
export const approveValidation = (absenceId, comment = "", confirmMissingCertificate = false) =>
  api
    .put(`/validations/${absenceId}/approve`, { comment, confirm_missing_certificate: confirmMissingCertificate })
    .then((res) => res.data);

export const rejectValidation = (absenceId, comment) =>
  api.put(`/validations/${absenceId}/reject`, { comment }).then((res) => res.data);
