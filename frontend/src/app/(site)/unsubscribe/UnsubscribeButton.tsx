"use client";

import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { errorMessage } from "@/components/ui/InlineError";
import { unsubscribe } from "@/lib/api/outreach";

export function UnsubscribeButton({ token }: { token: string }) {
  const [state, setState] = useState<{
    busy?: boolean;
    done?: boolean;
    error?: string;
  }>({});

  async function stop() {
    setState({ busy: true });
    try {
      await unsubscribe(token);
      setState({ done: true });
    } catch (err) {
      setState({
        error: errorMessage(
          err,
          "That didn't work. Reply to the email instead.",
        ),
      });
    }
  }

  if (state.done)
    return <p role="status">Done. We won&apos;t email you again.</p>;

  return (
    <div className="space-y-3">
      <Button onClick={stop} disabled={state.busy}>
        {state.busy ? "Stopping…" : "Stop these emails"}
      </Button>
      {state.error && <p className="text-sm text-red-600">{state.error}</p>}
    </div>
  );
}
