"use client";

import Link from "next/link";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import type { Overview } from "@/lib/api/growth";
import { DailyChart, StageChart } from "./charts";
import {
  Empty,
  Feedback,
  Loading,
  Section,
  Status,
  inr,
  useGrowth,
  when,
} from "./ui";

export default function GrowthOverviewPage() {
  const { data, error, actionError, busy, reload, send } =
    useGrowth<Overview>("/overview");
  if (!data) return <Loading error={error} onRetry={reload} />;
  const k = data.kpis;
  const tiles: [string, string][] = [
    ["Total leads", String(k.total_leads)],
    ["Qualified leads", String(k.qualified_leads)],
    ["Emails sent", String(k.emails_sent)],
    ["Replies", String(k.replies)],
    ["Positive responses", String(k.positive_responses)],
    ["Reply rate", k.reply_rate === null ? "—" : `${k.reply_rate}%`],
    ["Demos scheduled", String(k.demos_scheduled)],
    ["Active opportunities", String(k.active_opportunities)],
    ["Pipeline value", inr(k.pipeline_value_inr)],
    ["Customers acquired", String(k.customers_acquired)],
    ["Monthly recurring revenue", inr(k.mrr_inr)],
    ["Acquisition cost", inr(k.cac_inr)],
    ["AI cost this month", `$${k.ai_cost_usd_month.toFixed(2)}`],
  ];
  const missing = data.integrations.filter((i) => !i.ready);

  return (
    <div className="space-y-4">
      <Feedback error={actionError ?? error} />
      {data.pending_approvals > 0 && (
        <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">
          {data.pending_approvals} waiting for your decision.{" "}
          <Link href="/admin/growth/approvals" className="underline">
            Open approvals
          </Link>
        </p>
      )}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {tiles.map(([label, value]) => (
          <Card key={label} className="!p-4">
            <p className="text-xs text-slate-500">{label}</p>
            <p className="mt-1 text-xl font-semibold">{value}</p>
          </Card>
        ))}
      </div>
      {k.ai_calls_without_price > 0 && (
        <p className="text-xs text-slate-500">
          {k.ai_calls_without_price} AI calls have no price set, so the cost
          leaves them out. Add prices in Settings.
        </p>
      )}

      <Section title="Priority actions">
        {data.actions.length === 0 ? (
          <Empty>Nothing needs you right now.</Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {data.actions.map((a) => (
              <li
                key={a.id}
                className="flex items-start justify-between gap-3 py-2"
              >
                <div>
                  <p className="text-sm font-medium">{a.title}</p>
                  {a.detail && (
                    <p className="text-xs text-slate-500">{a.detail}</p>
                  )}
                </div>
                <div className="flex shrink-0 gap-1">
                  <Button
                    variant="secondary"
                    disabled={busy}
                    onClick={() =>
                      void send(`/actions/${a.id}`, "PATCH", { status: "done" })
                    }
                  >
                    Done
                  </Button>
                  <Button
                    variant="ghost"
                    disabled={busy}
                    onClick={() =>
                      void send(`/actions/${a.id}`, "PATCH", {
                        status: "dismissed",
                      })
                    }
                  >
                    Dismiss
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <div className="grid gap-4 md:grid-cols-2">
        <Section title="Last 14 days">
          <DailyChart series={data.series} />
        </Section>
        <Section title="Pipeline by stage">
          <StageChart stages={k.pipeline_by_stage} />
        </Section>
      </div>

      <Section title="Agents">
        <ul className="divide-y divide-slate-100">
          {data.agents.map((a) => (
            <li
              key={a.key}
              className="flex flex-wrap items-center justify-between gap-2 py-2"
            >
              <Link
                href={`/admin/growth/agents/${a.key}`}
                className="text-sm font-medium text-brand-700"
              >
                {a.name}
              </Link>
              <span className="flex items-center gap-3 text-xs text-slate-500">
                Last run {when(a.last_run_at)}
                <Status value={a.status} />
              </span>
            </li>
          ))}
        </ul>
      </Section>

      {missing.length > 0 && (
        <Section title="Not yet connected">
          <ul className="space-y-2 text-sm">
            {missing.map((i) => (
              <li key={i.name}>
                <span className="font-medium">{i.name}:</span> {i.setup}
              </li>
            ))}
          </ul>
        </Section>
      )}
    </div>
  );
}
