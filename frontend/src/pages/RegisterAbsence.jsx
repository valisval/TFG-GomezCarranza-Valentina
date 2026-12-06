import { CalendarDays, CircleCheckBig, Paperclip, Trash2, Upload } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { listAbsenceTypes } from "../api/absenceTypes";
import { createAbsence } from "../api/absences";
import {
  ATTACHMENT_ACCEPT,
  ATTACHMENT_MAX_COUNT,
  ATTACHMENT_MAX_MB,
  formatSize,
  uploadAttachment,
  validateFile,
} from "../api/attachments";
import { getEmployeeBalance, listEmployees } from "../api/employees";
import { createMyAbsence, getMyBalances, getMySummary } from "../api/me";
import Field from "../components/common/Field.jsx";
import { INPUT, TEXTAREA } from "../components/common/ui.js";
import Alert from "../components/ui/Alert.jsx";
import Card from "../components/ui/Card.jsx";
import PageHeader from "../components/ui/PageHeader.jsx";
import { PATHS } from "../config/routes.js";
import { formatDate } from "../constants/absences.js";
import { ROLES } from "../constants/roles.js";
import { useAuth } from "../context/AuthContext.jsx";
import { firstOfMonth, todayInArgentina } from "../utils/dates.js";
import { apiErrorMessage } from "../utils/errors.js";

const NOTE_MAX = 500;

const initialForm = {
  employee_id: "",
  absence_type_id: "",
  start_date: "",
  end_date: "",
  reason: "",
  late_registration_note: "",
};

// Solo para mostrar una vista previa; la validacion real la hace el backend.
function previewDays(start, end, businessDays) {
  if (!start || !end || end < start) return null;
  const from = new Date(`${start}T00:00:00`);
  const to = new Date(`${end}T00:00:00`);
  let total = 0;
  for (let day = new Date(from); day <= to; day.setDate(day.getDate() + 1)) {
    const weekday = day.getDay();
    if (!businessDays || (weekday !== 0 && weekday !== 6)) total += 1;
  }
  return total;
}

const plural = (n) => `${n} ${Math.abs(n) === 1 ? "día" : "días"}`;

function AvailabilityCard({ balance, loading, requested }) {
  let tone = "text-ink-muted";
  let value = "-";
  let caption = "Elegí tipo de ausencia para ver el saldo";
  let extra = null;
  let period = null;

  if (loading) {
    caption = "Consultando saldo...";
  } else if (balance) {
    if (!balance.has_quota) {
      tone = "text-ink";
      value = "Sin cupo";
      caption = "Este tipo no tiene cupo asignado";
    } else if (balance.allocated_days === null) {
      tone = "text-pending-fg";
      value = "Sin saldo";
      caption = "No hay días asignados en este período";
    } else {
      const exceeds = requested !== null && requested > balance.available_days;
      const overdrawn = balance.available_days < 0;
      tone = exceeds || balance.available_days <= 0 ? "text-error-fg" : "text-approved-fg";
      value = plural(balance.available_days);
      caption = overdrawn
        ? `Saldo excedido por ${plural(-balance.available_days)} (${balance.used_days} usados de ${balance.allocated_days}). Consultá con RRHH.`
        : `disponibles (${balance.used_days} de ${balance.allocated_days} usados, incluye pendientes)`;
      period = `Período ${formatDate(balance.period_start)} al ${formatDate(balance.period_end)}`;
    }
    if (balance.days_per_event !== null) {
      extra = `Tope por evento: ${plural(balance.days_per_event)}`;
    }
  }

  return (
    <Card className="p-5">
      <div className="mb-3 flex items-center gap-2.5">
        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-approved-bg text-approved-dot">
          <CalendarDays size={17} strokeWidth={2} aria-hidden="true" />
        </span>
        <h2 className="text-body font-bold text-ink">Control de disponibilidad</h2>
      </div>
      <p className={`font-display text-[30px] font-bold leading-tight tracking-[-0.02em] tabular-nums ${tone}`} aria-live="polite">
        {value}
      </p>
      <p className="mt-0.5 text-small text-ink-muted">{caption}</p>
      {period && <p className="mt-2 text-small text-ink-muted">{period}</p>}
      {extra && <p className="mt-1 text-small text-ink-muted">{extra}</p>}
      {balance && requested !== null && (
        <p className="mt-3 border-t border-line pt-3 text-small font-bold text-ink">
          Esta solicitud consume {plural(requested)} ({balance.counts_business_days ? "hábiles" : "corridos"})
        </p>
      )}
      {balance?.warnings?.map((warning) => (
        <Alert key={warning} variant="warning" className="mt-3">
          {warning}
        </Alert>
      ))}
    </Card>
  );
}

