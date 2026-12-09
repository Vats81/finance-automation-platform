"use client";

import { FormEvent, useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormField } from "@/components/ui/FormField";
import { errorMessage } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { draftQuoteFromLead, makeClientFromLead } from "@/lib/api/delivery";
import { Lead, LeadChange, deleteLead, leadHistory, updateLead } from "@/lib/api/services";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { BUDGETS, COMPANY_SIZES, STATUS_LABELS, TIMELINES, TIME_SLOTS } from "@/lib/site/leadOptions";

const TONES = { hot: "danger", warm: "warning", cold: "neutral" } as const;

const labelOf = (list: [string, string][], value?: string | null) => list.find(([v]) => v === value)?.[1] ?? value;

export function LeadCard({ lead, onChanged }: { lead: Lead; onChanged: () => Promise<void> }) {
  const { getAccessToken } = useLocalAuth();
  const [open, setOpen] = useState(false);
  const [notes, setNotes] = useState(lead.notes ?? "");
  const [followUp, setFollowUp] = useState(lead.follow_up_on ?? "");
  const [value, setValue] = useState(lead.estimated_value_inr?.toString() ?? "");
  const [history, setHistory] = useState<{ detail: string; created_at: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [made, setMade] = useState<string | null>(null);

  // the server may change the date itself (closing a lead clears it)
  useEffect(() => setFollowUp(lead.follow_up_on ?? ""), [lead.follow_up_on]);

  useEffect(() => {
    if (!open) return;
    leadHistory(getAccessToken(), lead.id)
      .then(setHistory)
      .catch((err) => setError(errorMessage(err, "The history couldn't be loaded.")));
  }, [open, lead, getAccessToken]);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await onChanged();
    } catch (err) {
      setError(errorMessage(err, "That didn't save."));
    } finally {
      setBusy(false);
    }
  }

  const change = (body: LeadChange) => run(() => updateLead(getAccessToken(), lead.id, body));

  function save(event: FormEvent) {
    event.preventDefault();
    void change({
      notes,
      ...(followUp ? { follow_up_on: followUp } : { clear_follow_up: true }),
      ...(value === "" ? {} : { estimated_value_inr: Number(value) }),
    });
  }

  function remove() {
    if (!window.confirm(`Delete the lead from ${lead.company} and its history? This cannot be undone.`)) return;
    void run(() => deleteLead(getAccessToken(), lead.id));
  }

  const facts: [string, string | null | undefined][] = [
    ["Phone", lead.phone],
    ["Industry", lead.industry.replace(/_/g, " ")],
    ["Size", labelOf(COMPANY_SIZES, lead.company_size)],
    ["Budget", labelOf(BUDGETS, lead.budget)],
    ["Wants it", labelOf(TIMELINES, lead.timeline)],
    ["Asked about", lead.services.join(", ")],
    ["Tools today", lead.existing_tools],
    ["Preferred call", [lead.preferred_date, labelOf(TIME_SLOTS, lead.preferred_slot)].filter(Boolean).join(", ")],
    ["Source", lead.source ?? "website"],
  ];

  return (
    <Card className="p-4">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        className="flex w-full flex-wrap items-center justify-between gap-2 text-left"
      >
        <span className="text-sm">
          <span className="font-semibold">{lead.company}</span> <span className="text-slate-500">{lead.name}</span>
        </span>
        <span className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
          <Badge tone={TONES[lead.temperature]}>
            {lead.temperature} {lead.score}
          </Badge>
          <Badge tone={lead.status === "won" || lead.status === "project_initiated" ? "success" : "neutral"}>
            {STATUS_LABELS[lead.status] ?? lead.status}
          </Badge>
          {lead.follow_up_on && <span>follow up {lead.follow_up_on}</span>}
          {new Date(lead.created_at).toLocaleDateString("en-IN")}
        </span>
      </button>

      {open && (
        <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
          <p className="text-sm">
            <a href={`mailto:${lead.email}`} className="break-all text-brand-600 underline">
              {lead.email}
            </a>
          </p>
          <dl className="grid grid-cols-1 gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
            {facts
              .filter(([, fact]) => fact)
              .map(([label, fact]) => (
                <div key={label} className="flex gap-2">
                  <dt className="shrink-0 text-slate-500">{label}:</dt>
                  <dd className="min-w-0 break-words">{fact}</dd>
                </div>
              ))}
          </dl>
          {lead.challenges && <p className="whitespace-pre-wrap break-words text-sm">{lead.challenges}</p>}
          <p className="text-xs text-slate-500">Score: {lead.score_reasons.join("; ") || "nothing to go on"}</p>

          {lead.next_statuses.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm text-slate-500">Move to</span>
              {lead.next_statuses.map((status) => (
                <Button key={status} variant="secondary" disabled={busy} onClick={() => void change({ status })}>
                  {STATUS_LABELS[status] ?? status}
                </Button>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  const client = await makeClientFromLead(getAccessToken(), lead.id);
                  setMade(`${client.company} is on the Clients screen.`);
                })
              }
            >
              Make a client
            </Button>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  await draftQuoteFromLead(getAccessToken(), lead.id);
                  setMade("A draft quotation was made. Review it on the Quotations screen.");
                })
              }
            >
              Draft a quotation
            </Button>
            {made && (
              <span role="status" className="text-sm text-slate-600">
                {made}
              </span>
            )}
          </div>

          <form onSubmit={save} className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <FormField label="Follow up on">
                <Input type="date" value={followUp} onChange={(e) => setFollowUp(e.target.value)} />
              </FormField>
              <FormField label="Estimated value (₹)">
                <Input
                  type="number"
                  min={0}
                  max={1000000000}
                  step={1}
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                />
              </FormField>
            </div>
            <FormField label="Notes (only you see these)">
              <textarea
                rows={3}
                maxLength={4000}
                className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
              />
            </FormField>
            <div className="flex justify-between gap-2">
              <Button type="submit" disabled={busy}>
                Save
              </Button>
              <Button type="button" variant="danger" disabled={busy} onClick={remove}>
                Delete lead
              </Button>
            </div>
          </form>

          {error && (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          )}

          {history.length > 0 && (
            <ul className="space-y-1 text-xs text-slate-500">
              {history.map((event) => (
                <li key={event.created_at + event.detail}>
                  {new Date(event.created_at).toLocaleString("en-IN")}: {event.detail}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Card>
  );
}
