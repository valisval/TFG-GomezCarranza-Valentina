import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import ChartTooltip from "./ChartTooltip.jsx";
import { AXIS_TICK, CHART } from "./colors.js";

/**
 * Linea de tendencia: relleno suave, puntos blancos, eje X minimo y una sola linea horizontal tenue.
 * data: [{ label, value, tooltipTitle? }]
 */
export default function TrendChart({ data, format = (value) => value, unitLabel, height = 240 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 12, right: 12, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke={CHART.grid} strokeOpacity={0.6} />
        <XAxis dataKey="label" tick={AXIS_TICK} tickLine={false} axisLine={{ stroke: CHART.grid }} interval={0} />
        <YAxis tick={AXIS_TICK} tickLine={false} axisLine={false} tickCount={3} tickFormatter={format} width={48} />
        <Tooltip content={<ChartTooltip format={format} unitLabel={unitLabel} />} cursor={{ stroke: CHART.grid }} />
        <Area
          type="linear"
          dataKey="value"
          stroke={CHART.line}
          strokeWidth={2.5}
          fill={CHART.fill}
          fillOpacity={0.35}
          dot={{ r: 4, fill: "#fff", stroke: CHART.line, strokeWidth: 2.5 }}
          activeDot={{ r: 5, fill: "#fff", stroke: CHART.line, strokeWidth: 2.5 }}
          isAnimationActive={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
