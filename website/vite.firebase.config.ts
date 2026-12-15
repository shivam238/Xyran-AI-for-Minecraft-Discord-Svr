// Firebase Hosting static build. The default vite.config.ts stays on Lovable's
// Cloudflare Nitro target. Do not import this file from the Lovable config.
import { defineConfig } from "@lovable.dev/vite-tanstack-config";

const firebasePages = [
  { path: "/", sitemap: { priority: 1, changefreq: "weekly" as const } },
  { path: "/download", sitemap: { priority: 0.9, changefreq: "weekly" as const } },
  { path: "/guide", sitemap: { priority: 0.8, changefreq: "monthly" as const } },
  { path: "/privacy", sitemap: { priority: 0.5, changefreq: "yearly" as const } },
];

export default defineConfig({
  tanstackStart: {
    server: { entry: "server" },
    pages: firebasePages,
    prerender: {
      enabled: true,
      crawlLinks: false,
      autoStaticPathsDiscovery: false,
      failOnError: true,
    },
    sitemap: {
      enabled: true,
      host: "https://xyran-ai-minecraft.web.app",
      outputPath: "sitemap.xml",
    },
  },
});