/** Confirmacion despues de enviar: la ausencia queda pendiente de validacion. */
function Confirmation({ warnings, uploadFailures, detailPath, listPath, listLabel, onAnother }) {
  return (
    <div className="flex min-h-[420px] items-center justify-center">
      <div className="max-w-[460px] text-center">
        <span className="mx-auto mb-6 flex h-[88px] w-[88px] items-center justify-center rounded-full bg-approved-bg text-approved-dot">
          <CircleCheckBig size={46} strokeWidth={2.2} aria-hidden="true" />
        </span>
        <h2 className="mb-3 font-display text-h2 text-ink">¡Solicitud enviada correctamente!</h2>
        <p className="mb-6 text-body-l text-ink-muted">Tu solicitud quedó pendiente de validación. Podés seguir su estado en {listLabel.toLowerCase()}.</p>
        {warnings.map((warning) => (
          <Alert key={warning} variant="warning" className="mb-4 text-left">
            {warning}
          </Alert>
        ))}
        {uploadFailures.length > 0 && (
          <Alert variant="warning" className="mb-4 text-left">
            <p className="font-bold">La solicitud se registró, pero no se pudo adjuntar:</p>
            <ul className="mt-1 list-disc pl-5">
              {uploadFailures.map((failure) => (
                <li key={failure}>{failure}</li>
              ))}
            </ul>
            <p className="mt-1">Podés volver a intentarlo desde el detalle, mientras la solicitud esté pendiente.</p>
          </Alert>
        )}
        <div className="flex flex-wrap justify-center gap-3">
          <Link to={detailPath} className="btn-secondary">
            Ver detalle
          </Link>
          <Link to={listPath} className="btn-secondary">
            Ver {listLabel.toLowerCase()}
          </Link>
          <button type="button" onClick={onAnother} className="btn-primary">
            Registrar otra ausencia
          </button>
        </div>
      </div>
    </div>
  );
}

/**
 * Formulario de ausencia. own=true: ausencia propia (Mis ausencias), el empleado sale del token y se usan
 * los endpoints /me. own=false: gestion, se elige cualquier empleado.
 */
