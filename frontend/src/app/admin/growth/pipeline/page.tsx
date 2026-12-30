"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { DealDetail, PipelineData, SalesDocument } from "@/lib/api/growth";
import {
  Empty,
  Feedback,
  Loading,
  Section,
  Status,
  Table,
  fromIndiaInput,
  inr,
  textareaClass,
  useGrowth,
  when,
  words,
} from "../ui";

/** Asks what a move needs before it is made. Returns null if the owner backs out. */
function stageChange(stage: string): Record<string, string> | null {
  if (stage === "closed_lost") {
    const reason = window.prompt("Why was it lost?");
    return reason?.trim() ? { stage, lost_reason: reason.trim() } : null;
  }
  if (
    stage === "closed_won" &&
    !window.confirm("Mark as won and add them to Clients?")
  )
    return null;
  return { stage };
}

export default function PipelinePage() {
  const { data, error, actionError, busy, reload, send } =
    useGrowth<PipelineData>("/pipeline");
  const [view, setView] = useState<"board" | "table">("board");
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  if (!data) return <Loading error={error} onRetry={reload} />;
  const items = data.items.filter((d) =>
    `${d.company} ${d.email} ${d.contact_name}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  );

  const move = (id: string, stage: string) => {
    if (data.items.find((d) => d.id === id)?.stage === stage) return;
    const body = stageChange(stage);
    if (body) void send(`/opportunities/${id}`, "PATCH", body);
  };

  return (
    <div className="space-y-4">
      <Feedback error={actionError ?? error} />
      {open && (
        <DealPanel
          key={open}
          id={open}
          stages={data.stages}
          services={data.services}
          onClose={() => setOpen(null)}
          onChanged={reload}
        />
      )}
      <div className="flex flex-wrap items-center gap-2">
        <Input
          aria-label="Search opportunities"
          placeholder="Search"
          className="!w-64"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Button
          variant={view === "board" ? "primary" : "secondary"}
          onClick={() => setView("board")}
        >
          Board
        </Button>
        <Button
          variant={view === "table" ? "primary" : "secondary"}
          onClick={() => setView("table")}
        >
          Table
        </Button>
      </div>

      {data.items.length === 0 ? (
        <Empty>
          No opportunities yet. A lead appears here once you write to them or
          they answer.
        </Empty>
      ) : view === "board" ? (
        <div className="flex gap-3 overflow-x-auto pb-3">
          {data.stages.map((stage) => {
            const cards = items.filter((d) => d.stage === stage);
            return (
              <section
                key={stage}
                aria-label={words(stage)}
                className="w-56 shrink-0 rounded-lg bg-slate-100 p-2"
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) =>
                  move(e.dataTransfer.getData("text/plain"), stage)
                }
              >
                <h2 className="mb-2 text-xs font-semibold uppercase text-slate-600">
                  {words(stage)} ({cards.length})
                </h2>
                <ul className="space-y-2">
                  {cards.map((d) => (
                    <li
                      key={d.id}
                      draggable
                      onDragStart={(e) =>
                        e.dataTransfer.setData("text/plain", d.id)
                      }
                      className="rounded-md border border-slate-200 bg-white p-2 text-sm"
                    >
                      <button
                        className="text-left font-medium text-brand-700"
                        onClick={() => setOpen(d.id)}
                      >
                        {d.company}
                      </button>
                      <p className="text-xs text-slate-500">
                        {d.value_inr ? inr(d.value_inr) : d.email}
                      </p>
                      <p className="mt-1 text-xs">{d.next_action}</p>
                      <Select
                        aria-label={`Stage of ${d.company}`}
                        className="mt-2 !py-1 text-xs"
                        value={d.stage}
                        disabled={busy}
                        onChange={(e) => move(d.id, e.target.value)}
                      >
                        {data.stages.map((s) => (
                          <option key={s} value={s}>
                            {words(s)}
                          </option>
                        ))}
                      </Select>
                    </li>
                  ))}
                </ul>
              </section>
            );
          })}
        </div>
      ) : (
        <Section title="Opportunities">
          <Table
            head={[
              "Business",
              "Stage",
              "Value",
              "Expected close",
              "Next action",
              "Last activity",
            ]}
          >
            {items.map((d) => (
              <tr key={d.id}>
                <td className="py-2 pr-4">
                  <button
                    className="text-left font-medium text-brand-700"
                    onClick={() => setOpen(d.id)}
                  >
                    {d.company}
                  </button>
                </td>
                <td className="py-2 pr-4">
                  <Status value={d.stage} />
                </td>
                <td className="py-2 pr-4">{inr(d.value_inr)}</td>
                <td className="py-2 pr-4">{d.expected_close ?? "—"}</td>
                <td className="py-2 pr-4">{d.next_action}</td>
                <td className="py-2 pr-4 text-xs">
                  {when(d.last_activity_at)}
                </td>
              </tr>
            ))}
          </Table>
        </Section>
      )}
    </div>
  );
}

function DealPanel({
  id,
  stages,
  services,
  onClose,
  onChanged,
}: {
  id: string;
  stages: string[];
  services: PipelineData["services"];
  onClose: () => void;
  onChanged: () => void;
}) {
  const { data, error, actionError, notice, busy, reload, send } =
    useGrowth<DealDetail>(`/opportunities/${id}`);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [picked, setPicked] = useState<string[]>([]);
  const [discount, setDiscount] = useState(0);
  if (!data) return <Loading error={error} onRetry={reload} />;
  const deal = data.opportunity;
  const value = (name: string, stored: unknown) =>
    edits[name] ?? String(stored ?? "");
  const edit = (name: string, v: string) => setEdits({ ...edits, [name]: v });

  const save = async () => {
    const body: Record<string, unknown> = {};
    const requirements: Record<string, string> = {};
    for (const [name, v] of Object.entries(edits)) {
      if (["budget", "authority", "need", "timeline"].includes(name))
        requirements[name] = v;
      else if (name === "value_inr" || name === "mrr_inr")
        body[name] = v ? Math.round(Number(v)) : undefined;
      else if (name === "demo_at")
        body[name] = v ? fromIndiaInput(v) : undefined;
      else body[name] = v || undefined;
    }
    if (Object.keys(requirements).length) body.requirements = requirements;
    if (await send(`/opportunities/${id}`, "PATCH", body, "Saved.")) {
      setEdits({});
      onChanged();
    }
  };
  const move = async (stage: string) => {
    const body = stageChange(stage);
    if (body && (await send(`/opportunities/${id}`, "PATCH", body)))
      onChanged();
  };
  const make = async (kind: string) => {
    if (
      await send(`/opportunities/${id}/documents`, "POST", {
        kind,
        services: picked,
        discount_pct: discount,
      })
    ) {
      onChanged();
    }
  };

  return (
    <Section
      title={data.company?.name || data.lead.email}
      actions={
        <Button variant="ghost" onClick={onClose}>
          Close
        </Button>
      }
    >
      <Feedback error={actionError} notice={notice} />
      <p className="mb-3 text-sm text-slate-600">
        {data.lead.email} · {data.suggested_plan}
      </p>
      <div className="grid gap-3 md:grid-cols-3">
        <FormField label="Stage">
          <Select
            value={deal.stage}
            disabled={busy}
            onChange={(e) => void move(e.target.value)}
          >
            {stages.map((s) => (
              <option key={s} value={s}>
                {words(s)}
              </option>
            ))}
          </Select>
        </FormField>
        <FormField label="Deal value (₹)">
          <Input
            type="number"
            min={0}
            value={value("value_inr", deal.value_inr)}
            onChange={(e) => edit("value_inr", e.target.value)}
          />
        </FormField>
        <FormField label="Monthly recurring (₹)">
          <Input
            type="number"
            min={0}
            value={value("mrr_inr", deal.mrr_inr)}
            onChange={(e) => edit("mrr_inr", e.target.value)}
          />
        </FormField>
        <FormField label="Expected close">
          <Input
            type="date"
            value={value("expected_close", deal.expected_close)}
            onChange={(e) => edit("expected_close", e.target.value)}
          />
        </FormField>
        <FormField label="Next action">
          <Input
            value={value("next_action", deal.next_action)}
            onChange={(e) => edit("next_action", e.target.value)}
          />
        </FormField>
        <FormField label="Demonstration (India time)">
          <Input
            type="datetime-local"
            value={edits.demo_at ?? ""}
            onChange={(e) => edit("demo_at", e.target.value)}
          />
        </FormField>
        {(["budget", "authority", "need", "timeline"] as const).map((name) => (
          <FormField
            key={name}
            label={name.charAt(0).toUpperCase() + name.slice(1)}
          >
            <Input
              value={value(name, deal.requirements[name])}
              onChange={(e) => edit(name, e.target.value)}
            />
          </FormField>
        ))}
        {(deal.stage === "closed_lost" || deal.lost_reason) && (
          <FormField label="Why it was lost">
            <Input
              value={value("lost_reason", deal.lost_reason)}
              onChange={(e) => edit("lost_reason", e.target.value)}
            />
          </FormField>
        )}
      </div>
      {deal.demo_at && (
        <p className="mt-2 text-sm">
          Demonstration: {when(deal.demo_at)}
          {deal.demo_event === "created" && " · in your calendar"}
          {deal.demo_event === "pending" &&
            " · invite will be sent by the Gmail connector"}
          {deal.demo_event === "failed" && " · the calendar invite failed"}
          {deal.demo_event === "" && " · invite waiting for your approval"}
        </p>
      )}
      <div className="mt-3">
        <Button
          disabled={busy || Object.keys(edits).length === 0}
          onClick={() => void save()}
        >
          Save changes
        </Button>
      </div>

      <h3 className="mb-2 mt-5 text-sm font-semibold">Documents</h3>
      {services.length === 0 ? (
        <p className="text-sm text-slate-500">
          No service is published with a price. Set them under Service prices to
          make proposals.
        </p>
      ) : (
        <div className="flex flex-wrap gap-3 text-sm">
          {services.map((s) => (
            <label key={s.slug} className="flex items-center gap-1">
              <input
                type="checkbox"
                checked={picked.includes(s.slug)}
                onChange={(e) =>
                  setPicked(
                    e.target.checked
                      ? [...picked, s.slug]
                      : picked.filter((x) => x !== s.slug),
                  )
                }
              />
              {s.name} (
              {s.starting_price_inr
                ? `from ${inr(s.starting_price_inr)}`
                : "no price"}
              )
            </label>
          ))}
        </div>
      )}
      <div className="mt-2 flex flex-wrap items-end gap-2">
        <Button
          variant="secondary"
          disabled={busy}
          onClick={() => void make("agenda")}
        >
          Demo agenda
        </Button>
        <Button
          variant="secondary"
          disabled={busy || !picked.length}
          onClick={() => void make("proposal")}
        >
          Proposal
        </Button>
        <Button
          variant="secondary"
          disabled={busy || !picked.length}
          onClick={() => void make("quotation")}
        >
          Quotation
        </Button>
        <label className="flex items-center gap-2 text-sm">
          Discount %
          <Input
            type="number"
            min={0}
            max={50}
            className="!w-20"
            value={discount}
            onChange={(e) =>
              setDiscount(Math.round(Number(e.target.value)) || 0)
            }
          />
        </label>
      </div>
      {data.documents.map((d) => (
        <Document
          key={d.id}
          document={d}
          busy={busy}
          onSend={() =>
            window.confirm(`Email "${d.title}" to ${data.lead.email}?`) &&
            void send(
              `/documents/${d.id}/send`,
              "POST",
              undefined,
              "Queued for sending.",
            ).then((ok) => ok && onChanged())
          }
        />
      ))}

      <h3 className="mb-1 mt-5 text-sm font-semibold">Communication</h3>
      {data.messages.map((m) => (
        <details key={m.id} className="border-t border-slate-100 py-1 text-sm">
          <summary className="cursor-pointer">
            {m.direction === "inbound" ? "Them" : "You"}:{" "}
            {m.subject || "(no subject)"} ·{" "}
            <Status value={m.category ?? m.status} />
          </summary>
          <p className="whitespace-pre-wrap py-1 text-slate-700">
            {m.body || "(text not stored)"}
          </p>
        </details>
      ))}
      {data.messages.length === 0 && (
        <p className="text-sm text-slate-500">No emails yet.</p>
      )}
    </Section>
  );
}

function Document({
  document: d,
  busy,
  onSend,
}: {
  document: SalesDocument;
  busy: boolean;
  onSend: () => void;
}) {
  return (
    <details className="mt-2 rounded-md border border-slate-200 p-2 text-sm">
      <summary className="cursor-pointer">
        {d.title} · <Status value={d.status} />
        {d.amount_inr !== null && ` · ${inr(d.amount_inr)}`}
      </summary>
      <textarea
        readOnly
        rows={12}
        aria-label={d.title}
        className={`${textareaClass} mt-2`}
        value={d.body}
      />
      {d.status === "approved" && d.kind !== "agenda" && (
        <Button className="mt-2" disabled={busy} onClick={onSend}>
          Send to the prospect
        </Button>
      )}
      {d.status === "pending_approval" && (
        <p className="mt-1 text-amber-700">Approve it in Approvals first.</p>
      )}
    </details>
  );
}
