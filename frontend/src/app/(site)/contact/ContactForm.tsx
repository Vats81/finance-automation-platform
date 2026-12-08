"use client";

import { FormEvent, useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { submitContactRequest } from "@/lib/api/contact";

export function ContactForm() {
  const [form, setForm] = useState({ name: "", email: "", business_name: "", message: "", website: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const set = (field: keyof typeof form) => (event: { target: { value: string } }) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await submitContactRequest({
        name: form.name,
        email: form.email,
        business_name: form.business_name || undefined,
        message: form.message || undefined,
        website: form.website || undefined,
      });
      setDone(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Your message could not be sent.");
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <p role="status" className="rounded-lg border border-emerald-300 bg-emerald-50 p-6 text-sm text-emerald-900">
        Thank you, we have your message and will reply by email.
      </p>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <FormField label="Your name">
        <Input required maxLength={200} autoComplete="name" value={form.name} onChange={set("name")} />
      </FormField>
      <FormField label="Email">
        <Input type="email" required autoComplete="email" value={form.email} onChange={set("email")} />
      </FormField>
      <FormField label="Business name (optional)">
        <Input maxLength={200} value={form.business_name} onChange={set("business_name")} />
      </FormField>
      <FormField label="Message">
        <textarea
          rows={5}
          required
          maxLength={2000}
          className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
          value={form.message}
          onChange={set("message")}
        />
      </FormField>
      <div aria-hidden="true" className="absolute -left-[9999px]">
        <input tabIndex={-1} autoComplete="off" aria-label="Leave this field empty" value={form.website} onChange={set("website")} />
      </div>
      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}
      <Button type="submit" disabled={busy}>
        {busy ? "Sending…" : "Send message"}
      </Button>
    </form>
  );
}
