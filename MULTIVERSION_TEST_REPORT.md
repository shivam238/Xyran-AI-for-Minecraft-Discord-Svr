# Multi-Version Test Report

## Verification Tiers (Observed in This Workspace)
| Layer | Coverage | Result |
| --- | --- | --- |
| **Compilation & Remapping** | All 8 client targets + all 8 bridge targets (`26.3`, `26.2`, `26.1.2`, `1.21.11`, `1.21.8`, `1.21.4`, `1.21.1`, `1.20.1`) using Java 25, Java 21, Java 17; `remapJar` Intermediary bytecode verified via `javap` | **Passed** |
| **Java 17 Core Tests (`:minecraft-common:check`)** | Protocol v1 constants, HMAC Vision grant signing/expiry/wrong-player rejection, consent state transitions, rapid duplicate question blocking, disconnect invalidation, Hinglish/Hindi UTF-8 SHA-256 probe hashes, ABGR->ARGB conversion & bounded JPEG encoding, capability JSON | **Passed** |
| **Worker Tests (`cd worker && npm test`)** | Unit/integration tests + `workerd` Durable Object pilot + rapid-question probe mismatch test in `chat.test.mjs` | **Passed (`117` `node:test` + `workerd` pilot)** |
| **Isolated Paper Server Boot + 64-Pair Wire Lab** | Real Paper servers (`26.3`, `26.2`, `26.1.2`, `1.21.11`, `1.21.8`, `1.21.4`, `1.21.1`, `1.20.1`) booted in disposable `.build/lab-*` folders with `XyranBridge-<ver>.jar`, `ViaVersion-5.13.0.jar`, `ViaBackwards-5.13.0.jar`, connecting all 8 Minecraft client protocols (`777`–`763`) + vanilla no-mod clients (`VanillaTest`) | **Passed (`64/64` pairs + `8/8` vanilla fallback)** |
| **Installer, Controller, Updater & Multi-Version QA (`pytest tests/`)** | Exact resolution, unknown version rejection, duplicate Fabric API detection, shared `.minecraft/mods/` conflict detection, isolated profile creation, `compatible_minecraft` & `min_installer_version` enforcement, tamper rejection, rollback, UI navigation | **Passed (`20/20` tests, zero skipped)** |
| **Workerd Latency Benchmark (`tests/test_multiversion_qa.py`)** | 20 sequential `/community/v1/status` calls against real `workerd` + SQLite Durable Object | **avg `0.46ms`, p95 `0.58ms`** |
| **Website Tests & Build (`website/`)** | Vitest product/routing/catalog checks (`15` tests) + Vite client/SSR build | **Passed** |
| **Release Security Scan (`scan-release.py`)** | Recursive secret, protected identifier, forbidden filename, `SHA256SUMS` & JAR integrity scan | **Passed** |

## Tests Requiring Manual Interactive Verification
- Launching full graphical Mojang-authenticated Fabric client sessions (Prism Launcher / Official Launcher) with GPU rendering for each of the 8 `XyranSharing-<ver>.jar` builds to visually inspect in-game framebuffer screenshots across macOS/Windows/Linux OpenGL drivers (`1.20.1` & `1.21.1` ABGR color channels, `1.21.4` sync ARGB capture, `1.21.8`/`1.21.11`/`26.1.2`/`26.2`/`26.3` callback/renderer render target capture).
- Running native Windows GUI setup binary build (`.\release-tools\build-windows.ps1` + Inno Setup `iscc`) on a Windows host or GitHub Actions `windows-2022` runner.
- End-to-end live testing against external personal Discord accounts / Cloudflare dashboard credentials (intentionally excluded from this isolated workspace).
