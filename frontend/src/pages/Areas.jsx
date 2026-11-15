import { useEffect, useState } from "react";

import { createArea, deleteArea, listAreas, updateArea } from "../api/areas";
import Field from "../components/common/Field.jsx";
import { CARD, INPUT, INPUT_INVALID, TD, TH } from "../components/common/ui.js";
import { apiErrorMessage } from "../utils/errors.js";

export default function Areas() {
  const [areas, setAreas] = useState(null);
  const [newName, setNewName] = useState("");
  const [newError, setNewError] = useState("");
  const [editing, setEditing] = useState(null); // { id, name }
  const [editError, setEditError] = useState("");
  const [error, setError] = useState("");

  const load = () =>
    listAreas()
      .then(setAreas)
      .catch((err) => setError(apiErrorMessage(err, "No se pudieron cargar las áreas")));

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (event) => {
    event.preventDefault();
    setNewError("");
    try {
      await createArea(newName);
      setNewName("");
      load();
    } catch (err) {
      setNewError(apiErrorMessage(err, "No se pudo crear el área"));
    }
  };

  const handleRename = async (event) => {
    event.preventDefault();
    setEditError("");
    try {
      await updateArea(editing.id, editing.name);
      setEditing(null);
      load();
    } catch (err) {
      setEditError(apiErrorMessage(err, "No se pudo renombrar el área"));
    }
  };

  const handleDelete = async (area) => {
    if (!window.confirm(`¿Eliminar el área "${area.name}"?`)) return;
    setError("");
    try {
      await deleteArea(area.id);
      load();
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo eliminar el área"));
    }
  };

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-[23px] font-bold tracking-tight text-slate-900">Áreas</h1>
        <p className="mt-1 text-[13.5px] text-[#8492a6]">
          Las áreas con empleados no se pueden eliminar. Renombrar un área actualiza a todos sus empleados.
        </p>
      </div>

      <form onSubmit={handleCreate} className={`${CARD} mb-6 flex flex-wrap items-start gap-4 p-5`}>
        <Field label="Nueva área" required error={newError} className="w-80">
          <input
            required
            maxLength={100}
            value={newName}
            onChange={(event) => {
              setNewName(event.target.value);
              setNewError("");
            }}
            className={`${INPUT} ${newError ? INPUT_INVALID : ""}`}
          />
        </Field>
        <button type="submit" className="btn-primary mt-[27px] h-11">
          Agregar área
        </button>
      </form>

      {error && <p className="mb-4 text-sm text-red-600">{error}</p>}

      <div className={`${CARD} overflow-x-auto`}>
        <table className="w-full border-collapse">
          <thead>
            <tr className="bg-[#fbfcfe]">
              {["Área", "Empleados", ""].map((heading) => (
                <th key={heading} className={TH}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {areas?.map((area) => (
              <tr key={area.id} className="border-t border-[#eef2f7]">
                <td className={`${TD} font-semibold text-slate-800`}>
                  {editing?.id === area.id ? (
                    <form onSubmit={handleRename} className="flex flex-wrap items-start gap-3">
                      <div className="w-72">
                        <input
                          autoFocus
                          required
                          maxLength={100}
                          value={editing.name}
                          onChange={(event) => setEditing({ id: area.id, name: event.target.value })}
                          className={`${INPUT} ${editError ? INPUT_INVALID : ""}`}
                        />
                        {editError && <p className="mt-1 text-xs font-medium text-red-600">{editError}</p>}
                      </div>
                      <button type="submit" className="btn-primary h-11">
                        Guardar
                      </button>
                      <button type="button" onClick={() => setEditing(null)} className="btn-secondary h-11">
                        Cancelar
                      </button>
                    </form>
                  ) : (
                    area.name
                  )}
                </td>
                <td className={TD}>{area.employee_count}</td>
                <td className="whitespace-nowrap px-4 py-3 text-right text-[13px] font-semibold">
                  {editing?.id !== area.id && (
                    <>
                      <button
                        type="button"
                        onClick={() => {
                          setEditing({ id: area.id, name: area.name });
                          setEditError("");
                        }}
                        className="mr-4 text-brand hover:underline"
                      >
                        Renombrar
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(area)}
                        disabled={area.employee_count > 0}
                        title={area.employee_count > 0 ? "Tiene empleados asignados" : undefined}
                        className="text-[#DC2626] hover:underline disabled:cursor-not-allowed disabled:text-slate-300 disabled:no-underline"
                      >
                        Eliminar
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {areas?.length === 0 && (
              <tr>
                <td colSpan={3} className="px-4 py-6 text-center text-sm text-slate-400">
                  Todavía no hay áreas. Creá la primera arriba.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
