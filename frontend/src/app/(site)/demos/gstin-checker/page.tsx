import type { Metadata } from "next";
import { DemoShell } from "../DemoShell";
import { GstinDemo } from "./GstinDemo";

export const metadata: Metadata = {
  title: "GSTIN checker",
  description: "Check a list of GSTINs for typing mistakes, in your browser.",
  alternates: { canonical: "/demos/gstin-checker" },
};

export default function GstinCheckerPage() {
  return (
    <DemoShell
      title="GSTIN checker"
      intro="Paste supplier or customer GSTINs and see which have a typing mistake, and what each one tells you."
      real="A real project can run this check on every supplier in your accounts as bills arrive."
      service="workflow-automation"
    >
      <GstinDemo />
    </DemoShell>
  );
}
