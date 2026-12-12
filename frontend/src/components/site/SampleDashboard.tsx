"use client";

import { useState } from "react";

// Made-up figures, in rupees lakh. Nothing here comes from a real business.
const MONTHS = ["Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const AGES = ["0-30 days", "31-60 days", "61-90 days", "Over 90 days"];
const BRANCHES = [
  {
    name: "Indore",
    sales: [18.2, 19.6, 21.1, 26.4, 24.0, 22.7],
    margin: [3.6, 4.0, 4.1, 5.6, 4.9, 4.5],
    owed: [6.8, 3.1, 1.4, 0.9],
    products: [45.5, 38.2, 27.9, 20.4],
  },
  {
    name: "Jaipur",
    sales: [12.4, 13.0, 12.1, 16.8, 15.9, 15.2],
    margin: [2.6, 2.8, 2.4, 3.8, 3.4, 3.2],
    owed: [4.2, 2.6, 1.9, 1.6],
    products: [20.1, 33.8, 17.6, 13.9],
  },
  {
    name: "Pune",
    sales: [15.0, 14.2, 16.7, 19.9, 21.3, 23.1],
    margin: [3.1, 2.8, 3.5, 4.3, 4.7, 5.2],
    owed: [7.4, 2.2, 0.8, 0.3],
    products: [33.4, 26.1, 31.2, 19.5],
  },
];
const PRODUCTS = ["Pipes and fittings", "Sanitaryware", "Tiles", "Adhesives and others"];

const lakh = (value: number) => `₹${value.toLocaleString("en-IN", { maximumFractionDigits: 1 })} L`;
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
const addUp = (rows: number[][]) => (rows[0] ?? []).map((_, i) => sum(rows.map((row) => row[i] ?? 0)));

function Stat({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4">
      <dt className="text-xs text-slate-500">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold text-slate-900">{value}</dd>
      <dd className="text-xs text-slate-500">{note}</dd>
    </div>
  );
}

export function SampleDashboard() {
  const [branch, setBranch] = useState("All branches");
  const shown = BRANCHES.filter((b) => branch === "All branches" || b.name === branch);
  const sales = addUp(shown.map((b) => b.sales));
  const margin = addUp(shown.map((b) => b.margin));
  const owed = addUp(shown.map((b) => b.owed));
  const products = addUp(shown.map((b) => b.products));
  const totalOwed = sum(owed);
  const late = (owed[2] ?? 0) + (owed[3] ?? 0);

  return (
    <figure className="rounded-xl border border-slate-300 bg-slate-50 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-base font-semibold text-slate-900">Sales and collections, July to December</h3>
        <div role="group" aria-label="Branch" className="flex flex-wrap gap-1">
          {["All branches", ...BRANCHES.map((b) => b.name)].map((name) => (
            <button
              key={name}
              type="button"
              aria-pressed={branch === name}
              onClick={() => setBranch(name)}
              className={`rounded-md border px-3 py-1.5 text-xs font-medium ${
                branch === name
                  ? "border-brand-600 bg-brand-600 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              {name}
            </button>
          ))}
        </div>
      </div>

      <dl className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Sales" value={lakh(sum(sales))} note="6 months" />
        <Stat label="Gross margin" value={`${((sum(margin) / sum(sales)) * 100).toFixed(1)}%`} note="of sales" />
        <Stat label="Money owed to you" value={lakh(totalOwed)} note="today" />
        <Stat label="Late by over 60 days" value={lakh(late)} note={`${Math.round((late / totalOwed) * 100)}% of money owed`} />
      </dl>

      <div className="mt-3 grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <h4 className="text-sm font-semibold text-slate-900">Sales by month</h4>
          <ul className="mt-4 flex h-44 items-end gap-2 border-b border-slate-200">
            {sales.map((value, i) => (
              <li
                key={MONTHS[i]}
                tabIndex={0}
                aria-label={`${MONTHS[i]}: ${lakh(value)}`}
                className="group relative flex h-full flex-1 items-end justify-center outline-offset-2"
              >
                <span
                  className="w-full max-w-6 rounded-t bg-brand-600 group-hover:bg-brand-700"
                  style={{ height: `${(value / Math.max(...sales)) * 85}%` }}
                />
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute top-0 whitespace-nowrap rounded bg-slate-900 px-2 py-1 text-xs text-white opacity-0 group-hover:opacity-100 group-focus:opacity-100"
                >
                  {lakh(value)}
                </span>
              </li>
            ))}
          </ul>
          <div aria-hidden="true" className="mt-1 flex gap-2 text-center text-xs text-slate-500">
            {MONTHS.map((month) => (
              <span key={month} className="flex-1">
                {month}
              </span>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <h4 className="text-sm font-semibold text-slate-900">Money owed, by how late it is</h4>
          <ul className="mt-4 space-y-4">
            {owed.map((value, i) => (
              <li key={AGES[i]} className="flex items-center gap-2 text-xs">
                <span className="w-24 shrink-0 text-slate-600">{AGES[i]}</span>
                <span className="flex-1">
                  <span
                    className="block h-3 rounded-r bg-brand-600"
                    style={{ width: `${(value / Math.max(...owed)) * 100}%` }}
                  />
                </span>
                <span className="w-14 shrink-0 text-right font-medium text-slate-900">{lakh(value)}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200 bg-white p-4">
        <table className="w-full text-sm">
          <caption className="mb-2 text-left text-sm font-semibold text-slate-900">Sales by product group</caption>
          <thead>
            <tr className="border-b border-slate-200 text-xs text-slate-500">
              <th scope="col" className="py-1 text-left font-medium">
                Group
              </th>
              <th scope="col" className="py-1 text-right font-medium">
                Sales
              </th>
              <th scope="col" className="py-1 text-right font-medium">
                Share
              </th>
            </tr>
          </thead>
          <tbody>
            {PRODUCTS.map((product, i) => (
              <tr key={product} className="border-b border-slate-100 last:border-0">
                <th scope="row" className="py-1.5 text-left font-normal text-slate-700">
                  {product}
                </th>
                <td className="py-1.5 text-right tabular-nums">{lakh(products[i] ?? 0)}</td>
                <td className="py-1.5 text-right tabular-nums">
                  {Math.round(((products[i] ?? 0) / sum(products)) * 100)}%
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <figcaption className="mt-3 text-xs text-slate-500">
        A sample with made-up figures, drawn on this page. Your dashboards are built in Power BI on your own data.
      </figcaption>
    </figure>
  );
}
