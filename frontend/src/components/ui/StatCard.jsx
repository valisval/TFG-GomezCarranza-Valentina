import { Link } from "react-router-dom";

import Card from "./Card.jsx";

/** Tarjeta de cifra: titulo, descripcion y valor grande (Bricolage). tone="warm" usa la variante Linen. */
export default function StatCard({ title, caption, captionClassName = "text-label uppercase", value, valueClass = "text-ink", badge, icon, tone = "default", to, children }) {
  const warm = tone === "warm";
  const body = (
    <Card variant={warm ? "warm" : "default"} className={`p-5 ${to ? "transition-shadow hover:shadow-md" : ""}`}>
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <h2 className="flex flex-wrap items-center gap-2 text-body font-bold text-ink">
            {icon}
            {title}
            {badge}
          </h2>
          <p className={`mt-0.5 ${captionClassName} ${warm ? "text-linen-ink" : "text-ink-muted"}`}>{caption}</p>
        </div>
        <p className={`shrink-0 text-right font-display text-kpi tabular-nums ${valueClass}`}>{value}</p>
      </div>
      {children}
    </Card>
  );
  return to ? (
    <Link to={to} className="block rounded-card text-ink hover:text-ink">
      {body}
    </Link>
  ) : (
    body
  );
}
