// Demonstration only: reads the text of an Indian GST invoice with fixed rules. No AI, no upload; it runs in
// the visitor's browser. Self-contained (no imports) so it can be tested on its own.

export interface InvoiceReading {
  supplier: string | null;
  gstin: string | null;
  invoiceNumber: string | null;
  invoiceDate: string | null;
  taxableValue: number | null;
  cgst: number | null;
  sgst: number | null;
  igst: number | null;
  total: number | null;
  problems: string[];
}

const GSTIN_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";

/** The last character of a GSTIN is a check digit over the first fourteen. */
export function gstinCheckPasses(gstin: string): boolean {
  if (!/^\d{2}[A-Z]{5}\d{4}[A-Z][0-9A-Z]Z[0-9A-Z]$/.test(gstin)) return false;
  let sum = 0;
  for (let i = 0; i < 14; i++) {
    const product = GSTIN_ALPHABET.indexOf(gstin.charAt(i)) * (i % 2 === 0 ? 1 : 2);
    sum += Math.floor(product / 36) + (product % 36);
  }
  return GSTIN_ALPHABET[(36 - (sum % 36)) % 36] === gstin[14];
}

function amountAfter(text: string, label: RegExp): number | null {
  for (const line of text.split("\n")) {
    if (!label.test(line)) continue;
    // the last number on the line, so "CGST @ 9%: 450.00" reads 450 and not 9
    const numbers = line.match(/\d[\d,]*(?:\.\d{1,2})?(?!\s*%)(?![\d,.])/g);
    if (numbers) return Number(numbers[numbers.length - 1]!.replace(/,/g, ""));
  }
  return null;
}

const first = (text: string, pattern: RegExp) => text.match(pattern)?.[1]?.trim() ?? null;

export function readInvoice(text: string): InvoiceReading {
  const clean = text.replace(/\r/g, "").slice(0, 20_000);
  const reading: InvoiceReading = {
    supplier: clean.split("\n").map((l) => l.trim()).find((l) => l && !/^(tax )?invoice$/i.test(l)) ?? null,
    gstin: first(clean.toUpperCase(), /GSTIN\s*[:\-]?\s*([0-9A-Z]{15})/),
    invoiceNumber: first(clean, /invoice\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Za-z0-9\/\-]+)/i),
    invoiceDate: first(clean, /date\s*[:\-]?\s*(\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}|\d{1,2} [A-Za-z]{3,9} \d{4})/i),
    taxableValue: amountAfter(clean, /taxable|sub\s*-?total/i),
    cgst: amountAfter(clean, /\bCGST\b/i),
    sgst: amountAfter(clean, /\bSGST\b/i),
    igst: amountAfter(clean, /\bIGST\b/i),
    total: amountAfter(clean, /^\s*(?:grand\s+total|total\s+amount|invoice\s+total|total)\b/i),
    problems: [],
  };

  const problems = reading.problems;
  if (!reading.invoiceNumber) problems.push("No invoice number found.");
  if (!reading.invoiceDate) problems.push("No invoice date found.");
  if (!reading.gstin) problems.push("No supplier GSTIN found.");
  else if (!gstinCheckPasses(reading.gstin)) problems.push("The GSTIN's check character does not match.");
  if (reading.total === null) problems.push("No total found.");
  if ((reading.cgst === null) !== (reading.sgst === null)) problems.push("Only one of CGST and SGST was found.");
  else if (reading.cgst !== null && Math.abs(reading.cgst - (reading.sgst as number)) > 0.01)
    problems.push("CGST and SGST should be equal.");
  if (reading.igst !== null && reading.cgst !== null) problems.push("IGST and CGST/SGST should not both appear.");
  if (reading.total !== null && reading.taxableValue !== null) {
    const expected = reading.taxableValue + (reading.cgst ?? 0) + (reading.sgst ?? 0) + (reading.igst ?? 0);
    if (Math.abs(expected - reading.total) > 1)
      problems.push(`Taxable value plus tax is ${expected.toFixed(2)}, but the total says ${reading.total.toFixed(2)}.`);
  }
  return reading;
}

// Made-up suppliers; the GSTINs have valid check characters but belong to nobody we know of.
export const SAMPLE_INVOICES: { label: string; text: string }[] = [
  {
    label: "A clean invoice",
    text: `Sunrise Packaging Supplies (sample)
GSTIN: 27AAPFU0939F1ZV
Invoice No: SPS/2026/0412
Date: 05/12/2026
Corrugated boxes 500 x 24.00
Taxable value: 12,000.00
CGST @ 9%: 1,080.00
SGST @ 9%: 1,080.00
Total: 14,160.00`,
  },
  {
    label: "One with mistakes",
    text: `Bluewave Stationers (sample)
GSTIN: 27AAPFU0939F1ZW
Invoice No: BW-221
Date: 02 December 2026
Subtotal: 4,500.00
CGST @ 9%: 405.00
SGST @ 9%: 450.00
Total: 5,400.00`,
  },
];
