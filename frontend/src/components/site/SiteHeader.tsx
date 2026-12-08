"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";

const NAV = [
  { href: "/products", label: "Products" },
  { href: "/services", label: "Services" },
  { href: "/industries", label: "Industries" },
  { href: "/demos", label: "Demos" },
  { href: "/pricing", label: "Pricing" },
  { href: "/about", label: "About" },
  { href: "/contact", label: "Contact" },
];

export function SiteHeader() {
  const pathname = usePathname() ?? "";
  const [open, setOpen] = useState(false);

  useEffect(() => setOpen(false), [pathname]);

  const links = NAV.map((item) => {
    const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
    return (
      <Link
        key={item.href}
        href={item.href}
        aria-current={active ? "page" : undefined}
        className={`rounded-md px-2 py-2 text-sm font-medium ${
          active ? "text-brand-700" : "text-slate-700 hover:text-brand-700"
        }`}
      >
        {item.label}
      </Link>
    );
  });

  return (
    <header className="sticky top-0 z-20 border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <Link href="/" className="text-lg font-bold text-brand-700">
          Finverlo
        </Link>
        <nav aria-label="Main" className="hidden items-center gap-2 lg:flex">
          {links}
        </nav>
        <div className="flex items-center gap-2">
          <Link href="/client-portal" className="hidden text-sm font-medium text-slate-600 hover:underline sm:inline">
            Client portal
          </Link>
          <Link
            href="/book-consultation"
            className="rounded-md bg-brand-600 px-3 py-2 text-sm font-semibold text-white hover:bg-brand-700"
          >
            Free consultation
          </Link>
          <button
            type="button"
            className="rounded-md border border-slate-300 px-3 py-2 text-sm font-medium lg:hidden"
            aria-expanded={open}
            aria-controls="site-menu"
            onClick={() => setOpen((value) => !value)}
          >
            Menu
          </button>
        </div>
      </div>
      {open && (
        <nav id="site-menu" aria-label="Main" className="flex flex-col border-t border-slate-200 px-4 py-2 lg:hidden">
          {links}
          <Link href="/client-portal" className="px-2 py-2 text-sm font-medium text-slate-700">
            Client portal
          </Link>
        </nav>
      )}
    </header>
  );
}
