// Interpreta los errores del back (FastAPI): `detail` puede ser un texto (403, 409, 400...) o, en los 422 de
// validacion, una lista con el campo (`loc`) y el motivo (`type`).

const FIELD_MESSAGES = {
  missing: () => "Campo obligatorio",
  string_too_short: (error) =>
    error.ctx?.min_length === 1 ? "Campo obligatorio" : `Debe tener al menos ${error.ctx?.min_length} caracteres`,
  string_too_long: (error) => `Debe tener como máximo ${error.ctx?.max_length} caracteres`,
  string_pattern_mismatch: () => "Formato inválido",
  date_from_datetime_parsing: () => "Fecha inválida",
  date_parsing: () => "Fecha inválida",
  int_parsing: () => "Valor inválido",
  literal_error: () => "Valor inválido",
  union_tag_invalid: () => "Valor inválido",
};

function describe(error) {
  if (error.type === "value_error" && /email/i.test(error.msg)) return "Email inválido";
  if (error.type === "value_error") return error.msg.replace(/^Value error, /, "");
  return (FIELD_MESSAGES[error.type] ?? (() => error.msg))(error);
}

/** Texto general del error (para mostrar arriba o cuando no hay un campo asociado). */
export function apiErrorMessage(err, fallback) {
  const detail = err.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) return describe(detail[0]);
  return fallback;
}

/** Errores de validacion por campo: { nombre_del_campo: "mensaje" } (solo los 422). */
export function fieldErrors(err) {
  const detail = err.response?.data?.detail;
  if (!Array.isArray(detail)) return {};
  return Object.fromEntries(detail.map((error) => [String(error.loc[error.loc.length - 1]), describe(error)]));
}
