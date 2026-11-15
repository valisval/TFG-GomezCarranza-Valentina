import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { listHolidays } from "../../api/holidays";
import { listMyAbsences } from "../../api/me";
import Card from "../ui/Card.jsx";
import { STATUS_DOT_CLASS, STATUS_LABEL } from "../ui/StatusPill.jsx";

const WEEKDAYS = ["L", "M", "M", "J", "V", "S", "D"];

const pad = (n) => String(n).padStart(2, "0");
const iso = (year, month, day) => `${year}-${pad(month + 1)}-${pad(day)}`;

const monthTitle = (year, month) =>
  new Date(year, month, 1).toLocaleDateString("es-AR", { month: "long", year: "numeric" }).toUpperCase();

/**
 * Calendario mensual con mis ausencias (puntos por estado) y los feriados que rigen para la empresa.
 * Los estados no dependen solo del color: hay leyenda y cada dia tiene su descripcion (tooltip y lector de pantalla).
 */
export default function MonthCalendar() {
  const today = new Date();
  const [cursor, setCursor] = useState({ year: today.getFullYear(), month: today.getMonth() });
  const [absences, setAbsences] = useState([]);
  const [holidays, setHolidays] = useState([]);
  const [error, setError] = useState("");

  const { year, month } = cursor;
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const from = iso(year, month, 1);
  const to = iso(year, month, daysInMonth);

  useEffect(() => {
    let cancelled = false;
    setError("");
    Promise.all([listMyAbsences({ from, to }), listHolidays(from, to)])
      .then(([absenceRows, holidayRows]) => {
        if (cancelled) return;
        setAbsences(absenceRows);
        setHolidays(holidayRows);
      })
      .catch(() => !cancelled && setError("No se pudo cargar el calendario"));
    return () => {
      cancelled = true;
    };
  }, [from, to]);

  const cells = useMemo(() => {
    const leading = (new Date(year, month, 1).getDay() + 6) % 7; // semana desde el lunes
    const list = Array.from({ length: leading }, () => null);
    for (let day = 1; day <= daysInMonth; day += 1) {
      const date = iso(year, month, day);
      list.push({
        day,
        date,
        weekend: [0, 6].includes(new Date(year, month, day).getDay()),
        statuses: [...new Set(absences.filter((a) => a.start_date <= date && a.end_date >= date).map((a) => a.status))],
        holidays: holidays.filter((h) => h.date === date),
      });
    }
    return list;
  }, [year, month, daysInMonth, absences, holidays]);

  const shift = (delta) => {
    const next = new Date(year, month + delta, 1);
    setCursor({ year: next.getFullYear(), month: next.getMonth() });
  };
  const todayIso = iso(today.getFullYear(), today.getMonth(), today.getDate());

  const describe = (cell) =>
    [
      ...cell.holidays.map((holiday) => holiday.name),
      ...cell.statuses.map((status) => `Ausencia ${STATUS_LABEL[status].toLowerCase()}`),
      cell.weekend && "Fin de semana",
      cell.date === todayIso && "Hoy",
    ]
      .filter(Boolean)
      .join(" · ");

  const navButton =
    "flex h-9 w-9 items-center justify-center rounded-control border border-prussian bg-white text-prussian transition-colors hover:bg-cyan";

  return (
    <Card className="p-6">
      <h2 className="mb-4 font-display text-h3 text-ink">Calendario</h2>

      <div className="mb-3 flex items-center justify-between">
        <button type="button" onClick={() => shift(-1)} aria-label="Mes anterior" className={navButton}>
          <ChevronLeft size={18} strokeWidth={2.4} aria-hidden="true" />
        </button>
        <p className="font-display text-body-l font-bold tracking-wide text-ink" aria-live="polite">
          {monthTitle(year, month)}
        </p>
        <button type="button" onClick={() => shift(1)} aria-label="Mes siguiente" className={navButton}>
          <ChevronRight size={18} strokeWidth={2.4} aria-hidden="true" />
        </button>
      </div>

      {error && <p className="mb-2 text-small font-bold text-error-fg">{error}</p>}

      <div className="grid grid-cols-7 gap-y-1 text-center">
        {WEEKDAYS.map((weekday, index) => (
          <div key={index} className="py-1 text-label text-ink-muted">
            {weekday}
          </div>
        ))}
        {cells.map((cell, index) =>
          cell ? (
            <div
              key={cell.date}
              title={describe(cell) || undefined}
              aria-label={`${cell.day} de ${monthTitle(year, month).toLowerCase()}${describe(cell) ? `. ${describe(cell)}` : ""}`}
              className={`mx-auto flex h-12 w-12 flex-col items-center justify-center rounded-control text-body ${
                cell.date === todayIso
                  ? `bg-prussian font-bold text-white ${cell.holidays.length ? "ring-2 ring-ice" : ""}`
                  : cell.holidays.length
                    ? "bg-ice font-bold text-prussian"
                    : cell.weekend
                      ? "bg-line/40 text-ink-muted"
                      : "text-ink"
              }`}
            >
              <span>{cell.day}</span>
              <span className="mt-0.5 flex h-1.5 gap-1">
                {cell.statuses.map((status) => (
                  <i key={status} className={`h-1.5 w-1.5 rounded-full ring-1 ring-white ${STATUS_DOT_CLASS[status]}`} />
                ))}
              </span>
            </div>
          ) : (
            <div key={`blank-${index}`} />
          )
        )}
      </div>

      <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1.5 border-t border-line pt-3 text-small text-ink-muted">
        <li className="flex items-center gap-1.5">
          <i className="h-3 w-3 rounded-[4px] bg-ice" /> Feriado
        </li>
        <li className="flex items-center gap-1.5">
          <i className="h-3 w-3 rounded-[4px] bg-line/40 ring-1 ring-line" /> Fin de semana
        </li>
        {Object.keys(STATUS_LABEL).map((status) => (
          <li key={status} className="flex items-center gap-1.5">
            <i className={`h-2 w-2 rounded-full ${STATUS_DOT_CLASS[status]}`} /> Ausencia {STATUS_LABEL[status].toLowerCase()}
          </li>
        ))}
      </ul>
    </Card>
  );
}
