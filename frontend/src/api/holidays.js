import api from "./axios";

export const listHolidays = (from, to) => api.get("/holidays", { params: { from, to } }).then((res) => res.data);

export const listHolidaysForManagement = (year) =>
  api.get("/holidays/manage", { params: { year } }).then((res) => res.data);

export const getHolidaysStatus = () => api.get("/holidays/status").then((res) => res.data);

export const createHoliday = (payload) => api.post("/holidays", payload).then((res) => res.data);

export const updateHoliday = (id, payload) => api.put(`/holidays/${id}`, payload).then((res) => res.data);

export const deleteHoliday = (id) => api.delete(`/holidays/${id}`);
