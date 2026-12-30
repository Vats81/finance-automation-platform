"use client";

import Link from "next/link";
import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { Research } from "@/lib/api/growth";
import {
  Empty,
  Feedback,
  Loading,
  SafeLink,
  Section,
  useGrowth,
  when,
  words,
} from "../ui";

export default function IntelligencePage() {
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("");
  const { data, error, actionError, reload } = useGrowth<Research[]>(
    `/research?${new URLSearchParams({ q, kind })}`,
  );

  return (
    <div className="space-y-4">
      <Feedback error={actionError} />
      <p className="text-sm text-slate-600">
        &quot;Verified fact&quot; was read on the linked page on that date.
        &quot;AI recommendation&quot; is a suggestion, not a finding. Run or
        configure the research on the{" "}
        <Link
          href="/admin/growth/agents/market_intelligence"
          className="text-brand-700 underline"
        >
          Market Intelligence Agent
        </Link>
        .
      </p>
      <Section title="Research">
        <div className="mb-3 grid gap-2 md:grid-cols-[1fr_14rem]">
          <Input
            aria-label="Search research"
            placeholder="Search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <Select
            aria-label="Kind of research"
            value={kind}
            onChange={(e) => setKind(e.target.value)}
          >
            <option value="">All kinds</option>
            <option value="competitor">Competitors</option>
            <option value="pricing">Pricing</option>
            <option value="pain_point">Pain points and trends</option>
            <option value="recommendation">Recommendations</option>
            <option value="lead">Lead research</option>
          </Select>
        </div>
        {!data ? (
          <Loading error={error} onRetry={reload} />
        ) : data.length === 0 ? (
          <Empty>Nothing researched yet.</Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {data.map((r) => (
              <li key={r.id} className="py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={r.is_fact ? "success" : "warning"}>
                    {r.is_fact
                      ? "Verified fact"
                      : r.kind === "recommendation"
                        ? "AI recommendation"
                        : "Unverified"}
                  </Badge>
                  <span className="text-sm font-medium">{r.title}</span>
                </div>
                <p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">
                  {r.summary}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {words(r.kind)} · {r.subject} · confidence {r.confidence} ·
                  retrieved {when(r.retrieved_at)}
                  {r.source_url && (
                    <>
                      {" · "}
                      <SafeLink url={r.source_url} />
                    </>
                  )}
                </p>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
