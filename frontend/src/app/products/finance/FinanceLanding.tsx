"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { LanguageSwitcher } from "@/components/layout/LanguageSwitcher";
import { InstallAppButton } from "@/components/pwa/InstallAppButton";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { ApiError } from "@/lib/api/client";
import { submitContactRequest } from "@/lib/api/contact";
import { useT } from "@/lib/i18n/LanguageProvider";
import { MessageKey } from "@/lib/i18n/messages";

// Every claim on this page describes something the product does today. Sign-up is by invitation during the
// private beta, so the main action is asking for an invite (the contact form), not creating an account.

const FEATURES: { title: MessageKey; body: MessageKey }[] = [
  { title: "land.f1.title", body: "land.f1.body" },
  { title: "land.f2.title", body: "land.f2.body" },
  { title: "land.f3.title", body: "land.f3.body" },
  { title: "land.f4.title", body: "land.f4.body" },
  { title: "land.f5.title", body: "land.f5.body" },
  { title: "land.f6.title", body: "land.f6.body" },
  { title: "land.f7.title", body: "land.f7.body" },
  { title: "land.f8.title", body: "land.f8.body" },
];

const STEPS: { title: MessageKey; body: MessageKey }[] = [
  { title: "land.s1.title", body: "land.s1.body" },
  { title: "land.s2.title", body: "land.s2.body" },
  { title: "land.s3.title", body: "land.s3.body" },
];

const INCLUDED: MessageKey[] = [
  "land.p1",
  "land.p2",
  "land.p3",
  "land.p4",
  "land.p5",
  "land.p6",
  "land.p7",
];

const FAQS: { q: MessageKey; a: MessageKey }[] = [
  { q: "land.q1", a: "land.a1" },
  { q: "land.q2", a: "land.a2" },
  { q: "land.q3", a: "land.a3" },
  { q: "land.q4", a: "land.a4" },
  { q: "land.q5", a: "land.a5" },
  { q: "land.q6", a: "land.a6" },
];

const NAV: { href: string; label: MessageKey }[] = [
  { href: "#features", label: "land.nav.features" },
  { href: "#how", label: "land.nav.how" },
  { href: "#price", label: "land.nav.price" },
  { href: "#faq", label: "land.nav.faq" },
];

const FIELD = "rounded-md border border-slate-300 px-3 py-3 text-base sm:text-sm";
const BIG_LINK =
  "inline-flex items-center justify-center rounded-md px-6 py-3 text-base font-medium transition-colors";

// Posts to the backend, which saves the request (and emails a notification if an inbox is configured), and
// only shows success once the server has actually accepted it.
function ContactForm() {
  const { t } = useT();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [businessName, setBusinessName] = useState("");
  const [message, setMessage] = useState("");
  const [website, setWebsite] = useState(""); // honeypot, never filled by a person
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<MessageKey | null>(null);
  const [submitted, setSubmitted] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setIsSubmitting(true);
    setError(null);
    try {
      await submitContactRequest({
        name,
        email,
        business_name: businessName || undefined,
        message: message || undefined,
        website: website || undefined,
      });
      setSubmitted(true);
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      setError(
        status === 429 ? "land.form.tooMany" : status === 422 ? "land.form.invalid" : "land.form.failed"
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <p role="status" className="text-sm text-emerald-700">
        {t("land.form.done")}
      </p>
    );
  }

  return (
    <form onSubmit={handleSubmit} className="grid gap-4 sm:grid-cols-2">
      {error && (
        <p role="alert" className="text-sm text-red-600 sm:col-span-2">
          {t(error)}
        </p>
      )}
      <input
        required
        maxLength={200}
        placeholder={t("land.form.name")}
        aria-label={t("land.form.name")}
        value={name}
        onChange={(e) => setName(e.target.value)}
        className={FIELD}
      />
      <input
        required
        type="email"
        placeholder={t("land.form.email")}
        aria-label={t("land.form.email")}
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        className={FIELD}
      />
      <input
        maxLength={200}
        placeholder={t("land.form.shop")}
        aria-label={t("land.form.shop")}
        value={businessName}
        onChange={(e) => setBusinessName(e.target.value)}
        className={`${FIELD} sm:col-span-2`}
      />
      <textarea
        maxLength={2000}
        placeholder={t("land.form.message")}
        aria-label={t("land.form.message")}
        rows={3}
        value={message}
        onChange={(e) => setMessage(e.target.value)}
        className={`${FIELD} sm:col-span-2`}
      />
      {/* Honeypot: positioned off-screen and hidden from assistive tech, so
          people never see or fill it, while bots that fill every field do. */}
      <input
        type="text"
        name="website"
        tabIndex={-1}
        autoComplete="off"
        aria-hidden="true"
        value={website}
        onChange={(e) => setWebsite(e.target.value)}
        className="absolute left-[-9999px] h-0 w-0 opacity-0"
      />
      <Button type="submit" disabled={isSubmitting} className="py-3 text-base sm:col-span-2">
        {isSubmitting ? t("land.form.sending") : t("land.form.send")}
      </Button>
    </form>
  );
}

