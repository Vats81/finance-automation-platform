import type { Metadata } from "next";
import { notFound } from "next/navigation";
import {
  BulletList,
  ConsultationBand,
  Faqs,
  FlowDiagram,
  PageHeader,
  PrimaryLink,
  SecondaryLink,
  Section,
  TILE_GRID_3,
} from "@/components/site/Blocks";
import { formatInr, getPublishedServices } from "@/lib/site/offerings";
import { SERVICES, findService } from "@/lib/site/services";

export const revalidate = 300;

export function generateStaticParams() {
  return SERVICES.map((service) => ({ slug: service.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const service = findService((await params).slug);
  if (!service) return {};
  return {
    title: service.name,
    description: service.summary,
    alternates: { canonical: `/services/${service.slug}` },
  };
}

export default async function ServicePage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  // a service hidden in Admin has no page
  const service = (await getPublishedServices()).find((s) => s.slug === slug);
  if (!service) notFound();

  return (
    <>
      <PageHeader eyebrow="Service" title={service.name} intro={service.summary}>
        <PrimaryLink href={`/book-consultation?service=${service.slug}`}>Request a quotation</PrimaryLink>
        {service.demo && <SecondaryLink href={service.demo.href}>{service.demo.label}</SecondaryLink>}
      </PageHeader>

      <Section>
        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-white p-6">
            <dt className="text-sm text-slate-500">Starting price</dt>
            <dd className="mt-1 text-2xl font-bold">{formatInr(service.startingPriceInr)}</dd>
            <dd className="mt-1 text-xs text-slate-500">Taxes and third-party licence or usage fees are extra.</dd>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-6">
            <dt className="text-sm text-slate-500">Estimated implementation time</dt>
            <dd className="mt-1 text-2xl font-bold">{service.timeline}</dd>
            <dd className="mt-1 text-xs text-slate-500">Confirmed in the quotation once the scope is known.</dd>
          </div>
        </dl>
      </Section>

      <Section title="Problems it addresses">
        <BulletList items={service.problems} />
      </Section>
      <Section title="What we build" intro={service.solution}>
        <FlowDiagram steps={service.flow} label={`${service.name} workflow`} />
      </Section>
      {service.examples && (
        <Section title="Examples of what we can build">
          <ul className={TILE_GRID_3}>
            {service.examples.map((example) => (
              <li key={example.title} className="rounded-lg border border-slate-200 bg-white p-5">
                <h3 className="text-base font-semibold text-slate-900">{example.title}</h3>
                <p className="mt-2 text-sm text-slate-600">{example.body}</p>
              </li>
            ))}
          </ul>
        </Section>
      )}
      {service.included && (
        <Section title="What a first project includes" intro="Your quotation lists exactly what you get.">
          <BulletList items={service.included} />
        </Section>
      )}
      <Section>
        <div className="grid grid-cols-1 gap-8 md:grid-cols-3">
          <div>
            <h2 className="mb-4 text-lg font-bold">Expected benefits</h2>
            <BulletList items={service.benefits} />
          </div>
          <div>
            <h2 className="mb-4 text-lg font-bold">Example use cases</h2>
            <BulletList items={service.useCases} />
          </div>
          <div>
            <h2 className="mb-4 text-lg font-bold">Typical integrations</h2>
            <BulletList items={service.integrations} />
            <p className="mt-3 text-xs text-slate-500">Scoped and built per project.</p>
          </div>
        </div>
      </Section>
      <Section title="Questions">
        <Faqs items={service.faqs} />
      </Section>
      <ConsultationBand service={service.slug} />
    </>
  );
}
