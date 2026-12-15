"""Unified version resolver for Xyran AI server, client, CLI, export, repair, and update flows."""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from compatibility import catalog


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _extract_mc_version_from_paper_name(name: str) -> Optional[str]:
    for ver in catalog.supported_mc_versions():
        if re.search(rf"(?:^|[-_]){re.escape(ver)}(?:[-._]|$)", name):
            return ver
    # Also check unknown version pattern (e.g., 1.19.4, 1.20.4, 26.4) without rounding
    m = re.search(r"(?:paper-api-|paper-)(\d+\.\d+(?:\.\d+)?)", name)
    return m.group(1) if m else None


def _inspect_paper_jar_version(jar_path: Path) -> Optional[str]:
    """Safely inspect version.json or META-INF/MANIFEST.MF inside a Paper JAR without executing it."""
    if not jar_path.is_file() or jar_path.is_symlink():
        return None
    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            if "version.json" in zf.namelist():
                data = json.loads(zf.read("version.json").decode("utf-8", errors="ignore"))
                vid = str(data.get("id") or data.get("name") or "").strip()
                if vid:
                    return vid
            if "META-INF/versions.list" in zf.namelist():
                txt = zf.read("META-INF/versions.list").decode("utf-8", errors="ignore")
                for line in txt.splitlines():
                    parts = line.split("\t")
                    if len(parts) >= 2 and re.fullmatch(r"\d+\.\d+(?:\.\d+)?", parts[1].strip()):
                        return parts[1].strip()
    except Exception:
        return None
    return _extract_mc_version_from_paper_name(jar_path.name)


def detect_paper_server_version(root: Path) -> Dict[str, Any]:
    """Detect Paper server Minecraft version and evidence without running any JAR."""
    evidence: List[str] = []
    detected_versions: List[str] = []

    api_dir = root / "libraries/io/papermc/paper/paper-api"
    if api_dir.is_dir():
        for jar in sorted(api_dir.rglob("*.jar")):
            v = _extract_mc_version_from_paper_name(jar.name)
            if v:
                detected_versions.append(v)
                evidence.append(f"paper-api: {jar.name}")

    vh = root / "version_history.json"
    if vh.is_file() and not vh.is_symlink():
        try:
            vh_data = json.loads(vh.read_text(encoding="utf-8"))
            cur = str(vh_data.get("currentVersion") or "")
            m = re.match(r"^(\d+\.\d+(?:\.\d+)?)", cur)
            if m:
                detected_versions.append(m.group(1))
                evidence.append(f"version_history.json: {cur}")
        except Exception:
            pass

    versions_dir = root / "versions"
    if versions_dir.is_dir():
        for sub in sorted(versions_dir.iterdir()):
            if sub.is_dir() and re.fullmatch(r"\d+\.\d+(?:\.\d+)?", sub.name):
                if any(sub.glob("paper*.jar")):
                    detected_versions.append(sub.name)
                    evidence.append(f"versions/{sub.name}")

    root_paper_jars = [j for j in sorted(root.glob("paper*.jar")) if j.is_file() and not j.is_symlink()]
    for pj in root_paper_jars:
        v = _inspect_paper_jar_version(pj)
        if v:
            detected_versions.append(v)
            evidence.append(f"jar: {pj.name} ({v})")

    unique_versions = list(dict.fromkeys(detected_versions))
    primary_version = unique_versions[0] if len(unique_versions) == 1 else (unique_versions[0] if unique_versions else None)
    stale_conflict = len(unique_versions) > 1 or len(root_paper_jars) > 1

    return {
        "detected": bool(primary_version),
        "mc_version": primary_version,
        "all_versions": unique_versions,
        "stale_conflict": stale_conflict,
        "has_paper_libs": api_dir.is_dir() and any(api_dir.rglob("*.jar")),
        "root_paper_jars": [j.name for j in root_paper_jars],
        "evidence": evidence,
    }


