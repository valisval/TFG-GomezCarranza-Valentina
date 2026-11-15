import { Navigate, Outlet } from "react-router-dom";

import { ROLES } from "../../constants/roles.js";
import { useAuth } from "../../context/AuthContext.jsx";
import PendingActivation from "../../pages/PendingActivation.jsx";

export default function ProtectedRoute() {
  const { isAuthenticated, loading, user } = useAuth();

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center text-slate-500">
        Cargando...
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (user?.role?.name === ROLES.SIN_ROL) {
    return <PendingActivation />;
  }

  return <Outlet />;
}
