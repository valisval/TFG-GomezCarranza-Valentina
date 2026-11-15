import { Link } from "react-router-dom";

/**
 * Encabezado de pantalla: ruta opcional, titulo en Bricolage (H1), subtitulo y acciones a la derecha.
 * breadcrumb: [{ label, to }]; el ultimo elemento va sin `to` (pagina actual).
 */
export default function PageHeader({ title, subtitle, actions, breadcrumb }) {
  return (
    <div className="mb-6">
      {breadcrumb && (
        <nav aria-label="Ruta" className="mb-2 text-small">
          <ol className="flex flex-wrap items-center gap-2">
            {breadcrumb.map((item, index) => (
              <li key={item.label} className="flex items-center gap-2">
                {index > 0 && (
                  <span aria-hidden="true" className="text-field">
                    /
                  </span>
                )}
                {item.to ? (
                  <Link to={item.to} className="text-ink-muted underline-offset-2 hover:text-prussian hover:underline">
                    {item.label}
                  </Link>
                ) : (
                  <span aria-current="page" className="font-bold text-ink">
                    {item.label}
                  </span>
                )}
              </li>
            ))}
          </ol>
        </nav>
      )}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="min-w-0">
          <h1 className="font-display text-h1 text-ink">{title}</h1>
          {subtitle && <p className="mt-1 text-body-l text-ink-muted">{subtitle}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2.5">{actions}</div>}
      </div>
    </div>
  );
}
