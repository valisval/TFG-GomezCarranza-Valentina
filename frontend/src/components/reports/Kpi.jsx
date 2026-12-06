import Card from "../ui/Card.jsx";

/** Indicador: titulo, cifra grande (Bricolage) y una aclaracion de que mide. */
export default function Kpi({ label, value, caption, title }) {
  return (
    <Card className="p-5" title={title}>
      <p className="text-body font-bold text-ink">{label}</p>
      <p className="mt-2 font-display text-kpi tabular-nums text-ink">{value}</p>
      {caption && <p className="mt-2 text-small text-ink-muted">{caption}</p>}
    </Card>
  );
}
