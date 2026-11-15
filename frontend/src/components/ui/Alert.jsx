import { CircleAlert, CircleCheckBig, Info, TriangleAlert } from "lucide-react";

const VARIANTS = {
  error: { box: "border-error-line bg-error-bg text-error-fg", Icon: CircleAlert, role: "alert" },
  warning: { box: "border-linen-line bg-linen text-pending-fg", Icon: TriangleAlert, role: "status" },
  success: { box: "border-approved-bg bg-approved-bg text-approved-fg", Icon: CircleCheckBig, role: "status" },
  info: { box: "border-line bg-cyan text-prussian", Icon: Info, role: "status" },
};

/** Mensaje en linea: error, aviso, exito o informacion. */
export default function Alert({ variant = "info", className = "", children }) {
  const { box, Icon, role } = VARIANTS[variant];
  return (
    <div role={role} className={`flex items-start gap-2.5 rounded-control border px-3 py-2.5 text-small ${box} ${className}`}>
      <Icon size={16} strokeWidth={2.2} className="mt-px shrink-0" aria-hidden="true" />
      <div className="min-w-0">{children}</div>
    </div>
  );
}
