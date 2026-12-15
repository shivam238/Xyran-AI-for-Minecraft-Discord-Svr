#!/usr/bin/env python3
"""Build portable launcher archives: Xyran-Setup-Windows.zip and Xyran-Setup-Linux.tar.gz."""
from __future__ import annotations

import hashlib
import io
import tarfile
import zipfile
from pathlib import Path
from typing import List, Tuple

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
OUT_ZIP = DIST / "Xyran-Setup-Windows.zip"
OUT_TAR = DIST / "Xyran-Setup-Linux.tar.gz"
_FIXED_TIME = 1765756800  # 2026-12-15T00:00:00Z

README_WINDOWS = (
    "Xyran AI — Minecraft Community Edition (Windows Launcher Package)\r\n"
    "=================================================================\r\n\r\n"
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

README_LINUX = (
    "Xyran AI — Minecraft Community Edition (Linux Portable Launcher Package)\n"
    "========================================================================\n\n"
    "How to launch (works on older GLIBC distros and ARM64 too):\n"
    "1. tar -xzf Xyran-Setup-Linux.tar.gz\n"
    "2. cd Xyran-Setup-Linux\n"
    "3. ./run-xyran-setup.sh\n\n"
    "Portable Node.js 22 LTS + Wrangler install automatically on first\n"
    "Cloudflare sign-in if Node.js is not already installed.\n"
)


def _collect_common_entries() -> List[Tuple[str, bytes]]:
    required = [
        DIST / "worker.mjs",
        DIST / "XyranBridge.jar",
        DIST / "XyranSharing.jar",
        ROOT / "deployment/controller.py",
        ROOT / "deployment/preset.json",
        ROOT / "deployment/protection.json",
        ROOT / "updater/release.py",
        ROOT / "docs/LICENSES_AND_NOTICES.md",
    ]
    for req in required:
        if not req.is_file():
            raise FileNotFoundError(f"Missing required file for portable bundle: {req}")

    entries: List[Tuple[str, bytes]] = []
    for art in ("worker.mjs", "XyranBridge.jar", "XyranSharing.jar"):
        entries.append((f"dist/{art}", (DIST / art).read_bytes()))
    for jar in sorted(DIST.glob("Xyran*-*.jar")):
        entries.append((f"dist/{jar.name}", jar.read_bytes()))
    for py in sorted((ROOT / "installer").glob("*.py")):
        entries.append((f"installer/{py.name}", py.read_bytes()))
    for asset in sorted((ROOT / "installer/assets").glob("*")):
        if asset.is_file():
            entries.append((f"installer/assets/{asset.name}", asset.read_bytes()))
    for cfile in sorted((ROOT / "compatibility").rglob("*")):
        if cfile.is_file() and "__pycache__" not in cfile.parts:
            rel_c = str(cfile.relative_to(ROOT)).replace("\\", "/")
            entries.append((rel_c, cfile.read_bytes()))
    for rel in (
        "deployment/controller.py",
        "deployment/preset.json",
        "deployment/protection.json",
        "updater/release.py",
        "docs/LICENSES_AND_NOTICES.md",
    ):
        entries.append((rel, (ROOT / rel).read_bytes()))
    for pkg_init in ("deployment/__init__.py", "updater/__init__.py"):
        init_file = ROOT / pkg_init
        entries.append((pkg_init, init_file.read_bytes() if init_file.is_file() else b""))
    return entries


def build_zip(common: List[Tuple[str, bytes]]) -> Path:
    bat_src = ROOT / "release-tools/Run-Xyran-Setup.bat"
    if not bat_src.is_file():
        raise FileNotFoundError(f"Missing required launcher: {bat_src}")
    bat_bytes = bat_src.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")

    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, data in [
            ("Run-Xyran-Setup.bat", bat_bytes),
            ("README-Windows.txt", README_WINDOWS.encode("utf-8")),
            *common,
        ]:
            info = zipfile.ZipInfo(arcname, date_time=(2026, 12, 15, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, data)
    return OUT_ZIP


def build_tar_gz(common: List[Tuple[str, bytes]]) -> Path:
    sh_src = ROOT / "release-tools/run-xyran-setup.sh"
    if not sh_src.is_file():
        raise FileNotFoundError(f"Missing required launcher: {sh_src}")
    sh_bytes = sh_src.read_bytes().replace(b"\r\n", b"\n")
    prefix = "Xyran-Setup-Linux"

    with tarfile.open(OUT_TAR, "w:gz") as tf:
        all_items: List[Tuple[str, bytes, int]] = [
            (f"{prefix}/run-xyran-setup.sh", sh_bytes, 0o755),
            (f"{prefix}/README-Linux.txt", README_LINUX.encode("utf-8"), 0o644),
            *[(f"{prefix}/{name}", data, 0o644) for name, data in common],
        ]
        for arcname, data, mode in all_items:
            ti = tarfile.TarInfo(arcname)
            ti.size = len(data)
            ti.mode = mode
            ti.mtime = _FIXED_TIME
            ti.uid = 0
            ti.gid = 0
            ti.uname = "root"
            ti.gname = "root"
            tf.addfile(ti, io.BytesIO(data))
    return OUT_TAR


def refresh_sha256sums() -> None:
    lines = []
    for item in sorted(DIST.iterdir()):
        if item.is_file() and item.name != "SHA256SUMS" and not item.name.endswith(".sig"):
            digest = hashlib.sha256(item.read_bytes()).hexdigest()
            lines.append(f"{digest}  {item.name}")
    (DIST / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_all() -> Tuple[Path, Path]:
    DIST.mkdir(parents=True, exist_ok=True)
    common = _collect_common_entries()
    z = build_zip(common)
    t = build_tar_gz(common)
    refresh_sha256sums()
    return z, t


if __name__ == "__main__":
    zip_out, tar_out = build_all()
    print(f"Built {zip_out} ({zip_out.stat().st_size} bytes)")
    print(f"Built {tar_out} ({tar_out.stat().st_size} bytes)")
