import {
  Building2,
  CalendarDays,
  CalendarPlus,
  ChartColumn,
  ChartPie,
  CircleCheck,
  ClipboardList,
  House,
  LayoutDashboard,
  User,
  UserCog,
  Users,
} from "lucide-react";

// Icono de cada entrada del menu (campo `icon` de config/routes.js)
const ICONS = {
  home: House,
  "calendar-plus": CalendarPlus,
  dashboard: LayoutDashboard,
  check: CircleCheck,
  list: ClipboardList,
  chart: ChartColumn,
  users: Users,
  building: Building2,
  calendar: CalendarDays,
  pie: ChartPie,
  shield: UserCog,
  user: User,
};

export default function NavIcon({ name, size = 20 }) {
  const Icon = ICONS[name] ?? House;
  return <Icon size={size} strokeWidth={2} className="shrink-0" aria-hidden="true" />;
}
