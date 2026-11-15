import api from "./axios";

export const listUsers = () => api.get("/users").then((res) => res.data);

export const getUsersSummary = () => api.get("/users/summary").then((res) => res.data);

export const assignUser = (id, payload) => api.put(`/users/${id}/assignment`, payload).then((res) => res.data);

export const createUser = (payload) => api.post("/users", payload).then((res) => res.data);

export const updateUser = (id, payload) => api.put(`/users/${id}`, payload).then((res) => res.data);

export const resetUserPassword = (id) => api.post(`/users/${id}/reset-password`).then((res) => res.data);

export const resendInvitation = (id) => api.post(`/users/${id}/resend-invitation`).then((res) => res.data);
