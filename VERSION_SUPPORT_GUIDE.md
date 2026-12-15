# Adding Future Minecraft Versions & Personal Edition Migration Guide

## Adding a New Minecraft Version to Community Edition
All shared protocol, AI routing, consent verification, Worker SQL/KV storage, installer logic, and server survey/activity logic live outside versioned folders. Adding a future Minecraft release requires only pinned metadata + wiring the closest thin adapter:

1. **Research & Pin Dependencies (`compatibility/dependencies/locks.json`)**:
   - Record exact `mc_protocol`, `family`, `unobfuscated` flag, `client_java`, `server_java`, `loom_plugin` (`net.fabricmc.fabric-loom` if unobfuscated, `net.fabricmc.fabric-loom-remap` if obfuscated), Fabric Loader minimum/pinned version, exact Fabric API version + Modrinth URL + SHA-512, Paper API Maven coordinate + Fill v3 server build + SHA-256, and compatible `ViaVersion` / `ViaBackwards` minimum versions.
2. **Add Catalog Target (`compatibility/versions.json`)**:
   - Append the new version string to `target_order` and add its `server` and `client` entries under `versions` with `"status": "experimental"` and `"verification_status": "planned"` until compiled and tested.
   - Regenerate the compatibility matrix scaffold (`python3 -c "from compatibility import catalog; ..."` or add the new row/column pairs cleanly to `compatibility/test-matrix/matrix.json`).
3. **Add Client Subproject (`minecraft-client/versions/<mc>/`)**:
   - Create `build.gradle.kts`, `src/main/resources/fabric.mod.json`, and `src/main/java/ai/xyran/client/Sharing.java`.
   - Reuse `adapters/v26_common`, `adapters/v1_21_11`, `adapters/v1_21_common`, or `adapters/v1_20_1`, or create a new minimal adapter under `minecraft-client/adapters/` only if Mojang/Fabric changed a client API (`RenderTarget`, `NativeImage`, `Screenshot`, `Identifier`, networking).
   - Register `:minecraft-client:<slug>` in `settings.gradle.kts` and compile (`./release-tools/build-version <mc> --client-only`). Fix any compiler errors directly in a tiny adapter rather than touching `minecraft-common`.
4. **Add Bridge Subproject (`minecraft-bridge/versions/<mc>/`)**:
   - Create `build.gradle.kts`, `src/main/resources/paper-plugin.yml`, and `src/main/java/ai/xyran/Bridge.java` reusing `adapters/modern_paper` (+ `adapters/modern_paper_command` when `BasicCommand` applies).
   - Register `:minecraft-bridge:<slug>` in `settings.gradle.kts` and compile (`./release-tools/build-version <mc> --server-only`).
5. **Verify, Build & Sync**:
   - Run `./release-tools/build-all` to stage JARs, update `compatibility/versions.json` SHA-256 digests + `dist/SHA256SUMS`, and verify manifests/checksums/Intermediary bytecode.
   - Boot an isolated disposable Paper server with `ViaVersion` / `ViaBackwards`, verify custom payload registration (`xyran:vision_key`), launch Fabric client GUI gameplay, update matrix/catalog statuses honestly, and run `python3 release-tools/sync-website-catalog.py` before testing `website/` and `tests/`.

---

## Future Personal Edition Migration Notes (Informational Only)
> **Scope Notice**: Community Edition development did NOT read, modify, restart, or touch any files in the separate personal Xyran installation or personal server instances. The notes below summarize architectural lessons learned strictly from the Community Edition implementation for any future separate personal-edition migration:

1. **Adopt the Three-Layer Split (`common` + `adapter` + `version`)**:
   - Keep protocol constants, consent token validation, JPEG compression/ABGR conversion, and server query formatting in a Java 17 shared core; avoid Java 21+ stdlib calls (`HttpClient.shutdownNow()`, `Thread.ofPlatform()`) inside shared modules.
2. **Client Rendering & Networking Adapter Pitfalls Identified**:
   - Minecraft `26.2` and `26.3` expose `mc.gameRenderer.mainRenderTarget()`; `26.1.2` exposes `mc.getMainRenderTarget()`.
   - Minecraft `1.21.11` renamed `net.minecraft.resources.ResourceLocation` to `Identifier` while keeping `PayloadTypeRegistry.playS2C()` / `playC2S()`.
   - Minecraft `1.21.4`–`1.21.11` replaced `player.sendSystemMessage(...)` with `player.displayClientMessage(..., false)`.
   - Minecraft `1.21.4` and `1.21.1` / `1.20.1` return synchronous `NativeImage` from `Screenshot.takeScreenshot(target)`, and `1.21.1` / `1.20.1` expose ABGR `getPixelRGBA` requiring channel conversion before ARGB `BufferedImage.setRGB` (`ImageEncoder.abgrToArgb`).
   - Obfuscated versions (`<= 1.21.11`) require `net.fabricmc.fabric-loom-remap` + `remapJar` producing Intermediary-mapped production JARs.
3. **Server Command Compatibility**:
   - Paper `1.21.4+` supports `JavaPlugin.registerCommand(..., BasicCommand)`; Paper `1.21.1` needs `Bukkit.getCommandMap()` (or Lifecycle `COMMANDS`); Paper `1.20.1` compiles on Java 17 with `plugin.yml` `CommandExecutor`.
4. **Installer Conflict Guards**:
   - Never share one `.minecraft/mods/` folder across multiple Fabric profiles on different MC versions; use isolated per-version `gameDir` folders.
   - Treat custom plugin channel delivery via ViaVersion/ViaBackwards as unverified until tested on the specific server+translator build; check `Player.getListeningPluginChannels().contains("xyran:vision_key")` before assuming Vision mod availability.
