import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const invoice = await load("demos/invoice");
const report = await load("demos/report");
const email = await load("demos/email");
const roi = await load("demos/roi");
const gst = await load("demos/gstin");

test("a clean invoice is read with nothing to fix", () => {
  const r = invoice.readInvoice(invoice.SAMPLE_INVOICES[0].text);
  assert.deepEqual(r.problems, []);
  assert.equal(r.gstin, "27AAPFU0939F1ZV");
  assert.equal(r.invoiceNumber, "SPS/2026/0412");
  assert.deepEqual([r.taxableValue, r.cgst, r.sgst, r.total], [12000, 1080, 1080, 14160]);
});

test("the faulty sample is flagged for its GSTIN, tax split and total", () => {
  const text = invoice.readInvoice(invoice.SAMPLE_INVOICES[1].text).problems.join(" ");
  for (const part of ["check character", "should be equal", "but the total says"]) assert.match(text, new RegExp(part));
});

test("text that is not an invoice reports what is missing", () => {
  const r = invoice.readInvoice("hello there");
  assert.equal(r.total, null);
  assert.ok(r.problems.length >= 4);
});

test("the sample report totals, groups, skips the impossible date and spots the repeat", () => {
  const r = report.buildReport(report.SAMPLE_CSV);
  assert.equal(r.rows, 9);
  assert.equal(r.total, 136750);
  assert.deepEqual(r.byMonth.map((m) => m.label), ["2026-10", "2026-11"]);
  assert.equal(r.byCategory[0].label, "Raw material");
  assert.deepEqual(r.skipped, [{ line: 11, reason: "date not understood" }]);
  assert.deepEqual(r.possibleDuplicates, [8]);
});

test("quoted amounts with commas are read, and a file without the columns is refused", () => {
  const r = report.buildReport('Date,Category,Amount\n2026-01-05,"Rent, office","1,200.50"\n');
  assert.equal(r.total, 1200.5);
  assert.match(report.buildReport("a,b\n1,2").error, /date, category and amount/);
});

test("emails go to the right desk, and unclear ones to a person", () => {
  const routes = email.SAMPLE_EMAILS.map((m) => email.triageEmail(m.subject, m.body).routeTo);
  assert.deepEqual(routes, ["Sales", "Accounts", "Support", "Accounts", "HR", "Ignore folder", "Front desk"]);
  assert.equal(email.triageEmail(email.SAMPLE_EMAILS[2].subject, email.SAMPLE_EMAILS[2].body).urgent, true);
});

const base = {
  employees: 3,
  hoursPerWeekEach: 10,
  monthlyCostPerEmployee: 35200,
  monthlyTransactions: 500,
  automatablePercent: 50,
  implementationCost: 39000,
  monthlyRunningCost: 0,
};

test("the savings estimate follows its stated assumptions", () => {
  const r = roi.estimateRoi(base);
  assert.equal(Math.round(r.hoursSavedPerMonth), 65); // 3 x 10h x 52/12 x 50%
  assert.equal(Math.round(r.monthlySavings), 13000); // at 200 an hour
  assert.equal(Math.round(r.annualSavings), 156000);
  assert.equal(r.paybackMonths.toFixed(1), "3.0");
  assert.equal(Math.round(r.firstYearRoiPercent), 300);
  assert.equal(Math.round(r.savingPerTransaction), 26);
});

test("it never claims a payback when running costs eat the saving, or more hours than are worked", () => {
  assert.equal(roi.estimateRoi({ ...base, monthlyRunningCost: 50000 }).paybackMonths, null);
  const silly = roi.estimateRoi({ ...base, employees: 1, hoursPerWeekEach: 500, automatablePercent: 400 });
  assert.equal(silly.hoursSavedPerMonth, 176);
  assert.equal(roi.estimateRoi({ ...base, employees: Number.NaN }).monthlySavings, 0);
});

test("two published GSTINs pass and a changed last character fails", () => {
  assert.equal(gst.checkGstin("27AAPFU0939F1ZV").valid, true);
  assert.equal(gst.checkGstin("29aagcb7383j1z4").valid, true);
  assert.match(gst.checkGstin("27AAPFU0939F1ZW").problems.join(" "), /last character/);
});

test("a GSTIN reports its state, PAN and holder", () => {
  const r = gst.checkGstin(" 27AAPFU0939F1ZV ");
  assert.deepEqual([r.state, r.pan, r.holder], ["Maharashtra", "AAPFU0939F", "Firm or LLP"]);
});

test("each kind of mistake is named", () => {
  assert.match(gst.checkGstin("27AAPFU0939F1Z").problems.join(" "), /15 characters; this has 14/);
  assert.match(gst.checkGstin("25AAPFU0939F1ZV").problems.join(" "), /not a current state code/);
  assert.match(gst.checkGstin("27AAPFU0939F1XV").problems.join(" "), /Character 14/);
  assert.match(gst.checkGstin("27AAPQU0939F1ZV").problems.join(" "), /holder type/);
  assert.match(gst.checkGstin("27AAP-U0939F1ZV").problems.join(" "), /letters and digits/);
});

test("a pasted list is split on any separator, repeats are checked once and the number is capped", () => {
  const list = gst.checkList("27AAPFU0939F1ZV,29AAGCB7383J1Z4;27AAPFU0939F1ZV\n\n bad ");
  assert.deepEqual(list.results.map((r) => r.valid), [true, true, false]);
  const many = Array.from({ length: 600 }, (_, i) => `X${i}`).join("\n");
  const capped = gst.checkList(many);
  assert.equal(capped.results.length, 500);
  assert.equal(capped.tooMany, true);
});
