import api from "./axios";

// params: { from, to, area_id?, absence_type_id? } (from/to en YYYY-MM-DD). Sin periodo, el back usa el mes en curso
// (medido hasta hoy). Todas las metricas salen del mismo calculo del indice, asi que los numeros coinciden entre pantallas.
const get = (path, params = {}) => api.get(`/reports/${path}`, { params }).then((res) => res.data);

export const getSummary = (params) => get("summary", params);
export const getByArea = (params) => get("by-area", params);
export const getByType = (params) => get("by-type", params);
export const getByWeekday = (params) => get("by-weekday", params);
export const getValidationTime = (params) => get("validation-time", params);

// Indice mensual: 12 meses que terminan en `to` (como maximo, el mes en curso)
export const getEvolution = ({ from: _from, ...params } = {}) => get("evolution", { months: 12, ...params });

// Vacaciones pendientes: periodo vigente a hoy; solo acepta el filtro de area
export const getPendingVacations = ({ area_id } = {}) => get("pending-vacations", { area_id });

export const exportCsv = (params = {}) =>
  api.get("/reports/export/csv", { params, responseType: "blob" }).then((res) => res.data);
