import type { Metadata } from "next";
import { ConsultationBand, PageHeader, Section, TILE_GRID, Tile } from "@/components/site/Blocks";
import { formatInr, getPublishedServices } from "@/lib/site/offerings";

export const revalidate = 300;
export const metadata: Metadata = {
  title: "Automation services",
  description: "Workflow, reporting, document processing, dashboards, chatbots, CRM and AI assistants.",
  alternates: { canonical: "/services" },
};

export default async function ServicesPage() {
  const services = await getPublishedServices();
  return (
    <>
      <PageHeader
        title="Services"
        intro="Pick the problem closest to yours. Every project starts with a free conversation and a written scope."
      />
      <Section>
        <div className={TILE_GRID}>
          {services.map((service) => (
            <Tile
              key={service.slug}
              href={`/services/${service.slug}`}
              title={service.name}
              body={service.summary}
              meta={`From ${formatInr(service.startingPriceInr)} · ${service.timeline}`}
            />
          ))}
        </div>
      </Section>
      <ConsultationBand />
    </>
  );
}
