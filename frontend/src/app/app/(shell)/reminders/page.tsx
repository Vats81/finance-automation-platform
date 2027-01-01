"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { errorMessage, InlineError } from "@/components/ui/InlineError";
import { Input } from "@/components/ui/Input";
import { Spinner } from "@/components/ui/Spinner";
import { getReminders, Reminder, ReminderQueue, saveReminderSettings, sendReminder } from "@/lib/api/reminders";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";
import { useCurrentBusiness } from "@/lib/business/CurrentBusinessContext";
import { formatCurrency } from "@/lib/format";
import { useT } from "@/lib/i18n/LanguageProvider";
import { whatsappLink, whatsappPhone } from "@/lib/whatsapp";

export default function RemindersPage() {
  const { t, lang } = useT();
  const { getAccessToken } = useLocalAuth();
  const { currentBusinessId, currentBusiness } = useCurrentBusiness();
  const [queue, setQueue] = useState<ReminderQueue | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [opened, setOpened] = useState<string[]>([]);
  const canWrite = currentBusiness?.role !== "viewer";

  const load = useCallback(async () => {
    if (!currentBusinessId) return;
    try {
      setQueue(await getReminders(getAccessToken(), currentBusinessId, lang));
    } catch (err) {
      setError(errorMessage(err));
    }
  }, [currentBusinessId, getAccessToken, lang]);

  useEffect(() => {
    setQueue(null);
    setError(null);
    void load();
  }, [load]);

  async function record(row: Reminder, channel: "email" | "whatsapp") {
    if (!currentBusinessId) return;
    setBusy(row.customer_id);
    setError(null);
    try {
      await sendReminder(getAccessToken(), currentBusinessId, {
        customer_id: row.customer_id,
        channel,
        language: lang,
      });
    } catch (err) {
      setError(errorMessage(err));
    }
    await load();
    setBusy(null);
  }

  function openWhatsApp(row: Reminder) {
    window.open(whatsappLink(whatsappPhone(row.phone), row.body), "_blank");
    setOpened((ids) => [...ids, row.customer_id]);
  }

  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-semibold">{t("rem.title")}</h1>
      <p className="mb-6 text-sm text-slate-500">{t("rem.subtitle")}</p>

      {error && (
        <div className="mb-4">
          <InlineError message={error} onRetry={() => void load()} />
        </div>
      )}
      {!queue && !error && (
        <div className="flex justify-center py-8">
          <Spinner />
        </div>
      )}

      {queue && (
        <>
          {queue.ready.length === 0 && (
            <Card className="mb-3">
              <p className="text-sm text-slate-600">{t("rem.nothing")}</p>
            </Card>
          )}
          <div className="space-y-3">
            {queue.ready.map((row) => (
              <Card key={row.customer_id}>
                <div className="flex items-start justify-between gap-3">
                  <p className="font-medium">{row.name}</p>
                  <p className="font-semibold">{formatCurrency(row.total)}</p>
                </div>
                <ul className="mt-1 text-xs text-slate-500">
                  {row.bills.map((bill) => (
                    <li key={bill.invoice_number}>
                      {bill.invoice_number} · {formatCurrency(bill.outstanding)} ·{" "}
                      {t("rem.daysLate", { n: bill.days_late })}
                    </li>
                  ))}
                </ul>
                <p className="mt-3 whitespace-pre-wrap rounded-md bg-slate-50 p-3 text-sm text-slate-700">
                  {row.body}
                </p>
                {canWrite && (
                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    {queue.email_available && row.email && (
                      <Button disabled={busy !== null} onClick={() => void record(row, "email")}>
                        {t("rem.sendEmail")}
                      </Button>
                    )}
                    <Button variant="secondary" disabled={busy !== null} onClick={() => openWhatsApp(row)}>
                      {t("rem.whatsapp")}
                    </Button>
                    {opened.includes(row.customer_id) && (
                      <Button variant="ghost" disabled={busy !== null} onClick={() => void record(row, "whatsapp")}>
                        {t("rem.markSent")}
                      </Button>
                    )}
                    {!row.email && <span className="text-xs text-slate-500">{t("rem.noEmail")}</span>}
                  </div>
                )}
              </Card>
            ))}
          </div>

          <ul className="mt-4 space-y-1 text-sm text-slate-500">
            {queue.already_reminded > 0 && <li>{t("rem.alreadyReminded", { n: queue.already_reminded })}</li>}
            {queue.not_late_yet > 0 && <li>{t("rem.notLateYet", { n: queue.not_late_yet })}</li>}
            {queue.without_customer > 0 && <li>{t("rem.withoutCustomer", { n: queue.without_customer })}</li>}
          </ul>

          {canWrite && (
            <ScheduleForm
              key={currentBusinessId}
              creditDays={queue.credit_days}
              stageDays={queue.stage_days}
              onSave={async (body) => {
                if (!currentBusinessId) return;
                setError(null);
                try {
                  await saveReminderSettings(getAccessToken(), currentBusinessId, body);
                  await load();
                } catch (err) {
                  setError(errorMessage(err));
                }
              }}
            />
          )}
        </>
      )}
    </div>
  );
}

function ScheduleForm({
  creditDays,
  stageDays,
  onSave,
}: {
  creditDays: number;
  stageDays: number[];
  onSave: (body: { credit_days: number; stage_days: number[] }) => Promise<void>;
}) {
  const { t } = useT();
  const [credit, setCredit] = useState(String(creditDays));
  const [stages, setStages] = useState(stageDays.join(", "));

  function submit(event: FormEvent) {
    event.preventDefault();
    const days = stages
      .split(",")
      .map((s) => Number(s.trim()))
      .filter((n) => Number.isInteger(n) && n > 0);
    if (days.length) void onSave({ credit_days: Number(credit), stage_days: days });
  }

  return (
    <Card className="mt-6">
      <form onSubmit={submit} className="space-y-3">
        <h2 className="font-medium">{t("rem.schedule")}</h2>
        <label className="block text-sm">
          {t("rem.creditDays")}
          <Input type="number" min={0} max={180} required value={credit} onChange={(e) => setCredit(e.target.value)} />
        </label>
        <label className="block text-sm">
          {t("rem.stageDays")}
          <Input required value={stages} onChange={(e) => setStages(e.target.value)} />
        </label>
        <Button type="submit" variant="secondary">
          {t("rem.save")}
        </Button>
      </form>
    </Card>
  );
}
