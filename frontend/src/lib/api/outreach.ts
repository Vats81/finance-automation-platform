import { apiFetch } from "@/lib/api/client";

export type Segment = "firm" | "shop" | "services";

export interface OutreachSettings {
  enabled: boolean;
  daily_limit: number;
  follow_up_days: number;
  use_ai: boolean;
  sender_name: string;
  templates: Record<Segment, { subject: string; body: string }>;
}

export interface Prospect {
  id: string;
  email: string;
  name: string;
  segment: Segment;
  context: string;
  status: string;
  first_sent_at: string | null;
  follow_up_sent_at: string | null;
  last_error: string | null;
}

export interface OutreachOverview {
  settings: OutreachSettings;
  sent_today: number;
  connector_ready: boolean;
  ai_ready: boolean;
  prospects: Prospect[];
}

export interface OutreachEmail {
  id: string;
  kind: "first" | "follow_up";
  to: string;
  subject: string;
  body: string;
}

export interface ImportResult {
  added: number;
  already_listed: number;
  ignored: number;
}

const BASE = "/admin/outreach";

const send = (method: string, body?: unknown): RequestInit => ({
  method,
  body: body === undefined ? undefined : JSON.stringify(body),
});

export const getOutreach = (token: string | null) =>
  apiFetch<OutreachOverview>(BASE, token);

export const previewOutreach = (token: string | null) =>
  apiFetch<OutreachEmail[]>(`${BASE}/preview`, token);

export const saveOutreachSettings = (
  token: string | null,
  settings: OutreachSettings,
) => apiFetch<void>(`${BASE}/settings`, token, send("PUT", settings));

export const importProspects = (
  token: string | null,
  text: string,
  default_segment: Segment,
) =>
  apiFetch<ImportResult>(
    `${BASE}/prospects`,
    token,
    send("POST", { text, default_segment }),
  );

export const setProspectStatus = (
  token: string | null,
  id: string,
  status: "replied" | "opted_out",
) =>
  apiFetch<void>(`${BASE}/prospects/${id}`, token, send("PATCH", { status }));

export const deleteProspect = (token: string | null, id: string) =>
  apiFetch<void>(`${BASE}/prospects/${id}`, token, send("DELETE"));

export const unsubscribe = (token: string) =>
  apiFetch<void>("/public/outreach/unsubscribe", null, send("POST", { token }));
