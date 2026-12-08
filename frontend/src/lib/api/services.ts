import { apiFetch } from "@/lib/api/client";

export interface SubmitLead {
  name: string;
  company: string;
  email: string;
  phone?: string;
  industry: string;
  company_size?: string;
  challenges?: string;
  existing_tools?: string;
  services: string[];
  budget?: string;
  timeline?: string;
  preferred_date?: string;
  preferred_slot?: string;
  source?: string;
  consent: boolean;
  website?: string; // honeypot, empty from a real person
}

export interface Lead extends Omit<SubmitLead, "consent" | "website"> {
  id: string;
  status: string;
  score: number;
  score_reasons: string[];
  temperature: "hot" | "warm" | "cold";
  next_statuses: string[];
  notes: string | null;
  follow_up_on: string | null;
  estimated_value_inr: number | null;
  created_at: string;
}

export interface LeadChange {
  status?: string;
  notes?: string;
  follow_up_on?: string;
  clear_follow_up?: boolean;
  estimated_value_inr?: number;
}

export interface Pipeline {
  total_leads: number;
  qualified_leads: number;
  open_leads: number;
  won_leads: number;
  lost_leads: number;
  conversion_rate: number | null;
  follow_ups_due: number;
  open_value_inr: number;
  won_value_inr: number;
  by_status: Record<string, number>;
  by_source: Record<string, number>;
  by_industry: Record<string, number>;
}

export interface AdminOffering {
  slug: string;
  name: string;
  starting_price_inr: number;
  timeline: string;
  is_published: boolean;
}

export const submitLead = (body: SubmitLead) =>
  apiFetch<{ received: boolean }>("/leads", null, { method: "POST", body: JSON.stringify(body) });

export const listLeads = (token: string | null) => apiFetch<Lead[]>("/admin/leads", token);
export const getPipeline = (token: string | null) => apiFetch<Pipeline>("/admin/pipeline", token);
export const updateLead = (token: string | null, id: string, change: LeadChange) =>
  apiFetch<Lead>(`/admin/leads/${id}`, token, { method: "PATCH", body: JSON.stringify(change) });
export const deleteLead = (token: string | null, id: string) =>
  apiFetch<void>(`/admin/leads/${id}`, token, { method: "DELETE" });
export const leadHistory = (token: string | null, id: string) =>
  apiFetch<{ detail: string; created_at: string }[]>(`/admin/leads/${id}/history`, token);

export const listOfferings = (token: string | null) => apiFetch<AdminOffering[]>("/admin/service-offerings", token);
export const saveOffering = (token: string | null, offering: AdminOffering) =>
  apiFetch<AdminOffering>(`/admin/service-offerings/${offering.slug}`, token, {
    method: "PUT",
    body: JSON.stringify({
      starting_price_inr: offering.starting_price_inr,
      timeline: offering.timeline,
      is_published: offering.is_published,
    }),
  });
