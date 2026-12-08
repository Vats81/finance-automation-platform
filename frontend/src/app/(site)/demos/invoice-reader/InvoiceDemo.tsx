"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { csvRow } from "@/lib/csv";
import { SAMPLE_INVOICES, readInvoice } from "@/lib/demos/invoice";

const money = (value: number | null) =>
  value === null ? null : `₹${value.toLocaleString("en-IN", { minimumFractionDigits: 2 })}`;

export function InvoiceDemo() {
  const [text, setText] = useState(SAMPLE_INVOICES[0]!.text);
  const reading = readInvoice(text);
  const fields: [string, string | null][] = [
    ["Supplier", reading.supplier],
    ["GSTIN", reading.gstin],
    ["Invoice number", reading.invoiceNumber],
    ["Invoice date", reading.invoiceDate],
    ["Taxable value", money(reading.taxableValue)],
    ["CGST", money(reading.cgst)],
    ["SGST", money(reading.sgst)],
    ["IGST", money(reading.igst)],
    ["Total", money(reading.total)],
  ];

  function download() {
    const csv = `${csvRow(fields.map(([label]) => label))}\n${csvRow(fields.map(([, value]) => value ?? ""))}\n`;
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "invoice-demo.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <div>
        <div className="mb-3 flex flex-wrap gap-2">
          {SAMPLE_INVOICES.map((sample) => (
            <Button key={sample.label} type="button" variant="secondary" onClick={() => setText(sample.text)}>
              {sample.label}
            </Button>
          ))}
        </div>
        <label htmlFor="invoice-text" className="mb-1 block text-sm font-medium">
          Invoice text (edit it, or paste your own made-up one)
        </label>
        <textarea
          id="invoice-text"
          rows={14}
          maxLength={20000}
          className="w-full rounded-md border border-slate-300 p-3 font-mono text-sm"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
      </div>
      <div aria-live="polite">
        <dl className="rounded-lg border border-slate-200 bg-white">
          {fields.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4 border-b border-slate-100 px-4 py-2 last:border-b-0">
              <dt className="text-sm text-slate-500">{label}</dt>
              <dd className="break-all text-right text-sm font-medium">{value ?? "not found"}</dd>
            </div>
          ))}
        </dl>
        {reading.problems.length ? (
          <div className="mt-4 rounded-md border border-red-300 bg-red-50 p-4">
            <p className="text-sm font-semibold text-red-800">Needs a person to check</p>
            <ul className="mt-2 list-inside list-disc text-sm text-red-800">
              {reading.problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="mt-4 rounded-md border border-emerald-300 bg-emerald-50 p-4 text-sm text-emerald-900">
            All checks passed.
          </p>
        )}
        <Button type="button" className="mt-4" onClick={download}>
          Download as CSV
        </Button>
      </div>
    </div>
  );
}
