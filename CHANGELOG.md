# Changelog

## 0.1.0 — Community Distribution
- **Worker Runtime (`worker/`)**:
  - Preserved reference personality, Hinglish/English chat triggers, model routing (Gemini -> OpenAI -> OpenRouter -> Workers AI), memory migrations (`001.sql`, `002.sql`), Discord Gateway, DiscordSRV parser, live Paper bridge tools, identity linking (`xyran link`), and scheduled watchdog.
  - Added durable SQLite-backed Vision grant replay rejection (`usedGrant:<digest>`) surviving Durable Object restarts, `VISION_ENABLED` toggle, and optional display-name/language/personality settings defaulting to reference behavior.
- **Paper Bridge & Fabric Client (`minecraft-bridge/`, `minecraft-client/`)**:
  - Verified per-topic consent (`allowsTopic`), `/xyran status`, log redaction of Vision grant tokens, and consistent `@ai` / `xyran` / `!vision status` client handling.
- **Deployment Controller & Setup Wizard (`deployment/`, `installer/`)**:
  - Added cross-platform installation locking, local server/client auto-detection (excluding protected personal paths), Cloudflare prerequisite & free-tier checks, Discord bot/intent/guild/channel inspection + least-privilege invite URLs, AI provider key probing, Xyran Settings customization, transactional install/resume/rollback/uninstall, pairing receipt issuance/revocation, and signed update integration.
- **Updater & Master Dashboard (`updater/`, `master-dashboard/`)**:
  - Made `updater/release.py` cross-platform (Windows `msvcrt` + POSIX `fcntl`), added `--layout server|client|flat` destination mapping and `check` static release feed verification.
  - Added non-sensitive error categorization and signed manifest baseline loading to `master-dashboard/app.py`.
- **Packaging, Website, Scanner & Tests**:
  - Built Linux x64 PyInstaller binaries (`Xyran-Setup-linux-x64`, `Xyran-Dashboard-linux-x64`), added reproducible Windows build script/Inno Setup/CI workflow, static dark-themed website (`website/`), recursive release scanner (`release-tools/scan-release.py`), and independent A/B isolation + unit test suites (`tests/`).
