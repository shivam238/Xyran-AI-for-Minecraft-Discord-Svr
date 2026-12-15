# Supported Compatibility (Xyran AI — Minecraft Community Edition)

Xyran AI maintains one shared AI backend (`protocol: 1`) across all supported Minecraft Paper servers and optional Fabric clients:

| Minecraft | Java Min | Paper Server (`XyranBridge`) | Fabric Client (`XyranSharing`) | Fabric Loader / API | Cross-Version Support |
| --- | --- | --- | --- | --- | --- |
| `26.3` (Default) | Java 25+ | `XyranBridge-26.3.jar` (`XyranBridge.jar`) | `XyranSharing-26.3.jar` (`XyranSharing.jar`) | `>=0.19.0` / `0.169.4+26.3` | Native `777` |
| `26.2` | Java 25+ | `XyranBridge-26.2.jar` | `XyranSharing-26.2.jar` | `>=0.19.0` / `0.161.2+26.2` | ViaVersion / ViaBackwards `5.13.0+` |
| `26.1.2` | Java 25+ | `XyranBridge-26.1.2.jar` | `XyranSharing-26.1.2.jar` | `>=0.19.0` / `0.155.5+26.1.2` | ViaVersion / ViaBackwards `5.13.0+` |
| `1.21.11` | Java 21+ | `XyranBridge-1.21.11.jar` | `XyranSharing-1.21.11.jar` | `>=0.16.0` / `0.141.7+1.21.11` | ViaVersion / ViaBackwards `5.13.0+` |
| `1.21.8` | Java 21+ | `XyranBridge-1.21.8.jar` | `XyranSharing-1.21.8.jar` | `>=0.16.0` / `0.136.1+1.21.8` | ViaVersion / ViaBackwards `5.13.0+` |
| `1.21.4` | Java 21+ | `XyranBridge-1.21.4.jar` | `XyranSharing-1.21.4.jar` | `>=0.16.0` / `0.119.4+1.21.4` | ViaVersion / ViaBackwards `5.13.0+` |
| `1.21.1` | Java 21+ | `XyranBridge-1.21.1.jar` | `XyranSharing-1.21.1.jar` | `>=0.16.0` / `0.116.19+1.21.1` | ViaVersion / ViaBackwards `5.13.0+` |
| `1.20.1` | Java 17+ | `XyranBridge-1.20.1.jar` | `XyranSharing-1.20.1.jar` | `>=0.16.0` / `0.92.13+1.20.1` | ViaVersion / ViaBackwards `5.13.0+` |

- Install **only one** `XyranBridge.jar` matching the Paper server's Minecraft version.
- Each Fabric player needing Vision installs `XyranSharing.jar` matching their own client's Minecraft version (and compatible Fabric API).
- Players connecting with vanilla Minecraft (without `XyranSharing`) continue to receive full server-side AI chat, Discord relay, and `/xyran` telemetry controls.
- Full 64-pair wire test results live in [COMPATIBILITY_MATRIX.md](../COMPATIBILITY_MATRIX.md).
