"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { ApiError } from "@/lib/api/client";
import { submitLead } from "@/lib/api/services";
import { INDUSTRIES } from "@/lib/site/industries";
import { BUDGETS, COMPANY_SIZES, TIMELINES, TIME_SLOTS } from "@/lib/site/leadOptions";

const EMPTY = {
  name: "",
  company: "",
  email: "",
  phone: "",
  industry: "",
  company_size: "",
  challenges: "",
  existing_tools: "",
  budget: "",
  timeline: "",
  preferred_date: "",
  preferred_slot: "",
  website: "",
};

const AREA =
  "w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500";

const isoDay = (offsetDays: number) => {
  const day = new Date(Date.now() + offsetDays * 86_400_000);
  return day.toLocaleDateString("en-CA"); // yyyy-mm-dd in the visitor's own calendar
};

function options(list: [string, string][]) {
  return (
    <>
      <option value="">Choose…</option>
      {list.map(([value, label]) => (
        <option key={value} value={value}>
          {label}
        </option>
      ))}
    </>
  );
}

export function ConsultationForm({ services }: { services: { slug: string; name: string }[] }) {
  const [form, setForm] = useState(EMPTY);
  const [chosen, setChosen] = useState<string[]>([]);
  const [consent, setConsent] = useState(false);
  const [source, setSource] = useState("");
  const [dates, setDates] = useState<{ min?: string; max?: string }>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  // read once in the browser: a service or industry the visitor came from, and a campaign tag (?src=)
  useEffect(() => {
    const query = new URLSearchParams(window.location.search);
    const service = query.get("service");
    if (service && services.some((s) => s.slug === service)) setChosen([service]);
    const industry = INDUSTRIES.find((i) => i.code === query.get("industry"));
    if (industry) setForm((current) => ({ ...current, industry: industry.code }));
    setSource((query.get("src") ?? "").replace(/[^A-Za-z0-9_.-]/g, "").slice(0, 60));
    setDates({ min: isoDay(0), max: isoDay(60) });
  }, [services]);

  const set = (field: keyof typeof EMPTY) => (event: { target: { value: string } }) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  const toggle = (slug: string) =>
    setChosen((current) => (current.includes(slug) ? current.filter((s) => s !== slug) : [...current, slug]));

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await submitLead({
        name: form.name,
        company: form.company,
        email: form.email,
        industry: form.industry,
        phone: form.phone || undefined,
        company_size: form.company_size || undefined,
        challenges: form.challenges || undefined,
        existing_tools: form.existing_tools || undefined,
        services: chosen,
        budget: form.budget || undefined,
        timeline: form.timeline || undefined,
        preferred_date: form.preferred_date || undefined,
        preferred_slot: form.preferred_slot || undefined,
        source: source || undefined,
        consent,
        website: form.website || undefined,
      });
      setDone(true);
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      if (status === 429) setError("Too many requests just now. Please try again later or email us.");
      else if (status === 422) setError("Please check the form: something in it was not accepted.");
      else setError(err instanceof Error ? err.message : "Your request could not be sent.");
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div role="status" className="rounded-lg border border-emerald-300 bg-emerald-50 p-6">
        <h2 className="text-lg font-semibold text-emerald-900">Thank you, we have your request</h2>
        <p className="mt-2 text-sm text-emerald-900">
          We will reply by email to arrange a time. A preferred slot is not confirmed until we write back.
        </p>
        <Link href="/demos" className="mt-4 inline-block text-sm font-semibold text-emerald-900 underline">
          Try a demo while you wait
        </Link>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-8">
      <fieldset className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <legend className="mb-3 text-base font-semibold">About you</legend>
        <FormField label="Your name">
          <Input required maxLength={200} autoComplete="name" value={form.name} onChange={set("name")} />
        </FormField>
        <FormField label="Company or business name">
          <Input required maxLength={200} autoComplete="organization" value={form.company} onChange={set("company")} />
        </FormField>
        <FormField label="Email">
          <Input type="email" required autoComplete="email" value={form.email} onChange={set("email")} />
        </FormField>
        <FormField label="Phone (optional)">
          <Input
            type="tel"
            maxLength={30}
            pattern="[0-9+()\- ]*"
            autoComplete="tel"
            value={form.phone}
            onChange={set("phone")}
          />
        </FormField>
        <FormField label="Industry">
          <Select required value={form.industry} onChange={set("industry")}>
            {options([...INDUSTRIES.map((i): [string, string] => [i.code, i.name]), ["other", "Something else"]])}
          </Select>
        </FormField>
        <FormField label="Company size">
          <Select value={form.company_size} onChange={set("company_size")}>
            {options(COMPANY_SIZES)}
          </Select>
        </FormField>
      </fieldset>

      <fieldset>
        <legend className="mb-3 text-base font-semibold">What you need</legend>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {services.map((service) => (
            <label key={service.slug} className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                className="mt-1"
                checked={chosen.includes(service.slug)}
                onChange={() => toggle(service.slug)}
              />
              {service.name}
            </label>
          ))}
        </div>
        <div className="mt-4 space-y-4">
          <FormField label="What is the problem or the repetitive task?">
            <textarea rows={4} maxLength={3000} className={AREA} value={form.challenges} onChange={set("challenges")} />
          </FormField>
          <FormField label="Software and tools you use today">
            <Input
              maxLength={500}
              placeholder="Tally, Excel, WhatsApp, a CRM…"
              value={form.existing_tools}
              onChange={set("existing_tools")}
            />
          </FormField>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <FormField label="Estimated budget">
              <Select value={form.budget} onChange={set("budget")}>
                {options(BUDGETS)}
              </Select>
            </FormField>
            <FormField label="When would you like it running?">
              <Select value={form.timeline} onChange={set("timeline")}>
                {options(TIMELINES)}
              </Select>
            </FormField>
          </div>
        </div>
      </fieldset>

      <fieldset className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <legend className="mb-3 text-base font-semibold">Preferred time for the call (optional)</legend>
        <FormField label="Date">
          <Input type="date" min={dates.min} max={dates.max} value={form.preferred_date} onChange={set("preferred_date")} />
        </FormField>
        <FormField label="Time">
          <Select value={form.preferred_slot} onChange={set("preferred_slot")}>
            {options(TIME_SLOTS)}
          </Select>
        </FormField>
      </fieldset>

      <div aria-hidden="true" className="absolute -left-[9999px]">
        <input tabIndex={-1} autoComplete="off" aria-label="Leave this field empty" value={form.website} onChange={set("website")} />
      </div>

      <label className="flex items-start gap-2 text-sm text-slate-700">
        <input type="checkbox" required className="mt-1" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
        <span>
          I agree that Finverlo may contact me about this request and keep these details to do so (
          <Link href="/privacy" className="underline">
            privacy policy
          </Link>
          ). I have not included passwords, bank details or confidential files.
        </span>
      </label>

      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}
      <Button type="submit" disabled={busy} className="w-full py-3 sm:w-auto sm:px-8">
        {busy ? "Sending…" : "Request a consultation"}
      </Button>
    </form>
  );
}
