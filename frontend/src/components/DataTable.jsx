import React from 'react';

export default function DataTable({ rows = [], columns = null, emptyMessage = 'No records available.' }) {
  if (!rows || rows.length === 0) {
    return <div className="glass-section">{emptyMessage}</div>;
  }

  const cols = columns || Object.keys(rows[0]);

  return (
    <div className="data-table-wrap">
      <table className="data-table">
        <thead>
          <tr>
            {cols.map((col) => (
              <th key={col}>{col}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, rIdx) => (
            <tr key={rIdx}>
              {cols.map((col) => (
                <td key={col}>
                  {row[col] === null || row[col] === undefined ? '—' : String(row[col])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
