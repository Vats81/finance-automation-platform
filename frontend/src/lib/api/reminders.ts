import { apiFetch } from "@/lib/api/client";

export type ReminderBill = { invoice_number: string; outstanding: number; days_late: number; is_new: boolean };

export type Reminder = {
  customer_id: string;
  name: string;
  email: string | null;
  phone: string | null;
  total: number;
  bills: ReminderBill[];
  subject: string;
  body: string;
  last_reminded_at: string | null;
};

export type ReminderQueue = {
  ready: Reminder[];
  already_reminded: number;
  not_late_yet: number;
  without_customer: number;
  credit_days: number;
  stage_days: number[];
  email_available: boolean;
};

export function getReminders(token: string | null, businessId: string, language: string): Promise<ReminderQueue> {
  return apiFetch<ReminderQueue>(`/businesses/${businessId}/reminders?language=${language}`, token);
}

export function sendReminder(
  token: string | null,
  businessId: string,
  body: { customer_id: string; channel: "email" | "whatsapp"; language: string }
): Promise<void> {
  return apiFetch<void>(`/businesses/${businessId}/reminders/send`, token, {
    method: "POST",
    body: JSON.stringify(body),
  });
}

export function saveReminderSettings(
  token: string | null,
  businessId: string,
  body: { credit_days: number; stage_days: number[] }
): Promise<void> {
  return apiFetch<void>(`/businesses/${businessId}/reminders/settings`, token, {
    method: "PUT",
    body: JSON.stringify(body),
  });
}
