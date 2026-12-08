import type { Metadata } from "next";

// The finance product keeps its own tab title; the site-wide default describes the services business.
export const metadata: Metadata = {
  title: { absolute: "Finverlo: GST bills, udhaar and daily hisaab" },
  robots: { index: false },
};

export default function FinanceAppLayout({ children }: { children: React.ReactNode }) {
  return children;
}
