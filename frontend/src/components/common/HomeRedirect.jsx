import { Navigate } from "react-router-dom";

import { defaultRoute } from "../../config/routes.js";
import { useAuth } from "../../context/AuthContext.jsx";

export default function HomeRedirect() {
  const { user } = useAuth();
  return <Navigate to={defaultRoute(user)} replace />;
}
