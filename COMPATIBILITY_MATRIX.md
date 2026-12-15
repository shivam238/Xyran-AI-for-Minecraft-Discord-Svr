# Xyran AI — Multi-Version Compatibility Matrix

Generated from [versions.json](compatibility/versions.json) and [matrix.json](compatibility/test-matrix/matrix.json).

## Verification Legend
- **wire_verified**: Disposable Paper server booted with `XyranBridge-<srv>.jar`, `ViaVersion 5.13.0`, and `ViaBackwards 5.13.0`; client protocol connected, completed handshake/configuration/play, registered `xyran:vision_key`, ran `/xyran vision`, and received a signed HMAC offer.
- **compiled_remapped**: Client Fabric mod compiled against exact Minecraft JAR + Fabric API, Intermediary-remapped when obfuscated (`1.20.1`–`1.21.11`), and verified in `dist/XyranSharing-<ver>.jar`.
- **manual GPU client launch pending**: Full OpenGL frame capture + interactive GUI gameplay on each client build requires a desktop GPU Minecraft session (headlessly tested at bytecode + TCP protocol layer here).

## Supported Target Summary

| Minecraft | Protocol | Java (Server / Client) | Fabric Loader / API | Paper Build | Bridge Artifact | Sharing Artifact | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `26.3` | 777 | Java 25+ / 25+ | `0.20.1` / `0.169.4+26.3` | `#277` | `XyranBridge-26.3.jar` | `XyranSharing-26.3.jar` | supported (`server_and_wire_verified`) |
| `26.2` | 776 | Java 25+ / 25+ | `0.20.1` / `0.161.2+26.2` | `#135` | `XyranBridge-26.2.jar` | `XyranSharing-26.2.jar` | experimental (`server_and_wire_verified`) |
| `26.1.2` | 775 | Java 25+ / 25+ | `0.20.1` / `0.155.5+26.1.2` | `#74` | `XyranBridge-26.1.2.jar` | `XyranSharing-26.1.2.jar` | experimental (`server_and_wire_verified`) |
| `1.21.11` | 774 | Java 21+ / 21+ | `0.20.1` / `0.141.7+1.21.11` | `#133` | `XyranBridge-1.21.11.jar` | `XyranSharing-1.21.11.jar` | experimental (`server_and_wire_verified`) |
| `1.21.8` | 772 | Java 21+ / 21+ | `0.20.1` / `0.136.1+1.21.8` | `#60` | `XyranBridge-1.21.8.jar` | `XyranSharing-1.21.8.jar` | experimental (`server_and_wire_verified`) |
| `1.21.4` | 769 | Java 21+ / 21+ | `0.20.1` / `0.119.4+1.21.4` | `#232` | `XyranBridge-1.21.4.jar` | `XyranSharing-1.21.4.jar` | experimental (`server_and_wire_verified`) |
| `1.21.1` | 767 | Java 21+ / 21+ | `0.20.1` / `0.116.19+1.21.1` | `#133` | `XyranBridge-1.21.1.jar` | `XyranSharing-1.21.1.jar` | experimental (`server_and_wire_verified`) |
| `1.20.1` | 763 | Java 17+ / 17+ | `0.20.1` / `0.92.13+1.20.1` | `#196` | `XyranBridge-1.20.1.jar` | `XyranSharing-1.20.1.jar` | experimental (`server_and_wire_verified`) |

## 8 × 8 Directional Server × Client Wire Grid (`64/64` Pairs Verified)

| Server \ Client | `26.3` | `26.2` | `26.1.2` | `1.21.11` | `1.21.8` | `1.21.4` | `1.21.1` | `1.20.1` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Paper `26.3`** | PASS (native) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) |
| **Paper `26.2`** | PASS (ViaVersion) | PASS (native) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) |
| **Paper `26.1.2`** | PASS (ViaVersion) | PASS (ViaVersion) | PASS (native) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) |
| **Paper `1.21.11`** | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (native) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) |
| **Paper `1.21.8`** | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (native) | PASS (ViaBackwards) | PASS (ViaBackwards) | PASS (ViaBackwards) |
| **Paper `1.21.4`** | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (native) | PASS (ViaBackwards) | PASS (ViaBackwards) |
| **Paper `1.21.1`** | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (native) | PASS (ViaBackwards) |
| **Paper `1.20.1`** | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (ViaVersion) | PASS (native) |
