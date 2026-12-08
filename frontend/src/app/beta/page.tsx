"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { LanguageSwitcher } from "@/components/layout/LanguageSwitcher";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { joinWaitlist } from "@/lib/api/betaWaitlist";
import { ApiError } from "@/lib/api/client";
import { useT } from "@/lib/i18n/LanguageProvider";
import { MessageKey } from "@/lib/i18n/messages";

// The value is what gets saved and what the owner reads in the admin list, so it stays in English whatever
// language the visitor reads. The server picks the firm wording for an invitation from words such as
// "accounting" and "firm" in the saved business type.
const BUSINESS_KINDS: { value: string; label: MessageKey }[] = [
  { value: "Shop or retail", label: "beta.kind.shop" },
  { value: "Wholesale or distribution", label: "beta.kind.wholesale" },
  { value: "Services", label: "beta.kind.services" },
  { value: "Small manufacturing or workshop", label: "beta.kind.making" },
  { value: "Accounting or CA firm", label: "beta.kind.firm" },
  { value: "Freelancer or self-employed", label: "beta.kind.freelance" },
  { value: "Other", label: "beta.kind.other" },
];

const BOOKKEEPING_OPTIONS: { value: string; label: MessageKey }[] = [
  { value: "Paper / notebook", label: "beta.books.paper" },
  { value: "Spreadsheets", label: "beta.books.sheets" },
  { value: "Billing or accounting software", label: "beta.books.software" },
  { value: "An accountant or CA", label: "beta.books.ca" },
  { value: "Mostly in my head", label: "beta.books.head" },
  { value: "Other", label: "beta.books.other" },
];

/**
 * Private-beta interest form. Intentionally not linked from the site: it is
 * shared only with people we choose to tell about the beta. Joining registers
 * interest and nothing else — no account is created and no access is granted.
 */
export default function BetaWaitlistPage() {
  const { t } = useT();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [businessName, setBusinessName] = useState("");
  const [businessType, setBusinessType] = useState("");
  const [method, setMethod] = useState("");
  const [problem, setProblem] = useState("");
  const [weeklyFeedback, setWeeklyFeedback] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [website, setWebsite] = useState(""); // honeypot
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<MessageKey | null>(null);
  const [done, setDone] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setIsSubmitting(true);
    setError(null);
    try {
      await joinWaitlist({
        name,
        work_email: email,
        business_name: businessName || undefined,
        business_type: businessType || undefined,
        bookkeeping_method: method || undefined,
        reporting_problem: problem || undefined,
        weekly_feedback_ok: weeklyFeedback,
        acknowledged,
        website: website || undefined,
      });
      setDone(true);
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      setError(
        status === 429 ? "land.form.tooMany" : status === 422 ? "beta.invalid" : "land.form.failed"
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="mx-auto max-w-xl px-4 py-8 sm:py-12">
      <div className="mb-6 flex items-center justify-between gap-3">
        <Link href="/products/finance" className="text-xl font-bold tracking-tight text-brand-700">
          Finverlo
        </Link>
        <LanguageSwitcher />
      </div>
      <h1 className="mb-3 text-2xl font-semibold">{t("beta.title")}</h1>
      <p className="mb-2 text-sm leading-relaxed text-slate-600">{t("beta.intro")}</p>
      <p className="mb-6 text-sm leading-relaxed text-slate-600">{t("beta.noAccount")}</p>

      {done ? (
        <div role="status" className="rounded-md bg-emerald-50 p-4 text-sm text-emerald-800">
          {t("beta.done")}{" "}
          <Link href="/products/finance" className="underline">
            {t("beta.home")}
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <p role="alert" className="text-sm text-red-600">
              {t(error)}
            </p>
          )}
          <FormField label={t("beta.name")}>
            <Input required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
          </FormField>
          <FormField label={t("beta.email")}>
            <Input
              required
              type="email"
              maxLength={320}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </FormField>
          <p className="-mt-2 text-xs text-slate-500">{t("beta.emailHint")}</p>
          <FormField label={t("beta.business")}>
            <Input maxLength={200} value={businessName} onChange={(e) => setBusinessName(e.target.value)} />
          </FormField>
          <FormField label={t("beta.kind")}>
            <Select value={businessType} onChange={(e) => setBusinessType(e.target.value)}>
              <option value="">{t("beta.choose")}</option>
              {BUSINESS_KINDS.map((option) => (
                <option key={option.value} value={option.value}>
                  {t(option.label)}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label={t("beta.books")}>
            <Select value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value="">{t("beta.choose")}</option>
              {BOOKKEEPING_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {t(option.label)}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label={t("beta.problem")}>
            <textarea
              maxLength={1000}
              rows={4}
              value={problem}
              onChange={(e) => setProblem(e.target.value)}
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
          </FormField>
          <p className="-mt-2 text-xs text-slate-500">{t("beta.problemHint")}</p>

          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={weeklyFeedback}
              onChange={(e) => setWeeklyFeedback(e.target.checked)}
              className="mt-1"
            />
            {t("beta.weekly")}
          </label>
          <label className="flex items-start gap-2 text-sm text-slate-700">
            <input
              required
              type="checkbox"
              checked={acknowledged}
              onChange={(e) => setAcknowledged(e.target.checked)}
              className="mt-1"
            />
            {t("beta.ack")}
          </label>

          {/* Honeypot: off-screen and hidden from assistive tech. */}
          <div aria-hidden="true" style={{ position: "absolute", left: "-10000px" }}>
            <input
              tabIndex={-1}
              autoComplete="off"
              value={website}
              onChange={(e) => setWebsite(e.target.value)}
              aria-label={t("beta.leaveEmpty")}
            />
          </div>

          <Button type="submit" disabled={isSubmitting} className="w-full py-3 text-base sm:w-auto sm:px-6">
            {isSubmitting ? t("beta.sending") : t("beta.send")}
          </Button>
          <p className="text-xs text-slate-500">
            <Link href="/privacy" className="underline">
              {t("land.footer.privacy")}
            </Link>
          </p>
        </form>
      )}
    </main>
  );
}
