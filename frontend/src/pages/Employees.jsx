import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { listAreas } from "../api/areas";
import { createEmployee, listEmployees, updateEmployee } from "../api/employees";
import Field from "../components/common/Field.jsx";
import { CARD, INPUT, INPUT_INVALID, TD, TH } from "../components/common/ui.js";
import { PATHS, ROUTES, canAccess } from "../config/routes.js";
import { formatDate } from "../constants/absences.js";
import { ROLES } from "../constants/roles.js";
import { useAuth } from "../context/AuthContext.jsx";
import { apiErrorMessage, fieldErrors } from "../utils/errors.js";

const emptyForm = { legajo: "", first_name: "", last_name: "", email: "", area_id: "", position: "", hire_date: "" };

const cls = (error) => `${INPUT} ${error ? INPUT_INVALID : ""}`;

export default function Employees() {
  const { user } = useAuth();
  // Administrador IT carga la fecha de ingreso al crear, pero editarla despues es solo de HR Manager.
  const canEditHireDate = user?.role?.name === ROLES.HR_MANAGER;

  const [employees, setEmployees] = useState(null);
  const [areas, setAreas] = useState([]);
  const [filters, setFilters] = useState({ search: "", is_active: "", area_id: "" });
  const [editing, setEditing] = useState(null); // null = cerrado, "new" = alta, o el empleado en edicion
  const [form, setForm] = useState(emptyForm);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const load = () => {
    const params = {};
    if (filters.search) params.search = filters.search;
    if (filters.is_active !== "") params.is_active = filters.is_active === "true";
    if (filters.area_id) params.area_id = Number(filters.area_id);
    listEmployees(params)
      .then(setEmployees)
      .catch((err) => setError(apiErrorMessage(err, "No se pudieron cargar los empleados")));
  };

  useEffect(load, [filters]);
  useEffect(() => {
    listAreas().then(setAreas).catch(() => {});
  }, []);

  const openNew = () => {
    setForm(emptyForm);
    setErrors({});
    setFormError("");
    setEditing("new");
  };

  const openEdit = (employee) => {
    setForm({
      legajo: employee.legajo,
      first_name: employee.first_name,
      last_name: employee.last_name,
      email: employee.email ?? "",
      area_id: String(employee.area_id),
      position: employee.position,
      hire_date: employee.hire_date,
    });
    setErrors({});
    setFormError("");
    setEditing(employee);
  };

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: undefined }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setErrors({});
    const base = { ...form, area_id: Number(form.area_id), email: form.email || null };
    try {
      if (editing === "new") {
        await createEmployee(base);
      } else {
        const { legajo, hire_date, ...rest } = base; // el legajo no se edita
        // hire_date solo viaja si el usuario puede editarla (Administrador IT recibiria 403)
        await updateEmployee(editing.id, canEditHireDate ? { ...rest, hire_date } : rest);
      }
      setEditing(null);
      load();
    } catch (err) {
      const message = apiErrorMessage(err, "No se pudo guardar el empleado");
      const byField = fieldErrors(err);
      // Legajo repetido (409): se muestra tal cual debajo del campo
      if (err.response?.status === 409) byField.legajo = message;
      setErrors(byField);
      if (Object.keys(byField).length === 0) setFormError(message);
    } finally {
      setSaving(false);
    }
  };

  // Sin borrado: solo se desactiva, para no romper el historial de ausencias.
  const toggleActive = async (employee) => {
    setError("");
    try {
      await updateEmployee(employee.id, { is_active: !employee.is_active });
      load();
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo actualizar el empleado"));
    }
  };

  const noAreas = areas.length === 0;
  const canManageAreas = canAccess(user, ROUTES.find((route) => route.id === "areas"));

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[23px] font-bold tracking-tight text-slate-900">Empleados</h1>
          <p className="mt-1 text-[13.5px] text-[#8492a6]">
            Los empleados no se eliminan: se desactivan para conservar el historial de ausencias.
          </p>
        </div>
        <button type="button" onClick={openNew} className="btn-primary h-10">
          Nuevo empleado
        </button>
      </div>

      {editing && (
        <form onSubmit={handleSubmit} className={`${CARD} mb-6 p-6`}>
          <h2 className="mb-1 text-[15px] font-bold text-slate-900">
            {editing === "new" ? "Nuevo empleado" : `Editar a ${editing.first_name} ${editing.last_name}`}
          </h2>
          <p className="mb-4 text-xs text-[#8492a6]">Los campos con * son obligatorios.</p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Field label="Legajo" required error={errors.legajo} hint={editing !== "new" ? "El legajo no se puede editar" : undefined}>
              <input
                name="legajo"
                required
                maxLength={20}
                disabled={editing !== "new"}
                value={form.legajo}
                onChange={handleChange}
                className={cls(errors.legajo)}
              />
            </Field>
            <Field label="Nombre" required error={errors.first_name}>
              <input name="first_name" required value={form.first_name} onChange={handleChange} className={cls(errors.first_name)} />
            </Field>
            <Field label="Apellido" required error={errors.last_name}>
              <input name="last_name" required value={form.last_name} onChange={handleChange} className={cls(errors.last_name)} />
            </Field>
            <Field label="Email" error={errors.email}>
              <input type="email" name="email" value={form.email} onChange={handleChange} className={cls(errors.email)} />
            </Field>
            <Field
              label="Área"
              required
              error={errors.area_id}
              hint={
                noAreas ? (
                  <>
                    No hay áreas cargadas.{" "}
                    {canManageAreas ? (
                      <Link to={PATHS.areas} className="font-semibold underline">
                        Crear un área
                      </Link>
                    ) : (
                      "Pedile a un Administrador IT que cree el área."
                    )}
                  </>
                ) : undefined
              }
            >
              <select name="area_id" required value={form.area_id} onChange={handleChange} className={cls(errors.area_id)}>
                <option value="">Seleccionar área</option>
                {areas.map((area) => (
                  <option key={area.id} value={area.id}>
                    {area.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Puesto" required error={errors.position}>
              <input name="position" required value={form.position} onChange={handleChange} className={cls(errors.position)} />
            </Field>
            <Field
              label="Fecha de ingreso"
              required
              error={errors.hire_date}
              hint={
                editing !== "new"
                  ? canEditHireDate
                    ? "Al cambiarla se recalculan las vacaciones de los períodos abiertos (salvo saldos ajustados a mano)."
                    : "Solo HR Manager puede modificar la fecha de ingreso."
                  : undefined
              }
            >
              <input
                type="date"
                name="hire_date"
                required
                disabled={editing !== "new" && !canEditHireDate}
                value={form.hire_date}
                onChange={handleChange}
                className={cls(errors.hire_date)}
              />
            </Field>
          </div>
          {formError && <p className="mt-4 text-sm text-red-600">{formError}</p>}
          <div className="mt-5 flex justify-end gap-3 border-t border-[#eef2f7] pt-4">
            <button type="button" onClick={() => setEditing(null)} className="btn-secondary h-10">
              Cancelar
            </button>
            <button type="submit" disabled={saving} className="btn-primary h-10">
              {saving ? "Guardando..." : "Guardar"}
            </button>
          </div>
        </form>
      )}

      <div className="mb-4 flex flex-wrap gap-3">
        <input
          value={filters.search}
          onChange={(event) => setFilters((prev) => ({ ...prev, search: event.target.value }))}
          placeholder="Buscar por nombre o legajo"
          className={`${INPUT} w-64`}
        />
        <select
          value={filters.area_id}
          onChange={(event) => setFilters((prev) => ({ ...prev, area_id: event.target.value }))}
          className={`${INPUT} w-52`}
          aria-label="Filtrar por área"
        >
          <option value="">Todas las áreas</option>
          {areas.map((area) => (
            <option key={area.id} value={area.id}>
              {area.name}
            </option>
          ))}
        </select>
        <select
          value={filters.is_active}
          onChange={(event) => setFilters((prev) => ({ ...prev, is_active: event.target.value }))}
          className={`${INPUT} w-44`}
          aria-label="Filtrar por estado"
        >
          <option value="">Todos</option>
          <option value="true">Activos</option>
          <option value="false">Inactivos</option>
        </select>
      </div>

      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      <div className={`${CARD} overflow-x-auto`}>
        <table className="w-full border-collapse">
          <thead>
            <tr className="bg-[#fbfcfe]">
              {["Legajo", "Empleado", "Área", "Puesto", "Ingreso", "Estado", ""].map((heading) => (
                <th key={heading} className={TH}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {employees?.map((employee) => (
              <tr key={employee.id} className="border-t border-[#eef2f7]">
                <td className={TD}>{employee.legajo}</td>
                <td className={`${TD} font-semibold text-slate-800`}>
                  {employee.first_name} {employee.last_name}
                </td>
                <td className={TD}>{employee.area}</td>
                <td className={TD}>{employee.position}</td>
                <td className={TD}>{formatDate(employee.hire_date)}</td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full px-3 py-1 text-xs font-semibold ${
                      employee.is_active ? "bg-[#E7F8EF] text-[#16A34A]" : "bg-[#eef2f7] text-[#64748b]"
                    }`}
                  >
                    {employee.is_active ? "Activo" : "Inactivo"}
                  </span>
                </td>
                <td className="whitespace-nowrap px-4 py-3 text-right text-[13px] font-semibold">
                  <button type="button" onClick={() => openEdit(employee)} className="mr-4 text-brand hover:underline">
                    Editar
                  </button>
                  <button type="button" onClick={() => toggleActive(employee)} className="text-slate-500 hover:underline">
                    {employee.is_active ? "Desactivar" : "Activar"}
                  </button>
                </td>
              </tr>
            ))}
            {employees?.length === 0 && (
              <tr>
                <td colSpan={7} className="px-4 py-6 text-center text-sm text-slate-400">
                  No hay empleados con esos filtros
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
