import EmptyState from "./EmptyState";

export default function DataTable({
  columns,
  rows,
  emptyTitle = "No records available yet.",
  emptyDescription = "Data will appear once records are created.",
  rowKey = (row, idx) => row.id ?? idx,
}) {
  if (!rows || rows.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  }

  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
        <thead className="bg-slate-50">
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className="px-3.5 py-2.5 text-xs font-semibold uppercase tracking-wider text-slate-500 whitespace-nowrap"
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 bg-white">
          {rows.map((row, idx) => (
            <tr key={rowKey(row, idx)} className="hover:bg-slate-50/80">
              {columns.map((col) => (
                <td key={col.key} className="px-3.5 py-2.5 text-xs text-slate-700 whitespace-nowrap">
                  {col.render ? col.render(row) : row[col.key] ?? "—"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
