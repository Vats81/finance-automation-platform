"use client";

import { FormEvent, useState } from "react";
import { useAction, useLoad } from "@/app/admin/useLoad";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormField } from "@/components/ui/FormField";
import { InlineError } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Spinner } from "@/components/ui/Spinner";
import {
  deleteProspect,
  getOutreach,
  importProspects,
  OutreachEmail,
  OutreachSettings,
  previewOutreach,
  Prospect,
  saveOutreachSettings,
  Segment,
  setProspectStatus,
} from "@/lib/api/outreach";

const SEGMENTS: Record<Segment, string> = {
  firm: "Accounting firm",
  shop: "Shop",
  services: "Automation services",
};

const STATUSES: Record<string, string> = {
  new: "Waiting",
  sending: "Unconfirmed",
  sent: "Sent",
  followed_up: "Followed up",
  replied: "Replied",
  opted_out: "Opted out",
  failed: "Failed",
  skipped: "Already written",
};

const PAGE = 50;
const AREA = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

type Run = ReturnType<typeof useAction>["run"];
type Token = () => string | null;

function SettingsCard({
  saved,
  aiReady,
  run,
  busy,
  token,
}: {
  saved: OutreachSettings;
  aiReady: boolean;
  run: Run;
  busy: boolean;
  token: Token;
}) {
  const [settings, setSettings] = useState(saved);
  const [segment, setSegment] = useState<Segment>("services");
  const template = settings.templates[segment];
  const set = (change: Partial<OutreachSettings>) =>
    setSettings({ ...settings, ...change });
  const setTemplate = (change: Partial<typeof template>) =>
    set({
      templates: {
        ...settings.templates,
        [segment]: { ...template, ...change },
      },
    });

  function save(event: FormEvent) {
    event.preventDefault();
    void run(() => saveOutreachSettings(token(), settings));
  }

  return (
    <Card className="p-4">
      <form onSubmit={save} className="space-y-4">
        <label className="flex items-center gap-2 text-sm font-semibold">
          <input
            type="checkbox"
            checked={settings.enabled}
            onChange={(e) => set({ enabled: e.target.checked })}
          />
          Agent is on (writes to people on weekdays)
        </label>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <FormField label="Emails per day (1–50)">
            <Input
              type="number"
              required
              min={1}
              max={50}
              value={settings.daily_limit}
              onChange={(e) => set({ daily_limit: Number(e.target.value) })}
            />
          </FormField>
          <FormField label="Follow up after days (0 = never)">
            <Input
              type="number"
              required
              min={0}
              max={30}
              value={settings.follow_up_days}
              onChange={(e) => set({ follow_up_days: Number(e.target.value) })}
            />
          </FormField>
          <FormField label="Signed by">
            <Input
              required
              maxLength={100}
              value={settings.sender_name}
              onChange={(e) => set({ sender_name: e.target.value })}
            />
          </FormField>
        </div>
        <label className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            className="mt-1"
            checked={settings.use_ai}
            disabled={!aiReady}
            onChange={(e) => set({ use_ai: e.target.checked })}
          />
          <span>
            Let AI write one opening line from each prospect&apos;s note.
            <span className="block text-slate-500">
              {aiReady
                ? "Read the first sent emails to check the lines. A paid AI provider charges for each one."
                : "No AI provider is set up on the server, so emails go without an opening line."}
            </span>
          </span>
        </label>

        <fieldset className="space-y-3 border-t border-slate-200 pt-4">
          <FormField label="Wording for">
            <Select
              value={segment}
              onChange={(e) => setSegment(e.target.value as Segment)}
            >
              {Object.entries(SEGMENTS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label="Subject">
            <Input
              required
              maxLength={200}
              value={template.subject}
              onChange={(e) => setTemplate({ subject: e.target.value })}
            />
          </FormField>
          <FormField label="Message">
            <textarea
              className={AREA}
              required
              maxLength={5000}
              rows={12}
              value={template.body}
              onChange={(e) => setTemplate({ body: e.target.value })}
            />
          </FormField>
          <p className="text-xs text-slate-500">
            {"{name}"} is the business, {"{opening}"} the AI line, {"{sender}"}{" "}
            your name. A link to stop the emails is always added at the end.
          </p>
        </fieldset>
        <Button type="submit" disabled={busy}>
          Save settings
        </Button>
      </form>
    </Card>
  );
}

function ImportCard({
  run,
  busy,
  token,
}: {
  run: Run;
  busy: boolean;
  token: Token;
}) {
  const [text, setText] = useState("");
  const [segment, setSegment] = useState<Segment>("services");
  const [result, setResult] = useState<string | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    setResult(null);
    void run(async () => {
      const r = await importProspects(token(), text, segment);
      setText("");
      setResult(
        `Added ${r.added}. Already listed: ${r.already_listed}. Lines without an email: ${r.ignored}.`,
      );
    });
  }

  return (
    <Card className="p-4">
      <form onSubmit={submit} className="space-y-3">
        <h2 className="text-sm font-semibold">Add prospects</h2>
        <p className="text-sm text-slate-500">
          One per line: <code>email, name, type, note</code>. The type is firm,
          shop or services. Add only business addresses that the business
          publishes itself.
        </p>
        <textarea
          className={AREA}
          aria-label="Prospects, one per line"
          required
          rows={6}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="info@example.in, Rao Traders, services, hiring an MIS executive"
        />
        <div className="flex flex-wrap items-end gap-3">
          <FormField label="Type, when a line has none">
            <Select
              value={segment}
              onChange={(e) => setSegment(e.target.value as Segment)}
            >
              {Object.entries(SEGMENTS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </FormField>
          <Button type="submit" disabled={busy}>
            Add
          </Button>
        </div>
        {result && (
          <p role="status" className="text-sm text-slate-600">
            {result}
          </p>
        )}
      </form>
    </Card>
  );
}

function ProspectRow({
  prospect: p,
  run,
  busy,
  token,
}: {
  prospect: Prospect;
  run: Run;
  busy: boolean;
  token: Token;
}) {
  const closed = p.status === "opted_out";
  return (
    <tr className="border-t border-slate-100 align-top">
      <td className="py-2 pr-3">
        <div className="font-medium">{p.name}</div>
        <div className="break-all text-slate-500">{p.email}</div>
      </td>
      <td className="py-2 pr-3">{SEGMENTS[p.segment]}</td>
      <td className="py-2 pr-3">
        {STATUSES[p.status] ?? p.status}
        {p.last_error && (
          <div className="text-xs text-red-600">{p.last_error}</div>
        )}
      </td>
      <td className="py-2 pr-3 whitespace-nowrap">
        {p.first_sent_at
          ? new Date(p.first_sent_at).toLocaleDateString("en-IN")
          : "—"}
      </td>
      <td className="py-2">
        {!closed && (
          <div className="flex flex-wrap gap-1">
            <Button
              variant="ghost"
              disabled={busy}
              onClick={() =>
                run(() => setProspectStatus(token(), p.id, "replied"))
              }
            >
              Replied
            </Button>
            <Button
              variant="ghost"
              disabled={busy}
              onClick={() =>
                run(() => setProspectStatus(token(), p.id, "opted_out"))
              }
            >
              Opted out
            </Button>
            <Button
              variant="ghost"
              disabled={busy}
              onClick={() => {
                if (window.confirm(`Remove ${p.email} from the list?`))
                  void run(() => deleteProspect(token(), p.id));
              }}
            >
              Remove
            </Button>
          </div>
        )}
      </td>
    </tr>
  );
}

export default function OutreachPage() {
  const { data, error, reload, token } = useLoad(getOutreach);
  const { busy, error: actionError, run } = useAction(reload);
  const [preview, setPreview] = useState<OutreachEmail[] | null>(null);
  const [shown, setShown] = useState(PAGE);

  const count = (status: string) =>
    data?.prospects.filter((p) => p.status === status).length ?? 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="mb-1 text-2xl font-semibold">Outreach agent</h1>
        <p className="text-sm text-slate-500">
          It picks who to write to each weekday, drafts the email and stops when
          someone replies, opts out or bounces. Your own Gmail sends it, through
          the{" "}
          <a className="underline" href="/outreach-connector.gs" download>
            connector script
          </a>
          . The setup steps are at the top of that file.
        </p>
      </div>
      {error && <InlineError message={error} onRetry={reload} />}
      {actionError && <p className="text-sm text-red-600">{actionError}</p>}
      {!data && !error && <Spinner />}
      {data && (
        <>
          {!data.connector_ready && (
            <p
              role="status"
              className="rounded-md bg-amber-50 p-3 text-sm text-amber-900"
            >
              Nothing can be sent yet: set OUTREACH_KEY on the server, then set
              up the connector script.
            </p>
          )}
          <p className="text-sm text-slate-600">
            Today: {data.sent_today} of {data.settings.daily_limit}. Waiting{" "}
            {count("new")}, sent {count("sent") + count("followed_up")}, replied{" "}
            {count("replied")}, opted out {count("opted_out")}, failed{" "}
            {count("failed")}.
          </p>
          <SettingsCard
            saved={data.settings}
            aiReady={data.ai_ready}
            run={run}
            busy={busy}
            token={token}
          />
          <ImportCard run={run} busy={busy} token={token} />

          <Card className="p-4">
            <div className="mb-3 flex items-center justify-between gap-3">
              <h2 className="text-sm font-semibold">Next to be sent</h2>
              <Button
                variant="secondary"
                disabled={busy}
                onClick={() =>
                  run(async () => setPreview(await previewOutreach(token())))
                }
              >
                Preview
              </Button>
            </div>
            {preview?.length === 0 && (
              <p className="text-sm text-slate-500">Nobody is waiting.</p>
            )}
            {preview?.map((email) => (
              <details
                key={email.id}
                className="border-t border-slate-100 py-2 text-sm"
              >
                <summary className="cursor-pointer break-all">
                  {email.to}: {email.subject}
                </summary>
                <pre className="mt-2 whitespace-pre-wrap font-sans text-slate-600">
                  {email.body}
                </pre>
              </details>
            ))}
          </Card>

          <Card className="overflow-x-auto p-4">
            <h2 className="mb-3 text-sm font-semibold">
              Prospects ({data.prospects.length})
            </h2>
            {data.prospects.length === 0 ? (
              <p className="text-sm text-slate-500">
                None yet. Add some above.
              </p>
            ) : (
              <table className="w-full text-left text-sm">
                <thead className="text-slate-500">
                  <tr>
                    <th className="pb-2 pr-3 font-medium">Business</th>
                    <th className="pb-2 pr-3 font-medium">Type</th>
                    <th className="pb-2 pr-3 font-medium">Status</th>
                    <th className="pb-2 pr-3 font-medium">Sent</th>
                    <th className="pb-2 font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {data.prospects.slice(0, shown).map((p) => (
                    <ProspectRow
                      key={p.id}
                      prospect={p}
                      run={run}
                      busy={busy}
                      token={token}
                    />
                  ))}
                </tbody>
              </table>
            )}
            {data.prospects.length > shown && (
              <Button
                variant="secondary"
                className="mt-3"
                onClick={() => setShown(shown + PAGE)}
              >
                Show more
              </Button>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
