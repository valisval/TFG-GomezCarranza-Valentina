/** Panel de vidrio (Ivory 62% con desenfoque). Solo se usa sobre imagen: nunca en tablas ni formularios. */
export default function GlassPanel({ className = "", children }) {
  return <div className={`glass ${className}`}>{children}</div>;
}
