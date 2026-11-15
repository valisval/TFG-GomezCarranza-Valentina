import { Menu } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, Outlet, useLocation } from "react-router-dom";

import { getHolidaysStatus } from "../../api/holidays";
import { PATHS, ROUTES, canAccess } from "../../config/routes.js";
import { useAuth } from "../../context/AuthContext.jsx";
import useLocalStorage from "../../hooks/useLocalStorage.js";
import useMediaQuery from "../../hooks/useMediaQuery.js";
import Alert from "../ui/Alert.jsx";
import Sidebar from "./Sidebar.jsx";

export default function Layout() {
  const { user } = useAuth();
  const location = useLocation();
  const [missingYears, setMissingYears] = useState([]);
  const [dismissedKey, setDismissedKey] = useState(null);

  // Barra lateral: la preferencia de colapsada se recuerda; debajo de 900px es un panel superpuesto.
  const [collapsed, setCollapsed] = useLocalStorage("af_sidebar_collapsed", false);
  const isMobile = useMediaQuery("(max-width: 899px)");
  const [mobileOpen, setMobileOpen] = useState(false);

  // Quien puede gestionar feriados (HR Manager e Administrador IT) ve el aviso de feriados faltantes.
  const canManageHolidays = canAccess(user, ROUTES.find((route) => route.id === "feriados"));
  const notice = location.state?.notice;

  // Aviso si el anio en curso (o, desde el 1/10, el siguiente) no tiene feriados cargados.
  useEffect(() => {
    if (!canManageHolidays) return;
    getHolidaysStatus()
      .then((status) => setMissingYears(status.missing_years))
      .catch(() => {});
  }, [canManageHolidays, location.pathname]);

  // El panel se cierra al navegar, con Esc o al pasar a pantalla grande; mientras esta abierto no se desplaza la pagina.
  useEffect(() => setMobileOpen(false), [location.pathname, isMobile]);
  useEffect(() => {
    if (!mobileOpen) return undefined;
    const onKey = (event) => event.key === "Escape" && setMobileOpen(false);
    document.addEventListener("keydown", onKey);
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = previous;
    };
  }, [mobileOpen]);

  return (
    <div className="relative flex min-h-screen">
      {isMobile && mobileOpen && (
        <div className="fixed inset-0 z-[35] bg-prussian/45" onClick={() => setMobileOpen(false)} aria-hidden="true" />
      )}
      <Sidebar
        isMobile={isMobile}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((value) => !value)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Barra superior minima, solo en pantallas chicas: abre el panel de navegacion */}
        {isMobile && (
          <header className="sticky top-0 z-10 flex h-16 shrink-0 items-center gap-3 border-b border-line bg-ivory px-4">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Abrir menú"
              aria-expanded={mobileOpen}
              aria-controls="app-sidebar"
              className="flex h-[42px] w-[42px] items-center justify-center rounded-control border border-line bg-white text-prussian transition-colors hover:bg-cyan"
            >
              <Menu size={20} strokeWidth={2.2} aria-hidden="true" />
            </button>
            <span className="font-display text-[19px] font-bold tracking-[-0.02em] text-prussian">AbsenceFlow</span>
          </header>
        )}

        <main className="min-w-0 flex-1 px-[clamp(16px,3vw,36px)] pb-14 pt-7">
          {notice && dismissedKey !== location.key && (
            <Alert variant="warning" className="mb-4">
              <div className="flex items-start justify-between">
                <p>{notice}</p>
                <button type="button" onClick={() => setDismissedKey(location.key)} aria-label="Cerrar aviso" className="ml-4 font-bold">
                  ×
                </button>
              </div>
            </Alert>
          )}
          {missingYears.map((year) => (
            <Alert key={year} variant="warning" className="mb-4">
              No hay feriados cargados para {year}.{" "}
              <Link to={PATHS.feriados} className="font-bold underline">
                Cargarlos
              </Link>
            </Alert>
          ))}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
