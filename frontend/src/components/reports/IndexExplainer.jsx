import Card from "../ui/Card.jsx";

/** Que mide el indice y que tipos suman (los mismos para todas las metricas de Dashboard y Reportes). */
export default function IndexExplainer({ summary }) {
  if (!summary) return null;
  return (
    <Card className="mb-5 p-[22px]">
      <h2 className="font-display text-h3 text-ink">Qué mide el índice de ausentismo</h2>
      <p className="mb-3 mt-1 text-small text-ink-muted">
        Días hábiles de ausencias aprobadas ÷ días hábiles disponibles de los empleados activos, en el período. Todas las
        cifras de esta pantalla (ausencias computables, duración, tipos, áreas) cuentan solo estos tipos.
      </p>
      <div className="flex flex-col gap-3 sm:flex-row sm:gap-10">
        <div>
          <p className="mb-1.5 text-label uppercase text-approved-fg">Incluidos</p>
          <ul className="flex flex-wrap gap-2" aria-label="Tipos incluidos en el índice">
            {summary.included_types.length === 0 && <li className="text-small text-ink-muted">Ninguno</li>}
            {summary.included_types.map((type) => (
              <li key={type.code} className="rounded-full bg-approved-bg px-3 py-1 text-small font-bold text-approved-fg">
                {type.name}
              </li>
            ))}
          </ul>
        </div>
        <div>
          <p className="mb-1.5 text-label uppercase text-ink-muted">No incluidos (ausencias planificadas)</p>
          <ul className="flex flex-wrap gap-2" aria-label="Tipos excluidos del índice">
            {summary.excluded_types.length === 0 && <li className="text-small text-ink-muted">Ninguno</li>}
            {summary.excluded_types.map((type) => (
              <li key={type.code} className="rounded-full border border-line bg-ivory px-3 py-1 text-small font-bold text-ink-muted">
                {type.name}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Card>
  );
}
