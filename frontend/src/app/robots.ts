import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  return {
    // the signed-in app, admin and private invoice links are not for search engines
    rules: { userAgent: "*", allow: "/", disallow: ["/app/", "/admin", "/i/", "/beta"] },
    sitemap: "https://www.finverlo.com/sitemap.xml",
  };
}
