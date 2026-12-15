"""Backend discovery, input validation, secret redaction, and wizard state for Xyran AI."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PRODUCT_NAME = "Xyran AI"
EDITION_NAME = "Minecraft Community Edition"
FULL_PRODUCT_NAME = "Xyran AI — Minecraft Community Edition"
APP_TITLE = "Xyran AI — Minecraft Community Edition"

DISCORD_PORTAL_URL = "https://discord.com/developers/applications"
DISCORD_HELP_URL = "https://discord.com/new"
DISCORD_DEV_MODE_URL = (
    "https://support.discord.com/hc/en-us/articles/"
    "206346498-Where-can-I-find-my-User-Server-Message-ID"
)
CLOUDFLARE_PLANS_URL = "https://www.cloudflare.com/plans/developer-platform/"
GEMINI_PRICING_URL = "https://ai.google.dev/pricing"
OPENAI_PRICING_URL = "https://openai.com/api/pricing/"
OPENROUTER_PRICING_URL = "https://openrouter.ai/models"

SNOWFLAKE_RE = re.compile(r"^\d{17,20}$")

MODES: Dict[str, Dict[str, str]] = {
    "server": {
        "title": "Set up a server",
        "subtitle": "Add Xyran AI to your Minecraft server.",
        "flow_label": "Server Setup",
    },
    "client": {
        "title": "Join as a player",
        "subtitle": "Install the Xyran AI Vision mod.",
        "flow_label": "Player Vision Setup",
    },
    "export": {
        "title": "Remote server bundle",
        "subtitle": "Deploy Cloudflare and export a ready-to-upload plugins/ folder.",
        "flow_label": "Remote Server Setup",
    },
    "repair": {
        "title": "Repair installation",
        "subtitle": "Verify or re-deploy Xyran AI while preserving keys and player memory.",
        "flow_label": "Repair Setup",
    },
    "update": {
        "title": "Update Xyran AI",
        "subtitle": "Install an Ed25519-signed release while keeping settings and memory.",
        "flow_label": "Update Xyran AI",
    },
    "uninstall": {
        "title": "Uninstall Xyran AI",
        "subtitle": "Safely remove Xyran AI while keeping your Minecraft worlds and saves.",
        "flow_label": "Uninstall Xyran AI",
    },
}


def resolve_project_root() -> Path:
    """Resolve project root cleanly for source runs and PyInstaller one-file bundles."""
    candidates: List[Path] = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            meipass_path = Path(meipass).resolve()
            candidates.extend([meipass_path, meipass_path.parent])
        candidates.extend([exe_dir, exe_dir.parent, exe_dir.parent.parent])
    else:
        script_dir = Path(__file__).resolve().parent
        candidates.extend([script_dir, script_dir.parent, script_dir.parent.parent])

    for candidate in candidates:
        if (candidate / "deployment").is_dir():
            return candidate
    return candidates[0] if candidates else Path.cwd()


PROJECT_ROOT = resolve_project_root()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

BACKEND_IMPORT_ERROR: Optional[str] = None
controller: Any = None
updater_release: Any = None
compat_catalog: Any = None
compat_resolver: Any = None

try:
    from deployment import controller as _controller  # type: ignore

    controller = _controller
except Exception as exc:  # pragma: no cover - surfaced in UI banner
    BACKEND_IMPORT_ERROR = f"{type(exc).__name__}: {exc}"

try:
    from updater import release as _updater_release  # type: ignore

    updater_release = _updater_release
except Exception:
    updater_release = None

try:
    from compatibility import catalog as _compat_catalog  # type: ignore
    from compatibility import resolver as _compat_resolver  # type: ignore

    compat_catalog = _compat_catalog
    compat_resolver = _compat_resolver
except Exception:
    compat_catalog = None
    compat_resolver = None


def redact_secrets(text: str, secrets_list: List[str]) -> str:
    """Replace sensitive tokens and API keys in text before displaying or logging."""
    if not text:
        return ""
    sanitized = str(text)
    unique_secrets = sorted(
        {s.strip() for s in secrets_list if s and len(s.strip()) >= 6},
        key=len,
        reverse=True,
    )
    for secret in unique_secrets:
        sanitized = sanitized.replace(secret, "[REDACTED]")
    return sanitized


def mask_value(value: str) -> str:
    """Return a non-revealing status string for secret inputs."""
    cleaned = value.strip()
    if not cleaned:
        return "Not added"
    return f"Configured ({len(cleaned)} chars)"


def validate_discord_token(value: str, label: str) -> Optional[str]:
    """Validate Discord bot token structure without revealing it."""
    cleaned = value.strip()
    if not cleaned:
        return f"{label} is required."
    if any(ch.isspace() for ch in cleaned):
        return f"{label} cannot contain spaces or line breaks."
    parts = cleaned.split(".")
    if len(parts) != 3 or any(len(p) < 4 for p in parts) or len(cleaned) < 24:
        return (
            f"{label} looks invalid. In Discord Developer Portal → Bot → click Reset Token "
            "and copy the token (not Client Secret)."
        )
    return None


def validate_optional_api_key(value: str, label: str) -> Optional[str]:
    """Validate an optional AI provider key if entered."""
    cleaned = value.strip()
    if not cleaned:
        return None
    if any(ch.isspace() for ch in cleaned):
        return f"{label} cannot contain spaces."
    if len(cleaned) < 12:
        return f"{label} looks too short to be a valid API key."
    return None


def validate_snowflake(value: str, label: str) -> Optional[str]:
    """Validate a 17-20 digit Discord Snowflake identifier."""
    cleaned = value.strip()
    if not cleaned:
        return f"{label} is required."
    if not SNOWFLAKE_RE.fullmatch(cleaned):
        return f"{label} must be a 17-20 digit Discord ID."
    return None


def validate_server_folder_live(
    raw_path: str,
    mode: str,
    manual_mc_version: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate a server or export destination path without touching personal paths."""
    cleaned = raw_path.strip()
    if not cleaned:
        return {
            "valid": False,
            "tone": "neutral",
            "message": "Choose or browse for a folder to continue.",
        }
    p = Path(cleaned)
    if controller is not None:
        try:
            if controller.is_protected_folder(p):
                return {
                    "valid": False,
                    "tone": "danger",
                    "message": "This folder belongs to a protected installation and cannot be used here.",
                }
        except Exception:
            pass

    if p.exists() and not p.is_dir():
        return {
            "valid": False,
            "tone": "danger",
            "message": "The selected path is a file, not a folder.",
        }

    if mode == "export":
        chosen_ver = (manual_mc_version or "").strip() or (compat_catalog.load_versions_catalog().get("default_target", "26.3") if compat_catalog else "26.3")
        if compat_catalog and not compat_catalog.is_known_mc_version(chosen_ver):
            return {
                "valid": False,
                "tone": "danger",
                "message": f"Unsupported target Paper version '{chosen_ver}'.",
            }
        art_ok = True
        if compat_resolver:
            exp_res = compat_resolver.resolve_server_target(None, manual_mc_version=chosen_ver, is_export=True, dist_dir=getattr(controller, "ART", None))
            art_ok = bool(exp_res.get("artifact") and exp_res["artifact"].get("path") is not None)
            if not art_ok:
                return {
                    "valid": False,
                    "tone": "warning",
                    "mc_version": chosen_ver,
                    "message": exp_res.get("reason") or f"Bridge build for Paper {chosen_ver} is not available yet.",
                }
        if not p.exists():
            if not p.parent.exists():
                return {
                    "valid": False,
                    "tone": "danger",
                    "message": "The parent folder does not exist.",
                }
            return {
                "valid": True,
                "tone": "success",
                "mc_version": chosen_ver,
                "message": f"New empty export folder will be created (Target: Paper {chosen_ver}).",
            }
        try:
            has_items = any(p.iterdir())
        except OSError as exc:
            return {"valid": False, "tone": "danger", "message": f"Cannot read folder: {exc}"}
        if has_items:
            return {
                "valid": False,
                "tone": "danger",
                "message": "Remote export requires an empty private folder.",
            }
        return {
            "valid": True,
            "tone": "success",
            "mc_version": chosen_ver,
            "message": f"Empty export folder verified (Target: Paper {chosen_ver}).",
        }

    if not p.is_dir():
        return {
            "valid": False,
            "tone": "danger",
            "message": "Folder does not exist yet.",
        }

    if controller is not None and mode in ("server", "repair"):
        java_major, _ = controller.detect_java_version()
        srv_res = (
            compat_resolver.resolve_server_target(
                p,
                manual_mc_version=manual_mc_version,
                java_major=java_major,
                dist_dir=getattr(controller, "ART", None),
            )
            if compat_resolver
            else {"paper_ready": controller.paper(p), "mc_version": "26.3", "supported": True, "conflicts": []}
        )
        has_paper = bool(srv_res.get("paper_ready")) and bool(srv_res.get("supported"))
        has_plugins = (p / "plugins").is_dir()
        receipt_file = p / ".xyran/receipt.json"
        det_ver = srv_res.get("detected_mc_version") or srv_res.get("mc_version")
        if not srv_res.get("paper_ready"):
            # Check immediate subfolders (e.g., <selected>/server/)
            try:
                for sub in sorted(p.iterdir()):
                    if sub.is_dir() and not sub.is_symlink() and not controller.is_protected_folder(sub):
                        if controller.paper(sub):
                            sub_info = compat_resolver.detect_paper_server_version(sub) if compat_resolver else {}
                            sub_ver = sub_info.get("mc_version") or "Paper"
                            return {
                                "valid": False,
                                "tone": "warning",
                                "suggested_path": str(sub),
                                "message": f"Paper {sub_ver} server was found inside '{sub.name}/' subfolder.",
                            }
            except Exception:
                pass
            has_paper_jar = any(p.glob("paper*.jar"))
            target_ver = (manual_mc_version or "").strip() or (det_ver or "26.3")
            return {
                "valid": False,
                "tone": "warning",
                "can_setup_paper": (mode == "server"),
                "has_paper_jar": has_paper_jar,
                "mc_version": target_ver,
                "resolution": srv_res,
                "message": (
                    f"Paper {target_ver} JAR found, but libraries/ is missing (needs one-time initialization)."
                    if has_paper_jar
                    else "Paper server was not found here."
                ),
            }
        if not srv_res.get("supported"):
            return {
                "valid": False,
                "tone": "danger",
                "mc_version": det_ver,
                "resolution": srv_res,
                "message": str(srv_res.get("reason") or f"Unsupported Paper version ({det_ver})."),
            }
        if srv_res.get("conflicts"):
            return {
                "valid": False,
                "tone": "danger",
                "mc_version": det_ver,
                "resolution": srv_res,
                "message": str(srv_res["conflicts"][0]),
            }
        if not (srv_res.get("artifact") and srv_res["artifact"].get("path") is not None):
            return {
                "valid": False,
                "tone": "warning",
                "mc_version": det_ver,
                "resolution": srv_res,
                "message": str(srv_res.get("reason") or f"Compatible XyranBridge for Paper {det_ver} is not available locally."),
            }
        if mode == "server" and receipt_file.is_file():
            try:
                rec_stage = json.loads(receipt_file.read_text(encoding="utf-8")).get("stage")
            except Exception:
                rec_stage = "installed"
            if rec_stage == "installed":
                return {
                    "valid": False,
                    "tone": "warning",
                    "mc_version": det_ver,
                    "resolution": srv_res,
                    "message": "Existing Xyran installation found here — use 'Manage installation' to repair or update.",
                }
            return {
                "valid": True,
                "tone": "info",
                "mc_version": det_ver,
                "resolution": srv_res,
                "message": f"Paper {det_ver} server verified (incomplete setup '{rec_stage}' will resume cleanly).",
            }
        if mode == "repair" and not receipt_file.is_file():
            return {
                "valid": False,
                "tone": "warning",
                "mc_version": det_ver,
                "resolution": srv_res,
                "message": "No .xyran/receipt.json found here to repair.",
            }
        plugin_note = "plugins folder detected" if has_plugins else "plugins folder will be created"
        return {
            "valid": True,
            "tone": "success",
            "mc_version": det_ver,
            "resolution": srv_res,
            "message": f"Paper {det_ver} server verified ({plugin_note}).",
        }

    return {"valid": True, "tone": "success", "message": "Folder found."}
