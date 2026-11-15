import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { listAbsences } from "../api/absences";
import { exportCsv, getByArea, getSummary } from "../api/reports";
import { PATHS } from "../config/routes.js";

const KPI_CARDS = [
  { key: "total_absences", label: "Total ausencias", suffix: "", scope: "period" },
  { key: "pending_validations", label: "Validaciones pendientes", suffix: "", scope: "today" },
  { key: "active_employees", label: "Empleados activos", suffix: "", scope: "today" },
  { key: "absenteeism_rate", label: "Índice de ausentismo", suffix: "%", scope: "period" },
];

const PRESETS = [
  { value: "current_month", label: "Mes actual" },
  { value: "previous_month", label: "Mes anterior" },
  { value: "last_3_months", label: "Últimos 3 meses" },
  { value: "year_to_date", label: "Año en curso" },
  { value: "custom", label: "Personalizado" },
];

const pad = (n) => String(n).padStart(2, "0");
const toIso = (date) => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;

// Devuelve { from, to } en YYYY-MM-DD para cada preset (el back mide el periodo en curso hasta hoy)
function presetRange(preset, today = new Date()) {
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

const PIE_COLORS = ["#2E5FA3", "#F59E0B", "#22C55E", "#EF4444", "#8B5CF6", "#0EA5E9"];
const OTHERS_COLOR = "#94A3B8";
const MAX_PIE_SLICES = 5;
const AVATAR_COLORS = ["#2E5FA3", "#0EA5E9", "#22C55E", "#F59E0B", "#8B5CF6", "#EF4444"];

const STATUS_LABELS = {
  pending: "Pendiente",
  approved: "Aprobada",
  rejected: "Rechazada",
};

const STATUS_STYLES = {
  pending: "bg-[#FEF3E2] text-[#D97A0B]",
  approved: "bg-[#E7F8EF] text-[#16A34A]",
  rejected: "bg-[#FDECEC] text-[#DC2626]",
};

const CARD = "rounded-2xl border border-[#e9eef4] bg-white shadow-[0_1px_3px_rgba(15,23,42,0.04)]";

const formatDate = (iso) => {
  const [year, month, day] = iso.split("-");
  return `${day}/${month}/${year}`;
};

const initials = (name) =>
  name
    .split(" ")
    .map((word) => word[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

const periodLabel = ({ from, to }, effectiveEnd) => {
  const shownEnd = effectiveEnd && effectiveEnd < to ? effectiveEnd : to;
  const label = `${formatDate(from)} al ${formatDate(shownEnd)}`;
  return effectiveEnd && effectiveEnd < to ? `${label} (medido hasta hoy)` : label;
};

function buildPieSlices(absences) {
  const counts = {};
  absences.forEach((absence) => {
    const name = absence.absence_type.name;
    counts[name] = (counts[name] || 0) + 1;
  });

  const sorted = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  const top = sorted.slice(0, MAX_PIE_SLICES);
  const othersCount = sorted.slice(MAX_PIE_SLICES).reduce((sum, [, count]) => sum + count, 0);

  const slices = top.map(([name, count], index) => ({
    name,
    count,
    color: PIE_COLORS[index % PIE_COLORS.length],
  }));
  if (othersCount) slices.push({ name: "Otros", count: othersCount, color: OTHERS_COLOR });

  const total = slices.reduce((sum, slice) => sum + slice.count, 0);
  return slices.map((slice) => ({ ...slice, pct: total ? (slice.count / total) * 100 : 0 }));
}

function conicGradient(slices) {
  let start = 0;
  const stops = slices.map((slice) => {
    const end = start + slice.pct;
    const stop = `${slice.color} ${start}% ${end}%`;
    start = end;
    return stop;
  });
  return `conic-gradient(${stops.join(",")})`;
}

export default function Dashboard() {
  const [preset, setPreset] = useState("current_month");
  const [custom, setCustom] = useState(() => presetRange("current_month"));
  const [summary, setSummary] = useState(null);
  const [areas, setAreas] = useState([]);
  const [absences, setAbsences] = useState([]);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  const period = useMemo(() => (preset === "custom" ? custom : presetRange(preset)), [preset, custom]);
  const periodError = !period.from || !period.to ? "Elegí las dos fechas" : period.to < period.from ? "La fecha final no puede ser anterior a la inicial" : "";

  useEffect(() => {
    if (periodError) return undefined;
    let cancelled = false;
    setError("");
    Promise.all([getSummary(period), getByArea(period), listAbsences(period)])
      .then(([summaryData, areaData, absenceData]) => {
        if (cancelled) return;
        setSummary(summaryData);
        setAreas(areaData);
        setAbsences(absenceData);
      })
      .catch(() => {
        if (!cancelled) setError("No se pudieron cargar los indicadores");
      });
    return () => {
      cancelled = true;
    };
  }, [period, periodError]);

  const pieSlices = useMemo(() => buildPieSlices(absences.filter((absence) => absence.status !== "rejected")), [absences]);
  const maxAreaTotal = Math.max(1, ...areas.map((item) => item.total_absences));
  const latest = absences.slice(0, 5);

  const handleExport = async () => {
    setExporting(true);
    try {
      const blob = await exportCsv(period);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `reporte_ausencias_${period.from}_${period.to}.csv`;
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setError("No se pudo exportar el CSV");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[23px] font-bold tracking-tight text-slate-900">Dashboard</h1>
          <p className="mt-1 text-[13.5px] text-[#8492a6]">Resumen de ausentismo · {periodLabel(period, summary?.effective_end)}</p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={handleExport}
            disabled={exporting || Boolean(periodError)}
            className="btn-secondary h-10"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3" />
            </svg>
            Exportar CSV
          </button>
          <Link
            to={PATHS.ausenciasNueva}
            className="btn-primary h-10"
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 5v14M5 12h14" />
            </svg>
            Nueva ausencia
          </Link>
        </div>
      </div>

      <div className={`${CARD} mb-5 flex flex-wrap items-end gap-4 p-4`}>
        <div>
          <label htmlFor="period-preset" className="mb-1 block text-[12.5px] font-medium text-[#8492a6]">
            Período
          </label>
          <select
            id="period-preset"
            value={preset}
            onChange={(event) => setPreset(event.target.value)}
            className="h-11 min-w-[180px] rounded-lg border border-[#d9e0ea] bg-white px-3 text-[14px] text-slate-800"
          >
            {PRESETS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>
        {preset === "custom" && (
          <>
            <div>
              <label htmlFor="period-from" className="mb-1 block text-[12.5px] font-medium text-[#8492a6]">
                Desde
              </label>
              <input
                id="period-from"
                type="date"
                value={custom.from}
                max={custom.to || undefined}
                onChange={(event) => setCustom({ ...custom, from: event.target.value })}
                className="h-11 rounded-lg border border-[#d9e0ea] bg-white px-3 text-[14px] text-slate-800"
              />
            </div>
            <div>
              <label htmlFor="period-to" className="mb-1 block text-[12.5px] font-medium text-[#8492a6]">
                Hasta
              </label>
              <input
                id="period-to"
                type="date"
                value={custom.to}
                min={custom.from || undefined}
                onChange={(event) => setCustom({ ...custom, to: event.target.value })}
                className="h-11 rounded-lg border border-[#d9e0ea] bg-white px-3 text-[14px] text-slate-800"
              />
            </div>
          </>
        )}
        <p className="pb-2 text-[12.5px] text-[#8492a6]">
          Los indicadores y el CSV se calculan sobre este período. El período en curso se mide hasta hoy.
        </p>
      </div>

      {periodError && <p className="mb-4 text-sm text-red-600" role="alert">{periodError}</p>}
      {error && <p className="mb-4 text-sm text-red-600" role="alert">{error}</p>}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {KPI_CARDS.map((card) => (
          <div key={card.key} className={`${CARD} p-5`}>
            <p className="mb-3 text-[12.5px] font-medium text-[#8492a6]">{card.label}</p>
            <p className="text-[30px] font-bold leading-none tracking-tight text-slate-900">
              {summary ? `${summary[card.key]}${card.suffix}` : "-"}
            </p>
            <p className="mt-2 text-[12px] text-[#8492a6]">
              {card.scope === "today"
                ? "A hoy"
                : card.key === "absenteeism_rate" && summary
                  ? `${summary.absence_days} días de ausencia ÷ ${summary.available_days} días hábiles disponibles`
                  : "Pendientes y aprobadas del período"}
            </p>
          </div>
        ))}
      </div>

      {summary && (
        <div className={`${CARD} mb-5 p-[22px]`}>
          <h2 className="mb-1 text-[15px] font-bold text-slate-900">Qué mide el índice de ausentismo</h2>
          <p className="mb-3 text-[12.5px] text-[#8492a6]">
            Días hábiles de ausencias aprobadas ÷ días hábiles disponibles de los empleados activos, en el período.
            Solo suman los tipos marcados como incluidos.
          </p>
          <div className="flex flex-col gap-3 sm:flex-row sm:gap-10">
            <div>
              <p className="mb-1.5 text-[12px] font-semibold uppercase tracking-wider text-[#16A34A]">Incluidos</p>
              <ul className="flex flex-wrap gap-2" aria-label="Tipos incluidos en el índice">
                {summary.included_types.length === 0 && <li className="text-sm text-[#8492a6]">Ninguno</li>}
                {summary.included_types.map((type) => (
                  <li key={type.code} className="rounded-full bg-[#E7F8EF] px-3 py-1 text-[12.5px] font-medium text-[#16A34A]">
                    {type.name}
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <p className="mb-1.5 text-[12px] font-semibold uppercase tracking-wider text-[#8492a6]">
                No incluidos (ausencias planificadas)
              </p>
              <ul className="flex flex-wrap gap-2" aria-label="Tipos excluidos del índice">
                {summary.excluded_types.length === 0 && <li className="text-sm text-[#8492a6]">Ninguno</li>}
                {summary.excluded_types.map((type) => (
                  <li key={type.code} className="rounded-full bg-[#f1f5f9] px-3 py-1 text-[12.5px] font-medium text-slate-600">
                    {type.name}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      <div className="mb-5 grid grid-cols-1 gap-4 lg:grid-cols-[1.5fr_1fr]">
        <div className={`${CARD} p-[22px]`}>
          <h2 className="mb-5 text-[15px] font-bold text-slate-900">Ausencias por área <span className="text-[12px] font-normal text-[#8492a6]">· período elegido</span></h2>
          {areas.length === 0 ? (
            <p className="text-sm text-[#8492a6]">Sin datos para mostrar</p>
          ) : (
            <div className="flex h-[220px] items-end gap-6 px-3">
              {areas.map((item) => (
                <div key={item.area} className="flex h-full flex-1 flex-col items-center justify-end">
                  <span className="mb-2 text-[15px] font-bold text-brand">{item.total_absences}</span>
                  <div
                    className="w-full max-w-[84px] rounded-t-lg bg-gradient-to-b from-brand-light to-brand"
                    style={{ height: `${(item.total_absences / maxAreaTotal) * 75}%` }}
                  />
                  <span className="mt-2.5 text-center text-[12.5px] font-medium text-slate-500">{item.area}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className={`${CARD} p-[22px]`}>
          <h2 className="mb-5 text-[15px] font-bold text-slate-900">Tipos de ausencia <span className="text-[12px] font-normal text-[#8492a6]">· período elegido</span></h2>
          {pieSlices.length === 0 ? (
            <p className="text-sm text-[#8492a6]">Sin datos para mostrar</p>
          ) : (
            <div className="flex items-center gap-5">
              <div
                className="h-32 w-32 shrink-0 rounded-full"
                style={{ background: conicGradient(pieSlices) }}
              />
              <ul className="flex flex-1 flex-col gap-2">
                {pieSlices.map((slice) => (
                  <li key={slice.name} className="flex items-center gap-2 text-[12.5px]">
                    <span className="h-2.5 w-2.5 shrink-0 rounded-[3px]" style={{ background: slice.color }} />
                    <span className="flex-1 text-slate-600">{slice.name}</span>
                    <span className="font-semibold text-slate-800">{Math.round(slice.pct)}%</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      <div className={`${CARD} overflow-hidden`}>
        <h2 className="border-b border-[#eef2f7] px-[22px] py-[18px] text-[15px] font-bold text-slate-900">
          Últimas ausencias del período
        </h2>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse">
            <thead>
              <tr className="bg-[#fbfcfe]">
                {["Empleado", "Área", "Fechas", "Tipo", "Estado"].map((heading) => (
                  <th
                    key={heading}
                    className="px-4 py-3 text-left text-[11.5px] font-semibold uppercase tracking-wider text-[#8492a6] first:pl-[22px]"
                  >
                    {heading}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {latest.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-[22px] py-6 text-sm text-[#8492a6]">
                    No hay ausencias en este período
                  </td>
                </tr>
              )}
              {latest.map((absence, index) => {
                const fullName = `${absence.employee.first_name} ${absence.employee.last_name}`;
                return (
                  <tr key={absence.id} className="border-t border-[#eef2f7] hover:bg-[#fbfcfe]">
                    <td className="py-3 pl-[22px] pr-4">
                      <div className="flex items-center gap-3">
                        <div
                          className="flex h-[34px] w-[34px] shrink-0 items-center justify-center rounded-full text-xs font-semibold text-white"
                          style={{ background: AVATAR_COLORS[index % AVATAR_COLORS.length] }}
                        >
                          {initials(fullName)}
                        </div>
                        <span className="text-[13.5px] font-semibold text-slate-800">{fullName}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-[13px] text-slate-600">{absence.employee.area}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-[13px] text-slate-600">
                      {formatDate(absence.start_date)} - {formatDate(absence.end_date)}
                    </td>
                    <td className="px-4 py-3 text-[13px] text-slate-600">{absence.absence_type.name}</td>
                    <td className="px-4 py-3">
                      <span className={`rounded-full px-3 py-1 text-xs font-semibold ${STATUS_STYLES[absence.status]}`}>
                        {STATUS_LABELS[absence.status] ?? absence.status}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
