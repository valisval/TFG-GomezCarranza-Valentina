import api from "./axios";

export const listAreas = () => api.get("/areas").then((res) => res.data);

export const createArea = (name) => api.post("/areas", { name }).then((res) => res.data);

export const updateArea = (id, name) => api.put(`/areas/${id}`, { name }).then((res) => res.data);

export const deleteArea = (id) => api.delete(`/areas/${id}`);
