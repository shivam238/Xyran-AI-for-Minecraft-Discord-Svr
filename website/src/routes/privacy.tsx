import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";
import { pageMeta } from "../data/product";

export const Route = createFileRoute("/privacy")({
  head: () =>
    pageMeta(
      "Privacy & player control",
      "Understand Xyran AI player memory, optional Player Vision consent, independent Cloudflare hosting, and website data practices.",
      "/privacy",
    ),
  component: Privacy,
});

const sections = [
  [
    "Independent server ownership",
    "Xyran AI — Minecraft Community Edition is installed inside your own Paper server folder and your personal Cloudflare account. Every deployment creates its own Worker, Durable Object SQLite database, and private bridge/vision keys. This website never hosts your server or accounts.",
  ],
  [
    "Per-player memory & account linking",
    "Individual deployments remember linked players across sessions in their own Durable Object SQLite database. Data retention, forget commands, and Worker deletion depend on your installation configuration and server owner.",
  ],
  [
    "Optional Player Vision consent",
    "Player Vision is disabled by default. Only when a player runs /xyran vision in-game and replies !vision yes within the grant window does XyranSharing.jar capture a single authorized Minecraft render frame—never the rest of your desktop. The website playground only simulates this flow locally.",
  ],
  [
    "Consent-based live Minecraft information",
    "Live Paper queries (health, hunger, XP, inventory, held item, equipment, chest/sign lookups) default to off when joining a server and require per-topic session consent via /xyran.",
  ],
  [
    "External AI providers",
    "Depending on how you configure the installer, prompts may route through Google Gemini, OpenAI, OpenRouter, or Cloudflare Workers AI. Content sent to an external provider is governed by that provider’s terms and retention policies.",
  ],
  [
    "Website data practices",
    "This website has no accounts, analytics trackers, credential fields, or live AI connections. Demo mode and FAQ filter state live solely in the URL and browser memory. Artwork and screenshots are bundled directly with the website; typography loads from Google Fonts, and the Download page fetches public release metadata from GitHub’s API.",
  ],
  [
    "Keeping credentials safe",
    "Never share Discord bot tokens, Cloudflare OAuth credentials, AI API keys, plugins/XyranBridge/bridge.key, or plugins/XyranBridge/vision.key in public screenshots, logs, or chat.",
  ],
] as const;

function Privacy() {
  return (
    <main id="main" className="container content-page privacy-content">
      <div className="page-hero">
        <span className="eyebrow">YOUR WORLD. YOUR CHOICE.</span>
        <h1>
          Privacy, without
          <br />
          <span>the mystery.</span>
        </h1>
        <p>Clear explanations of how Xyran AI works and what this website does (and never does).</p>
      </div>

      {sections.map(([title, text]) => (
        <section className="page-panel" key={title}>
          <h2>{title}</h2>
          <p>{text}</p>
        </section>
      ))}

      <div className="info-banner">
        Looking for step-by-step setup or how to manage/uninstall an installation?{" "}
        <Link to="/guide" search={{ setup: "repair" }}>
          Open the Installation &amp; Repair Guide{" "}
          <ArrowRight size={13} style={{ display: "inline" }} />
        </Link>
      </div>
    </main>
  );
}
