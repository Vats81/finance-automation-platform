import type { Metadata } from "next";
import { PageHeader, Section } from "@/components/site/Blocks";
import { getPublishedServices } from "@/lib/site/offerings";
import { ConsultationForm } from "./ConsultationForm";

export const revalidate = 300;
export const metadata: Metadata = {
  title: "Book a free consultation",
  description: "Tell us the process you want to automate and pick a preferred time.",
  alternates: { canonical: "/book-consultation" },
};

export default async function BookConsultationPage() {
  const services = (await getPublishedServices()).map(({ slug, name }) => ({ slug, name }));
  return (
    <>
      <PageHeader
        title="Book a free consultation"
        intro="Tell us what takes your time. We reply by email to confirm a slot. There is no charge and no obligation."
      />
      <Section>
        <div className="max-w-3xl">
          <ConsultationForm services={services} />
        </div>
      </Section>
    </>
  );
}
