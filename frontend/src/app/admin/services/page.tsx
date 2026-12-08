"use client";

import { FormEvent, useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { FormField } from "@/components/ui/FormField";
import { errorMessage, InlineError } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { AdminOffering, listOfferings, saveOffering } from "@/lib/api/services";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";

function OfferingForm({ offering }: { offering: AdminOffering }) {
  const { getAccessToken } = useLocalAuth();
  const [price, setPrice] = useState(String(offering.starting_price_inr));
  const [timeline, setTimeline] = useState(offering.timeline);
  const [published, setPublished] = useState(offering.is_published);
  const [state, setState] = useState<{ busy?: boolean; message?: string; failed?: boolean }>({});

  async function save(event: FormEvent) {
    event.preventDefault();
    setState({ busy: true });
    try {
      await saveOffering(getAccessToken(), {
        ...offering,
        starting_price_inr: Number(price),
        timeline,
        is_published: published,
      });
      setState({ message: "Saved. The website shows it within about five minutes." });
    } catch (err) {
      setState({ message: errorMessage(err, "That didn't save."), failed: true });
    }
  }

  return (
    <Card className="p-4">
      <form onSubmit={save}>
        <h2 className="mb-3 text-sm font-semibold">{offering.name}</h2>
        <div className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[1fr_1fr_auto_auto]">
          <FormField label="Starting price (₹)">
            <Input
              type="number"
              required
              min={0}
              max={100000000}
              step={1}
              value={price}
              onChange={(e) => setPrice(e.target.value)}
            />
          </FormField>
          <FormField label="Typical timeline">
            <Input required maxLength={60} value={timeline} onChange={(e) => setTimeline(e.target.value)} />
          </FormField>
          <label className="flex items-center gap-2 py-2 text-sm">
            <input type="checkbox" checked={published} onChange={(e) => setPublished(e.target.checked)} />
            Shown on site
          </label>
          <Button type="submit" disabled={state.busy}>
            Save
          </Button>
        </div>
        {state.message && (
          <p role="status" className={`mt-2 text-sm ${state.failed ? "text-red-600" : "text-slate-500"}`}>
            {state.message}
          </p>
        )}
      </form>
    </Card>
  );
}

export default function AdminServicesPage() {
  const { getAccessToken } = useLocalAuth();
  const [offerings, setOfferings] = useState<AdminOffering[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [retryToken, setRetryToken] = useState(0);

  useEffect(() => {
    setLoadError(null);
    listOfferings(getAccessToken())
      .then(setOfferings)
      .catch((err) => setLoadError(errorMessage(err)));
  }, [getAccessToken, retryToken]);

  return (
    <div>
      <h1 className="mb-1 text-2xl font-semibold">Service prices</h1>
      <p className="mb-6 text-sm text-slate-500">
        The starting price, timeline and visibility of each service on the website. The page text itself is part of
        the code.
      </p>
      {loadError ? (
        <Card>
          <InlineError message={loadError} onRetry={() => setRetryToken((n) => n + 1)} />
        </Card>
      ) : !offerings ? (
        <p className="text-sm text-slate-500">Loading...</p>
      ) : (
        <div className="space-y-3">
          {offerings.map((offering) => (
            <OfferingForm key={offering.slug} offering={offering} />
          ))}
        </div>
      )}
    </div>
  );
}
