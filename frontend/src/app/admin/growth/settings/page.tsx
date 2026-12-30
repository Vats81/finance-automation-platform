"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { GrowthSettings, SettingsData } from "@/lib/api/growth";
import { Feedback, Loading, Section, textareaClass, useGrowth } from "../ui";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
type Key = keyof GrowthSettings;

export default function SettingsPage() {
  const { data, error, actionError, notice, busy, reload, send } =
    useGrowth<SettingsData>("/settings");
  if (!data) return <Loading error={error} onRetry={reload} />;
  return (
    <div className="space-y-4">
      <Feedback error={actionError ?? error} notice={notice} />
      <Form
        initial={data.settings}
        providers={data.providers}
        busy={busy}
        onSave={(body) => void send("/settings", "PUT", body, "Saved.")}
      />
    </div>
  );
}

const pricesText = (prices: Record<string, number[]>) =>
  Object.entries(prices)
    .map(([model, [input, output]]) => `${model} | ${input} | ${output}`)
    .join("\n");

function parsePrices(text: string): Record<string, number[]> {
  const prices: Record<string, number[]> = {};
  for (const line of text.split("\n")) {
    const [model, input, output] = line.split("|").map((part) => part.trim());
    if (
      model &&
      input !== undefined &&
      output !== undefined &&
      !Number.isNaN(Number(input) + Number(output))
    ) {
      prices[model] = [Number(input), Number(output)];
    }
  }
  return prices;
}

function Form({
  initial,
  providers,
  busy,
  onSave,
}: {
  initial: GrowthSettings;
  providers: string[];
  busy: boolean;
  onSave: (body: GrowthSettings) => void;
}) {
  const [s, setS] = useState(initial);
  const [prices, setPrices] = useState(() => pricesText(initial.prices));
  const set = <K extends Key>(name: K, value: GrowthSettings[K]) =>
    setS({ ...s, [name]: value });

  const text = (name: Key, label: string, type = "text") => (
    <FormField label={label}>
      <Input
        type={type}
        value={String(s[name])}
        onChange={(e) => set(name, e.target.value as never)}
      />
    </FormField>
  );
  const num = (name: Key, label: string) => (
    <FormField label={label}>
      <Input
        type="number"
        step="any"
        min={0}
        value={String(s[name])}
        onChange={(e) => set(name, Number(e.target.value) as never)}
      />
    </FormField>
  );

  return (
    <>
      <Section title="Sending">
        <div className="grid gap-3 md:grid-cols-3">
          {text("sender_name", "Sender name")}
          {text("sender_domain", "Only send from this email domain")}
          {num("daily_send_limit", "Emails per day")}
          {text("send_time", "Send from (India time)", "time")}
          {num("follow_up_1_days", "Follow-up 1 after (business days)")}
          {num("follow_up_2_days", "Follow-up 2 after (business days)")}
          {num("max_follow_ups", "Most follow-ups (0 to 2)")}
        </div>
        <p className="mt-2 text-xs text-slate-500">
          With a domain set, nothing is sent from any other mailbox. Leave it
          empty only if you mean to send from an address such as Gmail.
        </p>
        <div className="mt-3 flex flex-wrap gap-3 text-sm">
          <span className="font-medium">Sending days:</span>
          {DAYS.map((day, i) => (
            <label key={day} className="flex items-center gap-1">
              <input
                type="checkbox"
                checked={s.send_days.includes(i)}
                onChange={(e) =>
                  set(
                    "send_days",
                    e.target.checked
                      ? [...s.send_days, i].sort()
                      : s.send_days.filter((d) => d !== i),
                  )
                }
              />
              {day}
            </label>
          ))}
        </div>
      </Section>

      <Section title="Working hours">
        <div className="grid gap-3 md:grid-cols-3">
          {text("business_start", "Start", "time")}
          {text("business_end", "End", "time")}
        </div>
      </Section>

      <Section title="AI limits and cost">
        <div className="grid gap-3 md:grid-cols-3">
          {num("global_daily_budget_usd", "Budget per day, all agents (USD)")}
          {num("global_daily_tokens", "Tokens per day, all agents")}
          {num("approval_over_usd", "Ask me before a call dearer than (USD)")}
          {num("ai_calls_per_minute", "AI calls per minute")}
          <FormField label="Fallback provider">
            <Select
              value={s.fallback_provider}
              onChange={(e) => set("fallback_provider", e.target.value)}
            >
              {providers.map((p) => (
                <option key={p} value={p}>
                  {p || "None"}
                </option>
              ))}
            </Select>
          </FormField>
          {text("fallback_model", "Fallback model")}
          {num("usd_to_inr", "Rupees per dollar")}
          {num(
            "monthly_marketing_spend_inr",
            "Other marketing spend a month (₹)",
          )}
        </div>
        <div className="mt-3">
          <FormField label="Prices for models not built in (model | input | output, USD per million tokens)">
            <textarea
              rows={3}
              className={textareaClass}
              value={prices}
              onChange={(e) => setPrices(e.target.value)}
            />
          </FormField>
        </div>
      </Section>

      <Section title="Reports and retention">
        <div className="grid gap-3 md:grid-cols-3">
          {text(
            "report_email",
            "Email the daily report to (blank: app only)",
            "email",
          )}
          {num("retention_days", "Delete finished tasks after days (0: keep)")}
        </div>
      </Section>

      <Button
        disabled={busy}
        onClick={() => onSave({ ...s, prices: parsePrices(prices) })}
      >
        Save settings
      </Button>
    </>
  );
}
