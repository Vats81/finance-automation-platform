"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { Message, OutreachData, Template } from "@/lib/api/growth";
import {
  Empty,
  Feedback,
  Loading,
  Section,
  Status,
  Table,
  fromIndiaInput,
  textareaClass,
  useGrowth,
  when,
  words,
} from "../ui";

const UNSENT = ["draft", "pending_approval", "approved"];
const TYPES: Record<string, string> = {
  "": "All leads",
  firm: "Accounting firms",
  shop: "Shops",
  services: "Services prospects",
};

type Send = ReturnType<typeof useGrowth<OutreachData>>["send"];

export default function OutreachPage() {
  const { data, error, actionError, notice, busy, reload, send } =
    useGrowth<OutreachData>("/outreach");
  const [filter, setFilter] = useState("");
  const [campaign, setCampaign] = useState({ name: "", segment: "" });
  const [address, setAddress] = useState("");
  const [editing, setEditing] = useState<Template | null>(null);
  if (!data) return <Loading error={error} onRetry={reload} />;
  const shown = data.messages.filter((m) => !filter || m.status === filter);
  const waiting = data.counts.pending_approval ?? 0;

  return (
    <div className="space-y-4">
      <Feedback error={actionError ?? error} notice={notice} />
      <p className="text-sm text-slate-600">
        Sending mode, schedule and limits are set on the{" "}
        <Link
          href="/admin/growth/agents/outreach"
          className="text-brand-700 underline"
        >
          Outreach Agent
        </Link>{" "}
        and in{" "}
        <Link
          href="/admin/growth/settings"
          className="text-brand-700 underline"
        >
          Settings
        </Link>
        . &quot;Sent&quot; means your mailbox accepted it; Gmail does not report
        delivery.
      </p>

      <Section
        title="Emails"
        actions={
          <div className="flex items-center gap-2">
            {waiting > 0 && (
              <Button
                disabled={busy}
                onClick={() =>
                  window.confirm(
                    `Approve all ${waiting} campaign emails for sending?`,
                  ) &&
                  void send("/approve-emails", "POST", undefined, "Approved.")
                }
              >
                Approve all {waiting}
              </Button>
            )}
            <Select
              aria-label="Filter emails"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
            >
              <option value="">All</option>
              {Object.entries(data.counts).map(([status, n]) => (
                <option key={status} value={status}>
                  {words(status)} ({n})
                </option>
              ))}
              <option value="received">replies received</option>
            </Select>
          </div>
        }
      >
        {shown.length === 0 ? (
          <Empty>
            No emails yet. The Outreach Agent writes them for qualified leads.
          </Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {shown.map((m) => (
              <MessageRow key={m.id} message={m} busy={busy} send={send} />
            ))}
          </ul>
        )}
      </Section>

      <Section title="Campaigns">
        {data.campaigns.length === 0 ? (
          <Empty>
            A campaign groups emails so you can see replies, and pause one type
            of lead.
          </Empty>
        ) : (
          <Table head={["Name", "Leads", "Sent", "Replies", "Status", ""]}>
            {data.campaigns.map((c) => (
              <tr key={c.id}>
                <td className="py-2 pr-4">{c.name}</td>
                <td className="py-2 pr-4">{TYPES[c.segment]}</td>
                <td className="py-2 pr-4">{c.sent}</td>
                <td className="py-2 pr-4">{c.replies}</td>
                <td className="py-2 pr-4">
                  <Status value={c.status} />
                </td>
                <td className="py-2">
                  <Button
                    variant="ghost"
                    disabled={busy}
                    onClick={() =>
                      void send(`/campaigns/${c.id}`, "PUT", {
                        name: c.name,
                        segment: c.segment,
                        status: c.status === "active" ? "paused" : "active",
                      })
                    }
                  >
                    {c.status === "active" ? "Pause" : "Resume"}
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <FormField label="New campaign">
            <Input
              value={campaign.name}
              onChange={(e) =>
                setCampaign({ ...campaign, name: e.target.value })
              }
            />
          </FormField>
          <FormField label="For">
            <Select
              value={campaign.segment}
              onChange={(e) =>
                setCampaign({ ...campaign, segment: e.target.value })
              }
            >
              {Object.entries(TYPES).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </FormField>
          <Button
            variant="secondary"
            disabled={busy || !campaign.name.trim()}
            onClick={() =>
              void send("/campaigns", "POST", campaign).then(
                (ok) => ok && setCampaign({ name: "", segment: "" }),
              )
            }
          >
            Create
          </Button>
        </div>
      </Section>

      <Section
        title="Email templates"
        actions={
          <Button
            variant="secondary"
            onClick={() =>
              setEditing({
                id: "",
                segment: "services",
                step: 0,
                name: "",
                subject: "",
                body: "",
                active: true,
              })
            }
          >
            New variation
          </Button>
        }
      >
        <p className="mb-2 text-xs text-slate-500">
          {"{name}"} is the business, {"{sender}"} your sender name,{" "}
          {"{opening}"} the personalised line and {"{subject}"} the first
          email&apos;s subject. An unsubscribe link is added to every email.
          With several active versions of the same email, leads are split
          between them.
        </p>
        {editing && (
          <TemplateForm
            key={editing.id || "new"}
            template={editing}
            busy={busy}
            onCancel={() => setEditing(null)}
            onSave={(t) =>
              void send(
                t.id ? `/templates/${t.id}` : "/templates",
                t.id ? "PUT" : "POST",
                {
                  segment: t.segment,
                  step: t.step,
                  name: t.name,
                  subject: t.subject,
                  body: t.body,
                  active: t.active,
                },
              ).then((ok) => ok && setEditing(null))
            }
          />
        )}
        <Table head={["For", "Email", "Subject", "In use", ""]}>
          {data.templates.map((t) => (
            <tr key={t.id}>
              <td className="py-2 pr-4">{TYPES[t.segment]}</td>
              <td className="py-2 pr-4">
                {t.step === 0 ? "First" : `Follow-up ${t.step}`}
              </td>
              <td className="py-2 pr-4">{t.subject}</td>
              <td className="py-2 pr-4">{t.active ? "Yes" : "No"}</td>
              <td className="py-2">
                <Button variant="ghost" onClick={() => setEditing(t)}>
                  Edit
                </Button>
              </td>
            </tr>
          ))}
        </Table>
      </Section>

      <Section title="Do-not-contact list">
        <div className="mb-3 flex flex-wrap items-end gap-2">
          <FormField label="Email address, or @domain for a whole company">
            <Input
              value={address}
              onChange={(e) => setAddress(e.target.value)}
            />
          </FormField>
          <Button
            variant="secondary"
            disabled={busy || !address.includes("@")}
            onClick={() =>
              void send("/suppressions", "POST", { value: address }).then(
                (ok) => ok && setAddress(""),
              )
            }
          >
            Add
          </Button>
        </div>
        {data.suppressions.length === 0 ? (
          <Empty>Nobody is blocked.</Empty>
        ) : (
          <Table head={["Address", "Why", ""]}>
            {data.suppressions.map((s) => (
              <tr key={s.id}>
                <td className="py-2 pr-4">{s.value}</td>
                <td className="py-2 pr-4">{s.reason}</td>
                <td className="py-2">
                  <Button
                    variant="ghost"
                    onClick={() => void send(`/suppressions/${s.id}`, "DELETE")}
                  >
                    Remove
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Section>
    </div>
  );
}

function MessageRow({
  message: m,
  busy,
  send,
}: {
  message: Message;
  busy: boolean;
  send: Send;
}) {
  const [body, setBody] = useState(m.body);
  const [at, setAt] = useState("");
  const editable = UNSENT.includes(m.status);
  const change = (action: string) =>
    void send(`/messages/${m.id}`, "PATCH", {
      action,
      body: body === m.body ? undefined : body,
      send_at: action === "schedule" ? fromIndiaInput(at) : undefined,
    });
  return (
    <li className="py-2">
      <details>
        <summary className="flex cursor-pointer flex-wrap items-center gap-2 text-sm">
          <Status value={m.category ?? m.status} />
          <span className="font-medium">{m.email}</span>
          <span className="text-slate-600">{m.subject}</span>
          <span className="text-xs text-slate-400">
            {m.sent_at
              ? `sent ${when(m.sent_at)}`
              : m.scheduled_for
                ? `for ${when(m.scheduled_for)}`
                : when(m.created_at)}
          </span>
        </summary>
        <div className="mt-2 space-y-2">
          {m.error && <p className="text-sm text-red-600">{m.error}</p>}
          {editable ? (
            <>
              <textarea
                rows={9}
                aria-label="Email text"
                className={textareaClass}
                value={body}
                onChange={(e) => setBody(e.target.value)}
              />
              <div className="flex flex-wrap items-center gap-2">
                <Button disabled={busy} onClick={() => change("approve")}>
                  Approve
                </Button>
                <Input
                  type="datetime-local"
                  aria-label="Send at (India time)"
                  className="!w-56"
                  value={at}
                  onChange={(e) => setAt(e.target.value)}
                />
                <Button
                  variant="secondary"
                  disabled={busy || !at}
                  onClick={() => change("schedule")}
                >
                  Approve for this time
                </Button>
                <Button
                  variant="ghost"
                  disabled={busy}
                  onClick={() => change("cancel")}
                >
                  Cancel email
                </Button>
              </div>
            </>
          ) : (
            <p className="whitespace-pre-wrap text-sm text-slate-700">
              {m.body || "(text not stored)"}
            </p>
          )}
        </div>
      </details>
    </li>
  );
}

function TemplateForm({
  template,
  busy,
  onSave,
  onCancel,
}: {
  template: Template;
  busy: boolean;
  onSave: (t: Template) => void;
  onCancel: () => void;
}) {
  const [t, setT] = useState(template);
  return (
    <div className="mb-4 space-y-3 rounded-md border border-slate-200 p-3">
      <div className="grid gap-3 md:grid-cols-3">
        <FormField label="For">
          <Select
            value={t.segment}
            onChange={(e) => setT({ ...t, segment: e.target.value })}
          >
            <option value="firm">Accounting firms</option>
            <option value="shop">Shops</option>
            <option value="services">Services prospects</option>
          </Select>
        </FormField>
        <FormField label="Which email">
          <Select
            value={t.step}
            onChange={(e) => setT({ ...t, step: Number(e.target.value) })}
          >
            <option value={0}>First</option>
            <option value={1}>Follow-up 1</option>
            <option value={2}>Follow-up 2</option>
          </Select>
        </FormField>
        <FormField label="Name">
          <Input
            value={t.name}
            onChange={(e) => setT({ ...t, name: e.target.value })}
          />
        </FormField>
      </div>
      <FormField label="Subject">
        <Input
          value={t.subject}
          onChange={(e) => setT({ ...t, subject: e.target.value })}
        />
      </FormField>
      <FormField label="Text">
        <textarea
          rows={9}
          className={textareaClass}
          value={t.body}
          onChange={(e) => setT({ ...t, body: e.target.value })}
        />
      </FormField>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={t.active}
          onChange={(e) => setT({ ...t, active: e.target.checked })}
        />
        In use
      </label>
      <div className="flex gap-2">
        <Button
          disabled={busy || !t.subject.trim() || !t.body.trim()}
          onClick={() => onSave(t)}
        >
          Save template
        </Button>
        <Button variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
    </div>
  );
}
