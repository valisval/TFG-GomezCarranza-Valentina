import { Route, Routes } from "react-router-dom";

import HomeRedirect from "./components/common/HomeRedirect.jsx";
import ProtectedRoute from "./components/common/ProtectedRoute.jsx";
import RoleRoute from "./components/common/RoleRoute.jsx";
import Layout from "./components/layout/Layout.jsx";
import { ROUTES } from "./config/routes.js";
import AbsenceDetail from "./pages/AbsenceDetail.jsx";
import Areas from "./pages/Areas.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Employees from "./pages/Employees.jsx";
import ForgotPassword from "./pages/auth/ForgotPassword.jsx";
import History from "./pages/History.jsx";
import Holidays from "./pages/Holidays.jsx";
import Inicio from "./pages/Inicio.jsx";
import Login from "./pages/auth/Login.jsx";
import MisAusencias from "./pages/MisAusencias.jsx";
import Profile from "./pages/Profile.jsx";
import RegisterAbsence from "./pages/RegisterAbsence.jsx";
import Reports from "./pages/Reports.jsx";
import ResetPassword from "./pages/auth/ResetPassword.jsx";
import Users from "./pages/Users.jsx";
import UsersSummary from "./pages/UsersSummary.jsx";
import Validations from "./pages/Validations.jsx";

// Pantalla de cada ruta de config/routes.js (alli estan las rutas y los roles permitidos).
const SCREENS = {
  inicio: <Inicio />,
  misAusencias: <MisAusencias />,
  misAusenciasNueva: <RegisterAbsence own />,
  miAusenciaDetalle: <AbsenceDetail context="own" />,
  dashboard: <Dashboard />,
  validaciones: <Validations />,
  validacionDetalle: <AbsenceDetail context="validations" />,
  ausencias: <History />,
  ausenciaDetalle: <AbsenceDetail context="management" />,
  ausenciasNueva: <RegisterAbsence />,
  reportes: <Reports />,
  empleados: <Employees />,
  areas: <Areas />,
  feriados: <Holidays />,
  usuariosResumen: <UsersSummary />,
  usuarios: <Users />,
  perfil: <Profile />,
};

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      <Route path="/reset-password" element={<ResetPassword mode="reset" />} />
      <Route path="/activar-cuenta" element={<ResetPassword mode="activation" />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          {ROUTES.map((route) => (
            <Route
              key={route.id}
              path={route.path}
              element={<RoleRoute route={route}>{SCREENS[route.id]}</RoleRoute>}
            />
          ))}
          <Route path="*" element={<HomeRedirect />} />
        </Route>
      </Route>
    </Routes>
  );
}
