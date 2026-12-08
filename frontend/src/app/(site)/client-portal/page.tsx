import type { Metadata } from "next";
import { PageHeader, PrimaryLink, SecondaryLink } from "@/components/site/Blocks";

export const metadata: Metadata = { title: "Client portal", robots: { index: false } };

export default function ClientPortalPage() {
  return (
    <PageHeader
      title="Client portal"
      intro="A portal for project clients (milestones, documents, approvals and invoices) is being built and is not available yet. Until then we share these with you directly. Users of the Finverlo finance app sign in as usual."
    >
      <PrimaryLink href="/app/login">Log in to the finance app</PrimaryLink>
      <SecondaryLink href="/contact">Contact us about a project</SecondaryLink>
    </PageHeader>
  );
}
