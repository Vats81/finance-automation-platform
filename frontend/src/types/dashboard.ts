export interface DashboardSummaryResponse {
  total_revenue: string;
  total_expenses: string;
  net_profit: string;
  outstanding_receivables: string;
  total_purchases: string;
  outstanding_payables: string;
  gst_collected: string;
  period_start: string | null;
  period_end: string | null;
}

export interface DashboardTrendPoint {
  period_start: string;
  revenue: string;
  expenses: string;
}

export type DashboardGranularity = "day" | "week" | "month";

export interface DashboardTrendResponse {
  granularity: DashboardGranularity;
  points: DashboardTrendPoint[];
}

export type DashboardPeriod = "this_month" | "this_quarter" | "this_year" | "all_time";

import type { MessageKey } from "@/lib/i18n/messages";

/** The text for each period in the period pickers. */
export const PERIOD_KEYS: Record<DashboardPeriod, MessageKey> = {
  this_month: "dash.period.this_month",
  this_quarter: "dash.period.this_quarter",
  this_year: "dash.period.this_year",
  all_time: "dash.period.all_time",
};

export const DASHBOARD_PERIODS: { value: DashboardPeriod; label: string }[] = [
  { value: "this_month", label: "This month" },
  { value: "this_quarter", label: "This quarter" },
  { value: "this_year", label: "This year" },
  { value: "all_time", label: "All time" },
];

export interface BusinessHealthScoreResponse {
  // null when there isn't enough data to score at all.
  overall_score: number | null;
  label: string;
  breakdown: Record<string, number | null>;
}

export interface ForecastPoint {
  period_start: string;
  projected_revenue: string;
  projected_expenses: string;
  projected_net_profit: string;
}

export interface DashboardForecastResponse {
  history_months_used: number;
  months_with_activity: number;
  is_available: boolean;
  points: ForecastPoint[];
}
