"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { errorMessage, InlineError } from "@/components/ui/InlineError";
import { Select } from "@/components/ui/Select";
import { Lead, Pipeline, getPipeline, listLeads } from "@/lib/api/services";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { STATUS_LABELS } from "@/lib/site/leadOptions";
import { formatInr } from "@/lib/site/offerings";
import { LeadCard } from "./LeadCard";

const words = (value: string) => value.replace(/_/g, " ");

function Breakdown({
  title,
  counts,
  label,
}: {
  title: string;
  counts: Record<string, number>;
  label?: (key: string) => string;
}) {
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  return (
    <Card className="p-4">
      <h2 className="mb-2 text-sm font-semibold">{title}</h2>
      {entries.length === 0 ? (
        <p className="text-sm text-slate-500">Nothing yet.</p>
      ) : (
        <ul className="space-y-1 text-sm">
          {entries.map(([key, count]) => (
            <li key={key} className="flex justify-between gap-2">
              <span className="capitalize">{label ? label(key) : words(key)}</span>
              <span className="font-medium">{count}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export default function AdminLeadsPage() {
  const { getAccessToken } = useLocalAuth();
  const [leads, setLeads] = useState<Lead[] | null>(null);
  const [pipeline, setPipeline] = useState<Pipeline | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [filter, setFilter] = useState("");

  // refreshed after every change without blanking the list, so the open lead stays open
  const load = useCallback(async () => {
    try {
      const token = getAccessToken();
      const [nextLeads, nextPipeline] = await Promise.all([listLeads(token), getPipeline(token)]);
      setLeads(nextLeads);
      setPipeline(nextPipeline);
      setLoadError(null);
    } catch (err) {
      setLoadError(errorMessage(err));
    }
  }, [getAccessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  const shown = leads?.filter((lead) => !filter || lead.status === filter) ?? [];
  const stats: [string, string][] = pipeline
    ? [
        ["Leads", String(pipeline.total_leads)],
        ["Qualified", String(pipeline.qualified_leads)],
        ["Open", String(pipeline.open_leads)],
        ["Follow-ups due", String(pipeline.follow_ups_due)],
        ["Won / lost", `${pipeline.won_leads} / ${pipeline.lost_leads}`],
        ["Conversion", pipeline.conversion_rate === null ? "—" : `${Math.round(pipeline.conversion_rate * 100)}%`],
        ["Open value (your estimates)", formatInr(pipeline.open_value_inr)],
        ["Won value (your estimates)", formatInr(pipeline.won_value_inr)],
      ]
    : [];

  return (
    <div>
      <h1 className="mb-1 text-2xl font-semibold">Leads</h1>
      <p className="mb-6 text-sm text-slate-500">
        Consultation requests from the website. The score is a sorting aid worked out from what the visitor filled
        in. Values are your own estimates, not money received.
      </p>

      {loadError && (
        <Card className="mb-4">
          <InlineError message={loadError} onRetry={() => void load()} />
        </Card>
      )}
      {!leads && !loadError && <p className="text-sm text-slate-500">Loading...</p>}

      {pipeline && (
        <>
          <dl className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            {stats.map(([label, value]) => (
              <Card key={label} className="p-4">
                <dt className="text-xs text-slate-500">{label}</dt>
                <dd className="text-xl font-semibold">{value}</dd>
              </Card>
            ))}
          </dl>
          <div className="mb-6 grid grid-cols-1 gap-3 md:grid-cols-3">
            <Breakdown title="By stage" counts={pipeline.by_status} label={(key) => STATUS_LABELS[key] ?? key} />
            <Breakdown title="By source" counts={pipeline.by_source} />
            <Breakdown title="By industry" counts={pipeline.by_industry} />
          </div>
        </>
      )}

      {leads && (
        <>
          <div className="mb-3 flex items-center gap-2 text-sm">
            <label htmlFor="stage-filter">Show</label>
            <Select id="stage-filter" className="max-w-52" value={filter} onChange={(e) => setFilter(e.target.value)}>
              <option value="">All stages</option>
              {Object.entries(STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
            <Badge>{shown.length}</Badge>
          </div>
          {shown.length === 0 ? (
            <Card>
              <p className="text-sm text-slate-500">{leads.length ? "No lead is at this stage." : "No leads yet."}</p>
            </Card>
          ) : (
            <ul className="space-y-3">
              {shown.map((lead) => (
                <li key={lead.id}>
                  <LeadCard lead={lead} onChanged={load} />
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