export default function RegisterAbsence({ own = false }) {
  const navigate = useNavigate();
  const { user } = useAuth();
  // No se registran ausencias con fecha anterior a hoy (RRHH cierra el mes para liquidar sueldos). Unica
  // excepcion: HR Manager desde Gestion, dentro del mes en curso y con una nota obligatoria.
  const today = todayInArgentina();
  const canRegisterLate = !own && user?.role?.name === ROLES.HR_MANAGER;
  const minStart = canRegisterLate ? firstOfMonth(today) : today;
  const listPath = own ? PATHS.misAusencias : PATHS.ausencias;
  const listLabel = own ? "Mis ausencias" : "Ausencias";
  const title = own ? "Nueva ausencia" : "Registrar ausencia";

  const [employees, setEmployees] = useState([]);
  const [myEmployee, setMyEmployee] = useState(null);
  const [absenceTypes, setAbsenceTypes] = useState([]);
  const [form, setForm] = useState(initialForm);
  const [balance, setBalance] = useState(null);
  const [balanceLoading, setBalanceLoading] = useState(false);
  const [error, setError] = useState("");
  const [files, setFiles] = useState([]);
  const [fileError, setFileError] = useState("");
  const fileInput = useRef(null);
  const [sent, setSent] = useState(null); // { warnings, uploadFailures, id } despues de enviar
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    listAbsenceTypes().then(setAbsenceTypes).catch(() => setError("No se pudieron cargar los tipos de ausencia"));
    if (own) {
      getMySummary()
        .then((summary) => setMyEmployee(summary.employee))
        .catch((err) => setError(err.response?.data?.detail || "No se pudieron cargar tus datos"));
    } else {
      listEmployees({ is_active: true })
        .then(setEmployees)
        .catch(() => setError("No se pudieron cargar los empleados"));
    }
  }, [own]);

  const employeeId = own ? myEmployee?.id : form.employee_id;

  useEffect(() => {
    if (!employeeId || !form.absence_type_id) {
      setBalance(null);
      return undefined;
    }
    let cancelled = false;
    setBalanceLoading(true);
    const referenceDate = form.start_date || undefined;
    const request = own
      ? getMyBalances({ reference_date: referenceDate }).then(
          (rows) => rows.find((row) => String(row.absence_type_id) === String(form.absence_type_id)) ?? null
        )
      : getEmployeeBalance(employeeId, { absence_type_id: form.absence_type_id, reference_date: referenceDate });
    request
      .then((data) => !cancelled && setBalance(data))
      .catch((err) => {
        if (cancelled) return;
        setBalance(null);
        setError(err.response?.data?.detail || "No se pudo consultar el saldo");
      })
      .finally(() => !cancelled && setBalanceLoading(false));
    return () => {
      cancelled = true;
    };
  }, [own, employeeId, form.absence_type_id, form.start_date]);

  const selectedType = absenceTypes.find((type) => String(type.id) === String(form.absence_type_id));
  const selectedEmployee = own ? myEmployee : employees.find((employee) => String(employee.id) === form.employee_id);
  const requested = useMemo(
    () => (balance ? previewDays(form.start_date, form.end_date, balance.counts_business_days) : null),
    [balance, form.start_date, form.end_date]
  );

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    setError("");
  };

  const isLate = canRegisterLate && Boolean(form.start_date) && form.start_date < today;

  const handleReset = () => {
    setForm(initialForm);
    setFiles([]);
    setFileError("");
    setError("");
  };

  const handlePickFiles = (event) => {
    const picked = [...(event.target.files ?? [])];
    event.target.value = "";
    setFileError("");
    const next = [...files];
    for (const file of picked) {
      const problem = validateFile(file);
      if (problem) {
        setFileError(problem);
        continue;
      }
      if (next.length >= ATTACHMENT_MAX_COUNT) {
        setFileError(`Hasta ${ATTACHMENT_MAX_COUNT} archivos por ausencia`);
        break;
      }
      next.push(file);
    }
    setFiles(next);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const payload = {
        absence_type_id: Number(form.absence_type_id),
        start_date: form.start_date,
        end_date: form.end_date,
        reason: form.reason,
        ...(isLate ? { late_registration_note: form.late_registration_note.trim() } : {}),
      };
      const created = own
        ? await createMyAbsence(payload)
        : await createAbsence({ ...payload, employee_id: Number(form.employee_id) });
      // La ausencia ya esta registrada: los archivos se suben aparte y, si alguno falla, se avisa sin perder la solicitud
      const uploadFailures = [];
      for (const file of files) {
        try {
          await uploadAttachment(created.id, file);
        } catch (err) {
          uploadFailures.push(`${file.name}: ${apiErrorMessage(err, "no se pudo subir")}`);
        }
      }
      setSent({ warnings: created.warnings ?? [], uploadFailures, id: created.id });
      setForm(initialForm);
      setFiles([]);
    } catch (err) {
      setError(err.response?.data?.detail || "No se pudo registrar la ausencia");
    } finally {
      setSubmitting(false);
    }
  };

  const breadcrumb = [{ label: listLabel, to: listPath }, { label: title }];

  if (sent) {
    return (
      <div>
        <PageHeader title={title} breadcrumb={breadcrumb} />
        <Confirmation
          warnings={sent.warnings}
          uploadFailures={sent.uploadFailures}
          detailPath={`${listPath}/${sent.id}`}
          listPath={listPath}
          listLabel={listLabel}
          onAnother={() => setSent(null)}
        />
      </div>
    );
  }

  return (
    <div>
      <PageHeader title={title} breadcrumb={breadcrumb} />

      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[1fr_320px]">
        <Card as="form" onSubmit={handleSubmit} className="p-7">
          <div className="mb-[18px] grid grid-cols-1 gap-[18px] sm:grid-cols-2">
            <Field label="Empleado" htmlFor="employee_id" required={!own}>
              {own ? (
                <input
                  id="employee_id"
                  value={myEmployee ? `${myEmployee.first_name} ${myEmployee.last_name}` : ""}
                  readOnly
                  disabled
                  className={INPUT}
                />
              ) : (
                <select id="employee_id" name="employee_id" required value={form.employee_id} onChange={handleChange} className={INPUT}>
                  <option value="">Seleccionar empleado</option>
                  {employees.map((employee) => (
                    <option key={employee.id} value={employee.id}>
                      {employee.first_name} {employee.last_name}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <Field label="Legajo" htmlFor="legajo">
              <input id="legajo" value={selectedEmployee?.legajo ?? ""} readOnly disabled className={`${INPUT} font-mono text-[14px]`} />
            </Field>
          </div>

          <Field label="Tipo de ausencia" htmlFor="absence_type_id" required className="mb-[18px]">
            <select
              id="absence_type_id"
              name="absence_type_id"
              required
              value={form.absence_type_id}
              onChange={handleChange}
              className={INPUT}
            >
              <option value="">Seleccionar tipo</option>
              {absenceTypes.map((type) => (
                <option key={type.id} value={type.id}>
                  {type.name}
                </option>
              ))}
            </select>
          </Field>

          <div className="mb-[18px] grid grid-cols-1 gap-[18px] sm:grid-cols-2">
            <Field
              label="Fecha inicio"
              htmlFor="start_date"
              required
              hint={
                canRegisterLate
                  ? "Podés registrar fechas anteriores a hoy solo dentro del mes en curso."
                  : "No se pueden registrar ausencias con fecha anterior a hoy."
              }
            >
              <input
                id="start_date"
                type="date"
                name="start_date"
                required
                min={minStart}
                value={form.start_date}
                onChange={handleChange}
                className={INPUT}
              />
            </Field>
            <Field label="Fecha fin" htmlFor="end_date" required>
              <input
                id="end_date"
                type="date"
                name="end_date"
                required
                min={form.start_date || undefined}
                value={form.end_date}
                onChange={handleChange}
                className={INPUT}
              />
            </Field>
          </div>

          {isLate && (
            <Field
              label="Nota de carga fuera de término"
              htmlFor="late_registration_note"
              required
              hint={`Explicá por qué se registra con fecha pasada. La ven RRHH, Coordinación, Análisis y el empleado. ${form.late_registration_note.length}/${NOTE_MAX}`}
              className="mb-[18px]"
            >
              <textarea
                id="late_registration_note"
                name="late_registration_note"
                rows={2}
                required
                maxLength={NOTE_MAX}
                value={form.late_registration_note}
                onChange={handleChange}
                className={TEXTAREA}
              />
            </Field>
          )}

          <Field label="Motivo" htmlFor="reason" className="mb-[18px]">
            <textarea
              id="reason"
              name="reason"
              rows={3}
              value={form.reason}
              onChange={handleChange}
              placeholder="Describí el motivo de la ausencia…"
              className={TEXTAREA}
            />
          </Field>

          <Field label="Documentación" className="mb-6">
            {selectedType?.requires_certificate && (
              <Alert variant="info" className="mb-3">
                Este tipo de ausencia exige certificado. Podés adjuntarlo ahora o después, mientras la solicitud esté
                pendiente; quien la valide va a ver si falta.
              </Alert>
            )}
            <input
              ref={fileInput}
              type="file"
              multiple
              accept={ATTACHMENT_ACCEPT}
              onChange={handlePickFiles}
              className="sr-only"
              id="attachments"
              aria-describedby="attachments-hint"
            />
            <button
              type="button"
              onClick={() => fileInput.current?.click()}
              disabled={files.length >= ATTACHMENT_MAX_COUNT}
              className="flex w-full flex-col items-center rounded-xl border-[1.5px] border-dashed border-field bg-ivory px-6 py-6 text-center transition-colors hover:border-prussian hover:bg-cyan disabled:cursor-not-allowed disabled:opacity-60"
            >
              <Upload size={26} strokeWidth={1.8} className="mb-2 text-ink-muted" aria-hidden="true" />
              <span className="text-body font-bold text-ink">Adjuntar documentación</span>
              <span id="attachments-hint" className="mt-1 text-small text-ink-muted">
                PDF, JPG o PNG · hasta {ATTACHMENT_MAX_MB} MB · máximo {ATTACHMENT_MAX_COUNT} archivos
              </span>
            </button>
            {fileError && (
              <p className="mt-2 text-small font-bold text-error-fg" role="alert">
                {fileError}
              </p>
            )}
            {files.length > 0 && (
              <ul className="mt-3 space-y-2">
                {files.map((file, index) => (
                  <li key={`${file.name}-${index}`} className="flex items-center gap-3 rounded-control border border-line bg-white px-3 py-2">
                    <Paperclip size={16} className="shrink-0 text-ink-muted" aria-hidden="true" />
                    <span className="min-w-0 flex-1 truncate text-body text-ink">{file.name}</span>
                    <span className="text-small tabular-nums text-ink-muted">{formatSize(file.size)}</span>
                    <button
                      type="button"
                      onClick={() => setFiles(files.filter((_, position) => position !== index))}
                      aria-label={`Quitar ${file.name}`}
                      className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-muted hover:bg-rejected-bg hover:text-rejected-fg"
                    >
                      <Trash2 size={16} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Field>

          {error && (
            <Alert variant="error" className="mb-4">
              {error}
            </Alert>
          )}

          <div className="flex flex-wrap justify-end gap-3 border-t border-line pt-5">
            <button type="button" onClick={() => navigate(listPath)} className="btn-secondary">
              Cancelar
            </button>
            <button type="button" onClick={handleReset} className="btn-secondary">
              Limpiar formulario
            </button>
            <button type="submit" disabled={submitting} className="btn-primary px-6">
              {submitting ? "Enviando..." : "Enviar solicitud"}
            </button>
          </div>
        </Card>

        <AvailabilityCard balance={balance} loading={balanceLoading} requested={requested} />
      </div>
    </div>
  );
}
