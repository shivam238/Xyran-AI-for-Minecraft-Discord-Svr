"""Owner-operated deployment. No ambient cloud credentials or server process control."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import uuid
import zipfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

import yaml


def _resolve_root() -> Tuple[Path, Path]:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        meipass = getattr(sys, "_MEIPASS", None)
        bundle = Path(meipass).resolve() if meipass else exe_dir
        for candidate in (exe_dir, exe_dir.parent, exe_dir.parent.parent, Path.cwd(), bundle):
            if (candidate / "deployment").is_dir():
                return candidate, bundle
        return bundle, bundle
    root = Path(__file__).resolve().parents[1]
    return root, root


ROOT, BUNDLE = _resolve_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compatibility import catalog as compat_catalog
from compatibility import resolver as compat_resolver

ART = BUNDLE / "dist"
if not ART.is_dir() and (ROOT / "dist").is_dir():
    ART = ROOT / "dist"
RULES = json.loads((ROOT / "deployment/protection.json").read_text(encoding="utf-8"))
VERSION = "0.2.1"
PROTOCOL = 1
DISCORD_JAR = "DiscordSRV-Build-1.30.5.jar"
DISCORD_URL = "https://github.com/DiscordSRV/DiscordSRV/releases/download/v1.30.5/DiscordSRV-Build-1.30.5.jar"
DISCORD_HASH = "ef2fa1f2eb146c7c77412b7190a7dd33f1fc91282683fe45407739554c8aefef"
DISCORD_INVITE_PERMS = 84992  # View Channel + Send Messages + Embed Links + Read Message History
GATEWAY_MESSAGE_CONTENT = 1 << 18
GATEWAY_MESSAGE_CONTENT_LIMITED = 1 << 19
SUPPORTED_MODELS = (
    "@cf/meta/llama-3.1-8b-instruct-fp8-fast",
    "@cf/qwen/qwen3-30b-a3b-fp8",
)
SUPPORTED_PROVIDERS = ("gemini", "openai", "openrouter")
PROFILE: Optional[tempfile.TemporaryDirectory[str]] = None
_ACTIVE_CLI_LOCK = threading.Lock()
_ACTIVE_CLI_PROCS: set[subprocess.Popen[str]] = set()


def cancel_active_cli() -> None:
    """Terminate any running Wrangler child process immediately across platforms."""
    with _ACTIVE_CLI_LOCK:
        procs = list(_ACTIVE_CLI_PROCS)
    for proc in procs:
        try:
            proc.terminate()
        except Exception:
            pass
    for proc in procs:
        try:
            proc.wait(timeout=0.3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

FREE_TIER_NOTES = (
    "Cloudflare Free Plan planning baseline (account-wide limits):\n"
    "• Workers Free: 100,000 requests/day\n"
    "• Durable Objects Free: 13,000 GB-s/day & 100,000 requests/day "
    "(1 always-on Gateway DO uses ~11,059 GB-s/day, ~85% of duration quota)\n"
    "• SQLite Storage: 5,000,000 rows read/day & 100,000 rows written/day\n"
    "• Workers AI Free: 10,000 neurons/day (Xyran reserves budget locally up to 7,800/day)\n"
    "No paid upgrade is enabled automatically. Actual usage is governed by your Cloudflare dashboard."
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def is_protected_identity(value: str) -> bool:
    return digest(value.encode("utf-8")) in RULES["identities"]


def is_protected_folder(path: Path) -> bool:
    try:
        resolved = path.expanduser().resolve()
    except OSError:
        return True
    return any(
        digest(str(p).encode("utf-8")) in RULES["folders"]
        for p in (resolved, *resolved.parents)
    )


def owner_id(value: str, pattern: str) -> str:
    if (
        not isinstance(value, str)
        or not re.fullmatch(pattern, value)
        or is_protected_identity(value)
    ):
        raise ValueError("Unsupported or protected account, guild, channel or identity.")
    return value


def folder(value: str) -> Path:
    raw = str(value).strip()
    if not raw or "\x00" in raw:
        raise ValueError("Select a valid local installation directory.")
    if ".." in Path(raw).parts:
        raise ValueError("Relative traversal ('..') is not allowed in target path.")
    path = Path(raw).expanduser().absolute()
    if path.is_symlink() or not path.is_dir() or path.resolve() != path:
        raise ValueError("Select an independent local installation directory without links.")
    if is_protected_folder(path):
        raise ValueError("Protected personal installation folder cannot be selected.")
    return path


def member(root: Path, name: str) -> Path:
    if not name or "\x00" in name or ".." in Path(name).parts:
        raise ValueError("Unsafe installation path.")
    path = root / name
    # Ensure no intermediate component or target is a symlink
    cur = root
    for part in Path(name).parts:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError("Unsafe symlink in installation path.")
    if path.resolve() != path or root.resolve() not in path.resolve().parents:
        raise ValueError("Unsafe installation path.")
    return path


def private(path: Path, data: bytes, mode: int = 0o600) -> None:
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Refusing to write to a symlink path.")
    path.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        try:
            if path.parent.name in (".xyran", "XyranBridge", "backups"):
                os.chmod(path.parent, 0o700)
        except OSError:
            pass
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            if os.name == "posix":
                os.fchmod(f.fileno(), mode)
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


@contextmanager
def install_lock(root: Path) -> Iterator[None]:
    """Cross-platform per-folder installation lock to prevent concurrent corruption."""
    lock_file = member(root, ".xyran/install.lock")
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    if lock_file.is_symlink():
        raise ValueError("Unsafe installation lock symlink.")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_file, flags, 0o600)
    try:
        if os.name == "nt":
            import msvcrt  # type: ignore

            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == "nt":
                import msvcrt  # type: ignore

                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_UN)
    except BlockingIOError as exc:
        raise ValueError(
            "Another Xyran operation is currently modifying this folder. Wait for it to finish."
        ) from exc
    finally:
        os.close(fd)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *unused: Any) -> None:
        return None


def request(
    url: str,
    auth: Optional[str] = None,
    extra_headers: Optional[Dict[str, str]] = None,
    timeout: int = 15,
) -> Any:
    headers: Dict[str, str] = {"User-Agent": "Xyran-Community/0.1"}
    if auth:
        headers["Authorization"] = auth
    if extra_headers:
        headers.update(extra_headers)
    try:
        with build_opener(NoRedirect()).open(Request(url, headers=headers), timeout=timeout) as response:
            data = response.read(262145)
        if len(data) > 262144:
            raise ValueError("Response too large")
        return json.loads(data)
    except HTTPError as e:
        raise ValueError(
            f"Authorization or connection check returned HTTP {e.code}. "
            "Check account membership, token and channel permissions."
        ) from None
    except URLError as e:
        raise ValueError(f"Network check failed: {e.reason}") from None


def discord(token: str) -> Dict[str, Any]:
    return request("https://discord.com/api/v10/users/@me", "Bot " + token)


def build_discord_invite_url(app_id: str, guild_id: Optional[str] = None) -> str:
    base = (
        f"https://discord.com/oauth2/authorize?client_id={app_id}"
        f"&scope=bot&permissions={DISCORD_INVITE_PERMS}"
    )
    if guild_id and re.fullmatch(r"[1-9][0-9]{16,19}", guild_id):
        base += f"&guild_id={guild_id}"
    return base


def inspect_discord_setup(
    token: str,
    relay_token: str,
    guild_id: Optional[str] = None,
    channel_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate both Discord bots, intents, guilds, channels and generate least-privilege invites."""
    if not token or not relay_token or token.strip() == relay_token.strip():
        raise ValueError("Two distinct Discord bot tokens are required.")

    ai_user = discord(token.strip())
    relay_user = discord(relay_token.strip())
    if not ai_user.get("bot") or not relay_user.get("bot"):
        raise ValueError("Both tokens must belong to Discord application bots.")

    ai_id = owner_id(str(ai_user.get("id", "")), r"[1-9][0-9]{16,19}")
    relay_id = owner_id(str(relay_user.get("id", "")), r"[1-9][0-9]{16,19}")
    if ai_id == relay_id:
        raise ValueError("Primary AI bot and DiscordSRV relay bot must be two separate applications.")

    def _app_info(tok: str) -> Dict[str, Any]:
        try:
            app = request("https://discord.com/api/v10/oauth2/applications/@me", "Bot " + tok)
            flags = int(app.get("flags", 0) or 0)
            has_content_intent = bool(
                flags & (GATEWAY_MESSAGE_CONTENT | GATEWAY_MESSAGE_CONTENT_LIMITED)
            )
            return {
                "app_id": str(app.get("id", "")),
                "message_content_intent": has_content_intent,
                "flags": flags,
            }
        except Exception:
            return {"app_id": "", "message_content_intent": None, "flags": 0}

    ai_app = _app_info(token.strip())
    relay_app = _app_info(relay_token.strip())

    ai_guilds_raw = request("https://discord.com/api/v10/users/@me/guilds", "Bot " + token.strip())
    relay_guilds_raw = request("https://discord.com/api/v10/users/@me/guilds", "Bot " + relay_token.strip())

    ai_guilds = {
        str(g["id"]): str(g.get("name", g["id"]))
        for g in ai_guilds_raw
        if isinstance(g, dict) and g.get("id") and not is_protected_identity(str(g["id"]))
    }
    relay_guilds = {
        str(g["id"]): str(g.get("name", g["id"]))
        for g in relay_guilds_raw
        if isinstance(g, dict) and g.get("id") and not is_protected_identity(str(g["id"]))
    }
    shared_guild_ids = [gid for gid in ai_guilds if gid in relay_guilds]
    guilds = [{"id": gid, "name": ai_guilds[gid]} for gid in shared_guild_ids]

    channels: List[Dict[str, str]] = []
    channel_ok: Optional[bool] = None
    channel_error: Optional[str] = None
    effective_gid: Optional[str] = None
    if guild_id:
        effective_gid = owner_id(guild_id.strip(), r"[1-9][0-9]{16,19}")
    elif len(guilds) == 1:
        effective_gid = guilds[0]["id"]

    suggested_owner_id = ""
    if effective_gid and effective_gid in ai_guilds and effective_gid in relay_guilds:
        raw_chans = request(
            f"https://discord.com/api/v10/guilds/{effective_gid}/channels",
            "Bot " + token.strip(),
        )
        for ch in raw_chans:
            if isinstance(ch, dict) and ch.get("type") == 0 and ch.get("id"):
                cid = str(ch["id"])
                if not is_protected_identity(cid):
                    channels.append({"id": cid, "name": str(ch.get("name", cid))})
        try:
            guild_meta = request(
                f"https://discord.com/api/v10/guilds/{effective_gid}",
                "Bot " + token.strip(),
            )
            if isinstance(guild_meta, dict):
                raw_owner = str(guild_meta.get("owner_id") or "").strip()
                if re.fullmatch(r"[1-9][0-9]{16,19}", raw_owner) and not is_protected_identity(raw_owner) and raw_owner not in (ai_id, relay_id):
                    suggested_owner_id = raw_owner
        except Exception:
            suggested_owner_id = ""

    suggested_guild_id = effective_gid or ""
    suggested_channel_id = ""
    if channels:
        preferred_names = ("minecraft", "mc-chat", "mc_chat", "xyran", "chat", "general")
        for pref in preferred_names:
            hit = next((c["id"] for c in channels if c["name"].strip().lower() == pref), None)
            if hit:
                suggested_channel_id = hit
                break
        if not suggested_channel_id:
            suggested_channel_id = channels[0]["id"]

    if effective_gid and channel_id:
        cid = owner_id(channel_id.strip(), r"[1-9][0-9]{16,19}")
        try:
            c1 = request(f"https://discord.com/api/v10/channels/{cid}", "Bot " + token.strip())
            c2 = request(f"https://discord.com/api/v10/channels/{cid}", "Bot " + relay_token.strip())
            channel_ok = (
                c1.get("guild_id") == effective_gid
                and c1.get("type") == 0
                and c2.get("guild_id") == effective_gid
                and c2.get("type") == 0
            )
            if not channel_ok:
                channel_error = "Selected channel is not a text channel in the chosen guild."
        except ValueError as exc:
            channel_ok = False
            channel_error = str(exc)

    return {
        "ai_bot": {
            "id": ai_id,
            "app_id": ai_app["app_id"] or ai_id,
            "username": ai_user.get("username", ""),
            "message_content_intent": ai_app["message_content_intent"],
            "bot_settings_url": f"https://discord.com/developers/applications/{ai_app['app_id'] or ai_id}/bot",
            "invite_url": build_discord_invite_url(ai_app["app_id"] or ai_id, effective_gid),
        },
        "relay_bot": {
            "id": relay_id,
            "app_id": relay_app["app_id"] or relay_id,
            "username": relay_user.get("username", ""),
            "message_content_intent": relay_app["message_content_intent"],
            "bot_settings_url": f"https://discord.com/developers/applications/{relay_app['app_id'] or relay_id}/bot",
            "invite_url": build_discord_invite_url(relay_app["app_id"] or relay_id, effective_gid),
        },
        "ai_guilds": [{"id": gid, "name": name} for gid, name in ai_guilds.items()],
        "relay_guilds": [{"id": gid, "name": name} for gid, name in relay_guilds.items()],
        "shared_guilds": guilds,
        "channels": channels,
        "channel_verified": channel_ok,
        "channel_error": channel_error,
        "suggested_guild_id": suggested_guild_id,
        "suggested_channel_id": suggested_channel_id,
        "suggested_owner_id": suggested_owner_id,
    }


