import type { Metadata } from "next";
import { ConsultationBand, PageHeader, Section } from "@/components/site/Blocks";
import { SampleDashboard } from "@/components/site/SampleDashboard";

export const metadata: Metadata = {
  title: "Sample dashboard",
  description: "A sample sales and collections dashboard on made-up figures.",
  alternates: { canonical: "/demos/power-bi" },
};

export default function PowerBiDemoPage() {
  return (
    <>
      <PageHeader
        eyebrow="Demo"
        title="Sample dashboard"
        intro="The kind of page we build: a few figures that matter, then the detail behind them. Pick a branch."
      />
      <Section>
        <SampleDashboard />
      </Section>
      <ConsultationBand service="power-bi-dashboards" />
    </>
  );
}
