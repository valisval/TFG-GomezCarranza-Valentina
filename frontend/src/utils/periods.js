// Periodos de los indicadores (Dashboard y Reportes). El back mide el periodo en curso hasta hoy.
import { formatDate } from "../constants/absences.js";

export const PRESETS = [
  { value: "current_month", label: "Mes actual" },
  { value: "previous_month", label: "Mes anterior" },
  { value: "last_3_months", label: "Últimos 3 meses" },
  { value: "year_to_date", label: "Año en curso" },
  { value: "custom", label: "Personalizado" },
];

const pad = (n) => String(n).padStart(2, "0");
const toIso = (date) => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;

/** { from, to } en YYYY-MM-DD para cada preset. */
export function presetRange(preset, today = new Date()) {
  const year = today.getFullYear();
  const month = today.getMonth();
  switch (preset) {
    case "previous_month":
      return { from: toIso(new Date(year, month - 1, 1)), to: toIso(new Date(year, month, 0)) };
    case "last_3_months":
      return { from: toIso(new Date(year, month - 2, 1)), to: toIso(new Date(year, month + 1, 0)) };
    case "year_to_date":
      return { from: toIso(new Date(year, 0, 1)), to: toIso(new Date(year, 11, 31)) };
    default:
      return { from: toIso(new Date(year, month, 1)), to: toIso(new Date(year, month + 1, 0)) };
  }
}

/** "01/11/2026 al 30/11/2026 (medido hasta hoy)" */
export function periodLabel({ from, to }, effectiveEnd) {
  const cut = effectiveEnd && effectiveEnd < to;
  const label = `${formatDate(from)} al ${formatDate(cut ? effectiveEnd : to)}`;
  return cut ? `${label} (medido hasta hoy)` : label;
}
