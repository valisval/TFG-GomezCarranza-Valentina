import { CalendarX, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { listMyAbsences } from "../api/me";
import { INPUT } from "../components/common/ui.js";
import Alert from "../components/ui/Alert.jsx";
import EmptyState from "../components/ui/EmptyState.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import StatusPill from "../components/ui/StatusPill.jsx";
import { Table, TableCard, Td, Th, Tr } from "../components/ui/Table.jsx";
import { PATHS } from "../config/routes.js";
import { daysLabel, formatDate } from "../constants/absences.js";
import { apiErrorMessage } from "../utils/errors.js";

export default function MisAusencias() {
  const [searchParams, setSearchParams] = useSearchParams();
  const status = searchParams.get("status") || "";
  const [absences, setAbsences] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    setAbsences(null);
    listMyAbsences(status ? { status_filter: status } : {})
      .then(setAbsences)
      .catch((err) => setError(apiErrorMessage(err, "No se pudieron cargar tus ausencias")));
  }, [status]);

  const handleStatus = (event) => {
    const value = event.target.value;
    setSearchParams(value ? { status: value } : {});
  };

  const newAbsence = (
    <Link to={PATHS.misAusenciasNueva} className="btn-primary">
      <Plus size={16} strokeWidth={2.4} aria-hidden="true" />
      Nueva ausencia
    </Link>
  );

  // Sin registros (y sin filtro) el boton vive solo en el estado vacio; con registros, solo en el encabezado.
  // Con un filtro activo el estado vacio ofrece "Ver todas", asi que el encabezado conserva el boton.
  const showEmptyState = absences?.length === 0;
  const showHeaderAction = !(showEmptyState && !status);

  return (
    <div>
      <PageHeader
        title="Mis ausencias"
        subtitle="Historial de tus solicitudes"
        actions={showHeaderAction ? newAbsence : undefined}
      />

      <div className="mb-4 w-full max-w-[220px]">
        <select value={status} onChange={handleStatus} className={INPUT} aria-label="Filtrar por estado">
          <option value="">Todos los estados</option>
          <option value="pending">Pendientes</option>
          <option value="approved">Aprobadas</option>
          <option value="rejected">Rechazadas</option>
        </select>
      </div>

      {error && (
        <Alert variant="error" className="mb-4">
          {error}
        </Alert>
      )}

      <TableCard>
        {showEmptyState ? (
          <EmptyState
            icon={CalendarX}
            title={status ? "No hay ausencias con ese estado" : "Todavía no registraste ausencias"}
            action={
              status ? (
                <button type="button" onClick={() => setSearchParams({})} className="btn-secondary">
                  Ver todas
                </button>
              ) : (
                newAbsence
              )
            }
          >
            {status ? "Probá con otro estado o mirá todas tus solicitudes." : "Cuando pidas una, la vas a ver acá con su estado."}
          </EmptyState>
        ) : (
          <Table>
            <thead>
              <tr>
                <Th>Tipo</Th>
                <Th>Fechas</Th>
                <Th>Días</Th>
                <Th>Motivo</Th>
                <Th>Estado</Th>
                <Th align="right">Detalle</Th>
              </tr>
            </thead>
            <tbody>
              {absences === null && !error && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-body text-ink-muted">
                    Cargando tus ausencias…
                  </td>
                </tr>
              )}
              {absences?.map((absence) => (
                <Tr key={absence.id}>
                  <Td className="font-bold">{absence.absence_type.name}</Td>
                  <Td className="whitespace-nowrap tabular-nums">
                    {formatDate(absence.start_date)} – {formatDate(absence.end_date)}
                  </Td>
                  <Td className="whitespace-nowrap">{daysLabel(absence.days, absence.days_basis)}</Td>
                  <Td className="text-ink-muted">{absence.reason_hidden ? "Reservado" : absence.reason || "-"}</Td>
                  <Td>
                    <StatusPill status={absence.status} />
                  </Td>
                  <Td align="right">
                    <Link
                      to={`${PATHS.misAusencias}/${absence.id}`}
                      className="font-bold text-link underline-offset-2 hover:underline"
                      aria-label={`Ver detalle de ${absence.absence_type.name}`}
                    >
                      Ver detalle
                    </Link>
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        )}
      </TableCard>
    </div>
  );
}
