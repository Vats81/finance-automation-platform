import type { Metadata } from "next";
import { PageHeader, Section } from "@/components/site/Blocks";
import { Calculator } from "./Calculator";

export const metadata: Metadata = {
  title: "Automation ROI calculator",
  description: "Estimate hours and cost saved by automating repetitive work, with the assumptions shown.",
  alternates: { canonical: "/roi-calculator" },
};

export default function RoiPage() {
  return (
    <>
      <PageHeader title="What could automation save you?" intro="Put in your own numbers. The result is an estimate, and the assumptions are listed beside it." />
      <Section>
        <Calculator />
      </Section>
    </>
  );
}
