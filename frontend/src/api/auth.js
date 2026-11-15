import api from "./axios";

export const login = (email, password) =>
  api.post("/auth/login", { email, password }).then((res) => res.data);

export const refresh = () => api.post("/auth/refresh").then((res) => res.data);

export const forgotPassword = (email) =>
  api.post("/auth/forgot-password", { email }).then((res) => res.data);

export const getMe = () => api.get("/users/me").then((res) => res.data);


// Cambio de contrasena de quien ya inicio sesion: envia el enlace al correo de la cuenta.
export const requestPasswordChange = () => api.post("/auth/request-password-change").then((res) => res.data);

// Elegir la contrasena con el token del correo (activacion de cuenta o cambio de contrasena).
export const resetPassword = (token, new_password) =>
  api.post("/auth/reset-password", { token, new_password }).then((res) => res.data);
