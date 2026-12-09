"use client";

import { FormEvent, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormField } from "@/components/ui/FormField";
import { InlineError } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Project, createProject, editProject, listClients, listProjects } from "@/lib/api/delivery";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { STATUS_WORDS } from "@/lib/paise";
import { useAction, useLoad } from "../useLoad";

const STATUSES = ["planned", "in_progress", "on_hold", "completed", "cancelled"];

function ProjectRow({ project, clientName, reload }: { project: Project; clientName: string; reload: () => Promise<void> }) {
  const { getAccessToken } = useLocalAuth();
  const { busy, error, run } = useAction(reload);
  const [status, setStatus] = useState(project.status);
  const [note, setNote] = useState(project.status_note ?? "");
  const [due, setDue] = useState(project.due_on ?? "");

  return (
    <Card className="p-4">
      <form
        className="space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          void run(() =>
            editProject(getAccessToken(), project.id, { status, status_note: note, ...(due ? { due_on: due } : {}) })
          );
        }}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <span>
            <span className="font-semibold">{project.name}</span> <span className="text-slate-500">for {clientName}</span>
          </span>
          <Badge tone={project.status === "completed" ? "success" : "neutral"}>{STATUS_WORDS[project.status]}</Badge>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <FormField label="Status">
            <Select value={status} onChange={(e) => setStatus(e.target.value)}>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {STATUS_WORDS[s]}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label="Due date">
            <Input type="date" value={due} onChange={(e) => setDue(e.target.value)} />
          </FormField>
          <FormField label="Note the client sees">
            <Input maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} />
          </FormField>
        </div>
        <div className="flex items-center gap-3">
          <Button type="submit" disabled={busy}>
            Save
          </Button>
          {error && (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          )}
        </div>
      </form>
    </Card>
  );
}

export default function ProjectsPage() {
  const projects = useLoad(listProjects);
  const clients = useLoad(listClients);
  const [form, setForm] = useState({ client_id: "", name: "", description: "", due_on: "", fee_inr: "" });
  const { busy, error, run } = useAction(projects.reload);

  const names = Object.fromEntries((clients.data ?? []).map((c) => [c.id, c.company]));

  function add(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await createProject(projects.token(), {
        client_id: form.client_id,
        name: form.name,
        ...(form.description ? { description: form.description } : {}),
        ...(form.due_on ? { due_on: form.due_on } : {}),
        ...(form.fee_inr ? { fee_inr: Number(form.fee_inr) } : {}),
      });
      setForm({ client_id: form.client_id, name: "", description: "", due_on: "", fee_inr: "" });
    });
  }

  return (
    <div className="max-w-3xl">
      <h1 className="mb-1 text-2xl font-semibold">Projects</h1>
      <p className="mb-6 text-sm text-slate-500">
        What you are building for each client. The client sees the name, description, status, due date and the note
        you write here.
      </p>
      {(projects.error || clients.error) && (
        <Card className="mb-4">
          <InlineError
            message={projects.error ?? clients.error ?? ""}
            onRetry={() => {
              void projects.reload();
              void clients.reload();
            }}
          />
        </Card>
      )}
      <Card className="mb-6">
        <form onSubmit={add} className="space-y-3">
          <h2 className="text-sm font-semibold">New project</h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <FormField label="Client">
              <Select required value={form.client_id} onChange={(e) => setForm({ ...form, client_id: e.target.value })}>
                <option value="">Choose…</option>
                {(clients.data ?? []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.company}
                  </option>
                ))}
              </Select>
            </FormField>
            <FormField label="Project name">
              <Input required maxLength={200} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </FormField>
            <FormField label="Due date">
              <Input type="date" value={form.due_on} onChange={(e) => setForm({ ...form, due_on: e.target.value })} />
            </FormField>
            <FormField label="Agreed fee (₹, your reference)">
              <Input type="number" min={0} step={1} value={form.fee_inr} onChange={(e) => setForm({ ...form, fee_inr: e.target.value })} />
            </FormField>
          </div>
          <FormField label="Description the client sees">
            <textarea
              rows={2}
              maxLength={3000}
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </FormField>
          {error && (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          )}
          <Button type="submit" disabled={busy}>
            Add project
          </Button>
        </form>
      </Card>
      {!projects.data && !projects.error && <p className="text-sm text-slate-500">Loading...</p>}
      {projects.data?.length === 0 && (
        <Card>
          <p className="text-sm text-slate-500">No projects yet.</p>
        </Card>
      )}
      <ul className="space-y-3">
        {(projects.data ?? []).map((project) => (
          <li key={project.id}>
            <ProjectRow project={project} clientName={names[project.client_id] ?? "a client"} reload={projects.reload} />
          </li>
        ))}
      </ul>
    </div>
  );
}
