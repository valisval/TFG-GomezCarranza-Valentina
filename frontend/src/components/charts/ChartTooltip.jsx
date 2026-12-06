/** Tooltip del sistema: fondo Prussian, texto blanco, esquinas de 8 px (igual que el de la barra lateral). */
export default function ChartTooltip({ active, payload, label, format = (value) => value, unitLabel }) {
  if (!active || !payload?.length) return null;
  const point = payload[0].payload;
  return (
    <div className="rounded-lg bg-prussian px-3 py-2 text-small text-white shadow-lg">
      <p className="font-bold">{point.tooltipTitle ?? label}</p>
      <p className="tabular-nums">
        {format(payload[0].value)}
        {unitLabel ? ` ${unitLabel}` : ""}
      </p>
    </div>
  );
}
