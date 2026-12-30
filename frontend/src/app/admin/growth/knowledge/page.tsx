"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import type { Knowledge } from "@/lib/api/growth";
import {
  Empty,
  Feedback,
  Loading,
  SafeLink,
  Section,
  textareaClass,
  useGrowth,
  words,
} from "../ui";

type Entry = Knowledge["items"][number];
const BLANK: Entry = {
  id: "",
  category: "product",
  title: "",
  content: "",
  source_url: "",
  approved: true,
};

export default function KnowledgePage() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [editing, setEditing] = useState<Entry>(BLANK);
  const { data, error, actionError, notice, busy, reload, send } =
    useGrowth<Knowledge>(`/knowledge?${new URLSearchParams({ q, category })}`);
  if (!data) return <Loading error={error} onRetry={reload} />;

  const save = async () => {
    const body = {
      category: editing.category,
      title: editing.title,
      content: editing.content,
      source_url: editing.source_url || null,
      approved: editing.approved,
    };
    const target = editing.id ? `/knowledge/${editing.id}` : "/knowledge";
    if (await send(target, editing.id ? "PUT" : "POST", body, "Saved."))
      setEditing(BLANK);
  };

  return (
    <div className="space-y-4">
      <Feedback error={actionError} notice={notice} />
      <Section title={editing.id ? "Edit entry" : "Teach the agents something"}>
        <p className="mb-3 text-xs text-slate-500">
          Only approved entries are given to the agents. Product facts, pricing,
          objections and your own feedback belong here.
        </p>
        <div className="grid gap-3 md:grid-cols-2">
          <FormField label="Category">
            <Select
              value={editing.category}
              onChange={(e) =>
                setEditing({ ...editing, category: e.target.value })
              }
            >
              {data.categories.map((c) => (
                <option key={c} value={c}>
                  {words(c)}
                </option>
              ))}
            </Select>
          </FormField>
          <FormField label="Title">
            <Input
              value={editing.title}
              onChange={(e) =>
                setEditing({ ...editing, title: e.target.value })
              }
            />
          </FormField>
        </div>
        <div className="mt-3 space-y-3">
          <FormField label="What the agents should know">
            <textarea
              rows={4}
              maxLength={8000}
              className={textareaClass}
              value={editing.content}
              onChange={(e) =>
                setEditing({ ...editing, content: e.target.value })
              }
            />
          </FormField>
          <FormField label="Source web address (optional)">
            <Input
              value={editing.source_url ?? ""}
              onChange={(e) =>
                setEditing({ ...editing, source_url: e.target.value })
              }
            />
          </FormField>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={editing.approved}
              onChange={(e) =>
                setEditing({ ...editing, approved: e.target.checked })
              }
            />
            Approved for the agents to use
          </label>
          <div className="flex gap-2">
            <Button
              disabled={
                busy || !editing.title.trim() || !editing.content.trim()
              }
              onClick={() => void save()}
            >
              Save
            </Button>
            {editing.id && (
              <Button variant="ghost" onClick={() => setEditing(BLANK)}>
                Cancel
              </Button>
            )}
          </div>
        </div>
      </Section>

      <Section title="Knowledge base">
        <div className="mb-3 grid gap-2 md:grid-cols-[1fr_14rem]">
          <Input
            aria-label="Search knowledge"
            placeholder="Search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          <Select
            aria-label="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="">All categories</option>
            {data.categories.map((c) => (
              <option key={c} value={c}>
                {words(c)}
              </option>
            ))}
          </Select>
        </div>
        {data.items.length === 0 ? (
          <Empty>Nothing saved yet.</Empty>
        ) : (
          <ul className="divide-y divide-slate-100">
            {data.items.map((item) => (
              <li key={item.id} className="py-2 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium">{item.title}</span>
                  <span className="flex items-center gap-1 text-xs text-slate-500">
                    {words(item.category)}
                    {!item.approved && " · not approved"}
                    <Button variant="ghost" onClick={() => setEditing(item)}>
                      Edit
                    </Button>
                    <Button
                      variant="ghost"
                      onClick={() =>
                        window.confirm(`Delete "${item.title}"?`) &&
                        void send(`/knowledge/${item.id}`, "DELETE")
                      }
                    >
                      Delete
                    </Button>
                  </span>
                </div>
                <p className="whitespace-pre-wrap text-slate-700">
                  {item.content}
                </p>
                {item.source_url && <SafeLink url={item.source_url} />}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
