import type { APIRoute } from "astro";
import { preview } from "../../.generated/mode.json";

export const GET: APIRoute = ({ site }) => {
  const rules = preview ? "Disallow: /" : `Allow: /\nSitemap: ${new URL("/sitemap-index.xml", site)}`;
  return new Response(`User-agent: *\n${rules}\n`, { headers: { "Content-Type": "text/plain; charset=utf-8" } });
};
