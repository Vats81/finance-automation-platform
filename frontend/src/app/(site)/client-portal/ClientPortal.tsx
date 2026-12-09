"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { ApiError } from "@/lib/api/client";
import { Portal, Quote, getPortal, openPdf, respondToQuote } from "@/lib/api/delivery";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { STATUS_WORDS, formatPaise } from "@/lib/paise";

const BOX = "rounded-lg border border-slate-200 bg-white p-5";

function Message({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className={BOX}>
      <h2 className="text-lg font-semibold">{title}</h2>
      <div className="mt-2 space-y-3 text-sm text-slate-600">{children}</div>
    </div>
  );
}

export function ClientPortal() {
  const { isAuthenticated, isLoading, getAccessToken, logout } = useLocalAuth();
  const [portal, setPortal] = useState<Portal | null>(null);
  const [state, setState] = useState<"loading" | "none" | "error">("loading");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setPortal(await getPortal(getAccessToken()));
      setState("loading");
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) setState("none");
      else {
        setState("error");
        setError(err instanceof Error ? err.message : "Could not load your account.");
      }
    }
  }, [getAccessToken]);

  useEffect(() => {
    if (isAuthenticated) void load();
  }, [isAuthenticated, load]);

  async function answer(quote: Quote, accept: boolean) {
    const text = accept ? "Accept this quotation?" : "Decline this quotation?";
    if (!window.confirm(text)) return;
    setBusy(true);
    setError(null);
    try {
      await respondToQuote(getAccessToken(), quote.id, accept);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "That did not work.");
    } finally {
      setBusy(false);
    }
  }

  const download = (path: string) => openPdf(getAccessToken(), path).catch((err) => setError(err.message));

  if (isLoading) return <p className="text-sm text-slate-500">Loading...</p>;

  if (!isAuthenticated) {
    return (
      <Message title="Sign in to see your projects">
        <p>
          Your quotations, invoices and project updates are shared here once we have linked your login to your company.
          Create a login first if you do not have one, then tell us the email you used.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link href="/app/login" className="rounded-md bg-brand-600 px-4 py-2 font-semibold text-white hover:bg-brand-700">
            Sign in
          </Link>
          <Link href="/app/signup" className="rounded-md border border-slate-300 px-4 py-2 font-semibold hover:bg-slate-50">
            Create a login
          </Link>
        </div>
      </Message>
    );
  }

  if (state === "none") {
    return (
      <Message title="This login is not linked to a client account yet">
        <p>
          We link logins to companies by hand. Tell us the email you signed up with and we will add you. If you use the
          Finverlo finance app, it is at <Link href="/app/dashboard" className="underline">/app/dashboard</Link>.
        </p>
        <Button variant="secondary" onClick={logout}>
          Sign out
        </Button>
      </Message>
    );
  }

  if (!portal) {
    return state === "error" ? (
      <p role="alert" className="text-sm text-red-600">
        {error}
      </p>
    ) : (
      <p className="text-sm text-slate-500">Loading your account...</p>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">
          {portal.client.company}
          {portal.business_name && <span>, work by {portal.business_name}</span>}
        </p>
        <Button variant="ghost" onClick={logout}>
          Sign out
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}

      <section aria-labelledby="projects">
        <h2 id="projects" className="mb-3 text-lg font-semibold">
          Projects
        </h2>
        {portal.projects.length === 0 && <p className="text-sm text-slate-500">No projects yet.</p>}
        <ul className="space-y-3">
          {portal.projects.map((project) => (
            <li key={project.id} className={BOX}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">{project.name}</span>
                <Badge tone={project.status === "completed" ? "success" : "neutral"}>{STATUS_WORDS[project.status]}</Badge>
              </div>
              {project.description && <p className="mt-2 whitespace-pre-wrap text-sm text-slate-600">{project.description}</p>}
              {project.status_note && <p className="mt-2 text-sm">Latest: {project.status_note}</p>}
              {project.due_on && <p className="mt-1 text-xs text-slate-500">Due {project.due_on}</p>}
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="quotes">
        <h2 id="quotes" className="mb-3 text-lg font-semibold">
          Quotations
        </h2>
        {portal.quotes.length === 0 && <p className="text-sm text-slate-500">No quotations yet.</p>}
        <ul className="space-y-3">
          {portal.quotes.map((quote) => (
            <li key={quote.id} className={BOX}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  <span className="font-semibold">{quote.number}</span> {quote.title}
                </span>
                <span className="flex items-center gap-2">
                  <span className="font-medium">{formatPaise(quote.totals.total_paise)}</span>
                  <Badge tone={quote.status === "accepted" ? "success" : "neutral"}>{STATUS_WORDS[quote.status] ?? quote.status}</Badge>
                </span>
              </div>
              {quote.valid_until && quote.status === "issued" && (
                <p className="mt-1 text-xs text-slate-500">Valid until {quote.valid_until}</p>
              )}
              <div className="mt-3 flex flex-wrap gap-2">
                <Button variant="secondary" onClick={() => download(`/portal/quotes/${quote.id}/pdf`)}>
                  Open PDF
                </Button>
                {quote.status === "issued" && (
                  <>
                    <Button disabled={busy} onClick={() => void answer(quote, true)}>
                      Accept
                    </Button>
                    <Button disabled={busy} variant="danger" onClick={() => void answer(quote, false)}>
                      Decline
                    </Button>
                  </>
                )}
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="invoices">
        <h2 id="invoices" className="mb-3 text-lg font-semibold">
          Invoices
        </h2>
        {portal.invoices.length === 0 && <p className="text-sm text-slate-500">No invoices yet.</p>}
        <ul className="space-y-3">
          {portal.invoices.map((invoice) => (
            <li key={invoice.id} className={BOX}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold">{invoice.number}</span>
                <span className="flex items-center gap-2">
                  <span className="font-medium">{formatPaise(invoice.totals.total_paise)}</span>
                  <Badge tone={invoice.payment_status === "paid" ? "success" : "warning"}>{STATUS_WORDS[invoice.payment_status]}</Badge>
                </span>
              </div>
              <p className="mt-1 text-sm text-slate-600">
                Paid {formatPaise(invoice.paid_paise)}. Balance {formatPaise(invoice.balance_paise)}
                {invoice.due_date && `, due ${invoice.due_date}`}.
              </p>
              <div className="mt-3">
                <Button variant="secondary" onClick={() => download(`/portal/invoices/${invoice.id}/pdf`)}>
                  Open PDF (with how to pay)
                </Button>
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-slate-500">
          Payments are recorded by us when we receive them, so a payment you have just made may take a little while to
          show.
        </p>
      </section>
    </div>
  );
}
