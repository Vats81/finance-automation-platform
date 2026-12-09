import { ApiError, apiFetch } from "@/lib/api/client";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export interface Item {
  description: string;
  quantity: number;
  unit_price_inr: number;
}

export interface Totals {
  subtotal_paise: number;
  gst_paise: number;
  total_paise: number;
}

export interface BusinessProfile {
  legal_name: string;
  address: string;
  gstin: string;
  pan: string;
  payment_instructions: string;
  default_terms: string;
}

export interface Client {
  id: string;
  company: string;
  contact_name: string;
  email: string;
  phone: string | null;
  gstin: string | null;
  address: string | null;
  lead_id: string | null;
}

export interface PortalUser {
  user_id: string;
  email: string;
  display_name: string;
}

export interface Project {
  id: string;
  client_id: string;
  name: string;
  service_slug: string | null;
  description: string | null;
  status: string;
  status_note: string | null;
  start_on: string | null;
  due_on: string | null;
  fee_inr: number | null;
}

export interface Quote {
  id: string;
  number: string | null;
  client_id: string;
  project_id: string | null;
  title: string;
  status: string;
  valid_until: string | null;
  gst_percent: number;
  items: Item[];
  intro: string | null;
  terms: string | null;
  totals: Totals;
}

export interface Payment {
  id: string;
  amount_paise: number;
  paid_on: string;
  method: string;
  reference: string | null;
}

export interface Invoice {
  id: string;
  number: string | null;
  client_id: string;
  project_id: string | null;
  quote_id: string | null;
  status: string;
  payment_status: string;
  issue_date: string | null;
  due_date: string | null;
  gst_percent: number;
  items: Item[];
  notes: string | null;
  totals: Totals;
  paid_paise: number;
  balance_paise: number;
  payments: Payment[];
}

export interface Overview {
  clients: number;
  active_projects: number;
  quotes_issued: number;
  quotes_accepted: number;
  quote_value_open_paise: number;
  invoiced_paise: number;
  received_paise: number;
  outstanding_paise: number;
  overdue_paise: number;
}

export interface Portal {
  client: Client;
  projects: Project[];
  quotes: Quote[];
  invoices: Invoice[];
  business_name: string;
}

type Token = string | null;
const json = (body: unknown) => ({ body: JSON.stringify(body) });
const send = (method: string, body?: unknown): RequestInit => ({ method, ...(body === undefined ? {} : json(body)) });

export const getProfile = (t: Token) => apiFetch<BusinessProfile>("/admin/business-profile", t);
export const saveProfile = (t: Token, body: BusinessProfile) =>
  apiFetch<BusinessProfile>("/admin/business-profile", t, send("PUT", body));
export const getOverview = (t: Token) => apiFetch<Overview>("/admin/finance-overview", t);

export const listClients = (t: Token) => apiFetch<Client[]>("/admin/clients", t);
export const createClient = (t: Token, body: Pick<Client, "company" | "contact_name" | "email"> & Partial<Client>) =>
  apiFetch<Client>("/admin/clients", t, send("POST", body));
export const editClient = (t: Token, id: string, body: Partial<Client>) =>
  apiFetch<Client>(`/admin/clients/${id}`, t, send("PATCH", body));
export const makeClientFromLead = (t: Token, leadId: string) =>
  apiFetch<Client>(`/admin/leads/${leadId}/client`, t, send("POST"));
export const listPortalUsers = (t: Token, id: string) => apiFetch<PortalUser[]>(`/admin/clients/${id}/portal-users`, t);
export const grantPortal = (t: Token, id: string, email: string) =>
  apiFetch<PortalUser[]>(`/admin/clients/${id}/portal-users`, t, send("POST", { email }));
export const revokePortal = (t: Token, id: string, userId: string) =>
  apiFetch<void>(`/admin/clients/${id}/portal-users/${userId}`, t, send("DELETE"));

export const listProjects = (t: Token) => apiFetch<Project[]>("/admin/projects", t);
export const createProject = (t: Token, body: Partial<Project> & { client_id: string; name: string }) =>
  apiFetch<Project>("/admin/projects", t, send("POST", body));
export const editProject = (t: Token, id: string, body: Partial<Project>) =>
  apiFetch<Project>(`/admin/projects/${id}`, t, send("PATCH", body));

export type QuoteInput = { title: string; items: Item[]; gst_percent: number; valid_until?: string; intro?: string; terms?: string };
export const listQuotes = (t: Token) => apiFetch<Quote[]>("/admin/quotes", t);
export const createQuote = (t: Token, body: QuoteInput & { client_id: string }) =>
  apiFetch<Quote>("/admin/quotes", t, send("POST", body));
export const draftQuoteFromLead = (t: Token, leadId: string) =>
  apiFetch<Quote>(`/admin/leads/${leadId}/quote-draft`, t, send("POST"));
export const editQuote = (t: Token, id: string, body: Partial<QuoteInput>) =>
  apiFetch<Quote>(`/admin/quotes/${id}`, t, send("PATCH", body));
export const quoteAction = (t: Token, id: string, action: "issue" | "withdraw") =>
  apiFetch<Quote>(`/admin/quotes/${id}/${action}`, t, send("POST"));
export const deleteQuote = (t: Token, id: string) => apiFetch<void>(`/admin/quotes/${id}`, t, send("DELETE"));
export const invoiceFromQuote = (t: Token, id: string) => apiFetch<Invoice>(`/admin/quotes/${id}/invoice`, t, send("POST"));

export type InvoiceInput = { items: Item[]; gst_percent: number; issue_date?: string; due_date?: string; notes?: string };
export const listInvoices = (t: Token) => apiFetch<Invoice[]>("/admin/invoices", t);
export const createInvoice = (t: Token, body: InvoiceInput & { client_id: string }) =>
  apiFetch<Invoice>("/admin/invoices", t, send("POST", body));
export const editInvoice = (t: Token, id: string, body: Partial<InvoiceInput>) =>
  apiFetch<Invoice>(`/admin/invoices/${id}`, t, send("PATCH", body));
export const invoiceAction = (t: Token, id: string, action: "issue" | "void") =>
  apiFetch<Invoice>(`/admin/invoices/${id}/${action}`, t, send("POST"));
export const deleteInvoice = (t: Token, id: string) => apiFetch<void>(`/admin/invoices/${id}`, t, send("DELETE"));
export const recordPayment = (t: Token, id: string, body: Omit<Payment, "id">) =>
  apiFetch<Invoice>(`/admin/invoices/${id}/payments`, t, send("POST", body));
export const removePayment = (t: Token, id: string, paymentId: string) =>
  apiFetch<Invoice>(`/admin/invoices/${id}/payments/${paymentId}`, t, send("DELETE"));

export const getPortal = (t: Token) => apiFetch<Portal>("/portal/me", t);
export const respondToQuote = (t: Token, id: string, accept: boolean) =>
  apiFetch<Quote>(`/portal/quotes/${id}/respond`, t, send("POST", { accept }));

/** Fetches a PDF with the login attached and opens it in a new tab (a plain link cannot carry the login). */
export async function openPdf(token: Token, path: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/v1${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    throw new ApiError(problem?.detail ?? response.statusText, response.status, problem?.error_code ?? "unknown_error");
  }
  const url = URL.createObjectURL(await response.blob());
  window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
