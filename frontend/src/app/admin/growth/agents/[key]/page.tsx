"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { Agent, AgentDetail, Schedule } from "@/lib/api/growth";
import {
  Empty,
  Feedback,
  Loading,
  Section,
  Status,
  Table,
  textareaClass,
  useGrowth,
  when,
  words,
} from "../../ui";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export default function AgentPage() {
  const { key } = useParams<{ key: string }>();
  const { data, error, actionError, notice, busy, reload, send } =
    useGrowth<AgentDetail>(`/agents/${key}`);
  if (!data) return <Loading error={error} onRetry={reload} />;
  const a = data.agent;

  const run = async () => {
    if (
      await send(
        `/agents/${key}/run`,
        "POST",
        undefined,
        "Started. Results appear below shortly.",
      )
    ) {
      window.setTimeout(() => void reload(), 5000);
      window.setTimeout(() => void reload(), 20000);
    }
  };

  return (
    <div className="space-y-4">
      <Feedback error={actionError ?? error} notice={notice} />
      <Section
        title={a.name}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Status value={a.status} />
            <Button disabled={busy} onClick={() => void run()}>
              Run now
            </Button>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={() =>
                void send(`/agents/${key}`, "PUT", { enabled: !a.enabled })
              }
            >
              {a.enabled ? "Pause" : "Turn on"}
            </Button>
          </div>
        }
      >
        <p className="text-sm text-slate-600">{a.description}</p>
        <p className="mt-2 text-sm">
          <span className="font-medium">Approval:</span> {a.approval_note}
        </p>
        <dl className="mt-3 grid gap-x-4 gap-y-1 text-sm sm:grid-cols-[10rem_1fr]">
          <dt className="text-slate-500">Tools</dt>
          <dd>{a.tools.join(", ")}</dd>
          <dt className="text-slate-500">Last / next run</dt>
          <dd>
            {when(a.last_run_at)} / {when(a.next_run_at)}
          </dd>
          <dt className="text-slate-500">Last 30 days</dt>
          <dd>
            {a.completed_30d} completed, {a.failed_30d} failed, {a.queued}{" "}
            queued, {a.waiting_approval} waiting
          </dd>
          <dt className="text-slate-500">AI use, 24 hours</dt>
          <dd>
            {data.usage_24h.tokens} tokens, $
            {data.usage_24h.cost_usd.toFixed(4)}
          </dd>
        </dl>
      </Section>

      <Configure
        key={JSON.stringify([
          a.mode,
          a.instructions,
          a.provider,
          a.model,
          a.schedule,
          a.config,
        ])}
        agent={a}
        providers={data.providers}
        models={data.known_models}
        busy={busy}
        onSave={(body) => void send(`/agents/${key}`, "PUT", body, "Saved.")}
      />

      <Section title="Task queue">
        {data.tasks.length === 0 ? (
          <Empty>No tasks yet. Turn the agent on, or press Run now.</Empty>
        ) : (
          <Table head={["Task", "Status", "Created", "Attempts", "Error", ""]}>
            {data.tasks.map((t) => (
              <tr key={t.id}>
                <td className="py-2 pr-4">{words(t.kind)}</td>
                <td className="py-2 pr-4">
                  <Status value={t.status} />
                </td>
                <td className="py-2 pr-4">{when(t.created_at)}</td>
                <td className="py-2 pr-4">{t.attempts}</td>
                <td className="py-2 pr-4 text-red-600">{t.error}</td>
                <td className="py-2">
                  {(t.status === "queued" ||
                    t.status === "waiting_approval") && (
                    <Button
                      variant="ghost"
                      onClick={() => void send(`/tasks/${t.id}/cancel`, "POST")}
                    >
                      Cancel
                    </Button>
                  )}
                  {(t.status === "failed" || t.status === "cancelled") && (
                    <Button
                      variant="ghost"
                      onClick={() => void send(`/tasks/${t.id}/retry`, "POST")}
                    >
                      Retry
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Section>

      <Section title="Execution history">
        {data.executions.length === 0 ? (
          <Empty>It has not run yet.</Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {data.executions.map((e) => (
              <li key={e.id} className="py-2">
                <details>
                  <summary className="flex cursor-pointer flex-wrap items-center gap-2 text-sm">
                    <Status value={e.status} />
                    <span>{when(e.started_at)}</span>
                    <span className="text-slate-600">
                      {e.summary || e.error}
                    </span>
                  </summary>
                  <ol className="ml-2 mt-2 space-y-1 border-l border-slate-200 pl-3 text-xs text-slate-600">
                    {e.steps.map((s, i) => (
                      <li key={i}>
                        <span className="text-slate-400">{when(s.at)}</span>{" "}
                        {s.message}
                      </li>
                    ))}
                    {e.error && <li className="text-red-600">{e.error}</li>}
                    {e.steps.length === 0 && !e.error && (
                      <li>No steps recorded.</li>
                    )}
                  </ol>
                </details>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}

const lines = (value: string) =>
  value
    .split("\n")
    .map((v) => v.trim())
    .filter(Boolean);

function toText(value: unknown): string {
  if (!Array.isArray(value)) return String(value ?? "");
  return value
    .map((v) =>
      typeof v === "string"
        ? v
        : `${(v as { name: string }).name} | ${(v as { url: string }).url}`,
    )
    .join("\n");
}

function Configure({
  agent,
  providers,
  models,
  busy,
  onSave,
}: {
  agent: Agent;
  providers: string[];
  models: string[];
  busy: boolean;
  onSave: (body: Record<string, unknown>) => void;
}) {
  const [form, setForm] = useState({
    mode: agent.mode,
    instructions: agent.instructions,
    provider: agent.provider,
    model: agent.model,
    daily_run_limit: agent.daily_run_limit,
    daily_token_limit: agent.daily_token_limit,
    daily_budget_usd: agent.daily_budget_usd,
  });
  const [schedule, setSchedule] = useState<Schedule>(agent.schedule);
  const [config, setConfig] = useState<Record<string, string | boolean>>(() =>
    Object.fromEntries(
      Object.entries(agent.config).map(([name, v]) => [
        name,
        typeof v === "boolean" ? v : toText(v),
      ]),
    ),
  );

  const save = () => {
    const typed = Object.fromEntries(
      Object.entries(agent.config).map(([name, original]) => {
        const v = config[name];
        if (typeof original === "boolean") return [name, Boolean(v)];
        if (typeof original === "number")
          return [name, Math.round(Number(v)) || 0];
        if (typeof original === "string") return [name, String(v)];
        if (name === "competitors") {
          return [
            name,
            lines(String(v)).map((line) => {
              const [first, url] = line.split("|").map((part) => part.trim());
              return { name: first, url: url ?? "" };
            }),
          ];
        }
        return [name, lines(String(v))];
      }),
    );
    onSave({ ...form, schedule, config: typed });
  };

  return (
    <Section title="Configuration">
      <div className="space-y-4">
        <FormField label="Instructions for this agent (used when it asks the AI)">
          <textarea
            rows={3}
            maxLength={4000}
            className={textareaClass}
            value={form.instructions}
            onChange={(e) => setForm({ ...form, instructions: e.target.value })}
          />
        </FormField>
        <div className="grid gap-3 md:grid-cols-3">
          {agent.key === "outreach" && (
            <FormField label="Execution mode">
              <Select
                value={form.mode}
                onChange={(e) =>
                  setForm({ ...form, mode: e.target.value as Agent["mode"] })
                }
              >
                <option value="draft">Draft only (nothing is sent)</option>
                <option value="approval">Send after I approve</option>
                <option value="autonomous">Send automatically</option>
              </Select>
            </FormField>
          )}
          <FormField label="AI provider">
            <Select
              value={form.provider}
              onChange={(e) => setForm({ ...form, provider: e.target.value })}
            >
              {providers.map((p) => (
                <option key={p} value={p}>
                  {p || "Server default"}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label="Model (blank for the default)">
            <Input
              list="known-models"
              value={form.model}
              onChange={(e) => setForm({ ...form, model: e.target.value })}
            />
          </FormField>
          <datalist id="known-models">
            {models.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
          {(
            [
              ["daily_run_limit", "Runs per day"],
              ["daily_token_limit", "AI tokens per day"],
              ["daily_budget_usd", "AI budget per day (USD)"],
            ] as const
          ).map(([name, label]) => (
            <FormField key={name} label={label}>
              <Input
                type="number"
                min={0}
                step="any"
                value={form[name]}
                onChange={(e) =>
                  setForm({ ...form, [name]: Number(e.target.value) })
                }
              />
            </FormField>
          ))}
        </div>

        <fieldset className="rounded-md border border-slate-200 p-3">
          <legend className="px-1 text-sm font-medium">
            Schedule (India time)
          </legend>
          <div className="flex flex-wrap items-center gap-3 text-sm">
            {schedule.type === "daily" ? (
              <label className="flex items-center gap-2">
                At
                <Input
                  type="time"
                  value={schedule.time ?? "09:00"}
                  onChange={(e) =>
                    setSchedule({ ...schedule, time: e.target.value })
                  }
                />
              </label>
            ) : (
              <>
                <label className="flex items-center gap-2">
                  Every
                  <Input
                    type="number"
                    min={5}
                    max={720}
                    className="!w-24"
                    value={schedule.every_minutes ?? 30}
                    onChange={(e) =>
                      setSchedule({
                        ...schedule,
                        every_minutes: Number(e.target.value),
                      })
                    }
                  />
                  minutes
                </label>
                <label className="flex items-center gap-1">
                  <input
                    type="checkbox"
                    checked={schedule.business_hours ?? false}
                    onChange={(e) =>
                      setSchedule({
                        ...schedule,
                        business_hours: e.target.checked,
                      })
                    }
                  />
                  Business hours only
                </label>
              </>
            )}
            {DAYS.map((day, i) => (
              <label key={day} className="flex items-center gap-1">
                <input
                  type="checkbox"
                  checked={schedule.days.includes(i)}
                  onChange={(e) =>
                    setSchedule({
                      ...schedule,
                      days: e.target.checked
                        ? [...schedule.days, i].sort()
                        : schedule.days.filter((d) => d !== i),
                    })
                  }
                />
                {day}
              </label>
            ))}
          </div>
        </fieldset>

        {Object.entries(agent.config).map(([name, original]) =>
          typeof original === "boolean" ? (
            <label key={name} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={Boolean(config[name])}
                onChange={(e) =>
                  setConfig({ ...config, [name]: e.target.checked })
                }
              />
              {name === "personalise"
                ? "Personalise the opening line with AI"
                : words(name)}
            </label>
          ) : (
            <FormField
              key={name}
              label={
                words(name).replace(/^./, (c) => c.toUpperCase()) +
                (name === "competitors"
                  ? " (one per line: name | web address)"
                  : "") +
                (Array.isArray(original) && name !== "competitors"
                  ? " (one per line)"
                  : "")
              }
            >
              {Array.isArray(original) ? (
                <textarea
                  rows={4}
                  className={textareaClass}
                  value={String(config[name])}
                  onChange={(e) =>
                    setConfig({ ...config, [name]: e.target.value })
                  }
                />
              ) : (
                <Input
                  value={String(config[name])}
                  onChange={(e) =>
                    setConfig({ ...config, [name]: e.target.value })
                  }
                />
              )}
            </FormField>
          ),
        )}
        <Button disabled={busy} onClick={save}>
          Save configuration
        </Button>
      </div>
    </Section>
  );
}
