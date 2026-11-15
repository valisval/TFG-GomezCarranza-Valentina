import { Check, ChevronLeft, LogOut, X } from "lucide-react";
import { Link, NavLink, useNavigate } from "react-router-dom";

import { PATHS, menuSections } from "../../config/routes.js";
import { useAuth } from "../../context/AuthContext.jsx";
import Avatar from "../ui/Avatar.jsx";
import Tooltip from "../ui/Tooltip.jsx";
import NavIcon from "./NavIcon.jsx";

const iconButton =
  "flex h-9 w-9 shrink-0 items-center justify-center rounded-[9px] text-sidebar-muted transition-colors hover:bg-ice/[.12] hover:text-white";

/**
 * Barra lateral (Prussian). Expandida 256px / colapsada 76px con tooltips; por debajo de 900px es un panel
 * superpuesto (isMobile) que abre y cierra el Layout.
 */
export default function Sidebar({ isMobile, collapsed, onToggleCollapse, mobileOpen, onCloseMobile }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const sections = menuSections(user);

  const showLabels = isMobile || !collapsed;
  const hiddenOffscreen = isMobile && !mobileOpen;

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const asideClass = isMobile
    ? `fixed left-0 top-0 z-40 flex h-screen w-[280px] flex-col bg-prussian transition-transform duration-[250ms] ease-out ${
        mobileOpen ? "translate-x-0 shadow-[0_0_60px_rgba(14,28,54,.4)]" : "-translate-x-[105%]"
      }`
    : `sticky top-0 z-20 flex h-screen shrink-0 flex-col bg-prussian transition-[width] duration-200 ease-out ${
        collapsed ? "w-[76px]" : "w-[256px]"
      }`;

  return (
    <aside
      id="app-sidebar"
      aria-label="Barra lateral"
      className={asideClass}
      // Cerrado en pantallas chicas: fuera de la pantalla, sin foco ni lectores de pantalla
      {...(hiddenOffscreen ? { inert: "", "aria-hidden": true } : {})}
    >
      <div className={`flex items-center gap-[11px] py-[22px] ${showLabels ? "pl-5 pr-[18px]" : "justify-center"}`}>
        <Link to="/" aria-label="AbsenceFlow, ir al inicio" className={`flex min-w-0 items-center gap-[11px] rounded-lg text-white hover:text-white ${showLabels ? "flex-1" : ""}`}>
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-control bg-ice text-prussian">
            <Check size={19} strokeWidth={2.6} aria-hidden="true" />
          </span>
          {showLabels && <span className="whitespace-nowrap font-display text-[19px] font-bold tracking-[-0.02em]">AbsenceFlow</span>}
        </Link>
        {isMobile && (
          <button type="button" onClick={onCloseMobile} aria-label="Cerrar menú" className={iconButton}>
            <X size={20} strokeWidth={2.2} aria-hidden="true" />
          </button>
        )}
      </div>

      {!isMobile && (
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? "Expandir barra lateral" : "Colapsar barra lateral"}
          aria-expanded={!collapsed}
          aria-controls="app-sidebar"
          title={collapsed ? "Expandir barra lateral" : "Colapsar barra lateral"}
          className="absolute -right-3.5 top-7 z-30 flex h-7 w-7 items-center justify-center rounded-full border border-line bg-white p-0 text-prussian shadow-toggle transition-colors hover:bg-cyan"
        >
          <ChevronLeft
            size={15}
            strokeWidth={2.4}
            className={`transition-transform duration-200 ${collapsed ? "rotate-180" : ""}`}
            aria-hidden="true"
          />
        </button>
      )}

      <nav aria-label="Principal" className="flex-1 overflow-y-auto overflow-x-hidden px-3 py-1.5">
        {sections.map((section) => (
          <div key={section.id} className="mb-3 flex flex-col gap-1">
            {section.label &&
              (showLabels ? (
                <p className="px-3 pb-1 pt-2 text-label uppercase text-sidebar-muted">{section.label}</p>
              ) : (
                <hr className="mx-3 my-2 border-ice/[.16]" />
              ))}
            {section.items.map((item) => (
              <Tooltip key={item.id} label={item.label} enabled={!showLabels}>
                <NavLink
                  to={item.path}
                  aria-label={showLabels ? undefined : item.label}
                  className={({ isActive }) =>
                    `flex h-11 items-center gap-3 rounded-control text-[15px] transition-colors ${
                      showLabels ? "px-3" : "justify-center"
                    } ${
                      isActive
                        ? "bg-ice font-bold text-prussian hover:text-prussian"
                        : "text-sidebar-muted hover:bg-ice/[.12] hover:text-white"
                    }`
                  }
                >
                  <NavIcon name={item.icon} />
                  {showLabels && <span className="overflow-hidden whitespace-nowrap">{item.label}</span>}
                </NavLink>
              </Tooltip>
            ))}
          </div>
        ))}
      </nav>

      <div
        className={`flex items-center border-t border-ice/[.16] py-4 ${
          showLabels ? "gap-[11px] px-3.5" : "flex-col gap-2.5"
        }`}
      >
        <Tooltip label={`${user?.full_name} · ${user?.role?.name}`} enabled={!showLabels} className={showLabels ? "min-w-0 flex-1" : ""}>
          <Link
            to={PATHS.perfil}
            aria-label={`Mi perfil: ${user?.full_name}`}
            className="flex min-w-0 items-center gap-[11px] rounded-lg text-white hover:text-white"
          >
            <Avatar name={user?.full_name} />
            {showLabels && (
              <span className="min-w-0">
                <span className="block truncate text-body font-bold text-white">{user?.full_name}</span>
                <span className="block truncate text-label normal-case tracking-normal text-sidebar-muted">{user?.role?.name}</span>
              </span>
            )}
          </Link>
        </Tooltip>
        <Tooltip label="Cerrar sesión" enabled={!showLabels}>
          <button type="button" onClick={handleLogout} aria-label="Cerrar sesión" title={showLabels ? "Cerrar sesión" : undefined} className={iconButton}>
            <LogOut size={18} strokeWidth={2} aria-hidden="true" />
          </button>
        </Tooltip>
      </div>
    </aside>
  );
}
