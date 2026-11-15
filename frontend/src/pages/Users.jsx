import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { listAreas } from "../api/areas";
import { listEmployees } from "../api/employees";
import { listRoles } from "../api/roles";
import { assignUser, listUsers, resendInvitation, resetUserPassword, updateUser } from "../api/users";
import Field from "../components/common/Field.jsx";
import { CARD, INPUT, TD, TH } from "../components/common/ui.js";
import NewUserForm from "../components/users/NewUserForm.jsx";
import { PATHS } from "../config/routes.js";
import { ROLES } from "../constants/roles.js";
import { useAuth } from "../context/AuthContext.jsx";
import { apiErrorMessage } from "../utils/errors.js";

export default function Users() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState(null);
  const [roles, setRoles] = useState([]);
  const [areas, setAreas] = useState([]);
  const [unlinked, setUnlinked] = useState([]); // empleados activos sin cuenta vinculada
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState(null); // { id, mode: "assign" | "edit" }
  const [error, setError] = useState("");
  const [notice, setNotice] = useState(null); // { type: "success" | "warning", text }

  const loadUsers = () =>
    listUsers()
      .then(setUsers)
      .catch((err) => setError(apiErrorMessage(err, "No se pudieron cargar los usuarios")));

  const loadEmployees = () =>
    listEmployees({ is_active: true, unlinked: true })
      .then(setUnlinked)
      .catch(() => {});

  useEffect(() => {
    loadUsers();
    loadEmployees();
    listRoles().then(setRoles).catch(() => {});
    listAreas().then(setAreas).catch(() => {});
  }, []);

  const refresh = async () => {
    await Promise.all([loadUsers(), loadEmployees()]);
  };

  const handleCreated = async ({ user, invitation_sent }) => {
    setCreating(false);
    setNotice(
      invitation_sent
        ? { type: "success", text: `Invitación enviada a ${user.email}. La cuenta queda en "Activación pendiente" hasta que la persona elija su contraseña.` }
        : { type: "warning", text: `Se creó la cuenta de ${user.email}, pero no se pudo enviar el correo. Usá "Reenviar invitación" para reintentar.` }
    );
    await refresh();
  };

  // Nadie conoce ni elige una contraseña: se envia un correo con un enlace para que la persona la elija.
  const sendMail = async (user, action, confirmText) => {
    if (confirmText && !window.confirm(confirmText)) return;
    setError("");
    setNotice(null);
    try {
      const result = await action(user.id);
      setNotice({ type: result.email_sent ? "success" : "warning", text: `${result.message} (${user.email}).` });
      await refresh();
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo enviar el correo"));
    }
  };

  const handleResend = (user) => sendMail(user, resendInvitation);
  const handleReset = (user) =>
    sendMail(user, resetUserPassword, `¿Enviar a ${user.email} un correo para cambiar su contraseña? Hasta que use el enlace, su contraseña actual sigue valiendo.`);

  const pending = users?.filter((user) => user.role.name === ROLES.SIN_ROL).length ?? 0;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[23px] font-bold tracking-tight text-slate-900">Usuarios</h1>
          <p className="mt-1 text-[13.5px] text-[#8492a6]">
            {pending > 0
              ? `${pending} ${pending === 1 ? "usuario espera" : "usuarios esperan"} activación (aparecen primero)`
              : "No hay usuarios pendientes de activación"}
          </p>
        </div>
        {!creating && (
          <button type="button" onClick={() => setCreating(true)} className="btn-primary h-10">
            Nuevo usuario
          </button>
        )}
      </div>

      {creating && (
        <NewUserForm
          roles={roles}
          areas={areas}
          availableEmployees={unlinked}
          onCreated={handleCreated}
          onCancel={() => setCreating(false)}
        />
      )}

      {notice && (
        <p
          className={`mb-4 rounded-lg px-4 py-3 text-sm ${
            notice.type === "success" ? "bg-[#E7F8EF] text-[#16A34A]" : "bg-[#FEF3E2] text-[#D97A0B]"
          }`}
        >
          {notice.text}
        </p>
      )}
      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      <div className={`${CARD} overflow-x-auto`}>
        <table className="w-full border-collapse">
          <thead>
            <tr className="bg-[#fbfcfe]">
              {["Usuario", "Rol", "Empleado vinculado", ""].map((heading) => (
                <th key={heading} className={TH}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {users?.map((user) => (
              <UserRow
                key={user.id}
                user={user}
                isSelf={user.id === currentUser?.id}
                roles={roles}
                unlinked={unlinked}
                editing={editing?.id === user.id ? editing.mode : null}
                onStart={(mode) => setEditing({ id: user.id, mode })}
                onClose={() => setEditing(null)}
                onSaved={async () => {
                  setEditing(null);
                  await refresh();
                }}
                onReset={() => handleReset(user)}
                onResend={() => handleResend(user)}
              />
            ))}
          </tbody>
        </table>
      </div>

    </div>
  );
}

function UserRow({ user, isSelf, roles, unlinked, editing, onStart, onClose, onSaved, onReset, onResend }) {
  const waiting = user.role.name === ROLES.SIN_ROL;
  const employeeName = user.employee ? `${user.employee.legajo} · ${user.employee.first_name} ${user.employee.last_name}` : null;

  return (
    <>
      <tr className={`border-t border-[#eef2f7] ${waiting ? "bg-[#FFFBF3]" : ""}`}>
        <td className="px-4 py-3">
          <p className="text-[13.5px] font-semibold text-slate-800">{user.full_name}</p>
          <p className="text-xs text-[#8492a6]">
            {user.email}
            {!user.is_active && " · inactivo"}
          </p>
        </td>
        <td className="px-4 py-3">
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold ${
              waiting ? "bg-[#FEF3E2] text-[#D97A0B]" : "bg-brand-soft text-brand"
            }`}
          >
            {waiting ? "Pendiente de activación" : user.role.name}
          </span>
          {user.activation_pending && (
            <span className="ml-2 rounded-full bg-[#FEF3E2] px-3 py-1 text-xs font-semibold text-[#D97A0B]">
              Activación pendiente
            </span>
          )}
        </td>
        <td className={TD}>{employeeName ?? "-"}</td>
        <td className="whitespace-nowrap px-4 py-3 text-right text-[13px] font-semibold">
          {isSelf ? (
            // El back rechaza (409) que alguien modifique su propia cuenta desde la gestion de usuarios.
            <span className="rounded-full bg-[#eef2f7] px-3 py-1 text-xs font-semibold text-[#64748b]">Tu cuenta</span>
          ) : (
            !editing && (
              <>
                <button type="button" onClick={() => onStart("assign")} className="mr-4 text-brand hover:underline">
                  {waiting ? "Activar" : "Asignar"}
                </button>
                <button type="button" onClick={() => onStart("edit")} className="mr-4 text-brand hover:underline">
                  Editar
                </button>
                {user.activation_pending ? (
                  <button type="button" onClick={onResend} className="text-slate-500 hover:underline">
                    Reenviar invitación
                  </button>
                ) : (
                  <button type="button" onClick={onReset} className="text-slate-500 hover:underline">
                    Enviar cambio de contraseña
                  </button>
                )}
              </>
            )
          )}
        </td>
      </tr>
      {editing && (
        <tr className="border-t border-[#eef2f7] bg-[#fbfcfe]">
          <td colSpan={4} className="px-4 py-4">
            {editing === "assign" ? (
              <AssignForm user={user} roles={roles} unlinked={unlinked} onClose={onClose} onSaved={onSaved} />
            ) : (
              <EditForm user={user} onClose={onClose} onSaved={onSaved} />
            )}
          </td>
        </tr>
      )}
    </>
  );
}

function AssignForm({ user, roles, unlinked, onClose, onSaved }) {
  const [form, setForm] = useState({ role: user.role.name, employee_id: user.employee_id ? String(user.employee_id) : "" });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  // Solo empleados activos sin cuenta vinculada (mas el empleado actual de este usuario, si tiene).
  const options = [...(user.employee && user.employee.id ? [user.employee] : []), ...unlinked.filter((e) => e.id !== user.employee_id)];
  const noneAvailable = unlinked.length === 0;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await assignUser(user.id, { role: form.role, employee_id: form.employee_id ? Number(form.employee_id) : null });
      await onSaved();
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo asignar el rol")); // el mensaje del back, tal cual (403, 409...)
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <div className="flex flex-wrap items-start gap-4">
        <Field label="Rol" required className="w-56">
          <select required value={form.role} onChange={(e) => setForm((p) => ({ ...p, role: e.target.value }))} className={INPUT}>
            <option value="">Seleccionar rol</option>
            {roles.map((role) => (
              <option key={role.id} value={role.name}>
                {role.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label={`Empleado${form.role === ROLES.EMPLEADO ? " (obligatorio)" : ""}`} className="w-80">
          {noneAvailable && !user.employee ? (
            <p className="rounded-lg bg-[#FEF3E2] px-3 py-3 text-sm text-[#D97A0B]">
              No hay empleados sin cuenta vinculada.{" "}
              <Link to={PATHS.empleados} className="font-semibold underline">
                Ir a Empleados
              </Link>
            </p>
          ) : (
            <select
              value={form.employee_id}
              onChange={(e) => setForm((p) => ({ ...p, employee_id: e.target.value }))}
              className={INPUT}
            >
              <option value="">Sin empleado</option>
              {options.map((employee) => (
                <option key={employee.id} value={employee.id}>
                  {employee.legajo} · {employee.first_name} {employee.last_name}
                </option>
              ))}
            </select>
          )}
        </Field>
        <div className="flex gap-3 pt-[27px]">
          <button type="submit" disabled={saving} className="btn-primary h-11">
            {saving ? "Guardando..." : "Guardar"}
          </button>
          <button type="button" onClick={onClose} className="btn-secondary h-11">
            Cancelar
          </button>
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </form>
  );
}

function EditForm({ user, onClose, onSaved }) {
  const [form, setForm] = useState({ full_name: user.full_name, email: user.email });
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await updateUser(user.id, form);
      await onSaved();
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo editar el usuario"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <div className="flex flex-wrap items-start gap-4">
        <Field label="Nombre completo" required className="w-72">
          <input required value={form.full_name} onChange={(e) => setForm((p) => ({ ...p, full_name: e.target.value }))} className={INPUT} />
        </Field>
        <Field label="Email" required className="w-80" hint="Si cambia el email, tiene que usar el nuevo para iniciar sesión.">
          <input type="email" required value={form.email} onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))} className={INPUT} />
        </Field>
        <div className="flex gap-3 pt-[27px]">
          <button type="submit" disabled={saving} className="btn-primary h-11">
            {saving ? "Guardando..." : "Guardar"}
          </button>
          <button type="button" onClick={onClose} className="btn-secondary h-11">
            Cancelar
          </button>
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </form>
  );
}
