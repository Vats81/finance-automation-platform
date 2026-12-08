// Demonstration only: turns a CSV of transactions into a summary, in the visitor's browser. Self-contained.

export const MAX_FILE_BYTES = 1_000_000;
export const MAX_ROWS = 5000;

export interface Report {
  rows: number;
  total: number;
  byMonth: { label: string; amount: number }[];
  byCategory: { label: string; amount: number }[];
  skipped: { line: number; reason: string }[];
  possibleDuplicates: number[];
}

export function parseCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        cell += '"';
        i++;
      } else if (char === '"') quoted = false;
      else cell += char;
    } else if (char === '"') quoted = true;
    else if (char === ",") {
      row.push(cell);
      cell = "";
    } else if (char === "\n") {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = "";
    } else if (char !== "\r") cell += char;
  }
  if (cell || row.length) {
    row.push(cell);
    rows.push(row);
  }
  return rows.filter((r) => r.some((c) => c.trim()));
}

/** Accepts 2026-11-30 and the Indian 30/11/2026 or 30-11-2026. Returns yyyy-mm, or null. */
function monthOf(value: string): string | null {
  const iso = value.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  const indian = value.match(/^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{4})$/);
  const [year, month, day] = iso
    ? [Number(iso[1]), Number(iso[2]), Number(iso[3])]
    : indian
      ? [Number(indian[3]), Number(indian[2]), Number(indian[1])]
      : [0, 0, 0];
  const date = new Date(Date.UTC(year, month - 1, day));
  if (!year || date.getUTCMonth() !== month - 1 || date.getUTCDate() !== day) return null;
  return `${year}-${String(month).padStart(2, "0")}`;
}

export function buildReport(csv: string): Report | { error: string } {
  const [header, ...data] = parseCsv(csv);
  if (!header) return { error: "The file is empty." };
  const column = (name: string) => header.findIndex((h) => h.trim().toLowerCase() === name);
  const [date, category, amount] = [column("date"), column("category"), column("amount")];
  if (date < 0 || category < 0 || amount < 0)
    return { error: "The first row needs the columns date, category and amount." };
  if (!data.length) return { error: "There are no rows under the headings." };
  if (data.length > MAX_ROWS) return { error: `The demo reads up to ${MAX_ROWS} rows.` };

  const months = new Map<string, number>();
  const categories = new Map<string, number>();
  const seen = new Set<string>();
  const report: Report = { rows: 0, total: 0, byMonth: [], byCategory: [], skipped: [], possibleDuplicates: [] };

  data.forEach((row, index) => {
    const line = index + 2;
    const month = monthOf((row[date] ?? "").trim());
    const raw = (row[amount] ?? "").trim().replace(/[₹,\s]/g, "");
    const value = Number(raw);
    if (!month) return void report.skipped.push({ line, reason: "date not understood" });
    if (!raw || !Number.isFinite(value)) return void report.skipped.push({ line, reason: "amount not a number" });
    const key = row.map((c) => c.trim().toLowerCase()).join("|");
    if (seen.has(key)) report.possibleDuplicates.push(line);
    seen.add(key);
    const name = (row[category] ?? "").trim() || "Uncategorised";
    // paise as whole numbers, so many small amounts do not drift
    const paise = Math.round(value * 100);
    months.set(month, (months.get(month) ?? 0) + paise);
    categories.set(name, (categories.get(name) ?? 0) + paise);
    report.rows += 1;
    report.total += paise;
  });

  report.total /= 100;
  report.byMonth = [...months].sort().map(([label, p]) => ({ label, amount: p / 100 }));
  report.byCategory = [...categories].sort((a, b) => b[1] - a[1]).map(([label, p]) => ({ label, amount: p / 100 }));
  return report;
}

export const SAMPLE_CSV = `date,category,description,amount
01/10/2026,Raw material,Cotton rolls,48500
04/10/2026,Transport,Delivery van,3200
09/10/2026,Utilities,Electricity,7840
15/10/2026,Raw material,Thread,6100
03/11/2026,Raw material,Cotton rolls,51200
05/11/2026,Transport,Delivery van,3200
05/11/2026,Transport,Delivery van,3200
11/11/2026,Utilities,Electricity,8110
18/11/2026,Repairs,Machine service,5400
31/11/2026,Utilities,Water,900
`;
