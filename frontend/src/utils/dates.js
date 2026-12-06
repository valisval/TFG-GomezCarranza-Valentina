// Zona horaria del negocio: la misma que usa el backend (TIMEZONE). "Hoy" siempre se mide en Argentina,
// no en la zona del navegador.
export const BUSINESS_TIMEZONE = "America/Argentina/Buenos_Aires";

/** Fecha de hoy en Argentina como YYYY-MM-DD. */
export const todayInArgentina = () =>
  new Intl.DateTimeFormat("en-CA", { timeZone: BUSINESS_TIMEZONE, year: "numeric", month: "2-digit", day: "2-digit" }).format(
    new Date()
  );

/** Primer dia del mes de una fecha YYYY-MM-DD. */
export const firstOfMonth = (iso) => `${iso.slice(0, 8)}01`;
