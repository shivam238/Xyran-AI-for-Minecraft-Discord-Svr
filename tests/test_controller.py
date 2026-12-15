"""Tests for deployment.controller: isolation, install, resume, rollback, uninstall, Discord & providers."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from deployment import controller
from fixtures.synthetic_env import create_paper_server_fixture, create_prism_fabric_fixture


class ControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="xyran-ctrl-test-")
        self.base = Path(self.tmp.name)

    def tearDown(self) -> None:
        if controller.PROFILE is not None:
            controller.PROFILE.cleanup()
            controller.PROFILE = None
        self.tmp.cleanup()

    def test_protected_identities_and_paths_rejected(self) -> None:
        # Must reject relative traversal and symlinks
        with self.assertRaises(ValueError):
            controller.folder(str(self.base / "../escape"))
        link_path = self.base / "symlink_dir"
        target_dir = self.base / "real_dir"
        target_dir.mkdir()
        link_path.symlink_to(target_dir)
        with self.assertRaises(ValueError):
            controller.folder(str(link_path))

        # Protected folder hashes from deployment/protection.json
        self.assertTrue(
            controller.is_protected_folder(
                Path("/home/darkeeidea/Development/projects/ai-projects/mcserver.xyran_ai")
            )
        )
        # Normal synthetic folder is allowed
        self.assertFalse(controller.is_protected_folder(target_dir))

    def test_client_install_and_version_checks(self) -> None:
        inst = create_prism_fabric_fixture(self.base / "prism-ok", with_fabric_api=True, mc_version="26.3")
        res = controller.client(str(inst))
        self.assertEqual(res["Fabric client"], "Installed")
        self.assertTrue((inst / "minecraft/mods/XyranSharing.jar").is_file())

        # Supported multi-version Fabric 1.21.4 installs cleanly
        ok_1214 = create_prism_fabric_fixture(self.base / "prism-1214", with_fabric_api=True, mc_version="1.21.4")
        res_1214 = controller.client(str(ok_1214))
        self.assertEqual(res_1214["Fabric client"], "Installed")
        self.assertTrue((ok_1214 / "minecraft/mods/XyranSharing.jar").is_file())

        # Unsupported Minecraft version rejected
        bad_ver = create_prism_fabric_fixture(self.base / "prism-old", with_fabric_api=True, mc_version="1.19.4")
        with self.assertRaises(ValueError):
            controller.client(str(bad_ver))

        # Missing Fabric API rejected
        no_api = create_prism_fabric_fixture(self.base / "prism-noapi", with_fabric_api=False, mc_version="26.3")
        with self.assertRaises(ValueError):
            controller.client(str(no_api))

        # Auto-install helpers: mocked Fabric Meta + Modrinth SHA-512 verified installation
        import hashlib
        import io
        official_mc = self.base / "official-mc"
        official_mc.mkdir()
        (official_mc / "launcher_profiles.json").write_text('{"profiles":{}}', encoding="utf-8")
        fake_fapi = b"synthetic-fabric-api-26.3-jar-bytes"
        fake_sha512 = hashlib.sha512(fake_fapi).hexdigest()

        class _Resp:
            def __init__(self, data: bytes) -> None:
                self._buf = io.BytesIO(data)
            def read(self, n: int = -1) -> bytes:
                return self._buf.read(n)
            def __enter__(self) -> "_Resp":
                return self
            def __exit__(self, *a: object) -> None:
                return None

        def _fake_open(self_opener: object, req: object, timeout: int = 20) -> _Resp:
            url = req.full_url  # type: ignore[attr-defined]
            if "versions/loader/26.3/0.20.1/profile/json" in url:
                return _Resp(json.dumps({"id": "fabric-loader-0.20.1-26.3", "inheritsFrom": "26.3"}).encode("utf-8"))
            if "versions/loader/26.3" in url:
                return _Resp(json.dumps([{"loader": {"version": "0.20.1", "stable": True}}]).encode("utf-8"))
            if "api.modrinth.com" in url:
                return _Resp(json.dumps([{
                    "version_number": "0.169.0+26.3",
                    "files": [{
                        "primary": True,
                        "filename": "fabric-api-0.169.0+26.3.jar",
                        "url": "https://cdn.modrinth.com/data/P7dR8mSH/versions/test/fabric-api-0.169.0+26.3.jar",
                        "hashes": {"sha512": fake_sha512},
                    }],
                }]).encode("utf-8"))
            if "cdn.modrinth.com" in url:
                return _Resp(fake_fapi)
            raise ValueError(url)

        with mock.patch("deployment.controller.build_opener", return_value=type("_O", (), {"open": _fake_open})()):
            prof_id = controller.install_fabric_loader_official(str(official_mc))
            self.assertEqual(prof_id, "fabric-loader-0.20.1-26.3")
            self.assertTrue((official_mc / "versions/fabric-loader-0.20.1-26.3/fabric-loader-0.20.1-26.3.json").is_file())
            fapi_res = controller.install_fabric_api(str(official_mc))
            self.assertEqual(fapi_res["status"], "Installed")
            self.assertTrue((official_mc / "mods/fabric-api-0.169.0+26.3.jar").is_file())
            # client() now succeeds cleanly on official .minecraft too!
            c_res = controller.client(str(official_mc))
            self.assertEqual(c_res["Fabric client"], "Installed")

    def test_auto_install_paper_and_wrangler(self) -> None:
        import hashlib
        import io

        empty_srv = self.base / "new-paper"
        empty_srv.mkdir()
        fake_paper = b"synthetic-paper-26.3-jar"
        fake_sha256 = hashlib.sha256(fake_paper).hexdigest()

        with self.assertRaises(ValueError):
            controller.setup_paper_server(str(empty_srv), accept_eula=False)

        class _Resp:
            def __init__(self, data: bytes) -> None:
                self._buf = io.BytesIO(data)
            def read(self, n: int = -1) -> bytes:
                return self._buf.read(n)
            def __enter__(self) -> "_Resp":
                return self
            def __exit__(self, *a: object) -> None:
                return None

        def _fake_open(self_opener: object, req: object, timeout: int = 20) -> _Resp:
            url = req.full_url  # type: ignore[attr-defined]
            if "fill.papermc.io/v3" in url:
                return _Resp(json.dumps([{
                    "channel": "STABLE",
                    "downloads": {
                        "server:default": {
                            "url": f"https://fill-data.papermc.io/v1/objects/{fake_sha256}/paper-26.3-277.jar",
                            "checksums": {"sha256": fake_sha256},
                        }
                    },
                }]).encode("utf-8"))
            if "fill-data.papermc.io" in url:
                return _Resp(fake_paper)
            raise ValueError(url)

        class _FakeProc:
            def __init__(self, *a: object, **kw: object) -> None:
                self.stdout = io.StringIO("[20:00:00 INFO]: Done (1.0s)! For help, type \"help\"\n")
                self.stdin = io.StringIO()
                # Create libraries/io/papermc/paper/paper-api/paper-api-26.3.jar cleanly
                libs = empty_srv / "libraries/io/papermc/paper/paper-api"
                libs.mkdir(parents=True, exist_ok=True)
                (libs / "paper-api-26.3.jar").write_bytes(b"api")
            def poll(self) -> int:
                return 0
            def terminate(self) -> None:
                return None
            def wait(self, timeout: int = 30) -> int:
                return 0

        with mock.patch("deployment.controller.detect_java_version", return_value=(25, 'openjdk "25"')), \
             mock.patch("deployment.controller.build_opener", return_value=type("_O", (), {"open": _fake_open})()), \
             mock.patch("deployment.controller.shutil.which", side_effect=lambda x: f"/usr/bin/{x}" if x in ("java", "node", "npm") else None), \
             mock.patch("deployment.controller.subprocess.Popen", _FakeProc):
            res = controller.setup_paper_server(str(empty_srv), accept_eula=True)
            self.assertEqual(res["Paper 26.3"], "Initialized")
            self.assertTrue(controller.paper(empty_srv))

        # Verify ensure_wrangler_installed installs into _user_runtime_dir without requiring bundled node binary
        rt_dir = self.base / "user_rt"
        def _fake_npm_run(cmd: list[str], **kw: object) -> object:
            w_js = rt_dir / "node_modules/wrangler/bin/wrangler.js"
            w_js.parent.mkdir(parents=True, exist_ok=True)
            w_js.write_text("// wrangler", encoding="utf-8")
            return type("_R", (), {"returncode": 0})()

        with mock.patch("deployment.controller._runtime_candidates", return_value=[rt_dir]), \
             mock.patch("deployment.controller._user_runtime_dir", return_value=rt_dir), \
             mock.patch("deployment.controller.ROOT", self.base / "missing_repo"), \
             mock.patch("deployment.controller.BUNDLE", self.base / "missing_bundle"), \
             mock.patch("pathlib.Path.cwd", return_value=self.base / "missing_repo"), \
             mock.patch("deployment.controller.shutil.which", side_effect=lambda x: f"/usr/bin/{x}" if x in ("node", "npm") else None), \
             mock.patch("deployment.controller.subprocess.run", side_effect=_fake_npm_run):
            nb, wj = controller.ensure_wrangler_installed()
            self.assertEqual(Path(nb), Path("/usr/bin/node"))
            self.assertEqual(wj, rt_dir / "node_modules/wrangler/bin/wrangler.js")
            self.assertTrue(wj.exists())

        # Verify read-only cli(["whoami", ...]) retries transient fetch failures cleanly
        prof = tempfile.TemporaryDirectory(prefix="xyran-retry-test-")
        attempts = {"n": 0}
        class _WhoamiProc:
            def __init__(self, *a: object, **kw: object) -> None:
                attempts["n"] += 1
                self.n = attempts["n"]
                self.returncode = 1 if self.n == 1 else 0
            def communicate(self, timeout: int = 400) -> tuple[str, str]:
                if self.n == 1:
                    return ("", "A fetch request failed, likely due to a connectivity issue.")
                return (json.dumps({"accounts": [{"id": "a" * 32, "name": "RetryAcct"}]}), "")
        old_prof = controller.PROFILE
        controller.PROFILE = prof
        try:
            with mock.patch("deployment.controller._wrangler_paths", return_value=(Path("/usr/bin/node"), Path("/tmp/w.js"))), \
                 mock.patch("deployment.controller.subprocess.Popen", _WhoamiProc), \
                 mock.patch("deployment.controller.time.sleep"):
                accts = controller.accounts()
                self.assertEqual(accts, [("a" * 32, "RetryAcct")])
                self.assertEqual(attempts["n"], 2)
                prereq = controller.check_cloudflare_prerequisites("a" * 32, known_accounts=accts)
                self.assertEqual(prereq["account_name"], "RetryAcct")
                self.assertEqual(attempts["n"], 2)
        finally:
            controller.PROFILE = old_prof
            prof.cleanup()

    def test_install_export_repair_rollback_and_uninstall(self) -> None:
        srv = create_paper_server_fixture(self.base / "srv", with_existing_discordsrv=True)
        acct_id = "a" * 32
        opts = {
            "account": acct_id,
            "folder": str(srv),
            "mode": "server",
            "token": "synthetic-bot-one.test.fixture",
            "relay_token": "synthetic-bot-two.test.fixture",
            "owner": "111111111111111111",
            "guild": "222222222222222222",
            "channel": "333333333333333333",
            "gemini": "synthetic-gemini-api-key-fixture",
            "trigger": "xyran",
            "display_name": "Xyran",
            "language_mode": "auto",
            "daily": "180",
            "budget": "7500",
        }

        def fake_request(url: str, auth: str | None = None, **_kw):
            if url.endswith("/users/@me"):
                bot_id = "444444444444444444" if auth and "bot-one" in auth else "555555555555555555"
                return {"id": bot_id, "bot": True, "username": "Bot"}
            if url.endswith("/oauth2/applications/@me"):
                return {"id": "444444444444444444", "flags": controller.GATEWAY_MESSAGE_CONTENT}
            if "/channels/" in url:
                return {"id": opts["channel"], "guild_id": opts["guild"], "type": 0}
            if url.endswith("/community/v1/verify"):
                receipt = json.loads((srv / ".xyran/receipt.json").read_text(encoding="utf-8"))
                return {"install_id": receipt["install_id"], "discord": True}
            raise AssertionError(f"Unexpected URL: {url}")

        def fake_cli(args, cwd=None, extra=None):
            if args[0] == "whoami":
                return json.dumps({"accounts": [{"id": acct_id, "name": "TestAcct"}]})
            if args[0] == "deployments":
                return "[]"
            if args[0] == "deploy":
                cfg = json.loads((Path(cwd) / "settings.json").read_text(encoding="utf-8"))
                out_path = Path(extra["WRANGLER_OUTPUT_FILE_PATH"])
                out_path.write_text(
                    json.dumps({
                        "type": "deploy",
                        "worker_name": cfg["name"],
                        "targets": [f"https://{cfg['name']}.test-sub.workers.dev"],
                    }) + "\n",
                    encoding="utf-8",
                )
                return "deployed"
            if args[0] == "secret":
                return "ok"
            if args[0] == "delete":
                return "deleted"
            raise AssertionError(f"Unexpected cli args: {args}")

        controller.PROFILE = tempfile.TemporaryDirectory(prefix="xyran-fake-prof-")
        logs: list[str] = []

        with mock.patch.object(controller, "request", side_effect=fake_request), \
             mock.patch.object(controller, "cli", side_effect=fake_cli):
            res = controller.install(opts, logs.append, lambda: False)
            self.assertEqual(res["Cloudflare Worker"], "Verified")
            self.assertEqual(res["Discord Gateway"], "Verified")
            self.assertTrue((srv / "plugins/XyranBridge.jar").is_file())
            self.assertTrue((srv / "plugins/XyranBridge/bridge.key").is_file())
            self.assertTrue((srv / "plugins/XyranBridge/vision.key").is_file())
            self.assertTrue((srv / "plugins/XyranBridge/origin").is_file())

            # Verify safe DiscordSRV config merge preserved custom setting and staff channel
            merged_dsrv = yaml.safe_load((srv / "plugins/DiscordSRV/config.yml").read_text(encoding="utf-8"))
            self.assertEqual(merged_dsrv["CustomOwnerSetting"], "keep-me-intact")
            self.assertEqual(merged_dsrv["Channels"]["global"], opts["channel"])
            self.assertEqual(merged_dsrv["Channels"]["staff"], "9999")
            self.assertFalse(merged_dsrv["DiscordChatChannelBlockBots"])

            # Verify POSIX restrictive permissions on sensitive files
            if os.name == "posix":
                self.assertEqual((srv / "plugins/XyranBridge/bridge.key").stat().st_mode & 0o777, 0o600)

            # Verify issuing pairing receipt & revoking monitoring
            pairing = controller.issue_pairing_receipt(str(srv), "Alpha SMP")
            self.assertEqual(pairing["alias"], "Alpha SMP")
            self.assertEqual(len(pairing["monitor_key"]), 64)
            rev = controller.revoke_monitoring(str(srv))
            self.assertEqual(rev["Monitoring"], "Revoked")

            # Verify rollback restores previous DiscordSRV config
            rb = controller.rollback(str(srv))
            self.assertEqual(rb["Rollback"], "Completed")
            restored_dsrv = yaml.safe_load((srv / "plugins/DiscordSRV/config.yml").read_text(encoding="utf-8"))
            self.assertEqual(restored_dsrv["BotToken"], "old_token")
            self.assertFalse((srv / "plugins/XyranBridge.jar").exists())

            # Repair reuses existing install_id and keys, and succeeds WITHOUT re-entering Bot 1 token, relay_token, IDs, or API keys
            receipt_before = json.loads((srv / ".xyran/receipt.json").read_text(encoding="utf-8"))
            repair_res = controller.install({"folder": str(srv), "mode": "repair"}, logs.append, lambda: False)
            self.assertEqual(repair_res["Cloudflare Worker"], "Verified")
            receipt_after = json.loads((srv / ".xyran/receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt_before["install_id"], receipt_after["install_id"])

            # Pre-config.json legacy install recovery via Cloudflare Worker settings API
            (srv / ".xyran/config.json").unlink(missing_ok=True)
            with mock.patch.object(
                controller,
                "fetch_worker_settings",
                return_value={
                    "vars": {
                        "BOT_ID": "444444444444444444",
                        "BRIDGE": "555555555555555555",
                        "OWNER_ID": opts["owner"],
                        "GUILD": opts["guild"],
                        "CHANNEL": opts["channel"],
                    },
                    "secrets": ["DISCORD_TOKEN", "PAPER_KEY", "VISION_KEY"],
                },
            ):
                loaded = controller.load_existing_install_config(str(srv))
                self.assertTrue(loaded["can_quick_repair"])
                self.assertEqual(loaded["values"]["owner"], opts["owner"])
                repair_legacy = controller.install({"folder": str(srv), "mode": "repair"}, logs.append, lambda: False)
                self.assertEqual(repair_legacy["Cloudflare Worker"], "Verified")

            # Uninstall preserves world and unrelated plugins while removing Xyran
            un_res = controller.uninstall(str(srv), delete_worker=True)
            self.assertEqual(un_res["Worker"], "Deleted")
            self.assertTrue((srv / "world/level.dat").is_file())
            self.assertTrue((srv / "plugins/UnrelatedPlugin.jar").is_file())
            self.assertFalse((srv / ".xyran").exists())
            self.assertFalse((srv / "plugins/XyranBridge.jar").exists())

    def test_cancellation_and_interrupted_resume(self) -> None:
        srv = create_paper_server_fixture(self.base / "srv-cancel", with_existing_discordsrv=True)
        acct_id = "b" * 32
        opts = {
            "account": acct_id,
            "folder": str(srv),
            "mode": "server",
            "token": "synthetic-bot-one.test.fixture",
            "relay_token": "synthetic-bot-two.test.fixture",
            "owner": "111111111111111111",
            "guild": "222222222222222222",
            "channel": "333333333333333333",
        }
        controller.PROFILE = tempfile.TemporaryDirectory(prefix="xyran-fake-prof-")
        calls = 0

        def cancel_after_two() -> bool:
            nonlocal calls
            calls += 1
            return calls >= 2

        with mock.patch.object(controller, "accounts", return_value=[(acct_id, "Acct")]), \
             mock.patch.object(controller, "request", side_effect=[
                 {"id": "444444444444444444", "bot": True},
                 {"id": opts["channel"], "guild_id": opts["guild"], "type": 0},
                 {"id": "555555555555555555", "bot": True},
                 {"id": opts["channel"], "guild_id": opts["guild"], "type": 0},
                 {"id": "444444444444444444", "flags": controller.GATEWAY_MESSAGE_CONTENT},
             ]):
            with self.assertRaisesRegex(ValueError, "Cancelled"):
                controller.install(opts, lambda _m: None, cancel_after_two)

    def test_discord_inspect_and_provider_probe(self) -> None:
        with mock.patch.object(controller, "request") as req:
            def side(url, auth=None, **_kw):
                if url.endswith("/users/@me"):
                    if "bot1" in (auth or ""):
                        return {"id": "444444444444444444", "bot": True, "username": "XyranBot"}
                    return {"id": "555555555555555555", "bot": True, "username": "RelayBot"}
                if url.endswith("/oauth2/applications/@me"):
                    return {"id": "444444444444444444", "flags": 1 << 18}
                if url.endswith("/users/@me/guilds"):
                    return [{"id": "777777777777777777", "name": "Test SMP"}]
                if url.endswith("/guilds/777777777777777777/channels"):
                    return [{"id": "888888888888888888", "name": "mc-chat", "type": 0}]
                if url.endswith("/guilds/777777777777777777"):
                    return {"id": "777777777777777777", "owner_id": "999999999999999999"}
                if url.endswith("/channels/888888888888888888"):
                    return {"id": "888888888888888888", "guild_id": "777777777777777777", "type": 0}
                return {}

            req.side_effect = side
            # Auto-suggest works even when guild_id/channel_id are omitted for a single shared guild
            auto_info = controller.inspect_discord_setup("bot1.tok.abc", "bot2.tok.xyz")
            self.assertEqual(auto_info["suggested_guild_id"], "777777777777777777")
            self.assertEqual(auto_info["suggested_channel_id"], "888888888888888888")
            self.assertEqual(auto_info["suggested_owner_id"], "999999999999999999")

            info = controller.inspect_discord_setup("bot1.tok.abc", "bot2.tok.xyz", "777777777777777777", "888888888888888888")
            self.assertTrue(info["ai_bot"]["message_content_intent"])
            self.assertTrue(info["channel_verified"])
            self.assertEqual(info["shared_guilds"][0]["name"], "Test SMP")
            self.assertEqual(info["channels"][0]["name"], "mc-chat")
            self.assertIn("permissions=84992", info["ai_bot"]["invite_url"])

        # Same bot token rejected
        with self.assertRaises(ValueError):
            controller.inspect_discord_setup("same.tok.1", "same.tok.1")

        # Provider probe with mocked opener
        from urllib.error import HTTPError
        import io

        class FakeResp:
            def __init__(self, payload: dict):
                self.data = json.dumps(payload).encode()
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self, _n=-1): return self.data

        def fake_open(req_obj, timeout=12):
            if "generativelanguage" in req_obj.full_url:
                return FakeResp({"models": [{"name": "models/gemini-2.5-flash"}]})
            if "openai.com" in req_obj.full_url:
                raise HTTPError(req_obj.full_url, 401, "Unauthorized", {}, io.BytesIO(b"invalid_api_key"))
            if "openrouter.ai" in req_obj.full_url:
                raise HTTPError(req_obj.full_url, 429, "Quota", {}, io.BytesIO(b"insufficient_quota"))
            raise AssertionError(req_obj.full_url)

        fake_opener = mock.Mock()
        fake_opener.open.side_effect = fake_open
        with mock.patch.object(controller, "build_opener", return_value=fake_opener):
            probed = controller.probe_providers({"gemini": "gem-test", "openai": "oai-test", "openrouter": "or-test"})
            self.assertEqual(probed["gemini"]["status"], "verified")
            self.assertTrue(probed["gemini"]["vision"])
            self.assertEqual(probed["openai"]["status"], "invalid_key")
            self.assertEqual(probed["openrouter"]["status"], "quota_exceeded")

    def test_portable_node_and_wrangler_auto_install(self) -> None:
        import hashlib
        import io
        import tarfile

        rt = self.base / "runtime"
        suffix, is_zip = controller._node_dist_target()
        self.assertFalse(is_zip)
        fname = f"node-v22.24.0-{suffix}"
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tf:
            for rel, body in (
                ("node-v22.24.0/bin/node", b"#!/bin/sh\necho v22\n"),
                ("node-v22.24.0/lib/node_modules/npm/bin/npm-cli.js", b"// npm-cli"),
            ):
                ti = tarfile.TarInfo(rel)
                ti.size = len(body)
                ti.mode = 0o755
                tf.addfile(ti, io.BytesIO(body))
        archive_bytes = buf.getvalue()
        good_sha = hashlib.sha256(archive_bytes).hexdigest()
        sums_bytes = f"{good_sha}  {fname}\n".encode("utf-8")

        class _FakeResp:
            def __init__(self, data: bytes) -> None:
                self._buf = io.BytesIO(data)
            def read(self, n: int = -1) -> bytes:
                return self._buf.read(n)
            def __enter__(self) -> "_FakeResp":
                return self
            def __exit__(self, *a: object) -> None:
                return None

        # Reject tampered SHA-256 checksum
        bad_opener = mock.Mock()
        bad_opener.open.side_effect = lambda req, timeout=20: (
            _FakeResp(f"{'0'*64}  {fname}\n".encode()) if req.full_url.endswith("SHASUMS256.txt")
            else _FakeResp(archive_bytes)
        )
        with mock.patch.object(controller, "build_opener", return_value=bad_opener):
            with self.assertRaises(ValueError):
                controller._install_portable_node(rt)

        # Simulate blank PC (no node, no npm, no repo worker/node_modules)
        good_opener = mock.Mock()
        good_opener.open.side_effect = lambda req, timeout=20: (
            _FakeResp(sums_bytes) if req.full_url.endswith("SHASUMS256.txt")
            else _FakeResp(archive_bytes)
        )
        seen_cmds = []

        def _fake_run(cmd, env=None, **_kw):
            seen_cmds.append((cmd, env))
            wrangler_js = rt / "node_modules/wrangler/bin/wrangler.js"
            wrangler_js.parent.mkdir(parents=True, exist_ok=True)
            wrangler_js.write_text("// wrangler", encoding="utf-8")
            return mock.Mock(returncode=0, stdout="", stderr="")

        with (
            mock.patch.object(controller, "build_opener", return_value=good_opener),
            mock.patch.object(controller, "_runtime_candidates", return_value=[rt]),
            mock.patch.object(controller, "_user_runtime_dir", return_value=rt),
            mock.patch.object(controller, "ROOT", self.base / "isolated-root"),
            mock.patch.object(controller, "BUNDLE", self.base / "isolated-bundle"),
            mock.patch.object(controller.shutil, "which", return_value=None),
            mock.patch.object(controller.subprocess, "run", side_effect=_fake_run),
        ):
            node_bin, cli_path = controller.ensure_wrangler_installed()

        self.assertEqual(node_bin, rt / "nodejs/bin/node")
        self.assertEqual(cli_path, rt / "node_modules/wrangler/bin/wrangler.js")
        self.assertTrue(seen_cmds)
        self.assertIn(str(node_bin.parent), seen_cmds[0][1]["PATH"].split(os.pathsep))

        sub_msg = controller._format_cli_error("deploy", "✘ [ERROR] You need to register a workers.dev subdomain")
        self.assertIn("Workers & Pages", sub_msg)
        self.assertIn("Details:", sub_msg)
        mail_msg = controller._format_cli_error("deploy", "✘ [ERROR] Please verify your email address [code: 10063]")
        self.assertIn("verify your Cloudflare account email", mail_msg)
        mix_msg = controller._format_cli_error("deploy", "▲ [WARNING] workers.dev subdomain preview\n✘ [ERROR] Real cause [code: 10099]")
        self.assertIn("Real cause", mix_msg)
        self.assertNotIn("does not have an active", mix_msg)
        gen_msg = controller._format_cli_error("deploy", "✘ [ERROR] Migration error Bearer secret_tok_123")
        self.assertIn("Migration error", gen_msg)
        self.assertNotIn("secret_tok_123", gen_msg)


if __name__ == "__main__":
    unittest.main()
