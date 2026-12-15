#!/usr/bin/env python3
"""Offline Ed25519-signed release updater CLI.

Supports signing canonical JSON release manifests, verifying detached Ed25519
signatures and artifact digests, atomically staging and applying updates with
backup creation, and rolling back to prior backups while preserving non-artifact
installation data.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import errno
import hashlib
import hmac
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

if os.name == "nt":
    import msvcrt  # type: ignore
else:
    import fcntl

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)

ALLOWED_ARTIFACTS: frozenset[str] = frozenset(
    {
        "worker.mjs",
        "XyranBridge.jar",
        "XyranSharing.jar",
        "XyranBridge-26.3.jar",
        "XyranBridge-26.2.jar",
        "XyranBridge-26.1.2.jar",
        "XyranBridge-1.21.11.jar",
        "XyranBridge-1.21.8.jar",
        "XyranBridge-1.21.4.jar",
        "XyranBridge-1.21.1.jar",
        "XyranBridge-1.20.1.jar",
        "XyranSharing-26.3.jar",
        "XyranSharing-26.2.jar",
        "XyranSharing-26.1.2.jar",
        "XyranSharing-1.21.11.jar",
        "XyranSharing-1.21.8.jar",
        "XyranSharing-1.21.4.jar",
        "XyranSharing-1.21.1.jar",
        "XyranSharing-1.20.1.jar",
    }
)
MC_VERSION_RE = re.compile(r"^\d+\.\d+(?:\.\d+)?$")

REQUIRED_MANIFEST_KEYS: frozenset[str] = frozenset(
    {"version", "channel", "protocol", "notes", "digests"}
)
OPTIONAL_MANIFEST_KEYS: frozenset[str] = frozenset(
    {
        "installation_id",
        "compatible_minecraft",
        "min_installer_version",
        "migration_version",
        "download_base_url",
    }
)
ALLOWED_MANIFEST_KEYS: frozenset[str] = REQUIRED_MANIFEST_KEYS | OPTIONAL_MANIFEST_KEYS
SUPPORTED_LAYOUTS: frozenset[str] = frozenset({"flat", "server", "client"})

STATE_DIR_NAME = ".xyran-updater"
STATE_FILE_NAME = "state.json"
BACKUPS_DIR_NAME = "backups"
STAGING_DIR_NAME = "staging"
LOCK_FILE_NAME = ".lock"

SEMVER_RE = re.compile(
    r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")

CHUNK_SIZE = 1024 * 1024
MAX_JSON_BYTES = 8 * 1024 * 1024
MAX_KEY_BYTES = 1024 * 1024
MAX_SIG_BYTES = 4096


class UpdaterError(Exception):
    """Raised when validation, cryptographic verification, or I/O fails."""


@dataclass(frozen=True, order=False)
class SemVer:
    """Semantic Versioning 2.0.0 representation with precedence comparison."""

    major: int
    minor: int
    patch: int
    prerelease: tuple[tuple[int, int | str], ...]
    build: str | None
    raw: str

    @classmethod
    def parse(cls, value: str) -> "SemVer":
        if not isinstance(value, str):
            raise UpdaterError(f"Version must be a string, got {type(value).__name__}")
        match = SEMVER_RE.fullmatch(value)
        if not match:
            raise UpdaterError(f"Invalid SemVer version: {value!r}")

        major = int(match.group(1))
        minor = int(match.group(2))
        patch = int(match.group(3))
        pre_raw = match.group(4)
        build = match.group(5)

        pre_parts: list[tuple[int, int | str]] = []
        if pre_raw is not None:
            for ident in pre_raw.split("."):
                if ident.isdigit():
                    if len(ident) > 1 and ident.startswith("0"):
                        raise UpdaterError(
                            f"Invalid SemVer prerelease numeric identifier with leading zero: {value!r}"
                        )
                    # Kind 0 sorts before alphanumeric (kind 1) per SemVer 2.0.0.
                    pre_parts.append((0, int(ident)))
                else:
                    pre_parts.append((1, ident))

        return cls(
            major=major,
            minor=minor,
            patch=patch,
            prerelease=tuple(pre_parts),
            build=build,
            raw=value,
        )

    def _cmp_key(self) -> tuple[int, int, int, int, tuple[tuple[int, int | str], ...]]:
        is_stable = 1 if not self.prerelease else 0
        return (self.major, self.minor, self.patch, is_stable, self.prerelease)

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._cmp_key() < other._cmp_key()

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._cmp_key() == other._cmp_key()

    def __le__(self, other: object) -> bool:
        if not isinstance(other, SemVer):
            return NotImplemented
        return self._cmp_key() <= other._cmp_key()


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise UpdaterError(f"Duplicate JSON key rejected: {key!r}")
        obj[key] = value
    return obj


def loads_strict_json(raw_bytes: bytes, source_label: str) -> Any:
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UpdaterError(f"Invalid UTF-8 in {source_label}: {exc}") from exc
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicate_json_keys)
    except json.JSONDecodeError as exc:
        raise UpdaterError(f"Invalid JSON in {source_label}: {exc}") from exc


def canonical_json_bytes(manifest: dict[str, Any]) -> bytes:
    """Serialize manifest into canonical UTF-8 JSON bytes for signing/verifying."""
    return json.dumps(
        manifest,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def _assert_no_null_or_dotdot(raw_path: str | Path) -> None:
    text = os.fspath(raw_path)
    if "\x00" in text:
        raise UpdaterError("Path contains null byte")
    if ".." in Path(text).parts:
        raise UpdaterError(f"Refusing path traversal ('..') in path: {text}")


def _is_symlink_lstat(path: Path) -> bool:
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise UpdaterError(f"Cannot inspect path {path}: {exc}") from exc
    return stat.S_ISLNK(st.st_mode)


def assert_not_symlink(path: Path) -> None:
    _assert_no_null_or_dotdot(path)
    if _is_symlink_lstat(path):
        raise UpdaterError(f"Refusing symlink: {path}")


def assert_safe_directory(path: Path, must_exist: bool = True) -> Path:
    _assert_no_null_or_dotdot(path)
    assert_not_symlink(path)
    if path.exists():
        if not path.is_dir():
            raise UpdaterError(f"Expected directory, found non-directory: {path}")
    elif must_exist:
        raise UpdaterError(f"Directory does not exist: {path}")
    return path


def assert_path_within_base(base_dir: Path, target_path: Path, allow_missing: bool = False) -> Path:
    """Verify target_path resides inside base_dir without symlinks or traversal."""
    _assert_no_null_or_dotdot(base_dir)
    _assert_no_null_or_dotdot(target_path)
    assert_not_symlink(base_dir)

    base_resolved = base_dir.resolve(strict=True)
    if not base_resolved.is_dir():
        raise UpdaterError(f"Base path is not a directory: {base_dir}")

    candidate = target_path if target_path.is_absolute() else (base_dir / target_path)
    assert_not_symlink(candidate)

    try:
        rel = candidate.relative_to(base_dir)
    except ValueError:
        rel = None

    if rel is not None:
        cur = base_dir
        for part in rel.parts:
            if part in ("", ".", ".."):
                raise UpdaterError(f"Invalid path component {part!r} in {target_path}")
            cur = cur / part
            assert_not_symlink(cur)
    else:
        resolved = candidate.resolve(strict=not allow_missing)
        if not resolved.is_relative_to(base_resolved):
            raise UpdaterError(
                f"Refusing path outside allowed directory ({base_dir}): {target_path}"
            )
        rel_resolved = resolved.relative_to(base_resolved)
        cur = base_resolved
        for part in rel_resolved.parts:
            cur = cur / part
            assert_not_symlink(cur)

    resolved_final = candidate.resolve(strict=not allow_missing)
    if not resolved_final.is_relative_to(base_resolved):
        raise UpdaterError(
            f"Refusing path traversal outside {base_dir}: {target_path}"
        )
    return candidate


def validate_artifact_name(name: str) -> str:
    if not isinstance(name, str) or not name:
        raise UpdaterError("Artifact name must be a non-empty string")
    if "\x00" in name or "/" in name or "\\" in name or name in (".", ".."):
        raise UpdaterError(f"Invalid artifact name (traversal/separator rejected): {name!r}")
    if name not in ALLOWED_ARTIFACTS:
        raise UpdaterError(
            f"Artifact name {name!r} is not allowlisted; allowed: {sorted(ALLOWED_ARTIFACTS)}"
        )
    return name


def validate_safe_identifier(value: str, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise UpdaterError(f"{label} must be a non-empty string")
    if value in (".", "..") or not SAFE_ID_RE.fullmatch(value):
        raise UpdaterError(
            f"Invalid {label} {value!r}: must match {SAFE_ID_RE.pattern} and not be '.' or '..'"
        )
    return value


def normalize_protocol(value: Any) -> int | str:
    if isinstance(value, bool):
        raise UpdaterError("Protocol cannot be a boolean")
    if isinstance(value, int):
        if value <= 0:
            raise UpdaterError(f"Protocol integer must be positive, got {value}")
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise UpdaterError("Protocol string cannot be empty")
        if stripped.isdigit():
            parsed = int(stripped)
            if parsed <= 0:
                raise UpdaterError(f"Protocol integer must be positive, got {parsed}")
            return parsed
        return stripped
    raise UpdaterError(f"Invalid protocol type: {type(value).__name__}")


def validate_channel(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise UpdaterError(f"Invalid channel {value!r}: must be a non-empty trimmed string")
    return value


def open_regular_nofollow(path: Path) -> tuple[int, os.stat_result]:
    assert_not_symlink(path)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    flags = os.O_RDONLY | nofollow
    try:
        fd = os.open(path, flags)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise UpdaterError(f"Refusing symlink file: {path}") from exc
        raise UpdaterError(f"Cannot open file {path}: {exc}") from exc

    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise UpdaterError(f"Refusing non-regular file: {path}")
        return fd, st
    except Exception:
        os.close(fd)
        raise


def read_regular_bytes(path: Path, max_bytes: int) -> bytes:
    fd, st = open_regular_nofollow(path)
    try:
        if st.st_size > max_bytes:
            raise UpdaterError(
                f"File {path} exceeds maximum allowed size ({st.st_size} > {max_bytes})"
            )
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, CHUNK_SIZE)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise UpdaterError(f"File {path} exceeded size limit during read")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def hash_regular_file(path: Path) -> str:
    fd, _ = open_regular_nofollow(path)
    try:
        digest = hashlib.sha256()
        while True:
            chunk = os.read(fd, CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
        return digest.hexdigest()
    finally:
        os.close(fd)


def fsync_dir(directory: Path) -> None:
    assert_not_symlink(directory)
    if os.name == "nt":
        return
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(directory, os.O_RDONLY | nofollow)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise UpdaterError(f"Refusing symlink directory: {directory}") from exc
        raise UpdaterError(f"Cannot open directory for fsync {directory}: {exc}") from exc
    try:
        os.fsync(fd)
    except OSError as exc:
        if exc.errno not in (errno.EINVAL, errno.EROFS):
            raise UpdaterError(f"Failed to fsync directory {directory}: {exc}") from exc
    finally:
        os.close(fd)


def atomic_write_bytes(dest: Path, data: bytes, mode: int = 0o644) -> None:
    assert_not_symlink(dest.parent)
    assert_not_symlink(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=dest.parent,
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(data)
            handle.flush()
            if os.name == "posix":
                os.fchmod(handle.fileno(), mode)
            os.fsync(handle.fileno())
        os.replace(tmp_path, dest)
        tmp_path = None
        fsync_dir(dest.parent)
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def atomic_write_json(dest: Path, payload: Any) -> None:
    encoded = (json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode(
        "utf-8"
    )
    atomic_write_bytes(dest, encoded, mode=0o600)


def atomic_copy_and_hash(
    src: Path,
    dst_dir: Path,
    filename: str,
    expected_digest: str | None = None,
) -> tuple[Path, str]:
    """Copy a regular non-symlink file into dst_dir atomically while hashing SHA-256."""
    assert_not_symlink(dst_dir)
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst_path = dst_dir / filename
    assert_not_symlink(dst_path)

    src_fd, src_stat = open_regular_nofollow(src)
    tmp_path: Path | None = None
    try:
        hasher = hashlib.sha256()
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=dst_dir,
            prefix=f".{filename}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            while True:
                chunk = os.read(src_fd, CHUNK_SIZE)
                if not chunk:
                    break
                hasher.update(chunk)
                handle.write(chunk)
            handle.flush()
            preserved_mode = stat.S_IMODE(src_stat.st_mode) & 0o777
            if os.name == "posix":
                os.fchmod(handle.fileno(), preserved_mode or 0o644)
            os.fsync(handle.fileno())

        actual_digest = hasher.hexdigest()
        if expected_digest is not None and not hmac.compare_digest(actual_digest, expected_digest):
            raise UpdaterError(
                f"Tampering detected: SHA-256 mismatch for {filename} "
                f"(expected {expected_digest}, got {actual_digest})"
            )

        os.replace(tmp_path, dst_path)
        tmp_path = None
        fsync_dir(dst_dir)
        return dst_path, actual_digest
    finally:
        os.close(src_fd)
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


@contextmanager
def state_lock(state_dir: Path) -> Iterator[None]:
    assert_not_symlink(state_dir)
    state_dir.mkdir(parents=True, exist_ok=True)
    lock_path = state_dir / LOCK_FILE_NAME
    assert_not_symlink(lock_path)
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR | nofollow, 0o600)
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise UpdaterError(f"Lock path is not a regular file: {lock_path}")
        if os.name == "nt":
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(fd, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def load_private_key(path: Path, passphrase_env: str | None) -> Ed25519PrivateKey:
    raw = read_regular_bytes(path, MAX_KEY_BYTES)
    password: bytes | None = None
    if passphrase_env:
        env_val = os.environ.get(passphrase_env)
        if env_val is None:
            raise UpdaterError(
                f"Passphrase environment variable {passphrase_env!r} is not set"
            )
        password = env_val.encode("utf-8")

    try:
        key = serialization.load_pem_private_key(raw, password=password)
    except TypeError as exc:
        raise UpdaterError(
            "Private key is encrypted; supply --passphrase-env to decrypt it"
        ) from exc
    except (ValueError, UnsupportedAlgorithm) as exc:
        raise UpdaterError(f"Failed to load Ed25519 private key from {path}: {exc}") from exc

    if not isinstance(key, Ed25519PrivateKey):
        raise UpdaterError(
            f"Unsupported private key algorithm ({type(key).__name__}); Ed25519 required"
        )
    return key


def load_public_key(path: Path) -> Ed25519PublicKey:
    raw = read_regular_bytes(path, MAX_KEY_BYTES)
    key: Any = None
    if b"-----BEGIN " in raw:
        try:
            key = serialization.load_pem_public_key(raw)
        except (ValueError, UnsupportedAlgorithm) as exc:
            raise UpdaterError(f"Failed to load PEM public key from {path}: {exc}") from exc
    elif raw.lstrip().startswith(b"ssh-ed25519 "):
        try:
            key = serialization.load_ssh_public_key(raw)
        except (ValueError, UnsupportedAlgorithm) as exc:
            raise UpdaterError(f"Failed to load SSH Ed25519 public key from {path}: {exc}") from exc
    elif len(raw) == 32:
        try:
            key = Ed25519PublicKey.from_public_bytes(raw)
        except ValueError as exc:
            raise UpdaterError(f"Failed to load raw Ed25519 public key from {path}: {exc}") from exc
    else:
        raise UpdaterError(
            f"Unrecognized public key format in {path}; expected Ed25519 PEM, OpenSSH, or 32-byte raw key"
        )

    if not isinstance(key, Ed25519PublicKey):
        raise UpdaterError(
            f"Unsupported public key algorithm ({type(key).__name__}); Ed25519 required"
        )
    return key


def decode_detached_signature(sig_bytes: bytes) -> bytes:
    if len(sig_bytes) == 64:
        return sig_bytes
    stripped = b"".join(sig_bytes.split())
    try:
        decoded = base64.b64decode(stripped, validate=True)
    except binascii.Error as exc:
        raise UpdaterError(f"Invalid detached signature encoding: {exc}") from exc
    if len(decoded) != 64:
        raise UpdaterError(
            f"Invalid Ed25519 signature length: expected 64 bytes, got {len(decoded)}"
        )
    return decoded


def validate_manifest_schema(manifest: Any) -> dict[str, Any]:
    if not isinstance(manifest, dict):
        raise UpdaterError("Manifest must be a JSON object")

    keys = set(manifest.keys())
    missing = REQUIRED_MANIFEST_KEYS - keys
    if missing:
        raise UpdaterError(f"Manifest missing required fields: {sorted(missing)}")
    unknown = keys - ALLOWED_MANIFEST_KEYS
    if unknown:
        raise UpdaterError(f"Manifest contains unknown fields: {sorted(unknown)}")

    version_str = manifest["version"]
    SemVer.parse(version_str)

    channel = validate_channel(manifest["channel"])
    protocol = normalize_protocol(manifest["protocol"])
    if manifest["protocol"] != protocol:
        raise UpdaterError(f"Invalid protocol value in manifest: {manifest['protocol']!r}")

    notes = manifest["notes"]
    if not isinstance(notes, str):
        raise UpdaterError("Manifest 'notes' must be a string")

    if "installation_id" in manifest:
        validate_safe_identifier(manifest["installation_id"], "manifest installation_id")

    if "min_installer_version" in manifest:
        SemVer.parse(manifest["min_installer_version"])

    if "compatible_minecraft" in manifest:
        compat_mc = manifest["compatible_minecraft"]
        if isinstance(compat_mc, list):
            if not compat_mc or not all(isinstance(v, str) and MC_VERSION_RE.fullmatch(v) for v in compat_mc):
                raise UpdaterError(
                    "Manifest 'compatible_minecraft' list must contain exact Minecraft version strings"
                )
        elif isinstance(compat_mc, dict):
            if not compat_mc:
                raise UpdaterError("Manifest 'compatible_minecraft' object cannot be empty")
            for k, v in compat_mc.items():
                validate_artifact_name(k)
                if not isinstance(v, list) or not v or not all(isinstance(mv, str) and MC_VERSION_RE.fullmatch(mv) for mv in v):
                    raise UpdaterError(
                        f"Manifest 'compatible_minecraft' for {k!r} must be a non-empty list of exact MC versions"
                    )
        else:
            raise UpdaterError(
                "Manifest 'compatible_minecraft' must be a list of MC versions or artifact->versions mapping"
            )

    digests = manifest["digests"]
    if not isinstance(digests, dict) or not digests:
        raise UpdaterError("Manifest 'digests' must be a non-empty object")

    validated_digests: dict[str, str] = {}
    for artifact_name, digest_hex in digests.items():
        validate_artifact_name(artifact_name)
        if not isinstance(digest_hex, str) or not SHA256_HEX_RE.fullmatch(digest_hex):
            raise UpdaterError(
                f"Invalid SHA-256 digest for {artifact_name!r}: {digest_hex!r}"
            )
        validated_digests[artifact_name] = digest_hex

    return {
        **manifest,
        "channel": channel,
        "protocol": protocol,
        "digests": validated_digests,
    }


def check_release_dir_safety(release_dir: Path) -> Path:
    assert_safe_directory(release_dir, must_exist=True)
    for name in ALLOWED_ARTIFACTS:
        candidate = release_dir / name
        assert_not_symlink(candidate)
    return release_dir


def _manifest_supports_minecraft(manifest: dict[str, Any], mc_version: str, layout: str | None = None) -> bool:
    compat = manifest.get("compatible_minecraft")
    if compat is None:
        return False
    if isinstance(compat, list):
        return mc_version in compat
    if isinstance(compat, dict):
        if layout == "server":
            for art in manifest.get("digests", {}):
                if art.startswith("XyranBridge") and mc_version in compat.get(art, []):
                    return True
            return False
        if layout == "client":
            for art in manifest.get("digests", {}):
                if art.startswith("XyranSharing") and mc_version in compat.get(art, []):
                    return True
            return False
        return any(mc_version in v for v in compat.values())
    return False


def verify_release_bundle(
    release_dir: Path,
    manifest_path: Path,
    signature_path: Path,
    public_key_path: Path,
    expected_channel: str | None = None,
    expected_protocol: int | str | None = None,
    expected_installation_id: str | None = None,
    current_version: str | None = None,
    require_installation_id: bool = False,
    expected_minecraft: str | None = None,
    installer_version: str | None = None,
    layout: str | None = None,
) -> dict[str, Any]:
    check_release_dir_safety(release_dir)
    assert_not_symlink(manifest_path)
    assert_not_symlink(signature_path)
    assert_not_symlink(public_key_path)

    public_key = load_public_key(public_key_path)
    manifest_bytes = read_regular_bytes(manifest_path, MAX_JSON_BYTES)
    sig_raw = read_regular_bytes(signature_path, MAX_SIG_BYTES)
    signature = decode_detached_signature(sig_raw)

    raw_manifest = loads_strict_json(manifest_bytes, str(manifest_path))
    manifest = validate_manifest_schema(raw_manifest)

    canonical = canonical_json_bytes(manifest)
    try:
        public_key.verify(signature, canonical)
    except InvalidSignature as exc:
        raise UpdaterError(
            "Ed25519 signature verification failed (manifest tampered or wrong key)"
        ) from exc

    if expected_channel is not None:
        exp_chan = validate_channel(expected_channel)
        if manifest["channel"] != exp_chan:
            raise UpdaterError(
                f"Channel mismatch: expected {exp_chan!r}, manifest has {manifest['channel']!r}"
            )

    if expected_protocol is not None:
        exp_proto = normalize_protocol(expected_protocol)
        if manifest["protocol"] != exp_proto:
            raise UpdaterError(
                f"Protocol mismatch: expected {exp_proto!r}, manifest has {manifest['protocol']!r}"
            )

    manifest_inst_id = manifest.get("installation_id")
    if require_installation_id and not manifest_inst_id:
        raise UpdaterError("Manifest is missing required installation_id")

    if expected_installation_id is not None:
        exp_inst = validate_safe_identifier(expected_installation_id, "installation_id")
        if manifest_inst_id is not None and not hmac.compare_digest(manifest_inst_id, exp_inst):
            raise UpdaterError(
                f"Installation ID mismatch: expected {exp_inst!r}, manifest has {manifest_inst_id!r}"
            )

    if current_version is not None:
        cur_ver = SemVer.parse(current_version)
        new_ver = SemVer.parse(manifest["version"])
        if new_ver < cur_ver:
            raise UpdaterError(
                f"Downgrade refused: manifest version {new_ver.raw} < current version {cur_ver.raw}"
            )

    if installer_version is not None and "min_installer_version" in manifest:
        inst_ver = SemVer.parse(installer_version)
        min_ver = SemVer.parse(manifest["min_installer_version"])
        if inst_ver < min_ver:
            raise UpdaterError(
                f"Installer too old: running {inst_ver.raw} < required min_installer_version {min_ver.raw}"
            )

    if expected_minecraft is not None:
        if not MC_VERSION_RE.fullmatch(expected_minecraft):
            raise UpdaterError(f"Invalid expected Minecraft version: {expected_minecraft!r}")
        if not _manifest_supports_minecraft(manifest, expected_minecraft, layout=layout):
            raise UpdaterError(
                f"Manifest {manifest['version']} is not compatible with exact Minecraft version {expected_minecraft!r}"
            )

    for artifact_name, expected_digest in manifest["digests"].items():
        artifact_path = assert_path_within_base(
            release_dir, release_dir / artifact_name, allow_missing=False
        )
        actual_digest = hash_regular_file(artifact_path)
        if not hmac.compare_digest(actual_digest, expected_digest):
            raise UpdaterError(
                f"Tampering detected for {artifact_name}: SHA-256 mismatch "
                f"(expected {expected_digest}, got {actual_digest})"
            )

    return manifest


def validate_state_paths(target_dir: Path) -> tuple[Path, Path, Path, Path]:
    assert_safe_directory(target_dir, must_exist=True)
    state_dir = assert_path_within_base(target_dir, target_dir / STATE_DIR_NAME, allow_missing=True)
    state_file = assert_path_within_base(state_dir, state_dir / STATE_FILE_NAME, allow_missing=True) if state_dir.exists() else state_dir / STATE_FILE_NAME
    backups_dir = assert_path_within_base(state_dir, state_dir / BACKUPS_DIR_NAME, allow_missing=True) if state_dir.exists() else state_dir / BACKUPS_DIR_NAME
    staging_dir = assert_path_within_base(state_dir, state_dir / STAGING_DIR_NAME, allow_missing=True) if state_dir.exists() else state_dir / STAGING_DIR_NAME
    return state_dir, state_file, backups_dir, staging_dir


def load_state_if_exists(state_file: Path) -> dict[str, Any] | None:
    assert_not_symlink(state_file)
    if not state_file.exists():
        return None
    raw = read_regular_bytes(state_file, MAX_JSON_BYTES)
    state = loads_strict_json(raw, str(state_file))
    if not isinstance(state, dict):
        raise UpdaterError(f"Corrupt state file {state_file}: expected JSON object")
    return state


def check_target_compatibility(
    manifest: dict[str, Any],
    state: dict[str, Any] | None,
    cli_channel: str | None,
    cli_protocol: int | str | None,
    cli_installation_id: str | None,
) -> dict[str, Any]:
    """Validate manifest against existing installation state and CLI constraints."""
    manifest_inst_id = manifest.get("installation_id")
    state_inst_id = state.get("installation_id") if state else None
    cli_inst_id = (
        validate_safe_identifier(cli_installation_id, "installation_id")
        if cli_installation_id is not None
        else None
    )

    if state_inst_id is not None:
        validate_safe_identifier(state_inst_id, "state installation_id")
        if cli_inst_id is not None and not hmac.compare_digest(state_inst_id, cli_inst_id):
            raise UpdaterError(
                f"Installation ID mismatch: target state has {state_inst_id!r}, got {cli_inst_id!r}"
            )
        if manifest_inst_id is not None and not hmac.compare_digest(state_inst_id, manifest_inst_id):
            raise UpdaterError(
                f"Installation ID mismatch: target state has {state_inst_id!r}, manifest has {manifest_inst_id!r}"
            )
        resolved_inst_id: str | None = state_inst_id
    else:
        if manifest_inst_id is not None:
            if cli_inst_id is None:
                raise UpdaterError(
                    "Manifest is bound to an installation_id, but target has no state; "
                    "pass matching --installation-id to confirm"
                )
            if not hmac.compare_digest(manifest_inst_id, cli_inst_id):
                raise UpdaterError(
                    f"Installation ID mismatch: manifest has {manifest_inst_id!r}, got {cli_inst_id!r}"
                )
            resolved_inst_id = manifest_inst_id
        else:
            resolved_inst_id = cli_inst_id

    if state is not None and state.get("channel") is not None:
        state_channel = validate_channel(state["channel"])
        if manifest["channel"] != state_channel:
            raise UpdaterError(
                f"Channel mismatch: target is on {state_channel!r}, manifest is {manifest['channel']!r}"
            )
        if cli_channel is not None and validate_channel(cli_channel) != state_channel:
            raise UpdaterError(
                f"Channel mismatch: target is on {state_channel!r}, CLI specified {cli_channel!r}"
            )

    if state is not None and state.get("protocol") is not None:
        state_proto = normalize_protocol(state["protocol"])
        if manifest["protocol"] != state_proto:
            raise UpdaterError(
                f"Protocol mismatch: target requires {state_proto!r}, manifest is {manifest['protocol']!r}"
            )
        if cli_protocol is not None and normalize_protocol(cli_protocol) != state_proto:
            raise UpdaterError(
                f"Protocol mismatch: target requires {state_proto!r}, CLI specified {cli_protocol!r}"
            )

    if state is not None and state.get("current_version") is not None:
        cur_ver = SemVer.parse(state["current_version"])
        new_ver = SemVer.parse(manifest["version"])
        if new_ver < cur_ver:
            raise UpdaterError(
                f"Downgrade refused: manifest version {new_ver.raw} < installed version {cur_ver.raw}"
            )

    if state is not None and state.get("mc_version") is not None and "compatible_minecraft" in manifest:
        state_mc = str(state["mc_version"])
        if not _manifest_supports_minecraft(manifest, state_mc, layout=state.get("layout")):
            raise UpdaterError(
                f"Manifest {manifest['version']} is incompatible with installed Minecraft {state_mc!r}"
            )

    return {
        "installation_id": resolved_inst_id,
        "channel": manifest["channel"],
        "protocol": manifest["protocol"],
    }


def _select_artifacts_for_apply(
    digests: dict[str, str],
    layout: str,
    mc_version: str | None,
) -> list[str]:
    if layout == "flat":
        return list(digests.keys())
    if layout == "server":
        selected: list[str] = []
        if "worker.mjs" in digests:
            selected.append("worker.mjs")
        if mc_version:
            ver_jar = f"XyranBridge-{mc_version}.jar"
            if ver_jar in digests:
                selected.append(ver_jar)
            elif "XyranBridge.jar" in digests:
                selected.append("XyranBridge.jar")
            else:
                raise UpdaterError(f"No XyranBridge artifact for Minecraft {mc_version!r} in release")
        else:
            if "XyranBridge.jar" in digests:
                selected.append("XyranBridge.jar")
            else:
                bridge_jars = [k for k in digests if k.startswith("XyranBridge-") and k.endswith(".jar")]
                if len(bridge_jars) == 1:
                    selected.append(bridge_jars[0])
                elif len(bridge_jars) > 1:
                    raise UpdaterError("Multi-version release requires --minecraft-version for server layout")
        return selected
    # client
    if mc_version:
        ver_jar = f"XyranSharing-{mc_version}.jar"
        if ver_jar in digests:
            return [ver_jar]
        if "XyranSharing.jar" in digests:
            return ["XyranSharing.jar"]
        raise UpdaterError(f"No XyranSharing artifact for Minecraft {mc_version!r} in release")
    if "XyranSharing.jar" in digests:
        return ["XyranSharing.jar"]
    sharing_jars = [k for k in digests if k.startswith("XyranSharing-") and k.endswith(".jar")]
    if len(sharing_jars) == 1:
        return [sharing_jars[0]]
    raise UpdaterError("Multi-version release requires --minecraft-version for client layout")


def resolve_target_artifact_path(target_dir: Path, artifact_name: str, layout: str = "flat") -> Path:
    """Map an allowlisted artifact name to its destination path under target_dir."""
    validate_artifact_name(artifact_name)
    if layout not in SUPPORTED_LAYOUTS:
        raise UpdaterError(f"Unsupported target layout: {layout!r}")
    if layout == "flat":
        rel = Path(artifact_name)
    elif layout == "server":
        if artifact_name == "XyranBridge.jar" or (artifact_name.startswith("XyranBridge-") and artifact_name.endswith(".jar")):
            rel = Path("plugins") / "XyranBridge.jar"
        else:
            rel = Path(".xyran") / artifact_name
    else:  # client
        if not (artifact_name == "XyranSharing.jar" or (artifact_name.startswith("XyranSharing-") and artifact_name.endswith(".jar"))):
            raise UpdaterError(f"Artifact {artifact_name!r} is not applicable to client layout")
        rel = Path("XyranSharing.jar") if target_dir.name == "mods" else Path("mods") / "XyranSharing.jar"
    dest = assert_path_within_base(target_dir, target_dir / rel, allow_missing=True)
    assert_not_symlink(dest.parent)
    assert_not_symlink(dest)
    return dest


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *unused: Any) -> None:
        return None


def _fetch_https_bytes(url: str, max_bytes: int) -> bytes:
    if not url.startswith("https://"):
        raise UpdaterError("Static release feed URL must use https://")
    try:
        with build_opener(_NoRedirect()).open(
            Request(url, headers={"User-Agent": "Xyran-Community-Updater/0.1"}),
            timeout=15,
        ) as resp:
            if resp.status != 200:
                raise UpdaterError(f"Feed request failed with HTTP {resp.status}")
            raw = resp.read(max_bytes + 1)
        if len(raw) > max_bytes:
            raise UpdaterError(f"Feed response exceeds {max_bytes} bytes")
        return raw
    except HTTPError as exc:
        raise UpdaterError(f"Feed HTTP error {exc.code}") from exc
    except URLError as exc:
        raise UpdaterError(f"Feed connection failed: {exc.reason}") from exc


def discover_feed(
    feed_source: str | Path,
    public_key_path: Path,
    expected_channel: str | None = None,
    expected_protocol: int | str | None = None,
    current_version: str | None = None,
    expected_minecraft: str | None = None,
    installer_version: str | None = None,
) -> dict[str, Any]:
    """Read and Ed25519-verify a static release manifest from a local dir or HTTPS feed."""
    assert_not_symlink(public_key_path)
    public_key = load_public_key(public_key_path)

    src_str = str(feed_source).strip()
    if src_str.startswith("https://"):
        base = src_str.rstrip("/")
        manifest_url = base if base.endswith(".json") else base + "/manifest.json"
        sig_url = manifest_url + ".sig"
        manifest_bytes = _fetch_https_bytes(manifest_url, MAX_JSON_BYTES)
        sig_raw = _fetch_https_bytes(sig_url, MAX_SIG_BYTES)
    else:
        src_path = Path(src_str)
        assert_not_symlink(src_path)
        manifest_path = src_path if src_path.is_file() else (src_path / "manifest.json")
        sig_path = Path(f"{manifest_path}.sig")
        assert_not_symlink(manifest_path)
        assert_not_symlink(sig_path)
        manifest_bytes = read_regular_bytes(manifest_path, MAX_JSON_BYTES)
        sig_raw = read_regular_bytes(sig_path, MAX_SIG_BYTES)

    signature = decode_detached_signature(sig_raw)
    raw_manifest = loads_strict_json(manifest_bytes, src_str)
    manifest = validate_manifest_schema(raw_manifest)
    try:
        public_key.verify(signature, canonical_json_bytes(manifest))
    except InvalidSignature as exc:
        raise UpdaterError("Release feed Ed25519 signature verification failed") from exc

    if expected_channel is not None and manifest["channel"] != validate_channel(expected_channel):
        raise UpdaterError(
            f"Channel mismatch: expected {expected_channel!r}, feed has {manifest['channel']!r}"
        )
    if expected_protocol is not None and manifest["protocol"] != normalize_protocol(expected_protocol):
        raise UpdaterError(
            f"Protocol mismatch: expected {expected_protocol!r}, feed has {manifest['protocol']!r}"
        )
    if installer_version is not None and "min_installer_version" in manifest:
        if SemVer.parse(installer_version) < SemVer.parse(manifest["min_installer_version"]):
            raise UpdaterError(
                f"Installer too old: {installer_version} < required {manifest['min_installer_version']}"
            )
    if expected_minecraft is not None:
        if not MC_VERSION_RE.fullmatch(expected_minecraft):
            raise UpdaterError(f"Invalid Minecraft version: {expected_minecraft!r}")
        if not _manifest_supports_minecraft(manifest, expected_minecraft):
            raise UpdaterError(
                f"Feed release {manifest['version']} does not support Minecraft {expected_minecraft!r}"
            )

    update_available = True
    if current_version is not None:
        update_available = SemVer.parse(manifest["version"]) > SemVer.parse(current_version)

    return {
        "version": manifest["version"],
        "channel": manifest["channel"],
        "protocol": manifest["protocol"],
        "notes": manifest["notes"],
        "digests": manifest["digests"],
        "update_available": update_available,
        "manifest": manifest,
    }


def _restore_from_backup_dir(
    target_dir: Path,
    staging_run_dir: Path,
    backup_dir: Path,
    metadata: dict[str, Any],
) -> None:
    artifacts_meta = metadata.get("artifacts")
    if not isinstance(artifacts_meta, dict):
        raise UpdaterError("Backup metadata missing 'artifacts' mapping")
    layout = str(metadata.get("layout") or "flat")
    if layout not in SUPPORTED_LAYOUTS:
        raise UpdaterError(f"Unsupported backup layout {layout!r}")

    backup_artifacts_dir = assert_path_within_base(
        backup_dir, backup_dir / "artifacts", allow_missing=True
    )

    staged_restores: dict[str, Path] = {}
    to_remove: list[str] = []

    for name, info in artifacts_meta.items():
        validate_artifact_name(name)
        if not isinstance(info, dict):
            raise UpdaterError(f"Invalid backup artifact metadata for {name!r}")
        existed = info.get("existed_before")
        if not isinstance(existed, bool):
            raise UpdaterError(f"Invalid existed_before flag for {name!r}")

        target_file = resolve_target_artifact_path(target_dir, name, layout)

        if existed:
            expected_sha = info.get("sha256")
            if not isinstance(expected_sha, str) or not SHA256_HEX_RE.fullmatch(expected_sha):
                raise UpdaterError(f"Invalid backup SHA-256 metadata for {name!r}")
            backed_up_file = assert_path_within_base(
                backup_artifacts_dir, backup_artifacts_dir / name, allow_missing=False
            )
            staged_path, _ = atomic_copy_and_hash(
                backed_up_file,
                staging_run_dir,
                name,
                expected_digest=expected_sha,
            )
            staged_restores[name] = staged_path
        else:
            to_remove.append(name)

    touched_dirs: set[Path] = {target_dir}
    for name, staged_path in staged_restores.items():
        target_file = resolve_target_artifact_path(target_dir, name, layout)
        target_file.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged_path, target_file)
        touched_dirs.add(target_file.parent)

    for name in to_remove:
        target_file = resolve_target_artifact_path(target_dir, name, layout)
        if target_file.exists():
            fd, _ = open_regular_nofollow(target_file)
            os.close(fd)
            target_file.unlink()
            touched_dirs.add(target_file.parent)

    for d in touched_dirs:
        if d.exists():
            fsync_dir(d)


def cmd_sign(args: argparse.Namespace) -> int:
    release_dir = check_release_dir_safety(Path(args.release_dir))
    private_key_path = Path(args.private_key)
    assert_not_symlink(private_key_path)

    version_str = SemVer.parse(args.version).raw
    channel = validate_channel(args.channel)
    protocol = normalize_protocol(args.protocol)

    if args.notes_file is not None:
        notes_path = Path(args.notes_file)
        assert_not_symlink(notes_path)
        notes = read_regular_bytes(notes_path, MAX_JSON_BYTES).decode("utf-8")
    else:
        notes = args.notes

    installation_id: str | None = None
    if args.installation_id is not None:
        installation_id = validate_safe_identifier(args.installation_id, "installation_id")

    selected_artifacts: list[str]
    if args.artifacts:
        seen: set[str] = set()
        selected_artifacts = []
        for raw_name in args.artifacts:
            name = validate_artifact_name(raw_name)
            if name in seen:
                raise UpdaterError(f"Duplicate artifact specified: {name}")
            seen.add(name)
            selected_artifacts.append(name)
    else:
        selected_artifacts = [
            name for name in sorted(ALLOWED_ARTIFACTS) if (release_dir / name).exists()
        ]
        if not selected_artifacts:
            raise UpdaterError(
                f"No allowlisted artifacts found in {release_dir}; allowed: {sorted(ALLOWED_ARTIFACTS)}"
            )

    digests: dict[str, str] = {}
    for name in selected_artifacts:
        artifact_path = assert_path_within_base(
            release_dir, release_dir / name, allow_missing=False
        )
        digests[name] = hash_regular_file(artifact_path)

    manifest: dict[str, Any] = {
        "version": version_str,
        "channel": channel,
        "protocol": protocol,
        "notes": notes,
        "digests": digests,
    }
    if installation_id is not None:
        manifest["installation_id"] = installation_id
    if getattr(args, "min_installer_version", None):
        manifest["min_installer_version"] = SemVer.parse(args.min_installer_version).raw
    if getattr(args, "compatible_minecraft", None):
        compat_list = []
        for mv in args.compatible_minecraft:
            if not MC_VERSION_RE.fullmatch(mv):
                raise UpdaterError(f"Invalid Minecraft version in --compatible-minecraft: {mv!r}")
            compat_list.append(mv)
        manifest["compatible_minecraft"] = compat_list

    private_key = load_private_key(private_key_path, args.passphrase_env)
    canonical = canonical_json_bytes(manifest)
    signature_raw = private_key.sign(canonical)

    manifest_out = (
        Path(args.manifest_out) if args.manifest_out else (release_dir / "manifest.json")
    )
    signature_out = (
        Path(args.signature_out) if args.signature_out else Path(f"{manifest_out}.sig")
    )
    assert_not_symlink(manifest_out)
    assert_not_symlink(signature_out)

    manifest_pretty = (
        json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    atomic_write_bytes(manifest_out, manifest_pretty, mode=0o644)

    if args.sig_format == "base64":
        sig_payload = base64.b64encode(signature_raw) + b"\n"
    else:
        sig_payload = signature_raw
    atomic_write_bytes(signature_out, sig_payload, mode=0o644)

    print(f"Signed manifest written to {manifest_out}")
    print(f"Detached signature ({args.sig_format}) written to {signature_out}")
    print(f"Artifacts hashed: {', '.join(sorted(digests))}")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    release_dir = Path(args.release_dir)
    manifest_path = Path(args.manifest) if args.manifest else (release_dir / "manifest.json")
    signature_path = Path(args.signature) if args.signature else Path(f"{manifest_path}.sig")
    public_key_path = Path(args.public_key)

    state: dict[str, Any] | None = None
    if args.target_dir:
        _, state_file, _, _ = validate_state_paths(Path(args.target_dir))
        state = load_state_if_exists(state_file)

    current_version = args.current_version
    if current_version is None and state is not None:
        current_version = state.get("current_version")

    expected_mc = getattr(args, "minecraft_version", None)
    if expected_mc is None and state is not None:
        expected_mc = state.get("mc_version")

    manifest = verify_release_bundle(
        release_dir=release_dir,
        manifest_path=manifest_path,
        signature_path=signature_path,
        public_key_path=public_key_path,
        expected_channel=args.channel,
        expected_protocol=args.protocol,
        expected_installation_id=args.installation_id,
        current_version=current_version,
        require_installation_id=args.require_installation_id,
        expected_minecraft=expected_mc,
        installer_version=getattr(args, "installer_version", None),
    )

    if args.target_dir:
        check_target_compatibility(
            manifest=manifest,
            state=state,
            cli_channel=args.channel,
            cli_protocol=args.protocol,
            cli_installation_id=args.installation_id,
        )

    print(
        f"Verified release {manifest['version']} "
        f"(channel={manifest['channel']}, protocol={manifest['protocol']}, "
        f"artifacts={len(manifest['digests'])})"
    )
    return 0


def cmd_apply(args: argparse.Namespace) -> int:
    release_dir = Path(args.release_dir)
    target_dir = Path(args.target_dir)
    manifest_path = Path(args.manifest) if args.manifest else (release_dir / "manifest.json")
    signature_path = Path(args.signature) if args.signature else Path(f"{manifest_path}.sig")
    public_key_path = Path(args.public_key)

    assert_safe_directory(target_dir, must_exist=True)
    state_dir, state_file, backups_dir, staging_base_dir = validate_state_paths(target_dir)

    with state_lock(state_dir):
        prev_state = load_state_if_exists(state_file)
        current_version = prev_state.get("current_version") if prev_state else None
        layout = getattr(args, "layout", "flat") or "flat"
        if layout not in SUPPORTED_LAYOUTS:
            raise UpdaterError(f"Unsupported layout: {layout!r}")
        expected_mc = getattr(args, "minecraft_version", None)
        if expected_mc is None and prev_state is not None:
            expected_mc = prev_state.get("mc_version")
        if expected_mc is None and layout == "server":
            receipt_file = target_dir / ".xyran" / "receipt.json"
            if receipt_file.is_file() and not receipt_file.is_symlink():
                rec = loads_strict_json(read_regular_bytes(receipt_file, MAX_JSON_BYTES), str(receipt_file))
                if isinstance(rec, dict) and rec.get("mc_version"):
                    expected_mc = str(rec["mc_version"])

        manifest = verify_release_bundle(
            release_dir=release_dir,
            manifest_path=manifest_path,
            signature_path=signature_path,
            public_key_path=public_key_path,
            expected_channel=args.channel,
            expected_protocol=args.protocol,
            expected_installation_id=args.installation_id,
            current_version=current_version,
            require_installation_id=args.require_installation_id,
            expected_minecraft=expected_mc,
            installer_version=getattr(args, "installer_version", None),
            layout=layout,
        )

        resolved_ctx = check_target_compatibility(
            manifest=manifest,
            state=prev_state,
            cli_channel=args.channel,
            cli_protocol=args.protocol,
            cli_installation_id=args.installation_id,
        )

        selected_artifacts = _select_artifacts_for_apply(manifest["digests"], layout, expected_mc)

        if args.dry_run:
            print(
                f"Dry-run OK: release {manifest['version']} is valid and compatible with {target_dir}"
            )
            return 0

        backups_dir.mkdir(parents=True, exist_ok=True)
        staging_base_dir.mkdir(parents=True, exist_ok=True)

        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-{os.getpid()}"
        staging_run_dir = Path(
            tempfile.mkdtemp(prefix=f"stage-{run_id}-", dir=staging_base_dir)
        )
        backup_dir = Path(
            tempfile.mkdtemp(prefix=f"backup-{run_id}-", dir=backups_dir)
        )
        backup_id = backup_dir.name
        backup_artifacts_dir = backup_dir / "artifacts"
        backup_artifacts_dir.mkdir(parents=True, exist_ok=True)

        try:
            # Stage selected artifacts from release_dir and re-verify SHA-256 during copy.
            staged_files: dict[str, Path] = {}
            for name in selected_artifacts:
                expected_digest = manifest["digests"][name]
                src_file = assert_path_within_base(
                    release_dir, release_dir / name, allow_missing=False
                )
                staged_path, _ = atomic_copy_and_hash(
                    src_file,
                    staging_run_dir,
                    name,
                    expected_digest=expected_digest,
                )
                staged_files[name] = staged_path

            # Back up existing allowlisted artifacts that will be replaced.
            backup_artifacts_meta: dict[str, dict[str, Any]] = {}
            for name in selected_artifacts:
                target_file = resolve_target_artifact_path(target_dir, name, layout)
                if target_file.exists():
                    _, prev_digest = atomic_copy_and_hash(
                        target_file,
                        backup_artifacts_dir,
                        name,
                        expected_digest=None,
                    )
                    backup_artifacts_meta[name] = {
                        "existed_before": True,
                        "sha256": prev_digest,
                    }
                else:
                    backup_artifacts_meta[name] = {
                        "existed_before": False,
                        "sha256": None,
                    }

            backup_metadata = {
                "backup_id": backup_id,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "manifest_version": manifest["version"],
                "layout": layout,
                "previous_state": prev_state,
                "artifacts": backup_artifacts_meta,
            }
            atomic_write_json(backup_dir / "metadata.json", backup_metadata)

            # Commit staged artifacts atomically via os.replace; rollback on any error.
            try:
                touched_dirs: set[Path] = {target_dir}
                for name, staged_path in staged_files.items():
                    target_file = resolve_target_artifact_path(target_dir, name, layout)
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(staged_path, target_file)
                    touched_dirs.add(target_file.parent)
                for d in touched_dirs:
                    if d.exists():
                        fsync_dir(d)

                prev_deployed = (
                    dict(prev_state.get("deployed_artifacts", {}))
                    if prev_state and isinstance(prev_state.get("deployed_artifacts"), dict)
                    else {}
                )
                for name in selected_artifacts:
                    prev_deployed[name] = manifest["digests"][name]

                new_state = {
                    "installation_id": resolved_ctx["installation_id"],
                    "channel": resolved_ctx["channel"],
                    "protocol": resolved_ctx["protocol"],
                    "layout": layout,
                    "mc_version": expected_mc,
                    "current_version": manifest["version"],
                    "deployed_artifacts": prev_deployed,
                    "active_backup": backup_id,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                atomic_write_json(state_file, new_state)
                if layout == "server":
                    receipt_file = target_dir / ".xyran" / "receipt.json"
                    if receipt_file.is_file() and not receipt_file.is_symlink():
                        rec = loads_strict_json(
                            read_regular_bytes(receipt_file, MAX_JSON_BYTES), str(receipt_file)
                        )
                        if isinstance(rec, dict):
                            rec["version"] = manifest["version"]
                            rec["updated_at"] = datetime.now(timezone.utc).isoformat()
                            atomic_write_json(receipt_file, rec)
            except Exception as commit_exc:
                rollback_staging = Path(
                    tempfile.mkdtemp(prefix="autorollback-", dir=staging_base_dir)
                )
                try:
                    _restore_from_backup_dir(
                        target_dir=target_dir,
                        staging_run_dir=rollback_staging,
                        backup_dir=backup_dir,
                        metadata=backup_metadata,
                    )
                finally:
                    shutil.rmtree(rollback_staging, ignore_errors=True)
                raise UpdaterError(
                    f"Apply failed during commit and was automatically rolled back: {commit_exc}"
                ) from commit_exc

        except Exception:
            if not (backup_dir / "metadata.json").exists():
                shutil.rmtree(backup_dir, ignore_errors=True)
            raise
        finally:
            shutil.rmtree(staging_run_dir, ignore_errors=True)

    print(
        f"Applied release {manifest['version']} to {target_dir} "
        f"(backup={backup_id}, artifacts={len(manifest['digests'])})"
    )
    return 0


def cmd_rollback(args: argparse.Namespace) -> int:
    target_dir = Path(args.target_dir)
    assert_safe_directory(target_dir, must_exist=True)
    state_dir, state_file, backups_dir, staging_base_dir = validate_state_paths(target_dir)

    with state_lock(state_dir):
        state = load_state_if_exists(state_file)
        if state is None:
            raise UpdaterError(f"No updater state found in {target_dir}")

        if args.installation_id is not None:
            cli_inst = validate_safe_identifier(args.installation_id, "installation_id")
            state_inst = state.get("installation_id")
            if state_inst is not None and not hmac.compare_digest(state_inst, cli_inst):
                raise UpdaterError(
                    f"Installation ID mismatch: target state has {state_inst!r}, got {cli_inst!r}"
                )

        backup_id = args.backup_id or state.get("active_backup")
        if not backup_id:
            raise UpdaterError("No active backup available for rollback")
        validate_safe_identifier(backup_id, "backup_id")

        assert_safe_directory(backups_dir, must_exist=True)
        backup_dir = assert_path_within_base(
            backups_dir, backups_dir / backup_id, allow_missing=False
        )
        assert_safe_directory(backup_dir, must_exist=True)

        metadata_path = assert_path_within_base(
            backup_dir, backup_dir / "metadata.json", allow_missing=False
        )
        metadata = loads_strict_json(
            read_regular_bytes(metadata_path, MAX_JSON_BYTES), str(metadata_path)
        )
        if not isinstance(metadata, dict):
            raise UpdaterError(f"Invalid backup metadata in {metadata_path}")

        staging_base_dir.mkdir(parents=True, exist_ok=True)
        staging_run_dir = Path(
            tempfile.mkdtemp(prefix=f"rollback-{backup_id}-", dir=staging_base_dir)
        )
        try:
            _restore_from_backup_dir(
                target_dir=target_dir,
                staging_run_dir=staging_run_dir,
                backup_dir=backup_dir,
                metadata=metadata,
            )
            previous_state = metadata.get("previous_state")
            if previous_state is not None:
                if not isinstance(previous_state, dict):
                    raise UpdaterError("Corrupt previous_state in backup metadata")
                atomic_write_json(state_file, previous_state)
                restored_version = previous_state.get("current_version")
            else:
                reset_state = {
                    "installation_id": state.get("installation_id"),
                    "channel": None,
                    "protocol": None,
                    "current_version": None,
                    "deployed_artifacts": {},
                    "active_backup": None,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                }
                atomic_write_json(state_file, reset_state)
                restored_version = None
        finally:
            shutil.rmtree(staging_run_dir, ignore_errors=True)

        shutil.rmtree(backup_dir, ignore_errors=True)

    version_msg = restored_version if restored_version is not None else "uninitialized"
    print(f"Rolled back {target_dir} using backup {backup_id} (version={version_msg})")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    info = discover_feed(
        feed_source=args.feed,
        public_key_path=Path(args.public_key),
        expected_channel=args.channel,
        expected_protocol=args.protocol,
        current_version=args.current_version,
    )
    print(json.dumps({k: v for k, v in info.items() if k != "manifest"}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="xyran-updater",
        description=(
            "Offline Ed25519-signed release updater for allowlisted artifacts "
            f"({', '.join(sorted(ALLOWED_ARTIFACTS))})."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  sign:     %(prog)s sign --release-dir ./dist --private-key ed25519_priv.pem "
            "--version 1.2.0 --channel stable --protocol 1 --notes 'Bug fixes'\n"
            "  verify:   %(prog)s verify --release-dir ./dist --public-key ed25519_pub.pem "
            "--channel stable --protocol 1\n"
            "  apply:    %(prog)s apply --release-dir ./dist --target-dir ./srv "
            "--public-key ed25519_pub.pem\n"
            "  rollback: %(prog)s rollback --target-dir ./srv\n"
        ),
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    p_sign = subparsers.add_parser(
        "sign",
        help="Hash allowlisted artifacts and create a canonically signed manifest",
    )
    p_sign.add_argument("--release-dir", required=True, help="Directory containing release artifacts")
    p_sign.add_argument("--private-key", required=True, help="Path to Ed25519 private key PEM file")
    p_sign.add_argument(
        "--passphrase-env",
        default=None,
        help="Environment variable name holding passphrase for encrypted private key",
    )
    p_sign.add_argument("--version", required=True, help="SemVer 2.0.0 release version (e.g. 1.2.0)")
    p_sign.add_argument("--channel", required=True, help="Release channel (e.g. stable, beta)")
    p_sign.add_argument("--protocol", required=True, help="Protocol version (positive integer or string)")
    p_sign.add_argument("--notes", default="", help="Release notes text")
    p_sign.add_argument("--notes-file", default=None, help="Read release notes from UTF-8 file")
    p_sign.add_argument(
        "--installation-id",
        default=None,
        help="Optional installation ID to bind into the signed manifest",
    )
    p_sign.add_argument(
        "--artifacts",
        nargs="+",
        default=None,
        help=f"Specific allowlisted artifacts to include ({', '.join(sorted(ALLOWED_ARTIFACTS))})",
    )
    p_sign.add_argument(
        "--manifest-out",
        default=None,
        help="Output path for manifest JSON (default: <release-dir>/manifest.json)",
    )
    p_sign.add_argument(
        "--signature-out",
        default=None,
        help="Output path for detached signature (default: <manifest-out>.sig)",
    )
    p_sign.add_argument(
        "--sig-format",
        choices=("raw", "base64"),
        default="raw",
        help="Detached signature output format (default: raw 64-byte Ed25519 signature)",
    )
    p_sign.add_argument(
        "--compatible-minecraft",
        nargs="+",
        default=None,
        help="Exact supported Minecraft versions for this release (e.g. 26.3 26.1.2 1.21.4)",
    )
    p_sign.add_argument(
        "--min-installer-version",
        default=None,
        help="Minimum SemVer installer version required to apply this release",
    )
    p_sign.set_defaults(func=cmd_sign)

    p_verify = subparsers.add_parser(
        "verify",
        help="Verify manifest signature, schema, policy constraints, and artifact digests",
    )
    p_verify.add_argument("--release-dir", required=True, help="Directory containing release artifacts")
    p_verify.add_argument("--public-key", required=True, help="Path to Ed25519 public key file")
    p_verify.add_argument(
        "--manifest",
        default=None,
        help="Manifest JSON path (default: <release-dir>/manifest.json)",
    )
    p_verify.add_argument(
        "--signature",
        default=None,
        help="Detached signature path (default: <manifest>.sig)",
    )
    p_verify.add_argument("--channel", default=None, help="Expected release channel")
    p_verify.add_argument("--protocol", default=None, help="Expected protocol version")
    p_verify.add_argument("--installation-id", default=None, help="Expected installation ID")
    p_verify.add_argument(
        "--current-version",
        default=None,
        help="Current SemVer version to enforce downgrade rejection",
    )
    p_verify.add_argument(
        "--target-dir",
        default=None,
        help="Optional target installation directory to validate compatibility against its state",
    )
    p_verify.add_argument(
        "--require-installation-id",
        action="store_true",
        help="Refuse manifests that omit installation_id",
    )
    p_verify.add_argument("--minecraft-version", default=None, help="Expected exact Minecraft version")
    p_verify.add_argument("--installer-version", default=None, help="Running installer SemVer")
    p_verify.set_defaults(func=cmd_verify)

    p_apply = subparsers.add_parser(
        "apply",
        help="Verify, stage atomically, back up existing artifacts, and apply release",
    )
    p_apply.add_argument("--release-dir", required=True, help="Directory containing release artifacts")
    p_apply.add_argument("--target-dir", required=True, help="Target installation directory")
    p_apply.add_argument("--public-key", required=True, help="Path to Ed25519 public key file")
    p_apply.add_argument(
        "--manifest",
        default=None,
        help="Manifest JSON path (default: <release-dir>/manifest.json)",
    )
    p_apply.add_argument(
        "--signature",
        default=None,
        help="Detached signature path (default: <manifest>.sig)",
    )
    p_apply.add_argument("--channel", default=None, help="Expected release channel")
    p_apply.add_argument("--protocol", default=None, help="Expected protocol version")
    p_apply.add_argument("--installation-id", default=None, help="Expected installation ID")
    p_apply.add_argument(
        "--require-installation-id",
        action="store_true",
        help="Refuse manifests that omit installation_id",
    )
    p_apply.add_argument(
        "--layout",
        choices=sorted(SUPPORTED_LAYOUTS),
        default="flat",
        help="Destination layout: flat (default), server (plugins/ and .xyran/), or client (mods/)",
    )
    p_apply.add_argument(
        "--dry-run",
        action="store_true",
        help="Perform all verification and compatibility checks without modifying target-dir",
    )
    p_apply.add_argument("--minecraft-version", default=None, help="Target exact Minecraft version")
    p_apply.add_argument("--installer-version", default=None, help="Running installer SemVer")
    p_apply.set_defaults(func=cmd_apply)

    p_check = subparsers.add_parser(
        "check",
        help="Verify a local or HTTPS static release feed against an Ed25519 public key",
    )
    p_check.add_argument("--feed", required=True, help="Local directory/manifest path or https:// feed URL")
    p_check.add_argument("--public-key", required=True, help="Path to Ed25519 public key file")
    p_check.add_argument("--channel", default=None, help="Expected release channel")
    p_check.add_argument("--protocol", default=None, help="Expected protocol version")
    p_check.add_argument("--current-version", default=None, help="Current installed SemVer")
    p_check.set_defaults(func=cmd_check)

    p_rollback = subparsers.add_parser(
        "rollback",
        help="Restore previous allowlisted artifacts from backup while preserving data",
    )
    p_rollback.add_argument("--target-dir", required=True, help="Target installation directory")
    p_rollback.add_argument(
        "--backup-id",
        default=None,
        help="Specific backup ID to restore (default: active backup from state)",
    )
    p_rollback.add_argument(
        "--installation-id",
        default=None,
        help="Expected installation ID to verify against target state",
    )
    p_rollback.set_defaults(func=cmd_rollback)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except UpdaterError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"I/O Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
