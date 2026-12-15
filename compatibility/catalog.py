"""Central compatibility catalog and version resolver for Xyran AI — Minecraft Community Edition."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
COMPAT_DIR = Path(__file__).resolve().parent
VERSIONS_PATH = COMPAT_DIR / "versions.json"
LOCKS_PATH = COMPAT_DIR / "dependencies" / "locks.json"
MATRIX_PATH = COMPAT_DIR / "test-matrix" / "matrix.json"


@dataclass(frozen=True)
class TargetSpec:
    mc_version: str
    mc_protocol: int
    family: str
    unobfuscated: bool
    server: Dict[str, Any]
    client: Dict[str, Any]
    locks: Dict[str, Any]


def load_versions_catalog(path: Path = VERSIONS_PATH) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_locks(path: Path = LOCKS_PATH) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_test_matrix(path: Path = MATRIX_PATH) -> Dict[str, Any]:
    if not path.is_file():
        return {"schema_version": 1, "pairs": []}
    return json.loads(path.read_text(encoding="utf-8"))


def supported_mc_versions(catalog: Optional[Dict[str, Any]] = None) -> List[str]:
    cat = catalog or load_versions_catalog()
    order = cat.get("target_order")
    if isinstance(order, list) and order:
        return [str(v) for v in order if str(v) in cat.get("versions", {})]
    return list(cat.get("versions", {}).keys())


def is_known_mc_version(mc_version: str, catalog: Optional[Dict[str, Any]] = None) -> bool:
    """Strict exact version lookup — never falls back or rounds to nearest version."""
    if not isinstance(mc_version, str) or not mc_version.strip():
        return False
    cat = catalog or load_versions_catalog()
    return mc_version.strip() in (cat.get("versions") or {})


def get_target_spec(mc_version: str, catalog: Optional[Dict[str, Any]] = None, locks: Optional[Dict[str, Any]] = None) -> TargetSpec:
    """Resolve an exact Minecraft target specification. Raises ValueError if unknown."""
    cat = catalog or load_versions_catalog()
    lk = locks or load_locks()
    ver = (mc_version or "").strip()
    versions = cat.get("versions") or {}
    if ver not in versions:
        raise ValueError(
            f"Unsupported Minecraft version {mc_version!r}. "
            f"Supported exact targets: {', '.join(supported_mc_versions(cat))}"
        )
    entry = versions[ver]
    lock_entry = (lk.get("targets") or {}).get(ver, {})
    return TargetSpec(
        mc_version=ver,
        mc_protocol=int(entry["mc_protocol"]),
        family=str(entry["family"]),
        unobfuscated=bool(entry["unobfuscated"]),
        server=dict(entry["server"]),
        client=dict(entry["client"]),
        locks=dict(lock_entry),
    )


def resolve_artifact_for_target(
    component: str,
    mc_version: str,
    dist_dir: Optional[Path] = None,
    catalog: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Resolve exact artifact metadata and local file path (if present) for bridge or sharing."""
    if component not in ("bridge", "sharing"):
        raise ValueError(f"Unsupported component {component!r}")
    cat = catalog or load_versions_catalog()
    spec = get_target_spec(mc_version, cat)
    role_meta = spec.server if component == "bridge" else spec.client
    versioned_name = str(role_meta["artifact_filename"])
    installed_name = str(role_meta["installed_filename"])
    art_key = f"{component}:{spec.mc_version}"
    art_record = dict((cat.get("artifacts") or {}).get(art_key) or {})
    base_dist = dist_dir or (ROOT / "dist")

    candidate_paths = [
        base_dist / versioned_name,
        base_dist / "artifacts" / versioned_name,
    ]
    # Legacy 26.3 fallback filename only for exact 26.3
    if spec.mc_version == "26.3":
        candidate_paths.append(base_dist / installed_name)

    found_path: Optional[Path] = None
    for cand in candidate_paths:
        if cand.is_file() and not cand.is_symlink():
            found_path = cand
            break

    return {
        "edition": cat.get("edition", "community"),
        "component": component,
        "mc_version": spec.mc_version,
        "mc_protocol": spec.mc_protocol,
        "artifact_filename": versioned_name,
        "installed_filename": installed_name,
        "xyran_version": role_meta["xyran_version"],
        "protocol": int(role_meta["protocol"]),
        "java_min": int(role_meta["java_min"]),
        "status": role_meta["status"],
        "verification_status": role_meta["verification_status"],
        "expected_sha256": art_record.get("sha256", ""),
        "path": found_path,
    }


