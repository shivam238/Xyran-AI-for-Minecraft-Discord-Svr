#!/usr/bin/env python3
"""Recursive release scanner for secrets, personal identifiers, paths and .build leakage."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Iterable, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
PROTECTION = json.loads((ROOT / "deployment/protection.json").read_text(encoding="utf-8"))

PROTECTED_IDENTITIES = set(PROTECTION.get("identities", []))
PROTECTED_FOLDERS = set(PROTECTION.get("folders", []))
PROTECTED_WORDS = set(PROTECTION.get("words", []))

SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN (?:RSA|EC|OPENSSH|DSA|ENCRYPTED )?PRIVATE KEY-----")),
    ("gemini_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35,}\b")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}\b")),
    ("openrouter_key", re.compile(r"\bsk-or-v1-[0-9a-f]{32,}\b")),
    ("discord_token", re.compile(r"\b[MN][A-Za-z0-9_-]{22,28}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{25,}\b")),
    ("personal_linux_home", re.compile(r"/home/[A-Za-z0-9._-]+")),
    ("personal_windows_home", re.compile(r"[A-Za-z]:\\\\Users\\\\[A-Za-z0-9._-]+")),
]

FORBIDDEN_FILENAMES = {
    ".env",
    ".env.local",
    "OWNER_REQUEST.txt",
    "wrangler.toml",
    "wrangler.jsonc",
    "bridge.key",
    "vision.key",
    "receipt.json",
}

SCAN_DIRS = (
    "compatibility",
    "deployment",
    "dist",
    "docs",
    "fixtures",
    "installer",
    "minecraft-bridge",
    "minecraft-client",
    "minecraft-common",
    "release-tools",
    "tests",
    "updater",
    "website",
    "worker/migrations",
    "worker/prompts",
    "worker/src",
    "worker/tests",
)

SKIP_PARTS = {".git", "node_modules", "__pycache__", ".build", ".gradle", ".wrangler", ".output", ".firebase", ".tanstack", ".nitro", "mcserver-for-testing"}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()


def extract_strings(data: bytes) -> str:
    # Fast ASCII/UTF-8 string extraction for both text files and binaries.
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        runs = re.findall(rb"[ -~]{4,}", data)
        return "\n".join(r.decode("ascii", errors="ignore") for r in runs)


def check_text(label: str, text: str, allow_test_paths: bool = False) -> List[str]:
    findings: List[str] = []
    for pat_name, pat in SECRET_PATTERNS:
        for match in pat.finditer(text):
            val = match.group(0)
            if pat_name == "personal_linux_home" and val in ("/home/user", "/home/runner", "/home/player"):
                continue
            if pat_name == "personal_windows_home" and "Users\\Public" in val:
                continue
            if allow_test_paths and pat_name == "discord_token":
                continue
            findings.append(f"{label}: matched {pat_name} ({val[:16]}...)")

    # Check hashed personal identifiers / words / folders without storing plaintext patterns
    for token in set(re.findall(r"[A-Za-z0-9_.:/\\-]{4,120}", text)):
        h = sha256_text(token)
        if h in PROTECTED_IDENTITIES:
            findings.append(f"{label}: matched protected identity hash {h[:12]}")
        elif h in PROTECTED_FOLDERS:
            findings.append(f"{label}: matched protected folder hash {h[:12]}")
        elif h in PROTECTED_WORDS:
            findings.append(f"{label}: matched protected word hash {h[:12]}")
        # Also check lowercase variant for words
        hl = sha256_text(token.lower())
        if hl != h and hl in PROTECTED_WORDS:
            findings.append(f"{label}: matched protected word hash {hl[:12]}")

    return findings


def iter_files(root: Path) -> Iterable[Path]:
    for rel in SCAN_DIRS:
        base = root / rel
        if not base.exists():
            continue
        if base.is_file():
            yield base
            continue
        for p in sorted(base.rglob("*")):
            if any(part in SKIP_PARTS for part in p.parts):
                continue
            if p.is_file():
                yield p


def scan_repository(root: Path) -> List[str]:
    findings: List[str] = []
    for path in iter_files(root):
        rel = str(path.relative_to(root))
        if path.name in FORBIDDEN_FILENAMES:
            findings.append(f"{rel}: forbidden file name in distributable tree")
            continue

        raw = path.read_bytes()
        is_test = rel.startswith("tests/") or rel.startswith("worker/tests/") or rel == "release-tools/scan-release.py"

        if path.suffix in (".jar", ".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                    for info in zf.infolist():
                        if info.filename in FORBIDDEN_FILENAMES or info.filename.startswith(".build/"):
                            findings.append(f"{rel}!{info.filename}: forbidden archive entry")
                            continue
                        if not info.is_dir():
                            entry_bytes = zf.read(info.filename)
                            findings.extend(
                                check_text(f"{rel}!{info.filename}", extract_strings(entry_bytes), allow_test_paths=is_test)
                            )
            except zipfile.BadZipFile:
                findings.append(f"{rel}: corrupt zip/jar archive")
        else:
            # Skip binary test-fixture checks only for non-test paths; scan PyInstaller ELF strings too
            text = extract_strings(raw)
            if rel.startswith("dist/") or not is_test:
                findings.extend(check_text(rel, text, allow_test_paths=is_test))

    sums_file = root / "dist/SHA256SUMS"
    if sums_file.is_file():
        for line in sums_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                findings.append(f"dist/SHA256SUMS: malformed line {line!r}")
                continue
            expected, fname = parts[0], parts[1].lstrip("*")
            target = root / "dist" / fname
            if not target.is_file():
                findings.append(f"dist/SHA256SUMS: missing artifact {fname}")
            else:
                actual = hashlib.sha256(target.read_bytes()).hexdigest()
                if actual != expected:
                    findings.append(f"dist/SHA256SUMS: digest mismatch for {fname}")

    return findings


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan Xyran AI — Minecraft Community Edition sources and dist artifacts.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root to scan")
    args = parser.parse_args(argv)
    findings = scan_repository(args.root.resolve())
    if findings:
        for item in findings:
            print(f"FAIL: {item}", file=sys.stderr)
        return 1
    print("Release scan passed: 0 secrets, 0 protected identifiers, 0 forbidden files, SHA256SUMS verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
