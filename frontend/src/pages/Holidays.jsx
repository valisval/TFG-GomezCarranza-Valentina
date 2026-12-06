import { useEffect, useState } from "react";

import {
  createHoliday,
  deleteHoliday,
  getHolidaysStatus,
  listHolidaysForManagement,
  updateHoliday,
} from "../api/holidays";
import { CARD, INPUT, LABEL, TD, TH } from "../components/common/ui.js";
import { PROVINCES, jurisdictionLabel } from "../config/provinces.js";
import { formatDate } from "../constants/absences.js";
import { firstOfMonth, todayInArgentina } from "../utils/dates.js";

const KIND_LABELS = { feriado: "Feriado", no_laborable: "Día no laborable" };

const emptyForm = (year) => ({
  date: `${year}-01-01`,
  name: "",
  kind: "feriado",
  jurisdiction: "",
  excludes_business_days: true,
});

export default function Holidays() {
  const [year, setYear] = useState(new Date().getFullYear());
  const [holidays, setHolidays] = useState(null);
  const [companyProvince, setCompanyProvince] = useState(null);
  const [editing, setEditing] = useState(null); // null, "new" o el feriado en edicion
  const [form, setForm] = useState(emptyForm(year));
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  // Los meses anteriores al actual ya se liquidaron: sus feriados no se crean, editan ni borran.
  const firstOpenDay = firstOfMonth(todayInArgentina());
  const isClosed = (day) => day < firstOpenDay;

  const load = () => {
    setError("");
    listHolidaysForManagement(year)
      .then(setHolidays)
      .catch((err) => setError(err.response?.data?.detail || "No se pudieron cargar los feriados"));
  };

  useEffect(load, [year]);
  useEffect(() => {
    getHolidaysStatus()
      .then((status) => setCompanyProvince(status.company_province))
      .catch(() => {});
  }, []);

  const openNew = () => {
    const blank = emptyForm(year);
    setForm({ ...blank, date: blank.date < firstOpenDay ? firstOpenDay : blank.date });
    setFormError("");
    setEditing("new");
  };

  const openEdit = (holiday) => {
    setForm({
      date: holiday.date,
      name: holiday.name,
      kind: holiday.kind,
      jurisdiction: holiday.jurisdiction ?? "",
      excludes_business_days: holiday.excludes_business_days,
    });
    setFormError("");
    setEditing(holiday);
  };

  const handleChange = (event) => {
    const { name, value, type, checked } = event.target;
    setForm((prev) => ({ ...prev, [name]: type === "checkbox" ? checked : value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    const payload = { ...form, jurisdiction: form.jurisdiction || null };
    try {
      if (editing === "new") await createHoliday(payload);
      else await updateHoliday(editing.id, payload);
      setEditing(null);
      load();
    } catch (err) {
      const detail = err.response?.data?.detail;
      setFormError(typeof detail === "string" ? detail : "No se pudo guardar el feriado");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (holiday) => {
    if (!window.confirm(`¿Eliminar "${holiday.name}" (${formatDate(holiday.date)})?`)) return;
    setError("");
    try {
      await deleteHoliday(holiday.id);
      load();
    } catch (err) {
      setError(err.response?.data?.detail || "No se pudo eliminar el feriado");
    }
  };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[23px] font-bold tracking-tight text-slate-900">Feriados</h1>
          <p className="mt-1 text-[13.5px] text-[#8492a6]">
            Los días hábiles excluyen los feriados nacionales y los de la provincia de la empresa
            {companyProvince ? ` (${jurisdictionLabel(companyProvince)})` : " (sin configurar: solo nacionales)"}.
            Los cambios afectan los saldos de forma retroactiva, por eso los feriados de meses ya cerrados no se pueden modificar.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <input
            type="number"
            value={year}
            min={2000}
            max={2100}
            onChange={(event) => setYear(Number(event.target.value))}
            className={`${INPUT} w-28`}
            aria-label="Año"
          />
          <button type="button" onClick={openNew} className="btn-primary h-10">
            Agregar feriado
          </button>
        </div>
      </div>

      {editing && (
        <form onSubmit={handleSubmit} className={`${CARD} mb-6 p-6`}>
          <h2 className="mb-4 text-[15px] font-bold text-slate-900">
            {editing === "new" ? "Nuevo feriado" : "Editar feriado"}
          </h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className={LABEL}>Fecha</label>
              <input type="date" name="date" required min={firstOpenDay} value={form.date} onChange={handleChange} className={INPUT} />
            </div>
            <div className="lg:col-span-3">
              <label className={LABEL}>Nombre</label>
              <input name="name" required maxLength={150} value={form.name} onChange={handleChange} className={INPUT} />
            </div>
            <div>
              <label className={LABEL}>Tipo</label>
              <select name="kind" value={form.kind} onChange={handleChange} className={INPUT}>
                {Object.entries(KIND_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className={LABEL}>Jurisdicción</label>
              <select name="jurisdiction" value={form.jurisdiction} onChange={handleChange} className={INPUT}>
                <option value="">Nacional</option>
                {Object.entries(PROVINCES).map(([code, name]) => (
                  <option key={code} value={code}>
                    {name}
                  </option>
                ))}
              </select>
            </div>
            <label className="flex items-center gap-2 self-end pb-3 text-sm text-slate-600 lg:col-span-2">
              <input
                type="checkbox"
                name="excludes_business_days"
                checked={form.excludes_business_days}
                onChange={handleChange}
                className="h-4 w-4 accent-brand"
              />
              Excluye días hábiles (no cuenta como día hábil)
            </label>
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

      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      <div className={`${CARD} overflow-x-auto`}>
        <table className="w-full border-collapse">
          <thead>
            <tr className="bg-[#fbfcfe]">
              {["Fecha", "Nombre", "Tipo", "Jurisdicción", "Excluye hábiles", ""].map((heading) => (
                <th key={heading} className={TH}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {holidays?.map((holiday) => (
              <tr key={holiday.id} className="border-t border-[#eef2f7]">
                <td className={`${TD} whitespace-nowrap`}>{formatDate(holiday.date)}</td>
                <td className={`${TD} font-semibold text-slate-800`}>{holiday.name}</td>
                <td className={TD}>{KIND_LABELS[holiday.kind] ?? holiday.kind}</td>
                <td className={TD}>{jurisdictionLabel(holiday.jurisdiction)}</td>
                <td className={TD}>{holiday.excludes_business_days ? "Sí" : "No"}</td>
                <td className="whitespace-nowrap px-4 py-3 text-right text-[13px] font-semibold">
                  {isClosed(holiday.date) ? (
                    <span className="font-normal text-[#8492a6]" title="Ese mes ya se liquidó">
                      Mes cerrado
                    </span>
                  ) : (
                    <>
                      <button type="button" onClick={() => openEdit(holiday)} className="mr-4 text-brand hover:underline">
                        Editar
                      </button>
                      <button type="button" onClick={() => handleDelete(holiday)} className="text-[#DC2626] hover:underline">
                        Eliminar
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {holidays?.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-6 text-center text-sm text-slate-400">
                  No hay feriados cargados para {year}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
