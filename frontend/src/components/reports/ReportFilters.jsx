import { INPUT, LABEL } from "../common/ui.js";
import Card from "../ui/Card.jsx";
import { PRESETS } from "../../utils/periods.js";

/**
 * Barra de filtros. `filters` es lo que devuelve useReportFilters. Area y tipo solo se muestran si se pasan las listas
 * (el Dashboard solo filtra por periodo). El tipo ofrece unicamente los que cuentan para el indice.
 */
export default function ReportFilters({ filters, areas, types, children }) {
  const { preset, setPreset, custom, setCustom, areaId, setAreaId, typeId, setTypeId } = filters;
  return (
    <Card className="mb-5 flex flex-wrap items-end gap-4 p-4">
      {areas && (
        <div className="min-w-[160px] flex-1">
          <label htmlFor="filter-area" className={LABEL}>
            Área
          </label>
          <select id="filter-area" value={areaId} onChange={(event) => setAreaId(event.target.value)} className={INPUT}>
            <option value="">Todas las áreas</option>
            {areas.map((area) => (
              <option key={area.id} value={area.id}>
                {area.name}
              </option>
            ))}
          </select>
        </div>
      )}
      <div className="min-w-[160px] flex-1">
        <label htmlFor="filter-period" className={LABEL}>
          Período
        </label>
        <select id="filter-period" value={preset} onChange={(event) => setPreset(event.target.value)} className={INPUT}>
          {PRESETS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </div>
      {preset === "custom" && (
        <>
          <div>
            <label htmlFor="filter-from" className={LABEL}>
              Desde
            </label>
            <input
              id="filter-from"
              type="date"
              value={custom.from}
              max={custom.to || undefined}
              onChange={(event) => setCustom({ ...custom, from: event.target.value })}
              className={INPUT}
            />
          </div>
          <div>
            <label htmlFor="filter-to" className={LABEL}>
              Hasta
            </label>
            <input
              id="filter-to"
              type="date"
              value={custom.to}
              min={custom.from || undefined}
              onChange={(event) => setCustom({ ...custom, to: event.target.value })}
              className={INPUT}
            />
          </div>
        </>
      )}
      {types && (
        <div className="min-w-[160px] flex-1">
          <label htmlFor="filter-type" className={LABEL}>
            Tipo de ausencia
          </label>
          <select id="filter-type" value={typeId} onChange={(event) => setTypeId(event.target.value)} className={INPUT}>
            <option value="">Todos los tipos</option>
            {types.map((type) => (
              <option key={type.id} value={type.id}>
                {type.name}
              </option>
            ))}
          </select>
        </div>
      )}
      {children}
    </Card>
  );
}
