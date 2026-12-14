# Open Limitations & Pending Verification Gates

1. **Live Discord & DiscordSRV Round Trip**:
   - Live two-bot Gateway connection, Message Content Intent delivery, DiscordSRV `1.30.5` relay round trip, and offline-Paper Discord chat require non-protected test bot tokens and a test Discord guild/channel.
2. **Live Fabric 26.3 Vision Gameplay**:
   - Live in-game Fabric `26.3` client `Screenshot.takeScreenshot` render capture with `XyranSharing.jar` and external vision provider inference require an active client game session.
3. **Windows x64 Binary Execution**:
   - `release-tools/build-windows.ps1`, `release-tools/xyran-setup.iss`, and `.github/workflows/build-release.yml` provide the Windows build pipeline; `Xyran-Setup.exe` must be built and verified on a Windows runner/host.
4. **Linux Host Requirements (`Xyran-Setup-linux-x64`)**:
   - Portable Node.js 22 LTS and Wrangler auto-install on first Cloudflare sign-in when internet access is available (air-gapped hosts still require pre-cached `runtime/`).
   - Compiled Linux binary links Python 3.14 compiled with `GLIBC_2.38+` (supported on Ubuntu 24.04+, Fedora 39+, Arch, Debian 13; older glibc 2.35 systems should run from source or rebuild on an older distro).
   - Running a local Paper `26.3` server requires **Java 25+** on the server host.
5. **Official Release Signing**:
   - Current release artifacts are verified by `SHA256SUMS`; offline Ed25519 manifest signing (`updater/release.py`) requires the maintainer's offline private key.
