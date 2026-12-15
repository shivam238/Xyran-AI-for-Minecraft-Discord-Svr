# Licenses, Dependency Notices & AI Disclosures

## Xyran AI — Minecraft Community Edition
- Independent self-hosted distribution of Xyran AI for Minecraft Paper 26.3 and Fabric 26.3.
- All runtime infrastructure (Cloudflare Worker, Durable Object SQLite database, Discord bots, AI provider accounts) belongs to each individual installation owner.

## Third-Party Runtime & Build Dependencies
- **PaperMC Paper API (`26.3`)** — GPLv3 / LGPL / MIT components (compiled against owner/operator-supplied read-only JARs; not redistributed inside XyranBridge).
- **Fabric Loader & Fabric API (`26.3`)** — Apache-2.0 / MIT (`XyranSharing.jar` depends on Fabric Loader and Fabric API at runtime; neither is bundled inside `XyranSharing.jar`).
- **DiscordSRV (`1.30.5`)** — GPLv3. Official GitHub release JAR verified by SHA-256 (`ef2fa1f2eb146c7c77412b7190a7dd33f1fc91282683fe45407739554c8aefef`). Obtain or bundle unmodified with GPLv3 notice if redistributed.
- **Cloudflare Workers / Wrangler / workerd / esbuild** — Apache-2.0 / MIT (used locally for building/deploying the owner's Worker).
- **Python (`cryptography`, `PyYAML`, `PyInstaller`)** — Apache-2.0 / BSD-3-Clause / MIT / GPLv2-with-bootloader-exception.

## Generative AI & Privacy Disclosures
- Xyran AI connects to third-party AI APIs configured by the server owner (Google Gemini, OpenAI, OpenRouter, and Cloudflare Workers AI).
- Player live telemetry in Paper is OFF by default and requires explicit per-topic session consent via `/xyran`.
- Client screen capture (`XyranSharing.jar`) only reads the Minecraft render target after explicit player consent (`/xyran vision` + `!vision yes`) for one question at a time.
