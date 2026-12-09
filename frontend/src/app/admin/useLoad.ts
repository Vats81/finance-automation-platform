"use client";

import { useCallback, useEffect, useState } from "react";
import { errorMessage } from "@/components/ui/InlineError";
import { useLocalAuth } from "@/lib/auth/useLocalAuth";

/** Loads something for an admin screen, and reloads it without blanking what is already shown. */
export function useLoad<T>(load: (token: string | null) => Promise<T>) {
  const { getAccessToken } = useLocalAuth();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setData(await load(getAccessToken()));
      setError(null);
    } catch (err) {
      setError(errorMessage(err));
    }
    // `load` is a module-level function at every call site
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [getAccessToken]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, error, reload, token: getAccessToken };
}

/** Runs a change, shows its error, and refreshes afterwards. */
export function useAction(reload: () => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const run = useCallback(
    async (action: () => Promise<unknown>) => {
      setBusy(true);
      setError(null);
      try {
        await action();
        await reload();
      } catch (err) {
        setError(errorMessage(err, "That didn't work."));
      } finally {
        setBusy(false);
      }
    },
    [reload]
  );
  return { busy, error, run, setError };
}
