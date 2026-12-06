import { Download } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { listAbsenceTypes } from "../api/absenceTypes";
import { listAreas } from "../api/areas";
import {
  exportCsv,
  getByArea,
  getByType,
  getByWeekday,
  getEvolution,
  getPendingVacations,
  getSummary,
  getValidationTime,
} from "../api/reports";
import BarsChart from "../components/charts/BarsChart.jsx";
import ChartCard from "../components/charts/ChartCard.jsx";
import { WEEKDAYS_LONG, WEEKDAYS_SHORT, formatDays, formatNumber, formatPct, monthLong, monthShort } from "../components/charts/format.js";
import TrendChart from "../components/charts/TrendChart.jsx";
import Card from "../components/ui/Card.jsx";
import IndexExplainer from "../components/reports/IndexExplainer.jsx";
import Kpi from "../components/reports/Kpi.jsx";
import ReportFilters from "../components/reports/ReportFilters.jsx";
import { downloadBlob } from "../components/reports/download.js";
import useReportFilters from "../components/reports/useReportFilters.js";
import Alert from "../components/ui/Alert.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import { Table, Td, Th, Tr } from "../components/ui/Table.jsx";
import { formatDate } from "../constants/absences.js";
import { periodLabel } from "../utils/periods.js";

const describe = (items, format) => items.map((item) => `${item.name}: ${format(item.value)}`).join("; ");

