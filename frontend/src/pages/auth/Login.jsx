import { Eye, EyeOff } from "lucide-react";
import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import LoginLayout from "../../components/auth/LoginLayout.jsx";
import Field from "../../components/common/Field.jsx";
import Alert from "../../components/ui/Alert.jsx";
import { useAuth } from "../../context/AuthContext.jsx";
import { apiErrorMessage } from "../../utils/errors.js";

const loginInput =
  "h-[46px] w-full rounded-control border border-field bg-white px-3.5 text-[15px] text-ink placeholder:text-placeholder focus:border-prussian focus:outline-none focus:ring-[3px] focus:ring-ice";

export default function Login() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(apiErrorMessage(err, "No se pudo iniciar sesión"));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <LoginLayout>
      <h1 className="mb-1.5 font-display text-h1 text-ink">Iniciá sesión</h1>
      <p className="mb-7 text-[15px] text-ink-muted">Ingresá tus credenciales para continuar.</p>

      <form onSubmit={handleSubmit} noValidate={false}>
        <Field label="Email" htmlFor="email" className="mb-[18px]">
          <input
            id="email"
            name="email"
            type="email"
            required
            autoComplete="username"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="nombre@empresa.com"
            className={loginInput}
          />
        </Field>

        <div className="mb-1.5 flex items-baseline justify-between">
          <label htmlFor="password" className="text-small font-bold text-ink">
            Contraseña
          </label>
          <Link to="/forgot-password" className="text-small font-bold text-link underline-offset-2 hover:text-prussian hover:underline">
            ¿Olvidaste tu contraseña?
          </Link>
        </div>
        <div className="relative mb-6">
          <input
            id="password"
            name="password"
            type={showPassword ? "text" : "password"}
            required
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className={`${loginInput} pr-12`}
          />
          <button
            type="button"
            onClick={() => setShowPassword((value) => !value)}
            aria-label={showPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
            aria-pressed={showPassword}
            className="absolute right-1.5 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-lg text-ink-muted transition-colors hover:bg-cyan hover:text-prussian"
          >
            {showPassword ? <EyeOff size={19} strokeWidth={2} aria-hidden="true" /> : <Eye size={19} strokeWidth={2} aria-hidden="true" />}
          </button>
        </div>

        {error && (
          <Alert variant="error" className="mb-4">
            {error}
          </Alert>
        )}

        <button type="submit" disabled={submitting} className="btn-primary h-12 w-full text-[15px]">
          {submitting ? "Ingresando..." : "Ingresar al sistema"}
        </button>
      </form>
    </LoginLayout>
  );
}
