"use client";

import { Badge } from "@/components/ui/Badge";
import { SafeLink, Loading, Section, useGrowth } from "../ui";
import type { SettingsData } from "@/lib/api/growth";

export default function IntegrationsPage() {
  const { data, error, reload } = useGrowth<SettingsData>("/settings");
  if (!data) return <Loading error={error} onRetry={reload} />;
  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-600">
        Keys are set as environment variables on the server, never typed into
        this screen, and never sent to the browser. Server settings are in{" "}
        <SafeLink
          url="https://dashboard.render.com"
          label="the Render dashboard"
        />
        .
      </p>
      {data.integrations.map((i) => (
        <Section
          key={i.name}
          title={i.name}
          actions={
            <Badge tone={i.ready ? "success" : "warning"}>
              {i.ready ? "Connected" : "Needs setup"}
            </Badge>
          }
        >
          <p className="text-sm">{i.detail}</p>
          <p className="mt-2 text-sm text-slate-600">{i.setup}</p>
          {i.name.startsWith("Gmail") && (
            <p className="mt-2 text-sm">
              <a
                href="/outreach-connector.gs"
                download
                className="text-brand-700 underline"
              >
                Download the connector script
              </a>
            </p>
          )}
        </Section>
      ))}
    </div>
  );
}
