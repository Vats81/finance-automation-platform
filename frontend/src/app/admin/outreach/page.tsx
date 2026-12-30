import { redirect } from "next/navigation";

// The first outreach agent's screen now lives inside the AI Growth Center.
export default function OutreachRedirect() {
  redirect("/admin/growth/outreach");
}
