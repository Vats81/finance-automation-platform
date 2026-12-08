"use client";

import { ChangeEvent, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button } from "@/components/ui/Button";
import { MAX_FILE_BYTES, SAMPLE_CSV, buildReport } from "@/lib/demos/report";

const money = (value: number) => `₹${value.toLocaleString("en-IN")}`;

export function ReportDemo() {
  const [csv, setCsv] = useState(SAMPLE_CSV);
  const [fileError, setFileError] = useState<string | null>(null);
  const report = buildReport(csv);

  async function onFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so the same file can be chosen again
    if (!file) return;
    setFileError(null);
    if (!file.name.toLowerCase().endsWith(".csv")) return setFileError("Choose a .csv file.");
    if (file.size > MAX_FILE_BYTES) return setFileError("The demo reads files up to 1 MB.");
    setCsv(await file.text());
  }

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <label className="text-sm font-medium">
          Your own CSV (columns date, category, amount):{" "}
          <input type="file" accept=".csv,text/csv" onChange={onFile} className="text-sm" />
        </label>
        <Button type="button" variant="secondary" onClick={() => setCsv(SAMPLE_CSV)}>
          Use the sample
        </Button>
      </div>
      {fileError && (
        <p role="alert" className="mb-4 text-sm text-red-600">
          {fileError}
        </p>
      )}
      {"error" in report ? (
        <p role="alert" className="text-sm text-red-600">
          {report.error}
        </p>
      ) : (
        <div aria-live="polite" className="space-y-6">
          <p className="text-sm text-slate-600">
            {report.rows} rows, total <strong className="text-slate-900">{money(report.total)}</strong>
          </p>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="mb-3 text-sm font-semibold">By month</h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={report.byMonth}>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="label" fontSize={12} />
                    <YAxis fontSize={12} width={70} />
                    <Tooltip formatter={(value) => money(Number(value))} />
                    <Bar dataKey="amount" fill="#264dc0" isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="mb-3 text-sm font-semibold">By category</h2>
              <table className="w-full text-sm">
                <tbody>
                  {report.byCategory.map((row) => (
                    <tr key={row.label} className="border-b border-slate-100 last:border-b-0">
                      <th scope="row" className="py-2 text-left font-normal">
                        {row.label}
                      </th>
                      <td className="py-2 text-right font-medium">{money(row.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          {(report.skipped.length > 0 || report.possibleDuplicates.length > 0) && (
            <div className="rounded-md border border-red-300 bg-red-50 p-4 text-sm text-red-800">
              <p className="font-semibold">Check these rows</p>
              <ul className="mt-2 list-inside list-disc">
                {report.skipped.slice(0, 10).map((row) => (
                  <li key={row.line}>
                    Line {row.line} left out: {row.reason}
                  </li>
                ))}
                {report.possibleDuplicates.slice(0, 10).map((line) => (
                  <li key={`d${line}`}>Line {line} repeats an earlier row (counted; confirm it is not a double entry)</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
