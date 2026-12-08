import type { ReactNode } from "react";
import { ConsultationBand, PageHeader, Section } from "@/components/site/Blocks";

export function DemoShell({
  title,
  intro,
  real,
  service,
  children,
}: {
  title: string;
  intro: string;
  real: string;
  service: string;
  children: ReactNode;
}) {
  return (
    <>
      <PageHeader eyebrow="Demonstration" title={title} intro={intro} />
      <Section>
        <div className="mb-6 rounded-md border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          This demonstration uses simple rules on made-up data and runs in your browser: nothing you enter is sent
          to us or to an AI service. {real}
        </div>
        {children}
      </Section>
      <ConsultationBand service={service} />
    </>
  );
}
