"""Synthetic local Minecraft server, Fabric client, and Ed25519 key fixtures for offline tests."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Tuple

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def create_paper_server_fixture(root: Path, with_existing_discordsrv: bool = False) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    paper_dir = root / "libraries/io/papermc/paper/paper-api/26.3-R0.1-SNAPSHOT"
    paper_dir.mkdir(parents=True, exist_ok=True)
    (paper_dir / "paper-api-26.3-R0.1-SNAPSHOT.jar").write_bytes(b"PK\x05\x06" + b"\x00" * 18)

    (root / "plugins").mkdir(exist_ok=True)
    (root / "world").mkdir(exist_ok=True)
    (root / "world/level.dat").write_bytes(b"synthetic-world-data")
    (root / "plugins/UnrelatedPlugin.jar").write_bytes(b"unrelated-plugin")

    if with_existing_discordsrv:
        repo_root = Path(__file__).resolve().parents[1]
        dsrv_src = repo_root / ".build/upstream/discordsrv.jar"
        if dsrv_src.is_file():
            (root / "plugins/DiscordSRV-Build-1.30.5.jar").write_bytes(dsrv_src.read_bytes())
        dsrv_cfg_dir = root / "plugins/DiscordSRV"
        dsrv_cfg_dir.mkdir(parents=True, exist_ok=True)
        (dsrv_cfg_dir / "config.yml").write_text(
            "BotToken: old_token\nCustomOwnerSetting: keep-me-intact\nChannels:\n  global: '0000'\n  staff: '9999'\n",
            encoding="utf-8",
        )
    return root


def create_prism_fabric_fixture(root: Path, with_fabric_api: bool = True, mc_version: str = "26.3") -> Path:
    root.mkdir(parents=True, exist_ok=True)
    pack = {
        "components": [
            {"uid": "net.minecraft", "version": mc_version},
            {"uid": "net.fabricmc.fabric-loader", "version": "0.19.0"},
        ]
    }
    (root / "mmc-pack.json").write_text(json.dumps(pack), encoding="utf-8")
    mods = root / "minecraft/mods"
    mods.mkdir(parents=True, exist_ok=True)
    if with_fabric_api:
        with zipfile.ZipFile(mods / f"fabric-api-0.169.0+{mc_version}.jar", "w") as zf:
            zf.writestr("fabric.mod.json", '{"id":"fabric-api"}')
    return root


def create_ed25519_keypair(directory: Path) -> Tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    priv = Ed25519PrivateKey.generate()
    pub = priv.public_key()
    priv_path = directory / "test_ed25519_priv.pem"
    pub_path = directory / "test_ed25519_pub.pem"
    priv_path.write_bytes(
        priv.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    pub_path.write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return priv_path, pub_path
