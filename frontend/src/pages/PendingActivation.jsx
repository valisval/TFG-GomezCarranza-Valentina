import { useNavigate } from "react-router-dom";

import AuthLayout from "../components/auth/AuthLayout.jsx";
import { useAuth } from "../context/AuthContext.jsx";

export default function PendingActivation() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <AuthLayout title="Cuenta pendiente de activación" subtitle={user?.email}>
      <p className="mb-6 text-sm leading-relaxed text-slate-600">
        Tu cuenta fue creada correctamente, pero todavía no tiene un rol ni un empleado asignados. Un responsable de
        RRHH o de IT tiene que activarla antes de que puedas usar el sistema.
      </p>
      <button type="button" onClick={handleLogout} className="btn-secondary w-full">
        Cerrar sesión
      </button>
    </AuthLayout>
  );
}
