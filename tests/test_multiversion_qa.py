"""Multi-version catalog, resolver, updater, installer safety, and performance QA tests."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from compatibility import catalog as compat_catalog  # noqa: E402
from compatibility import resolver as compat_resolver  # noqa: E402
from deployment import controller  # noqa: E402
from fixtures.synthetic_env import create_ed25519_keypair  # noqa: E402
from updater import release as rel  # noqa: E402


def _make_fake_jar(path: Path, mc_version: str | None = None, component: str = "sharing") -> Path:
    import zipfile

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("ai/xyran/common/protocol/ProtocolConstants.class", b"\xca\xfe\xba\xbe")
        if component == "sharing":
            zf.writestr(
                "fabric.mod.json",
                json.dumps(
                    {
                        "schemaVersion": 1,
                        "id": "xyran_sharing",
                        "version": "1.2.0",
                        "depends": {"minecraft": mc_version or "26.3"},
                    }
                ),
            )
            zf.writestr("ai/xyran/client/Sharing.class", b"\xca\xfe\xba\xbe")
        else:
            zf.writestr("paper-plugin.yml", f"name: XyranBridge\napi-version: '{mc_version or '26.3'}'\n")
            zf.writestr("ai/xyran/Bridge.class", b"\xca\xfe\xba\xbe")
    return path


class MultiVersionQaTests(unittest.TestCase):
    def test_catalog_exact_versions_and_reject_unknown(self) -> None:
        versions = compat_catalog.supported_mc_versions()
        self.assertEqual(
            versions,
            ["26.3", "26.2", "26.1.2", "1.21.11", "1.21.8", "1.21.4", "1.21.1", "1.20.1"],
        )
        for ver in versions:
            spec = compat_catalog.get_target_spec(ver)
            self.assertEqual(spec.mc_version, ver)
            self.assertEqual(spec.server["protocol"], 1)
            self.assertEqual(spec.client["protocol"], 1)
        for unknown in ("26.4", "1.21.99", "1.19.4", "", "latest"):
            self.assertFalse(compat_catalog.is_known_mc_version(unknown))
            with self.assertRaises(ValueError):
                compat_catalog.get_target_spec(unknown)

    def test_resolver_detects_duplicate_fapi_and_shared_profiles(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            dotmc = root / ".minecraft"
            (dotmc / "versions" / "fabric-loader-0.20.1-1.21.4").mkdir(parents=True)
            (dotmc / "versions" / "fabric-loader-0.20.1-1.21.4" / "fabric-loader-0.20.1-1.21.4.json").write_text(
                json.dumps({"inheritsFrom": "1.21.4"}), encoding="utf-8"
            )
            (dotmc / "launcher_profiles.json").write_text(
                json.dumps(
                    {
                        "profiles": {
                            "p1": {"name": "Fabric 1.21.4", "lastVersionId": "fabric-loader-0.20.1-1.21.4"},
                            "p2": {"name": "Fabric 26.3", "lastVersionId": "fabric-loader-0.20.1-26.3"},
                        }
                    }
                ),
                encoding="utf-8",
            )
            mods = dotmc / "mods"
            mods.mkdir(parents=True)
            (mods / "fabric-api-0.119.4+1.21.4.jar").write_bytes(b"zip1")
            (mods / "fabric-api-0.169.4+26.3.jar").write_bytes(b"zip2")

            fake_dist = root / "dist"
            _make_fake_jar(fake_dist / "XyranSharing-1.21.4.jar", "1.21.4", "sharing")

            info = compat_resolver.inspect_client_instance(
                dotmc, manual_mc_version="1.21.4", java_major=21, dist_dir=fake_dist
            )
            self.assertFalse(info["conflict_ok"])
            self.assertTrue(info["duplicate_fapi"])
            self.assertTrue(info["shared_profiles"])

            # Isolated profile helper leaves original .minecraft mods untouched
            isolated = controller.create_isolated_client_gamedir(dotmc, mc_version="1.21.4")
            self.assertNotEqual(isolated.resolve(), dotmc.resolve())
            self.assertTrue((mods / "fabric-api-0.119.4+1.21.4.jar").exists())
            self.assertTrue((mods / "fabric-api-0.169.4+26.3.jar").exists())

    def test_server_inspection_cross_version_plugins(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            srv = Path(td) / "paper-1.20.1"
            (srv / "plugins").mkdir(parents=True)
            (srv / "libraries" / "io" / "papermc" / "paper" / "paper-api" / "1.20.1-R0.1-SNAPSHOT").mkdir(parents=True)
            (
                srv
                / "libraries"
                / "io"
                / "papermc"
                / "paper"
                / "paper-api"
                / "1.20.1-R0.1-SNAPSHOT"
                / "paper-api-1.20.1-R0.1-SNAPSHOT.jar"
            ).write_bytes(b"lib")
            (srv / "paper.yml").write_text("config-version: 27\n", encoding="utf-8")
            (srv / "version_history.json").write_text(
                json.dumps({"currentVersion": "1.20.1-196-ver/1.20.1@123456"}), encoding="utf-8"
            )
            (srv / "plugins" / "ViaVersion-5.13.0.jar").write_bytes(b"vv")
            (srv / "plugins" / "ViaBackwards-5.13.0.jar").write_bytes(b"vb")
            (srv / "plugins" / "DiscordSRV-Build-1.30.5.jar").write_bytes(b"dsrv")

            fake_dist = Path(td) / "dist"
            _make_fake_jar(fake_dist / "XyranBridge-1.20.1.jar", "1.20.1", "bridge")

            info = compat_resolver.resolve_server_target(srv, java_major=17, dist_dir=fake_dist)
            self.assertTrue(info["ok"])
            self.assertEqual(info["detected_mc_version"], "1.20.1")
            self.assertTrue(info["via"]["viaversion"])
            self.assertTrue(info["via"]["viabackwards"])
            self.assertTrue(info["discordsrv"])
            self.assertTrue(info["java_ok"])
            self.assertEqual(info["artifact"]["artifact_filename"], "XyranBridge-1.20.1.jar")

            # Never resolves an unknown server MC version
            info_bad = compat_resolver.resolve_server_target(srv, manual_mc_version="1.18.2", java_major=17, dist_dir=fake_dist)
            self.assertFalse(info_bad["supported"])

    def test_updater_enforces_compatible_minecraft_and_min_installer_and_checksums(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            priv, pub = create_ed25519_keypair(tmp / "keys")
            rdir = tmp / "rel"
            rdir.mkdir()
            (rdir / "worker.mjs").write_text("// worker\n", encoding="utf-8")
            _make_fake_jar(rdir / "XyranBridge-1.21.4.jar", "1.21.4", "bridge")
            _make_fake_jar(rdir / "XyranBridge.jar", "26.3", "bridge")
            self.assertEqual(
                rel.main(
                    [
                        "sign",
                        "--release-dir", str(rdir),
                        "--private-key", str(priv),
                        "--version", "0.2.0",
                        "--channel", "stable",
                        "--protocol", "1",
                        "--compatible-minecraft", "1.21.4",
                        "--min-installer-version", "0.2.0",
                        "--notes", "test release",
                    ]
                ),
                0,
            )

            target = tmp / "target"
            (target / "plugins").mkdir(parents=True)
            (target / "plugins" / "XyranBridge.jar").write_bytes(b"existing-good-bridge")

            # Mismatched Minecraft target rejected; existing file preserved
            rc_mc = rel.main(
                [
                    "apply",
                    "--release-dir", str(rdir),
                    "--target-dir", str(target),
                    "--public-key", str(pub),
                    "--layout", "server",
                    "--minecraft-version", "26.3",
                    "--installer-version", "0.2.0",
                ]
            )
            self.assertNotEqual(rc_mc, 0)
            self.assertEqual((target / "plugins" / "XyranBridge.jar").read_bytes(), b"existing-good-bridge")

            # Older installer rejected; existing file preserved
            rc_inst = rel.main(
                [
                    "apply",
                    "--release-dir", str(rdir),
                    "--target-dir", str(target),
                    "--public-key", str(pub),
                    "--layout", "server",
                    "--minecraft-version", "1.21.4",
                    "--installer-version", "0.1.0",
                ]
            )
            self.assertNotEqual(rc_inst, 0)
            self.assertEqual((target / "plugins" / "XyranBridge.jar").read_bytes(), b"existing-good-bridge")

            # Corrupted artifact rejected and existing bridge preserved
            (rdir / "XyranBridge-1.21.4.jar").write_bytes(b"corrupted-download-bytes")
            rc_corrupt = rel.main(
                [
                    "apply",
                    "--release-dir", str(rdir),
                    "--target-dir", str(target),
                    "--public-key", str(pub),
                    "--layout", "server",
                    "--minecraft-version", "1.21.4",
                    "--installer-version", "0.2.0",
                ]
            )
            self.assertNotEqual(rc_corrupt, 0)
            self.assertEqual((target / "plugins" / "XyranBridge.jar").read_bytes(), b"existing-good-bridge")

            # Fix artifact back -> exact match apply succeeds cleanly
            _make_fake_jar(rdir / "XyranBridge-1.21.4.jar", "1.21.4", "bridge")
            rc_ok = rel.main(
                [
                    "apply",
                    "--release-dir", str(rdir),
                    "--target-dir", str(target),
                    "--public-key", str(pub),
                    "--layout", "server",
                    "--minecraft-version", "1.21.4",
                    "--installer-version", "0.2.0",
                ]
            )
            self.assertEqual(rc_ok, 0)
            self.assertEqual((target / "plugins" / "XyranBridge.jar").read_bytes(), (rdir / "XyranBridge-1.21.4.jar").read_bytes())

    def test_worker_latency_benchmark_under_workerd(self) -> None:
        """Benchmark 20 local status requests against workerd when available."""
        import shutil
        import socket
        import subprocess
        import time
        import urllib.request

        workerd = ROOT / "worker/node_modules/.bin/workerd"
        worker_mjs = ROOT / "dist/worker.mjs"
        if not workerd.is_file() or not worker_mjs.is_file():
            self.skipTest("workerd binary or dist/worker.mjs unavailable")

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = int(s.getsockname()[1])

        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            (base / "data").mkdir()
            (base / "worker.mjs").write_bytes(worker_mjs.read_bytes())
            monitor_key = "c" * 64
            cfg = base / "cfg.capnp"
            cfg.write_text(
                f'''using Workerd = import "/workerd/workerd.capnp";
const config :Workerd.Config = (
  services = [
    (name = "data", disk = (path = "data", writable = true)),
    (name = "xyran", worker = (
      modules = [(name = "worker.mjs", esModule = embed "worker.mjs")],
      compatibilityDate = "2026-06-01",
      bindings = [
        (name = "SMP", durableObjectNamespace = "Xyran"),
        (name = "ACTIVE", text = "true"),
        (name = "GENERATION", text = "1"),
        (name = "INSTALL_ID", text = "bench-01"),
        (name = "PAPER_KEY", text = "{'a'*64}"),
        (name = "VISION_KEY", text = "{'b'*64}"),
        (name = "MONITOR_KEY", text = "{monitor_key}"),
        (name = "DISCORD_TOKEN", text = "virtual-bot-token"),
        (name = "BOT_ID", text = "100000000000000001"),
        (name = "BRIDGE", text = "100000000000000002"),
        (name = "OWNER_ID", text = "100000000000000003"),
        (name = "GUILD", text = "100000000000000004"),
        (name = "CHANNEL", text = "100000000000000005"),
        (name = "TRIGGER", text = "xyran"),
        (name = "MODEL", text = "@cf/meta/llama-3.1-8b-instruct-fp8-fast"),
        (name = "CONTEXT", json = "3000"),
        (name = "OUTPUT", json = "128"),
        (name = "DAYS", json = "7"),
        (name = "DAILY", json = "200"),
        (name = "BUDGET", json = "7800"),
      ],
      durableObjectNamespaces = [(className = "Xyran", uniqueKey = "bench", enableSql = true)],
      durableObjectStorage = (localDisk = "data"),
    )),
  ],
  sockets = [
    (name = "http", address = "127.0.0.1:{port}", http = (), service = "xyran"),
  ],
);
''',
                encoding="utf-8",
            )
            proc = subprocess.Popen(
                [str(workerd), "serve", str(cfg)],
                cwd=str(base),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            try:
                latencies_ms = []
                headers = {"Authorization": f"Bearer {monitor_key}"}
                deadline = time.monotonic() + 8.0
                while time.monotonic() < deadline:
                    if proc.poll() is not None:
                        err_txt = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
                        raise AssertionError(f"workerd exited early ({proc.returncode}): {err_txt}")
                    try:
                        req = urllib.request.Request(f"http://127.0.0.1:{port}/community/v1/status", headers=headers)
                        with urllib.request.urlopen(req, timeout=1.0) as r:
                            if r.status == 200:
                                break
                    except Exception:
                        time.sleep(0.1)
                for _ in range(20):
                    t0 = time.perf_counter()
                    req = urllib.request.Request(f"http://127.0.0.1:{port}/community/v1/status", headers=headers)
                    with urllib.request.urlopen(req, timeout=2.0) as r:
                        self.assertEqual(r.status, 200)
                        body = json.loads(r.read().decode("utf-8"))
                        self.assertEqual(body.get("install_id"), "bench-01")
                        self.assertEqual(body.get("protocol"), 1)
                    latencies_ms.append((time.perf_counter() - t0) * 1000.0)
                avg_ms = sum(latencies_ms) / len(latencies_ms)
                p95_ms = sorted(latencies_ms)[18]
                self.assertLess(avg_ms, 100.0)
                print(f"\n[Benchmark] workerd 20x /community/v1/status: avg={avg_ms:.2f}ms p95={p95_ms:.2f}ms")
            finally:
                proc.terminate()
                proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
