import { CircleCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { listValidations } from "../api/validations";
import Alert from "../components/ui/Alert.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import Card from "../components/ui/Card.jsx";
import EmptyState from "../components/ui/EmptyState.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import StatusPill from "../components/ui/StatusPill.jsx";
import { PATHS } from "../config/routes.js";
import { daysLabel, formatDate, formatDateTime } from "../constants/absences.js";
import { apiErrorMessage } from "../utils/errors.js";

const TABS = [
  { id: "pending", label: "Pendientes" },
  { id: "approved", label: "Aprobadas" },
  { id: "rejected", label: "Rechazadas" },
];

const EMPTY = {
  pending: { title: "No hay validaciones pendientes", text: "Todas las solicitudes han sido procesadas." },
  approved: { title: "Todavía no hay ausencias aprobadas", text: "Las que apruebes van a aparecer acá." },
  rejected: { title: "Todavía no hay ausencias rechazadas", text: "Las que rechaces van a aparecer acá." },
};

function Row({ absence }) {
  const fullName = `${absence.employee.first_name} ${absence.employee.last_name}`;
  const { decision } = absence;
  return (
    <Card as="li" className="flex flex-wrap items-center gap-x-[18px] gap-y-3 px-5 py-4 transition-colors hover:border-field">
      <Avatar name={fullName} size={42} />
      <div className="min-w-0 flex-1 basis-60">
        <p className="mb-0.5 text-body-l font-bold text-ink">
          {fullName} <span className="text-small font-normal text-ink-muted">· {absence.employee.area}</span>
        </p>
        <p className="text-small text-ink-muted">
          {absence.absence_type.name} · <span className="tabular-nums">{formatDate(absence.start_date)} – {formatDate(absence.end_date)}</span> ·{" "}
          {daysLabel(absence.days, absence.days_basis)}
        </p>
        {decision && (
          <p className="mt-0.5 text-small text-ink-muted">
            {decision.status === "approved" ? "Aprobada" : "Rechazada"} por {decision.validator_name} · {formatDateTime(decision.validated_at)}
            {decision.comment ? ` · “${decision.comment}”` : ""}
          </p>
        )}
      </div>
      {absence.certificate_missing && absence.status === "pending" && (
        <span className="inline-flex items-center gap-[7px] rounded-full bg-pending-bg py-1 pl-2.5 pr-3 text-label font-bold tracking-[.03em] text-pending-fg">
          <span className="h-[7px] w-[7px] rounded-full bg-pending-dot" aria-hidden="true" />
          Falta certificado
        </span>
      )}
      <StatusPill status={absence.status} />
      <Link to={`${PATHS.validaciones}/${absence.id}`} className="btn-secondary h-10 px-4">
        Ver detalle
      </Link>
    </Card>
  );
}

export default function Validations() {
  const [searchParams, setSearchParams] = useSearchParams();
  const tab = TABS.some((item) => item.id === searchParams.get("tab")) ? searchParams.get("tab") : "pending";
  const [lists, setLists] = useState({});
  const [error, setError] = useState("");

  // La cantidad de pendientes se ve en la pestaña aunque se este mirando otra: siempre se carga esa lista.
  useEffect(() => {
    setError("");
    const statuses = tab === "pending" ? ["pending"] : ["pending", tab];
    Promise.all(statuses.map((status) => listValidations(status).then((rows) => [status, rows])))
      .then((entries) => setLists((prev) => ({ ...prev, ...Object.fromEntries(entries) })))
      .catch((err) => setError(apiErrorMessage(err, "No se pudieron cargar las validaciones")));
  }, [tab]);

  const rows = lists[tab];
  const pendingCount = lists.pending?.length;

  return (
    <div>
      <PageHeader title="Validaciones" subtitle="Revisá y resolvé las solicitudes de ausencia" />

      <div className="mb-[22px] flex gap-6 border-b border-line" role="tablist">
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            onClick={() => setSearchParams(item.id === "pending" ? {} : { tab: item.id })}
            className={`-mb-px flex items-center gap-1.5 border-b-2 pb-3 text-body font-bold transition-colors ${
              tab === item.id ? "border-prussian text-prussian" : "border-transparent text-ink-muted hover:text-ink"
            }`}
          >
            {item.label}
            {item.id === "pending" && pendingCount > 0 && (
              <span className="rounded-full bg-pending-bg px-[7px] py-px text-label tracking-normal text-pending-fg">{pendingCount}</span>
            )}
          </button>
        ))}
      </div>

      {error && (
        <Alert variant="error" className="mb-4">
          {error}
        </Alert>
      )}

      {rows === undefined && !error && <p className="text-body text-ink-muted">Cargando…</p>}
      {rows?.length === 0 && (
        <Card>
          <EmptyState
            icon={CircleCheck}
            title={EMPTY[tab].title}
            action={
              <Link to={PATHS.ausencias} className="btn-primary">
                Ver ausencias
              </Link>
            }
          >
            {EMPTY[tab].text}
          </EmptyState>
        </Card>
      )}
      {rows?.length > 0 && (
        <ul className="flex flex-col gap-3">
          {rows.map((absence) => (
            <Row key={absence.id} absence={absence} />
          ))}
        </ul>
      )}
    </div>
  );
}
