"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Button } from "@/components/ui/Button";
import type { SettingsData } from "@/lib/api/growth";
import { Feedback, useGrowth } from "./ui";

const TABS = [
  ["", "Business overview"],
  ["agents", "AI agents"],
  ["leads", "Leads"],
  ["outreach", "Outreach"],
  ["pipeline", "Sales pipeline"],
  ["intelligence", "Market intelligence"],
  ["reports", "Reports"],
  ["approvals", "Approvals"],
  ["activity", "Activity logs"],
  ["knowledge", "Knowledge base"],
  ["integrations", "Integrations"],
  ["settings", "Settings"],
];

export default function GrowthLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { data, actionError, busy, send } =
    useGrowth<SettingsData>("/settings");
  const stopped = data?.settings.emergency_stop ?? false;

  const toggle = () => {
    // stopping is one click; starting again is deliberate
    if (
      stopped &&
      !window.confirm("Resume the agents and allow sending again?")
    )
      return;
    void send("/emergency-stop", "POST", { stop: !stopped }).then(
      (ok) => ok && window.location.reload(),
    );
  };

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-semibold">AI Growth Center</h1>
        {data && (
          <Button
            variant={stopped ? "primary" : "danger"}
            disabled={busy}
            onClick={toggle}
          >
            {stopped ? "Resume agents" : "Emergency stop"}
          </Button>
        )}
      </div>
      {stopped && (
        <p
          role="alert"
          className="rounded-md bg-red-600 px-3 py-2 text-sm font-medium text-white"
        >
          Emergency stop is on: no agent runs and nothing is sent.
        </p>
      )}
      <Feedback error={actionError} />
      <nav
        aria-label="Growth Center sections"
        className="flex flex-wrap gap-1 border-b border-slate-200 pb-2"
      >
        {TABS.map(([slug, label]) => {
          const href = slug ? `/admin/growth/${slug}` : "/admin/growth";
          const active = slug ? pathname.startsWith(href) : pathname === href;
          return (
            <Link
              key={label}
              href={href}
              aria-current={active ? "page" : undefined}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                active
                  ? "bg-brand-50 text-brand-700"
                  : "text-slate-600 hover:bg-slate-100"
              }`}
            >
              {label}
            </Link>
          );
        })}
      </nav>
      {children}
    </div>
  );
}
