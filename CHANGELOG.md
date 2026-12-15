# Changelog

## 0.2.1 — Instant Screen Vision, Anti-Hallucination & Scene Routing
- **Worker Vision & Intent Routing (`worker/src/conversation.ts`, `worker/src/index.ts`)**:
  - Added deterministic `asksDirectScreenVision` fast-path for explicit screen/screenshot checks so `xyran meri screen pe kya dikh raha hai` and `xyran meri screen dekh paa rahe ho kya` invoke Vision directly without an extra LLM router hop.
  - Prevented `tool: "block"` with `focus: "exact"` from substituting a single block name on general scene/build questions when Vision is active unless the player explicitly asks about `block`/`blocks`/redstone `repeater`/`comparator`/`delay`/`ticks`.
  - Added router blind-reply override and `ye kya hai` pointing fallback so hallucinated `"Screen nahi dikh rahi"` responses or transient router misses invoke `getVision` whenever Vision is available.
  - Extended `asksTargetIdentity` to match trailing `samne` (`ye kon hai samne`) for direct Paper entity resolution.

## 0.2.0 — Multi-Version & Cross-Version Ecosystem
- **Supported Targets (`26.3`, `26.2`, `26.1.2`, `1.21.11`, `1.21.8`, `1.21.4`, `1.21.1`, `1.20.1`)**:
  - Added multi-project Gradle build (`settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`) with Java toolchains (`Java 25` for `26.x`, `Java 21` for `1.21.x`, `Java 17` for `1.20.1` & `minecraft-common`) and Fabric Loom Intermediary remapping (`net.fabricmc.fabric-loom-remap`) for `1.21.x` and `1.20.1`.
  - Built 8 version-specific `XyranBridge-<ver>.jar` Paper plugins and 8 version-specific `XyranSharing-<ver>.jar` Fabric mods alongside canonical `26.3` `XyranBridge.jar` / `XyranSharing.jar`.
- **Shared Core & Version Adapters (`minecraft-common/`, `minecraft-bridge/`, `minecraft-client/`)**:
  - Extracted `minecraft-common` (Java 17) shared protocol, HMAC consent grants, probe hash normalization, capability negotiation (`xyran:capabilities`), ABGR->ARGB legacy pixel conversion, JPEG compression, build survey, activity tracking, and safe log sanitization.
  - Added `ModernPaperBridge`, `PaperBrigadierCommand` (`1.21.4+`), `Bukkit.getCommandMap()` registrar (`1.21.1`), `LegacyPaper120Bridge` (`1.20.1` Java 17), `V26FabricMod`, `V12111FabricMod` (`Identifier`), `V121FabricMod`, and `V120FabricMod` (`PacketByteBufs`).
- **Central Compatibility Catalog, Installer & Strict Updater (`compatibility/`, `deployment/`, `installer/`, `updater/`)**:
  - Added `compatibility/versions.json`, `dependencies/locks.json`, `catalog.py`, `resolver.py`, and 64-pair `test-matrix/matrix.json`.
  - Upgraded desktop setup wizard (`installer/`) with Automatic/Manual version selectors, cross-version ViaVersion/ViaBackwards detection, duplicate Fabric API detection, shared `.minecraft/mods/` isolated-profile creation, and SHA-256 verified artifact resolution/caching.
  - Enforced `compatible_minecraft` and `min_installer_version` inside `updater/release.py` alongside `xyran:vision_key` listening checks inside `BridgeCore.grantVision`.
- **Worker, Website & Release Automation (`worker/`, `website/`, `release-tools/`, `.github/workflows/`)**:
  - Added optional rapid-question `probe` correlation inside `worker/src/index.ts` `VisionStore`.
  - Added `release-tools/build-all`, `release-tools/build-version`, `release-tools/verify-artifacts`, `release-tools/sync-website-catalog.py`, GitHub Actions Java build matrix, Linux/portable bundling with `compatibility/`, and catalog-driven version selection + compatibility table on `website/src/routes/download.tsx`.

## 0.1.0 — Xyran AI (Minecraft Community Edition)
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
