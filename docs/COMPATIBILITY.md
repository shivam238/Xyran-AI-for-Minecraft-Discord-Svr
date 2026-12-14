# Version Compatibility Architecture

## Verified Baseline (0.1.0)
- **Minecraft Server**: Paper `26.3`, Java `25`, `XyranBridge` `2.2.0` (`paper-plugin.yml` `api-version: '26.3'`).
- **Discord Relay**: DiscordSRV `1.30.5` (official release digest verified).
- **Minecraft Client**: Fabric Loader `>=0.19.0`, Fabric API `26.3` (`0.169.0+26.3`), `XyranSharing` `1.1.0`.
- **Worker Protocol**: `protocol: 1` (`/paper/v1`, `/client/v1/vision`, `/community/v1/status`, `/community/v1/verify`).

## Supporting Additional Minecraft Versions Safely
Do **not** simply edit `fabric.mod.json` or `paper-plugin.yml` to claim support for older or newer versions. Minecraft rendering APIs (`NativeImage`, `Screenshot.takeScreenshot`, `Identifier`, `CustomPacketPayload`), Paper Brigadier commands, and Adventure components differ across major versions.

To support an additional Minecraft version (e.g., `1.21.x`):
1. Create a dedicated version-pinned source/build target (e.g., `minecraft-client/versions/<mc_version>/` or Gradle Loom multi-project subproject) compiled against that exact version's Minecraft JAR, Fabric Loader, and Fabric API.
2. Keep the wire protocol (`xyran:vision_key`, `/client/v1/vision` JSON schema, and `/paper/v1` WebSocket JSON schema) versioned and backwards-compatible (`protocol: 1`).
3. Publish version-specific JARs and record exact compatibility ranges in the signed release manifest (`compatible_minecraft`).
4. Let the client/installer match the user's exact `mmc-pack.json` / launcher version JSON before installing.
