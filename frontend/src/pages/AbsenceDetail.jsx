import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { getAbsence } from "../api/absences";
import { getMyAbsence } from "../api/me";
import AttachmentsCard from "../components/absences/AttachmentsCard.jsx";
import DecisionPanel from "../components/absences/DecisionPanel.jsx";
import Timeline from "../components/absences/Timeline.jsx";
import Alert from "../components/ui/Alert.jsx";
import Avatar from "../components/ui/Avatar.jsx";
import Card from "../components/ui/Card.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import StatusPill from "../components/ui/StatusPill.jsx";
import { PATHS } from "../config/routes.js";
import { daysLabel, formatDate } from "../constants/absences.js";
import { apiErrorMessage } from "../utils/errors.js";

// Desde donde se abrio el detalle: define el origen del "volver" y que endpoint se usa
const CONTEXTS = {
  validations: { label: "Validaciones", back: () => PATHS.validaciones, title: "Detalle de validación" },
  management: { label: "Ausencias", back: () => PATHS.ausencias, title: "Detalle de ausencia" },
  own: { label: "Mis ausencias", back: () => PATHS.misAusencias, title: "Detalle de ausencia" },
};

function Fact({ label, children }) {
  return (
    <div>
      <dt className="mb-1 text-label uppercase text-ink-muted">{label}</dt>
      <dd className="text-body-l font-bold text-ink">{children}</dd>
    </div>
  );
}

export default function AbsenceDetail({ context = "management" }) {
  const { id } = useParams();
  const origin = CONTEXTS[context];
  const [absence, setAbsence] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    try {
      setAbsence(await (context === "own" ? getMyAbsence(id) : getAbsence(id)));
      setError("");
    } catch (err) {
      setAbsence(null);
      setError(apiErrorMessage(err, "No se pudo cargar la ausencia"));
    }
  }, [context, id]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDecided = async (message) => {
    setNotice(message);
    await load();
  };

  const breadcrumb = [{ label: origin.label, to: origin.back() }, { label: "Detalle" }];

  if (error) {
    return (
      <div>
        <PageHeader title={origin.title} breadcrumb={breadcrumb} />
        <Alert variant="error">{error}</Alert>
        <Link to={origin.back()} className="btn-secondary mt-4">
          Volver a {origin.label.toLowerCase()}
        </Link>
      </div>
    );
  }
  if (!absence) {
    return (
      <div>
        <PageHeader title={origin.title} breadcrumb={breadcrumb} />
        <p className="text-body text-ink-muted">Cargando…</p>
      </div>
    );
  }

  const fullName = `${absence.employee.first_name} ${absence.employee.last_name}`;
  const showPanel = absence.can_validate;

  return (
    <div>
      <PageHeader title={origin.title} breadcrumb={breadcrumb} />

      {notice && (
        <Alert variant="success" className="mb-4">
          {notice}{" "}
          <Link to={origin.back()} className="font-bold underline">
            Volver a {origin.label.toLowerCase()}
          </Link>
        </Alert>
      )}

      <div className={`grid grid-cols-1 items-start gap-6 ${showPanel ? "lg:grid-cols-[1fr_340px]" : ""}`}>
        <div className="flex flex-col gap-[18px]">
          <Card className="p-6">
            <div className="mb-[22px] flex flex-wrap items-center gap-3.5 border-b border-line pb-5">
              <Avatar name={fullName} size={54} />
              <div className="min-w-0">
                <p className="font-display text-h3 text-ink">{fullName}</p>
                <p className="text-body text-ink-muted">
                  {absence.employee.area} · <span className="font-mono text-small tabular-nums">{absence.employee.legajo}</span>
                </p>
              </div>
              <span className="ml-auto">
                <StatusPill status={absence.status} />
              </span>
            </div>

            <dl className="mb-[22px] grid grid-cols-1 gap-[18px] sm:grid-cols-3">
              <Fact label="Tipo">{absence.absence_type.name}</Fact>
              <Fact label="Fechas">
                <span className="tabular-nums">
                  {formatDate(absence.start_date)} – {formatDate(absence.end_date)}
                </span>
              </Fact>
              <Fact label="Días computados">{daysLabel(absence.days, absence.days_basis)}</Fact>
            </dl>

            <div>
              <h3 className="mb-1.5 text-label uppercase text-ink-muted">Motivo</h3>
              {absence.reason_hidden ? (
                <p className="text-body text-ink-muted">Reservado: el motivo de este tipo de ausencia solo lo ven el empleado, HR Manager y Coordinador.</p>
              ) : (
                <p className="text-body-l leading-relaxed text-ink">{absence.reason || "Sin motivo indicado."}</p>
              )}
            </div>
          </Card>

          <AttachmentsCard absence={absence} onChanged={load} />

          <Card className="p-6">
            <h2 className="mb-4 text-body-l font-bold text-ink">Historial</h2>
            <Timeline events={absence.events} />
          </Card>
        </div>

        {showPanel && (
          <div className="lg:sticky lg:top-7">
            <DecisionPanel absence={absence} onDecided={handleDecided} />
          </div>
        )}
        {!showPanel && absence.cannot_validate_message && (
          <Alert variant="info">{absence.cannot_validate_message}</Alert>
        )}
      </div>
    </div>
  );
}
