"use client";

import { useState } from "react";
import { PrimaryLink } from "@/components/site/Blocks";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { RoiInput, WORKING_HOURS_PER_MONTH, estimateRoi } from "@/lib/demos/roi";

const FIELDS: { key: keyof RoiInput; label: string; max: number }[] = [
  { key: "employees", label: "Employees doing the repetitive work", max: 100000 },
  { key: "hoursPerWeekEach", label: "Hours per week each spends on it", max: 60 },
  { key: "monthlyCostPerEmployee", label: "Average monthly cost per employee (₹)", max: 10000000 },
  { key: "monthlyTransactions", label: "Transactions handled per month", max: 100000000 },
  { key: "automatablePercent", label: "Share of that work that could be automated (%)", max: 100 },
  { key: "implementationCost", label: "One-time implementation cost (₹)", max: 100000000 },
  { key: "monthlyRunningCost", label: "Monthly running and maintenance cost (₹)", max: 10000000 },
];

const START: Record<keyof RoiInput, string> = {
  employees: "2",
  hoursPerWeekEach: "10",
  monthlyCostPerEmployee: "25000",
  monthlyTransactions: "500",
  automatablePercent: "50",
  implementationCost: "24999",
  monthlyRunningCost: "0",
};

const rupees = (n: number) => `₹${Math.round(n).toLocaleString("en-IN")}`;

export function Calculator() {
  const [values, setValues] = useState(START);
  const input = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, Number(v)])) as unknown as RoiInput;
  const r = estimateRoi(input);

  const results: [string, string][] = [
    ["Hours saved per month", Math.round(r.hoursSavedPerMonth).toLocaleString("en-IN")],
    ["Cost savings per month", rupees(r.monthlySavings)],
    ["Savings per year", rupees(r.annualSavings)],
    ["Return on investment, first year", r.firstYearRoiPercent === null ? "—" : `${Math.round(r.firstYearRoiPercent)}%`],
    [
      "Payback period",
      r.paybackMonths === null ? "Does not pay back" : r.paybackMonths < 1 ? "Under a month" : `${r.paybackMonths.toFixed(1)} months`,
    ],
    ["Saving per transaction", r.savingPerTransaction === null ? "—" : `₹${r.savingPerTransaction.toFixed(2)}`],
  ];

  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
      <form onSubmit={(e) => e.preventDefault()} className="space-y-4">
        {FIELDS.map((field) => (
          <FormField key={field.key} label={field.label}>
            <Input
              type="number"
              inputMode="decimal"
              min={0}
              max={field.max}
              value={values[field.key]}
              onChange={(e) => setValues({ ...values, [field.key]: e.target.value })}
            />
          </FormField>
        ))}
      </form>
      <div>
        <div aria-live="polite" className="rounded-lg border border-slate-200 bg-white p-6">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-brand-700">Estimate</h2>
          <dl className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
            {results.map(([label, value]) => (
              <div key={label}>
                <dt className="text-sm text-slate-500">{label}</dt>
                <dd className="text-xl font-bold">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="mt-4 text-sm text-slate-600">
          <h3 className="font-semibold text-slate-900">Assumptions</h3>
          <ul className="mt-2 list-inside list-disc space-y-1">
            <li>A month is 52/12 weeks and {WORKING_HOURS_PER_MONTH} working hours (22 days of 8 hours).</li>
            <li>Hours saved are priced at the average employee cost per working hour.</li>
            <li>Freed time is a saving only if it is used for other work or avoids hiring. It is not cash by itself.</li>
            <li>Taxes, training time and the weeks before the automation is running are not included.</li>
            <li>All figures are estimates from what you typed, not a promise of results.</li>
          </ul>
        </div>
        <div className="mt-6">
          <PrimaryLink href="/book-consultation">Check these numbers with us</PrimaryLink>
        </div>
      </div>
    </div>
  );
}
