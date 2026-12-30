"use client";

import { Button } from "@/components/ui/Button";
import type { Report } from "@/lib/api/growth";
import { Empty, Feedback, Loading, Section, useGrowth, when } from "../ui";

export default function ReportsPage() {
  const { data, error, actionError, notice, busy, reload, send } =
    useGrowth<Report[]>("/reports");
  if (!data) return <Loading error={error} onRetry={reload} />;
  const write = async () => {
    if (
      await send(
        "/agents/business_manager/run",
        "POST",
        undefined,
        "Writing the report…",
      )
    ) {
      window.setTimeout(() => void reload(), 4000);
      window.setTimeout(() => void reload(), 15000);
    }
  };
  return (
    <div className="space-y-4">
      <Feedback error={actionError ?? error} notice={notice} />
      <Section
        title="Business reports"
        actions={
          <Button disabled={busy} onClick={() => void write()}>
            Write today&apos;s report
          </Button>
        }
      >
        {data.length === 0 ? (
          <Empty>
            No reports yet. The Business Manager writes one each morning once it
            is on.
          </Empty>
        ) : (
          data.map((r, i) => (
            <details
              key={r.id}
              open={i === 0}
              className="border-t border-slate-100 py-2"
            >
              <summary className="cursor-pointer text-sm font-medium">
                {r.title}{" "}
                <span className="font-normal text-slate-500">
                  · {when(r.created_at)}
                </span>
              </summary>
              <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
                {r.body}
              </p>
            </details>
          ))
        )}
      </Section>
    </div>
  );
}
