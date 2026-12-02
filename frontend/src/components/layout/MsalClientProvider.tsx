"use client";

import { EventType, PublicClientApplication } from "@azure/msal-browser";
import { MsalProvider } from "@azure/msal-react";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { isAuthDevMode, msalConfig } from "@/lib/auth/msalConfig";

// Only the old accounts-payable screens sign in through Microsoft (they call useAuth). Everything else,
// including the landing page, the beta form, the invoice-link page and the signed-in small-business app,
// signs in with the app's own accounts, so it must not wait for Microsoft's sign-in to start up.
const MSAL_PREFIXES = [
  "/approvals",
  "/audit",
  "/dashboard",
  "/invoices",
  "/login",
  "/payments",
  "/purchase-orders",
  "/vendors",
];

function needsMsal(pathname: string): boolean {
  return MSAL_PREFIXES.some((prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`));
}

/**
 * Instantiates MSAL client-side only, and only for the screens that use it. Before, every page was blank
 * until MSAL had started (and stayed blank if it never did), which also left the server-rendered HTML empty.
 * In AUTH_DEV_MODE we still mount the provider (msal-react's hooks are used unconditionally in useAuth) but
 * skip calling `initialize()`/interactive flows, since there is no real Entra App Registration configured
 * for local dev.
 */
export function MsalClientProvider({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() ?? "";
  const usesMsal = needsMsal(pathname);
  const msalInstance = useMemo(
    () => (usesMsal ? new PublicClientApplication(msalConfig) : null),
    [usesMsal]
  );
  const [isInitialized, setIsInitialized] = useState(isAuthDevMode);

  useEffect(() => {
    if (!msalInstance || isAuthDevMode) return;

    msalInstance.initialize().then(() => {
      const accounts = msalInstance.getAllAccounts();
      if (accounts[0]) msalInstance.setActiveAccount(accounts[0]);

      msalInstance.addEventCallback((event) => {
        if (event.eventType === EventType.LOGIN_SUCCESS && event.payload) {
          const account = (event.payload as { account?: unknown }).account;
          if (account) msalInstance.setActiveAccount(account as never);
        }
      });

      setIsInitialized(true);
    });
  }, [msalInstance]);

  if (!msalInstance) return <>{children}</>;
  if (!isInitialized) return null;

  return <MsalProvider instance={msalInstance}>{children}</MsalProvider>;
}
