import { Download, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { listAbsences } from "../api/absences";
import { exportCsv, getByArea, getByType, getSummary } from "../api/reports";
import BarsChart from "../components/charts/BarsChart.jsx";
import ChartCard from "../components/charts/ChartCard.jsx";
import { formatNumber, formatPct } from "../components/charts/format.js";
import IndexExplainer from "../components/reports/IndexExplainer.jsx";
import Kpi from "../components/reports/Kpi.jsx";
import ReportFilters from "../components/reports/ReportFilters.jsx";
import { downloadBlob } from "../components/reports/download.js";
import useReportFilters from "../components/reports/useReportFilters.js";
import Alert from "../components/ui/Alert.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import Card from "../components/ui/Card.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import StatusPill from "../components/ui/StatusPill.jsx";
import { Table, Td, Th, Tr } from "../components/ui/Table.jsx";
import { PATHS } from "../config/routes.js";
import { formatDate } from "../constants/absences.js";
import { periodLabel } from "../utils/periods.js";

const describe = (items, format) => items.map((item) => `${item.name}: ${format(item.value)}`).join("; ");

export default function Dashboard() {
  // El Dashboard filtra solo por periodo; Reportes suma area y tipo. Las cifras salen del mismo calculo.
  const filters = useReportFilters();
  const { period, periodError } = filters;
  const periodParams = { from: period.from, to: period.to };

  const [summary, setSummary] = useState(null);
  const [areas, setAreas] = useState([]);
  const [types, setTypes] = useState([]);
  const [absences, setAbsences] = useState([]);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    if (periodError) return undefined;
    let cancelled = false;
    setError("");
    const params = { from: period.from, to: period.to };
    Promise.all([getSummary(params), getByArea(params), getByType(params), listAbsences(params)])
      .then(([summaryData, areaData, typeData, absenceData]) => {
        if (cancelled) return;
        setSummary(summaryData);
        setAreas(areaData);
        setTypes(typeData);
        setAbsences(absenceData);
      })
      .catch(() => {
        if (!cancelled) setError("No se pudieron cargar los indicadores");
      });
    return () => {
      cancelled = true;
    };
  }, [period.from, period.to, periodError]);

  const handleExport = async () => {
    setExporting(true);
    try {
      downloadBlob(await exportCsv(periodParams), `reporte_ausencias_${period.from}_${period.to}.csv`);
    } catch {
      setError("No se pudo exportar el CSV");
    } finally {
      setExporting(false);
    }
  };

  const periodText = summary ? periodLabel(period, summary.effective_end) : periodLabel(period);
  const areaChart = areas.map((row) => ({ label: row.area, value: row.absenteeism_rate, name: row.area }));
  const typeChart = types.map((row) => ({ label: row.name, value: row.share_pct, name: row.name }));
  const latest = absences.slice(0, 5);

  return (
    <div>
      <PageHeader
        title="Dashboard"
        subtitle={`Resumen de ausentismo · ${periodText}`}
        actions={
          <>
            <button type="button" onClick={handleExport} disabled={exporting || Boolean(periodError)} className="btn-secondary">
              <Download size={16} strokeWidth={2.2} aria-hidden="true" />
              {exporting ? "Exportando…" : "Exportar CSV"}
            </button>
            <Link to={PATHS.ausenciasNueva} className="btn-primary">
              <Plus size={16} strokeWidth={2.4} aria-hidden="true" />
              Nueva ausencia
            </Link>
          </>
        }
      />

      <ReportFilters filters={filters}>
        <p className="w-full min-w-[240px] flex-[2] pb-2 text-small text-ink-muted">
          Los indicadores y el CSV se calculan sobre este período. El período en curso se mide hasta hoy.
        </p>
      </ReportFilters>

      {periodError && <Alert variant="error" className="mb-4">{periodError}</Alert>}
      {error && <Alert variant="error" className="mb-4">{error}</Alert>}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Kpi
          label="Ausencias computables"
          value={summary ? formatNumber(summary.computable_absences) : "-"}
          caption={
            summary
              ? `Aprobadas de los tipos del índice${summary.excluded_types.length ? `. No incluye: ${summary.excluded_types.map((type) => type.name).join(", ")}` : ""}`
              : undefined
          }
        />
        <Kpi label="Validaciones pendientes" value={summary ? formatNumber(summary.pending_validations) : "-"} caption="A hoy" />
        <Kpi label="Empleados activos" value={summary ? formatNumber(summary.active_employees) : "-"} caption="A hoy" />
        <Kpi
          label="Índice de ausentismo"
          value={summary ? formatPct(summary.absenteeism_rate) : "-"}
          caption={summary ? `${formatNumber(summary.absence_days)} días de ausencia ÷ ${formatNumber(summary.available_days)} días hábiles disponibles` : undefined}
        />
      </div>

      <IndexExplainer summary={summary} />

      <div className="mb-5 grid grid-cols-1 gap-4 lg:grid-cols-[1.5fr_1fr]">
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
            rows: areas.map((row) => ({
              area: row.area,
              rate: formatPct(row.absenteeism_rate),
              days: formatNumber(row.absence_days),
              available: formatNumber(row.available_days),
            })),
          }}
        >
          <BarsChart data={areaChart} format={formatPct} height={220} />
        </ChartCard>

        <ChartCard
          title="Tipos de ausencia"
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
            rows: types.map((row) => ({
              type: row.name,
              absences: formatNumber(row.absences),
              days: formatNumber(row.absence_days),
              share: `${formatNumber(row.share_pct, 1)}%`,
            })),
          }}
        >
          <BarsChart horizontal data={typeChart} format={(value) => `${formatNumber(value, 1)}%`} labelWidth={120} height={220} />
        </ChartCard>
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-line px-[22px] py-4">
          <h2 className="font-display text-h3 text-ink">Últimas ausencias del período</h2>
          <p className="mt-0.5 text-small text-ink-muted">De todos los estados y tipos; no son solo las computables.</p>
        </div>
        <div className="overflow-x-auto">
          <Table>
            <thead>
              <tr>
                <Th>Empleado</Th>
                <Th>Área</Th>
                <Th>Fechas</Th>
                <Th>Tipo</Th>
                <Th>Estado</Th>
              </tr>
            </thead>
            <tbody>
              {latest.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-body text-ink-muted">
                    No hay ausencias en este período
                  </td>
                </tr>
              )}
              {latest.map((absence) => {
                const fullName = `${absence.employee.first_name} ${absence.employee.last_name}`;
                return (
                  <Tr key={absence.id}>
                    <Td>
                      <div className="flex items-center gap-3">
                        <Avatar name={fullName} size={34} />
                        <span className="font-bold">{fullName}</span>
                      </div>
                    </Td>
                    <Td className="text-ink-muted">{absence.employee.area}</Td>
                    <Td className="whitespace-nowrap tabular-nums">
                      {formatDate(absence.start_date)} – {formatDate(absence.end_date)}
                    </Td>
                    <Td className="text-ink-muted">{absence.absence_type.name}</Td>
                    <Td>
                      <StatusPill status={absence.status} />
                    </Td>
                  </Tr>
                );
              })}
            </tbody>
          </Table>
        </div>
      </Card>
    </div>
  );
}
