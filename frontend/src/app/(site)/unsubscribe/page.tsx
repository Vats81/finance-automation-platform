import type { Metadata } from "next";
import { UnsubscribeButton } from "./UnsubscribeButton";

export const metadata: Metadata = {
  title: "Stop emails",
  robots: { index: false, follow: false },
};

export default async function UnsubscribePage({
  searchParams,
}: {
  searchParams: Promise<{ t?: string }>;
}) {
  const { t } = await searchParams;

  return (
    <div className="mx-auto max-w-md px-4 py-16">
      <h1 className="mb-3 text-2xl font-semibold">Stop emails from Finverlo</h1>
      {t ? (
        <>
          <p className="mb-6 text-slate-600">
            Press the button and you won&apos;t get another email from us.
          </p>
          <UnsubscribeButton token={t} />
        </>
      ) : (
        <p className="text-slate-600">
          This link is incomplete. Open it again from the email, or reply
          &quot;no thanks&quot; to the email.
        </p>
      )}
    </div>
  );
}
