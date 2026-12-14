"""Tests for updater.release: Ed25519 signing, verification, server/flat layouts, tamper rejection & rollback."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fixtures.synthetic_env import create_ed25519_keypair, create_paper_server_fixture
from updater import release


class UpdaterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="xyran-upd-test-")
        self.base = Path(self.tmp.name)
        self.priv, self.pub = create_ed25519_keypair(self.base / "keys")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _make_release(self, version: str, body_tag: str, inst_id: str | None = None, channel: str = "stable", protocol: int = 1) -> Path:
        rdir = self.base / f"rel-{version}"
        rdir.mkdir(parents=True, exist_ok=True)
        (rdir / "worker.mjs").write_text(f"// worker {version} {body_tag}\n", encoding="utf-8")
        (rdir / "XyranBridge.jar").write_bytes(f"JAR-{version}-{body_tag}".encode())
        (rdir / "XyranSharing.jar").write_bytes(f"CLIENT-{version}-{body_tag}".encode())
        argv = [
            "sign",
            "--release-dir", str(rdir),
            "--private-key", str(self.priv),
            "--version", version,
            "--channel", channel,
            "--protocol", str(protocol),
            "--notes", f"Release {version}",
        ]
        if inst_id:
            argv.extend(["--installation-id", inst_id])
        rc = release.main(argv)
        self.assertEqual(rc, 0)
        return rdir

    def test_flat_sign_verify_apply_rollback_and_tamper_rejection(self) -> None:
        rel1 = self._make_release("0.1.0", "first")
        rel2 = self._make_release("0.2.0", "second")
        target = self.base / "flat-target"
        target.mkdir()

        # Apply v0.1.0
        self.assertEqual(
            release.main(["apply", "--release-dir", str(rel1), "--target-dir", str(target), "--public-key", str(self.pub)]),
            0,
        )
        self.assertIn("0.1.0", (target / "worker.mjs").read_text(encoding="utf-8"))

        # Discover feed shows update available for 0.2.0
        feed = release.discover_feed(rel2, self.pub, expected_channel="stable", expected_protocol=1, current_version="0.1.0")
        self.assertTrue(feed["update_available"])
        self.assertEqual(feed["version"], "0.2.0")

        # Apply v0.2.0
        self.assertEqual(
            release.main(["apply", "--release-dir", str(rel2), "--target-dir", str(target), "--public-key", str(self.pub)]),
            0,
        )
        self.assertIn("0.2.0", (target / "worker.mjs").read_text(encoding="utf-8"))

        # Downgrade to v0.1.0 refused
        with self.assertRaises(release.UpdaterError):
            release.verify_release_bundle(rel1, rel1 / "manifest.json", rel1 / "manifest.json.sig", self.pub, current_version="0.2.0")

        # Rollback restores v0.1.0
        self.assertEqual(release.main(["rollback", "--target-dir", str(target)]), 0)
        self.assertIn("0.1.0", (target / "worker.mjs").read_text(encoding="utf-8"))

        # Signature corruption rejected
        bad_sig_rel = self._make_release("0.3.0", "corrupt")
        sig_bytes = bytearray((bad_sig_rel / "manifest.json.sig").read_bytes())
        sig_bytes[0] ^= 0xFF
        (bad_sig_rel / "manifest.json.sig").write_bytes(bytes(sig_bytes))
        with self.assertRaises(release.UpdaterError):
            release.verify_release_bundle(bad_sig_rel, bad_sig_rel / "manifest.json", bad_sig_rel / "manifest.json.sig", self.pub)

        # Artifact tampering rejected
        tampered = self._make_release("0.4.0", "tampered")
        (tampered / "XyranBridge.jar").write_bytes(b"EVIL")
        with self.assertRaises(release.UpdaterError):
            release.verify_release_bundle(tampered, tampered / "manifest.json", tampered / "manifest.json.sig", self.pub)

        # Wrong installation ID rejected
        bound_rel = self._make_release("0.5.0", "bound", inst_id="inst-A")
        with self.assertRaises(release.UpdaterError):
            release.verify_release_bundle(bound_rel, bound_rel / "manifest.json", bound_rel / "manifest.json.sig", self.pub, expected_installation_id="inst-B")

    def test_server_layout_preserves_keys_worlds_and_auto_rollbacks_on_fault(self) -> None:
        srv = create_paper_server_fixture(self.base / "srv", with_existing_discordsrv=True)
        (srv / "plugins/XyranBridge").mkdir(parents=True, exist_ok=True)
        (srv / "plugins/XyranBridge/bridge.key").write_text("a" * 64, encoding="utf-8")
        (srv / "plugins/XyranBridge/vision.key").write_text("b" * 64, encoding="utf-8")
        (srv / "plugins/XyranBridge.jar").write_bytes(b"OLD-BRIDGE")
        (srv / ".xyran").mkdir(exist_ok=True)
        (srv / ".xyran/receipt.json").write_text(
            json.dumps({"install_id": "1" * 32, "version": "0.1.0", "account": "2" * 32}),
            encoding="utf-8",
        )

        rel2 = self._make_release("0.2.0", "srv2")
        self.assertEqual(
            release.main([
                "apply",
                "--release-dir", str(rel2),
                "--target-dir", str(srv),
                "--public-key", str(self.pub),
                "--layout", "server",
            ]),
            0,
        )
        self.assertEqual((srv / "plugins/XyranBridge.jar").read_bytes(), b"JAR-0.2.0-srv2")
        self.assertTrue((srv / ".xyran/worker.mjs").is_file())
        # Keys, DiscordSRV, world untouched, receipt version updated
        self.assertEqual((srv / "plugins/XyranBridge/bridge.key").read_text(encoding="utf-8"), "a" * 64)
        self.assertEqual((srv / "world/level.dat").read_bytes(), b"synthetic-world-data")
        self.assertIn("keep-me-intact", (srv / "plugins/DiscordSRV/config.yml").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((srv / ".xyran/receipt.json").read_text(encoding="utf-8"))["version"], "0.2.0")

        # Simulate commit failure / power loss on v0.3.0 -> automatic rollback keeps v0.2.0
        rel3 = self._make_release("0.3.0", "srv3")
        real_replace = release.os.replace

        def fail_commit_replace(src, dst):
            if str(dst).endswith("plugins/XyranBridge.jar") or str(dst).endswith("plugins\\XyranBridge.jar"):
                raise OSError("Simulated power loss during commit")
            return real_replace(src, dst)

        with mock.patch.object(release.os, "replace", side_effect=fail_commit_replace):
            rc_fail = release.main([
                "apply",
                "--release-dir", str(rel3),
                "--target-dir", str(srv),
                "--public-key", str(self.pub),
                "--layout", "server",
            ])
            self.assertEqual(rc_fail, 1)
        self.assertEqual((srv / "plugins/XyranBridge.jar").read_bytes(), b"JAR-0.2.0-srv2")


if __name__ == "__main__":
    unittest.main()
