"use client";

import Link from "next/link";
import { Card } from "@/components/ui/Card";
import type { Overview } from "@/lib/api/growth";
import { Loading, Status, useGrowth, when } from "../ui";

export default function AgentsPage() {
  const { data, error, reload } = useGrowth<Overview>("/overview");
  if (!data) return <Loading error={error} onRetry={reload} />;
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {data.agents.map((a) => (
        <Card key={a.key}>
          <div className="flex items-start justify-between gap-2">
            <h2 className="font-semibold">{a.name}</h2>
            <Status value={a.status} />
          </div>
          <p className="mt-1 text-sm text-slate-600">{a.description}</p>
          <dl className="mt-3 grid grid-cols-2 gap-1 text-xs text-slate-500">
            <dt>Last run</dt>
            <dd>{when(a.last_run_at)}</dd>
            <dt>Next run</dt>
            <dd>{when(a.next_run_at)}</dd>
            <dt>Last 30 days</dt>
            <dd>
              {a.completed_30d} completed, {a.failed_30d} failed
            </dd>
          </dl>
          <Link
            href={`/admin/growth/agents/${a.key}`}
            className="mt-3 inline-block text-sm font-medium text-brand-700"
          >
            Open and configure →
          </Link>
        </Card>
      ))}
    </div>
  );
}
