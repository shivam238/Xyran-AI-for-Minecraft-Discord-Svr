<p align="center">
  <img src="website/public/xyran-logo.png" alt="Xyran AI Logo" width="120" />
</p>

# Xyran AI — Minecraft Community Edition

Self-hosted AI companion setup & bridge for **Minecraft Paper 26.3**, **Fabric 26.3** (optional Player Vision), **Discord** (two-bot DiscordSRV architecture), and **Cloudflare Workers + Durable Objects** (`Xyran-AI-for-Minecraft-Discord-Svr`).

**Official Website:** https://xyran-ai-minecraft.web.app

> Each server owner runs and owns their own Cloudflare Worker, Durable Object SQLite memory, Discord bots, and optional external AI provider keys.

## What's Inside

| Component | Path | Purpose |
| :--- | :--- | :--- |
| **Desktop Setup Wizard** | [`installer/`](installer/) | 6-step consumer GUI for Server Setup, Player Vision (`XyranSharing.jar`), Repair, Update & Uninstall |
| **Deployment Engine** | [`deployment/`](deployment/) | Server/client auto-detection, Cloudflare OAuth + Worker deploy, portable Node 22 + Wrangler auto-setup, Discord bot inspection |
| **Cloudflare Worker** | [`worker/`](worker/) | Durable Object SQLite memory, Discord Gateway client, Gemini / OpenAI / OpenRouter / Workers AI failover, `/paper/v1` WebSocket |
| **Paper Plugin** | [`minecraft-bridge/`](minecraft-bridge/) | Paper `26.3` plugin (`XyranBridge.jar`) + DiscordSRV `1.30.5` integration & in-game consent controls (`/xyran`) |
| **Fabric Vision Mod** | [`minecraft-client/`](minecraft-client/) | Optional Fabric `26.3` client mod (`XyranSharing.jar`) for user-consented screenshot vision (`!vision yes`) |
| **Signed Updater** | [`updater/`](updater/) | Offline Ed25519 signed release verification, staged updates, and automatic rollback |
| **Release & Build Tools** | [`release-tools/`](release-tools/) | Reproducible Linux/Windows PyInstaller builders, Java JAR builder, and secret/identifier scanner |
| **Official Website** | [`website/`](website/) | React + TanStack Start website deployed to Firebase Hosting (`https://xyran-ai-minecraft.web.app`) |

## Quick Start

### Option A — Download Ready Linux Binary (from GitHub Releases)
1. Download `Xyran-Setup-linux-x64` from the latest **GitHub Release**.
2. Make it executable and launch:
   ```sh
   chmod +x Xyran-Setup-linux-x64
   ./Xyran-Setup-linux-x64
   ```
3. Follow the 6-step wizard:
   - **No pre-installed Python, Node.js, or Wrangler required**: Python/Tk and the Java/Worker artifacts are bundled inside the binary, and portable Node.js 22 LTS + Wrangler install automatically into `~/.local/share/xyran/runtime` on first Cloudflare sign-in.
   - **Requirements**: Modern x64 Linux (`GLIBC 2.38+`, e.g. Ubuntu 24.04+, Fedora 39+, Arch) and **Java 25+** if running a local Paper `26.3` server.

### Option B — Run from Source
```sh
python3 installer/app.py
```

## Build & Verification

```sh
(cd worker && npm test && ./node_modules/.bin/eslint src/)
bash release-tools/build-worker.sh
python3 release-tools/build-java.py --paper-libraries <PAPER_26_3_LIBS> --launcher-libraries <PRISM_LIBS> --fabric-api <FABRIC_API_26_3_JAR>
bash release-tools/build-linux.sh
python3 -m pytest -v tests/
python3 release-tools/scan-release.py
(cd dist && sha256sum -c SHA256SUMS)
```

For Windows x64 builds, see [RELEASE_GUIDE.md](RELEASE_GUIDE.md), [`release-tools/build-windows.ps1`](release-tools/build-windows.ps1), and [`.github/workflows/build-release.yml`](.github/workflows/build-release.yml).

## Website Development & Firebase Hosting Deploy

```sh
cd website
npm install
npm run dev              # Local development server
npx tsc --noEmit && npm run lint && npm test
npm run build:firebase   # Prerender /, /download, /guide, /privacy + sitemap.xml
npm run deploy:firebase  # Deploy to Firebase project xyran-ai-minecraft
```

## Project Docs
- [Progress & Architecture](PROGRESS.md)
- [Test Report](TEST_REPORT.md)
- [Known Limitations & Verification Scope](KNOWN_LIMITATIONS.md)
- [Compatibility](docs/COMPATIBILITY.md) • [Troubleshooting](docs/TROUBLESHOOTING.md) • [Security](SECURITY.md)
