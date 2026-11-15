import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { getUsersSummary } from "../api/users";
import { CARD } from "../components/common/ui.js";
import { PATHS } from "../config/routes.js";
import { ROLES } from "../constants/roles.js";

export default function UsersSummary() {
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getUsersSummary()
      .then(setSummary)
      .catch((err) => setError(err.response?.data?.detail || "No se pudo cargar el resumen"));
  }, []);

  const maxCount = Math.max(1, ...(summary?.by_role.map((row) => row.count) ?? []));

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[23px] font-bold tracking-tight text-slate-900">Resumen de usuarios</h1>
          <p className="mt-1 text-[13.5px] text-[#8492a6]">Estado de las cuentas del sistema</p>
        </div>
        <Link to={PATHS.usuarios} className="btn-primary h-10">
          Gestionar usuarios
        </Link>
      </div>

      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      <div className="mb-5 grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className={`${CARD} p-5`}>
          <p className="mb-3 text-[12.5px] font-medium text-[#8492a6]">Total de usuarios</p>
          <p className="text-[30px] font-bold leading-none tracking-tight text-slate-900">{summary?.total ?? "-"}</p>
        </div>
        <Link to={PATHS.usuarios} className={`${CARD} p-5 transition-colors hover:bg-[#fbfcfe]`}>
          <p className="mb-3 text-[12.5px] font-medium text-[#8492a6]">Pendientes de activación</p>
          <p className="text-[30px] font-bold leading-none tracking-tight text-[#D97A0B]">
            {summary?.pending_activation ?? "-"}
          </p>
        </Link>
      </div>

      <div className={`${CARD} p-6`}>
        <h2 className="mb-4 text-[15px] font-bold text-slate-900">Usuarios por rol</h2>
        <ul className="space-y-3">
          {summary?.by_role.map((row) => (
            <li key={row.role} className="flex items-center gap-4 text-[13px]">
              <span className="w-40 shrink-0 text-slate-600">
                {row.role === ROLES.SIN_ROL ? "Sin rol (pendientes)" : row.role}
              </span>
              <span className="h-2.5 flex-1 overflow-hidden rounded-full bg-[#eef2f7]">
                <span
                  className="block h-full rounded-full bg-gradient-to-r from-brand-light to-brand"
                  style={{ width: `${(row.count / maxCount) * 100}%` }}
                />
              </span>
              <span className="w-8 text-right font-semibold text-slate-800">{row.count}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
