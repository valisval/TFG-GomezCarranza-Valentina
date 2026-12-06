import { useId, useState } from "react";

import Card from "../ui/Card.jsx";
import { Table, Td, Th, Tr } from "../ui/Table.jsx";

/**
 * Tarjeta de grafico accesible: titulo, unidad y periodo siempre visibles (el dato no depende del color) y un
 * boton para ver el mismo dato como tabla.
 *   table: { columns: [{ key, label, align? }], rows: [{ ...key: valor }] }
 *   summary: texto para lectores de pantalla (el grafico se anuncia como una imagen con este resumen)
 */
export default function ChartCard({ title, unit, period, note, summary, table, empty = false, emptyText = "Sin datos para este período", className = "", children }) {
  const [asTable, setAsTable] = useState(false);
  const titleId = useId();
  const showTable = asTable && !empty;

  return (
    <Card as="section" aria-labelledby={titleId} className={`p-[22px] ${className}`}>
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id={titleId} className="font-display text-h3 text-ink">
            {title}
          </h2>
          <p className="mt-0.5 text-small text-ink-muted">{[unit, period].filter(Boolean).join(" · ")}</p>
        </div>
        {table && !empty && (
          <button
            type="button"
            onClick={() => setAsTable((value) => !value)}
            aria-pressed={asTable}
            className="shrink-0 rounded-control border border-field px-3 py-1.5 text-small font-bold text-link hover:bg-cyan hover:text-prussian"
          >
            {asTable ? "Ver gráfico" : "Ver como tabla"}
          </button>
        )}
      </div>

      {empty ? (
        <p className="py-10 text-center text-body text-ink-muted">{emptyText}</p>
      ) : showTable ? (
        <div className="overflow-x-auto rounded-control border border-line">
          <Table>
            <caption className="sr-only">
              {title}. {[unit, period].filter(Boolean).join(". ")}
            </caption>
            <thead>
              <tr>
                {table.columns.map((column) => (
                  <Th key={column.key} align={column.align}>
                    {column.label}
                  </Th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, index) => (
                <Tr key={index}>
                  {table.columns.map((column) => (
                    <Td key={column.key} align={column.align} className="tabular-nums">
                      {row[column.key]}
                    </Td>
                  ))}
                </Tr>
              ))}
            </tbody>
          </Table>
        </div>
      ) : (
        <div role="img" aria-label={summary ?? title}>
          {children}
        </div>
      )}

      {note && <p className="mt-3 text-small text-ink-muted">{note}</p>}
    </Card>
  );
}
