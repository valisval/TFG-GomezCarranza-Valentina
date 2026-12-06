// Meses y dias abreviados en español (Intl devuelve "may." con punto: se usan listas propias).
export const MONTHS_SHORT = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"];
export const MONTHS_LONG = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"];
export const WEEKDAYS_SHORT = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
export const WEEKDAYS_LONG = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];

/** "2026-05" -> "May" */
export const monthShort = (period) => MONTHS_SHORT[Number(period.slice(5, 7)) - 1];
/** "2026-05" -> "Mayo 2026" */
export const monthLong = (period) => `${MONTHS_LONG[Number(period.slice(5, 7)) - 1]} ${period.slice(0, 4)}`;

export const formatNumber = (value, digits = 0) =>
  Number(value).toLocaleString("es-AR", { minimumFractionDigits: 0, maximumFractionDigits: digits });
export const formatPct = (value) => `${formatNumber(value, 2)}%`;
export const formatDays = (value) => `${formatNumber(value, 1)} ${Number(value) === 1 ? "día" : "días"}`;