def resolve_server_target(
    root: Optional[Path],
    *,
    manual_mc_version: Optional[str] = None,
    java_major: Optional[int] = None,
    dist_dir: Optional[Path] = None,
    is_export: bool = False,
) -> Dict[str, Any]:
    """Unified server resolver for discovery, UI, CLI, install, export, repair, and update."""
    cat = catalog.load_versions_catalog()
    conflicts: List[str] = []
    proposed_writes: List[str] = []
    detected_info: Dict[str, Any] = {"detected": False, "mc_version": None, "has_paper_libs": False, "evidence": []}

    if root is not None and root.is_dir() and not is_export:
        detected_info = detect_paper_server_version(root)
        if detected_info.get("stale_conflict"):
            conflicts.append(
                "Multiple Paper versions or server JARs detected ("
                + ", ".join(detected_info["all_versions"])
                + "). Confirm exact version manually."
            )

    chosen_ver = (manual_mc_version or "").strip() or detected_info.get("mc_version") or (cat["default_target"] if is_export else None)
    if manual_mc_version and detected_info.get("mc_version") and manual_mc_version.strip() != detected_info["mc_version"]:
        conflicts.append(
            f"Selected target Paper {manual_mc_version.strip()} does not match detected server Paper {detected_info['mc_version']}."
        )

    if not chosen_ver:
        return {
            "ok": False,
            "mc_version": None,
            "detected_mc_version": detected_info.get("mc_version"),
            "supported": False,
            "java_ok": False,
            "java_required": None,
            "artifact": None,
            "via": {"viaversion": False, "viabackwards": False},
            "discordsrv": False,
            "conflicts": conflicts,
            "evidence": detected_info.get("evidence", []),
            "proposed_writes": [],
            "reason": "Paper server not detected yet.",
        }

    if not catalog.is_known_mc_version(chosen_ver, cat):
        return {
            "ok": False,
            "mc_version": chosen_ver,
            "detected_mc_version": detected_info.get("mc_version"),
            "supported": False,
            "java_ok": False,
            "java_required": None,
            "artifact": None,
            "via": {"viaversion": False, "viabackwards": False},
            "discordsrv": False,
            "conflicts": conflicts,
            "evidence": detected_info.get("evidence", []),
            "proposed_writes": [],
            "reason": f"Unsupported Minecraft Paper version '{chosen_ver}'. Supported: {', '.join(catalog.supported_mc_versions(cat))}.",
        }

    spec = catalog.get_target_spec(chosen_ver, cat)
    art = catalog.resolve_artifact_for_target("bridge", chosen_ver, dist_dir=dist_dir, catalog=cat)
    java_req = int(spec.server["java_min"])
    java_ok = (java_major is None) or (java_major >= java_req)
    if java_major is not None and not java_ok:
        conflicts.append(f"Java {java_req}+ required for Paper {chosen_ver} (found Java {java_major}).")

    has_via = False
    has_viaback = False
    has_dsrv = False
    existing_bridge: List[str] = []
    if root is not None and (root / "plugins").is_dir():
        pdir = root / "plugins"
        has_via = any(pdir.glob("*ViaVersion*.jar"))
        has_viaback = any(pdir.glob("*ViaBackwards*.jar"))
        has_dsrv = any(pdir.glob("DiscordSRV*.jar"))
        existing_bridge = [f.name for f in sorted(pdir.glob("*[Xx]yran*.jar")) if f.name != "XyranBridge.jar"]
        if existing_bridge:
            conflicts.append(f"Conflicting Xyran plugin file(s): {', '.join(existing_bridge)}")

    proposed_writes.extend(["plugins/XyranBridge.jar", "plugins/DiscordSRV/config.yml", "plugins/DiscordSRV/messages.yml"])
    if not has_dsrv:
        proposed_writes.append(f"plugins/DiscordSRV-Build-{spec.server['discordsrv_version']}.jar")

    return {
        "ok": bool(not conflicts and art["path"] is not None and (is_export or detected_info["has_paper_libs"])),
        "mc_version": chosen_ver,
        "detected_mc_version": detected_info.get("mc_version"),
        "supported": True,
        "status": spec.server["status"],
        "verification_status": spec.server["verification_status"],
        "paper_ready": bool(detected_info["has_paper_libs"]),
        "root_paper_jars": detected_info.get("root_paper_jars", []),
        "java_ok": java_ok,
        "java_required": java_req,
        "artifact": art,
        "via": {"viaversion": has_via, "viabackwards": has_viaback},
        "discordsrv": has_dsrv,
        "existing_bridge": existing_bridge,
        "conflicts": conflicts,
        "evidence": detected_info.get("evidence", []),
        "proposed_writes": proposed_writes,
        "limitations": spec.server.get("limitations", []),
        "reason": conflicts[0] if conflicts else ("" if art["path"] is not None else f"Bridge artifact {art['artifact_filename']} is not built yet."),
    }


def _parse_fabric_mod_jar(jar_path: Path) -> Optional[Dict[str, Any]]:
    try:
        with zipfile.ZipFile(jar_path, "r") as zf:
            if "fabric.mod.json" not in zf.namelist():
                return None
            return json.loads(zf.read("fabric.mod.json").decode("utf-8", errors="ignore"))
    except Exception:
        return None