def probe_providers(options: Dict[str, str]) -> Dict[str, Dict[str, Any]]:
    """Test owner-supplied AI provider keys without logging or caching secrets."""
    results: Dict[str, Dict[str, Any]] = {}

    def _probe(
        name: str,
        key: str,
        url: str,
        headers: Dict[str, str],
        vision_check: Callable[[Any], bool],
    ) -> Dict[str, Any]:
        cleaned = key.strip()
        if not cleaned:
            return {"status": "unconfigured", "detail": "No key entered", "vision": False}
        try:
            with build_opener(NoRedirect()).open(
                Request(url, headers={"User-Agent": "Xyran-Community/0.1", **headers}),
                timeout=12,
            ) as resp:
                raw = resp.read(524289)
            data = json.loads(raw) if raw else {}
            return {
                "status": "verified",
                "detail": "API key authenticated cleanly",
                "vision": vision_check(data),
            }
        except HTTPError as e:
            body_preview = ""
            try:
                body_preview = e.read(1024).decode("utf-8", errors="ignore").lower()
            except Exception:
                pass
            if e.code in (401, 403):
                return {
                    "status": "invalid_key",
                    "detail": f"HTTP {e.code}: Invalid or unauthorized API key",
                    "vision": False,
                }
            if e.code == 402 or (e.code == 429 and any(w in body_preview for w in ("quota", "billing", "insufficient", "credit"))):
                return {
                    "status": "quota_exceeded",
                    "detail": f"HTTP {e.code}: Provider quota or credits exhausted",
                    "vision": False,
                }
            if e.code == 429:
                return {
                    "status": "rate_limited",
                    "detail": "HTTP 429: Temporary rate limit; key may still be valid",
                    "vision": False,
                }
            return {
                "status": "error",
                "detail": f"HTTP {e.code}: Check provider account status",
                "vision": False,
            }
        except URLError as e:
            return {"status": "network_error", "detail": f"Connection failed: {e.reason}", "vision": False}
        except Exception as e:
            return {"status": "error", "detail": f"Probe failed: {type(e).__name__}", "vision": False}

    results["gemini"] = _probe(
        "gemini",
        options.get("gemini", ""),
        "https://generativelanguage.googleapis.com/v1beta/models",
        {"x-goog-api-key": options.get("gemini", "").strip()},
        lambda d: any(
            "gemini" in str(m.get("name", "")) for m in (d.get("models") or []) if isinstance(m, dict)
        ),
    )
    results["openai"] = _probe(
        "openai",
        options.get("openai", ""),
        "https://api.openai.com/v1/models",
        {"Authorization": f"Bearer {options.get('openai', '').strip()}"},
        lambda d: any(
            "4o" in str(m.get("id", "")) or "gpt-4.1" in str(m.get("id", ""))
            for m in (d.get("data") or [])
            if isinstance(m, dict)
        ),
    )
    results["openrouter"] = _probe(
        "openrouter",
        options.get("openrouter", ""),
        "https://openrouter.ai/api/v1/key",
        {"Authorization": f"Bearer {options.get('openrouter', '').strip()}"},
        lambda _d: True,
    )
    return results


def _user_runtime_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData/Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local/share"))
    return base / "xyran/runtime"


def _runtime_candidates() -> List[Path]:
    out = [BUNDLE / "runtime", _user_runtime_dir()]
    if getattr(sys, "frozen", False):
        exe_rt = Path(sys.executable).resolve().parent / "runtime"
        if exe_rt not in out:
            out.insert(0, exe_rt)
    return out


_NODE_SHASUMS_URL = "https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt"
_MAX_NODE_ARCHIVE_BYTES = 160 * 1024 * 1024


def _node_dist_target() -> Tuple[str, bool]:
    """Return official nodejs.org archive suffix and is_zip flag for the host OS/CPU."""
    arch = platform.machine().lower()
    if arch in ("x86_64", "amd64"):
        cpu = "x64"
    elif arch in ("aarch64", "arm64"):
        cpu = "arm64"
    else:
        raise ValueError(
            f"Unsupported CPU architecture '{arch}' for automatic Node.js install. Install Node.js 20+ manually."
        )
    if os.name == "nt" or sys.platform.startswith("win"):
        return f"win-{cpu}.zip", True
    if sys.platform == "darwin":
        return f"darwin-{cpu}.tar.gz", False
    if sys.platform.startswith("linux"):
        return f"linux-{cpu}.tar.gz", False
    raise ValueError(
        f"Unsupported OS '{sys.platform}' for automatic Node.js install. Install Node.js 20+ manually."
    )


def _portable_node_paths(rt: Path) -> Optional[Tuple[Path, Path]]:
    """Return (node_bin, npm_cli_js) if portable Node.js exists inside runtime dir."""
    root = rt / "nodejs"
    if os.name == "nt":
        node_bin = root / "node.exe"
        npm_cli = root / "node_modules/npm/bin/npm-cli.js"
    else:
        node_bin = root / "bin/node"
        npm_cli = root / "lib/node_modules/npm/bin/npm-cli.js"
    if node_bin.is_file() and npm_cli.is_file():
        return node_bin, npm_cli
    return None


def _check_archive_relpath(raw_name: str) -> Path:
    if not raw_name or "\x00" in raw_name or raw_name.startswith(("/", "\\")):
        raise ValueError("Unsafe archive entry path.")
    rel = Path(raw_name)
    if rel.is_absolute() or ".." in rel.parts:
        raise ValueError("Archive traversal attempt blocked.")
    return rel


def _safe_extract_archive(archive: Path, dest: Path, is_zip: bool) -> Path:
    """Safely extract Node.js release archive without symlinks or traversal outside dest."""
    dest_resolved = dest.resolve()
    if is_zip:
        with zipfile.ZipFile(archive, "r") as zf:
            for info in zf.infolist():
                rel = _check_archive_relpath(info.filename)
                if info.is_dir():
                    (dest / rel).mkdir(parents=True, exist_ok=True)
                    continue
                # Guard Unix symlink mode bits if stored inside zip
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    raise ValueError("Unexpected symlink inside Windows archive.")
                out = (dest / rel).resolve()
                if dest_resolved not in out.parents and out != dest_resolved:
                    raise ValueError("Archive entry escapes destination.")
                out.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src, open(out, "wb") as dst:
                    shutil.copyfileobj(src, dst, 65536)
    else:
        with tarfile.open(archive, "r:gz") as tf:
            for member_info in tf.getmembers():
                rel = _check_archive_relpath(member_info.name)
                out = (dest / rel).resolve()
                if dest_resolved not in out.parents and out != dest_resolved:
                    raise ValueError("Archive entry escapes destination.")
                if member_info.isdir():
                    out.mkdir(parents=True, exist_ok=True)
                elif member_info.issym():
                    link = Path(member_info.linkname)
                    if link.is_absolute() or "\x00" in member_info.linkname:
                        raise ValueError("Absolute symlink inside archive blocked.")
                    resolved_link = (out.parent / link).resolve()
                    if dest_resolved not in resolved_link.parents and resolved_link != dest_resolved:
                        raise ValueError("Escaping symlink inside archive blocked.")
                    out.parent.mkdir(parents=True, exist_ok=True)
                    if out.exists() or out.is_symlink():
                        out.unlink()
                    os.symlink(member_info.linkname, out)
                elif member_info.isreg():
                    out.parent.mkdir(parents=True, exist_ok=True)
                    src = tf.extractfile(member_info)
                    if src is None:
                        continue
                    with src, open(out, "wb") as dst:
                        shutil.copyfileobj(src, dst, 65536)
                    if member_info.mode & 0o111:
                        os.chmod(out, 0o755)
                else:
                    raise ValueError("Unsupported special file inside archive.")
    dirs = [p for p in dest.iterdir() if p.is_dir() and p.name.startswith("node-v")]
    if len(dirs) != 1:
        raise ValueError("Unexpected Node.js archive directory layout.")
    return dirs[0]


def _install_portable_node(rt: Path) -> Tuple[Path, Path]:
    """Download and SHA-256 verify official Node.js 22 LTS into rt/nodejs."""
    existing = _portable_node_paths(rt)
    if existing is not None:
        return existing
    suffix, is_zip = _node_dist_target()
    rt.mkdir(parents=True, exist_ok=True)
    opener = build_opener(NoRedirect())
    headers = {"User-Agent": "Xyran-Community/0.1"}
    try:
        with opener.open(Request(_NODE_SHASUMS_URL, headers=headers), timeout=20) as resp:
            sums_raw = resp.read(65537)
    except Exception as exc:
        raise ValueError(f"Could not fetch Node.js checksum index ({type(exc).__name__}).") from None
    if len(sums_raw) > 65536:
        raise ValueError("Node.js checksum index exceeded expected size.")
    sums_text = sums_raw.decode("utf-8", errors="replace")
    pat = re.compile(rf"^([0-9a-fA-F]{{64}})\s+(node-v22\.[0-9.]+-{re.escape(suffix)})$", re.MULTILINE)
    match = pat.search(sums_text)
    if not match:
        raise ValueError(f"Could not locate official Node.js v22 build for {suffix}.")
    expected_sha, filename = match.group(1).lower(), match.group(2)
    url = f"https://nodejs.org/dist/latest-v22.x/{filename}"

    with tempfile.TemporaryDirectory(prefix="xyran-node-", dir=str(rt)) as tmp_dir:
        tmp_path = Path(tmp_dir)
        archive_path = tmp_path / filename
        hasher = hashlib.sha256()
        total = 0
        try:
            with opener.open(Request(url, headers=headers), timeout=180) as resp, open(archive_path, "wb") as out:
                while True:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > _MAX_NODE_ARCHIVE_BYTES:
                        raise ValueError("Node.js download exceeded size limit.")
                    hasher.update(chunk)
                    out.write(chunk)
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(f"Failed downloading portable Node.js ({type(exc).__name__}).") from None

        if hasher.hexdigest().lower() != expected_sha:
            raise ValueError("Node.js archive SHA-256 verification failed.")

        extract_dir = tmp_path / "extract"
        extract_dir.mkdir(parents=True, exist_ok=True)
        extracted_root = _safe_extract_archive(archive_path, extract_dir, is_zip=is_zip)
        target_dir = rt / "nodejs"
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.move(str(extracted_root), str(target_dir))

    installed = _portable_node_paths(rt)
    if installed is None:
        raise ValueError("Portable Node.js archive did not contain node and npm.")
    if os.name != "nt":
        os.chmod(installed[0], 0o755)
    return installed


def _win_no_window_kwargs() -> Dict[str, Any]:
    """Hide flashing console windows for background tools on Windows GUI builds."""
    if os.name == "nt":
        flag = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        if flag:
            return {"creationflags": flag}
    return {}


