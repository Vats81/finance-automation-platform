import type { Metadata } from "next";
import { ConsultationBand, PageHeader, Section, TILE_GRID, Tile } from "@/components/site/Blocks";

export const metadata: Metadata = {
  title: "Automation demos",
  description: "Try a sample dashboard, invoice reading, a GSTIN checker, a spreadsheet report and email sorting, without an account.",
  alternates: { canonical: "/demos" },
};

const DEMOS = [
  {
    href: "/demos/gstin-checker",
    title: "GSTIN checker",
    body: "Paste a list of GSTINs and see which have a typing mistake.",
  },
  {
    href: "/demos/power-bi",
    title: "Sample dashboard",
    body: "Sales, money owed and product figures that change as you pick a branch.",
  },
  {
    href: "/demos/invoice-reader",
    title: "Invoice reading",
    body: "Paste the text of a GST invoice and see the fields picked out and checked.",
  },
  {
    href: "/demos/spreadsheet-report",
    title: "Spreadsheet report",
    body: "Turn a CSV of expenses into totals by month and category, with problem rows listed.",
  },
  {
    href: "/demos/email-triage",
    title: "Email sorting",
    body: "See an email classified and routed, with the words that decided it.",
  },
];

export default function DemosPage() {
  return (
    <>
      <PageHeader title="Try it" intro="Small demonstrations on made-up data. No account needed." />
      <Section>
        <div className={TILE_GRID}>
          {DEMOS.map((demo) => (
            <Tile key={demo.href} {...demo} />
          ))}
        </div>
      </Section>
      <ConsultationBand />
    </>
  );
}
