import Card from "./Card.jsx";

/** Tabla del sistema de diseño: tarjeta con encabezado Cyan, filas con borde Line y hover Ivory. */
export function TableCard({ className = "", children }) {
  return (
    <Card className={`overflow-hidden ${className}`}>
      <div className="overflow-x-auto">{children}</div>
    </Card>
  );
}

export function Table({ children, className = "" }) {
  return <table className={`w-full border-collapse ${className}`}>{children}</table>;
}

export function Th({ align = "left", className = "", children }) {
  const alignment = { left: "text-left", right: "text-right", center: "text-center" }[align];
  return <th scope="col" className={`bg-cyan px-4 py-3 text-label uppercase text-ink ${alignment} ${className}`}>{children}</th>;
}

export function Tr({ className = "", children }) {
  return <tr className={`border-t border-line transition-colors hover:bg-ivory ${className}`}>{children}</tr>;
}

/** mono: legajos, codigos e identificadores (JetBrains Mono). */
export function Td({ mono = false, align = "left", className = "", children, ...props }) {
  const alignment = { left: "text-left", right: "text-right", center: "text-center" }[align];
  return (
    <td className={`px-4 py-3 text-body text-ink ${alignment} ${mono ? "font-mono text-small tabular-nums" : ""} ${className}`} {...props}>
      {children}
    </td>
  );
}
