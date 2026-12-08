import Link from "next/link";
import { SiteHeader } from "@/components/site/SiteHeader";

const FOOTER: { title: string; links: [string, string][] }[] = [
  {
    title: "Company",
    links: [
      ["About", "/about"],
      ["Contact", "/contact"],
      ["Book a consultation", "/book-consultation"],
    ],
  },
  {
    title: "Explore",
    links: [
      ["Services", "/services"],
      ["Industries", "/industries"],
      ["Demos", "/demos"],
      ["ROI calculator", "/roi-calculator"],
    ],
  },
  {
    title: "Product",
    links: [
      ["Finance app for shops", "/products/finance"],
      ["Log in", "/app/login"],
    ],
  },
  {
    title: "Legal",
    links: [
      ["Privacy", "/privacy"],
      ["Terms", "/terms"],
    ],
  },
];

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col">
      <SiteHeader />
      <main className="flex-1">{children}</main>
      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto grid max-w-6xl grid-cols-2 gap-6 px-4 py-10 sm:px-6 md:grid-cols-4">
          {FOOTER.map((column) => (
            <div key={column.title}>
              <h2 className="text-sm font-semibold text-slate-900">{column.title}</h2>
              <ul className="mt-3 space-y-2">
                {column.links.map(([label, href]) => (
                  <li key={href}>
                    <Link href={href} className="text-sm text-slate-600 hover:underline">
                      {label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <p className="px-4 pb-8 text-center text-xs text-slate-500">
          Finverlo. Automate operations. Reduce costs. Accelerate growth.
        </p>
      </footer>
    </div>
  );
}
