import { Bar, BarChart, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import ChartTooltip from "./ChartTooltip.jsx";
import { AXIS_TICK, CHART } from "./colors.js";

// Etiqueta del eje X en varias lineas (por palabras) para que las de areas o tipos largos no se pisen
function WrappedTick({ x, y, payload }) {
  const lines = [];
  for (const word of String(payload.value).split(" ")) {
    const last = lines[lines.length - 1];
    if (last && `${last} ${word}`.length <= 13) lines[lines.length - 1] = `${last} ${word}`;
    else lines.push(word);
  }
  return (
    <text x={x} y={y + 14} textAnchor="middle" fill={CHART.axis} fontSize={12}>
      {lines.map((line, index) => (
        <tspan key={index} x={x} dy={index === 0 ? 0 : 14}>
          {line}
        </tspan>
      ))}
    </text>
  );
}

const valueLabel = { fill: CHART.ink, fontSize: 13, fontWeight: 700 };

/**
 * Barras con esquinas redondeadas y el valor escrito encima (por eso el eje Y no se dibuja).
 * data: [{ label, value, tooltipTitle? }]. horizontal=true para etiquetas largas (el valor va a la derecha).
 */
export default function BarsChart({ data, format = (value) => value, unitLabel, height = 240, horizontal = false, labelWidth = 150 }) {
  if (horizontal) {
    return (
      <ResponsiveContainer width="100%" height={Math.max(height, data.length * 44 + 16)}>
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 56, bottom: 4, left: 0 }} barCategoryGap={10}>
          <XAxis type="number" hide domain={[0, "dataMax"]} />
          <YAxis type="category" dataKey="label" width={labelWidth} tick={{ ...AXIS_TICK, fill: CHART.ink }} tickLine={false} axisLine={false} />
          <Tooltip content={<ChartTooltip format={format} unitLabel={unitLabel} />} cursor={{ fill: "transparent" }} />
          <Bar dataKey="value" fill={CHART.primary} radius={[0, 8, 8, 0]} maxBarSize={26} isAnimationActive={false}>
            <LabelList dataKey="value" position="right" formatter={format} style={valueLabel} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    );
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 24, right: 8, bottom: 0, left: 8 }}>
        <XAxis dataKey="label" tick={<WrappedTick />} tickLine={false} axisLine={{ stroke: CHART.grid }} interval={0} height={44} />
        <YAxis hide domain={[0, (max) => (max > 0 ? max : 1)]} />
        <Tooltip content={<ChartTooltip format={format} unitLabel={unitLabel} />} cursor={{ fill: "transparent" }} />
        <Bar dataKey="value" fill={CHART.primary} radius={[8, 8, 0, 0]} maxBarSize={64} isAnimationActive={false}>
          <LabelList dataKey="value" position="top" formatter={format} style={valueLabel} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
