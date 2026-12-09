"use client";

import { FormEvent, useState } from "react";
import { ItemsEditor, PLACEHOLDER_ITEM, itemsProblem } from "@/components/admin/ItemsEditor";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormField } from "@/components/ui/FormField";
import { InlineError } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import {
  Item,
  Quote,
  createQuote,
  deleteQuote,
  editQuote,
  invoiceFromQuote,
  listClients,
  listQuotes,
  openPdf,
  quoteAction,
} from "@/lib/api/delivery";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { STATUS_WORDS, formatPaise } from "@/lib/paise";
import { useAction, useLoad } from "../useLoad";

const AREA = "w-full rounded-md border border-slate-300 px-3 py-2 text-sm";

function QuoteCard({ quote, clientName, reload }: { quote: Quote; clientName: string; reload: () => Promise<void> }) {
  const { getAccessToken } = useLocalAuth();
  const { busy, error, run, setError } = useAction(reload);
  const [open, setOpen] = useState(quote.status === "draft");
  const [title, setTitle] = useState(quote.title);
  const [items, setItems] = useState<Item[]>(quote.items);
  const [gst, setGst] = useState(quote.gst_percent);
  const [validUntil, setValidUntil] = useState(quote.valid_until ?? "");
  const [intro, setIntro] = useState(quote.intro ?? "");
  const [terms, setTerms] = useState(quote.terms ?? "");
  const [note, setNote] = useState<string | null>(null);
  const isDraft = quote.status === "draft";
  const token = getAccessToken();

  const save = async () => {
    const problem = itemsProblem(items);
    if (problem) throw new Error(problem);
    return editQuote(token, quote.id, {
      title,
      items,
      gst_percent: gst,
      ...(validUntil ? { valid_until: validUntil } : {}),
      intro,
      terms,
    });
  };

  return (
    <Card className="p-4">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex w-full flex-wrap items-center justify-between gap-2 text-left text-sm"
      >
        <span>
          <span className="font-semibold">{quote.number ?? "Draft"}</span> {quote.title}{" "}
          <span className="text-slate-500">for {clientName}</span>
        </span>
        <span className="flex items-center gap-2">
          <span className="font-medium">{formatPaise(quote.totals.total_paise)}</span>
          <Badge tone={quote.status === "accepted" ? "success" : quote.status === "issued" ? "warning" : "neutral"}>
            {STATUS_WORDS[quote.status] ?? quote.status}
          </Badge>
        </span>
      </button>

      {open && (
        <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <FormField label="Title">
              <Input disabled={!isDraft} maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
            </FormField>
            <FormField label="Valid until">
              <Input disabled={!isDraft} type="date" value={validUntil} onChange={(e) => setValidUntil(e.target.value)} />
            </FormField>
          </div>
          <FormField label="What you told us / introduction">
            <textarea disabled={!isDraft} rows={3} maxLength={3000} className={AREA} value={intro} onChange={(e) => setIntro(e.target.value)} />
          </FormField>
          <ItemsEditor
            items={items}
            gstPercent={gst}
            readOnly={!isDraft}
            onChange={(nextItems, nextGst) => {
              setItems(nextItems);
              setGst(nextGst);
            }}
          />
          <FormField label="Terms">
            <textarea disabled={!isDraft} rows={3} maxLength={3000} className={AREA} value={terms} onChange={(e) => setTerms(e.target.value)} />
          </FormField>

          <div className="flex flex-wrap gap-2">
            {isDraft && (
              <>
                <Button disabled={busy} variant="secondary" onClick={() => void run(save)}>
                  Save draft
                </Button>
                <Button
                  disabled={busy}
                  onClick={() => {
                    if (!window.confirm("Issue this quotation? The client will see it in their portal and it can no longer be edited.")) return;
                    void run(async () => {
                      await save();
                      await quoteAction(token, quote.id, "issue");
                    });
                  }}
                >
                  Review done: issue to client
                </Button>
                <Button
                  disabled={busy}
                  variant="danger"
                  onClick={() => {
                    if (window.confirm("Delete this draft? This cannot be undone.")) void run(() => deleteQuote(token, quote.id));
                  }}
                >
                  Delete draft
                </Button>
              </>
            )}
            {quote.status === "issued" && (
              <Button
                disabled={busy}
                variant="danger"
                onClick={() => {
                  if (window.confirm("Withdraw this quotation? The client will no longer be able to accept it.")) {
                    void run(() => quoteAction(token, quote.id, "withdraw"));
                  }
                }}
              >
                Withdraw
              </Button>
            )}
            {quote.status === "accepted" && (
              <Button
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    await invoiceFromQuote(token, quote.id);
                    setNote("An invoice draft was made. Find it on the Invoices screen.");
                  })
                }
              >
                Make an invoice draft
              </Button>
            )}
            <Button
              variant="ghost"
              onClick={() => openPdf(token, `/admin/quotes/${quote.id}/pdf`).catch((err) => setError(err.message))}
            >
              Open PDF
            </Button>
          </div>
          {note && <p role="status" className="text-sm text-slate-600">{note}</p>}
          {error && (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          )}
        </div>
      )}
    </Card>
  );
}

