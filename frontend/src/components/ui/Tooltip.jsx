import { useState } from "react";
import { createPortal } from "react-dom";

/**
 * Tooltip a la derecha del elemento (barra lateral colapsada). Se dibuja en un portal con posicion fija para
 * que no lo recorte el desplazamiento de la barra. Aparece con mouse y con foco de teclado.
 */
export default function Tooltip({ label, enabled = true, className = "", children }) {
  const [position, setPosition] = useState(null);

  const show = (event) => {
    if (!enabled) return;
    const rect = event.currentTarget.getBoundingClientRect();
    setPosition({ top: rect.top + rect.height / 2, left: rect.right + 14 });
  };
  const hide = () => setPosition(null);

  return (
    <div className={className} onMouseEnter={show} onMouseLeave={hide} onFocus={show} onBlur={hide}>
      {children}
      {enabled &&
        position &&
        createPortal(
          <span
            role="tooltip"
            style={{ position: "fixed", top: position.top, left: position.left, transform: "translateY(-50%)" }}
            className="pointer-events-none z-[60] whitespace-nowrap rounded-lg bg-prussian px-3 py-1.5 text-small font-bold text-white shadow-tooltip"
          >
            {label}
          </span>,
          document.body
        )}
    </div>
  );
}
