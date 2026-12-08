import type { Metadata } from "next";
import { DemoShell } from "../DemoShell";
import { ReportDemo } from "./ReportDemo";

export const metadata: Metadata = {
  title: "Spreadsheet report demo",
  description: "A CSV of expenses turned into a report, with problem rows listed.",
  alternates: { canonical: "/demos/spreadsheet-report" },
};

export default function ReportDemoPage() {
  return (
    <DemoShell
      title="Spreadsheet report"
      intro="A raw export becomes totals by month and category, and the rows that need attention are listed instead of silently included."
      real="A real project collects your exports on a schedule and delivers the report in your layout."
      service="excel-reporting-automation"
    >
      <ReportDemo />
    </DemoShell>
  );
}
