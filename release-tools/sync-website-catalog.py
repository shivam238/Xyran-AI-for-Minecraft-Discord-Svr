#!/usr/bin/env python3
"""Generate website/src/data/compatibility.ts directly from compatibility/versions.json & matrix.json."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSIONS_PATH = ROOT / "compatibility/versions.json"
MATRIX_PATH = ROOT / "compatibility/test-matrix/matrix.json"
OUT_PATH = ROOT / "website/src/data/compatibility.ts"


def main() -> int:
    versions = json.loads(VERSIONS_PATH.read_text("utf-8"))
    matrix = json.loads(MATRIX_PATH.read_text("utf-8")) if MATRIX_PATH.is_file() else {"pairs": []}

    meta = {
        "schemaVersion": versions.get("schema_version", 1),
        "edition": versions.get("edition", "community"),
        "xyranAppVersion": versions.get("xyran_app_version", "0.2.0"),
        "xyranProtocol": versions.get("xyran_protocol", 1),
        "bridgeVersion": versions.get("bridge_version", "2.3.0"),
        "sharingVersion": versions.get("sharing_version", "1.2.0"),
        "defaultTarget": versions.get("default_target", "26.3"),
    }

    targets = []
    for mc in versions.get("target_order", []):
        entry = (versions.get("versions") or {}).get(mc)
        if not entry:
            continue
        srv = entry.get("server") or {}
        cli = entry.get("client") or {}
        targets.append({
            "mcVersion": mc,
            "mcProtocol": entry.get("mc_protocol"),
            "family": entry.get("family"),
            "unobfuscated": bool(entry.get("unobfuscated", False)),
            "javaMin": cli.get("java_min") or srv.get("java_min") or 21,
            "serverJavaMin": srv.get("java_min") or 21,
            "clientJavaMin": cli.get("java_min") or 21,
            "paperBuild": srv.get("paper_build"),
            "fabricLoaderMin": cli.get("fabric_loader_min"),
            "fabricLoaderPinned": cli.get("fabric_loader_pinned"),
            "fabricApiVersion": cli.get("fabric_api_version"),
            "viaVersionMin": srv.get("viaversion_min"),
            "viaBackwardsMin": srv.get("viabackwards_min"),
            "bridgeJar": srv.get("artifact_filename"),
            "sharingJar": cli.get("artifact_filename"),
            "bridgeSha256": srv.get("sha256") or "",
            "sharingSha256": cli.get("sha256") or "",
            "serverStatus": srv.get("status", "planned"),
            "clientStatus": cli.get("status", "planned"),
            "serverVerification": srv.get("verification_status", "planned"),
            "clientVerification": cli.get("verification_status", "planned"),
            "limitations": list(dict.fromkeys([*(srv.get("limitations") or []), *(cli.get("limitations") or [])])),
        })

    pairs = []
    for p in (matrix.get("pairs") or []):
        feats = p.get("features") or {}
        translators = p.get("translator_plugins") or []
        pairs.append({
            "serverMc": p.get("server_version") or p.get("server_mc"),
            "clientMc": p.get("client_version") or p.get("client_mc"),
            "direction": p.get("direction"),
            "translator": "native" if not translators else " + ".join(translators),
            "loginOk": feats.get("mc_join") in ("wire_verified", "baseline_verified"),
            "pluginChannelOk": feats.get("custom_payload") in ("wire_verified", "baseline_verified"),
            "status": p.get("verification_status") or p.get("status") or "planned",
            "notes": p.get("notes") or "",
        })

    ts = (
        "// Auto-generated from compatibility/versions.json and compatibility/test-matrix/matrix.json.\n"
        "// Run: python3 release-tools/sync-website-catalog.py\n\n"
        "export interface McTargetInfo {\n"
        "  mcVersion: string;\n"
        "  mcProtocol: number;\n"
        "  family: string;\n"
        "  unobfuscated: boolean;\n"
        "  javaMin: number;\n"
        "  serverJavaMin: number;\n"
        "  clientJavaMin: number;\n"
        "  paperBuild: number;\n"
        "  fabricLoaderMin: string;\n"
        "  fabricLoaderPinned: string;\n"
        "  fabricApiVersion: string;\n"
        "  viaVersionMin: string;\n"
        "  viaBackwardsMin: string;\n"
        "  bridgeJar: string;\n"
        "  sharingJar: string;\n"
        "  bridgeSha256: string;\n"
        "  sharingSha256: string;\n"
        "  serverStatus: string;\n"
        "  clientStatus: string;\n"
        "  serverVerification: string;\n"
        "  clientVerification: string;\n"
        "  limitations: string[];\n"
        "}\n\n"
        "export interface CompatibilityPair {\n"
        "  serverMc: string;\n"
        "  clientMc: string;\n"
        "  direction: string;\n"
        "  translator: string;\n"
        "  loginOk: boolean;\n"
        "  pluginChannelOk: boolean;\n"
        "  status: string;\n"
        "  notes: string;\n"
        "}\n\n"
        f"export const CATALOG_META = {json.dumps(meta, indent=2)} as const;\n\n"
        f"export const MC_TARGETS: McTargetInfo[] = {json.dumps(targets, indent=2)};\n\n"
        f"export const COMPATIBILITY_MATRIX: CompatibilityPair[] = {json.dumps(pairs, indent=2)};\n"
    )
    OUT_PATH.write_text(ts, encoding="utf-8")
    print(f"Wrote {OUT_PATH} ({len(targets)} targets, {len(pairs)} matrix pairs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
