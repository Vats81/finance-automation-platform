// The choices on the consultation form. The values are what the API accepts (services_crm/domain/pipeline.py).
export const COMPANY_SIZES: [string, string][] = [
  ["1-5", "1 to 5 people"],
  ["6-20", "6 to 20 people"],
  ["21-50", "21 to 50 people"],
  ["51-200", "51 to 200 people"],
  ["200+", "More than 200"],
];

export const BUDGETS: [string, string][] = [
  ["under_25k", "Under ₹25,000"],
  ["25k_50k", "₹25,000 to ₹50,000"],
  ["50k_1l", "₹50,000 to ₹1 lakh"],
  ["1l_5l", "₹1 lakh to ₹5 lakh"],
  ["over_5l", "Over ₹5 lakh"],
  ["not_sure", "Not sure yet"],
];

export const TIMELINES: [string, string][] = [
  ["asap", "As soon as possible"],
  ["1_3_months", "In 1 to 3 months"],
  ["3_6_months", "In 3 to 6 months"],
  ["exploring", "Just exploring"],
];

export const TIME_SLOTS: [string, string][] = [
  ["morning", "Morning (10-12 IST)"],
  ["afternoon", "Afternoon (2-5 IST)"],
  ["evening", "Evening (6-8 IST)"],
];

export const STATUS_LABELS: Record<string, string> = {
  new: "New lead",
  contacted: "Contacted",
  discovery: "Discovery",
  proposal_sent: "Proposal sent",
  negotiation: "Negotiation",
  won: "Won",
  lost: "Lost",
  project_initiated: "Project initiated",
};