def ensure_wrangler_installed() -> Tuple[Path, Path]:
    """Return working Wrangler CLI paths, auto-installing portable Node.js 22 LTS + Wrangler if missing."""
    try:
        return _wrangler_paths()
    except ValueError:
        pass
    rt = _user_runtime_dir()
    rt.mkdir(parents=True, exist_ok=True)
    node_bin = shutil.which("node")
    npm_bin = shutil.which("npm") or shutil.which("npm.cmd")
    env = os.environ.copy()
    if node_bin and npm_bin:
        if os.name == "nt" and npm_bin.lower().endswith((".cmd", ".bat")):
            cmd = [
                os.environ.get("COMSPEC", "cmd.exe"),
                "/c",
                npm_bin,
                "install",
                "--no-audit",
                "--no-fund",
                "--prefix",
                str(rt),
                "wrangler",
            ]
        else:
            cmd = [npm_bin, "install", "--no-audit", "--no-fund", "--prefix", str(rt), "wrangler"]
    else:
        p_node, p_npm_cli = _install_portable_node(rt)
        env["PATH"] = f"{p_node.parent}{os.pathsep}{env.get('PATH', '')}"
        cmd = [str(p_node), str(p_npm_cli), "install", "--no-audit", "--no-fund", "--prefix", str(rt), "wrangler"]
    proc = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=300,
        **_win_no_window_kwargs(),
    )
    if proc.returncode:
        raise ValueError("Automatic Wrangler installation via npm failed. Check internet access and retry.")
    return _wrangler_paths()


def _wrangler_paths() -> Tuple[Path, Path]:
    found_node = shutil.which("node")
    for rt in _runtime_candidates():
        cli_path = rt / "node_modules/wrangler/bin/wrangler.js"
        if not cli_path.exists():
            continue
        for candidate in (
            rt / ("node.exe" if os.name == "nt" else "node"),
            rt / ("nodejs/node.exe" if os.name == "nt" else "nodejs/bin/node"),
        ):
            if candidate.exists():
                return candidate, cli_path
        if found_node:
            return Path(found_node), cli_path

    search_roots: List[Path] = [ROOT, BUNDLE, Path.cwd(), Path.cwd().parent]
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        search_roots = [exe_dir, exe_dir.parent, exe_dir.parent.parent, *search_roots]

    fallback_node: Optional[Path] = Path(found_node) if found_node else None
    if fallback_node is None:
        for rt in _runtime_candidates():
            p_node = _portable_node_paths(rt)
            if p_node is not None:
                fallback_node = p_node[0]
                break

    if fallback_node is not None:
        seen: set[Path] = set()
        for base in search_roots:
            resolved = base.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            cli_path = resolved / "worker/node_modules/wrangler/bin/wrangler.js"
            if cli_path.exists():
                return fallback_node, cli_path

    global_wrangler = shutil.which("wrangler") or shutil.which("wrangler.cmd")
    if global_wrangler:
        gw = Path(global_wrangler)
        return gw, gw

    raise ValueError(
        "Cloudflare runtime (Node.js / Wrangler) is not installed yet."
    )


def _format_cli_error(verb: str, err_text: str) -> str:
    """Turn raw Wrangler stdout/stderr into an actionable, redacted error message."""
    raw_lines = [ln.strip() for ln in err_text.splitlines() if ln.strip()]
    # Redact anything resembling tokens, bearer headers, or 40+ char hex/API secrets
    cleaned: List[str] = []
    for ln in raw_lines:
        if any(skip in ln.lower() for skip in ("telemetry", "log files have been written", "wrangler.log")):
            continue
        safe = re.sub(r"Bearer\s+\S+", "Bearer [redacted]", ln, flags=re.IGNORECASE)
        safe = re.sub(r"\b[0-9a-fA-F]{40,}\b", "[redacted]", safe)
        safe = re.sub(r"\bAIza[0-9A-Za-z_-]{20,}\b", "[redacted]", safe)
        cleaned.append(safe)

    err_lines = [ln for ln in cleaned if "[error]" in ln.lower() or ln.startswith("✘") or "error:" in ln.lower()]
    tail = err_lines[-4:] if err_lines else cleaned[-4:]
    detail = " | ".join(tail)[:420]
    low = detail.lower()
    if "register a workers.dev subdomain" in low or "code: 10007" in low:
        return (
            "Cloudflare account does not have an active *.workers.dev subdomain yet. "
            "Open Workers & Pages (or create a quick Hello World Worker once), then click Retry. "
            f"Details: {detail}"
        )
    if any(k in low for k in ("verify your email", "email address", "code: 10063")):
        return (
            "Please verify your Cloudflare account email / accept Workers terms at dash.cloudflare.com, "
            f"then click Retry. Details: {detail}"
        )
    if detail:
        return f"Wrangler {verb} failed: {detail}"
    return (
        f"Wrangler {verb} failed. Check browser authorization, Workers subdomain, free plan and account permissions. "
        "Retry with the same folder."
    )


def cli(args: List[str], cwd: Optional[Path] = None, extra: Optional[Dict[str, str]] = None) -> str:
    if PROFILE is None:
        raise ValueError("Connect Cloudflare first.")
    home = Path(PROFILE.name)
    binary, cli_path = _wrangler_paths()
    env = {
        k: os.environ[k]
        for k in (
            "PATH",
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "DISPLAY",
            "WAYLAND_DISPLAY",
            "XDG_RUNTIME_DIR",
            "XDG_CURRENT_DESKTOP",
            "DESKTOP_SESSION",
            "XDG_SESSION_TYPE",
            "XDG_DATA_DIRS",
            "XDG_DATA_HOME",
            "DBUS_SESSION_BUS_ADDRESS",
            "BROWSER",
            "LANG",
        )
        if k in os.environ
    }
    if binary.is_absolute():
        cur_path = env.get("PATH", "")
        bdir = str(binary.parent)
        if bdir not in cur_path.split(os.pathsep):
            env["PATH"] = f"{bdir}{os.pathsep}{cur_path}" if cur_path else bdir
    if os.name == "posix":
        # Run xdg-open with the user's real HOME/XDG_CONFIG_HOME so OAuth opens a tab in their existing browser
        # profile instead of launching a blank browser, while Wrangler remains isolated inside `home`.
        real_xdg_open = shutil.which("xdg-open")
        if real_xdg_open:
            real_home = os.environ.get("HOME") or str(Path.home())
            real_cfg = os.environ.get("XDG_CONFIG_HOME") or str(Path(real_home) / ".config")
            orig_path = env.get("PATH", "")
            bin_dir = home / ".bin"
            wrapper = bin_dir / "xdg-open"
            if not wrapper.exists():
                bin_dir.mkdir(parents=True, exist_ok=True)
                script = (
                    "#!/bin/sh\n"
                    f"export HOME={shlex.quote(real_home)}\n"
                    f"export XDG_CONFIG_HOME={shlex.quote(real_cfg)}\n"
                    f"export PATH={shlex.quote(orig_path)}\n"
                    f"exec {shlex.quote(real_xdg_open)} \"$@\"\n"
                )
                private(wrapper, script.encode("utf-8"), mode=0o700)
            env["PATH"] = str(bin_dir) + os.pathsep + orig_path
    env.update(
        {
            k: str(home)
            for k in (
                "HOME",
                "USERPROFILE",
                "APPDATA",
                "LOCALAPPDATA",
                "XDG_CONFIG_HOME",
                "XDG_CACHE_HOME",
                "TMPDIR",
                "TMP",
                "TEMP",
            )
        }
    )
    env.update(
        CLOUDFLARE_AUTH_USE_KEYRING="false",
        WRANGLER_SEND_METRICS="false",
        WRANGLER_LOG_PATH=str(home / "wrangler.log"),
        CI="1",
    )
    cmd = [str(binary), *args] if binary == cli_path else [str(binary), str(cli_path), *args]
    read_only = bool(args) and args[0] in ("whoami", "deployments")
    max_attempts = 3 if read_only else 1
    for attempt in range(max_attempts):
        proc = subprocess.Popen(
            cmd,
            cwd=cwd or home,
            env=env | (extra or {}),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            stdin=subprocess.DEVNULL,
            **_win_no_window_kwargs(),
        )
        with _ACTIVE_CLI_LOCK:
            _ACTIVE_CLI_PROCS.add(proc)
        try:
            stdout, stderr = proc.communicate(timeout=400)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise ValueError("Wrangler " + args[0] + " timed out. Retry with the same folder.")
        finally:
            with _ACTIVE_CLI_LOCK:
                _ACTIVE_CLI_PROCS.discard(proc)
        if not proc.returncode:
            return stdout
        err_text = (stderr or "") + "\n" + (stdout or "")
        transient = any(
            tok in err_text
            for tok in ("fetch request failed", "ENOTFOUND", "EAI_AGAIN", "ETIMEDOUT", "ECONNRESET")
        )
        if read_only and transient and attempt + 1 < max_attempts:
            time.sleep(1.5)
            continue
        raise ValueError(_format_cli_error(args[0], err_text))
    raise ValueError("Wrangler " + args[0] + " failed.")


def accounts() -> List[Tuple[str, str]]:
    entries = json.loads(cli(["whoami", "--json"]))["accounts"]
    return [
        (v["id"], v["name"])
        for v in entries
        if isinstance(v, dict) and v.get("id") and not is_protected_identity(str(v["id"]))
    ]


def connect(on_status: Optional[Callable[[str], None]] = None) -> List[Tuple[str, str]]:
    global PROFILE
    try:
        _wrangler_paths()
    except ValueError:
        if on_status is not None:
            on_status("preparing")
    ensure_wrangler_installed()
    if on_status is not None:
        on_status("waiting")
    if PROFILE:
        PROFILE.cleanup()
    PROFILE = tempfile.TemporaryDirectory(prefix="xyran-oauth-")
    cli(["login", "--browser=true", "--no-use-keyring"])
    return accounts()


def check_cloudflare_prerequisites(
    account_id: str,
    worker_name: Optional[str] = None,
    known_accounts: Optional[List[Tuple[str, str]]] = None,
) -> Dict[str, Any]:
    """Validate selected Cloudflare account and inspect optional name collision."""
    acct = owner_id(account_id, r"[0-9a-f]{32}")
    acct_map = dict(known_accounts if known_accounts is not None else accounts())
    if acct not in acct_map:
        raise ValueError("Selected Cloudflare account is not in the active OAuth session.")

    collision = False
    if worker_name:
        try:
            out = cli(["deployments", "list", "--name", worker_name, "--json"], extra={"CLOUDFLARE_ACCOUNT_ID": acct})
            if out.strip():
                parsed = json.loads(out)
                collision = bool(parsed)
        except Exception:
            # No existing deployment or endpoint unsupported offline
            collision = False

    return {
        "account_id": acct,
        "account_name": acct_map[acct],
        "collision": collision,
        "free_tier_notes": FREE_TIER_NOTES,
    }


def paper(path: Path) -> bool:
    info = compat_resolver.detect_paper_server_version(path)
    mc_ver = info.get("mc_version")
    return bool(info.get("has_paper_libs") and mc_ver and compat_catalog.is_known_mc_version(mc_ver))


def _artifact_cache_dir() -> Path:
    d = _user_runtime_dir() / "artifacts"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _resolve_verified_artifact_bytes(
    component: str,
    mc_version: str,
    progress: Optional[Callable[[str], None]] = None,
) -> Tuple[bytes, str]:
    """Load a verified component artifact from dist/, local cache, or release catalog."""
    art = compat_catalog.resolve_artifact_for_target(component, mc_version, dist_dir=ART)
    expected_sha = str(art.get("expected_sha256") or "").lower()
    art_name = str(art["artifact_filename"])
    local_path: Optional[Path] = art.get("path")

    if local_path is not None and local_path.is_file():
        blob = local_path.read_bytes()
        if expected_sha and digest(blob) != expected_sha:
            raise ValueError(f"Checksum mismatch in local artifact {art_name}.")
        # Refresh offline cache copy
        try:
            private(_artifact_cache_dir() / art_name, blob, mode=0o644)
        except Exception:
            pass
        return blob, art_name

    cached = _artifact_cache_dir() / art_name
    if cached.is_file() and not cached.is_symlink():
        blob = cached.read_bytes()
        if not expected_sha or digest(blob) == expected_sha:
            if progress:
                progress(f"Using cached {art_name}")
            return blob, art_name
        raise ValueError(f"Cached artifact {art_name} failed SHA-256 verification.")

    raise ValueError(
        f"Artifact {art_name} for Minecraft {mc_version} is not available locally or in verified cache."
    )


