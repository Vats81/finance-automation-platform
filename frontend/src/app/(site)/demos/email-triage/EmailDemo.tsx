"use client";

import { useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { SAMPLE_EMAILS, triageEmail } from "@/lib/demos/email";

export function EmailDemo() {
  const [email, setEmail] = useState({ ...SAMPLE_EMAILS[0]! });
  const result = triageEmail(email.subject, email.body);

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[1fr_2fr]">
      <ul aria-label="Sample inbox" className="rounded-lg border border-slate-200 bg-white">
        {SAMPLE_EMAILS.map((sample) => (
          <li key={sample.subject} className="border-b border-slate-100 last:border-b-0">
            <button
              type="button"
              onClick={() => setEmail(sample)}
              aria-pressed={sample.subject === email.subject}
              className="w-full px-4 py-3 text-left text-sm hover:bg-slate-50 aria-pressed:bg-brand-50 aria-pressed:font-semibold"
            >
              {sample.subject}
            </button>
          </li>
        ))}
      </ul>
      <div className="space-y-4">
        <FormField label="Subject">
          <Input maxLength={200} value={email.subject} onChange={(e) => setEmail({ ...email, subject: e.target.value })} />
        </FormField>
        <FormField label="Message">
          <textarea
            rows={5}
            maxLength={5000}
            className="w-full rounded-md border border-slate-300 p-3 text-sm"
            value={email.body}
            onChange={(e) => setEmail({ ...email, body: e.target.value })}
          />
        </FormField>
        <div aria-live="polite" className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="success">{result.category}</Badge>
            {result.urgent && <Badge tone="danger">Urgent</Badge>}
          </div>
          <p className="mt-3 text-sm">
            Send to: <strong>{result.routeTo}</strong>
          </p>
          <p className="mt-1 text-sm text-slate-500">
            {result.matched.length ? `Decided by: ${result.matched.join(", ")}` : "No rule matched, so a person decides."}
          </p>
        </div>
      </div>
    </div>
  );
}