export default function QuotesPage() {
  const quotes = useLoad(listQuotes);
  const clients = useLoad(listClients);
  const { busy, error, run } = useAction(quotes.reload);
  const [creating, setCreating] = useState(false);
  const [clientId, setClientId] = useState("");
  const [title, setTitle] = useState("");

  const names = Object.fromEntries((clients.data ?? []).map((c) => [c.id, c.company]));

  function create(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await createQuote(quotes.token(), { client_id: clientId, title, items: [{ ...PLACEHOLDER_ITEM }], gst_percent: 0 });
      setTitle("");
      setCreating(false);
    });
  }

  return (
    <div className="max-w-3xl">
      <h1 className="mb-1 text-2xl font-semibold">Quotations</h1>
      <p className="mb-6 text-sm text-slate-500">
        A draft is for you to review. Issuing it makes it visible to the client in their portal, gives it a number
        and locks it. A draft made from a lead is a starting point built from the price list, not a finished proposal.
      </p>
      {(quotes.error || clients.error) && (
        <Card className="mb-4">
          <InlineError
            message={quotes.error ?? clients.error ?? ""}
            onRetry={() => {
              void quotes.reload();
              void clients.reload();
            }}
          />
        </Card>
      )}
      <div className="mb-4">
        {creating ? (
          <Card>
            <form onSubmit={create} className="flex flex-wrap items-end gap-3">
              <label className="min-w-40 flex-1 text-xs text-slate-500">
                Client
                <Select required value={clientId} onChange={(e) => setClientId(e.target.value)}>
                  <option value="">Choose…</option>
                  {(clients.data ?? []).map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.company}
                    </option>
                  ))}
                </Select>
              </label>
              <label className="min-w-40 flex-1 text-xs text-slate-500">
                Title
                <Input required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
              </label>
              <Button type="submit" disabled={busy}>
                Start a draft
              </Button>
              <Button type="button" variant="ghost" onClick={() => setCreating(false)}>
                Cancel
              </Button>
            </form>
          </Card>
        ) : (
          <Button onClick={() => setCreating(true)}>New quotation</Button>
        )}
        {error && (
          <p role="alert" className="mt-2 text-sm text-red-600">
            {error}
          </p>
        )}
      </div>
      {!quotes.data && !quotes.error && <p className="text-sm text-slate-500">Loading...</p>}
      {quotes.data?.length === 0 && (
        <Card>
          <p className="text-sm text-slate-500">No quotations yet.</p>
        </Card>
      )}
      <ul className="space-y-3">
        {(quotes.data ?? []).map((quote) => (
          <li key={quote.id}>
            <QuoteCard quote={quote} clientName={names[quote.client_id] ?? "a client"} reload={quotes.reload} />
          </li>
        ))}
      </ul>
    </div>
  );
}