def detect_java_version() -> Tuple[Optional[int], str]:
    java_bin = shutil.which("java")
    if not java_bin:
        return None, "Not found on PATH"
    try:
        proc = subprocess.run(
            [java_bin, "-version"],
            capture_output=True,
            text=True,
            timeout=10,
            stdin=subprocess.DEVNULL,
            **_win_no_window_kwargs(),
        )
        out = (proc.stderr or proc.stdout or "").strip()
        first = out.splitlines()[0] if out else "Unknown"
        m = re.search(r'"(\d+)', first)
        major = int(m.group(1)) if m else None
        return major, first
    except Exception as exc:
        return None, f"Check failed ({type(exc).__name__})"


def detect_targets() -> Dict[str, Any]:
    """Discover safe local Paper servers and Fabric client instances across supported MC versions."""
    java_major, java_raw = detect_java_version()
    servers: List[Dict[str, Any]] = []
    clients: List[Dict[str, Any]] = []
    seen: set[Path] = set()

    home = Path.home()
    server_roots: List[Path] = [
        home / "Minecraft",
        home / "minecraft",
        home / "Servers",
        home / "Server",
        home / "server",
        home / "Games",
        home / "Desktop",
        home / "Documents",
        home / "Downloads",
        home / "OneDrive" / "Desktop",
        home / "OneDrive" / "Documents",
        home,
        Path.cwd(),
        ROOT,
    ]
    if os.name == "nt":
        for drv in ("C:/", "D:/", "E:/"):
            for sub in ("Minecraft", "Servers", "Paper", "MCServer"):
                server_roots.append(Path(drv) / sub)

    skip_names = {
        "backups", "cache", "libraries", "logs", "plugins", "versions",
        ".git", "node_modules", "venv", ".venv", "__pycache__", "build",
        "target", "dist", "android", "miniconda3", "anaconda3", "appdata",
        "library", "snap",
    }
    visited_dirs: set[Path] = set()
    for base in server_roots:
        if not base.is_dir() or base.is_symlink():
            continue
        max_depth = 3 if base in (home, Path.cwd(), ROOT) else 4
        candidates: List[Path] = []
        queue_dirs: List[Tuple[Path, int]] = [(base, 0)]
        while queue_dirs:
            cur, depth = queue_dirs.pop(0)
            try:
                res_cur = cur.resolve()
            except OSError:
                continue
            if res_cur in visited_dirs or is_protected_folder(res_cur):
                continue
            visited_dirs.add(res_cur)
            candidates.append(res_cur)
            if len(visited_dirs) > 2500 or depth >= max_depth:
                continue
            try:
                for child in res_cur.iterdir():
                    low = child.name.lower()
                    if (
                        child.is_dir()
                        and not child.is_symlink()
                        and not child.name.startswith(".")
                        and low not in skip_names
                        and not low.startswith("world")
                    ):
                        queue_dirs.append((child, depth + 1))
            except OSError:
                continue
        for resolved in candidates:
            if resolved in seen or is_protected_folder(resolved):
                continue
            has_paper_libs = (resolved / "libraries/io/papermc/paper/paper-api").is_dir()
            has_paper_jar = any(resolved.glob("paper*.jar"))
            if has_paper_libs or has_paper_jar:
                seen.add(resolved)
                srv_res = compat_resolver.resolve_server_target(resolved, java_major=java_major, dist_dir=ART)
                servers.append({
                    "path": str(resolved),
                    "mc_version": srv_res.get("detected_mc_version") or srv_res.get("mc_version"),
                    "supported": srv_res.get("supported", False),
                    **diagnose(str(resolved)),
                })

    client_roots: List[Path] = [
        home / ".minecraft",
        home / ".local/share/PrismLauncher/instances",
        home / ".var/app/com.mojang.Minecraft/.minecraft",
        home / ".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher/instances",
    ]
    if sys.platform == "darwin":
        client_roots.extend(
            [
                home / "Library/Application Support/minecraft",
                home / "Library/Application Support/PrismLauncher/instances",
            ]
        )
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            client_roots.extend([Path(appdata) / ".minecraft", Path(appdata) / "PrismLauncher/instances"])

    for root in client_roots:
        if not root.is_dir() or root.is_symlink():
            continue
        candidates = [root] if root.name in (".minecraft", "minecraft") else []
        if root.name == "instances":
            try:
                candidates.extend(c for c in root.iterdir() if c.is_dir() and not c.is_symlink())
            except OSError:
                pass
        for cand in candidates:
            try:
                resolved = cand.resolve()
            except OSError:
                continue
            if resolved in seen or is_protected_folder(resolved):
                continue
            info = compat_resolver.inspect_client_instance(resolved, java_major=java_major, dist_dir=ART)
            if info.get("launcher") != "unknown" and info.get("detected_mc_version"):
                seen.add(resolved)
                clients.append({
                    "path": str(resolved),
                    "launcher": info["launcher"],
                    "mc_version": info["detected_mc_version"],
                    "fabric_loader": info.get("fabric_loader"),
                    "supported": compat_catalog.is_known_mc_version(str(info["detected_mc_version"])),
                })

    return {
        "java_major": java_major,
        "java_version": java_raw,
        "java_ok": (java_major is not None and java_major >= 25),
        "supported_versions": compat_catalog.supported_mc_versions(),
        "servers": servers,
        "clients": clients,
    }


def diagnose(value: str) -> Dict[str, Any]:
    p = folder(value)
    plugins = p / "plugins"
    receipt_path = p / ".xyran/receipt.json"
    receipt_data: Optional[Dict[str, Any]] = None
    if receipt_path.is_file():
        try:
            receipt_data = json.loads(receipt_path.read_text(encoding="utf-8"))
        except Exception:
            receipt_data = None
    java_major, java_raw = detect_java_version()
    srv_res = compat_resolver.resolve_server_target(p, java_major=java_major, dist_dir=ART)
    mc_ver = srv_res.get("mc_version") or "Unknown"
    has_dsrv = bool(srv_res.get("discordsrv"))
    has_bridge = plugins.is_dir() and any(plugins.glob("*[Xx]yran*.jar"))
    via = srv_res.get("via") or {}
    via_desc = (
        "ViaVersion + ViaBackwards detected"
        if (via.get("viaversion") and via.get("viabackwards"))
        else ("ViaVersion detected (add ViaBackwards for older clients)" if via.get("viaversion") else "Not installed (native version only)")
    )
    paper_status = (
        f"Paper {mc_ver} detected"
        if srv_res.get("paper_ready") and srv_res.get("supported")
        else (f"Unsupported Paper {mc_ver}" if srv_res.get("paper_ready") else "Requires Attention")
    )
    return {
        "Detected server": paper_status,
        "Java": (
            f"Java {java_major} (Compatible)"
            if (java_major and srv_res.get("java_ok"))
            else (f"Java {java_major} (Need Java {srv_res.get('java_required')}+)" if java_major and srv_res.get("java_required") else java_raw)
        ),
        "DiscordSRV": "Detected" if has_dsrv else "Missing (1.30.5 bundled on install)",
        "XyranBridge": (
            f"Installed ({srv_res['artifact']['artifact_filename']})"
            if has_bridge and srv_res.get("artifact")
            else ("Compatible build available" if srv_res.get("artifact") and srv_res["artifact"].get("path") else "Not installed")
        ),
        "Cross-version support": via_desc,
        "Installation receipt": (
            f"Detected (v{receipt_data.get('version', '?')}, mc={receipt_data.get('mc_version', '?')}, stage={receipt_data.get('stage', '?')})"
            if receipt_data
            else "Missing"
        ),
        "Monitoring": (
            "Enabled"
            if (receipt_data and receipt_data.get("monitoring_enabled"))
            else "Disabled (opt-in)"
        ),
    }


