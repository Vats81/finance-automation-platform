import type { Metadata, Viewport } from "next";
import { MsalClientProvider } from "@/components/layout/MsalClientProvider";
import { ServiceWorkerRegistration } from "@/components/pwa/ServiceWorkerRegistration";
import { LanguageProvider } from "@/lib/i18n/LanguageProvider";
import "@/styles/globals.css";

export const metadata: Metadata = {
  metadataBase: new URL("https://www.finverlo.com"),
  title: { default: "Finverlo: AI and business automation services", template: "%s | Finverlo" },
  description:
    "Business process automation, document processing, dashboards and custom software for businesses in India, and the Finverlo finance app.",
  manifest: "/manifest.webmanifest",
};

export const viewport: Viewport = {
  themeColor: "#264dc0",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <ServiceWorkerRegistration />
        <LanguageProvider>
          <MsalClientProvider>{children}</MsalClientProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
