import { useMemo, useState } from "react";

import { presetRange } from "../../utils/periods.js";

/**
 * Filtros de Reportes y Dashboard: periodo (preset o personalizado), area y tipo de ausencia. `params` es lo que
 * reciben los endpoints (sin area/tipo cuando estan en "todos"); `periodError` impide pedir un periodo invalido.
 */
export default function useReportFilters() {
  const [preset, setPreset] = useState("current_month");
  const [custom, setCustom] = useState(() => presetRange("current_month"));
  const [areaId, setAreaId] = useState("");
  const [typeId, setTypeId] = useState("");

  const period = useMemo(() => (preset === "custom" ? custom : presetRange(preset)), [preset, custom]);
  const periodError = !period.from || !period.to ? "Elegí las dos fechas" : period.to < period.from ? "La fecha final no puede ser anterior a la inicial" : "";
  const params = useMemo(
    () => ({ ...period, ...(areaId ? { area_id: areaId } : {}), ...(typeId ? { absence_type_id: typeId } : {}) }),
    [period, areaId, typeId]
  );

  return { preset, setPreset, custom, setCustom, areaId, setAreaId, typeId, setTypeId, period, periodError, params };
}
