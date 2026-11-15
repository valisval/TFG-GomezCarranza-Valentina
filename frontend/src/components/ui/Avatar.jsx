import { initials } from "../../utils/format.js";

/** Avatar con iniciales (Linen con texto Prussian). */
export default function Avatar({ name, size = 38, className = "" }) {
  return (
    <span
      className={`flex shrink-0 items-center justify-center rounded-full bg-linen font-display font-bold text-prussian ${className}`}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.37) }}
      aria-hidden="true"
    >
      {initials(name)}
    </span>
  );
}