def _read_wrangler_oauth_token() -> Optional[str]:
    if PROFILE is None:
        return None
    base = Path(PROFILE.name)
    for cfg in sorted(base.rglob("default.toml")):
        try:
            text = cfg.read_text(encoding="utf-8")
        except Exception:
            continue
        m = re.search(r'^\s*oauth_token\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
        if m:
            return m.group(1).strip()
    return None


def fetch_worker_settings(account_id: str, worker_name: str) -> Optional[Dict[str, Any]]:
    """Read deployed Worker plaintext vars and secret binding names via Cloudflare API."""
    if not re.fullmatch(r"[0-9a-f]{32}", str(account_id or "")) or not worker_name:
        return None
    token = _read_wrangler_oauth_token()
    if not token:
        return None
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/workers/scripts/{worker_name}/settings"
    try:
        res = request(url, "Bearer " + token)
    except Exception:
        return None
    result = res.get("result") if isinstance(res, dict) else None
    if not isinstance(result, dict):
        return None
    vars_map: Dict[str, str] = {}
    secrets_list: List[str] = []
    for binding in result.get("bindings") or []:
        if not isinstance(binding, dict):
            continue
        b_type = str(binding.get("type") or "")
        b_name = str(binding.get("name") or "")
        if not b_name:
            continue
        if b_type == "plain_text" and "text" in binding:
            vars_map[b_name] = str(binding["text"])
        elif b_type in ("secret_text", "secret_key"):
            secrets_list.append(b_name)
    return {"vars": vars_map, "secrets": secrets_list}


def _read_local_discordsrv_config(root: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    cfg_path = member(root, "plugins/DiscordSRV/config.yml")
    if not cfg_path.is_file():
        return out
    try:
        data = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        return out
    if not isinstance(data, dict):
        return out
    bot_tok = str(data.get("BotToken") or "").strip()
    if bot_tok and bot_tok != "BOTTOKEN":
        out["relay_token"] = bot_tok
    chans = data.get("Channels")
    if isinstance(chans, dict):
        glob = str(chans.get("global") or "").strip()
        if re.fullmatch(r"[1-9][0-9]{16,19}", glob):
            out["channel"] = glob
    return out


def _read_saved_config_snapshot(root: Path) -> Dict[str, Any]:
    cfg_path = member(root, ".xyran/config.json")
    if not cfg_path.is_file():
        return {}
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_config_snapshot(
    root: Path,
    account_id: str,
    opts: Dict[str, Any],
    ai_id: str,
    relay_id: str,
    saved_secrets: List[str],
) -> None:
    """Persist non-secret setup options (0600) so future Repair skips already-configured steps."""
    ai_plan = str(opts.get("ai_plan") or "").strip()
    if not ai_plan:
        has_ai_secret = any(s in saved_secrets for s in ("GEMINI_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"))
        ai_plan = "custom" if has_ai_secret else "free"
    snap = {
        "account": account_id,
        "owner": str(opts.get("owner") or "").strip(),
        "guild": str(opts.get("guild") or "").strip(),
        "channel": str(opts.get("channel") or "").strip(),
        "ai_bot_id": ai_id,
        "relay_bot_id": relay_id,
        "display_name": str(opts.get("display_name") or "Xyran").strip() or "Xyran",
        "trigger": str(opts.get("trigger") or "xyran").strip().lower() or "xyran",
        "language_mode": str(opts.get("language_mode") or "auto").strip().lower() or "auto",
        "personality_note": str(opts.get("personality_note") or "").strip(),
        "model": str(opts.get("model") or SUPPORTED_MODELS[0]).strip(),
        "ai_plan": ai_plan,
        "ai_providers": str(opts.get("ai_providers") or "gemini,openai,openrouter").strip(),
        "gemini_model": str(opts.get("gemini_model") or "").strip(),
        "openai_model": str(opts.get("openai_model") or "").strip(),
        "openrouter_model": str(opts.get("openrouter_model") or "").strip(),
        "vision_enabled": "false" if str(opts.get("vision_enabled", "true")).lower() == "false" else "true",
        "daily": str(opts.get("daily") or "200").strip(),
        "budget": str(opts.get("budget") or "7800").strip(),
        "days": str(opts.get("days") or "7").strip(),
        "output": str(opts.get("output") or "128").strip(),
        "context": str(opts.get("context") or "3000").strip(),
        "saved_secrets": sorted(set(saved_secrets)),
    }
    private(member(root, ".xyran/config.json"), json.dumps(snap, indent=2).encode("utf-8"), mode=0o600)


def load_existing_install_config(value: str, check_network: bool = True) -> Dict[str, Any]:
    """Load installed Xyran config from disk, DiscordSRV config, and active Cloudflare Worker."""
    root = folder(value)
    receipt_path = member(root, ".xyran/receipt.json")
    receipt_data: Dict[str, Any] = {}
    if receipt_path.is_file():
        try:
            loaded = json.loads(receipt_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                receipt_data = loaded
        except Exception:
            receipt_data = {}

    has_receipt = bool(receipt_data.get("install_id"))
    saved_cfg = _read_saved_config_snapshot(root)
    dsrv_cfg = _read_local_discordsrv_config(root)

    keys_ok = True
    bridge_key = ""
    for kname in ("plugins/XyranBridge/bridge.key", "plugins/XyranBridge/vision.key"):
        kf = member(root, kname)
        if not kf.is_file():
            keys_ok = False
            continue
        val = kf.read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", val):
            keys_ok = False
        elif kname.endswith("bridge.key"):
            bridge_key = val

    plugins = member(root, "plugins")
    has_bridge = plugins.is_dir() and any(plugins.glob("*[Xx]yran*.jar"))
    has_dsrv = plugins.is_dir() and any(plugins.glob("DiscordSRV*.jar"))

    values: Dict[str, Any] = {
        "account": str(receipt_data.get("account") or saved_cfg.get("account") or ""),
        "relay_token": str(dsrv_cfg.get("relay_token") or ""),
        "channel": str(dsrv_cfg.get("channel") or saved_cfg.get("channel") or ""),
        "guild": str(saved_cfg.get("guild") or ""),
        "owner": str(saved_cfg.get("owner") or ""),
        "ai_bot_id": str(saved_cfg.get("ai_bot_id") or ""),
        "relay_bot_id": str(saved_cfg.get("relay_bot_id") or ""),
        "display_name": str(saved_cfg.get("display_name") or "Xyran"),
        "trigger": str(saved_cfg.get("trigger") or "xyran"),
        "language_mode": str(saved_cfg.get("language_mode") or "auto"),
        "personality_note": str(saved_cfg.get("personality_note") or ""),
        "model": str(saved_cfg.get("model") or SUPPORTED_MODELS[0]),
        "ai_plan": str(saved_cfg.get("ai_plan") or "free"),
        "ai_providers": str(saved_cfg.get("ai_providers") or "gemini,openai,openrouter"),
        "gemini_model": str(saved_cfg.get("gemini_model") or "gemini-2.5-flash"),
        "openai_model": str(saved_cfg.get("openai_model") or "gpt-4o-mini"),
        "openrouter_model": str(saved_cfg.get("openrouter_model") or "openrouter/free"),
        "vision_enabled": str(saved_cfg.get("vision_enabled") or "true"),
        "daily": str(saved_cfg.get("daily") or "200"),
        "budget": str(saved_cfg.get("budget") or "7800"),
        "days": str(saved_cfg.get("days") or "7"),
        "output": str(saved_cfg.get("output") or "128"),
        "context": str(saved_cfg.get("context") or "3000"),
    }
    saved_secrets: set[str] = set(saved_cfg.get("saved_secrets") or [])

    if check_network and values["relay_token"] and values["channel"] and (not values["guild"] or not values["relay_bot_id"]):
        try:
            if not values["guild"]:
                ch = request("https://discord.com/api/v10/channels/" + values["channel"], "Bot " + values["relay_token"])
                if isinstance(ch, dict) and ch.get("guild_id"):
                    values["guild"] = str(ch["guild_id"])
            if not values["relay_bot_id"]:
                rb = request("https://discord.com/api/v10/users/@me", "Bot " + values["relay_token"])
                if isinstance(rb, dict) and rb.get("id"):
                    values["relay_bot_id"] = str(rb["id"])
        except Exception:
            pass

    cf_connected = PROFILE is not None
    if check_network and cf_connected and values["account"] and receipt_data.get("worker_name"):
        wf = fetch_worker_settings(values["account"], str(receipt_data["worker_name"]))
        if isinstance(wf, dict):
            wvars = wf.get("vars") or {}
            wsecs = wf.get("secrets") or []
            saved_secrets.update(wsecs)
            var_map = {
                "BOT_ID": "ai_bot_id",
                "BRIDGE": "relay_bot_id",
                "OWNER_ID": "owner",
                "GUILD": "guild",
                "CHANNEL": "channel",
                "DISPLAY_NAME": "display_name",
                "TRIGGER": "trigger",
                "LANGUAGE_MODE": "language_mode",
                "PERSONALITY_NOTE": "personality_note",
                "MODEL": "model",
                "AI_PROVIDERS": "ai_providers",
                "GEMINI_MODEL": "gemini_model",
                "OPENAI_MODEL": "openai_model",
                "OPENROUTER_MODEL": "openrouter_model",
                "VISION_ENABLED": "vision_enabled",
                "DAILY": "daily",
                "BUDGET": "budget",
                "DAYS": "days",
                "OUTPUT": "output",
                "CONTEXT": "context",
            }
            for src_key, dst_key in var_map.items():
                if wvars.get(src_key):
                    values[dst_key] = str(wvars[src_key])
            if any(k in saved_secrets for k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY")):
                values["ai_plan"] = "custom"

    worker_live: Optional[bool] = None
    discord_live: Optional[bool] = None
    discord_fatal: Optional[int] = None
    endpoint = str(receipt_data.get("endpoint") or "")
    if check_network and endpoint and bridge_key and receipt_data.get("install_id"):
        try:
            ver = request(
                origin(endpoint, str(receipt_data["install_id"])) + "/community/v1/verify",
                "Bearer " + bridge_key,
            )
            worker_live = ver.get("install_id") == receipt_data["install_id"]
            discord_live = bool(ver.get("discord"))
            if ver.get("discord_fatal") is not None:
                discord_fatal = int(ver["discord_fatal"])
        except Exception:
            worker_live = False

    missing: List[str] = []
    if not has_receipt:
        missing.append("receipt")
    if not values["relay_token"]:
        missing.append("relay_token")
    if not values["channel"]:
        missing.append("channel")
    if not values["guild"]:
        missing.append("guild")
    if not values["owner"]:
        missing.append("owner")
    if not values["ai_bot_id"]:
        missing.append("ai_bot_id")

    return {
        "has_receipt": has_receipt,
        "paper_ok": paper(root),
        "keys_ok": keys_ok,
        "has_bridge": has_bridge,
        "has_dsrv": has_dsrv,
        "has_relay_config": bool(values["relay_token"] and values["channel"]),
        "has_discord_secret": (
            "DISCORD_TOKEN" in saved_secrets
            or bool(endpoint and receipt_data.get("stage") in ("deployed", "installed"))
        ),
        "saved_secrets": sorted(saved_secrets),
        "receipt": receipt_data,
        "cloudflare_connected": cf_connected,
        "worker_live": worker_live,
        "discord_live": discord_live,
        "discord_fatal": discord_fatal,
        "endpoint": endpoint,
        "values": values,
        "missing": missing,
        "can_quick_repair": bool(has_receipt and not missing),
    }


def client(value: str, mc_version: Optional[str] = None) -> Dict[str, str]:
    root = folder(value)
    java_major, _ = detect_java_version()
    info = compat_resolver.inspect_client_instance(
        root,
        manual_mc_version=mc_version,
        java_major=java_major,
        dist_dir=ART,
    )
    if not info.get("fabric_ok"):
        raise ValueError(info.get("reason") or f"Select a valid Fabric instance (detected: {info.get('detected_mc_version') or 'none'}).")
    if not info.get("fapi_ok"):
        raise ValueError(info.get("reason") or f"Install Fabric API for {info['mc_version']} in this instance.")
    if not info.get("conflict_ok"):
        raise ValueError(info.get("reason") or "Conflicting mods found in mods/. Review before installing.")
    if not info.get("java_ok"):
        raise ValueError(info.get("reason") or f"Java {info.get('java_required')}+ required for Minecraft {info['mc_version']}.")

    target_mc = str(info["mc_version"])
    mods_dir = Path(str(info["mods_dir"]))
    mods_rel = mods_dir.relative_to(root)
    dest = member(root, str(mods_rel / "XyranSharing.jar"))
    other_xyran = [f for f in mods_dir.glob("*[Xx]yran*.jar") if f != dest]
    if other_xyran:
        raise ValueError("Another Sharing mod is installed. Review the existing mod first.")

    data, art_name = _resolve_verified_artifact_bytes("sharing", target_mc)
    mods_dir.mkdir(parents=True, exist_ok=True)
    backup_id = _write_backup(root, {str(mods_rel / "XyranSharing.jar"): data})
    try:
        private(dest, data, mode=0o644)
    except BaseException:
        _restore_backup(root, backup_id)
        raise

    receipt_file = member(root, ".xyran/client-receipt.json")
    client_receipt = {
        "edition": "community",
        "component": "sharing",
        "mc_version": target_mc,
        "artifact": art_name,
        "sha256": digest(data),
        "version": VERSION,
        "protocol": PROTOCOL,
        "backup_id": backup_id,
        "destination": str(dest),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    private(receipt_file, json.dumps(client_receipt, indent=2).encode("utf-8"), mode=0o600)
    return {
        "Fabric client": "Installed",
        "Minecraft": target_mc,
        "Artifact": art_name,
        "Destination": str(dest),
        "Vision": "Awaiting game restart and player consent (/xyran vision, then !vision yes)",
    }


def _download_json_https(url: str) -> Any:
    if not url.startswith("https://"):
        raise ValueError("Only HTTPS URLs are permitted.")
    req = Request(url, headers={"User-Agent": f"XyranCommunity/{VERSION}", "Accept": "application/json"})
    with build_opener(NoRedirect()).open(req, timeout=20) as resp:
        return json.loads(resp.read(2_000_000).decode("utf-8"))


def create_isolated_client_gamedir(value: str, mc_version: str) -> Path:
    """Create a separate gameDir inside an official .minecraft root to isolate mod versions."""
    root = folder(value)
    compat_catalog.get_target_spec(mc_version)
    iso = member(root, f"xyran-profiles/{mc_version}")
    iso.mkdir(parents=True, exist_ok=True)
    (iso / "mods").mkdir(parents=True, exist_ok=True)
    return iso


def install_fabric_loader_official(value: str, mc_version: Optional[str] = None) -> str:
    """Install Fabric Loader profile for an exact Minecraft version into an official .minecraft directory."""
    root = folder(value)
    if (root / "mmc-pack.json").is_file():
        raise ValueError("Use PrismLauncher's Version settings to change Fabric Loader for Prism instances.")
    if not ((root / "launcher_profiles.json").is_file() or (root / "versions").is_dir()):
        raise ValueError("Select your official .minecraft folder (must contain launcher_profiles.json or versions/).")

    target_mc = (mc_version or "").strip() or "26.3"
    compat_catalog.get_target_spec(target_mc)

    loaders = _download_json_https(f"https://meta.fabricmc.net/v2/versions/loader/{target_mc}")
    if not isinstance(loaders, list) or not loaders:
        raise ValueError(f"No Fabric Loader builds found for Minecraft {target_mc}.")
    chosen = next((item for item in loaders if item.get("loader", {}).get("stable")), loaders[0])
    loader_ver = str(chosen["loader"]["version"])
    if not re.fullmatch(r"[0-9A-Za-z.+-]{3,40}", loader_ver):
        raise ValueError("Invalid Fabric Loader version identifier.")

    profile_url = f"https://meta.fabricmc.net/v2/versions/loader/{target_mc}/{loader_ver}/profile/json"
    profile_obj = _download_json_https(profile_url)
    profile_id = str(profile_obj.get("id") or f"fabric-loader-{loader_ver}-{target_mc}")
    if not re.fullmatch(r"[0-9A-Za-z._+-]{4,80}", profile_id):
        raise ValueError("Unexpected Fabric profile identifier.")

    prof_dir = member(root, f"versions/{profile_id}")
    prof_dir.mkdir(parents=True, exist_ok=True)
    private(member(root, f"versions/{profile_id}/{profile_id}.json"), json.dumps(profile_obj, indent=2).encode("utf-8"), mode=0o644)
    member(root, "mods").mkdir(parents=True, exist_ok=True)
    return profile_id


def install_fabric_api(value: str, mc_version: Optional[str] = None) -> Dict[str, str]:
    """Download and SHA-512 verify official Fabric API for the instance's Minecraft version."""
    root = folder(value)
    info = compat_resolver.inspect_client_instance(root, manual_mc_version=mc_version, dist_dir=ART)
    target_mc = (mc_version or "").strip() or info.get("detected_mc_version") or "26.3"
    compat_catalog.get_target_spec(target_mc)

    meta = member(root, "mmc-pack.json")
    if meta.is_file():
        game = next((root / d for d in ("minecraft", ".minecraft") if (root / d).is_dir()), None)
        if game is None:
            game = member(root, "minecraft")
            game.mkdir(parents=True, exist_ok=True)
        mods = member(root, str(game.relative_to(root) / "mods"))
    else:
        mods = member(root, "mods")
    mods.mkdir(parents=True, exist_ok=True)

    existing = list(mods.glob(f"fabric-api-*+{target_mc}.jar"))
    if existing:
        return {"status": "Already installed", "file": str(existing[0]), "version": existing[0].name, "mc_version": target_mc}

    import urllib.parse
    qs = urllib.parse.urlencode({"game_versions": json.dumps([target_mc]), "loaders": json.dumps(["fabric"])})
    versions = _download_json_https(f"https://api.modrinth.com/v2/project/P7dR8mSH/version?{qs}")
    if not isinstance(versions, list) or not versions:
        raise ValueError(f"No Fabric API {target_mc} release returned by Modrinth.")

    selected_file: Optional[Dict[str, Any]] = None
    selected_ver = str(versions[0].get("version_number", target_mc))
    for ver in versions:
        files = ver.get("files") or []
        prim = next((f for f in files if f.get("primary")), files[0] if files else None)
        if prim and str(prim.get("filename", "")).endswith(".jar"):
            selected_file = prim
            selected_ver = str(ver.get("version_number", selected_ver))
            break
    if not selected_file:
        raise ValueError("No downloadable Fabric API JAR found in Modrinth response.")

    dl_url = str(selected_file.get("url", ""))
    filename = Path(str(selected_file.get("filename", ""))).name
    expected_sha512 = str((selected_file.get("hashes") or {}).get("sha512", "")).lower()
    if not dl_url.startswith("https://cdn.modrinth.com/") or not re.fullmatch(r"[A-Za-z0-9._+-]+\.jar", filename):
        raise ValueError("Unexpected Modrinth Fabric API download URL or filename.")
    if not re.fullmatch(r"[0-9a-f]{128}", expected_sha512):
        raise ValueError("Missing SHA-512 checksum for Fabric API artifact.")

    req = Request(dl_url, headers={"User-Agent": f"XyranCommunity/{VERSION}"})
    with build_opener(NoRedirect()).open(req, timeout=45) as resp:
        blob = resp.read(25_000_000)
    actual_sha512 = hashlib.sha512(blob).hexdigest().lower()
    if actual_sha512 != expected_sha512:
        raise ValueError("Fabric API SHA-512 verification failed.")

    dest = member(root, str(mods.relative_to(root) / filename))
    private(dest, blob, mode=0o644)
    return {"status": "Installed", "file": str(dest), "version": selected_ver, "mc_version": target_mc}


def setup_paper_server(value: str, accept_eula: bool = False, mc_version: str = "26.3") -> Dict[str, str]:
    """Download Paper for the exact selected version if missing, write EULA, and boot once to generate libraries/."""
    import time

    root = folder(value)
    target_mc = (mc_version or "26.3").strip()
    spec = compat_catalog.get_target_spec(target_mc)
    min_java = int(spec.server["java_min"])

    detected = compat_resolver.detect_paper_server_version(root)
    if detected.get("has_paper_libs"):
        det_ver = str(detected.get("mc_version") or "")
        if det_ver and det_ver != target_mc:
            raise ValueError(
                f"Existing Paper {det_ver} server detected. Never silently upgrade/downgrade to {target_mc}."
            )
        return {f"Paper {target_mc}": "Already initialized", "mc_version": target_mc, "path": str(root)}

    java_major, java_raw = detect_java_version()
    if java_major is None or java_major < min_java:
        raise ValueError(f"Java {min_java}+ is required to run Paper {target_mc} (found: {java_raw}).")
    if not accept_eula:
        raise ValueError("Mojang Minecraft EULA acceptance is required before initializing a Paper server.")

    root.mkdir(parents=True, exist_ok=True)
    jars = [j for j in sorted(root.glob("paper*.jar")) if not j.is_symlink() and j.is_file()]
    if jars:
        jar_path = jars[0]
    else:
        builds = _download_json_https(f"https://fill.papermc.io/v3/projects/paper/versions/{target_mc}/builds")
        if not isinstance(builds, list) or not builds:
            raise ValueError(f"No Paper {target_mc} builds returned by PaperMC API.")
        chosen = next((b for b in builds if b.get("channel") == "STABLE"), builds[0])
        dl = ((chosen.get("downloads") or {}).get("server:default")) or {}
        dl_url = str(dl.get("url", ""))
        expected_sha256 = str(((dl.get("checksums") or {}).get("sha256")) or "").lower()
        if not dl_url.startswith("https://fill-data.papermc.io/") or not re.fullmatch(r"[0-9a-f]{64}", expected_sha256):
            raise ValueError("Unexpected PaperMC download metadata.")
        req = Request(dl_url, headers={"User-Agent": f"XyranCommunity/{VERSION}"})
        with build_opener(NoRedirect()).open(req, timeout=90) as resp:
            blob = resp.read(120_000_000)
        if digest(blob) != expected_sha256:
            raise ValueError(f"Paper {target_mc} SHA-256 verification failed.")
        jar_path = member(root, f"paper-{target_mc}.jar")
        private(jar_path, blob, mode=0o644)

    eula_file = member(root, "eula.txt")
    private(eula_file, b"eula=true\n", mode=0o644)

    java_bin = shutil.which("java")
    assert java_bin
    proc = subprocess.Popen(
        [java_bin, "-Xms256M", "-Xmx1024M", "-jar", jar_path.name, "--nogui"],
        cwd=root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        **_win_no_window_kwargs(),
    )
    deadline = time.time() + 150
    done = False
    assert proc.stdout is not None and proc.stdin is not None
    while time.time() < deadline:
        line = proc.stdout.readline()
        if not line:
            if proc.poll() is not None:
                break
            time.sleep(0.05)
            continue
        if "Done (" in line:
            done = True
            proc.stdin.write("stop\n")
            proc.stdin.flush()
            break
    if not done and proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=30)
    if not paper(root):
        raise ValueError(f"Paper {target_mc} exited without generating libraries/. Check Java version and folder permissions.")
    return {f"Paper {target_mc}": "Initialized", "mc_version": target_mc, "jar": str(jar_path), "path": str(root)}


def _bounded_int(value: Any, default: int, lo: int, hi: int, label: str) -> int:
    if value is None or str(value).strip() == "":
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be an integer.") from exc
    if not (lo <= parsed <= hi):
        raise ValueError(f"{label} must be between {lo} and {hi}.")
    return parsed


def config(state: Dict[str, Any], options: Dict[str, Any], ai: str, relay: str) -> Dict[str, Any]:
    variables = json.loads((ROOT / "deployment/preset.json").read_text(encoding="utf-8"))

    trigger = str(options.get("trigger") or variables.get("TRIGGER", "xyran")).strip().lower()
    if trigger not in ("xyran", "ai"):
        raise ValueError("Trigger must be 'xyran' or 'ai'.")

    model = str(options.get("model") or variables.get("MODEL", SUPPORTED_MODELS[0])).strip()
    if model not in SUPPORTED_MODELS:
        raise ValueError("Unsupported Workers AI fallback model.")

    raw_providers = str(
        options.get("ai_providers") or variables.get("AI_PROVIDERS", "gemini,openai,openrouter")
    )
    providers = [
        p.strip().lower()
        for p in raw_providers.split(",")
        if p.strip().lower() in SUPPORTED_PROVIDERS
    ]
    if not providers:
        providers = list(SUPPORTED_PROVIDERS)
    ai_providers = ",".join(dict.fromkeys(providers))

    variables.update(
        ACTIVE="true",
        GENERATION=str(state.get("generation") or variables.get("GENERATION", "1")),
        INSTALL_ID=state["install_id"],
        BOT_ID=ai,
        BRIDGE=relay,
        OWNER_ID=options["owner"],
        GUILD=options["guild"],
        CHANNEL=options["channel"],
        TRIGGER=trigger,
        MODEL=model,
        AI_PROVIDERS=ai_providers,
        OUTPUT=_bounded_int(options.get("output"), int(variables["OUTPUT"]), 32, 256, "OUTPUT"),
        CONTEXT=_bounded_int(options.get("context"), int(variables["CONTEXT"]), 512, 4096, "CONTEXT"),
        DAYS=_bounded_int(options.get("days"), int(variables["DAYS"]), 1, 30, "DAYS"),
        DAILY=_bounded_int(options.get("daily"), int(variables["DAILY"]), 1, 200, "DAILY"),
        BUDGET=_bounded_int(options.get("budget"), int(variables["BUDGET"]), 100, 7900, "BUDGET"),
    )

    for field_opt, var_name in (
        ("gemini_model", "GEMINI_MODEL"),
        ("openai_model", "OPENAI_MODEL"),
        ("openrouter_model", "OPENROUTER_MODEL"),
    ):
        val = str(options.get(field_opt) or "").strip()
        if val:
            if not re.fullmatch(r"[A-Za-z0-9._:/-]{2,80}", val):
                raise ValueError(f"Invalid {var_name} identifier.")
            variables[var_name] = val

    display_name = str(options.get("display_name") or "").strip()
    if display_name:
        if not re.fullmatch(r"[A-Za-z0-9 _-]{1,32}", display_name):
            raise ValueError("Display name must be 1-32 alphanumeric characters.")
        variables["DISPLAY_NAME"] = display_name

    lang_mode = str(options.get("language_mode") or "auto").strip().lower()
    if lang_mode not in ("auto", "hinglish", "english"):
        raise ValueError("Language mode must be auto, hinglish, or english.")
    if lang_mode != "auto":
        variables["LANGUAGE_MODE"] = lang_mode

    personality_note = str(options.get("personality_note") or "").strip()
    if personality_note:
        if len(personality_note) > 240 or "\n" in personality_note or "\r" in personality_note:
            raise ValueError("Personality note must be a single line under 240 characters.")
        variables["PERSONALITY_NOTE"] = personality_note

    if str(options.get("vision_enabled", "true")).lower() == "false":
        variables["VISION_ENABLED"] = "false"
    else:
        variables["VISION_ENABLED"] = "true"

    return dict(
        name="xyran-" + state["install_id"],
        account_id=state["account"],
        main="worker.mjs",
        compatibility_date="2026-06-01",
        workers_dev=True,
        preview_urls=False,
        observability={"enabled": False},
        vars=variables,
        triggers={"crons": ["* * * * *"]},
        ai={"binding": "AI"},
        durable_objects={"bindings": [{"name": "SMP", "class_name": "Xyran"}]},
        migrations=[{"tag": "v1", "new_sqlite_classes": ["Xyran"]}],
    )


def origin(value: str, installation: str) -> str:
    if not re.fullmatch(r"https://xyran-" + installation + r"[.][a-z0-9-]+[.]workers[.]dev", value):
        raise ValueError("Deployment URL and installation identity differ.")
    return value


def deploy(state: Dict[str, Any], cfg: Dict[str, Any], credentials: Dict[str, str]) -> str:
    if PROFILE is None:
        raise ValueError("Connect Cloudflare first.")
    with tempfile.TemporaryDirectory(dir=PROFILE.name) as tmp_dir:
        tmp = Path(tmp_dir)
        private(tmp / "settings.json", json.dumps(cfg).encode("utf-8"))
        private(tmp / "values.json", json.dumps(credentials).encode("utf-8"))
        shutil.copyfile(ART / "worker.mjs", tmp / "worker.mjs")
        report = tmp / "result.jsonl"
        cli(
            [
                "deploy",
                "--config",
                "settings.json",
                "--no-autoconfig",
                "--no-bundle",
                "--secrets-file",
                "values.json",
            ],
            tmp,
            {"WRANGLER_OUTPUT_FILE_PATH": str(report)},
        )
        for line in report.read_text(encoding="utf-8").splitlines():
            result = json.loads(line)
            if result.get("type") == "deploy" and result.get("worker_name") == cfg["name"]:
                for target in result.get("targets", []):
                    if isinstance(target, str) and target.endswith(".workers.dev"):
                        return origin("https://" + target.removeprefix("https://"), state["install_id"])
        raise ValueError(
            "Deployment finished without a matching workers.dev result. Review it in your own Cloudflare dashboard."
        )


def relay_files(path: Path, opts: Dict[str, Any], export: bool) -> Dict[str, bytes]:
    expected = ROOT / ".build/upstream/discordsrv.jar"
    if not expected.is_file():
        for base in (BUNDLE, Path.cwd(), Path.cwd().parent):
            cand_up = base / ".build/upstream/discordsrv.jar"
            if cand_up.is_file():
                expected = cand_up
                break
    for rt in _runtime_candidates():
        cand = rt / DISCORD_JAR
        if cand.is_file():
            expected = cand
            break
    candidates = list(member(path, "plugins").glob("*[Dd]iscord[Ss][Rr][Vv]*.jar")) if not export else []
    if len(candidates) > 1:
        raise ValueError("Multiple DiscordSRV plugins detected.")
    jar = candidates[0] if candidates else expected
    if not candidates and (jar.is_symlink() or not jar.is_file() or digest(jar.read_bytes()) != DISCORD_HASH):
        # Auto-download official DiscordSRV 1.30.5 with strict SHA-256 verification
        rt_jar = _user_runtime_dir() / DISCORD_JAR
        if not rt_jar.is_file() or digest(rt_jar.read_bytes()) != DISCORD_HASH:
            req = Request(DISCORD_URL, headers={"User-Agent": f"XyranCommunity/{VERSION}"})
            with urlopen(req, timeout=60) as resp:  # GitHub releases redirect to release-assets S3/CDN
                final_url = resp.geturl()
                if not str(final_url).startswith("https://"):
                    raise ValueError("Official DiscordSRV download must stay over HTTPS.")
                blob = resp.read(60_000_000)
            if digest(blob) != DISCORD_HASH:
                raise ValueError("Downloaded DiscordSRV 1.30.5 SHA-256 mismatch.")
            rt_jar.parent.mkdir(parents=True, exist_ok=True)
            private(rt_jar, blob, mode=0o644)
        jar = rt_jar
    if jar.is_symlink() or not jar.is_file() or digest(jar.read_bytes()) != DISCORD_HASH:
        raise ValueError("DiscordSRV 1.30.5 official build required.")
    out: Dict[str, bytes] = {} if candidates else {"plugins/" + DISCORD_JAR: jar.read_bytes()}
    with zipfile.ZipFile(jar) as z:
        for part in ("config", "messages"):
            name = "plugins/DiscordSRV/" + part + ".yml"
            file = member(path, name)
            loaded = yaml.safe_load(file.read_bytes() if file.exists() else z.read(part + "/en.yml"))
            obj = loaded if isinstance(loaded, dict) else {}
            if part == "config":
                existing_channels = obj.get("Channels")
                merged_channels = (
                    {k: v for k, v in existing_channels.items() if k != "global"}
                    if isinstance(existing_channels, dict)
                    else {}
                )
                obj.update(
                    BotToken=opts["relay_token"],
                    Channels={"global": opts["channel"], **merged_channels},
                    DiscordChatChannelMinecraftToDiscord=True,
                    DiscordChatChannelDiscordToMinecraft=True,
                    DiscordChatChannelBlockBots=False,
                    DiscordChatChannelConsoleCommandEnabled=False,
                    Experiment_WebhookChatMessageDelivery=False,
                )
            else:
                for k in (
                    "MinecraftChatToDiscordMessageFormat",
                    "MinecraftChatToDiscordMessageFormatNoPrimaryGroup",
                ):
                    obj[k] = "%username% » %message%"
            out[name] = yaml.safe_dump(obj, allow_unicode=True, sort_keys=False).encode("utf-8")
    return out


def _write_backup(root: Path, files: Dict[str, bytes]) -> str:
    backup_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
    backup = member(root, ".xyran/backups/" + backup_id)
    meta: Dict[str, Any] = {"backup_id": backup_id, "files": {}}
    for name in files:
        f = member(root, name)
        if f.exists():
            private(backup / "files" / name, f.read_bytes(), mode=0o600)
            meta["files"][name] = {"existed": True}
        else:
            meta["files"][name] = {"existed": False}
    private(backup / "metadata.json", json.dumps(meta, indent=2).encode("utf-8"), mode=0o600)
    return backup_id


def _restore_backup(root: Path, backup_id: str) -> None:
    backup = member(root, ".xyran/backups/" + backup_id)
    meta_file = member(root, f".xyran/backups/{backup_id}/metadata.json")
    if not meta_file.is_file():
        raise ValueError("Backup metadata not found for rollback.")
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    for name, info in reversed(list(meta.get("files", {}).items())):
        target = member(root, name)
        if info.get("existed"):
            src = member(root, f".xyran/backups/{backup_id}/files/{name}")
            if src.is_file():
                mode = 0o644 if name.endswith(".jar") else 0o600
                private(target, src.read_bytes(), mode=mode)
        else:
            target.unlink(missing_ok=True)


def rollback(value: str) -> Dict[str, str]:
    """Restore backed-up plugins and configuration for an installation folder."""
    root = folder(value)
    with install_lock(root):
        receipt_file = member(root, ".xyran/receipt.json")
        if not receipt_file.is_file():
            raise ValueError("No installation receipt found in this folder.")
        state = json.loads(receipt_file.read_text(encoding="utf-8"))
        backup_id = state.get("backup_id")
        if not backup_id:
            backups_dir = member(root, ".xyran/backups")
            if not backups_dir.is_dir():
                raise ValueError("No backups available to roll back.")
            candidates = sorted(p.name for p in backups_dir.iterdir() if p.is_dir())
            if not candidates:
                raise ValueError("No backups available to roll back.")
            backup_id = candidates[-1]
        _restore_backup(root, backup_id)
        state["stage"] = "rolled_back"
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        private(receipt_file, json.dumps(state, indent=2).encode("utf-8"), mode=0o600)
        return {"Rollback": "Completed", "Backup ID": backup_id, "Worker": "Preserved"}


def uninstall(value: str, delete_worker: bool = False) -> Dict[str, str]:
    """Remove Xyran AI from a server folder while preserving worlds and unrelated plugins."""
    root = folder(value)
    with install_lock(root):
        receipt_file = member(root, ".xyran/receipt.json")
        state: Dict[str, Any] = {}
        if receipt_file.is_file():
            state = json.loads(receipt_file.read_text(encoding="utf-8"))
        worker_status = "Preserved"
        if delete_worker and state.get("install_id") and state.get("account"):
            if PROFILE is None:
                raise ValueError("Connect Cloudflare first to delete the Worker deployment.")
            acct = owner_id(state["account"], r"[0-9a-f]{32}")
            worker_name = "xyran-" + state["install_id"]
            cli(["delete", "--name", worker_name, "--force"], extra={"CLOUDFLARE_ACCOUNT_ID": acct})
            worker_status = "Deleted"

        bridge_jar = member(root, "plugins/XyranBridge.jar")
        bridge_jar.unlink(missing_ok=True)
        bridge_dir = member(root, "plugins/XyranBridge")
        if bridge_dir.is_dir():
            shutil.rmtree(bridge_dir)
        # Restore DiscordSRV backup if one existed prior to Xyran install
        if state.get("backup_id"):
            meta_file = member(root, f".xyran/backups/{state['backup_id']}/metadata.json")
            if meta_file.is_file():
                meta = json.loads(meta_file.read_text(encoding="utf-8"))
                for name, info in meta.get("files", {}).items():
                    if name.startswith("plugins/DiscordSRV/") and info.get("existed"):
                        src = member(root, f".xyran/backups/{state['backup_id']}/files/{name}")
                        if src.is_file():
                            private(member(root, name), src.read_bytes(), mode=0o600)
        xyran_dir = member(root, ".xyran")
        if xyran_dir.is_dir():
            shutil.rmtree(xyran_dir)
        return {
            "XyranBridge": "Removed",
            "Worlds & Server Data": "Untouched",
            "Worker": worker_status,
        }


def issue_pairing_receipt(value: str, alias: str) -> Dict[str, str]:
    """Enable read-only monitoring on an installed deployment and return a pairing receipt."""
    root = folder(value)
    clean_alias = alias.strip()
    if not (1 <= len(clean_alias) <= 64):
        raise ValueError("Alias must be 1 to 64 characters.")
    with install_lock(root):
        receipt_file = member(root, ".xyran/receipt.json")
        if not receipt_file.is_file():
            raise ValueError("Install or export Xyran before generating a pairing receipt.")
        state = json.loads(receipt_file.read_text(encoding="utf-8"))
        install_id = state.get("install_id", "")
        acct = state.get("account", "")
        ep = state.get("endpoint", "")
        if not re.fullmatch(r"[0-9a-f]{32}", install_id) or not ep:
            raise ValueError("Deployment must have a verified Worker endpoint before pairing.")
        origin(ep, install_id)
        monitor_key = secrets.token_hex(32)
        if PROFILE is None:
            raise ValueError("Connect Cloudflare first to store MONITOR_KEY on the Worker.")
        with tempfile.TemporaryDirectory(dir=PROFILE.name) as tmp_dir:
            tmp = Path(tmp_dir)
            private(tmp / "monitor.json", json.dumps({"MONITOR_KEY": monitor_key}).encode("utf-8"))
            cli(
                ["secret", "bulk", "monitor.json", "--name", f"xyran-{install_id}"],
                cwd=tmp,
                extra={"CLOUDFLARE_ACCOUNT_ID": owner_id(acct, r"[0-9a-f]{32}")},
            )
        state["monitoring_enabled"] = True
        state["alias"] = clean_alias
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        private(receipt_file, json.dumps(state, indent=2).encode("utf-8"), mode=0o600)
        return {
            "install_id": install_id,
            "alias": clean_alias,
            "endpoint": ep,
            "monitor_key": monitor_key,
        }


def revoke_monitoring(value: str) -> Dict[str, str]:
    """Revoke Master Dashboard read-only access without interrupting Xyran."""
    root = folder(value)
    with install_lock(root):
        receipt_file = member(root, ".xyran/receipt.json")
        if not receipt_file.is_file():
            raise ValueError("No installation receipt found in this folder.")
        state = json.loads(receipt_file.read_text(encoding="utf-8"))
        install_id = state.get("install_id", "")
        acct = state.get("account", "")
        if not re.fullmatch(r"[0-9a-f]{32}", install_id):
            raise ValueError("Invalid installation receipt.")
        if PROFILE is None:
            raise ValueError("Connect Cloudflare first to revoke MONITOR_KEY on the Worker.")
        cli(
            ["secret", "delete", "MONITOR_KEY", "--name", f"xyran-{install_id}"],
            extra={"CLOUDFLARE_ACCOUNT_ID": owner_id(acct, r"[0-9a-f]{32}")},
        )
        state["monitoring_enabled"] = False
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        private(receipt_file, json.dumps(state, indent=2).encode("utf-8"), mode=0o600)
        return {"Monitoring": "Revoked", "Xyran Runtime": "Unaffected"}


def install(o: Dict[str, Any], progress: Callable[[str], None], cancelled: Callable[[], bool]) -> Dict[str, str]:
    root = folder(o["folder"])
    mode = o["mode"]
    if mode not in ("server", "repair", "export", "update"):
        raise ValueError("Unknown setup mode.")
    export = mode == "export"
    requested_mc = str(o.get("mc_version") or "").strip() or None
    srv_res = compat_resolver.resolve_server_target(
        root,
        manual_mc_version=requested_mc,
        is_export=export,
        dist_dir=ART,
    )
    if not export and not paper(root):
        raise ValueError("Start a clean supported Paper server once and select its root.")
    if not srv_res.get("supported"):
        raise ValueError(srv_res.get("reason") or "Unsupported Paper server version.")
    if srv_res.get("conflicts"):
        raise ValueError(srv_res["conflicts"][0])
    target_mc = str(srv_res["mc_version"])
    if export and any(root.iterdir()):
        raise ValueError("Select an empty private folder for remote export.")

    with install_lock(root):
        receipt = member(root, ".xyran/receipt.json")
        existing_state: Optional[Dict[str, Any]] = None
        if receipt.exists():
            existing_state = json.loads(receipt.read_text(encoding="utf-8"))
        plugins_dir = member(root, "plugins")
        has_xyran_jar = plugins_dir.is_dir() and bool(list(plugins_dir.glob("*[Xx]yran*")))

        if mode in ("repair", "update") and not receipt.exists():
            raise ValueError("A matching Xyran installation receipt is required.")
        if mode in ("server", "export"):
            if receipt.exists() and existing_state and existing_state.get("stage") == "installed":
                raise ValueError(
                    "Existing Xyran AI installation detected. Choose Repair or Update for an independent Minecraft Community Edition installation."
                )
            if not receipt.exists() and has_xyran_jar:
                raise ValueError(
                    "Existing Xyran plugin detected without a receipt. Review plugins/ first."
                )

        # In Repair mode, hydrate omitted settings automatically from receipt, DiscordSRV, .xyran/config.json, and Worker vars
        opts: Dict[str, Any] = dict(o)
        saved_secrets_hint: set[str] = set()
        if mode == "repair" and existing_state:
            existing_info = load_existing_install_config(str(root), check_network=False)
            saved_secrets_hint.update(existing_info.get("saved_secrets") or [])
            hydrated = dict(existing_info.get("values") or {})
            if PROFILE is not None and existing_state.get("account") and existing_state.get("worker_name"):
                wf = fetch_worker_settings(str(existing_state["account"]), str(existing_state["worker_name"]))
                if isinstance(wf, dict):
                    saved_secrets_hint.update(wf.get("secrets") or [])
                    wvars = wf.get("vars") or {}
                    for src_key, dst_key in (
                        ("BOT_ID", "ai_bot_id"),
                        ("BRIDGE", "relay_bot_id"),
                        ("OWNER_ID", "owner"),
                        ("GUILD", "guild"),
                        ("CHANNEL", "channel"),
                        ("DISPLAY_NAME", "display_name"),
                        ("TRIGGER", "trigger"),
                        ("LANGUAGE_MODE", "language_mode"),
                        ("PERSONALITY_NOTE", "personality_note"),
                        ("MODEL", "model"),
                        ("AI_PROVIDERS", "ai_providers"),
                        ("GEMINI_MODEL", "gemini_model"),
                        ("OPENAI_MODEL", "openai_model"),
                        ("OPENROUTER_MODEL", "openrouter_model"),
                        ("VISION_ENABLED", "vision_enabled"),
                        ("DAILY", "daily"),
                        ("BUDGET", "budget"),
                        ("DAYS", "days"),
                        ("OUTPUT", "output"),
                        ("CONTEXT", "context"),
                    ):
                        if wvars.get(src_key) and not hydrated.get(dst_key):
                            hydrated[dst_key] = str(wvars[src_key])
            for k, v in hydrated.items():
                if not str(opts.get(k) or "").strip() and str(v or "").strip():
                    opts[k] = v
            if not str(opts.get("guild") or "").strip() and opts.get("relay_token") and opts.get("channel"):
                try:
                    ch_info = request("https://discord.com/api/v10/channels/" + str(opts["channel"]), "Bot " + str(opts["relay_token"]))
                    if isinstance(ch_info, dict) and ch_info.get("guild_id"):
                        opts["guild"] = str(ch_info["guild_id"])
                except Exception:
                    pass

        acct = owner_id(opts["account"], r"[0-9a-f]{32}")
        for name in ("guild", "owner", "channel"):
            owner_id(opts[name], r"[1-9][0-9]{16,19}")
        if acct not in dict(accounts()):
            raise ValueError("Selected Cloudflare account is unavailable.")

        def step(label: str) -> None:
            if cancelled():
                raise ValueError("Cancelled at a safe checkpoint.")
            progress(label)

        step("Checking both Discord bot identities and the selected channel")
        token_supplied = bool(str(opts.get("token") or "").strip())
        keep_existing_bot1 = (
            mode == "repair"
            and not token_supplied
            and bool(existing_state and existing_state.get("endpoint"))
            and bool(str(opts.get("ai_bot_id") or "").strip())
            and (
                "DISCORD_TOKEN" in saved_secrets_hint
                or (existing_state or {}).get("stage") in ("deployed", "installed")
            )
        )
        if not token_supplied and not keep_existing_bot1:
            raise ValueError("Bot 1 (Xyran AI) token is required.")

        ids: List[str] = []
        if token_supplied:
            bot1 = discord(opts["token"])
            if not bot1.get("bot"):
                raise ValueError("A Discord application bot is required.")
            ids.append(owner_id(bot1["id"], r"[1-9][0-9]{16,19}"))
            chan1 = request("https://discord.com/api/v10/channels/" + opts["channel"], "Bot " + opts["token"])
            if chan1.get("guild_id") != opts["guild"] or chan1.get("type") != 0:
                raise ValueError("Select a guild text channel that both bots can access.")
        else:
            ids.append(owner_id(opts["ai_bot_id"], r"[1-9][0-9]{16,19}"))

        bot2 = discord(opts["relay_token"])
        if not bot2.get("bot"):
            raise ValueError("A Discord application bot is required.")
        ids.append(owner_id(bot2["id"], r"[1-9][0-9]{16,19}"))
        chan2 = request("https://discord.com/api/v10/channels/" + opts["channel"], "Bot " + opts["relay_token"])
        if chan2.get("guild_id") != opts["guild"] or chan2.get("type") != 0:
            raise ValueError("Select a guild text channel that both bots can access.")

        if len(set([*ids, opts["owner"]])) != 3:
            raise ValueError("Use two distinct bots and a human owner ID.")
        if token_supplied:
            try:
                ai_app = request("https://discord.com/api/v10/oauth2/applications/@me", "Bot " + opts["token"])
                if "flags" in ai_app and not (
                    int(ai_app["flags"] or 0) & (GATEWAY_MESSAGE_CONTENT | GATEWAY_MESSAGE_CONTENT_LIMITED)
                ):
                    raise ValueError(
                        "Enable 'Message Content Intent' for Bot 1 (Xyran AI) in Discord Developer Portal → "
                        "Bot → Privileged Gateway Intents → Save Changes, then click Retry."
                    )
            except ValueError as intent_err:
                if "Message Content Intent" in str(intent_err):
                    raise

        files = relay_files(root, opts, export)
        bridge_bytes, bridge_art_name = _resolve_verified_artifact_bytes("bridge", target_mc, progress=step)
        files["plugins/XyranBridge.jar"] = bridge_bytes
        for name in files:
            member(root, name)

        existing = receipt.exists()
        if existing:
            state = json.loads(receipt.read_text(encoding="utf-8"))
            if state.get("account") != acct or not re.fullmatch(r"[a-f0-9]{32}", state.get("install_id", "")):
                raise ValueError("Installation receipt mismatch.")
        else:
            install_id = uuid.uuid4().hex
            prereq = check_cloudflare_prerequisites(acct, "xyran-" + install_id)
            if prereq["collision"]:
                install_id = uuid.uuid4().hex
            state = {
                "install_id": install_id,
                "account": acct,
                "version": VERSION,
                "protocol": PROTOCOL,
                "mc_version": target_mc,
                "bridge_artifact": bridge_art_name,
                "stage": "prepared",
                "monitoring_enabled": False,
            }

        keyfiles = ["plugins/XyranBridge/bridge.key", "plugins/XyranBridge/vision.key"]
        step("Preparing independent deployment identity and keys")
        for name in keyfiles:
            f = member(root, name)
            if not existing and f.exists():
                raise ValueError("Unknown installation key.")
            if not f.exists():
                private(f, secrets.token_hex(32).encode("ascii"), mode=0o600)
        keys = [member(root, name).read_text(encoding="utf-8").strip() for name in keyfiles]
        if not all(re.fullmatch(r"[0-9a-f]{64}", k) for k in keys):
            raise ValueError("Invalid local installation key.")
        private(receipt, json.dumps(state, indent=2).encode("utf-8"), mode=0o600)

        if existing and state.get("endpoint"):
            verified = request(
                origin(state["endpoint"], state["install_id"]) + "/community/v1/verify",
                "Bearer " + keys[0],
            )
            if verified.get("install_id") != state["install_id"]:
                raise ValueError("Worker ownership check failed.")

        state["generation"] = str(int(state.get("generation", 1 if existing else 0) or (1 if existing else 0)) + 1)
        cfg = config(state, opts, *ids)
        creds: Dict[str, str] = {
            "PAPER_KEY": keys[0],
            "VISION_KEY": keys[1],
        }
        if token_supplied:
            creds["DISCORD_TOKEN"] = opts["token"]
        creds.update({k.upper() + "_API_KEY": opts[k] for k in ("gemini", "openai", "openrouter") if opts.get(k)})
        if opts.get("monitor_key") and re.fullmatch(r"[0-9a-f]{64}", str(opts["monitor_key"])):
            creds["MONITOR_KEY"] = str(opts["monitor_key"])
            state["monitoring_enabled"] = True

        step("Deploying Worker, SQLite object, AI binding, secrets and watchdog")
        endpoint = deploy(state, cfg, creds)
        state.update(
            endpoint=endpoint,
            worker_name=cfg["name"],
            version=VERSION,
            protocol=PROTOCOL,
            mc_version=target_mc,
            bridge_artifact=bridge_art_name,
            stage="deployed",
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        private(receipt, json.dumps(state, indent=2).encode("utf-8"), mode=0o600)

        health = request(endpoint + "/community/v1/verify", "Bearer " + keys[0])
        if health.get("install_id") != state["install_id"]:
            raise ValueError("Worker verification failed. Repair with this receipt.")
        if not health.get("discord") and not health.get("discord_fatal"):
            for _ in range(3):
                time.sleep(1.0)
                health = request(endpoint + "/community/v1/verify", "Bearer " + keys[0])
                if health.get("discord") or health.get("discord_fatal"):
                    break
        if health.get("discord_fatal") == 4014:
            raise ValueError(
                "Discord rejected Bot 1 Gateway (4014): turn ON 'Message Content Intent' in Discord Developer Portal → "
                "Bot → Privileged Gateway Intents → Save Changes, then click Retry."
            )

        files["plugins/XyranBridge/origin"] = endpoint.encode("ascii")
        if export:
            instructions = (
                "Xyran AI — Minecraft Community Edition (Remote Export Bundle)\n"
                "==============================================================\n\n"
                f"Installation ID: {state['install_id']}\n"
                f"Target Paper Version (user-declared): {target_mc} ({bridge_art_name})\n"
                f"Worker Endpoint: {endpoint}\n\n"
                f"1. Copy the plugins/ folder privately to your Paper {target_mc} server root (over SFTP/SSH).\n"
                "   Keep plugins/XyranBridge/bridge.key, vision.key, and plugins/DiscordSRV/config.yml private.\n"
                "2. Keep the .xyran/ folder in this local directory for future Repair, Update, or Rollback.\n"
                f"3. Restart your Paper {target_mc} server and run /xyran in-game to confirm the cloud link.\n"
            )
            files["UPLOAD_INSTRUCTIONS.txt"] = instructions.encode("utf-8")

        step("Backing up existing files and installing verified runtime files")
        backup_id = _write_backup(root, files)
        state["backup_id"] = backup_id
        try:
            for name, data in files.items():
                step("Installing " + name)
                mode_bits = 0o644 if name.endswith(".jar") or name.endswith(".txt") else 0o600
                private(member(root, name), data, mode=mode_bits)
        except BaseException:
            _restore_backup(root, backup_id)
            raise

        state["stage"] = "installed"
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        private(receipt, json.dumps(state, indent=2).encode("utf-8"), mode=0o600)
        persisted_secrets = list(saved_secrets_hint | set(creds.keys()))
        _save_config_snapshot(root, acct, opts, ids[0], ids[1], persisted_secrets)
        return {
            "Cloudflare Worker": "Verified",
            "Database (SQLite DO)": "Verified",
            "Discord Bot Identity": "Verified",
            "Discord Gateway": "Verified" if health.get("discord") else "Awaiting watchdog",
            "Paper Bridge": "Awaiting restart",
            "DiscordSRV": "Awaiting restart",
            "Vision": "Awaiting client consent" if cfg["vars"].get("VISION_ENABLED") != "false" else "Disabled",
            "Memory System": "Verified",
            "Update System": "Installed",
            "AI Engine": (
                "Requires model request verification"
                if any(opts.get(k) for k in ("gemini", "openai", "openrouter"))
                or any(k in saved_secrets_hint for k in ("GEMINI_API_KEY", "OPENAI_API_KEY", "OPENROUTER_API_KEY"))
                else "Workers AI fallback only (no external keys)"
            ),
            "Remote Upload": "Upload plugins/ privately to your Paper host" if export else "Skipped",
        }
