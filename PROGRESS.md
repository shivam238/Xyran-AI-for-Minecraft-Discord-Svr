# Xyran AI — Minecraft Community Edition Implementation Progress • 14 December 2026

> Keep `.build/` and personal local configs out of git commits and release packages.

## Completed & Verified

* **Worker Runtime (`worker/`)**:
  * Complete Worker + Durable Object implementation (`chat.ts`, `conversation.ts`, `external.ts`, `gateway.ts`, `grounding.ts`, `index.ts`, `live.ts`, `memory.ts`, `provider.ts`, `recall.ts`), SQLite migrations (`001.sql`, `002.sql`), multi-provider priority (`gemini -> openai -> openrouter -> workers-ai`), Discord Gateway, DiscordSRV parser, identity linking (`xyran link`), and scheduled watchdog.
  * Added durable SQLite-backed Vision grant replay prevention (`usedGrant:<sha256>`) surviving DO restarts, plus `VISION_ENABLED`, `DISPLAY_NAME`, `LANGUAGE_MODE`, and `PERSONALITY_NOTE` controls.
  * Rebuilt `dist/worker.mjs` and verified `117/117` chat tests, ESLint (`0` errors/warnings), and `workerd` runtime tests (`pilot` PASS).

* **Minecraft Bridge & Fabric Client (`minecraft-bridge/`, `minecraft-client/`)**:
  * Compiled `dist/XyranBridge.jar` against Paper `26.3` libraries (`Bridge.allowsTopic`, `/xyran status`, `Bridge.SECRET_LINE` `v1.` Vision token sanitization) and `dist/XyranSharing.jar` against Fabric `26.3` (`!vision status`, `@ai` trigger parity, expiry checks).

* **Deployment Controller & Setup Wizard (`deployment/controller.py`, `installer/`)**:
  * Minimalist light-mode 6-step Setup Wizard (`Welcome`, `Minecraft Server Folder`, `Connect Cloudflare`, `Connect Discord`, `Choose AI Plan`, `Ready to Install`), plus dedicated `Manage Installation` and optional `Player Vision` flows.
  * Automatic portable **Node.js 22 LTS** (`nodejs.org` `SHASUMS256.txt` verified + safe tar/zip extraction) + `wrangler` runtime installation into `~/.local/share/xyran/runtime` (`%LOCALAPPDATA%\xyran\runtime` on Windows) so Linux/Windows users do not need pre-installed Node.js.
  * Safe Paper `26.3`, DiscordSRV `1.30.5`, Fabric Loader `26.3`, and Fabric API `26.3` auto-setup with checksum verification, cross-platform installation locking, `0o600` secret files, Discord two-bot/guild/channel/owner inspection & auto-suggestions, provider key probing, transactional rollback, and Ed25519 signed update support (`updater/release.py`).
  * Standalone Master Dashboard app removed cleanly from installer flows, build scripts, and `dist/SHA256SUMS`.

* **Live & Isolated Verification Completed**:
  * Verified Cloudflare Worker deployment lifecycle (isolated test Worker deployed via Cloudflare API/MCP, tested `/community/v1/verify` & `/status`, DO SQLite `schema: 1`, Workers AI, Vision HMAC `204` -> replay `409`, real `paper-26.3.jar` + `XyranBridge.jar` TLS WebSocket `"bridge": true`, then deleted test Worker cleanly).
  * Verified blank-PC zero-Node runtime provisioning in an isolated temp environment (`shutil.which` hidden for `node`/`npm`/`wrangler`, real `nodejs.org` `v22.24.0` download + SHA-256 verify + `wrangler 4.173.1` install & execution).
  * Passed `15/15` pytest suites, `release-tools/scan-release.py` (`0` leaks), and `sha256sum -c SHA256SUMS` across all 4 release artifacts (`XyranBridge.jar`, `XyranSharing.jar`, `worker.mjs`, `Xyran-Setup-linux-x64`).

## Pending External / Host Verification

* Live Discord Gateway connection with two non-protected test bots + DiscordSRV `1.30.5` live guild message round trip and offline-Minecraft Discord AI chat.
* Live Fabric `26.3` client gameplay (`Screenshot.takeScreenshot` render capture and multimodal vision inference).
* Building and executing Windows x64 binaries (`Xyran-Setup-win64.exe` / `Xyran-Setup.exe`) on a Windows host or via `.github/workflows/build-release.yml`.
* Official offline Ed25519 signing using the maintainer's offline private key (`updater/release.py`).
