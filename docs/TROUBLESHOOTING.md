# Xyran AI — Minecraft Community Edition Troubleshooting Guide

## Cloudflare OAuth / Deployment
- **Wrangler login fails or hangs**: Ensure a default web browser is available and re-click **Sign in with Cloudflare** in Xyran AI Setup. Xyran AI uses an isolated temporary OAuth profile and never reads your system's global Wrangler login.
- **No `workers.dev` subdomain**: Log into the Cloudflare Dashboard -> Workers & Pages and register your free `*.workers.dev` subdomain once, then retry with the same target folder.
- **Interrupted deployment**: Retry with the same target folder. Xyran AI reads `.xyran/receipt.json` to reuse your `install_id`, `bridge.key`, and `vision.key` without duplicating Workers.

## Discord Bots & DiscordSRV
- **Bot does not see chat messages**: Enable **Message Content Intent** for BOTH the Primary AI Bot and the DiscordSRV Relay Bot in the Discord Developer Portal.
- **Minecraft chat not reaching Xyran**: Check `plugins/DiscordSRV/config.yml` has `DiscordChatChannelBlockBots: false` and `Experiment_WebhookChatMessageDelivery: false`, and `messages.yml` uses `%username% » %message%`.
- **Duplicate replies**: Ensure Primary AI Bot and Relay Bot are two distinct Discord applications (`BOT_ID != BRIDGE`).

## Paper Bridge & Fabric Vision
- **`/xyran` shows `cloud link: offline`**: Confirm `plugins/XyranBridge/origin` contains `https://xyran-<install_id>.<subdomain>.workers.dev` and `bridge.key` matches the Worker's `PAPER_KEY`. Restart Paper after setup or updates.
- **Live query says `sharing off`**: Run `/xyran` in-game and click the topic (e.g., `stats`, `gear`, `items`) to enable it for your current login session.
- **Vision screenshot not attached**: Run `/xyran vision` in-game, then type `!vision yes` within 90 seconds, then send your `xyran ...` question. Ensure a vision-capable provider (Gemini / OpenAI / OpenRouter) is configured.
