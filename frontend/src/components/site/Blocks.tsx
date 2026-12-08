// Shared building blocks of the public site. Server components: no script is sent for them.
import Link from "next/link";

const BUTTON = "inline-flex items-center justify-center rounded-md px-5 py-3 text-sm font-semibold transition-colors";

export function PrimaryLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link href={href} className={`${BUTTON} bg-brand-600 text-white hover:bg-brand-700`}>
      {children}
    </Link>
  );
}

export function SecondaryLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link href={href} className={`${BUTTON} border border-slate-300 bg-white text-slate-900 hover:bg-slate-100`}>
      {children}
    </Link>
  );
}

export function PageHeader({
  eyebrow,
  title,
  intro,
  children,
}: {
  eyebrow?: string;
  title: string;
  intro: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="border-b border-slate-200 bg-white">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 sm:py-16">
        {eyebrow && <p className="mb-3 text-sm font-semibold uppercase tracking-wide text-brand-700">{eyebrow}</p>}
        <h1 className="max-w-3xl text-3xl font-bold tracking-tight text-slate-900 sm:text-4xl">{title}</h1>
        <p className="mt-4 max-w-2xl text-base text-slate-600 sm:text-lg">{intro}</p>
        {children && <div className="mt-8 flex flex-wrap gap-3">{children}</div>}
      </div>
    </div>
  );
}

export function Section({
  title,
  intro,
  children,
}: {
  title?: string;
  intro?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
      {title && <h2 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h2>}
      {intro && <p className="mt-2 max-w-2xl text-slate-600">{intro}</p>}
      <div className={title ? "mt-8" : ""}>{children}</div>
    </section>
  );
}

export function Tile({ href, title, body, meta }: { href: string; title: string; body: string; meta?: string }) {
  return (
    <Link
      href={href}
      className="flex h-full flex-col rounded-lg border border-slate-200 bg-white p-6 hover:border-brand-500"
    >
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="mt-2 flex-1 text-sm text-slate-600">{body}</p>
      {meta && <p className="mt-4 text-sm font-medium text-brand-700">{meta}</p>}
    </Link>
  );
}

export const TILE_GRID = "grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4";
export const TILE_GRID_3 = "grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3";

export function BulletList({ items }: { items: string[] }) {
  return (
    <ul className="space-y-2 text-sm text-slate-700">
      {items.map((item) => (
        <li key={item} className="flex gap-2">
          <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-600" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

/** A workflow as numbered boxes: across on a wide screen, down on a phone. */
export function FlowDiagram({ steps, label }: { steps: string[]; label: string }) {
  return (
    <ol aria-label={label} className="flex flex-col gap-2 md:flex-row md:items-stretch">
      {steps.map((step, index) => (
        <li key={step} className="flex flex-1 flex-col items-center gap-2 md:flex-row">
          <div className="flex h-full w-full flex-1 flex-col rounded-lg border border-slate-300 bg-white p-4">
            <span className="text-xs font-semibold text-brand-700">Step {index + 1}</span>
            <span className="mt-1 text-sm font-medium text-slate-900">{step}</span>
          </div>
          {index < steps.length - 1 && (
            <span aria-hidden="true" className="self-center text-slate-400 md:rotate-0">
              <span className="md:hidden">↓</span>
              <span className="hidden md:inline">→</span>
            </span>
          )}
        </li>
      ))}
    </ol>
  );
}

export function Faqs({ items }: { items: { q: string; a: string }[] }) {
  return (
    <div className="max-w-3xl divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
      {items.map((item) => (
        <details key={item.q} className="group p-4">
          <summary className="cursor-pointer text-sm font-semibold text-slate-900">{item.q}</summary>
          <p className="mt-2 text-sm text-slate-600">{item.a}</p>
        </details>
      ))}
    </div>
  );
}

export function ConsultationBand({ service, industry }: { service?: string; industry?: string }) {
  const query = new URLSearchParams();
  if (service) query.set("service", service);
  if (industry) query.set("industry", industry);
  const href = query.size ? `/book-consultation?${query}` : "/book-consultation";
  return (
    <div className="border-t border-slate-200 bg-slate-900">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-10 sm:px-6 md:flex-row md:items-center md:justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">Tell us the task that eats your week</h2>
          <p className="mt-1 text-sm text-slate-300">
            A free first consultation. You get an honest view of what is worth automating, and what is not.
          </p>
        </div>
        <Link href={href} className={`${BUTTON} bg-white text-slate-900 hover:bg-slate-100`}>
          Book a free consultation
        </Link>
      </div>
    </div>
  );
}
