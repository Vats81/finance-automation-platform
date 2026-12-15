// Checks the shape and check character of GSTINs. It cannot say whether a number is registered or active.

const ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";

export const STATES: Record<string, string> = {
  "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand",
  "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim",
  "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura",
  "17": "Meghalaya", "18": "Assam", "19": "West Bengal", "20": "Jharkhand", "21": "Odisha",
  "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu",
  "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu",
  "34": "Puducherry", "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh",
  "38": "Ladakh", "97": "Other Territory", "99": "Centre Jurisdiction",
};

/** The fourth character of the PAN inside a GSTIN says what kind of holder it is. */
export const HOLDERS: Record<string, string> = {
  P: "Individual", C: "Company", F: "Firm or LLP", H: "Hindu undivided family", A: "Association of persons",
  B: "Body of individuals", G: "Government", J: "Artificial juridical person", L: "Local authority", T: "Trust",
};

export const MAX_ENTRIES = 500;

export interface GstinResult {
  input: string;
  valid: boolean;
  problems: string[];
  state: string | null;
  pan: string | null;
  holder: string | null;
}

export function checkCharacter(first14: string): string {
  let sum = 0;
  for (let i = 0; i < 14; i++) {
    const product = ALPHABET.indexOf(first14.charAt(i)) * (i % 2 === 0 ? 1 : 2);
    sum += Math.floor(product / 36) + (product % 36);
  }
  return ALPHABET.charAt((36 - (sum % 36)) % 36);
}

export function checkGstin(raw: string): GstinResult {
  const input = raw.trim().toUpperCase();
  const problems: string[] = [];
  const result: GstinResult = { input, valid: false, problems, state: null, pan: null, holder: null };

  if (!/^[0-9A-Z]+$/.test(input)) {
    problems.push("Only letters and digits are allowed.");
    return result;
  }
  if (input.length !== 15) {
    problems.push(`A GSTIN has 15 characters; this has ${input.length}.`);
    return result;
  }

  const code = input.slice(0, 2);
  if (!/^\d{2}$/.test(code)) problems.push("The first two characters must be digits (the state code).");
  else if (!STATES[code]) problems.push(`${code} is not a current state code.`);
  else result.state = STATES[code] ?? null;

  const pan = input.slice(2, 12);
  if (!/^[A-Z]{5}\d{4}[A-Z]$/.test(pan)) {
    problems.push("Characters 3 to 12 must be a PAN: five letters, four digits, one letter.");
  } else {
    result.pan = pan;
    const holder = HOLDERS[pan.charAt(3)];
    if (holder) result.holder = holder;
    else problems.push(`The fourth character of the PAN, ${pan.charAt(3)}, is not a holder type.`);
  }

  if (!/^[1-9A-Z]$/.test(input.charAt(12))) problems.push("Character 13 must be 1 to 9 or a letter.");
  if (input.charAt(13) !== "Z") problems.push("Character 14 must be the letter Z.");

  if (problems.length === 0 && checkCharacter(input.slice(0, 14)) !== input.charAt(14)) {
    problems.push("The last character does not match the others, so there is a typing mistake somewhere.");
  }
  result.valid = problems.length === 0;
  return result;
}

/** Entries separated by new lines, commas, semicolons or spaces. Repeats are checked once. */
export function checkList(text: string): { results: GstinResult[]; tooMany: boolean } {
  const seen = new Set<string>();
  const entries = text
    .split(/[\s,;]+/)
    .map((e) => e.trim().toUpperCase())
    .filter((e) => e && !seen.has(e) && seen.add(e));
  return { results: entries.slice(0, MAX_ENTRIES).map(checkGstin), tooMany: entries.length > MAX_ENTRIES };
}

// Made-up numbers with the right shape; none is known to belong to anyone.
export const SAMPLE_LIST = ["27AAPFU0939F1ZV", "29AAGCB7383J1Z4", "27AAPFU0939F1ZW", "07AAACI1195H1Z", "25AAPFU0939F1ZV"].join("\n");
