import type { MetadataRoute } from "next";
import { INDUSTRIES } from "@/lib/site/industries";
import { getPublishedServices } from "@/lib/site/offerings";

const PAGES = [
  "/",
  "/products",
  "/products/finance",
  "/services",
  "/industries",
  "/demos",
  "/demos/power-bi",
  "/demos/gstin-checker",
  "/demos/invoice-reader",
  "/demos/spreadsheet-report",
  "/demos/email-triage",
  "/roi-calculator",
  "/pricing",
  "/about",
  "/contact",
  "/book-consultation",
  "/privacy",
  "/terms",
];

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const services = await getPublishedServices();
  return [
    ...PAGES,
    ...services.map((s) => `/services/${s.slug}`),
    ...INDUSTRIES.map((i) => `/industries/${i.slug}`),
  ].map((path) => ({ url: `https://www.finverlo.com${path}` }));
}
