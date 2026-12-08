import type { Metadata } from "next";
import { DemoShell } from "../DemoShell";
import { EmailDemo } from "./EmailDemo";

export const metadata: Metadata = {
  title: "Email sorting demo",
  description: "An email classified and routed, with the reason shown.",
  alternates: { canonical: "/demos/email-triage" },
};

export default function EmailDemoPage() {
  return (
    <DemoShell
      title="Email sorting"
      intro="Each message is given a category and a desk, and you can see why."
      real="A real project connects your mailbox and uses a language model for messages that rules cannot settle."
      service="crm-lead-automation"
    >
      <EmailDemo />
    </DemoShell>
  );
}
