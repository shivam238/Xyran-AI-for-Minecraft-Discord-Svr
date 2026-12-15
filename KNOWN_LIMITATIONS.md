# Known Limitations (Community Edition — Multi-Version)

1. **Interactive Graphical Client Launch Not Run Headlessly**:
   - All 8 Fabric client mods compiled cleanly against their target Minecraft + Fabric API JARs, Intermediary bytecode was verified via `javap`, and all 64 server×client TCP protocol + `xyran:vision_key` custom-payload deliveries succeeded against real booted Paper servers. However, full graphical OpenGL client launch with framebuffer capture (`RenderTarget` / `NativeImage`) has not yet been manually run inside an authenticated Minecraft desktop GUI session for the newly added versions (`26.2`, `26.1.2`, `1.21.11`, `1.21.8`, `1.21.4`, `1.21.1`, `1.20.1`), so those targets remain tagged `experimental` until live gameplay verification is completed.
2. **Windows Native `.exe` / Inno Setup Compilation Requires Windows**:
   - Linux packaging (`Xyran-Setup-linux-x64`), cross-platform archives (`Xyran-Setup-Windows.zip`, `Xyran-Setup-Linux.tar.gz`), and Windows build scripts (`release-tools/build-windows.ps1`, `xyran-setup.iss`, GitHub Actions `windows-2022` workflow) are built and verified in source; `Xyran-Setup-win64.exe` and `Xyran-Setup.exe` must be built on Windows (`windows-2022` CI job or Windows workstation).
3. **Cross-Version Custom Channel Dependence on Server Protocol Translators**:
   - Joining a Paper server from a different Minecraft client version requires **ViaVersion** (newer client -> older server) or **ViaVersion + ViaBackwards** (older client -> newer server), plus an intermediary proxy or plugin configuration that preserves `minecraft:register` / `xyran:vision_key` plugin messages. If a proxy/translator drops custom payloads or a player uses vanilla without `XyranSharing`, `BridgeCore.grantVision` notifies the player cleanly while normal AI chat remains unaffected.
4. **Target Support Policy**:
   - Only exact listed versions (`26.3`, `26.2`, `26.1.2`, `1.21.11`, `1.21.8`, `1.21.4`, `1.21.1`, `1.20.1`) are resolved. Unknown or minor/snapshot versions fail explicitly rather than falling back to the nearest build.
5. **1.20.1 Bundle Inspection Scope**:
   - Legacy `1.20.1` uses Bukkit `plugin.yml` `CommandExecutor` (`LegacyPaper120Bridge`) rather than Paper Brigadier `BasicCommand` (introduced in 1.21.4), while retaining identical `/xyran` subcommands, topics, log redaction, survey, and Worker Link features.
