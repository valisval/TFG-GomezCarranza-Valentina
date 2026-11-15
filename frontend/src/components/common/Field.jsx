import { LABEL } from "./ui.js";

/** Campo de formulario: etiqueta (con * si es obligatorio), ayuda opcional y el error debajo del campo. */
export default function Field({ label, htmlFor, required = false, error, hint, className = "", children }) {
  return (
    <div className={className}>
      <label htmlFor={htmlFor} className={LABEL}>
        {label}
        {required && (
          <span className="text-error-fg" aria-hidden="true">
            {" "}
            *
          </span>
        )}
      </label>
      {children}
      {hint && !error && <p className="mt-1.5 text-small text-ink-muted">{hint}</p>}
      {error && (
        <p className="mt-1.5 text-small font-bold text-error-fg" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
