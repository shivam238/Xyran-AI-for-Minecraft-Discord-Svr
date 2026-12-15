"""Comprehensive tests for the redesigned light-mode Xyran AI — Minecraft Community Edition setup wizard UI."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import ttk
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from installer import app as installer_app
from installer.state import validate_server_folder_live
from installer.theme import COLORS


class InstallerUiTests(unittest.TestCase):
    def test_validators_folder_checks_and_secret_redaction(self) -> None:
        self.assertIsNone(
            installer_app.validate_discord_token("111111111111111111111111.aaaaaa.bbbbbbbbbbbbbbbbbbbbbbb", "Bot")
        )
        self.assertIsNotNone(installer_app.validate_discord_token("badtoken", "Bot"))
        self.assertIsNone(installer_app.validate_snowflake("123456789012345678", "Guild"))
        self.assertIsNotNone(installer_app.validate_snowflake("1234", "Guild"))
        self.assertIsNone(installer_app.validate_optional_api_key("", "Gemini"))
        self.assertIsNotNone(installer_app.validate_optional_api_key("short", "Gemini"))
        self.assertIn("Configured", installer_app.mask_value("secret-value-12345"))
        redacted = installer_app.redact_secrets("Token abcdef123456 failed", ["abcdef123456"])
        self.assertNotIn("abcdef123456", redacted)
        self.assertIn("[REDACTED]", redacted)

        with tempfile.TemporaryDirectory(prefix="xyran-ui-val-") as tmp:
            tmp_path = Path(tmp)
            missing = validate_server_folder_live(str(tmp_path / "does-not-exist"), "server")
            self.assertFalse(missing["valid"])

            non_paper = tmp_path / "empty-dir"
            non_paper.mkdir()
            self.assertFalse(validate_server_folder_live(str(non_paper), "server")["valid"])
            self.assertTrue(validate_server_folder_live(str(non_paper), "export")["valid"])

            non_empty_export = tmp_path / "nonempty-export"
            non_empty_export.mkdir()
            (non_empty_export / "file.txt").write_text("x", encoding="utf-8")
            self.assertFalse(validate_server_folder_live(str(non_empty_export), "export")["valid"])

            valid_paper = tmp_path / "valid-paper"
            (valid_paper / "libraries/io/papermc/paper/paper-api").mkdir(parents=True)
            (valid_paper / "libraries/io/papermc/paper/paper-api/paper-api-26.3.jar").write_bytes(b"jar")
            self.assertTrue(validate_server_folder_live(str(valid_paper), "server")["valid"])

    def test_six_step_server_player_manage_navigation_and_resizing(self) -> None:
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            self.skipTest("No GUI display available")

        with tempfile.TemporaryDirectory(prefix="xyran-ui-nav-") as tmp:
            tmp_path = Path(tmp)
            server_dir = tmp_path / "paper-server"
            (server_dir / "libraries/io/papermc/paper/paper-api").mkdir(parents=True)
            (server_dir / "libraries/io/papermc/paper/paper-api/paper-api-26.3.jar").write_bytes(b"jar")
            (server_dir / "plugins").mkdir()

            client_dir = tmp_path / "fabric-client"
            (client_dir / "minecraft/mods").mkdir(parents=True)
            (client_dir / "mmc-pack.json").write_text(
                json.dumps(
                    {
                        "components": [
                            {"uid": "net.minecraft", "version": "26.3"},
                            {"uid": "net.fabricmc.fabric-loader", "version": "0.18.4"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            root = tk.Tk()
            root.withdraw()
            try:
                wiz = installer_app.SetupWizardApp(root)

                # Confirm light-mode filedialog/Treeview/TEntry contrast fix
                wiz_style = ttk.Style(root)
                self.assertEqual(wiz_style.lookup("Treeview", "background"), COLORS["bg"])
                self.assertEqual(wiz_style.lookup("Treeview", "foreground"), COLORS["text"])
                self.assertEqual(wiz_style.lookup("TEntry", "fieldbackground"), COLORS["bg"])

                # Step 1 (Welcome) -> Step 2 (Server)
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "welcome")
                self.assertTrue(hasattr(wiz, "welcome_continue_btn"))
                self.assertEqual(wiz.next_btn.cget("state"), "normal")
                self.assertFalse(wiz.next_btn.winfo_ismapped())
                wiz.welcome_continue_btn.invoke()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "folder")
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")

                # Invalid folder keeps Continue disabled and surfaces error on validate
                wiz.folder_var.set(str(tmp_path / "bad-folder"))
                root.update_idletasks()
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")
                self.assertIsNotNone(wiz._validate_current_step())

                # Valid Paper 26.3 folder enables Continue
                wiz.token_var.set("")
                wiz.folder_var.set(str(server_dir))
                root.update_idletasks()
                self.assertEqual(wiz.next_btn.cget("state"), "normal")

                # Remote export toggle switches server <-> export cleanly
                wiz.remote_export_var.set(True)
                wiz._on_remote_toggle()
                self.assertEqual(wiz.mode_var.get(), "export")
                wiz.remote_export_var.set(False)
                wiz._on_remote_toggle()
                self.assertEqual(wiz.mode_var.get(), "server")

                # Advance to Step 3 (Cloudflare): disabled until account connected
                wiz._go_next()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "cloudflare")
                self.assertTrue(hasattr(wiz, "cf_connect_btn"))
                self.assertEqual(wiz.cf_status_var.get(), "Not connected yet")
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")

                # Test verifying state and error/retry state
                wiz._handle_queue_event("connect_verifying", None)
                self.assertEqual(wiz.cf_status_var.get(), "Verifying connection...")
                wiz._handle_queue_event("connect_err", "oauth timeout")
                self.assertIn("failed", wiz.validation_banner_var.get().lower())
                self.assertEqual(wiz.cf_connect_btn.cget("text"), "Retry Sign in with Cloudflare")

                # Empty/protected account list surfaces visible error banner & Retry button
                wiz._handle_queue_event("connect_ok", ([], None))
                self.assertIn("no eligible", wiz.cf_status_var.get().lower())
                self.assertIn("separate cloudflare account", wiz.validation_banner_var.get().lower())
                self.assertEqual(wiz.cf_connect_btn.cget("text"), "Retry Sign in with Cloudflare")
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")

                # Simulate successful Cloudflare connect
                wiz._handle_queue_event(
                    "connect_ok",
                    ([("a" * 32, "Isolated Test Account")], {"account_id": "a" * 32, "account_name": "Isolated Test Account"}),
                )
                root.update_idletasks()
                self.assertEqual(wiz.next_btn.cget("state"), "normal")

                # Advance to Step 4 (Discord): test sequential substeps & failure redaction
                wiz._go_next()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "discord")
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")
                wiz.token_var.set("111111111111111111111111.aaaaaa.bbbbbbbbbbbbbbbbbbbbbbb")
                wiz.relay_token_var.set("222222222222222222222222.cccccc.ddddddddddddddddddddddd")
                wiz._set_discord_substep(1)
                wiz.guild_var.set("223456789012345678")
                wiz.channel_var.set("323456789012345678")
                wiz._set_discord_substep(2)
                wiz.owner_var.set("123456789012345678")
                root.update_idletasks()
                self.assertEqual(wiz.next_btn.cget("state"), "normal")
                wiz._handle_queue_event("discord_err", "401 Unauthorized")
                self.assertIn("401", wiz.validation_banner_var.get())

                # Message Content Intent OFF (either/both bots) blocks auto-advance & disables Continue
                wiz._set_discord_substep(0)
                wiz._advance_discord_after_inspect = True
                wiz._handle_queue_event("discord_ok", {
                    "ai_bot": {"id": "444444444444444444", "username": "XyranBot", "message_content_intent": False},
                    "relay_bot": {"id": "555555555555555555", "username": "RelayBot", "message_content_intent": False},
                    "shared_guilds": [],
                    "channels": [],
                })
                root.update_idletasks()
                self.assertEqual(wiz.discord_substep, 0)
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")
                self.assertEqual(len(wiz._discord_intent_issues()), 2)
                self.assertIn("Message Content Intent", wiz.validation_banner_var.get())

                # Intents ON but bots not invited to shared server keeps Continue disabled
                wiz._handle_queue_event("discord_ok", {
                    "ai_bot": {"id": "444444444444444444", "username": "XyranBot", "message_content_intent": True},
                    "relay_bot": {"id": "555555555555555555", "username": "RelayBot", "message_content_intent": True},
                    "shared_guilds": [],
                    "channels": [],
                })
                self.assertIsNotNone(wiz._discord_server_issue())
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")

                # Auto-fill Guild, Channel, and Owner IDs from discord_ok suggestions when blank
                wiz.guild_var.set("")
                wiz.channel_var.set("")
                wiz.owner_var.set("")
                wiz._handle_queue_event("discord_ok", {
                    "ai_bot": {"username": "XyranBot", "message_content_intent": True},
                    "relay_bot": {"username": "RelayBot", "message_content_intent": True},
                    "shared_guilds": [{"id": "555555555555555555", "name": "AutoSMP"}],
                    "channels": [{"id": "666666666666666666", "name": "minecraft"}],
                    "channel_verified": True,
                    "suggested_guild_id": "555555555555555555",
                    "suggested_channel_id": "666666666666666666",
                    "suggested_owner_id": "777777777777777777",
                })
                root.update_idletasks()
                self.assertEqual(wiz.guild_var.get(), "555555555555555555")
                self.assertEqual(wiz.channel_var.get(), "666666666666666666")
                self.assertEqual(wiz.owner_var.get(), "777777777777777777")
                self.assertEqual(wiz.next_btn.cget("state"), "normal")

                # Advance to Step 5 (AI Plan): test Custom API & failure handling + defaults reset
                wiz._go_next()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "ai_plan")
                wiz._set_ai_plan("custom")
                wiz.gemini_var.set("bad")
                root.update_idletasks()
                self.assertEqual(wiz.next_btn.cget("state"), "disabled")
                wiz.gemini_var.set("test-key-with-valid-length")
                root.update_idletasks()
                self.assertEqual(wiz.next_btn.cget("state"), "normal")
                wiz._handle_queue_event("probe_err", "connection refused")
                self.assertIn("refused", wiz.validation_banner_var.get().lower())
                wiz._reset_recommended_settings()
                self.assertEqual(wiz.trigger_var.get(), "xyran")
                self.assertEqual(wiz.daily_var.get(), "200")

                # Advance to Step 6 (Review) and test Back preserves entered data
                wiz._go_next()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "review")
                wiz._go_back()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "ai_plan")
                self.assertEqual(wiz.folder_var.get(), str(server_dir))
                self.assertEqual(wiz.owner_var.get(), "777777777777777777")

                # Progress cancellation & completion transitions
                wiz._show_step(6)
                wiz.is_busy = True
                wiz._handle_queue_event("progress", "Deploying Worker with token 111111111111111111111111.aaaaaa.bbbbbbbbbbbbbbbbbbbbbbb")
                self.assertTrue(wiz.completed_ops or wiz.progress_stage_var.get())
                wiz._request_cancel()
                self.assertTrue(wiz.cancel_event.is_set())
                wiz._handle_queue_event("exec_cancelled", "Cancelled cleanly by user.")
                self.assertFalse(wiz.is_busy)

                wiz._finish_execution_error("Cloudflare account does not have a free *.workers.dev subdomain yet.")
                after_btns = [getattr(c, "_text", "") for c in wiz.action_after_frame.winfo_children()]
                self.assertIn("Open Subdomain Setup ↗", after_btns)

                wiz.is_busy = True
                wiz._handle_queue_event("exec_ok", {"Cloudflare Worker": "Verified", "Paper Bridge": "Awaiting restart"})
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "complete")
                def _walk(node):
                    out = [node]
                    for ch in node.winfo_children():
                        out.extend(_walk(ch))
                    return out

                complete_btns = [w for w in _walk(wiz.content_frame) if hasattr(w, "_text")]
                complete_texts = [w._text for w in complete_btns]
                self.assertIn("Finish", complete_texts)
                self.assertIn("Back to Welcome", complete_texts)
                finish_btn = next(w for w in complete_btns if w._text == "Finish")
                self.assertIs(finish_btn._command.__func__, wiz._close_wizard.__func__)

                # Optional Player Vision Mod flow via link & Back restores server mode on Welcome
                wiz._open_player_vision_flow()
                self.assertEqual(wiz.mode_var.get(), "client")
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "player_detect")
                wiz._go_back()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "welcome")
                self.assertEqual(wiz.mode_var.get(), "server")

                # Player Vision Mod flow: detects Paper server mistake & offers switch; catches missing Fabric API + can_auto_install
                wiz._select_primary_choice("client")
                self.assertEqual(wiz.mode_var.get(), "client")
                wiz.token_var.set("")
                wiz.folder_var.set(str(server_dir))
                wiz._show_step(3)  # Paper server picked in Player mode
                compat_srv = wiz._inspect_player_compat()
                self.assertTrue(compat_srv["is_paper_server"])
                wiz._switch_to_server_with_folder()
                self.assertEqual(wiz.mode_var.get(), "server")
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "folder")

                wiz._select_primary_choice("client")
                wiz._show_step(1)  # player_detect
                wiz._show_step(2)  # player_select
                wiz.folder_var.set(str(client_dir))
                wiz._show_step(3)  # player_compat (missing Fabric API 26.3 jar)
                compat_missing = wiz._inspect_player_compat()
                self.assertFalse(compat_missing["fapi_ok"])
                self.assertTrue(compat_missing["can_auto_install"])
                (client_dir / "minecraft/mods/fabric-api-0.169.0+26.3.jar").write_bytes(b"jar")
                wiz._show_step(3)
                self.assertTrue(wiz._inspect_player_compat()["all_ok"])
                wiz._show_step(4)  # player_consent
                self.assertEqual(wiz.player_install_btn.cget("state"), "disabled")
                wiz.player_consent_var.set(True)
                root.update_idletasks()
                self.assertEqual(wiz.player_install_btn.cget("state"), "normal")

                # Manage installation screen across tabs + smart Repair prefill & skip
                wiz._open_manage_mode()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "manage")
                (server_dir / ".xyran").mkdir(parents=True, exist_ok=True)
                (server_dir / ".xyran/receipt.json").write_text(
                    json.dumps({"install_id": "f" * 32, "account": "a" * 32, "endpoint": "https://xyran-" + ("f" * 32) + ".test.workers.dev"}),
                    encoding="utf-8",
                )
                wiz.token_var.set("")
                wiz.folder_var.set(str(server_dir))
                wiz._handle_queue_event("diagnose_ok", {
                    "diagnose": {"Paper 26.3": "Detected"},
                    "existing": {
                        "has_receipt": True,
                        "paper_ok": True,
                        "keys_ok": True,
                        "has_relay_config": True,
                        "has_discord_secret": True,
                        "saved_secrets": ["DISCORD_TOKEN", "GEMINI_API_KEY"],
                        "values": {
                            "account": "a" * 32,
                            "relay_token": "222222222222222222222222.cccccc.ddddddddddddddddddddddd",
                            "ai_bot_id": "444444444444444444",
                            "owner": "123456789012345678",
                            "guild": "223456789012345678",
                            "channel": "323456789012345678",
                            "ai_plan": "custom",
                        },
                        "can_quick_repair": True,
                        "missing": [],
                    },
                })
                self.assertEqual(wiz.ai_bot_id_var.get(), "444444444444444444")
                self.assertTrue(wiz._can_preserve_bot1_token())
                self.assertEqual(wiz._build_install_options()["ai_plan"], "custom")
                with mock.patch.object(wiz, "_start_execution") as exec_mock:
                    wiz._handle_queue_event("repair_ready_ok", wiz.existing_install_info)
                    exec_mock.assert_called_once()
                    self.assertEqual(wiz.steps[wiz.current_step_index][0], "progress")
                wiz._open_manage_mode()
                wiz._launch_edit_settings()
                self.assertEqual(wiz.steps[wiz.current_step_index][0], "edit_settings")
                for etab in ("ai", "behavior", "discord", "cloudflare"):
                    wiz._set_edit_tab(etab)
                    root.update_idletasks()
                wiz.display_name_var.set("XyranCustom")
                with mock.patch.object(wiz, "_start_execution") as exec_mock:
                    wiz._apply_edited_settings()
                    exec_mock.assert_called_once()
                    self.assertEqual(wiz.steps[wiz.current_step_index][0], "progress")
                    self.assertEqual(wiz.display_name_var.get(), "XyranCustom")

                wiz._open_manage_mode()
                for mtab in ("overview", "update", "config", "uninstall"):
                    wiz._set_manage_tab(mtab)
                    root.update_idletasks()

                # Resizing stress check
                root.geometry("860x620")
                root.update()
                root.geometry("1120x800")
                root.update()

                # Closing while Cloudflare OAuth is active terminates CLI cleanly and closes window
                wiz.is_busy = True
                wiz.active_task_kind = "connect"
                with mock.patch.object(installer_app.messagebox, "askyesno", return_value=True), \
                     mock.patch.object(installer_app.controller, "cancel_active_cli") as cancel_mock:
                    wiz._on_close()
                    cancel_mock.assert_called_once()
                    self.assertTrue(wiz.cancel_event.is_set())
            finally:
                try:
                    root.destroy()
                except tk.TclError:
                    pass


if __name__ == "__main__":
    unittest.main()
