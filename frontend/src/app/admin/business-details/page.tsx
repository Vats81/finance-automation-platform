"use client";

import { FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormField } from "@/components/ui/FormField";
import { errorMessage, InlineError } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { BusinessProfile, getProfile, saveProfile } from "@/lib/api/delivery";
import { useLoad } from "../useLoad";

const AREA = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

export default function BusinessDetailsPage() {
  const { data, error, reload, token } = useLoad(getProfile);
  const [form, setForm] = useState<BusinessProfile | null>(null);
  const [message, setMessage] = useState<{ text: string; failed?: boolean } | null>(null);

  useEffect(() => setForm(data), [data]);

  const set = (field: keyof BusinessProfile) => (e: { target: { value: string } }) =>
    setForm((current) => (current ? { ...current, [field]: e.target.value } : current));

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!form) return;
    try {
      await saveProfile(token(), form);
      setMessage({ text: "Saved." });
      await reload();
    } catch (err) {
      setMessage({ text: errorMessage(err), failed: true });
    }
  }

  return (
    <div className="max-w-2xl">
      <h1 className="mb-1 text-2xl font-semibold">Business details</h1>
      <p className="mb-6 text-sm text-slate-500">
        Printed on every quotation and invoice. Nothing can be issued until the legal name is filled in. Ask your
        accountant what a tax invoice must show before you issue the first one.
      </p>
      {error && (
        <Card className="mb-4">
          <InlineError message={error} onRetry={() => void reload()} />
        </Card>
      )}
      {form && (
        <Card>
          <form onSubmit={save} className="space-y-4">
            <FormField label="Legal name of the business">
              <Input maxLength={200} value={form.legal_name} onChange={set("legal_name")} />
            </FormField>
            <FormField label="Address">
              <textarea rows={3} maxLength={500} className={AREA} value={form.address} onChange={set("address")} />
            </FormField>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <FormField label="GSTIN (leave empty if not registered)">
                <Input maxLength={20} value={form.gstin} onChange={set("gstin")} />
              </FormField>
              <FormField label="PAN">
                <Input maxLength={20} value={form.pan} onChange={set("pan")} />
              </FormField>
            </div>
            <FormField label="How clients pay you (bank account, UPI id)">
              <textarea
                rows={3}
                maxLength={1000}
                className={AREA}
                value={form.payment_instructions}
                onChange={set("payment_instructions")}
              />
            </FormField>
            <FormField label="Standard terms for new quotations (optional)">
              <textarea
                rows={4}
                maxLength={2000}
                className={AREA}
                value={form.default_terms}
                onChange={set("default_terms")}
              />
            </FormField>
            <div className="flex items-center gap-3">
              <Button type="submit">Save</Button>
              {message && (
                <p role="status" className={`text-sm ${message.failed ? "text-red-600" : "text-slate-500"}`}>
                  {message.text}
                </p>
              )}
            </div>
          </form>
        </Card>
      )}
      {!form && !error && <p className="text-sm text-slate-500">Loading...</p>}
    </div>
  );
}
