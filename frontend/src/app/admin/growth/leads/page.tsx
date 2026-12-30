"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { Lead, LeadDetail } from "@/lib/api/growth";
import {
  Empty,
  Feedback,
  Loading,
  SafeLink,
  Section,
  Status,
  Table,
  textareaClass,
  useGrowth,
  when,
  words,
} from "../ui";

const STATUSES = [
  "new",
  "qualified",
  "contacted",
  "replied",
  "interested",
  "later",
  "not_interested",
  "customer",
  "opted_out",
  "bounced",
];

const EMAIL_STATUS: Record<string, string> = {
  published_on_website: "Published on their website, delivery not tested",
  imported_unverified: "Imported, not verified",
  bounced: "Bounced",
};

export default function LeadsPage() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [segment, setSegment] = useState("");
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const query = new URLSearchParams({
    q,
    status,
    segment,
    offset: String(offset),
  });
  const { data, error, actionError, notice, busy, reload, send } = useGrowth<{
    total: number;
    items: Lead[];
  }>(`/leads?${query}`);

  return (
    <div className="space-y-4">
      <Feedback error={actionError} notice={notice} />
      <Import
        busy={busy}
        onImport={async (body) => {
          const done = await send<Record<string, number>>(
            "/leads/import",
            "POST",
            body,
          );
          if (!done) return "";
          const r = done.result;
          return `Added ${r.added} (${r.qualified} qualified). ${r.duplicates_or_suppressed} already known or blocked, ${r.ignored} lines without a usable email.`;
        }}
      />

      {open && (
        <LeadPanel id={open} onClose={() => setOpen(null)} onChanged={reload} />
      )}

      <Section title={data ? `Leads (${data.total})` : "Leads"}>
        <div className="mb-3 grid gap-2 md:grid-cols-[1fr_12rem_12rem]">
          <Input
            aria-label="Search leads"
            placeholder="Search name, email or city"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setOffset(0);
            }}
          />
          <Select
            aria-label="Filter by status"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {words(s)}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by type"
            value={segment}
            onChange={(e) => {
              setSegment(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All types</option>
            <option value="firm">Accounting firms</option>
            <option value="shop">Shops</option>
            <option value="services">Services prospects</option>
          </Select>
        </div>
        {!data ? (
          <Loading error={error} onRetry={reload} />
        ) : data.items.length === 0 ? (
          <Empty>
            No leads match. Import a list above, or turn on the Lead Generation
            Agent.
          </Empty>
        ) : (
          <>
            <Table
              head={["Business", "Email", "Type", "Score", "Status", "Added"]}
            >
              {data.items.map((lead) => (
                <tr key={lead.id} className="hover:bg-slate-50">
                  <td className="py-2 pr-4">
                    <button
                      className="text-left font-medium text-brand-700"
                      onClick={() => setOpen(lead.id)}
                    >
                      {lead.company || lead.email}
                    </button>
                    <div className="text-xs text-slate-500">
                      {lead.location}
                    </div>
                  </td>
                  <td className="py-2 pr-4">{lead.email}</td>
                  <td className="py-2 pr-4">{lead.segment}</td>
                  <td className="py-2 pr-4 tabular-nums">{lead.score}</td>
                  <td className="py-2 pr-4">
                    <Status value={lead.status} />
                  </td>
                  <td className="py-2 pr-4 text-xs">{when(lead.created_at)}</td>
                </tr>
              ))}
            </Table>
            {data.total > 100 && (
              <div className="mt-3 flex items-center justify-between text-sm">
                <Button
                  variant="secondary"
                  disabled={!offset}
                  onClick={() => setOffset(Math.max(0, offset - 100))}
                >
                  Previous
                </Button>
                <span>
                  {offset + 1}–{offset + data.items.length} of {data.total}
                </span>
                <Button
                  variant="secondary"
                  disabled={offset + 100 >= data.total}
                  onClick={() => setOffset(offset + 100)}
                >
                  Next
                </Button>
              </div>
            )}
          </>
        )}
      </Section>
    </div>
  );
}

function Import({
  busy,
  onImport,
}: {
  busy: boolean;
  onImport: (body: Record<string, string>) => Promise<string>;
}) {
  const [text, setText] = useState("");
  const [excel, setExcel] = useState("");
  const [fileName, setFileName] = useState("");
  const [segment, setSegment] = useState("services");
  const [result, setResult] = useState("");

  const readFile = async (file: File | undefined) => {
    setExcel("");
    setFileName(file?.name ?? "");
    if (!file) return;
    if (file.name.toLowerCase().endsWith(".xlsx")) {
      const bytes = new Uint8Array(await file.arrayBuffer());
      let binary = "";
      for (let i = 0; i < bytes.length; i += 0x8000) {
        binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
      }
      setExcel(window.btoa(binary));
    } else {
      setText(await file.text());
    }
  };

  const submit = async () => {
    const message = await onImport(
      excel
        ? { xlsx_base64: excel, default_segment: segment }
        : { text, default_segment: segment },
    );
    setResult(message);
    if (message) {
      setText("");
      setExcel("");
      setFileName("");
    }
  };

  return (
    <Section title="Import leads">
      <details>
        <summary className="cursor-pointer text-sm text-brand-700">
          From a CSV or Excel file, or pasted lines
        </summary>
        <div className="mt-3 space-y-3">
          <p className="text-xs text-slate-500">
            A file needs an Email column; Company, City, Website, Type and Notes
            are used if present. Pasted lines can be: type | business | email |
            note.
          </p>
          <input
            type="file"
            accept=".csv,.txt,.xlsx"
            aria-label="Choose a CSV or Excel file"
            className="text-sm"
            onChange={(e) => void readFile(e.target.files?.[0])}
          />
          {excel ? (
            <p className="text-sm">Ready to import {fileName}.</p>
          ) : (
            <textarea
              rows={5}
              aria-label="Lines to import"
              className={textareaClass}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          )}
          <div className="flex flex-wrap items-end gap-3">
            <FormField label="Type, when a line does not say">
              <Select
                value={segment}
                onChange={(e) => setSegment(e.target.value)}
              >
                <option value="firm">Accounting firm</option>
                <option value="shop">Shop</option>
                <option value="services">Services prospect</option>
              </Select>
            </FormField>
            <Button
              disabled={busy || (!text.trim() && !excel)}
              onClick={() => void submit()}
            >
              Import
            </Button>
          </div>
          {result && <p className="text-sm text-emerald-700">{result}</p>}
        </div>
      </details>
    </Section>
  );
}

function LeadPanel({
  id,
  onClose,
  onChanged,
}: {
  id: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const { data, error, actionError, busy, reload, send } =
    useGrowth<LeadDetail>(`/leads/${id}`);
  if (!data) return <Loading error={error} onRetry={reload} />;
  const lead = data.lead;

  const mark = async (status: string) => {
    if (
      status === "opted_out" &&
      !window.confirm("Never write to this address again?")
    )
      return;
    if (await send(`/leads/${id}`, "PATCH", { status })) onChanged();
  };
  const remove = async () => {
    if (
      !window.confirm(
        `Delete ${lead.email} and its history? This cannot be undone.`,
      )
    )
      return;
    // the record is gone afterwards, so close rather than reload it
    if (await send(`/leads/${id}`, "DELETE")) {
      onClose();
      onChanged();
    }
  };

  return (
    <Section
      title={data.company?.name || lead.email}
      actions={
        <Button variant="ghost" onClick={onClose}>
          Close
        </Button>
      }
    >
      <Feedback error={actionError} />
      <dl className="grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[9rem_1fr]">
        <dt className="text-slate-500">Email</dt>
        <dd>
          {lead.email}{" "}
          <span className="text-xs text-slate-500">
            ({EMAIL_STATUS[lead.email_status] ?? words(lead.email_status)})
          </span>
        </dd>
        <dt className="text-slate-500">Contact</dt>
        <dd>
          {[lead.contact_name, lead.role].filter(Boolean).join(", ") || "—"}
        </dd>
        <dt className="text-slate-500">Website</dt>
        <dd>
          <SafeLink url={data.company?.website} />
        </dd>
        <dt className="text-slate-500">Place</dt>
        <dd>{data.company?.location || "—"}</dd>
        <dt className="text-slate-500">Industry, size</dt>
        <dd>
          {[data.company?.industry, data.company?.size]
            .filter(Boolean)
            .join(", ") || "Not stated"}
        </dd>
        <dt className="text-slate-500">Score</dt>
        <dd>
          {lead.score} of 100: {lead.score_reasons.join("; ")}
        </dd>
        <dt className="text-slate-500">Likely needs</dt>
        <dd>{lead.pain_points.join(", ") || "—"}</dd>
        <dt className="text-slate-500">Notes</dt>
        <dd>{lead.context || "—"}</dd>
        <dt className="text-slate-500">Sources</dt>
        <dd className="space-x-2">
          {lead.source_urls.length
            ? lead.source_urls.map((u) => <SafeLink key={u} url={u} />)
            : words(lead.source)}
        </dd>
      </dl>

      <div className="my-3 flex flex-wrap gap-2">
        <Status value={lead.status} />
        {lead.status !== "opted_out" && (
          <>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() => void mark("interested")}
            >
              Mark interested
            </Button>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() => void mark("not_interested")}
            >
              Not interested
            </Button>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() => void mark("opted_out")}
            >
              Do not contact
            </Button>
          </>
        )}
        <Button variant="danger" disabled={busy} onClick={() => void remove()}>
          Delete
        </Button>
      </div>

      <h3 className="mb-1 text-sm font-semibold">Emails</h3>
      {data.messages.length === 0 && (
        <p className="text-sm text-slate-500">None yet.</p>
      )}
      {data.messages.map((m) => (
        <details key={m.id} className="border-t border-slate-100 py-2 text-sm">
          <summary className="cursor-pointer">
            {m.direction === "inbound" ? "Reply: " : ""}
            {m.subject || "(no subject)"} ·{" "}
            <Status value={m.category ?? m.status} /> ·{" "}
            {when(m.sent_at ?? m.created_at)}
          </summary>
          <p className="mt-2 whitespace-pre-wrap text-slate-700">
            {m.body || "(text not stored)"}
          </p>
        </details>
      ))}
      <h3 className="mb-1 mt-3 text-sm font-semibold">History</h3>
      <ul className="text-xs text-slate-600">
        {data.history.map((h) => (
          <li key={h.id}>
            {when(h.created_at)} · {words(h.kind)} ({h.actor}) {h.detail}
          </li>
        ))}
        {data.history.length === 0 && <li>Nothing recorded yet.</li>}
      </ul>
    </Section>
  );
}