/** A made-up example of the WhatsApp summary, labelled as an example. */
function ExampleSummary() {
  const { t } = useT();
  return (
    <figure className="mx-auto w-full max-w-sm">
      <div className="rounded-3xl border border-slate-200 bg-slate-100 p-4 shadow-lg">
        <div className="rounded-2xl rounded-tr-sm bg-green-100 p-4 text-left text-sm leading-relaxed text-slate-800">
          <p className="font-semibold">{t("land.demo.title")}</p>
          <p className="mt-3">{t("land.demo.sales")}</p>
          <p>{t("land.demo.expenses")}</p>
          <p>{t("land.demo.profit")}</p>
          <p className="mt-3 font-semibold">{t("land.demo.collect")}</p>
          <p>• {t("land.demo.debtor1")}</p>
          <p>• {t("land.demo.debtor2")}</p>
        </div>
      </div>
      <figcaption className="mt-3 text-center text-xs text-slate-500">{t("land.demo.label")}</figcaption>
    </figure>
  );
}

export default function LandingPage() {
  const { t } = useT();

  return (
    <div className="bg-white text-slate-900">
      <header className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-4 sm:px-6 sm:py-6">
        <Link href="/" className="text-2xl font-bold tracking-tight text-brand-700">
          Finverlo
        </Link>
        <nav className="hidden items-center gap-8 text-sm font-medium text-slate-600 lg:flex">
          {NAV.map((item) => (
            <a key={item.href} href={item.href} className="hover:text-slate-900">
              {t(item.label)}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-3">
          <LanguageSwitcher />
          <Link href="/app/login" className="text-sm font-medium text-slate-700 hover:text-slate-900">
            {t("land.login")}
          </Link>
        </div>
      </header>

      <section className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-10 sm:px-6 sm:py-16 lg:grid-cols-2">
        <div className="text-center lg:text-left">
          <p className="text-sm font-semibold text-brand-700">{t("land.hero.tag")}</p>
          <h1 className="mt-3 text-3xl font-bold leading-tight tracking-tight sm:text-5xl sm:leading-tight">
            {t("land.hero.title")}
          </h1>
          <p className="mx-auto mt-5 max-w-xl text-lg text-slate-600 lg:mx-0">{t("land.hero.text")}</p>
          <div className="mt-8 flex flex-col items-center gap-3 sm:flex-row sm:justify-center lg:justify-start">
            <a href="#invite" className={`${BIG_LINK} w-full bg-brand-600 text-white hover:bg-brand-700 sm:w-auto`}>
              {t("land.cta.invite")}
            </a>
            <InstallAppButton className="w-full px-6 py-3 text-base sm:w-auto" />
          </div>
          <p className="mt-3 text-sm text-slate-500">{t("land.hero.note")}</p>
          <p className="mt-2 text-sm">
            <Link href="/app/signup" className="text-brand-700 underline">
              {t("land.cta.haveInvite")}
            </Link>
          </p>
        </div>
        <ExampleSummary />
      </section>

      <section id="features" className="bg-slate-50 py-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-bold sm:text-3xl">{t("land.features.title")}</h2>
          <div className="mt-10 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {FEATURES.map((f) => (
              <Card key={f.title}>
                <h3 className="mb-2 font-semibold">{t(f.title)}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{t(f.body)}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      <section id="how" className="py-16">
        <div className="mx-auto max-w-5xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-bold sm:text-3xl">{t("land.how.title")}</h2>
          <ol className="mt-10 grid grid-cols-1 gap-8 sm:grid-cols-3">
            {STEPS.map((s, i) => (
              <li key={s.title}>
                <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-brand-600 text-sm font-semibold text-white">
                  {i + 1}
                </div>
                <h3 className="mb-1 font-semibold">{t(s.title)}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{t(s.body)}</p>
              </li>
            ))}
          </ol>
          <div className="mt-12 flex flex-col items-start justify-between gap-4 rounded-xl border border-slate-200 bg-slate-50 p-6 sm:flex-row sm:items-center">
            <div>
              <h3 className="font-semibold">{t("land.ca.title")}</h3>
              <p className="mt-1 text-sm text-slate-600">{t("land.ca.body")}</p>
            </div>
            <a
              href="#invite"
              className="shrink-0 rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium hover:bg-slate-50"
            >
              {t("land.ca.cta")}
            </a>
          </div>
        </div>
      </section>

      <section id="price" className="bg-slate-50 py-16">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-bold sm:text-3xl">{t("land.price.title")}</h2>
          <p className="mx-auto mt-3 max-w-xl text-center text-sm text-slate-600">{t("land.price.text")}</p>
          <div className="mx-auto mt-10 max-w-md">
            <Card className="border-brand-500 ring-1 ring-brand-500">
              <h3 className="font-semibold">{t("land.price.card")}</h3>
              <div className="mt-2 text-3xl font-bold">{t("land.price.free")}</div>
              <ul className="mt-4 space-y-2 text-sm text-slate-600">
                {INCLUDED.map((key) => (
                  <li key={key} className="flex items-start gap-2">
                    <span className="text-brand-600" aria-hidden="true">
                      ✓
                    </span>
                    <span>{t(key)}</span>
                  </li>
                ))}
              </ul>
              <a href="#invite" className={`${BIG_LINK} mt-6 w-full bg-brand-600 text-white hover:bg-brand-700`}>
                {t("land.cta.invite")}
              </a>
            </Card>
          </div>
        </div>
      </section>

      <section id="faq" className="py-16">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-bold sm:text-3xl">{t("land.faq.title")}</h2>
          <div className="mt-8 space-y-6">
            {FAQS.map((item) => (
              <div key={item.q}>
                <h3 className="font-semibold">{t(item.q)}</h3>
                <p className="mt-1 text-sm leading-relaxed text-slate-600">{t(item.a)}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="invite" className="bg-slate-50 py-16">
        <div className="mx-auto max-w-2xl px-4 sm:px-6">
          <h2 className="text-center text-2xl font-bold sm:text-3xl">{t("land.form.title")}</h2>
          <p className="mx-auto mt-3 max-w-md text-center text-sm text-slate-600">{t("land.form.text")}</p>
          <Card className="mt-8">
            <ContactForm />
          </Card>
        </div>
      </section>

      <footer className="border-t border-slate-200 py-10">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-4 px-4 text-sm text-slate-500 sm:flex-row sm:px-6">
          <span>© {new Date().getFullYear()} Finverlo</span>
          <div className="flex flex-wrap justify-center gap-x-6 gap-y-2">
            <a href="mailto:support@finverlo.com" className="hover:text-slate-800">
              {t("land.footer.help")}
            </a>
            <Link href="/terms" className="hover:text-slate-800">
              {t("land.footer.terms")}
            </Link>
            <Link href="/privacy" className="hover:text-slate-800">
              {t("land.footer.privacy")}
            </Link>
            <Link href="/app/login" className="hover:text-slate-800">
              {t("land.login")}
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
