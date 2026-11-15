import api from "./axios";

export const getMySummary = () => api.get("/me/summary").then((res) => res.data);

export const getMyBalances = (params = {}) => api.get("/me/balances", { params }).then((res) => res.data);

export const listMyAbsences = (params = {}) => api.get("/me/absences", { params }).then((res) => res.data);

export const createMyAbsence = (payload) => api.post("/me/absences", payload).then((res) => res.data);

export const getMyAbsence = (id) => api.get(`/me/absences/${id}`).then((res) => res.data);
