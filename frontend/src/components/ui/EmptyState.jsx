/** Estado vacio: circulo Cyan con icono, titulo (Bricolage), texto y una accion opcional. */
export default function EmptyState({ icon: Icon, title, children, action }) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      {Icon && (
        <span className="mb-4 flex h-[72px] w-[72px] items-center justify-center rounded-full bg-cyan text-prussian">
          <Icon size={32} strokeWidth={1.8} aria-hidden="true" />
        </span>
      )}
      <h2 className="font-display text-h3 text-ink">{title}</h2>
      {children && <p className="mt-1.5 max-w-md text-body text-ink-muted">{children}</p>}
      {action && <div className="mt-[18px]">{action}</div>}
    </div>
  );
}
