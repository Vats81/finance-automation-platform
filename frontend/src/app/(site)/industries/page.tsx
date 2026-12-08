import type { Metadata } from "next";
import { ConsultationBand, PageHeader, Section, TILE_GRID, Tile } from "@/components/site/Blocks";
import { INDUSTRIES } from "@/lib/site/industries";

export const metadata: Metadata = {
  title: "Automation by industry",
  description: "Repetitive work we can automate, industry by industry.",
  alternates: { canonical: "/industries" },
};

export default function IndustriesPage() {
  return (
    <>
      <PageHeader title="Solutions by industry" intro="The repetitive work differs. Find yours." />
      <Section>
        <div className={TILE_GRID}>
          {INDUSTRIES.map((industry) => (
            <Tile
              key={industry.slug}
              href={`/industries/${industry.slug}`}
              title={industry.name}
              body={industry.summary}
            />
          ))}
        </div>
      </Section>
      <ConsultationBand />
    </>
  );
}
