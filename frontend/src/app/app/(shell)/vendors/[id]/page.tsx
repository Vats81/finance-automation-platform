"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { BusinessVendorForm } from "@/components/vendors/BusinessVendorForm";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Spinner } from "@/components/ui/Spinner";
import { getBusinessVendor, updateBusinessVendor } from "@/lib/api/businessVendors";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { useCurrentBusiness } from "@/lib/business/CurrentBusinessContext";
import { UpdateVendorRequest, VendorResponse } from "@/types/vendor";
import { useT } from "@/lib/i18n/LanguageProvider";

export default function VendorDetailPage() {
  const { t } = useT();
  const { id } = useParams<{ id: string }>();
  const { getAccessToken } = useLocalAuth();
  const { currentBusinessId, currentBusiness } = useCurrentBusiness();
  const [vendor, setVendor] = useState<VendorResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const canEdit = currentBusiness?.role !== "viewer";

  useEffect(() => {
    if (!currentBusinessId) return;
    const token = getAccessToken();
    getBusinessVendor(token, currentBusinessId, id)
      .then(setVendor)
      .catch((err) => setError(err instanceof Error ? err.message : t("s.failed_to_load_vendor")));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentBusinessId, getAccessToken, id]);

  async function handleSave(data: UpdateVendorRequest) {
    if (!currentBusinessId) return;
    setIsSaving(true);
    setSaveError(null);
    try {
      setVendor(await updateBusinessVendor(getAccessToken(), currentBusinessId, id, data));
      setEditing(false);
      setSaved(true);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : t("vendor.saveFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  if (error) return <p className="text-sm text-red-600">{error}</p>;
  if (!vendor) {
    return (
      <div className="flex justify-center py-8">
        <Spinner />
      </div>
    );
  }

  const nameOnly = !vendor.contact_email && !vendor.tax_id_masked && !vendor.address.street;

  return (
    <div>
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{vendor.legal_name}</h1>
        <div className="flex items-center gap-2">
          {vendor.status === "inactive" ? (
            <Badge tone="neutral">{t("vendor.status.inactive")}</Badge>
          ) : (
            <Badge tone="success">{t("vendor.status.active")}</Badge>
          )}
          {canEdit && !editing && (
            <Button
              variant="secondary"
              onClick={() => {
                setSaved(false);
                setEditing(true);
              }}
            >
              {t("common.edit")}
            </Button>
          )}
        </div>
      </div>

      {saved && !editing && <p className="mb-4 text-sm text-emerald-700">{t("vendor.saved")}</p>}
      {editing ? (
        <Card className="max-w-lg">
          <h2 className="mb-4 text-base font-semibold">{t("vendor.edit")}</h2>
          {saveError && <p className="mb-4 text-sm text-red-600">{saveError}</p>}
          <BusinessVendorForm
            vendor={vendor}
            isSubmitting={isSaving}
            onSubmit={handleSave}
            onCancel={() => {
              setEditing(false);
              setSaveError(null);
            }}
          />
        </Card>
      ) : (
        <Card className="max-w-lg space-y-3 text-sm">
          <div>
            <span className="font-medium text-slate-500">{t("s.contact_email")}</span> {vendor.contact_email || "—"}
          </div>
          <div>
            <span className="font-medium text-slate-500">{t("s.tax_id")}</span> {vendor.tax_id_masked || "—"}
          </div>
          <div>
            <span className="font-medium text-slate-500">{t("s.address")}</span>{" "}
            {vendor.address.street
              ? `${vendor.address.street}, ${vendor.address.city}, ${vendor.address.state} ${vendor.address.postal_code}`
              : "—"}
          </div>
          {nameOnly && (
            <div className="text-xs text-slate-500">
              {t("vendor.nameOnly")}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
