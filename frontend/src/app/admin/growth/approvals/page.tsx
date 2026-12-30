"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { Approval } from "@/lib/api/growth";
import {
  Empty,
  Feedback,
  Loading,
  Section,
  Status,
  textareaClass,
  useGrowth,
  when,
  words,
} from "../ui";

/** The kinds whose text the owner can change before it goes. */
const EDITABLE = ["email", "reply", "proposal", "quotation", "discount"];

export default function ApprovalsPage() {
  const [status, setStatus] = useState("pending");
  const { data, error, actionError, busy, reload, send } = useGrowth<
    Approval[]
  >(`/approvals?status=${status}`);
  return (
    <div className="space-y-4">
      <Feedback error={actionError} />
      <div className="flex gap-2">
        {["pending", "approved", "rejected"].map((s) => (
          <Button
            key={s}
            variant={status === s ? "primary" : "secondary"}
            onClick={() => setStatus(s)}
          >
            {s.charAt(0).toUpperCase() + s.slice(1)}
          </Button>
        ))}
      </div>
      <Section title={`Approval center: ${status}`}>
        {!data ? (
          <Loading error={error} onRetry={reload} />
        ) : data.length === 0 ? (
          <Empty>Nothing here.</Empty>
        ) : (
          <ul className="space-y-3">
            {data.map((a) => (
              <Item
                key={a.id}
                approval={a}
                busy={busy}
                onDecide={(approve, body, note) =>
                  void send(`/approvals/${a.id}`, "POST", {
                    approve,
                    body,
                    note,
                  })
                }
              />
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}

function Item({
  approval: a,
  busy,
  onDecide,
}: {
  approval: Approval;
  busy: boolean;
  onDecide: (approve: boolean, body: string | undefined, note: string) => void;
}) {
  const [body, setBody] = useState(a.body);
  const [note, setNote] = useState("");
  const pending = a.status === "pending";
  return (
    <li className="rounded-md border border-slate-200 p-3">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <Status value={a.status} />
        <span className="text-xs uppercase text-slate-500">
          {words(a.kind)}
        </span>
        <span className="font-medium">{a.title}</span>
        <span className="ml-auto text-xs text-slate-400">
          {words(a.requested_by)} · {when(a.created_at)}
        </span>
      </div>
      {pending && EDITABLE.includes(a.kind) ? (
        <textarea
          rows={8}
          aria-label={a.title}
          className={`${textareaClass} mt-2`}
          value={body}
          onChange={(e) => setBody(e.target.value)}
        />
      ) : (
        <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">
          {a.body}
        </p>
      )}
      {pending ? (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Button
            disabled={busy}
            onClick={() =>
              onDecide(true, body === a.body ? undefined : body, note)
            }
          >
            Approve
          </Button>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => onDecide(false, undefined, note)}
          >
            Reject
          </Button>
          <Input
            aria-label="Note"
            placeholder="Note (optional)"
            className="!w-72"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
      ) : (
        <p className="mt-1 text-xs text-slate-500">
          Decided {when(a.decided_at)}
          {a.note ? ` · ${a.note}` : ""}
        </p>
      )}
    </li>
  );
}
