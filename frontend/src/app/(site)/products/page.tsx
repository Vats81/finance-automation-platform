import type { Metadata } from "next";
import { ConsultationBand, PageHeader, PrimaryLink, SecondaryLink, Section } from "@/components/site/Blocks";

export const metadata: Metadata = {
  title: "Products",
  description: "Software we build and run ourselves.",
  alternates: { canonical: "/products" },
};

export default function ProductsPage() {
  return (
    <>
      <PageHeader title="Products" intro="Software we build and run ourselves." />
      <Section>
        <div className="max-w-2xl rounded-lg border border-slate-200 bg-white p-6 sm:p-8">
          <h2 className="text-xl font-bold">Finverlo finance app</h2>
          <p className="mt-2 text-slate-600">
            GST bills you can send on WhatsApp, udhaar tracking, purchases and expenses, a daily summary, and a
            multi-client view for accounting firms. Hindi or English. Free during the private beta.
          </p>
          <div className="mt-6 flex flex-wrap gap-3">
            <PrimaryLink href="/products/finance">See the app</PrimaryLink>
            <SecondaryLink href="/app/login">Log in</SecondaryLink>
          </div>
        </div>
      </Section>
      <ConsultationBand />
    </>
  );
}
