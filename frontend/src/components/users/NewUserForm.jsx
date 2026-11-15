import { useState } from "react";
import { Link } from "react-router-dom";

import { createUser } from "../../api/users";
import Field from "../common/Field.jsx";
import { CARD, INPUT, INPUT_INVALID } from "../common/ui.js";
import { PATHS } from "../../config/routes.js";
import { ROLES } from "../../constants/roles.js";
import { apiErrorMessage, fieldErrors } from "../../utils/errors.js";

const emptyForm = {
  first_name: "",
  last_name: "",
  email: "",
  role: "",
  mode: "existing", // existing | new | none
  employee_id: "",
  legajo: "",
  area_id: "",
  position: "",
  hire_date: "",
};

const cls = (error) => `${INPUT} ${error ? INPUT_INVALID : ""}`;

/** Alta de usuario: datos, rol y empleado (existente sin cuenta, o nuevo en el mismo paso). */
export default function NewUserForm({ roles, areas, availableEmployees, onCreated, onCancel }) {
  const [form, setForm] = useState(emptyForm);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const set = (name, value) => {
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: undefined }));
  };
  const handleChange = (event) => set(event.target.name, event.target.value);

  const needsEmployee = form.role === ROLES.EMPLEADO;
  const mode = needsEmployee && form.mode === "none" ? "existing" : form.mode;

  const buildPayload = () => {
    const payload = { first_name: form.first_name, last_name: form.last_name, email: form.email, role: form.role };
    if (mode === "existing" && form.employee_id) payload.employee = { mode: "existing", employee_id: Number(form.employee_id) };
    if (mode === "new") {
      payload.employee = {
        mode: "new",
        legajo: form.legajo,
        area_id: form.area_id ? Number(form.area_id) : null,
        position: form.position,
        hire_date: form.hire_date,
      };
    }
    return payload;
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    setErrors({});
    try {
      const created = await createUser(buildPayload());
      onCreated(created);
    } catch (err) {
      const message = apiErrorMessage(err, "No se pudo crear el usuario");
      const byField = fieldErrors(err);
      // Los conflictos (409) se muestran tal cual, debajo del campo al que se refieren
      if (err.response?.status === 409 && /legajo/i.test(message)) byField.legajo = message;
      else if (err.response?.status === 409 && /email/i.test(message)) byField.email = message;
      else if (err.response?.status === 409 && /vinculado/i.test(message)) byField.employee_id = message;
      setErrors(byField);
      if (Object.keys(byField).length === 0) setFormError(message);
    } finally {
      setSaving(false);
    }
  };

  const noneAvailable = availableEmployees.length === 0;

  return (
    <form onSubmit={handleSubmit} className={`${CARD} mb-6 p-6`} noValidate={false}>
      <h2 className="mb-1 text-[15px] font-bold text-slate-900">Nuevo usuario</h2>
      <p className="mb-4 text-xs text-[#8492a6]">
        Se le envía un correo con un enlace para que la persona elija su contraseña: nadie más la conoce. Los campos con * son obligatorios.
      </p>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Field label="Nombre" required error={errors.first_name}>
          <input name="first_name" required value={form.first_name} onChange={handleChange} className={cls(errors.first_name)} />
        </Field>
        <Field label="Apellido" required error={errors.last_name}>
          <input name="last_name" required value={form.last_name} onChange={handleChange} className={cls(errors.last_name)} />
        </Field>
        <Field label="Email" required error={errors.email}>
          <input type="email" name="email" required value={form.email} onChange={handleChange} className={cls(errors.email)} />
        </Field>
        <Field label="Rol" required error={errors.role}>
          <select name="role" required value={form.role} onChange={handleChange} className={cls(errors.role)}>
            <option value="">Seleccionar rol</option>
            {roles
              .filter((role) => role.name !== ROLES.SIN_ROL)
              .map((role) => (
                <option key={role.id} value={role.name}>
                  {role.name}
                </option>
              ))}
          </select>
        </Field>
      </div>

      <fieldset className="mt-5 rounded-[10px] border border-[#e9eef4] p-4">
        <legend className="px-2 text-[12.5px] font-semibold text-slate-600">
          Empleado vinculado{needsEmployee ? " *" : ""}
        </legend>
        <div className="mb-4 flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-700">
          <label className="flex items-center gap-2">
            <input type="radio" name="mode" value="existing" checked={mode === "existing"} onChange={handleChange} className="accent-brand" />
            Elegir uno existente
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" name="mode" value="new" checked={mode === "new"} onChange={handleChange} className="accent-brand" />
            Crear el empleado ahora
          </label>
          {!needsEmployee && (
            <label className="flex items-center gap-2">
              <input type="radio" name="mode" value="none" checked={mode === "none"} onChange={handleChange} className="accent-brand" />
              Sin empleado
            </label>
          )}
        </div>

        {mode === "existing" &&
          (noneAvailable ? (
            <p className="rounded-lg bg-[#FEF3E2] px-3 py-2 text-sm text-[#D97A0B]">
              No hay empleados sin cuenta vinculada.{" "}
              <Link to={PATHS.empleados} className="font-semibold underline">
                Ir a Empleados
              </Link>
            </p>
          ) : (
            <Field label="Empleado (activo y sin cuenta)" required={needsEmployee} error={errors.employee_id}>
              <select
                name="employee_id"
                required={needsEmployee}
                value={form.employee_id}
                onChange={handleChange}
                className={cls(errors.employee_id)}
              >
                <option value="">Seleccionar empleado</option>
                {availableEmployees.map((employee) => (
                  <option key={employee.id} value={employee.id}>
                    {employee.legajo} · {employee.first_name} {employee.last_name}
                  </option>
                ))}
              </select>
            </Field>
          ))}

        {mode === "new" && (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <Field label="Legajo" required error={errors.legajo}>
              <input name="legajo" required maxLength={20} value={form.legajo} onChange={handleChange} className={cls(errors.legajo)} />
            </Field>
            <Field
              label="Área"
              required
              error={errors.area_id}
              hint={areas.length === 0 ? "No hay áreas cargadas: creá una en Áreas." : undefined}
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
            <Field label="Fecha de ingreso" required error={errors.hire_date}>
              <input type="date" name="hire_date" required value={form.hire_date} onChange={handleChange} className={cls(errors.hire_date)} />
            </Field>
            <p className="text-xs text-[#8492a6] sm:col-span-2">
              El nombre, apellido y email del empleado son los del usuario.
            </p>
          </div>
        )}
      </fieldset>

      {formError && <p className="mt-4 text-sm text-red-600">{formError}</p>}

      <div className="mt-5 flex justify-end gap-3 border-t border-[#eef2f7] pt-4">
        <button type="button" onClick={onCancel} className="btn-secondary h-10">
          Cancelar
        </button>
        <button type="submit" disabled={saving} className="btn-primary h-10">
          {saving ? "Creando..." : "Crear y enviar invitación"}
        </button>
      </div>
    </form>
  );
}
