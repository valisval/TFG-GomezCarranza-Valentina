import { Navigate } from "react-router-dom";

import { canAccess, defaultRoute, denialReason } from "../../config/routes.js";
import { useAuth } from "../../context/AuthContext.jsx";

/** Deja pasar solo a los roles de la ruta; si no, redirige al inicio del usuario con un aviso. */
export default function RoleRoute({ route, children }) {
  const { user } = useAuth();

  if (!canAccess(user, route)) {
    return <Navigate to={defaultRoute(user)} replace state={{ notice: denialReason(user, route) }} />;
  }
  return children;
}
