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
  Invoice,
  Item,
  createInvoice,
  deleteInvoice,
  editInvoice,
  getOverview,
  invoiceAction,
  listClients,
  listInvoices,
  openPdf,
  recordPayment,
  removePayment,
} from "@/lib/api/delivery";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { STATUS_WORDS, formatPaise } from "@/lib/paise";
import { useAction, useLoad } from "../useLoad";

const METHODS: [string, string][] = [
  ["bank_transfer", "Bank transfer"],
  ["upi", "UPI"],
  ["cash", "Cash"],
  ["cheque", "Cheque"],
  ["other", "Other"],
];

function PaymentForm({ invoice, token, run }: { invoice: Invoice; token: string | null; run: (a: () => Promise<unknown>) => Promise<void> }) {
  const [amount, setAmount] = useState("");
  const [paidOn, setPaidOn] = useState(new Date().toLocaleDateString("en-CA"));
  const [method, setMethod] = useState("upi");
  const [reference, setReference] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    const paise = Math.round(Number(amount) * 100);
    void run(async () => {
      await recordPayment(token, invoice.id, { amount_paise: paise, paid_on: paidOn, method, reference: reference || null });
      setAmount("");
      setReference("");
    });
  }

  return (
    <form onSubmit={submit} className="grid grid-cols-2 items-end gap-2 sm:grid-cols-5">
      <label className="text-xs text-slate-500">
        Amount received (₹)
        <Input required type="number" min={0.01} step={0.01} value={amount} onChange={(e) => setAmount(e.target.value)} />
      </label>
      <label className="text-xs text-slate-500">
        Date
        <Input required type="date" value={paidOn} onChange={(e) => setPaidOn(e.target.value)} />
      </label>
      <label className="text-xs text-slate-500">
        How
        <Select value={method} onChange={(e) => setMethod(e.target.value)}>
          {METHODS.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
      </label>
      <label className="text-xs text-slate-500">
        Reference
        <Input maxLength={100} value={reference} onChange={(e) => setReference(e.target.value)} />
      </label>
      <Button type="submit">Record payment</Button>
    </form>
  );
}

