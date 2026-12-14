# Test Report • 14 December 2026

## Automated & Local Verification Summary

1. **Worker Chat, Runtime & Lint (`worker/`)**:
   - `npm test` (`tests/chat.test.mjs`): **117 passed, 0 failed**.
   - `tests/runtime.sh` (`workerd` + `discordMock`): **PASS (`pilot`)**.
   - `./node_modules/.bin/eslint src/`: **0 errors, 0 warnings**.

2. **Java 25 Artifacts (`dist/XyranBridge.jar`, `dist/XyranSharing.jar`)**:
   - Compiled against Paper `26.3` and Fabric `26.3` (`0.169.0+26.3`) libraries; `ai.xyran.Test` assertions passed.

3. **Python, UI, Updater & Real `workerd` E2E (`python3 -m pytest -v tests/`)**:
   - **15 passed, 0 failed** (1 deprecation warning from `anyio/pytest_plugin.py`):
     - `tests/test_ab_isolation.py`: Multi-tenant `workerd` A/B isolation & cross-key denial.
     - `tests/test_controller.py`: Protected path/identity enforcement, Fabric `26.3` client setup, Discord inspect auto-suggestions, provider probing, portable Node.js 22 + Wrangler auto-install & SHA-256 tamper rejection, install/repair/rollback/uninstall.
     - `tests/test_updater.py`: Ed25519 signing/verification, `flat` & `server` apply/rollback, tamper rejection.
     - `tests/test_dashboard_and_scanner.py`: Secret/identifier release scanner leak checks.
     - `tests/test_installer_ui.py`: Minimalist 6-step Server, Player Vision & Manage navigation, validators, secret redaction, resize & scroll behavior.
     - `tests/test_virtual_e2e.py`: Live `workerd serve` + Java `ai.xyran.Link` WebSocket + Virtual Discord Gateway/REST + Linux ELF launch (`dist/Xyran-Setup-linux-x64`).

4. **Isolated Real-Network Portable Runtime Check**:
   - With system `node`/`npm`/`wrangler` masked (`shutil.which` returning `None`) and an isolated temp directory, `ensure_wrangler_installed()` + `controller.cli(["--version"])` downloaded and SHA-256 verified official Node.js `v22.24.0`, installed `wrangler 4.173.1`, and executed cleanly (exit code `0`).

5. **Release Scanner & Checksums**:
   - `python3 release-tools/scan-release.py`: **PASS** (`0` secrets, `0` protected identifiers, `0` forbidden files, `SHA256SUMS` verified).
   - `(cd dist && sha256sum -c SHA256SUMS)`: **OK** for `XyranBridge.jar`, `XyranSharing.jar`, `worker.mjs`, and `Xyran-Setup-linux-x64`.

## Pending External Live Verification
- Live two-bot Discord Gateway + DiscordSRV `1.30.5` round trip on non-protected test bots.
- Live Fabric `26.3` client screenshot capture (`XyranSharing.jar`) and external vision API call.
- Windows x64 executable build & run (`release-tools/build-windows.ps1` / `.github/workflows/build-release.yml`).
