import { useEffect, useState } from "react";

import { Link } from "react-router-dom";

import { listAbsences } from "../api/absences";
import { listAreas } from "../api/areas";
import { PATHS } from "../config/routes.js";

const STATUS_LABELS = {
  pending: "Pendiente",
  approved: "Aprobada",
  rejected: "Rechazada",
};

const STATUS_STYLES = {
  pending: "bg-yellow-100 text-yellow-700",
  approved: "bg-green-100 text-green-700",
  rejected: "bg-red-100 text-red-700",
};

const initialFilters = {
  area_id: "",
  status_filter: "",
  search: "",
};

export default function History() {
  const [absences, setAbsences] = useState([]);
  const [areas, setAreas] = useState([]);
  const [filters, setFilters] = useState(initialFilters);
  const [error, setError] = useState("");

  const loadAbsences = (activeFilters) => {
    const params = Object.fromEntries(
      Object.entries(activeFilters).filter(([, value]) => value)
    );
    listAbsences(params)
      .then(setAbsences)
      .catch(() => setError("No se pudo cargar el historial de ausencias"));
  };

  useEffect(() => {
    loadAbsences(initialFilters);
    listAreas().then(setAreas).catch(() => {});
  }, []);

  const handleFilterChange = (event) => {
    const { name, value } = event.target;
    setFilters((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    loadAbsences(filters);
  };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold text-slate-900">Ausencias</h1>
        <Link to={PATHS.ausenciasNueva} className="btn-primary">
          Registrar ausencia
        </Link>
      </div>

      <form
        onSubmit={handleSubmit}
        className="mb-6 flex flex-wrap items-end gap-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
      >
        <div>
          <label className="mb-1 block text-xs font-medium text-slate-500">Area</label>
          <select
            name="area_id"
            value={filters.area_id}
            onChange={handleFilterChange}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="">Todas</option>
            {areas.map((area) => (
              <option key={area.id} value={area.id}>
                {area.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-500">Estado</label>
          <select
            name="status_filter"
            value={filters.status_filter}
            onChange={handleFilterChange}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="">Todos</option>
            <option value="pending">Pendiente</option>
            <option value="approved">Aprobada</option>
            <option value="rejected">Rechazada</option>
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-slate-500">
            Buscar empleado o legajo
          </label>
          <input
            name="search"
            value={filters.search}
            onChange={handleFilterChange}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
            placeholder="Nombre o legajo"
          />
        </div>

        <button
          type="submit"
          className="btn-primary"
        >
          Filtrar
        </button>
      </form>

      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      <div className="overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-slate-500">Empleado</th>
              <th className="px-4 py-3 text-left font-medium text-slate-500">Area</th>
              <th className="px-4 py-3 text-left font-medium text-slate-500">Tipo</th>
              <th className="px-4 py-3 text-left font-medium text-slate-500">Periodo</th>
              <th className="px-4 py-3 text-left font-medium text-slate-500">Estado</th>
              <th className="px-4 py-3 text-right font-medium text-slate-500">Detalle</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {absences.map((absence) => (
              <tr key={absence.id}>
                <td className="px-4 py-3 text-slate-900">
                  {absence.employee.first_name} {absence.employee.last_name}
                </td>
                <td className="px-4 py-3 text-slate-500">{absence.employee.area}</td>
                <td className="px-4 py-3 text-slate-500">{absence.absence_type.name}</td>
                <td className="px-4 py-3 text-slate-500">
                  {absence.start_date} - {absence.end_date}
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[absence.status]}`}
                  >
                    {STATUS_LABELS[absence.status]}
                  </span>
                </td>
                <td className="px-4 py-3 text-right">
                  <Link to={`${PATHS.ausencias}/${absence.id}`} className="font-medium text-primary-700 hover:underline">
                    Ver detalle
                  </Link>
                </td>
              </tr>
            ))}
            {absences.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                  No se encontraron ausencias con los filtros seleccionados
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
