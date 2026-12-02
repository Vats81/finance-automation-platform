"use client";

import { FormEvent, useState } from "react";
import { Button } from "@/components/ui/Button";
import { FormField } from "@/components/ui/FormField";
import { Input } from "@/components/ui/Input";
import { useCurrentBusiness } from "@/lib/business/CurrentBusinessContext";
import { useT } from "@/lib/i18n/LanguageProvider";
import { CreateBusinessVendorRequest, UpdateVendorRequest, VendorResponse } from "@/types/vendor";

/**
 * A supplier needs only a name; everything else is optional. Adding a supplier leaves blank parts out; editing
 * one sends what is shown (an empty email or address clears it). A saved EIN or PAN comes back masked, so its
 * box starts empty and is sent only if something is typed or "remove" is ticked; a GSTIN comes back whole.
 */
export function BusinessVendorForm({
  onSubmit,
  isSubmitting,
  vendor,
  onCancel,
}: {
  onSubmit: (data: CreateBusinessVendorRequest & UpdateVendorRequest) => void;
  isSubmitting: boolean;
  vendor?: VendorResponse;
  onCancel?: () => void;
}) {
  const { t } = useT();
  const { currentBusiness } = useCurrentBusiness();
  const indian = currentBusiness?.business.currency === "INR";
  const editing = Boolean(vendor);
  const savedTax = vendor?.tax_id_masked ?? "";
  const taxIsMasked = savedTax.includes("*");
  const [form, setForm] = useState({
    legal_name: vendor?.legal_name ?? "",
    contact_email: vendor?.contact_email ?? "",
    tax_id: taxIsMasked ? "" : savedTax,
    street: vendor?.address.street ?? "",
    city: vendor?.address.city ?? "",
    state: vendor?.address.state ?? "",
    postal_code: vendor?.address.postal_code ?? "",
  });
  const [removeTax, setRemoveTax] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  function set(field: keyof typeof form, value: string) {
    setForm((prev) => ({ ...prev, [field]: value }));
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const street = form.street.trim();
    const city = form.city.trim();
    const state = form.state.trim();
    const postalCode = form.postal_code.trim();
    const filled = [street, city, state, postalCode].filter(Boolean).length;
    // The server takes the whole address or none of it.
    if (filled > 0 && filled < 4) {
      setFormError(t("cust.addressIncomplete"));
      return;
    }
    setFormError(null);
    const country = indian ? "IN" : "US";
    const address = { street, city, state, postal_code: postalCode, country };
    if (!editing) {
      onSubmit({
        legal_name: form.legal_name.trim(),
        contact_email: form.contact_email.trim() || undefined,
        tax_id: form.tax_id.trim() || undefined,
        address: filled === 4 ? address : undefined,
      });
      return;
    }
    const typedTax = form.tax_id.trim();
    onSubmit({
      legal_name: form.legal_name.trim(),
      contact_email: form.contact_email.trim(),
      address,
      // only when it changed: a masked EIN or PAN cannot be sent back
      ...(removeTax ? { tax_id: "" } : typedTax !== (taxIsMasked ? "" : savedTax) ? { tax_id: typedTax } : {}),
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <FormField label={t("s.vendor_name")}>
        <Input required value={form.legal_name} onChange={(e) => set("legal_name", e.target.value)} />
      </FormField>
      <p className="text-xs text-slate-500">{t("vendor.optional")}</p>
      <FormField label={t("vendor.email")}>
        <Input type="email" value={form.contact_email} onChange={(e) => set("contact_email", e.target.value)} />
      </FormField>
      <FormField label={indian ? t("vendor.taxIn") : t("vendor.taxOther")}>
        <Input
          maxLength={20}
          placeholder={indian ? "27AAPFU0939F1ZV" : "12-3456789"}
          value={form.tax_id}
          disabled={removeTax}
          onChange={(e) => set("tax_id", e.target.value.toUpperCase())}
        />
      </FormField>
      {editing && savedTax && (
        <div className="-mt-2 space-y-1 text-xs text-slate-500">
          {taxIsMasked && <p>{t("vendor.taxKeep", { tax: savedTax })}</p>}
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={removeTax} onChange={(e) => setRemoveTax(e.target.checked)} />
            {t("vendor.taxRemove")}
          </label>
        </div>
      )}
      <div className="grid grid-cols-2 gap-4">
        <div className="col-span-2">
          <FormField label={t("cust.street")}>
            <Input value={form.street} onChange={(e) => set("street", e.target.value)} />
          </FormField>
        </div>
        <FormField label={t("cust.city")}>
          <Input value={form.city} onChange={(e) => set("city", e.target.value)} />
        </FormField>
        <FormField label={t("cust.state")}>
          <Input value={form.state} onChange={(e) => set("state", e.target.value)} />
        </FormField>
        <FormField label={t("cust.postal")}>
          <Input value={form.postal_code} onChange={(e) => set("postal_code", e.target.value)} />
        </FormField>
      </div>
      {formError && <p className="text-sm text-red-600">{formError}</p>}
      <div className="flex gap-3">
        <Button type="submit" disabled={isSubmitting} className="flex-1">
          {editing
            ? isSubmitting
              ? t("common.saving")
              : t("set.saveChanges")
            : isSubmitting
              ? t("s.creating")
              : t("s.create_vendor")}
        </Button>
        {onCancel && (
          <Button type="button" variant="secondary" onClick={onCancel} disabled={isSubmitting}>
            {t("common.cancel")}
          </Button>
        )}
      </div>
    </form>
  );
}
