import type { Metadata } from "next";
import Link from "next/link";
import { SampleDashboard } from "@/components/site/SampleDashboard";
import {
  BulletList,
  ConsultationBand,
  FlowDiagram,
  PrimaryLink,
  SecondaryLink,
  Section,
  TILE_GRID,
  TILE_GRID_3,
  Tile,
} from "@/components/site/Blocks";
import { INDUSTRIES } from "@/lib/site/industries";
import { formatInr, getPublishedServices } from "@/lib/site/offerings";

export const revalidate = 300;
export const metadata: Metadata = { alternates: { canonical: "/" } };

const OUTCOMES = [
  { title: "Hours back", body: "Stop re-typing, copying and chasing. Your team spends time on work that needs judgement." },
  { title: "Fewer errors", body: "Checks run on every record, not only when someone has time to look." },
  { title: "Faster decisions", body: "Figures that are current, defined once, and traceable to the source." },
];

const APPROACH = ["Free consultation", "Written scope and quotation", "Build and test on your data", "Handover and support"];

export default async function HomePage() {
  const services = await getPublishedServices();
  // hidden in Admin means hidden here too
  const automation = services.find((s) => s.slug === "workflow-automation");
  const powerBi = services.some((s) => s.slug === "power-bi-dashboards");
  return (
    <>
      <div className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-6xl px-4 py-14 sm:px-6 sm:py-24">
          <p className="mb-3 text-sm font-semibold uppercase tracking-wide text-brand-700">
            Power BI dashboards and business automation for Indian businesses
          </p>
          <h1 className="max-w-3xl text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
            Automate operations. Reduce costs. Accelerate growth.
          </h1>
          <p className="mt-5 max-w-2xl text-lg text-slate-600">
            We build the Power BI dashboards you run your business from, and automate the repetitive work behind
            them: documents, reports, follow-ups and approvals, connected to the tools you already use.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <PrimaryLink href="/book-consultation">Book a free consultation</PrimaryLink>
            <SecondaryLink href="/roi-calculator">Estimate your savings</SecondaryLink>
            <SecondaryLink href="/demos/power-bi">See a sample dashboard</SecondaryLink>
          </div>
        </div>
      </div>

      {powerBi && (
      <Section
        title="Power BI dashboards"
        intro="Sales, money owed, stock and expenses on one screen, refreshed from your own data. Choose a branch to see the figures change."
      >
        <SampleDashboard />
        <div className="mt-6 flex flex-wrap gap-3">
          <SecondaryLink href="/services/power-bi-dashboards">About Power BI dashboards</SecondaryLink>
          <PrimaryLink href="/book-consultation?service=power-bi-dashboards">Ask for a dashboard</PrimaryLink>
        </div>
      </Section>
      )}

      {automation && (
        <Section title="Automation" intro={automation.summary}>
          <FlowDiagram steps={automation.flow} label="How an automated task runs" />
          <ul className={`mt-8 ${TILE_GRID_3}`}>
            {automation.examples?.map((example) => (
              <li key={example.title} className="rounded-lg border border-slate-200 bg-white p-5">
                <h3 className="text-base font-semibold text-slate-900">{example.title}</h3>
                <p className="mt-2 text-sm text-slate-600">{example.body}</p>
              </li>
            ))}
          </ul>
          <p className="mt-6 text-sm font-semibold text-slate-900">Tools we work with</p>
          <div className="mt-3">
            <BulletList items={automation.integrations} />
          </div>
          <div className="mt-6 flex flex-wrap gap-3">
            <SecondaryLink href="/services/workflow-automation">About workflow automation</SecondaryLink>
            <PrimaryLink href="/book-consultation?service=workflow-automation">Ask for an automation</PrimaryLink>
          </div>
        </Section>
      )}

      <Section title="What changes for your business">
        <div className={TILE_GRID_3}>
          {OUTCOMES.map((outcome) => (
            <div key={outcome.title} className="rounded-lg border border-slate-200 bg-white p-6">
              <h3 className="text-base font-semibold">{outcome.title}</h3>
              <p className="mt-2 text-sm text-slate-600">{outcome.body}</p>
            </div>
          ))}
        </div>
      </Section>

      <Section title="Services" intro="Fixed starting prices. A written quotation before any work begins.">
        <div className={TILE_GRID}>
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

      <Section title="How an engagement works">
        <FlowDiagram steps={APPROACH} label="How an engagement works" />
      </Section>

      <Section title="By industry">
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

      <Section title="Our own product">
        <div className="rounded-lg border border-slate-200 bg-white p-6 sm:p-8">
          <h3 className="text-lg font-semibold">Finverlo finance app</h3>
          <p className="mt-2 max-w-2xl text-sm text-slate-600">
            GST bills, udhaar tracking and the day&apos;s hisaab for shops and small businesses, in Hindi or
            English. In private beta.
          </p>
          <Link href="/products/finance" className="mt-4 inline-block text-sm font-semibold text-brand-700 underline">
            See the app
          </Link>
        </div>
      </Section>

      <ConsultationBand />
    </>
  );
}
