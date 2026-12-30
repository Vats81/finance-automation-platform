"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { ActivityLog } from "@/lib/api/growth";
import {
  Empty,
  Loading,
  Section,
  Status,
  Table,
  useGrowth,
  when,
  words,
} from "../ui";

export default function ActivityPage() {
  const { data, error, reload } = useGrowth<ActivityLog>("/activity");
  const [view, setView] = useState<"runs" | "history" | "audit">("runs");
  const [search, setSearch] = useState("");
  if (!data) return <Loading error={error} onRetry={reload} />;
  const match = (row: object) =>
    JSON.stringify(row).toLowerCase().includes(search.toLowerCase());
  const runs = data.executions.filter(match);
  const history = data.history.filter(match);
  const audit = data.audit.filter(match);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {(
          [
            ["runs", "Agent runs"],
            ["history", "Lead history"],
            ["audit", "Audit log"],
          ] as const
        ).map(([key, label]) => (
          <Button
            key={key}
            variant={view === key ? "primary" : "secondary"}
            onClick={() => setView(key)}
          >
            {label}
          </Button>
        ))}
        <Input
          aria-label="Search the log"
          placeholder="Search"
          className="!w-64"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>
      <Section title="Activity">
        {view === "runs" &&
          (runs.length === 0 ? (
            <Empty>No agent has run yet.</Empty>
          ) : (
            <Table head={["When", "Agent", "Result", "Summary"]}>
              {runs.map((e) => (
                <tr key={e.id}>
                  <td className="py-2 pr-4 text-xs">{when(e.started_at)}</td>
                  <td className="py-2 pr-4">{words(e.agent_key)}</td>
                  <td className="py-2 pr-4">
                    <Status value={e.status} />
                  </td>
                  <td className="py-2">{e.summary || e.error}</td>
                </tr>
              ))}
            </Table>
          ))}
        {view === "history" &&
          (history.length === 0 ? (
            <Empty>No lead activity yet.</Empty>
          ) : (
            <Table head={["When", "What", "By", "Detail"]}>
              {history.map((h) => (
                <tr key={h.id}>
                  <td className="py-2 pr-4 text-xs">{when(h.created_at)}</td>
                  <td className="py-2 pr-4">{words(h.kind)}</td>
                  <td className="py-2 pr-4">{words(h.actor)}</td>
                  <td className="py-2">{h.detail}</td>
                </tr>
              ))}
            </Table>
          ))}
        {view === "audit" &&
          (audit.length === 0 ? (
            <Empty>Nothing recorded yet.</Empty>
          ) : (
            <Table head={["When", "Who", "Action", "On"]}>
              {audit.map((a) => (
                <tr key={a.id}>
                  <td className="py-2 pr-4 text-xs">{when(a.created_at)}</td>
                  <td className="py-2 pr-4">{words(a.actor)}</td>
                  <td className="py-2 pr-4">{words(a.action)}</td>
                  <td className="py-2 break-all text-xs text-slate-500">
                    {a.ref}
                  </td>
                </tr>
              ))}
            </Table>
          ))}
      </Section>
    </div>
  );
}
