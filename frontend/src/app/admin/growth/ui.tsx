"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { InlineError, errorMessage } from "@/components/ui/InlineError";
import { Spinner } from "@/components/ui/Spinner";
import { apiFetch } from "@/lib/api/client";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";

/** Loads one Growth Center resource and sends changes to it. `path` may carry a query string. */
export function useGrowth<T>(path: string) {
  const { getAccessToken } = useLocalAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const wanted = useRef(path);

  const reload = useCallback(async () => {
    wanted.current = path;
    try {
      const loaded = await apiFetch<T>(
        `/admin/growth${path}`,
        getAccessToken(),
      );
      if (wanted.current !== path) return; // a newer filter has been asked for since
      setData(loaded);
      setError(null);
    } catch (err) {
      if (wanted.current === path) setError(errorMessage(err));
    }
  }, [path, getAccessToken]);

  useEffect(() => {
    void reload();
  }, [reload]);

  /** Returns null if it failed; the message is then in `actionError`. */
  const send = useCallback(
    async <R,>(
      target: string,
      method: string,
      body?: unknown,
      done?: string,
    ) => {
      setBusy(true);
      setActionError(null);
      setNotice(null);
      try {
        const result = await apiFetch<R>(
          `/admin/growth${target}`,
          getAccessToken(),
          {
            method,
            body: body === undefined ? undefined : JSON.stringify(body),
          },
        );
        if (done) setNotice(done);
        await reload();
        return { result };
      } catch (err) {
        setActionError(errorMessage(err, "That didn't work."));
        return null;
      } finally {
        setBusy(false);
      }
    },
    [reload, getAccessToken],
  );

  return { data, error, actionError, notice, busy, reload, send };
}

export function Loading({
  error,
  onRetry,
}: {
  error: string | null;
  onRetry: () => void;
}) {
  if (error)
    return <InlineError message={error} onRetry={() => void onRetry()} />;
  return (
    <div className="flex justify-center py-12">
      <Spinner />
    </div>
  );
}

export function Feedback({
  error,
  notice,
}: {
  error: string | null;
  notice?: string | null;
}) {
  return (
    <>
      {error && (
        <p
          role="alert"
          className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700"
        >
          {error}
        </p>
      )}
      {notice && (
        <p
          role="status"
          className="rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-700"
        >
          {notice}
        </p>
      )}
    </>
  );
}

export function Section({
  title,
  actions,
  children,
}: {
  title: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{title}</h2>
        {actions}
      </div>
      {children}
    </Card>
  );
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="py-6 text-center text-sm text-slate-500">{children}</p>;
}

export function Table({
  head,
  children,
}: {
  head: string[];
  children: React.ReactNode;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
          <tr>
            {head.map((h) => (
              <th key={h} className="py-2 pr-4 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 align-top">
          {children}
        </tbody>
      </table>
    </div>
  );
}

export const textareaClass =
  "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500";

export const words = (value: string) => value.replace(/_/g, " ");

const TONES: Record<string, "neutral" | "success" | "warning" | "danger"> = {
  completed: "success",
  running: "success",
  scheduled: "success",
  sent: "success",
  approved: "success",
  qualified: "success",
  interested: "success",
  customer: "success",
  active: "success",
  closed_won: "success",
  waiting_for_approval: "warning",
  waiting_approval: "warning",
  pending: "warning",
  pending_approval: "warning",
  draft: "warning",
  queued: "warning",
  failed: "danger",
  bounced: "danger",
  rejected: "danger",
  opted_out: "danger",
  closed_lost: "danger",
};

export function Status({ value }: { value: string }) {
  return <Badge tone={TONES[value] ?? "neutral"}>{words(value)}</Badge>;
}

export function when(value: string | null | undefined): string {
  if (!value) return "—";
  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function inr(value: number | null | undefined): string {
  return value === null || value === undefined
    ? "—"
    : `₹${value.toLocaleString("en-IN")}`;
}

/** A date and time typed on the screen is read as India time. */
export const fromIndiaInput = (value: string) => `${value}:00+05:30`;

/** Only ordinary web links are clickable: addresses can come from other people's pages. */
export function SafeLink({
  url,
  label,
}: {
  url: string | null | undefined;
  label?: string;
}) {
  if (!url || !/^https?:\/\//i.test(url))
    return <span>{label ?? url ?? "—"}</span>;
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer nofollow"
      className="text-brand-700 underline"
    >
      {label ?? url.replace(/^https?:\/\/(www\.)?/i, "").slice(0, 60)}
    </a>
  );
}