export default function Reports() {
  const filters = useReportFilters();
  const { params, period, periodError, areaId } = filters;
  const [areas, setAreas] = useState([]);
  const [types, setTypes] = useState([]);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    listAreas().then(setAreas).catch(() => setError("No se pudieron cargar las áreas"));
    listAbsenceTypes()
      .then((rows) => setTypes(rows.filter((type) => type.counts_for_absenteeism)))
      .catch(() => setError("No se pudieron cargar los tipos de ausencia"));
  }, []);

  useEffect(() => {
    if (periodError) return undefined;
    let cancelled = false;
    setError("");
    Promise.all([
      getSummary(params),
      getEvolution(params),
      getByArea(params),
      getByType(params),
      getByWeekday(params),
      getValidationTime(params),
      getPendingVacations(params),
    ])
      .then(([summary, evolution, byArea, byType, byWeekday, validation, vacations]) => {
        if (!cancelled) setData({ summary, evolution, byArea, byType, byWeekday, validation, vacations });
      })
      .catch((err) => {
        if (!cancelled) setError(err.response?.data?.detail || "No se pudieron cargar los reportes");
      });
    return () => {
      cancelled = true;
    };
  }, [params, periodError]);

  const handleExport = async () => {
    setExporting(true);
    try {
      downloadBlob(await exportCsv(params), `reporte_ausencias_${period.from}_${period.to}.csv`);
    } catch (err) {
      setError(err.response?.data?.detail || "No se pudo exportar el CSV");
    } finally {
      setExporting(false);
    }
  };

  const { summary, evolution, byArea, byType, byWeekday, validation, vacations } = data ?? {};
  const periodText = summary ? periodLabel(period, summary.effective_end) : "";

  const evolutionChart = useMemo(
    () => (evolution ?? []).map((row) => ({ label: monthShort(row.period), value: row.absenteeism_rate, tooltipTitle: monthLong(row.period), name: monthLong(row.period) })),
    [evolution]
  );
  const evolutionPeriod = evolution?.length ? `${monthLong(evolution[0].period)} a ${monthLong(evolution[evolution.length - 1].period)}` : "";
  const areaChart = (byArea ?? []).map((row) => ({ label: row.area, value: row.absenteeism_rate, name: row.area }));
  const typeChart = (byType ?? []).map((row) => ({ label: row.name, value: row.share_pct, name: row.name }));
  const weekdayChart = (byWeekday ?? []).map((row) => ({ label: WEEKDAYS_SHORT[row.weekday], value: row.absences, tooltipTitle: WEEKDAYS_LONG[row.weekday], name: WEEKDAYS_LONG[row.weekday] }));
  const vacationChart = (vacations?.areas ?? []).map((row) => ({ label: row.area, value: row.pending_days, name: row.area }));
  const vacationPeriod = vacations?.period_start ? `período vigente ${formatDate(vacations.period_start)} al ${formatDate(vacations.period_end)}` : "";

  return (
    <div>
      <PageHeader
        title="Reportes"
        subtitle="Analizá la evolución del ausentismo"
        actions={
          <button type="button" onClick={handleExport} disabled={exporting || Boolean(periodError)} className="btn-secondary">
            <Download size={16} strokeWidth={2.2} aria-hidden="true" />
            {exporting ? "Exportando…" : "Exportar CSV"}
          </button>
        }
      />

      <ReportFilters filters={filters} areas={areas} types={types}>
        <p className="w-full text-small text-ink-muted">
          Los filtros se aplican a todo, incluido el CSV (que lista las ausencias de todos los estados). El período en curso
          se mide hasta hoy.
        </p>
      </ReportFilters>

      {periodError && <Alert variant="error" className="mb-4">{periodError}</Alert>}
      {error && <Alert variant="error" className="mb-4">{error}</Alert>}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi
          label="Índice de ausentismo"
          value={summary ? formatPct(summary.absenteeism_rate) : "-"}
          caption={summary ? `${formatNumber(summary.absence_days)} días de ausencia ÷ ${formatNumber(summary.available_days)} días hábiles disponibles` : undefined}
        />
        <Kpi label="Días perdidos" value={summary ? formatNumber(summary.absence_days) : "-"} caption="Días hábiles de ausencias aprobadas en el período" />
        <Kpi
          label="Ausencias computables"
          value={summary ? formatNumber(summary.computable_absences) : "-"}
          caption={
            summary
              ? `Aprobadas de los tipos del índice${summary.excluded_types.length ? `. No incluye: ${summary.excluded_types.map((type) => type.name).join(", ")}` : ""}`
              : undefined
          }
        />
        <Kpi label="Duración promedio" value={summary ? formatDays(summary.average_duration_days) : "-"} caption="Días hábiles por ausencia computable" />
      </div>

      <IndexExplainer summary={summary} />

      {data && (
        <>
          <div className="mb-5 grid grid-cols-1 gap-4 lg:grid-cols-[1.4fr_1fr]">
            <ChartCard
              title="Evolución mensual del índice de ausentismo"
              unit="% de días hábiles disponibles"
              period={`12 meses: ${evolutionPeriod}`}
              summary={`Índice de ausentismo por mes. ${describe(evolutionChart, formatPct)}`}
              table={{
                columns: [
                  { key: "month", label: "Mes" },
                  { key: "rate", label: "Índice (%)", align: "right" },
                  { key: "days", label: "Días perdidos", align: "right" },
                  { key: "available", label: "Días disponibles", align: "right" },
                ],
                rows: evolution.map((row) => ({
                  month: monthLong(row.period),
                  rate: formatPct(row.absenteeism_rate),
                  days: formatNumber(row.absence_days),
                  available: formatNumber(row.available_days),
                })),
              }}
              note="Termina en el fin del período elegido (como máximo, el mes en curso) y respeta los filtros de área y tipo."
            >
              <TrendChart data={evolutionChart} format={formatPct} />
            </ChartCard>

            <ChartCard
              title="Índice de ausentismo por área"
              unit="% de días hábiles disponibles del área"
              period={periodText}
              empty={areaChart.length === 0}
              summary={`Índice por área. ${describe(areaChart, formatPct)}`}
              table={{
                columns: [
                  { key: "area", label: "Área" },
                  { key: "rate", label: "Índice (%)", align: "right" },
                  { key: "days", label: "Días perdidos", align: "right" },
                  { key: "available", label: "Días disponibles", align: "right" },
                ],
                rows: (byArea ?? []).map((row) => ({
                  area: row.area,
                  rate: formatPct(row.absenteeism_rate),
                  days: formatNumber(row.absence_days),
                  available: formatNumber(row.available_days),
                })),
              }}
              note="Se compara el índice y no la cantidad porque las áreas tienen distinta cantidad de empleados."
            >
              <BarsChart data={areaChart} format={formatPct} />
            </ChartCard>
          </div>

          <div className="mb-5 grid grid-cols-1 gap-4 lg:grid-cols-2">
            <ChartCard
              title="Distribución por tipo de ausencia"
              unit="% de las ausencias computables"
              period={periodText}
              empty={typeChart.length === 0}
              summary={`Distribución por tipo. ${describe(typeChart, (value) => `${formatNumber(value, 1)}%`)}`}
              table={{
                columns: [
                  { key: "type", label: "Tipo" },
                  { key: "absences", label: "Ausencias", align: "right" },
                  { key: "days", label: "Días", align: "right" },
                  { key: "share", label: "%", align: "right" },
                ],
                rows: (byType ?? []).map((row) => ({
                  type: row.name,
                  absences: formatNumber(row.absences),
                  days: formatNumber(row.absence_days),
                  share: `${formatNumber(row.share_pct, 1)}%`,
                })),
              }}
            >
              <BarsChart horizontal data={typeChart} format={(value) => `${formatNumber(value, 1)}%`} labelWidth={190} />
            </ChartCard>

            <ChartCard
              title="Ausencias por día de la semana de inicio"
              unit="cantidad de ausencias computables"
              period={periodText}
              empty={weekdayChart.every((row) => row.value === 0)}
              summary={`Ausencias por día de inicio. ${describe(weekdayChart, (value) => formatNumber(value))}`}
              table={{
                columns: [
                  { key: "day", label: "Día" },
                  { key: "absences", label: "Ausencias", align: "right" },
                ],
                rows: weekdayChart.map((row) => ({ day: row.name, absences: formatNumber(row.value) })),
              }}
              note="Cuenta las ausencias que empiezan dentro del período."
            >
              <BarsChart data={weekdayChart} format={(value) => formatNumber(value)} />
            </ChartCard>
          </div>

          <Card className="mb-5 overflow-hidden">
            <div className="border-b border-line px-[22px] py-4">
              <h2 className="font-display text-h3 text-ink">Resultados por área</h2>
              <p className="mt-0.5 text-small text-ink-muted">{periodText}</p>
            </div>
            <div className="overflow-x-auto">
              <Table>
                <thead>
                  <tr>
                    <Th>Área</Th>
                    <Th>Tipo más frecuente</Th>
                    <Th align="right">Total</Th>
                    <Th align="right">Días</Th>
                    <Th align="right">Índice</Th>
                  </tr>
                </thead>
                <tbody>
                  {byArea.length === 0 && (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-body text-ink-muted">
                        Sin datos para este período
                      </td>
                    </tr>
                  )}
                  {byArea.map((row) => (
                    <Tr key={row.area}>
                      <Td className="font-bold">{row.area}</Td>
                      <Td className="text-ink-muted">{row.top_type ?? "—"}</Td>
                      <Td align="right" className="tabular-nums">{formatNumber(row.computable_absences)}</Td>
                      <Td align="right" className="tabular-nums">{formatNumber(row.absence_days)}</Td>
                      <Td align="right" className="font-bold tabular-nums">{formatPct(row.absenteeism_rate)}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
            </div>
          </Card>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card as="section" aria-labelledby="validation-title" className="p-[22px]">
              <h2 id="validation-title" className="font-display text-h3 text-ink">
                Tiempo promedio de validación
              </h2>
              <p className="mt-0.5 text-small text-ink-muted">días hábiles desde el registro hasta la resolución · {periodText}</p>
              <p className="my-4 font-display text-kpi tabular-nums text-ink">
                {validation.average_business_days === null ? "-" : formatDays(validation.average_business_days)}
              </p>
              <p className="mb-3 text-small text-ink-muted">
                {validation.validations === 0
                  ? "No hubo validaciones resueltas en el período."
                  : `${formatNumber(validation.validations)} ${validation.validations === 1 ? "validación resuelta" : "validaciones resueltas"} en el período, de todos los tipos de ausencia.`}
              </p>
              {validation.by_validator.length > 0 && (
                <div className="overflow-x-auto rounded-control border border-line">
                  <Table>
                    <caption className="sr-only">Tiempo promedio de validación por validador, en días hábiles</caption>
                    <thead>
                      <tr>
                        <Th>Validador</Th>
                        <Th align="right">Validaciones</Th>
                        <Th align="right">Promedio (días hábiles)</Th>
                      </tr>
                    </thead>
                    <tbody>
                      {validation.by_validator.map((row) => (
                        <Tr key={row.validator_name}>
                          <Td className="font-bold">{row.validator_name}</Td>
                          <Td align="right" className="tabular-nums">{formatNumber(row.validations)}</Td>
                          <Td align="right" className="tabular-nums">{formatNumber(row.average_business_days, 1)}</Td>
                        </Tr>
                      ))}
                    </tbody>
                  </Table>
                </div>
              )}
              <p className="mt-3 text-small text-ink-muted">Se ordena por nombre, no por rapidez.</p>
            </Card>

            <ChartCard
              title="Vacaciones pendientes de gozar por área"
              unit="días de vacaciones sin usar"
              period={vacationPeriod}
              empty={vacationChart.length === 0}
              summary={`Vacaciones pendientes por área. ${describe(vacationChart, (value) => `${formatNumber(value)} días`)}`}
              table={{
                columns: [
                  { key: "area", label: "Área" },
                  { key: "employees", label: "Empleados", align: "right" },
                  { key: "allocated", label: "Asignados", align: "right" },
                  { key: "used", label: "Usados", align: "right" },
                  { key: "pending", label: "Pendientes", align: "right" },
                ],
                rows: (vacations?.areas ?? []).map((row) => ({
                  area: row.area,
                  employees: formatNumber(row.employees),
                  allocated: formatNumber(row.allocated_days),
                  used: formatNumber(row.used_days),
                  pending: formatNumber(row.pending_days),
                })),
              }}
              note={`Empleados activos${areaId ? " del área elegida" : ""}. No depende del período ni del tipo elegidos: siempre es el período vigente a hoy.`}
            >
              <BarsChart data={vacationChart} format={(value) => formatNumber(value)} />
            </ChartCard>
          </div>
        </>
      )}
    </div>
  );
}
