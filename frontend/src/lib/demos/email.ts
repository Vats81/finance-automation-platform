// Demonstration only: sorts an email by keyword rules and shows which words decided it. Self-contained.

export interface Triage {
  category: string;
  routeTo: string;
  urgent: boolean;
  matched: string[];
}

const RULES: { category: string; routeTo: string; words: string[] }[] = [
  { category: "Quotation request", routeTo: "Sales", words: ["quote", "quotation", "price", "pricing", "proposal", "rates", "how much"] },
  { category: "Invoice or bill", routeTo: "Accounts", words: ["invoice", "bill", "gstin", "purchase order", "attached invoice"] },
  { category: "Payment follow-up", routeTo: "Accounts", words: ["payment", "overdue", "outstanding", "paid", "utr", "reminder"] },
  { category: "Support problem", routeTo: "Support", words: ["not working", "error", "problem", "issue", "complaint", "broken", "refund"] },
  { category: "Job application", routeTo: "HR", words: ["resume", "cv", "application for", "vacancy", "internship"] },
  { category: "Likely promotion", routeTo: "Ignore folder", words: ["unsubscribe", "limited offer", "winner", "click here", "lottery", "crypto"] },
];

const URGENT = ["urgent", "immediately", "today", "asap", "final notice", "deadline"];

const contains = (text: string, phrase: string) => new RegExp(`\\b${phrase}\\b`, "i").test(text);

export function triageEmail(subject: string, body: string): Triage {
  const text = `${subject}\n${body}`.slice(0, 10_000);
  const scored = RULES.map((rule) => {
    const matched = rule.words.filter((w) => contains(text, w));
    // a word in the subject says more than one buried in the body
    const score = matched.length + matched.filter((w) => contains(subject, w)).length;
    return { rule, matched, score };
  }).sort((a, b) => b.score - a.score);
  const best = scored[0]!; // RULES is not empty
  const urgent = URGENT.some((w) => contains(text, w));
  if (!best.score) return { category: "Unclear: needs a person", routeTo: "Front desk", urgent, matched: [] };
  return { category: best.rule.category, routeTo: best.rule.routeTo, urgent, matched: best.matched };
}

export const SAMPLE_EMAILS: { subject: string; body: string }[] = [
  { subject: "Quotation for 200 uniforms", body: "Please share your price and delivery time for 200 school uniforms." },
  { subject: "Invoice SPS/2026/0412", body: "Please find the attached invoice for last week's supply. Our GSTIN is on it." },
  { subject: "URGENT: portal not working", body: "Our staff get an error when they log in. We need this fixed today." },
  { subject: "Payment reminder", body: "The amount against our November bill is still outstanding. Kindly confirm the UTR once paid." },
  { subject: "Application for accounts executive", body: "I have attached my resume for the vacancy." },
  { subject: "You are a winner", body: "Click here to claim your limited offer. Unsubscribe any time." },
  { subject: "Lunch on Friday?", body: "Shall we catch up near your office?" },
];
