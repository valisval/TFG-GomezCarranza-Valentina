// Imagenes opcionales: se cargan desde src/assets/ por nombre (ver src/assets/README.md).
//   login-hero.(jpg|jpeg|png|webp|avif)      panel de marca del login
//   home-greeting.(jpg|jpeg|png|webp|avif)   tarjeta de saludo del Inicio
const files = import.meta.glob("../../assets/*.{jpg,jpeg,png,webp,avif}", {
  eager: true,
  query: "?url",
  import: "default",
});

const imageFor = (name) => {
  const match = Object.entries(files).find(([path]) => path.split("/").pop().split(".")[0] === name);
  return match ? match[1] : null;
};

// Fondo armado con la paleta cuando no hay imagen
const PALETTE_BACKGROUND =
  "radial-gradient(55% 70% at 14% 28%, rgb(var(--af-ice) / .55), transparent 70%)," +
  "radial-gradient(50% 70% at 90% 82%, rgb(var(--af-linen) / .45), transparent 70%)," +
  "radial-gradient(40% 60% at 66% 12%, rgb(var(--af-cyan) / .35), transparent 70%)," +
  "rgb(var(--af-prussian))";

/**
 * Zona con imagen de fondo (o fondo de paleta). Sin capa de color encima: las fotos se ven tal cual. El texto va
 * en un GlassPanel: Prussian sobre Ivory al 62% da mas de 6:1 incluso sobre una foto negra, asi que el contraste
 * no depende de la imagen.
 */
export default function HeroImage({ name, className = "", contentClassName = "", children }) {
  const src = imageFor(name);
  return (
    <div className={`relative isolate overflow-hidden ${className}`} style={{ background: PALETTE_BACKGROUND }}>
      {src && (
        <img src={src} alt="" aria-hidden="true" className="absolute inset-0 -z-10 h-full w-full object-cover" />
      )}
      <div className={`relative h-full ${contentClassName}`}>{children}</div>
    </div>
  );
}
