"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV_ITEMS = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/leads", label: "Leads" },
  { href: "/admin/growth", label: "AI Growth Center" },
  { href: "/admin/clients", label: "Clients" },
  { href: "/admin/projects", label: "Projects" },
  { href: "/admin/quotes", label: "Quotations" },
  { href: "/admin/invoices", label: "Invoices" },
  { href: "/admin/business-details", label: "Business details" },
  { href: "/admin/services", label: "Service prices" },
  { href: "/admin/businesses", label: "Businesses" },
  { href: "/admin/users", label: "Users" },
  { href: "/admin/contact-requests", label: "Demo requests" },
  { href: "/admin/beta-waitlist", label: "Beta waitlist" },
];

/**
 * Left nav for the platform Admin Panel — deliberately its own small
 * sidebar rather than reusing SmbSidebar, since this area isn't
 * business-scoped and has a very different, much shorter nav list.
 */
export function AdminSidebar() {
  const pathname = usePathname();

  return (
    <nav className="flex shrink-0 flex-col border-b border-slate-200 bg-white p-4 md:h-screen md:w-56 md:border-b-0 md:border-r">
      <div className="mb-3 px-2 md:mb-8 text-lg font-semibold text-brand-700">Finverlo Admin</div>
      <ul className="flex flex-wrap gap-1 md:block md:flex-1 md:space-y-1">
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/admin/growth" ? pathname.startsWith(item.href) : pathname === item.href;
          return (
            <li key={item.href}>
              <Link
                href={item.href}
                className={`block rounded-md px-3 py-2 text-sm font-medium ${
                  isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
      <Link href="/app/dashboard" className="px-3 py-2 text-sm text-slate-500 hover:underline">
        ← Back to app
      </Link>
    </nav>
  );
}
