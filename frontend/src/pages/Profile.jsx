import { useState } from "react";

import { requestPasswordChange } from "../api/auth";
import { CARD } from "../components/common/ui.js";
import { formatDate } from "../constants/absences.js";
import { useAuth } from "../context/AuthContext.jsx";
import { apiErrorMessage } from "../utils/errors.js";
import { initials } from "../utils/format.js";

const TABS = [
  { id: "general", label: "Información general" },
  { id: "password", label: "Contraseña" },
];

function ReadOnlyField({ label, value }) {
  return (
    <div>
      <dt className="mb-1 text-[12.5px] font-semibold text-slate-500">{label}</dt>
      <dd className="text-[14px] text-slate-900">{value || "-"}</dd>
    </div>
  );
}

function GeneralTab({ user }) {
  const employee = user.employee;
  return (
    <div className={`${CARD} max-w-[680px] p-7`}>
      <h2 className="mb-5 text-[15px] font-bold text-slate-900">Información general</h2>
      <dl className="grid grid-cols-1 gap-x-8 gap-y-5 sm:grid-cols-2">
        <ReadOnlyField label="Correo electrónico" value={user.email} />
        <ReadOnlyField label="Rol" value={user.role?.name} />
        {employee && (
          <>
            <ReadOnlyField label="Legajo" value={employee.legajo} />
            <ReadOnlyField label="Área" value={employee.area} />
            <ReadOnlyField label="Puesto" value={employee.position} />
            <ReadOnlyField label="Fecha de ingreso" value={formatDate(employee.hire_date)} />
          </>
        )}
      </dl>
      <p className="mt-6 border-t border-[#eef2f7] pt-4 text-xs text-[#8492a6]">
        Estos datos son de solo lectura. Si alguno es incorrecto, avisale a RRHH o a IT.
      </p>
    </div>
  );
}

function PasswordTab() {
  const [state, setState] = useState({ loading: false, message: "", error: "" });

  const handleRequest = async () => {
    setState({ loading: true, message: "", error: "" });
    try {
      const result = await requestPasswordChange();
      setState({ loading: false, message: result.message, error: "" });
    } catch (err) {
      setState({ loading: false, message: "", error: apiErrorMessage(err, "No se pudo enviar el correo") });
    }
  };

  return (
    <div className={`${CARD} max-w-[680px] p-7`}>
      <h2 className="mb-2 text-[15px] font-bold text-slate-900">Contraseña</h2>
      <p className="mb-5 text-sm leading-relaxed text-slate-600">
        Para cambiar tu contraseña te enviamos un correo con un enlace. El enlace sirve una sola vez y vence a los 30
        minutos; al usarlo se cierran tus otras sesiones.
      </p>
      <button type="button" onClick={handleRequest} disabled={state.loading} className="btn-primary h-11">
        {state.loading ? "Enviando..." : "Solicitar cambio de contraseña"}
      </button>
      {state.message && <p className="mt-4 rounded-lg bg-[#E7F8EF] px-3 py-2 text-sm text-[#16A34A]">{state.message}</p>}
      {state.error && <p className="mt-4 rounded-lg bg-[#FDECEC] px-3 py-2 text-sm text-[#DC2626]">{state.error}</p>}
    </div>
  );
}

export default function Profile() {
  const { user } = useAuth();
  const [tab, setTab] = useState("general");

  const memberSince = user?.created_at ? new Date(user.created_at).toLocaleDateString("es-AR") : "-";

  return (
    <div>
      <h1 className="mb-5 text-[23px] font-bold tracking-tight text-slate-900">Mi perfil</h1>

      <div className={`${CARD} mb-6 flex flex-wrap items-center gap-5 p-6`}>
        <div className="flex h-[76px] w-[76px] shrink-0 items-center justify-center rounded-full bg-brand text-[27px] font-semibold text-white">
          {initials(user?.full_name)}
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-xl font-bold text-slate-900">{user?.full_name}</p>
          <p className="mt-0.5 text-[13.5px] text-slate-500">{user?.email}</p>
          <p className="mt-1.5 text-[12.5px] text-[#9aa7b8]">Miembro desde {memberSince}</p>
        </div>
        <span className="rounded-full bg-brand-soft px-3.5 py-1.5 text-xs font-semibold text-brand">{user?.role?.name}</span>
      </div>

      <div className="mb-6 flex gap-6 border-b border-[#e9eef4]" role="tablist">
        {TABS.map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            onClick={() => setTab(item.id)}
            className={`-mb-px border-b-2 pb-3 text-sm font-semibold transition-colors ${
              tab === item.id ? "border-brand text-brand" : "border-transparent text-[#8492a6] hover:text-slate-700"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === "general" ? <GeneralTab user={user} /> : <PasswordTab />}
    </div>
  );
}
