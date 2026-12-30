// What the AI Growth Center API returns. Dates are ISO strings.
import { apiFetch } from "@/lib/api/client";

export interface Kpis {
  total_leads: number;
  qualified_leads: number;
  emails_sent: number;
  replies: number;
  positive_responses: number;
  reply_rate: number | null;
  demos_scheduled: number;
  active_opportunities: number;
  pipeline_value_inr: number;
  customers_acquired: number;
  mrr_inr: number;
  cac_inr: number | null;
  ai_cost_usd_month: number;
  ai_tokens_month: number;
  ai_calls_without_price: number;
  pipeline_by_stage: Record<string, number>;
}

export interface Schedule {
  type: "daily" | "interval";
  days: number[];
  time?: string;
  every_minutes?: number;
  business_hours?: boolean;
}

export interface Agent {
  key: string;
  name: string;
  description: string;
  tools: string[];
  approval_note: string;
  status: string;
  enabled: boolean;
  mode: "draft" | "approval" | "autonomous";
  instructions: string;
  provider: string;
  model: string;
  schedule: Schedule;
  daily_run_limit: number;
  daily_token_limit: number;
  daily_budget_usd: number;
  config: Record<string, unknown>;
  last_run_at: string | null;
  next_run_at: string | null;
  queued: number;
  waiting_approval: number;
  completed_30d: number;
  failed_30d: number;
  last_summary: string | null;
}

export interface Task {
  id: string;
  agent_key: string;
  kind: string;
  status: string;
  error: string | null;
  attempts: number;
  created_at: string;
  run_after: string;
}

export interface Execution {
  id: string;
  agent_key: string;
  status: string;
  summary: string | null;
  error: string | null;
  steps: { at: string; message: string }[];
  started_at: string;
  finished_at: string | null;
}

export interface Action {
  id: string;
  title: string;
  detail: string;
  priority: number;
  source: string;
}

export interface Integration {
  name: string;
  ready: boolean;
  detail: string;
  setup: string;
}

export interface Overview {
  kpis: Kpis;
  series: { day: string; sent: number; replies: number }[];
  agents: Agent[];
  actions: Action[];
  pending_approvals: number;
  emergency_stop: boolean;
  integrations: Integration[];
}

export interface AgentDetail {
  agent: Agent;
  tasks: Task[];
  executions: Execution[];
  usage_24h: { tokens: number; cost_usd: number };
  providers: string[];
  known_models: string[];
}

export interface Lead {
  id: string;
  company: string;
  location: string;
  website: string | null;
  contact_name: string;
  role: string;
  email: string;
  email_status: string;
  phone: string;
  segment: string;
  source: string;
  source_urls: string[];
  context: string;
  pain_points: string[];
  score: number;
  score_reasons: string[];
  status: string;
  created_at: string;
}

export interface Message {
  id: string;
  lead_id: string;
  email?: string;
  direction: "outbound" | "inbound";
  step: number | null;
  subject: string;
  body: string;
  status: string;
  category: string | null;
  scheduled_for: string | null;
  sent_at: string | null;
  error: string | null;
  created_at: string;
}

export interface Activity {
  id: string;
  kind: string;
  actor: string;
  detail: string;
  created_at: string;
}

export interface LeadDetail {
  lead: Lead;
  company: {
    name: string;
    location: string;
    website: string | null;
    size: string;
    industry: string;
  } | null;
  messages: Message[];
  history: Activity[];
}

export interface Campaign {
  id: string;
  name: string;
  segment: string;
  status: "active" | "paused";
  sent: number;
  replies: number;
}

export interface Template {
  id: string;
  segment: string;
  step: number;
  name: string;
  subject: string;
  body: string;
  active: boolean;
}

export interface Suppression {
  id: string;
  value: string;
  reason: string;
}

export interface OutreachData {
  counts: Record<string, number>;
  messages: Message[];
  campaigns: Campaign[];
  templates: Template[];
  suppressions: Suppression[];
}

export interface Deal {
  id: string;
  lead_id: string;
  stage: string;
  value_inr: number | null;
  mrr_inr: number | null;
  requirements: Record<string, string>;
  next_action: string | null;
  expected_close: string | null;
  lost_reason: string | null;
  demo_at: string | null;
  demo_event: string;
  last_activity_at: string;
}

export interface PipelineData {
  stages: string[];
  items: (Deal & { email: string; company: string; contact_name: string })[];
  services: { slug: string; name: string; starting_price_inr: number | null }[];
}

export interface SalesDocument {
  id: string;
  kind: string;
  title: string;
  body: string;
  amount_inr: number | null;
  discount_pct: number;
  status: string;
}

export interface DealDetail extends LeadDetail {
  opportunity: Deal;
  documents: SalesDocument[];
  suggested_plan: string;
}

export interface Approval {
  id: string;
  kind: string;
  title: string;
  body: string;
  status: string;
  requested_by: string;
  note: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface Research {
  id: string;
  kind: string;
  subject: string;
  title: string;
  summary: string;
  source_url: string | null;
  retrieved_at: string;
  confidence: string;
  is_fact: boolean;
}

export interface Report {
  id: string;
  kind: string;
  title: string;
  body: string;
  created_at: string;
}

export interface ActivityLog {
  audit: {
    id: string;
    actor: string;
    action: string;
    ref: string | null;
    created_at: string;
  }[];
  history: Activity[];
  executions: Execution[];
}

export interface Knowledge {
  categories: string[];
  items: {
    id: string;
    category: string;
    title: string;
    content: string;
    source_url: string | null;
    approved: boolean;
  }[];
}

export interface GrowthSettings {
  emergency_stop: boolean;
  sender_domain: string;
  sender_name: string;
  daily_send_limit: number;
  send_days: number[];
  send_time: string;
  follow_up_1_days: number;
  follow_up_2_days: number;
  max_follow_ups: number;
  business_start: string;
  business_end: string;
  global_daily_budget_usd: number;
  global_daily_tokens: number;
  approval_over_usd: number;
  ai_calls_per_minute: number;
  fallback_provider: string;
  fallback_model: string;
  prices: Record<string, number[]>;
  usd_to_inr: number;
  monthly_marketing_spend_inr: number;
  report_email: string;
  retention_days: number;
}

export interface SettingsData {
  settings: GrowthSettings;
  integrations: Integration[];
  providers: string[];
}

/** The public link at the bottom of every email. */
export const unsubscribe = (token: string) =>
  apiFetch<void>("/public/outreach/unsubscribe", null, {
    method: "POST",
    body: JSON.stringify({ token }),
  });
