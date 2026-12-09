"use client";

import { FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormField } from "@/components/ui/FormField";
import { errorMessage, InlineError } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { Client, PortalUser, createClient, grantPortal, listClients, listPortalUsers, revokePortal } from "@/lib/api/delivery";
import { useAction, useLoad } from "../useLoad";

function PortalAccess({ client }: { client: Client }) {
  const { data: users, error, reload, token } = useLoad((t) => listPortalUsers(t, client.id));
  const { busy, error: actionError, run } = useAction(reload);
  const [email, setEmail] = useState(client.email);

  return (
    <div className="space-y-3 border-t border-slate-100 pt-3">
      <h3 className="text-sm font-semibold">Client portal logins</h3>
      <p className="text-xs text-slate-500">
        The person first creates a login at /app/signup and verifies their email. Then enter that email here. They
        sign in at /app/login and open /client-portal. We send nothing automatically: tell them yourself.
      </p>
      {error && <InlineError message={error} onRetry={() => void reload()} />}
      <ul className="space-y-1 text-sm">
        {(users ?? []).map((user: PortalUser) => (
          <li key={user.user_id} className="flex items-center justify-between gap-2">
            <span className="break-all">{user.email}</span>
            <Button variant="danger" disabled={busy} onClick={() => void run(() => revokePortal(token(), client.id, user.user_id))}>
              Remove access
            </Button>
          </li>
        ))}
        {users?.length === 0 && <li className="text-slate-500">No one has access yet.</li>}
      </ul>
      <form
        className="flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void run(() => grantPortal(token(), client.id, email));
        }}
      >
        <label className="min-w-0 flex-1 text-xs text-slate-500">
          Email of their login
          <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <Button type="submit" disabled={busy}>
          Give access
        </Button>
      </form>
      {actionError && (
        <p role="alert" className="text-sm text-red-600">
          {actionError}
        </p>
      )}
    </div>
  );
}

function ClientCard({ client }: { client: Client }) {
  const [open, setOpen] = useState(false);
  return (
    <Card className="p-4">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex w-full flex-wrap items-center justify-between gap-2 text-left text-sm"
      >
        <span className="font-semibold">{client.company}</span>
        <span className="text-slate-500">
          {client.contact_name}, {client.email}
        </span>
      </button>
      {open && (
        <div className="mt-3 space-y-3">
          <dl className="grid grid-cols-1 gap-1 text-sm sm:grid-cols-2">
            {client.phone && <div>Phone: {client.phone}</div>}
            {client.gstin && <div>GSTIN: {client.gstin}</div>}
            {client.address && <div className="sm:col-span-2">Address: {client.address}</div>}
          </dl>
          <PortalAccess client={client} />
        </div>
      )}
    </Card>
  );
}

export default function ClientsPage() {
  const { data, error, reload, token } = useLoad(listClients);
  const [form, setForm] = useState({ company: "", contact_name: "", email: "", phone: "", gstin: "", address: "" });
  const [formError, setFormError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);

  useEffect(() => setFormError(null), [form]);

  async function add(event: FormEvent) {
    event.preventDefault();
    try {
      await createClient(token(), {
        company: form.company,
        contact_name: form.contact_name,
        email: form.email,
        phone: form.phone || null,
        gstin: form.gstin || null,
        address: form.address || null,
      });
      setForm({ company: "", contact_name: "", email: "", phone: "", gstin: "", address: "" });
      setAdding(false);
      await reload();
    } catch (err) {
      setFormError(errorMessage(err));
    }
  }

  const set = (field: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [field]: e.target.value });

  return (
    <div className="max-w-3xl">
      <h1 className="mb-1 text-2xl font-semibold">Clients</h1>
      <p className="mb-6 text-sm text-slate-500">
        People and businesses you do paid work for. A client can be made from a lead on the Leads screen, or added here.
      </p>
      {error && (
        <Card className="mb-4">
          <InlineError message={error} onRetry={() => void reload()} />
        </Card>
      )}
      <div className="mb-4">
        {adding ? (
          <Card>
            <form onSubmit={add} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <FormField label="Company">
                  <Input required maxLength={200} value={form.company} onChange={set("company")} />
                </FormField>
                <FormField label="Contact person">
                  <Input required maxLength={200} value={form.contact_name} onChange={set("contact_name")} />
                </FormField>
                <FormField label="Email">
                  <Input required type="email" value={form.email} onChange={set("email")} />
                </FormField>
                <FormField label="Phone">
                  <Input maxLength={30} pattern="[0-9+()\- ]*" value={form.phone} onChange={set("phone")} />
                </FormField>
                <FormField label="GSTIN">
                  <Input maxLength={20} value={form.gstin} onChange={set("gstin")} />
                </FormField>
                <FormField label="Address">
                  <Input maxLength={500} value={form.address} onChange={set("address")} />
                </FormField>
              </div>
              {formError && (
                <p role="alert" className="text-sm text-red-600">
                  {formError}
                </p>
              )}
              <div className="flex gap-2">
                <Button type="submit">Add client</Button>
                <Button type="button" variant="ghost" onClick={() => setAdding(false)}>
                  Cancel
                </Button>
              </div>
            </form>
          </Card>
        ) : (
          <Button onClick={() => setAdding(true)}>Add a client</Button>
        )}
      </div>
      {!data && !error && <p className="text-sm text-slate-500">Loading...</p>}
      {data?.length === 0 && <Card><p className="text-sm text-slate-500">No clients yet.</p></Card>}
      <ul className="space-y-3">
        {(data ?? []).map((client) => (
          <li key={client.id}>
            <ClientCard client={client} />
          </li>
        ))}
      </ul>
    </div>
  );
}
