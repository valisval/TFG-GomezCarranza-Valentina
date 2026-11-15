import api from "./axios";

// Periodo: { from, to } (YYYY-MM-DD). Sin periodo, el back usa el mes en curso (medido hasta hoy).
export const getSummary = (period = {}) => api.get("/reports/summary", { params: period }).then((res) => res.data);

export const getByArea = (period = {}) => api.get("/reports/by-area", { params: period }).then((res) => res.data);

export const getEvolution = (months = 12) =>
  api.get("/reports/evolution", { params: { months } }).then((res) => res.data);

export const exportCsv = (period = {}) =>
  api.get("/reports/export/csv", { params: period, responseType: "blob" }).then((res) => res.data);
