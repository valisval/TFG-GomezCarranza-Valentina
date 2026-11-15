import { formatDateTime } from "../../constants/absences.js";

const EVENTS = {
  registered: { title: "Solicitud registrada", dot: "bg-prussian" },
  approved: { title: "Aprobada", dot: "bg-approved-dot" },
  rejected: { title: "Rechazada", dot: "bg-rejected-dot" },
};

/** Historial con los datos que el sistema registra: el alta y la resolucion (autor, fecha y comentario). */
export default function Timeline({ events }) {
  return (
    <ol>
      {events.map((event, index) => {
        const style = EVENTS[event.kind] ?? EVENTS.registered;
        const last = index === events.length - 1;
        return (
          <li key={`${event.kind}-${event.at}`} className="flex gap-3.5">
            <div className="flex flex-col items-center">
              <span className={`mt-1 h-[11px] w-[11px] rounded-full ring-2 ring-white ${style.dot}`} aria-hidden="true" />
              {!last && <span className="w-0.5 flex-1 bg-line" aria-hidden="true" />}
            </div>
            <div className={last ? "" : "pb-[18px]"}>
              <p className="text-body font-bold text-ink">{style.title}</p>
              <p className="text-small text-ink-muted">
                {formatDateTime(event.at)} · {event.by_name}
              </p>
              {event.comment && (
                <p className="mt-1.5 rounded-lg bg-ivory px-3 py-2 text-small text-ink">“{event.comment}”</p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}