def inspect_client_instance(
    root: Path,
    *,
    manual_mc_version: Optional[str] = None,
    java_major: Optional[int] = None,
    dist_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Inspect a Prism Launcher or Official Minecraft Launcher Fabric instance."""
    cat = catalog.load_versions_catalog()
    conflicts: List[str] = []
    evidence: List[str] = []
    launcher = "unknown"
    detected_mc: Optional[str] = None
    fabric_loader_ver: Optional[str] = None
    mods_dir: Optional[Path] = None
    shared_profiles: List[str] = []

    meta = root / "mmc-pack.json"
    if meta.is_file() and not meta.is_symlink():
        launcher = "PrismLauncher"
        try:
            comps = {
                x["uid"]: str(x.get("version", ""))
                for x in json.loads(meta.read_text(encoding="utf-8")).get("components", [])
                if isinstance(x, dict) and "uid" in x
            }
            detected_mc = comps.get("net.minecraft") or None
            fabric_loader_ver = comps.get("net.fabricmc.fabric-loader") or None
            evidence.append(f"mmc-pack.json: mc={detected_mc}, loader={fabric_loader_ver}")
        except Exception as exc:
            conflicts.append(f"Could not parse mmc-pack.json: {exc}")
        game_dir = next((root / d for d in ("minecraft", ".minecraft") if (root / d).is_dir()), None)
        if game_dir is None:
            game_dir = root / "minecraft"
        mods_dir = game_dir / "mods"
    elif (root / "launcher_profiles.json").is_file() or (root / "versions").is_dir():
        launcher = "Minecraft Launcher"
        mods_dir = root / "mods"
        fabric_profiles: List[Tuple[str, str, str]] = []
        for vf in sorted(root.glob("versions/*/*.json")):
            if vf.is_symlink() or not vf.is_file() or vf.stat().st_size > 2_000_000:
                continue
            try:
                data = json.loads(vf.read_text(encoding="utf-8", errors="ignore"))
                pid = str(data.get("id") or vf.parent.name)
                inherits = str(data.get("inheritsFrom") or "").strip()
                libs = data.get("libraries") or []
                loader_v = ""
                for lib in libs:
                    name = str((lib or {}).get("name") or "")
                    if name.startswith("net.fabricmc:fabric-loader:"):
                        loader_v = name.split(":", 2)[2]
                        break
                if loader_v or "fabric-loader" in pid.lower():
                    mc_v = inherits
                    if not mc_v:
                        m = re.search(r"fabric-loader-[^-]+-(\d+\.\d+(?:\.\d+)?)", pid)
                        if m:
                            mc_v = m.group(1)
                    if mc_v:
                        fabric_profiles.append((pid, mc_v, loader_v or "detected"))
            except Exception:
                continue

        # Also check launcher_profiles.json for distinct gameDir sharing
        lp_file = root / "launcher_profiles.json"
        if lp_file.is_file():
            try:
                lp = json.loads(lp_file.read_text(encoding="utf-8"))
                profiles = lp.get("profiles") or {}
                no_gamedir_mc: List[str] = []
                for pinfo in profiles.values():
                    if not isinstance(pinfo, dict):
                        continue
                    lvid = str(pinfo.get("lastVersionId") or "")
                    gdir = str(pinfo.get("gameDir") or "").strip()
                    if not gdir and lvid:
                        no_gamedir_mc.append(lvid)
                if len(set(no_gamedir_mc)) > 1:
                    shared_profiles = sorted(set(no_gamedir_mc))
            except Exception:
                pass

        if fabric_profiles:
            # Prefer manual selection match if provided, else first detected profile
            chosen_prof = fabric_profiles[0]
            if manual_mc_version:
                for fp in fabric_profiles:
                    if fp[1] == manual_mc_version.strip():
                        chosen_prof = fp
                        break
            detected_mc = chosen_prof[1]
            fabric_loader_ver = chosen_prof[2]
            evidence.extend(f"profile {pid}: mc={mv}, loader={lv}" for pid, mv, lv in fabric_profiles)
            distinct_mcs = sorted({mv for _, mv, _ in fabric_profiles})
            if len(distinct_mcs) > 1:
                conflicts.append(
                    f"Multiple Fabric versions share {mods_dir} ({', '.join(distinct_mcs)}). "
                    "Use a separate gameDir or Prism instance to avoid mod conflicts."
                )

    chosen_mc = (manual_mc_version or "").strip() or detected_mc
    if manual_mc_version and detected_mc and manual_mc_version.strip() != detected_mc:
        conflicts.append(
            f"Manual selection ({manual_mc_version.strip()}) differs from detected instance Minecraft ({detected_mc})."
        )

    if not chosen_mc:
        return {
            "ok": False,
            "launcher": launcher,
            "mc_version": None,
            "detected_mc_version": detected_mc,
            "fabric_loader": fabric_loader_ver,
            "fabric_ok": False,
            "fapi_ok": False,
            "fapi_files": [],
            "duplicate_fapi": [],
            "xyran_files": [],
            "conflict_ok": False,
            "java_ok": False,
            "java_required": None,
            "artifact": None,
            "shared_profiles": shared_profiles,
            "conflicts": conflicts,
            "evidence": evidence,
            "can_auto_install": launcher == "Minecraft Launcher",
            "reason": "Could not detect Minecraft Fabric version in this folder.",
        }

    if not catalog.is_known_mc_version(chosen_mc, cat):
        return {
            "ok": False,
            "launcher": launcher,
            "mc_version": chosen_mc,
            "detected_mc_version": detected_mc,
            "fabric_loader": fabric_loader_ver,
            "fabric_ok": bool(fabric_loader_ver),
            "fapi_ok": False,
            "fapi_files": [],
            "duplicate_fapi": [],
            "xyran_files": [],
            "conflict_ok": False,
            "java_ok": False,
            "java_required": None,
            "artifact": None,
            "shared_profiles": shared_profiles,
            "conflicts": conflicts,
            "evidence": evidence,
            "can_auto_install": False,
            "reason": f"Unsupported Minecraft version '{chosen_mc}'. Supported: {', '.join(catalog.supported_mc_versions(cat))}.",
        }

    spec = catalog.get_target_spec(chosen_mc, cat)
    art = catalog.resolve_artifact_for_target("sharing", chosen_mc, dist_dir=dist_dir, catalog=cat)
    java_req = int(spec.client["java_min"])
    java_ok = (java_major is None) or (java_major >= java_req)
    if java_major is not None and not java_ok:
        conflicts.append(f"Java {java_req}+ required for Minecraft {chosen_mc} (found Java {java_major}).")

    fapi_files: List[str] = []
    other_fapi_files: List[str] = []
    xyran_files: List[str] = []
    other_xyran_files: List[str] = []
    if mods_dir and mods_dir.is_dir():
        for jar in sorted(mods_dir.glob("*.jar")):
            if jar.is_symlink():
                continue
            mod_meta = _parse_fabric_mod_jar(jar)
            mod_id = str((mod_meta or {}).get("id") or "")
            if mod_id == "fabric-api" or jar.name.startswith("fabric-api-"):
                depends_mc = str(((mod_meta or {}).get("depends") or {}).get("minecraft") or "")
                if f"+{chosen_mc}." in jar.name or f"+{chosen_mc}" in jar.name or depends_mc == chosen_mc:
                    fapi_files.append(jar.name)
                else:
                    other_fapi_files.append(jar.name)
            elif mod_id == "xyran_sharing" or "xyran" in jar.name.lower():
                xyran_files.append(jar.name)
                if jar.name != "XyranSharing.jar":
                    other_xyran_files.append(jar.name)

    if len(fapi_files) > 1 or (fapi_files and other_fapi_files):
        all_fapi = fapi_files + other_fapi_files
        conflicts.append(f"Duplicate/conflicting Fabric API JARs found in mods/: {', '.join(all_fapi)}")
    elif other_fapi_files and not fapi_files:
        conflicts.append(f"Wrong Fabric API version in mods/: {', '.join(other_fapi_files)} (need {chosen_mc})")

    if other_xyran_files:
        conflicts.append(f"Existing Xyran mod JAR(s) need review: {', '.join(other_xyran_files)}")

    fabric_ok = bool(fabric_loader_ver) and (detected_mc == chosen_mc)
    fapi_ok = len(fapi_files) == 1 and not other_fapi_files
    conflict_ok = not other_xyran_files and len(fapi_files) <= 1 and not other_fapi_files and not (
        manual_mc_version and detected_mc and manual_mc_version.strip() != detected_mc
    )
    can_auto_install = (
        (fabric_ok and not fapi_ok and not other_fapi_files)
        or (launcher == "Minecraft Launcher" and (not fabric_ok or not fapi_ok) and not other_fapi_files)
    )

    return {
        "ok": bool(fabric_ok and fapi_ok and conflict_ok and java_ok and art["path"] is not None),
        "launcher": launcher,
        "mc_version": chosen_mc,
        "detected_mc_version": detected_mc,
        "fabric_loader": fabric_loader_ver,
        "fabric_ok": fabric_ok,
        "fapi_ok": fapi_ok,
        "fapi_files": fapi_files,
        "duplicate_fapi": fapi_files + other_fapi_files if (len(fapi_files) > 1 or other_fapi_files) else [],
        "xyran_files": xyran_files,
        "conflict_ok": conflict_ok,
        "java_ok": java_ok,
        "java_required": java_req,
        "mods_dir": str(mods_dir) if mods_dir else "",
        "artifact": art,
        "shared_profiles": shared_profiles,
        "conflicts": conflicts,
        "evidence": evidence,
        "can_auto_install": can_auto_install,
        "reason": conflicts[0] if conflicts else ("" if art["path"] is not None else f"Client artifact {art['artifact_filename']} is not built yet."),
    }
