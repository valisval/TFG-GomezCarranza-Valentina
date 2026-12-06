// Colores de los graficos. Son los tokens del sistema (src/index.css) en hex: los atributos SVG que usa recharts no
// resuelven var(--af-*).
export const CHART = {
  primary: "#0E1C36", // --af-prussian: barras
  line: "#2B4A7E", // --af-link: linea de tendencia (7,9:1 sobre blanco)
  fill: "#AFCBFF", // --af-ice: relleno suave bajo la linea
  grid: "#DCE3EE", // --af-line: unica linea horizontal tenue
  axis: "#4A5872", // --af-ink-muted: ejes
  ink: "#0E1C36", // --af-ink: valores escritos
};

export const AXIS_TICK = { fill: CHART.axis, fontSize: 12 };
