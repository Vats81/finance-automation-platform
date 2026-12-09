import type { Metadata } from "next";
import { PageHeader, Section } from "@/components/site/Blocks";
import { ClientPortal } from "./ClientPortal";

export const metadata: Metadata = { title: "Client portal", robots: { index: false } };

export default function ClientPortalPage() {
  return (
    <>
      <PageHeader
        title="Client portal"
        intro="For people we are doing paid project work for: see progress, answer quotations and find your invoices."
      />
      <Section>
        <ClientPortal />
      </Section>
    </>
  );
}
