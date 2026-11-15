// Codigo del tipo de ausencia con tratamiento propio en Inicio (siempre por codigo, nunca por id).
export const VACATION_CODE = "vacaciones";

export const STATUS_LABELS = {
  pending: "Pendiente",
  approved: "Aprobada",
  rejected: "Rechazada",
};

export const STATUS_BADGE = {
  pending: "bg-[#FEF3E2] text-[#D97A0B]",
  approved: "bg-[#E7F8EF] text-[#16A34A]",
  rejected: "bg-[#FDECEC] text-[#DC2626]",
};

export const STATUS_DOT = {
  pending: "#F59E0B",
  approved: "#22C55E",
  rejected: "#EF4444",
};

export const formatDate = (iso) => (iso ? iso.split("-").reverse().join("/") : "");

export const formatDateTime = (iso) =>
  iso ? new Date(iso).toLocaleString("es-AR", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "";

export const daysLabel = (days, basis) =>
  days === null || days === undefined ? "-" : `${days} ${days === 1 ? "día" : "días"}${basis === "habiles" ? " hábiles" : basis === "corridos" ? " corridos" : ""}`;
