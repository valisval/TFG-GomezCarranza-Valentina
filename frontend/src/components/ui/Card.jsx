import { CARD } from "../common/ui.js";

/** Tarjeta: blanca con borde y sombra suave. variant="warm" es la variante Linen para avisos. */
export default function Card({ variant = "default", className = "", as: Tag = "div", children, ...props }) {
  const look = variant === "warm" ? "rounded-card border border-linen-line bg-linen shadow-card" : CARD;
  return (
    <Tag className={`${look} ${className}`} {...props}>
      {children}
    </Tag>
  );
}
