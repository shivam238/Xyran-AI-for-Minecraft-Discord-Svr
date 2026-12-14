#!/usr/bin/env python3
"""Build Xyran-Setup-Windows.zip (no-unsigned-EXE Windows launcher package)."""
from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
OUT_ZIP = DIST / "Xyran-Setup-Windows.zip"

README_WINDOWS = (
    "Xyran-AI for Minecraft-Discord-Svr (Windows Launcher Package)\r\n"
    "==============================================================\r\n\r\n"
    "How to launch:\r\n"
    "1. Extract this entire ZIP folder (Right-click -> Extract All...).\r\n"
    "2. Double-click Run-Xyran-Setup.bat\r\n\r\n"
    "What happens automatically:\r\n"
    "- Uses your installed Python 3.10+ (or installs official signed Python 3.12\r\n"
    "  from Python Software Foundation via winget / python.org).\r\n"
    "- Creates %LOCALAPPDATA%\\xyran\\venv with PyYAML & cryptography.\r\n"
    "- Portable Node.js 22 LTS + Wrangler install automatically on first\r\n"
    "  Cloudflare sign-in if Node.js is not already installed.\r\n"
)


def _add_file(zf: zipfile.ZipFile, src: Path, arcname: str, force_crlf: bool = False) -> None:
    data = src.read_bytes()
    if force_crlf:
        data = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 15, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    zf.writestr(info, data)


def build_zip() -> Path:
    required = [
        DIST / "worker.mjs",
        DIST / "XyranBridge.jar",
        DIST / "XyranSharing.jar",
        ROOT / "release-tools/Run-Xyran-Setup.bat",
        ROOT / "deployment/controller.py",
        ROOT / "deployment/preset.json",
        ROOT / "deployment/protection.json",
        ROOT / "updater/release.py",
        ROOT / "docs/LICENSES_AND_NOTICES.md",
    ]
    for req in required:
        if not req.is_file():
            raise FileNotFoundError(f"Missing required file for Windows zip: {req}")

    DIST.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _add_file(zf, ROOT / "release-tools/Run-Xyran-Setup.bat", "Run-Xyran-Setup.bat", force_crlf=True)
        info = zipfile.ZipInfo("README-Windows.txt", date_time=(2026, 12, 15, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(info, README_WINDOWS.encode("utf-8"))

        for art in ("worker.mjs", "XyranBridge.jar", "XyranSharing.jar"):
            _add_file(zf, DIST / art, f"dist/{art}")

        for py in sorted((ROOT / "installer").glob("*.py")):
            _add_file(zf, py, f"installer/{py.name}")

        _add_file(zf, ROOT / "deployment/controller.py", "deployment/controller.py")
        _add_file(zf, ROOT / "deployment/preset.json", "deployment/preset.json")
        _add_file(zf, ROOT / "deployment/protection.json", "deployment/protection.json")
        _add_file(zf, ROOT / "updater/release.py", "updater/release.py")
        _add_file(zf, ROOT / "docs/LICENSES_AND_NOTICES.md", "docs/LICENSES_AND_NOTICES.md")

        for pkg_init in ("deployment/__init__.py", "updater/__init__.py"):
            init_file = ROOT / pkg_init
            if init_file.is_file():
                _add_file(zf, init_file, pkg_init)
            else:
                zinfo = zipfile.ZipInfo(pkg_init, date_time=(2026, 12, 15, 0, 0, 0))
                zinfo.compress_type = zipfile.ZIP_DEFLATED
                zf.writestr(zinfo, b"")

    lines = []
    for name in ("XyranBridge.jar", "XyranSharing.jar", "worker.mjs", "Xyran-Setup-linux-x64", "Xyran-Setup-Windows.zip"):
        target = DIST / name
        if target.is_file():
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
    (DIST / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return OUT_ZIP


if __name__ == "__main__":
    out = build_zip()
    print(f"Built {out} ({out.stat().st_size} bytes)")
