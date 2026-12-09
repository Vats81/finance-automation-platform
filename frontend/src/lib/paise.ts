/** 1234500 paise -> "₹12,345.00" with Indian digit grouping. */
export function formatPaise(paise: number): string {
  return `₹${(paise / 100).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

/** Totals as the server works them out: GST is rounded half up on the subtotal, in whole paise. */
export function totalsOf(items: { quantity: number; unit_price_inr: number }[], gstPercent: number) {
  const subtotal = items.reduce((sum, i) => sum + i.quantity * i.unit_price_inr * 100, 0);
  const gst = Math.floor((subtotal * gstPercent + 50) / 100);
  return { subtotal, gst, total: subtotal + gst };
}

export const STATUS_WORDS: Record<string, string> = {
  draft: "Draft",
  issued: "Issued",
  accepted: "Accepted",
  declined: "Declined",
  withdrawn: "Withdrawn",
  expired: "Expired",
  void: "Void",
  unpaid: "Unpaid",
  part_paid: "Part paid",
  paid: "Paid",
  planned: "Planned",
  in_progress: "In progress",
  on_hold: "On hold",
  completed: "Completed",
  cancelled: "Cancelled",
};
