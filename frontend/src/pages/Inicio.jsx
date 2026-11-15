import { ArrowRight, Clock } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getMyBalances, getMySummary } from "../api/me";
import MonthCalendar from "../components/home/MonthCalendar.jsx";
import Alert from "../components/ui/Alert.jsx";
import GlassPanel from "../components/ui/GlassPanel.jsx";
import HeroImage from "../components/ui/HeroImage.jsx";
import StatCard from "../components/ui/StatCard.jsx";
import { PATHS } from "../config/routes.js";
import { VACATION_CODE, formatDate } from "../constants/absences.js";
import { useAuth } from "../context/AuthContext.jsx";
import { apiErrorMessage } from "../utils/errors.js";

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Buenos días";
  if (hour < 20) return "Buenas tardes";
  return "Buenas noches";
}

function daysUntilLabel(days) {
  if (days === 0) return "HOY";
  if (days === 1) return "MAÑANA";
  return `${days} DÍAS`;
}

function monthLabel() {
  const label = new Date().toLocaleDateString("es-AR", { month: "long", year: "numeric" });
  return label.charAt(0).toUpperCase() + label.slice(1);
}

const plural = (count, one, many) => `${count} ${count === 1 ? one : many}`;

function pendingSentence(summary) {
  if (!summary) return "Cargando tu resumen…";
  const pending = summary.pending_absences;
  return pending > 0
    ? `Tenés ${plural(pending, "ausencia pendiente", "ausencias pendientes")} de aprobación.`
    : "No tenés ausencias pendientes de aprobación.";
}

export default function Inicio() {
  const { user } = useAuth();
  const [summary, setSummary] = useState(null);
  const [balances, setBalances] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getMySummary(), getMyBalances()])
      .then(([summaryData, balanceData]) => {
        setSummary(summaryData);
        setBalances(balanceData);
      })
      .catch((err) => setError(apiErrorMessage(err, "No se pudo cargar tu información")));
  }, []);

  const firstName = summary?.employee?.first_name ?? user?.full_name?.split(" ")[0] ?? "";
  const vacation = summary?.vacation;
  const overdrawn = vacation && vacation.available_days < 0;
  const otherQuotas = balances.filter(
    (balance) => balance.has_quota && balance.allocated_days !== null && balance.absence_type_code !== VACATION_CODE
  );
  const holiday = summary?.next_holiday;

  return (
    <div>
      <HeroImage name="home-greeting" className="mb-5 min-h-[230px] rounded-hero" contentClassName="flex min-h-[230px] items-end p-[22px]">
        <GlassPanel className="max-w-[470px] px-6 py-[22px]">
          <span className="mb-3 inline-block rounded-full bg-linen px-[11px] py-[5px] text-label uppercase text-linen-ink">
            Resumen · {monthLabel()}
          </span>
          <h1 className="font-display text-h1 leading-[1.1] text-prussian">
            {greeting()}, {firstName}
          </h1>
          <p className="mb-4 mt-2 text-body-l text-prussian">{pendingSentence(summary)}</p>
          <Link to={PATHS.misAusenciasNueva} className="btn-primary h-[42px]">
            Solicitar ausencia
            <ArrowRight size={16} strokeWidth={2.4} aria-hidden="true" />
          </Link>
        </GlassPanel>
      </HeroImage>

      {error && <Alert variant="error" className="mb-4">{error}</Alert>}
      {summary?.warnings?.map((warning) => (
        <Alert key={warning} variant="warning" className="mb-4">
          {warning}
        </Alert>
      ))}

      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-[340px_1fr]">
        <div className="flex flex-col gap-4">
          <StatCard
            title="Vacaciones"
            caption="Días disponibles"
            value={summary ? vacation?.available_days ?? "-" : "-"}
            valueClass={overdrawn ? "text-error-fg" : "text-ink"}
          >
            {overdrawn && (
              <Alert variant="error" className="mt-3">
                <strong>Saldo excedido:</strong> {plural(Math.abs(vacation.available_days), "día", "días")} de más. Consultá con RRHH.
              </Alert>
            )}
            {vacation && (
              <p className="mt-2 text-small text-ink-muted">
                Período {formatDate(vacation.period_start)} al {formatDate(vacation.period_end)} · {vacation.used_days} de{" "}
                {vacation.allocated_days} usados
              </p>
            )}
            {summary && !vacation && <p className="mt-2 text-small text-ink-muted">Sin tipo de vacaciones configurado</p>}
            {otherQuotas.length > 0 && (
              <ul className="mt-3 space-y-1.5 border-t border-line pt-3">
                {otherQuotas.map((balance) => (
                  <li key={balance.absence_type_id} className="flex items-center justify-between gap-3 text-small">
                    <span className="text-ink-muted">{balance.absence_type_name}</span>
                    <span className={`font-bold ${balance.available_days < 0 ? "text-error-fg" : "text-ink"}`}>
                      {balance.available_days} {balance.available_days === 1 ? "disponible" : "disponibles"} de {balance.allocated_days}
                      {balance.available_days < 0 && " (excedido)"}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </StatCard>

          <StatCard
            tone="warm"
            icon={<Clock size={16} strokeWidth={2.4} className="text-pending-dot" aria-hidden="true" />}
            title="Ausencias"
            caption="Pendientes de aprobación"
            value={summary?.pending_absences ?? "-"}
            to={`${PATHS.misAusencias}?status=pending`}
          />

          <StatCard
            title="Próximo feriado"
            badge={
              holiday?.kind === "no_laborable" && (
                <span className="rounded-full bg-cyan px-2.5 py-0.5 text-label normal-case tracking-normal text-prussian">
                  No laborable
                </span>
              )
            }
            captionClassName="text-small"
            caption={holiday ? `${holiday.name} · ${formatDate(holiday.date)}` : "Sin feriados cargados"}
            value={holiday ? daysUntilLabel(holiday.days_until) : "-"}
          >
            {holiday?.kind === "no_laborable" && (
              <p className="mt-2 text-small text-ink-muted">El descanso de este día depende del empleador.</p>
            )}
          </StatCard>
        </div>

        <MonthCalendar />
      </div>
    </div>
  );
}
