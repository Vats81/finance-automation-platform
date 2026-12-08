import type { Metadata } from "next";
import { BulletList, ConsultationBand, PageHeader, Section } from "@/components/site/Blocks";

export const metadata: Metadata = {
  title: "About",
  description: "How Finverlo works with businesses.",
  alternates: { canonical: "/about" },
};

export default function AboutPage() {
  return (
    <>
      <PageHeader
        title="About Finverlo"
        intro="Finverlo builds a finance app for Indian businesses, and takes on automation projects for businesses that need something made for them."
      />
      <Section title="How we work">
        <BulletList
          items={[
            "We start with the process, not the technology. If a spreadsheet change solves it, we say so.",
            "You get a written scope, price and list of exclusions before any work starts.",
            "We prefer your own accounts and credentials, so you are not locked in to us.",
            "People stay in charge of money, approvals and messages to your customers.",
            "We show demonstrations on made-up data. We do not publish results or testimonials we cannot back up.",
          ]}
        />
      </Section>
      <ConsultationBand />
    </>
  );
}
