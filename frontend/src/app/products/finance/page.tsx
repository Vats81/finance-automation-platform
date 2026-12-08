import type { Metadata } from "next";
import FinanceLanding from "./FinanceLanding";

export const metadata: Metadata = {
  title: { absolute: "Finverlo app: GST bills, udhaar and daily hisaab for shops" },
  description:
    "Make GST bills, send them on WhatsApp, track udhaar and see your daily hisaab. For shops and small businesses in India, in Hindi or English.",
  alternates: { canonical: "/products/finance" },
};

export default function FinanceProductPage() {
  return <FinanceLanding />;
}
