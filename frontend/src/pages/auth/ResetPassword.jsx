import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { resetPassword } from "../../api/auth";
import AuthField from "../../components/auth/AuthField.jsx";
import AuthLayout from "../../components/auth/AuthLayout.jsx";
import { PASSWORD_HINT, PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from "../../constants/password.js";
import { useAuth } from "../../context/AuthContext.jsx";
import { apiErrorMessage } from "../../utils/errors.js";

const COPY = {
  reset: {
    title: "Elegí tu nueva contraseña",
    subtitle: "Ingresá la contraseña que vas a usar de ahora en más.",
    button: "Guardar contraseña",
    done: "Tu contraseña quedó actualizada. Ya podés iniciar sesión.",
  },
  activation: {
    title: "Activá tu cuenta",
    subtitle: "Elegí la contraseña con la que vas a ingresar a AbsenceFlow.",
    button: "Activar cuenta",
    done: "Tu cuenta quedó activada. Ya podés iniciar sesión.",
  },
};

const tokenFromHash = (hash) => new URLSearchParams(hash.replace(/^#/, "")).get("token") || "";

/** Pantalla a la que lleva el enlace del correo. El token viaja en el fragmento (#token=...), no en la query. */
export default function ResetPassword({ mode = "reset" }) {
  const copy = COPY[mode];
  const { logout } = useAuth();
  const { hash } = useLocation();
  const [token, setToken] = useState(() => tokenFromHash(window.location.hash));
  const [form, setForm] = useState({ password: "", confirm: "" });
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Toma el token del enlace (tambien si se abre otro enlace con esta pantalla ya abierta) y lo borra de la
  // barra de direcciones (historial, capturas, etc.)
  useEffect(() => {
    const value = tokenFromHash(hash);
    if (value) {
      setToken(value);
      setError("");
      setDone(false);
    }
    if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);
  }, [hash]);

  const handleChange = (event) => setForm((prev) => ({ ...prev, [event.target.name]: event.target.value }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    if (form.password !== form.confirm) {
      setError("Las contraseñas no coinciden");
      return;
    }
    setSubmitting(true);
    try {
      await resetPassword(token, form.password);
      logout(); // cambiar la contraseña cierra todas las sesiones, tambien la de este navegador
      setDone(true);
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo guardar la contraseña"));
    } finally {
      setSubmitting(false);
    }
  };

  if (!token) {
    return (
      <AuthLayout title="Enlace no válido" subtitle="Falta el código del enlace.">
        <p className="mb-4 text-sm text-slate-600">Abrí el enlace completo que te enviamos por correo, o pedí uno nuevo.</p>
        <Link to="/forgot-password" className="block text-center text-sm font-medium text-primary-700 hover:underline">
          Pedir un enlace nuevo
        </Link>
      </AuthLayout>
    );
  }

  if (done) {
    return (
      <AuthLayout title="¡Listo!" subtitle={copy.done}>
        <Link to="/login" className="btn-primary w-full">
          Ir a iniciar sesión
        </Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title={copy.title} subtitle={copy.subtitle}>
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <AuthField
            label="Nueva contraseña"
            id="password"
            type="password"
            required
            minLength={PASSWORD_MIN_LENGTH}
            maxLength={PASSWORD_MAX_LENGTH}
            autoComplete="new-password"
            value={form.password}
            onChange={handleChange}
          />
          <p className="mt-1 text-xs text-slate-500">{PASSWORD_HINT}</p>
        </div>
        <AuthField
          label="Repetir contraseña"
          id="confirm"
          type="password"
          required
          autoComplete="new-password"
          value={form.confirm}
          onChange={handleChange}
        />
        {error && (
          <p className="text-sm text-red-600">
            {error}{" "}
            {/vencio|valido/i.test(error) && (
              <Link to="/forgot-password" className="font-semibold underline">
                Pedir un enlace nuevo
              </Link>
            )}
          </p>
        )}
        <button type="submit" disabled={submitting} className="btn-primary w-full">
          {submitting ? "Guardando..." : copy.button}
        </button>
      </form>
    </AuthLayout>
  );
}
