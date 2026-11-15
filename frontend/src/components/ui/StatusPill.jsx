// Estados de una ausencia: texto, fondo y punto del sistema de diseño (el punto cumple 3:1 sobre su pastilla).
const STATUS = {
  pending: { label: "Pendiente", pill: "bg-pending-bg text-pending-fg", dot: "bg-pending-dot" },
  approved: { label: "Aprobada", pill: "bg-approved-bg text-approved-fg", dot: "bg-approved-dot" },
  rejected: { label: "Rechazada", pill: "bg-rejected-bg text-rejected-fg", dot: "bg-rejected-dot" },
};

export const STATUS_DOT_CLASS = Object.fromEntries(Object.entries(STATUS).map(([key, value]) => [key, value.dot]));
export const STATUS_LABEL = Object.fromEntries(Object.entries(STATUS).map(([key, value]) => [key, value.label]));

export default function StatusPill({ status, children }) {
  const style = STATUS[status];
  if (!style) return null;
  return (
    <span className={`inline-flex items-center gap-[7px] rounded-full py-1 pl-2.5 pr-3 text-label font-bold tracking-[.03em] ${style.pill}`}>
      <span className={`h-[7px] w-[7px] rounded-full ${style.dot}`} aria-hidden="true" />
      {children ?? style.label}
    </span>
  );
}