def required_translators(server_mc: str, client_mc: str, catalog: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Determine directional translator requirement between exact Paper server and Fabric client versions."""
    cat = catalog or load_versions_catalog()
    srv = get_target_spec(server_mc, cat)
    cli = get_target_spec(client_mc, cat)
    if srv.mc_protocol == cli.mc_protocol:
        return {
            "direction": "native",
            "viaversion_required": False,
            "viabackwards_required": False,
            "plugins": [],
        }
    if cli.mc_protocol > srv.mc_protocol:
        return {
            "direction": "newer_client_to_older_server",
            "viaversion_required": True,
            "viabackwards_required": False,
            "plugins": ["ViaVersion"],
        }
    return {
        "direction": "older_client_to_newer_server",
        "viaversion_required": True,
        "viabackwards_required": True,
        "plugins": ["ViaVersion", "ViaBackwards"],
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def refresh_catalog_artifacts(
    dist_dir: Optional[Path] = None,
    catalog_path: Path = VERSIONS_PATH,
) -> Dict[str, Any]:
    """Update artifact records in versions.json from actual built artifacts in dist/."""
    cat = load_versions_catalog(catalog_path)
    lk = load_locks()
    base_dist = dist_dir or (ROOT / "dist")
    artifacts: Dict[str, Any] = {}

    for mc_ver in supported_mc_versions(cat):
        spec = get_target_spec(mc_ver, cat, lk)
        for comp, role_meta in (("bridge", spec.server), ("sharing", spec.client)):
            art_name = str(role_meta["artifact_filename"])
            art_path = base_dist / art_name
            if not art_path.is_file() and mc_ver == "26.3":
                legacy = base_dist / str(role_meta["installed_filename"])
                if legacy.is_file():
                    art_path = legacy
            sha = _sha256_file(art_path) if art_path.is_file() else ""
            size = art_path.stat().st_size if art_path.is_file() else 0
            edition = str(cat.get("edition", "community"))
            min_installer = str(cat.get("min_installer_version", "0.2.0"))
            rec: Dict[str, Any] = {
                "edition": edition,
                "component": comp,
                "mc_version": mc_ver,
                "supported_platform": role_meta["platform"],
                "java_requirement": f">={role_meta['java_min']}",
                "xyran_version": role_meta["xyran_version"],
                "supported_communication_protocol": int(role_meta["protocol"]),
                "min_installer_version": min_installer,
                "artifact_filename": art_name,
                "installed_filename": role_meta["installed_filename"],
                "artifact_location": f"dist/{art_name}",
                "size": size,
                "sha256": sha,
                "release_channel": "stable",
                "status": role_meta["status"],
                "verification_status": role_meta["verification_status"],
            }
            if comp == "bridge":
                rec["paper_api_requirement"] = role_meta["paper_api"]
            else:
                rec["fabric_loader_requirement"] = f">={role_meta['fabric_loader_min']}"
                rec["fabric_api_requirement"] = role_meta["fabric_api_version"]
            artifacts[f"{comp}:{mc_ver}"] = rec

    # Also record worker bundle
    worker_path = base_dist / "worker.mjs"
    artifacts["worker:shared"] = {
        "edition": str(cat.get("edition", "community")),
        "component": "worker",
        "mc_version": "all",
        "supported_platform": "cloudflare-workers",
        "xyran_version": str(cat.get("xyran_app_version", "0.2.1")),
        "supported_communication_protocol": int(cat.get("xyran_protocol", 1)),
        "min_installer_version": str(cat.get("min_installer_version", "0.2.0")),
        "artifact_filename": "worker.mjs",
        "installed_filename": "worker.mjs",
        "artifact_location": "dist/worker.mjs",
        "size": worker_path.stat().st_size if worker_path.is_file() else 0,
        "sha256": _sha256_file(worker_path) if worker_path.is_file() else "",
        "release_channel": "stable",
        "status": "supported",
        "verification_status": "verified",
    }

    cat["artifacts"] = artifacts
    catalog_path.write_text(json.dumps(cat, indent=2) + "\n", encoding="utf-8")
    return cat


def build_initial_matrix(catalog: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cat = catalog or load_versions_catalog()
    versions = supported_mc_versions(cat)
    existing = load_test_matrix()
    existing_map = {
        (p["server_version"], p["client_version"]): p
        for p in existing.get("pairs", [])
        if isinstance(p, dict) and "server_version" in p and "client_version" in p
    }
    pairs: List[Dict[str, Any]] = []
    for srv_v in versions:
        for cli_v in versions:
            tr = required_translators(srv_v, cli_v, cat)
            prev = existing_map.get((srv_v, cli_v), {})
            srv_spec = cat["versions"][srv_v]
            cli_spec = cat["versions"][cli_v]
            default_status = "baseline_verified" if (srv_v == "26.3" and cli_v == "26.3") else "planned"
            pairs.append({
                "server_version": srv_v,
                "client_version": cli_v,
                "server_protocol": srv_spec["mc_protocol"],
                "client_protocol": cli_spec["mc_protocol"],
                "direction": tr["direction"],
                "translator_plugins": tr["plugins"],
                "verification_status": prev.get("verification_status", default_status),
                "features": prev.get(
                    "features",
                    {
                        "server_load": "baseline_verified" if srv_v == "26.3" else "planned",
                        "client_load": "baseline_verified" if cli_v == "26.3" else "planned",
                        "mc_join": "planned",
                        "custom_payload": "planned",
                        "chat": "baseline_verified" if (srv_v == "26.3" and cli_v == "26.3") else "planned",
                        "queries": "baseline_verified" if (srv_v == "26.3" and cli_v == "26.3") else "planned",
                        "vision": "planned",
                        "discord": "planned",
                    },
                ),
                "notes": prev.get("notes", ""),
            })
    return {
        "schema_version": 1,
        "total_pairs": len(pairs),
        "pairs": pairs,
    }


def save_matrix(matrix: Dict[str, Any], path: Path = MATRIX_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8")
