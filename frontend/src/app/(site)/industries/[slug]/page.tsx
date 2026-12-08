import type { Metadata } from "next";
import { notFound } from "next/navigation";
import {
  ConsultationBand,
  FlowDiagram,
  PageHeader,
  PrimaryLink,
  Section,
  TILE_GRID_3,
  Tile,
} from "@/components/site/Blocks";
import { INDUSTRIES, findIndustry } from "@/lib/site/industries";
import { formatInr, getPublishedServices } from "@/lib/site/offerings";

export const revalidate = 300;

export function generateStaticParams() {
  return INDUSTRIES.map((industry) => ({ slug: industry.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const industry = findIndustry((await params).slug);
  if (!industry) return {};
  return {
    title: `Automation for ${industry.name.toLowerCase()}`,
    description: industry.summary,
    alternates: { canonical: `/industries/${industry.slug}` },
  };
}

export default async function IndustryPage({ params }: { params: Promise<{ slug: string }> }) {
  const industry = findIndustry((await params).slug);
  if (!industry) notFound();
  const services = (await getPublishedServices()).filter((s) => industry.services.includes(s.slug));

  return (
    <>
      <PageHeader eyebrow="Industry" title={industry.name} intro={industry.summary}>
        <PrimaryLink href={`/book-consultation?industry=${industry.code}`}>Discuss your process</PrimaryLink>
      </PageHeader>
      <Section title="Repetitive work, and what automating it looks like">
        <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
          {industry.processes.map((process) => (
            <div
              key={process.task}
              className="grid grid-cols-1 gap-2 border-b border-slate-200 p-4 last:border-b-0 md:grid-cols-2"
            >
              <div>
                <p className="text-xs font-semibold uppercase text-slate-500">Today</p>
                <p className="text-sm">{process.task}</p>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase text-brand-700">Automated</p>
                <p className="text-sm">{process.automated}</p>
              </div>
            </div>
          ))}
        </div>
      </Section>
      <Section title="An example workflow">
        <FlowDiagram steps={industry.flow} label={`Example workflow for ${industry.name}`} />
      </Section>
      {services.length > 0 && (
        <Section title="Where to start">
          <div className={TILE_GRID_3}>
            {services.map((service) => (
              <Tile
                key={service.slug}
                href={`/services/${service.slug}`}
                title={service.name}
                body={service.summary}
                meta={`From ${formatInr(service.startingPriceInr)}`}
              />
            ))}
          </div>
        </Section>
      )}
      <ConsultationBand industry={industry.code} />
    </>
  );
}
