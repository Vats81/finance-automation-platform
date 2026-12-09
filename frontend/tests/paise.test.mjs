import assert from "node:assert/strict";
import { test } from "node:test";
import { load } from "./load.mjs";

const { formatPaise, totalsOf } = await load("paise");

// The same cases as backend/tests/unit/services_delivery: the screen must show what the server will store.
test("totals round GST half up in whole paise, like the server", () => {
  const dashboards = [{ quantity: 1, unit_price_inr: 24999 }];
  assert.deepEqual(totalsOf(dashboards, 18), { subtotal: 2499900, gst: 449982, total: 2949882 });
  assert.equal(totalsOf([{ quantity: 3, unit_price_inr: 1 }], 5).gst, 15);
  assert.equal(totalsOf([{ quantity: 1, unit_price_inr: 1 }], 18).gst, 18);
  assert.equal(totalsOf(dashboards, 0).gst, 0);
});

test("money is shown with Indian digit grouping", () => {
  assert.equal(formatPaise(12345678), "₹1,23,456.78");
  assert.equal(formatPaise(99900), "₹999.00");
});
