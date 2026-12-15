# Xyran AI — Build & Release Guide

## Prerequisites
- **Java**:
  - JDK 25 (`/usr/lib/jvm/java-25-openjdk`) for `26.3`, `26.2`, `26.1.2`
  - JDK 21 (auto-provisioned via Gradle Foojay toolchain resolver or preinstalled) for `1.21.11`, `1.21.8`, `1.21.4`, `1.21.1`
  - JDK 17 (`/usr/lib/jvm/java-17-temurin-jdk`) for `1.20.1` & `:minecraft-common`
- **Gradle**: `9.9.0`
- **Node.js / npm**: Node 22+ for `worker/` and `website/`
- **Python**: 3.12+ with `pyyaml`, `cryptography`, `pytest`, and `pyinstaller` (for Linux/Windows setup binary builds)

## Build Commands

### Build Everything (Worker + All 16 JARs + Verification)
```bash
./release-tools/build-all
```
Optional flags:
- `--server-only`: build all 8 `XyranBridge-<ver>.jar` server plugins only
- `--client-only`: build all 8 `XyranSharing-<ver>.jar` client mods only
- `--skip-worker`: build all 16 Java artifacts and stage/verify without rebuilding `dist/worker.mjs`

### Build a Single Minecraft Version
```bash
./release-tools/build-version 1.21.4
./release-tools/build-version 1.20.1 --client-only
./release-tools/build-version 26.2 --server-only
```
Unknown versions fail immediately with exit code `2`.

### Verify Staged Artifacts & Security Scan
```bash
./release-tools/verify-artifacts
python3 release-tools/scan-release.py
```

### Build Installer Packages
- **Linux onefile & portable archives**:
  ```bash
  bash release-tools/build-linux.sh
  python3 release-tools/build-windows-zip.py
  ```
- **Windows x64 binary** (run on Windows with PyInstaller, optionally Inno Setup `iscc`):
  ```powershell
  .\release-tools\build-windows.ps1
  ```
  Or portable `dist/Xyran-Setup-Windows.zip` generated reproducibly on Linux/CI via `python3 release-tools/build-windows-zip.py`.

### Sync Website Catalog, Test & Build
```bash
python3 release-tools/sync-website-catalog.py
cd website && npm test && npm run build
```

### Run Full Test Suites
```bash
gradle :minecraft-common:check --no-daemon
cd worker && npm test && cd ..
cd website && npm test && cd ..
pytest -v tests/
```
