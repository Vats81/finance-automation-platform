// Server-side: the services with the price, timeline and visibility the owner set in Admin.
import { SERVICES, Service } from "./services";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
/** How long a built page is served before the prices are asked for again. */
export const OFFERINGS_REVALIDATE_SECONDS = 300;

interface Offering {
  slug: string;
  starting_price_inr: number;
  timeline: string;
}

export async function getPublishedServices(): Promise<Service[]> {
  try {
    const response = await fetch(`${API_BASE_URL}/api/v1/services/offerings`, {
      next: { revalidate: OFFERINGS_REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(8000),
    });
    // 404: the website was deployed before the API that has this endpoint
    if (response.status === 404) return SERVICES;
    if (!response.ok) throw new Error(`offerings: HTTP ${response.status}`);
    const offerings = (await response.json()) as Offering[];
    // an empty list is the owner having hidden every service, not a reason to show them all
    return offerings.flatMap((o) => {
      const page = SERVICES.find((s) => s.slug === o.slug);
      return page ? [{ ...page, startingPriceInr: o.starting_price_inr, timeline: o.timeline }] : [];
    });
  } catch (error) {
    // While a live page is being refreshed, failing keeps the copy already served (with the owner's prices)
    // instead of replacing it with the defaults. A first build has no earlier copy, so it uses the defaults.
    const firstBuild = process.env.NEXT_PHASE === "phase-production-build";
    if (firstBuild || process.env.NODE_ENV !== "production") return SERVICES;
    throw error;
  }
}

export const formatInr = (rupees: number) => `₹${rupees.toLocaleString("en-IN")}`;
