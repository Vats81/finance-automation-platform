"use client";

import { words } from "./ui";

const SENT = "#2f5fe0"; // brand blue
const REPLIES = "#d97706"; // validated against it for colour-blind separation and contrast

/** Two counts per day on one scale. */
export function DailyChart({
  series,
}: {
  series: { day: string; sent: number; replies: number }[];
}) {
  const peak = Math.max(...series.map((d) => Math.max(d.sent, d.replies)), 0);
  if (!peak) {
    return (
      <p className="py-6 text-center text-sm text-slate-500">
        No emails sent and no replies in the last 14 days.
      </p>
    );
  }
  const label = (day: string) =>
    new Date(`${day}T00:00:00`).toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
    });
  const bar = (value: number, color: string) => (
    <div
      className="w-full max-w-3 rounded-t"
      style={{ height: `${(value / peak) * 100}%`, backgroundColor: color }}
    />
  );
  return (
    <div>
      <div className="mb-3 flex gap-4 text-xs text-slate-600">
        {[
          ["Emails sent", SENT],
          ["Replies", REPLIES],
        ].map(([name, color]) => (
          <span key={name} className="flex items-center gap-1.5">
            <span
              className="h-2.5 w-2.5 rounded-sm"
              style={{ backgroundColor: color }}
            />
            {name}
          </span>
        ))}
        <span className="ml-auto">Highest day: {peak}</span>
      </div>
      <div className="flex h-36 items-stretch gap-1 border-b border-slate-200">
        {series.map((d) => (
          <div
            key={d.day}
            title={`${label(d.day)}: ${d.sent} sent, ${d.replies} replies`}
            className="flex flex-1 items-end justify-center gap-0.5 hover:bg-slate-50"
          >
            {bar(d.sent, SENT)}
            {bar(d.replies, REPLIES)}
          </div>
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs text-slate-500">
        <span>{label(series[0]?.day ?? "")}</span>
        <span>{label(series[series.length - 1]?.day ?? "")}</span>
      </div>
      <details className="mt-2 text-xs text-slate-600">
        <summary className="cursor-pointer">Show as a table</summary>
        <table className="mt-2">
          <tbody>
            {series.map((d) => (
              <tr key={d.day}>
                <td className="pr-4">{label(d.day)}</td>
                <td className="pr-4">{d.sent} sent</td>
                <td>{d.replies} replies</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}

export function StageChart({ stages }: { stages: Record<string, number> }) {
  const entries = Object.entries(stages);
  const peak = Math.max(...entries.map(([, n]) => n), 0);
  if (!peak)
    return (
      <p className="py-6 text-center text-sm text-slate-500">
        No opportunities yet.
      </p>
    );
  return (
    <ul className="space-y-1.5">
      {entries.map(([stage, count]) => (
        <li key={stage} className="flex items-center gap-2 text-sm">
          <span className="w-32 shrink-0 capitalize text-slate-600">
            {words(stage)}
          </span>
          <span className="flex-1">
            <span
              className="block h-3 rounded-r"
              style={{
                width: `${(count / peak) * 100}%`,
                backgroundColor: SENT,
              }}
            />
          </span>
          <span className="w-8 text-right tabular-nums">{count}</span>
        </li>
      ))}
    </ul>
  );
}
