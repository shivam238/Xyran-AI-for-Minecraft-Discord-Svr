# Xyran AI — Minecraft Community Edition Build & Release Guide

## Local Source & Reproducible Builds
- **Worker bundle**: Run `npm ci` in `worker/`, `npm test`, and `bash release-tools/build-worker.sh` from the repository root to produce `dist/worker.mjs`.
- **Java artifacts (Paper 26.3 + Fabric 26.3)**:
  ```sh
  python3 release-tools/build-java.py \
    --paper-libraries PATH_TO_26_3_SERVER_LIBRARIES \
    --launcher-libraries PATH_TO_PRISM_LIBRARIES \
    --fabric-api PATH_TO_FABRIC_API_26_3_JAR
  ```
  Produces `dist/XyranBridge.jar` and `dist/XyranSharing.jar` and runs `ai.xyran.Test`.
- **Linux x64 desktop executables**:
  ```sh
  bash release-tools/build-linux.sh
  ```
  Produces `dist/Xyran-Setup-linux-x64` via PyInstaller and refreshes `dist/SHA256SUMS`.
- **Windows x64 desktop installer (reproducible workflow)**:
  - Run `.\release-tools\build-windows.ps1` on Windows x64 (with Python 3.12+, PyInstaller, PyYAML, cryptography, and optional Inno Setup `iscc` for `release-tools/xyran-setup.iss`), or trigger `.github/workflows/build-release.yml` manually via `workflow_dispatch`.
  - Windows binaries are NOT built or tested on this Linux host.

## Release Qualification & Security Gate
Before distributing any release:
1. Run `python3 release-tools/scan-release.py` to confirm zero secrets, zero personal identifiers/paths, zero `.build` leakage, and valid `dist/SHA256SUMS`.
2. Sign releases offline using `updater/release.py sign` with an offline Ed25519 private key (never commit or bundle signing private keys).
3. Review [docs/LICENSES_AND_NOTICES.md](docs/LICENSES_AND_NOTICES.md) and [docs/MODRINTH_ELIGIBILITY.md](docs/MODRINTH_ELIGIBILITY.md) before publishing.
4. Do not publish publicly or deploy to external accounts without explicit maintainer authorization.

## Official References
- Modrinth rules & AI disclosure: https://modrinth.com/legal/rules/ and https://support.modrinth.com/en/articles/16551575-disclosure-and-usage-of-ai
- Cloudflare Durable Objects & Workers AI pricing: https://developers.cloudflare.com/durable-objects/platform/pricing/ and https://developers.cloudflare.com/workers-ai/platform/pricing/
- DiscordSRV configuration: https://docs.discordsrv.com/config/
