# Xyran AI — Minecraft Community Edition: Multi-Version Architecture Plan

## Architecture Overview
Xyran AI separates version-independent AI/Worker/protocol logic from thin, pinned per-version Minecraft adapters:

1. **Central Compatibility Catalog (`compatibility/`)**:
   - `compatibility/versions.json` — single source of truth for all 8 supported targets (`26.3`, `26.2`, `26.1.2`, `1.21.11`, `1.21.8`, `1.21.4`, `1.21.1`, `1.20.1`).
   - `compatibility/dependencies/locks.json` — pinned Gradle (`9.9.0`), Fabric Loom (`net.fabricmc.fabric-loom:1.20.1` for 26.x, `net.fabricmc.fabric-loom-remap:1.20.1` for 1.21.x/1.20.1), Fabric Loader (`0.20.1`), exact Fabric API URLs + SHA-512s, Paper API snapshots, Paper server build URLs + SHA-256s, ViaVersion `5.13.0` + ViaBackwards `5.13.0` + DiscordSRV `1.30.5`.
   - `compatibility/catalog.py` & `compatibility/resolver.py` — strict exact-match resolver (refuses unknown versions rather than guessing), cross-version translator inspection, duplicate Fabric API check, and shared `.minecraft/mods/` profile conflict check.
   - `compatibility/test-matrix/matrix.json` — full 64-pair (`8 servers × 8 clients`) directional compatibility matrix.

2. **Shared Java 17 Core (`minecraft-common/`)**:
   - Protocol constants (`ProtocolConstants`), consent grant parsing/HMAC (`VisionGrant`), Hinglish/English trigger & probe hash normalization (`QuestionParser`), capability payload (`CapabilityMessage`), safe log redaction (`LogSanitizer`), item filter aliases (`ItemFilter`), 11×11×11 build survey (`BuildSurvey`), activity tracking (`ActivityTracker`), bounded JPEG + ABGR/ARGB scaling (`ImageEncoder`), one-time consent state machine (`VisionConsentManager`), and Java 17 compatible HTTP upload (`HttpVisionClient`).

3. **Thin Server Adapters (`minecraft-bridge/`)**:
   - `minecraft-bridge/common/` — `ServerAdapter`, `BridgeCore`, `LinkClient` (explicit single-thread executor; no Java 21-only `HttpClient.shutdownNow()`).
   - `minecraft-bridge/adapters/modern_paper/` — shared Paper `1.21.x` & `26.x` Bukkit/Adventure implementation.
   - `minecraft-bridge/adapters/modern_paper_command/` — `BasicCommand` Brigadier registration for Paper `1.21.4`+.
   - `minecraft-bridge/versions/1.21.1/` — uses `Bukkit.getCommandMap()` command registration (before `JavaPlugin.registerCommand` existed).
   - `minecraft-bridge/adapters/legacy_paper_1_20_1/` — Java 17 Bukkit `plugin.yml` `CommandExecutor` adapter for Paper `1.20.1`.

4. **Thin Client Adapters (`minecraft-client/`)**:
   - `minecraft-client/common/` — `ClientAdapter`, `SharingClientCore`.
   - `minecraft-client/adapters/v26_common/` — unobfuscated 26.x (`Identifier`, `PayloadTypeRegistry.clientboundPlay()/serverboundPlay()`, `player.sendSystemMessage`, `Screenshot.takeScreenshot(target, consumer)`), parameterized per render target (`mc.gameRenderer.mainRenderTarget()` on `26.3`/`26.2`, `mc.getMainRenderTarget()` on `26.1.2`).
   - `minecraft-client/adapters/v1_21_11/` — `Identifier` + `playS2C()`/`playC2S()` + `player.displayClientMessage` + Intermediary `remapJar`.
   - `minecraft-client/adapters/v1_21_common/` — `ResourceLocation` + `playS2C()`/`playC2S()` + `displayClientMessage` + `remapJar` (`CaptureStrategy` handles async `1.21.8` vs sync ARGB `1.21.4` vs sync ABGR `1.21.1`).
   - `minecraft-client/adapters/v1_20_1/` — legacy `PacketByteBufs` + `ResourceLocation` networking on Java 17 + `getPixelRGBA` (`abgrInput = true`) + `remapJar`.

5. **Worker & Website & Installer Integration**:
   - `worker/src/index.ts` — optional rapid-question `probe` correlation inside `VisionStore` while keeping protocol v1 backwards compatible.
   - `deployment/controller.py`, `installer/`, `updater/release.py` — automatic and manual version selection, dependency verification, isolated `.minecraft` profile helper, SHA-256 verified artifact resolution & caching, and strict `compatible_minecraft` + `min_installer_version` enforcement.
   - `website/` — catalog-synced (`release-tools/sync-website-catalog.py`) version selector and compatibility table on `/download`.
