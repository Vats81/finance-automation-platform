import type { Metadata } from "next";
import { ConsultationBand, PageHeader, Section } from "@/components/site/Blocks";
import { ContactForm } from "./ContactForm";

export const metadata: Metadata = {
  title: "Contact us",
  description: "Send Finverlo a message.",
  alternates: { canonical: "/contact" },
};

export default function ContactPage() {
  return (
    <>
      <PageHeader title="Contact us" intro="A question, or a project you want to talk about." />
      <Section>
        <div className="grid grid-cols-1 gap-8 md:grid-cols-[2fr_1fr]">
          <ContactForm />
          <div className="text-sm text-slate-600">
            <h2 className="mb-2 font-semibold text-slate-900">Email</h2>
            <a href="mailto:support@finverlo.com" className="text-brand-700 underline">
              support@finverlo.com
            </a>
            <p className="mt-4">Please do not send passwords, bank details or confidential files.</p>
          </div>
        </div>
      </Section>
      <ConsultationBand />
    </>
  );
}
