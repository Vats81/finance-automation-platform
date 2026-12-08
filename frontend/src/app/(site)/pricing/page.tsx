import type { Metadata } from "next";
import Link from "next/link";
import { ConsultationBand, PageHeader, Section } from "@/components/site/Blocks";
import { formatInr, getPublishedServices } from "@/lib/site/offerings";

export const revalidate = 300;
export const metadata: Metadata = {
  title: "Pricing",
  description: "Starting prices for automation services, and the Finverlo app.",
  alternates: { canonical: "/pricing" },
};

export default async function PricingPage() {
  const services = await getPublishedServices();
  return (
    <>
      <PageHeader
        title="Pricing"
        intro="Starting prices for a small, defined first scope. You approve a written quotation before work begins."
      />
      <Section title="Implementation services">
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 text-slate-500">
              <tr>
                <th scope="col" className="p-4 font-medium">Service</th>
                <th scope="col" className="p-4 font-medium">Starting price</th>
                <th scope="col" className="hidden p-4 font-medium sm:table-cell">Typical time</th>
              </tr>
            </thead>
            <tbody>
              {services.map((service) => (
                <tr key={service.slug} className="border-b border-slate-100 last:border-b-0">
                  <th scope="row" className="p-4 font-medium">
                    <Link href={`/services/${service.slug}`} className="text-brand-700 underline">
                      {service.name}
                    </Link>
                  </th>
                  <td className="p-4">{formatInr(service.startingPriceInr)}</td>
                  <td className="hidden p-4 sm:table-cell">{service.timeline}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Taxes, third-party licences, AI usage, hosting and messaging charges are not included.
        </p>
      </Section>
      <Section title="Maintenance and software">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-white p-6">
            <h3 className="font-semibold">Maintenance contracts</h3>
            <p className="mt-2 text-sm text-slate-600">
              Optional monthly support for what we build: monitoring, fixes and small changes. Quoted with the
              project, because the effort depends on what is running.
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-6">
            <h3 className="font-semibold">Finverlo finance app</h3>
            <p className="mt-2 text-sm text-slate-600">
              Free during the private beta. No payment details are collected.
            </p>
          </div>
        </div>
      </Section>
      <ConsultationBand />
    </>
  );
}
