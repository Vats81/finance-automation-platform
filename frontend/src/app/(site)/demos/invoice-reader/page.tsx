import type { Metadata } from "next";
import { DemoShell } from "../DemoShell";
import { InvoiceDemo } from "./InvoiceDemo";

export const metadata: Metadata = {
  title: "Invoice reading demo",
  description: "See GST invoice fields picked out and checked.",
  alternates: { canonical: "/demos/invoice-reader" },
};

export default function InvoiceDemoPage() {
  return (
    <DemoShell
      title="Invoice reading"
      intro="The fields are picked out and checked: GSTIN check character, equal CGST and SGST, and whether the total adds up."
      real="A real project reads scans and photos with OCR and AI, tested on your own documents."
      service="ai-document-processing"
    >
      <InvoiceDemo />
    </DemoShell>
  );
}
