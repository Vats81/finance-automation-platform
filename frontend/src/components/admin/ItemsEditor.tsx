"use client";

import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Item } from "@/lib/api/delivery";
import { formatPaise, totalsOf } from "@/lib/paise";

export const BLANK_ITEM: Item = { description: "", quantity: 1, unit_price_inr: 0 };

/** What a new draft starts with: obviously unfinished, and refused when saving until it is replaced. */
export const PLACEHOLDER_ITEM: Item = { description: "Describe this item", quantity: 1, unit_price_inr: 0 };

/** Why these lines cannot be saved yet, or null when they can. */
export function itemsProblem(items: Item[]): string | null {
  const unfinished = items.some((i) => !i.description.trim() || i.description === PLACEHOLDER_ITEM.description);
  if (unfinished) return "Describe every line before saving.";
  if (items.some((i) => i.quantity < 1)) return "Every line needs a quantity of at least 1.";
  return null;
}

/** The line items and the GST rate of a quotation or invoice, with the totals worked out as the server does. */
export function ItemsEditor({
  items,
  gstPercent,
  onChange,
  readOnly = false,
}: {
  items: Item[];
  gstPercent: number;
  onChange: (items: Item[], gstPercent: number) => void;
  readOnly?: boolean;
}) {
  const totals = totalsOf(items, gstPercent);
  const set = (index: number, patch: Partial<Item>) =>
    onChange(
      items.map((item, i) => (i === index ? { ...item, ...patch } : item)),
      gstPercent
    );
  const number = (value: string) => (value === "" ? 0 : Math.floor(Number(value)));

  return (
    <div className="space-y-3">
      {items.map((item, index) => (
        <div key={index} className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_5rem_8rem_auto] sm:items-end">
          <label className="text-xs text-slate-500">
            Description
            <Input
              disabled={readOnly}
              maxLength={300}
              value={item.description}
              onChange={(e) => set(index, { description: e.target.value })}
            />
          </label>
          <label className="text-xs text-slate-500">
            Quantity
            <Input
              disabled={readOnly}
              type="number"
              min={1}
              step={1}
              value={item.quantity}
              onChange={(e) => set(index, { quantity: number(e.target.value) })}
            />
          </label>
          <label className="text-xs text-slate-500">
            Price each (₹)
            <Input
              disabled={readOnly}
              type="number"
              min={0}
              step={1}
              value={item.unit_price_inr}
              onChange={(e) => set(index, { unit_price_inr: number(e.target.value) })}
            />
          </label>
          {!readOnly && items.length > 1 && (
            <Button type="button" variant="ghost" onClick={() => onChange(items.filter((_, i) => i !== index), gstPercent)}>
              Remove
            </Button>
          )}
        </div>
      ))}
      {!readOnly && (
        <Button type="button" variant="secondary" onClick={() => onChange([...items, { ...BLANK_ITEM }], gstPercent)}>
          Add a line
        </Button>
      )}
      <div className="flex flex-wrap items-end justify-between gap-3 border-t border-slate-100 pt-3 text-sm">
        <label className="text-xs text-slate-500">
          GST (%)
          <Input
            disabled={readOnly}
            className="w-24"
            type="number"
            min={0}
            max={28}
            step={1}
            value={gstPercent}
            onChange={(e) => onChange(items, number(e.target.value))}
          />
        </label>
        <dl className="text-right">
          <div className="flex justify-end gap-4">
            <dt className="text-slate-500">Subtotal</dt>
            <dd>{formatPaise(totals.subtotal)}</dd>
          </div>
          <div className="flex justify-end gap-4">
            <dt className="text-slate-500">GST</dt>
            <dd>{formatPaise(totals.gst)}</dd>
          </div>
          <div className="flex justify-end gap-4 font-semibold">
            <dt>Total</dt>
            <dd>{formatPaise(totals.total)}</dd>
          </div>
        </dl>
      </div>
    </div>
  );
}