function InvoiceCard({ invoice, clientName, reload }: { invoice: Invoice; clientName: string; reload: () => Promise<void> }) {
  const { getAccessToken } = useLocalAuth();
  const { busy, error, run, setError } = useAction(reload);
  const [open, setOpen] = useState(invoice.status === "draft" || invoice.payment_status !== "paid");
  const [items, setItems] = useState<Item[]>(invoice.items);
  const [gst, setGst] = useState(invoice.gst_percent);
  const [dueDate, setDueDate] = useState(invoice.due_date ?? "");
  const [notes, setNotes] = useState(invoice.notes ?? "");
  const isDraft = invoice.status === "draft";
  const token = getAccessToken();

  const save = async () => {
    const problem = itemsProblem(items);
    if (problem) throw new Error(problem);
    return editInvoice(token, invoice.id, { items, gst_percent: gst, notes, ...(dueDate ? { due_date: dueDate } : {}) });
  };
  const shown = invoice.status === "void" ? "void" : isDraft ? "draft" : invoice.payment_status;

  return (
    <Card className="p-4">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex w-full flex-wrap items-center justify-between gap-2 text-left text-sm"
      >
        <span>
          <span className="font-semibold">{invoice.number ?? "Draft"}</span> <span className="text-slate-500">for {clientName}</span>
        </span>
        <span className="flex items-center gap-2">
          <span className="font-medium">{formatPaise(invoice.totals.total_paise)}</span>
          <Badge tone={shown === "paid" ? "success" : shown === "part_paid" ? "warning" : "neutral"}>{STATUS_WORDS[shown]}</Badge>
        </span>
      </button>

      {open && (
        <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
          <ItemsEditor
            items={items}
            gstPercent={gst}
            readOnly={!isDraft}
            onChange={(nextItems, nextGst) => {
              setItems(nextItems);
              setGst(nextGst);
            }}
          />
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <FormField label="Due date">
              <Input disabled={!isDraft} type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
            </FormField>
            <FormField label="Notes on the invoice">
              <Input disabled={!isDraft} maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} />
            </FormField>
          </div>

          {!isDraft && invoice.status === "issued" && (
            <div className="space-y-3 rounded-md bg-slate-50 p-3">
              <p className="text-sm">
                Received {formatPaise(invoice.paid_paise)}. Balance due <strong>{formatPaise(invoice.balance_paise)}</strong>
                {invoice.due_date && ` (due ${invoice.due_date})`}.
              </p>
              <ul className="space-y-1 text-sm">
                {invoice.payments.map((payment) => (
                  <li key={payment.id} className="flex flex-wrap items-center justify-between gap-2">
                    <span>
                      {payment.paid_on}: {formatPaise(payment.amount_paise)} by {payment.method.replace("_", " ")}
                      {payment.reference && ` (${payment.reference})`}
                    </span>
                    <Button
                      variant="ghost"
                      disabled={busy}
                      onClick={() => {
                        if (window.confirm("Remove this payment record?")) void run(() => removePayment(token, invoice.id, payment.id));
                      }}
                    >
                      Remove
                    </Button>
                  </li>
                ))}
              </ul>
              {invoice.balance_paise > 0 && <PaymentForm invoice={invoice} token={token} run={run} />}
              <p className="text-xs text-slate-500">Payments are records of money you have already received. Nothing is charged from here.</p>
            </div>
          )}

          <div className="flex flex-wrap gap-2">
            {isDraft && (
              <>
                <Button disabled={busy} variant="secondary" onClick={() => void run(save)}>
                  Save draft
                </Button>
                <Button
                  disabled={busy}
                  onClick={() => {
                    if (!window.confirm("Issue this invoice? It gets its number now, the client sees it in their portal, and it can no longer be edited.")) return;
                    void run(async () => {
                      await save();
                      await invoiceAction(token, invoice.id, "issue");
                    });
                  }}
                >
                  Issue invoice
                </Button>
                <Button
                  disabled={busy}
                  variant="danger"
                  onClick={() => {
                    if (window.confirm("Delete this draft? This cannot be undone.")) void run(() => deleteInvoice(token, invoice.id));
                  }}
                >
                  Delete draft
                </Button>
              </>
            )}
            {invoice.status === "issued" && invoice.payments.length === 0 && (
              <Button
                disabled={busy}
                variant="danger"
                onClick={() => {
                  if (window.confirm("Void this invoice? Its number stays used.")) void run(() => invoiceAction(token, invoice.id, "void"));
                }}
              >
                Void invoice
              </Button>
            )}
            <Button variant="ghost" onClick={() => openPdf(token, `/admin/invoices/${invoice.id}/pdf`).catch((err) => setError(err.message))}>
              Open PDF
            </Button>
          </div>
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

export default function InvoicesPage() {
  const invoices = useLoad(listInvoices);
  const clients = useLoad(listClients);
  const overview = useLoad(getOverview);
  const reloadAll = async () => {
    await Promise.all([invoices.reload(), overview.reload()]);
  };
  const { busy, error, run } = useAction(reloadAll);
  const [clientId, setClientId] = useState("");
  const [creating, setCreating] = useState(false);

  const names = Object.fromEntries((clients.data ?? []).map((c) => [c.id, c.company]));
  const o = overview.data;
  const stats: [string, string][] = o
    ? [
        ["Clients", String(o.clients)],
        ["Active projects", String(o.active_projects)],
        ["Quotations awaiting an answer", `${o.quotes_issued} (${formatPaise(o.quote_value_open_paise)})`],
        ["Quotations accepted", String(o.quotes_accepted)],
        ["Invoiced", formatPaise(o.invoiced_paise)],
        ["Received", formatPaise(o.received_paise)],
        ["Outstanding", formatPaise(o.outstanding_paise)],
        ["Overdue", formatPaise(o.overdue_paise)],
      ]
    : [];

  function create(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await createInvoice(invoices.token(), { client_id: clientId, items: [{ ...PLACEHOLDER_ITEM }], gst_percent: 0 });
      setCreating(false);
    });
  }

  return (
    <div className="max-w-3xl">
      <h1 className="mb-1 text-2xl font-semibold">Invoices and payments</h1>
      <p className="mb-6 text-sm text-slate-500">
        Money figures count issued invoices only. They show what you have recorded, not what is in your bank.
      </p>
      {(invoices.error || clients.error || overview.error) && (
        <Card className="mb-4">
          <InlineError
            message={invoices.error ?? clients.error ?? overview.error ?? ""}
            onRetry={() => {
              void invoices.reload();
              void clients.reload();
              void overview.reload();
            }}
          />
        </Card>
      )}
      {o && (
        <dl className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {stats.map(([label, value]) => (
            <Card key={label} className="p-4">
              <dt className="text-xs text-slate-500">{label}</dt>
              <dd className="text-lg font-semibold">{value}</dd>
            </Card>
          ))}
        </dl>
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
              <Button type="submit" disabled={busy}>
                Start a draft
              </Button>
              <Button type="button" variant="ghost" onClick={() => setCreating(false)}>
                Cancel
              </Button>
            </form>
          </Card>
        ) : (
          <Button onClick={() => setCreating(true)}>New invoice</Button>
        )}
        {error && (
          <p role="alert" className="mt-2 text-sm text-red-600">
            {error}
          </p>
        )}
      </div>
      {!invoices.data && !invoices.error && <p className="text-sm text-slate-500">Loading...</p>}
      {invoices.data?.length === 0 && (
        <Card>
          <p className="text-sm text-slate-500">No invoices yet.</p>
        </Card>
      )}
      <ul className="space-y-3">
        {(invoices.data ?? []).map((invoice) => (
          <li key={invoice.id}>
            <InvoiceCard invoice={invoice} clientName={names[invoice.client_id] ?? "a client"} reload={reloadAll} />
          </li>
        ))}
      </ul>
    </div>
  );
}
