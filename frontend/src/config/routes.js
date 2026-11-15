// Unica fuente de verdad de rutas, menu y permisos por rol del front.
// Debe mantenerse alineada con la tabla de permisos del back (backend/app/core/roles.py y los
// `require_roles(...)` de cada router). El back siempre es quien hace cumplir los permisos: esto solo
// decide que se muestra y a donde se redirige.
import { ROLES } from "../constants/roles.js";

const { HR_MANAGER, COORDINADOR, ANALISTA, EMPLEADO, ADMIN_IT } = ROLES;

const ANY_ROLE = [HR_MANAGER, COORDINADOR, ANALISTA, EMPLEADO, ADMIN_IT]; // todos menos "Sin rol"
const MANAGEMENT = [HR_MANAGER, COORDINADOR, ANALISTA];

export const SECTIONS = [
  { id: "principal", label: null },
  { id: "gestion", label: "Gestión" },
  { id: "admin", label: "Administración" },
  { id: "cuenta", label: null },
];

// icon: nombre del icono del menu (ver components/layout/NavIcon.jsx).
// requiresEmployee: la pantalla usa los endpoints /me, que necesitan un empleado vinculado.
// menu: false = ruta sin entrada propia en el menu.
export const ROUTES = [
  { id: "inicio", icon: "home", path: "/inicio", label: "Inicio", section: "principal", roles: ANY_ROLE, requiresEmployee: true, menu: true },
  { id: "misAusencias", icon: "calendar-plus", path: "/mis-ausencias", label: "Mis ausencias", section: "principal", roles: ANY_ROLE, requiresEmployee: true, menu: true },
  { id: "misAusenciasNueva", icon: "calendar-plus", path: "/mis-ausencias/nueva", label: "Nueva ausencia", section: "principal", roles: ANY_ROLE, requiresEmployee: true, menu: false },
  { id: "miAusenciaDetalle", icon: "calendar-plus", path: "/mis-ausencias/:id", label: "Detalle de ausencia", section: "principal", roles: ANY_ROLE, requiresEmployee: true, menu: false },

  { id: "dashboard", icon: "dashboard", path: "/gestion/dashboard", label: "Dashboard", section: "gestion", roles: MANAGEMENT, menu: true },
  { id: "validaciones", icon: "check", path: "/gestion/validaciones", label: "Validaciones", section: "gestion", roles: [HR_MANAGER, COORDINADOR], menu: true },
  { id: "ausencias", icon: "list", path: "/gestion/ausencias", label: "Ausencias", section: "gestion", roles: MANAGEMENT, menu: true },
  { id: "ausenciasNueva", icon: "list", path: "/gestion/ausencias/nueva", label: "Registrar ausencia", section: "gestion", roles: MANAGEMENT, menu: false },
  { id: "ausenciaDetalle", icon: "list", path: "/gestion/ausencias/:id", label: "Detalle de ausencia", section: "gestion", roles: MANAGEMENT, menu: false },
  { id: "validacionDetalle", icon: "check", path: "/gestion/validaciones/:id", label: "Detalle de validación", section: "gestion", roles: [HR_MANAGER, COORDINADOR], menu: false },
  { id: "reportes", icon: "chart", path: "/gestion/reportes", label: "Reportes", section: "gestion", roles: MANAGEMENT, menu: true },
  { id: "empleados", icon: "users", path: "/gestion/empleados", label: "Empleados", section: "gestion", roles: [HR_MANAGER, ADMIN_IT], menu: true },
  { id: "areas", icon: "building", path: "/gestion/areas", label: "Áreas", section: "gestion", roles: [ADMIN_IT], menu: true },
  { id: "feriados", icon: "calendar", path: "/gestion/feriados", label: "Feriados", section: "gestion", roles: [HR_MANAGER, ADMIN_IT], menu: true },

  { id: "usuariosResumen", icon: "pie", path: "/admin/resumen", label: "Resumen de usuarios", section: "admin", roles: [ADMIN_IT], menu: true },
  { id: "usuarios", icon: "shield", path: "/admin/usuarios", label: "Usuarios", section: "admin", roles: [ADMIN_IT], menu: true },

  // El perfil no tiene entrada en el menu: se abre desde el bloque de usuario al pie de la barra lateral.
  { id: "perfil", icon: "user", path: "/perfil", label: "Perfil", section: "cuenta", roles: ANY_ROLE, menu: false },
];

export const PATHS = Object.fromEntries(ROUTES.map((route) => [route.id, route.path]));

export function canAccess(user, route) {
  if (!user?.role?.name || !route.roles.includes(user.role.name)) return false;
  return !route.requiresEmployee || Boolean(user.employee_id);
}

/** Motivo por el que el usuario no puede entrar a una ruta (para el aviso de redireccion). */
export function denialReason(user, route) {
  const roleAllowed = route.roles.includes(user?.role?.name);
  if (roleAllowed && route.requiresEmployee && !user?.employee_id) {
    return "Tu usuario no está vinculado a un empleado. Pedile a RRHH que complete el vínculo.";
  }
  return "No tenés acceso a esa sección.";
}

/** Secciones del menu con las entradas que el usuario puede ver. */
export function menuSections(user) {
  return SECTIONS.map((section) => ({
    ...section,
    items: ROUTES.filter((route) => route.menu && route.section === section.id && canAccess(user, route)),
  })).filter((section) => section.items.length > 0);
}

// Orden en que se elige la pantalla de inicio despues del login (la primera que el usuario pueda ver).
const LANDING_PRIORITY = ["inicio", "dashboard", "usuariosResumen", "usuarios", "empleados", "areas", "feriados"];

/**
 * Pantalla de inicio despues del login: Inicio si el usuario tiene empleado vinculado; si no, la primera
 * seccion de gestion/administracion permitida (segun LANDING_PRIORITY); y como ultimo recurso, el perfil.
 */
export function defaultRoute(user) {
  const first = LANDING_PRIORITY.map((id) => ROUTES.find((route) => route.id === id)).find((route) =>
    canAccess(user, route)
  );
  return (first ?? ROUTES.find((route) => route.id === "perfil")).path;
}
