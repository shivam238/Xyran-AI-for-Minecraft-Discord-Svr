#!/usr/bin/env python3
"""Xyran AI — Minecraft Community Edition Desktop Setup Wizard."""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import traceback
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Callable, Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
if str(_HERE.parent) not in sys.path:
    sys.path.insert(0, str(_HERE.parent))

from installer.components import InfoBanner, RoundedButton, StepProgressBar
from installer.icons import VectorIcon, build_app_icon_png
from installer.screens_flows import (
    _refresh_progress_checklist,
    render_complete_screen,
    render_edit_settings_screen,
    render_manage_screen,
    render_player_compat_step,
    render_player_consent_step,
    render_player_detect_step,
    render_player_select_step,
    render_progress_screen,
)
from installer.screens_server import (
    render_ai_plan_step,
    render_cloudflare_step,
    render_discord_step,
    render_folder_step,
    render_review_step,
    render_welcome_step,
)
from installer.state import (
    APP_TITLE,
    BACKEND_IMPORT_ERROR,
    MODES,
    PROJECT_ROOT,
    controller,
    mask_value,
    redact_secrets,
    resolve_project_root,
    updater_release,
    compat_catalog,
    compat_resolver,
    validate_discord_token,
    validate_optional_api_key,
    validate_server_folder_live,
    validate_snowflake,
)
from installer.theme import COLORS, PALETTE, apply_dpi_scaling, build_fonts, configure_ttk_styles


class SetupWizardApp:
    """Minimalist light-mode setup wizard for Xyran AI — Minecraft Community Edition."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        apply_dpi_scaling(self.root)
        self.root.title(APP_TITLE)
        self.root.configure(bg=COLORS["bg"])
        self.root.minsize(840, 620)
        self._center_window(960, 715)

        try:
            self._icon_img = tk.PhotoImage(data=build_app_icon_png(48))
            self.root.iconphoto(True, self._icon_img)
        except Exception:
            self._icon_img = None

        self.fonts = build_fonts()
        self.style = configure_ttk_styles(self.root, self.fonts)

        self.ui_queue: queue.Queue[Tuple[str, Any]] = queue.Queue()
        self.cancel_event = threading.Event()
        self.is_busy = False
        self.active_task_kind: Optional[str] = None

        # Cached discovery / verification state
        self.accounts: List[Tuple[str, str]] = []
        self.cf_prereq_result: Optional[Dict[str, Any]] = None
        self.detected_targets: Optional[Dict[str, Any]] = None
        self.discord_inspect_result: Optional[Dict[str, Any]] = None
        self.provider_probe_result: Optional[Dict[str, Any]] = None
        self.last_diagnose_result: Optional[Dict[str, Any]] = None
        self.existing_install_info: Optional[Dict[str, Any]] = None
        self.existing_secrets: set[str] = set()
        self._pending_repair_after_connect = False
        self._preserve_edits_on_repair_connect = False
        self._auto_inspected_manage_path = ""
        self.last_client_result: Optional[Dict[str, str]] = None
        self.last_install_result: Optional[Dict[str, str]] = None
        self.completed_ops: List[str] = []
        self._auto_fixed_paths: set[str] = set()

        # Navigation & flow state
        self.current_step_index = 0
        self.steps: List[Tuple[str, str]] = []
        self.discord_substep = 0
        self._advance_discord_after_inspect = False

        # Core user-entered fields
        self.mode_var = tk.StringVar(value="server")
        self.remote_export_var = tk.BooleanVar(value=False)
        self.folder_var = tk.StringVar(value="")
        self.detected_choice_var = tk.StringVar(value="")
        self.server_version_var = tk.StringVar(value="Automatic (Recommended)")
        self.client_version_var = tk.StringVar(value="Automatic (Recommended)")

        self.account_display_var = tk.StringVar(value="")
        self.cf_status_var = tk.StringVar(value="Not connected yet")

        self.token_var = tk.StringVar(value="")
        self.relay_token_var = tk.StringVar(value="")
        self.ai_bot_id_var = tk.StringVar(value="")
        self.owner_var = tk.StringVar(value="")
        self.guild_var = tk.StringVar(value="")
        self.channel_var = tk.StringVar(value="")
        self.guild_choice_var = tk.StringVar(value="")
        self.channel_choice_var = tk.StringVar(value="")

        self.ai_plan_var = tk.StringVar(value="free")
        self.active_provider_tab = tk.StringVar(value="gemini")
        self.gemini_var = tk.StringVar(value="")
        self.openai_var = tk.StringVar(value="")
        self.openrouter_var = tk.StringVar(value="")

        # Advanced Xyran settings (preserved defaults)
        self.display_name_var = tk.StringVar(value="Xyran")
        self.trigger_var = tk.StringVar(value="xyran")
        self.language_mode_var = tk.StringVar(value="auto")
        self.personality_note_var = tk.StringVar(value="")
        self.model_var = tk.StringVar(value="@cf/meta/llama-3.1-8b-instruct-fp8-fast")
        self.ai_providers_var = tk.StringVar(value="gemini,openai,openrouter")
        self.gemini_model_var = tk.StringVar(value="gemini-2.5-flash")
        self.openai_model_var = tk.StringVar(value="gpt-4o-mini")
        self.openrouter_model_var = tk.StringVar(value="openrouter/free")
        self.vision_enabled_var = tk.BooleanVar(value=True)
        self.daily_var = tk.StringVar(value="200")
        self.budget_var = tk.StringVar(value="7800")
        self.days_var = tk.StringVar(value="7")
        self.output_var = tk.StringVar(value="128")
        self.context_var = tk.StringVar(value="3000")

        # Player & Manage states
        self.player_consent_var = tk.BooleanVar(value=False)
        self.manage_tab_var = tk.StringVar(value="overview")
        self.edit_tab_var = tk.StringVar(value="ai")
        self.update_release_dir_var = tk.StringVar(value="")
        self.update_pubkey_var = tk.StringVar(value="")
        self.update_channel_var = tk.StringVar(value="stable")
        self.uninstall_worker_var = tk.BooleanVar(value=False)

        self.progress_stage_var = tk.StringVar(value="Preparing setup...")
        self.progress_pct_var = tk.StringVar(value="0%")
        self.validation_banner_var = tk.StringVar(value="")

        self._bind_live_traces()
        self._build_shell()
        self._rebuild_steps()
        self._show_step(0)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.bind("<Control-m>", lambda _e: self._open_manage_mode())
        self.root.bind("<Control-p>", lambda _e: self._open_player_vision_flow())
        self.root.after(80, self._poll_queue)

    def _center_window(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _bind_live_traces(self) -> None:
        for var in (
            self.account_display_var,
            self.token_var,
            self.relay_token_var,
            self.owner_var,
            self.guild_var,
            self.channel_var,
            self.gemini_var,
            self.openai_var,
            self.openrouter_var,
            self.player_consent_var,
        ):
            var.trace_add("write", lambda *_a: self._on_live_field_change())
        self.token_var.trace_add("write", lambda *_a: setattr(self, "discord_inspect_result", None))
        self.relay_token_var.trace_add("write", lambda *_a: setattr(self, "discord_inspect_result", None))
        self.folder_var.trace_add("write", lambda *_a: self._on_folder_text_changed())
        self.server_version_var.trace_add("write", lambda *_a: self._on_folder_text_changed())
        self.client_version_var.trace_add("write", lambda *_a: self._on_live_field_change())

    def _build_shell(self) -> None:
        # Top step progress indicator bar (no sidebar, no giant header)
        self.top_bar = tk.Frame(self.root, bg=COLORS["bg"], height=64)
        self.top_bar.pack(fill="x", side="top")
        self.top_bar.pack_propagate(False)
        self.stepper = StepProgressBar(self.top_bar, total_steps=6, current_step=0)
        self.stepper.pack(pady=(14, 4))

        # Bottom footer bar (packed before center canvas so it never disappears on small resize)
        footer_wrap = tk.Frame(self.root, bg=COLORS["bg"])
        footer_wrap.pack(fill="x", side="bottom")
        tk.Frame(footer_wrap, bg=COLORS["border"], height=1).pack(fill="x")

        self.footer = tk.Frame(footer_wrap, bg=COLORS["bg"], height=64, padx=24)
        self.footer.pack(fill="x")
        self.footer.pack_propagate(False)

        # Validation feedback line (just above footer hairline; collapsed when empty)
        self.validation_holder = tk.Frame(self.root, bg=COLORS["bg"])
        self.validation_holder.pack(fill="x", side="bottom", padx=64, pady=(0, 6))

        # Footer left: About & Privacy
        self.about_btn = RoundedButton(
            self.footer,
            text="About & Privacy",
            command=self._open_notices_dialog,
            variant="ghost",
            height=34,
            radius=8,
            left_icon="info",
            font=("DejaVu Sans", 9),
        )
        self.about_btn.pack(side="left", pady=14)

        # Footer right: Back + Continue
        nav_right = tk.Frame(self.footer, bg=COLORS["bg"])
        nav_right.pack(side="right", pady=13)
        self.back_btn = RoundedButton(
            nav_right,
            text="Back",
            command=self._go_back,
            variant="secondary",
            width=96,
            height=38,
            radius=9,
            left_arrow=True,
        )
        self.next_btn = RoundedButton(
            nav_right,
            text="Continue",
            command=self._go_next,
            variant="primary",
            width=128,
            height=38,
            radius=9,
            right_arrow=True,
        )
        self.next_btn.pack(side="right")

        # Footer center: Step X of N — Flow
        self.step_caption_var = tk.StringVar(value="Step 1 of 6")
        self.step_caption_lbl = tk.Label(
            self.footer,
            textvariable=self.step_caption_var,
            bg=COLORS["bg"],
            fg=COLORS["text_secondary"],
            font=("DejaVu Sans", 9),
        )
        self.step_caption_lbl.place(relx=0.5, rely=0.5, anchor="center")

        # Responsive scrollable center viewport (auto-hides scrollbar unless viewport is tiny)
        stage_wrap = tk.Frame(self.root, bg=COLORS["bg"])
        stage_wrap.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(stage_wrap, bg=COLORS["bg"], highlightthickness=0, bd=0)
        self.v_scroll = tk.ttk.Scrollbar(stage_wrap, orient="vertical", command=self.canvas.yview)  # type: ignore[attr-defined]
        self.canvas.configure(yscrollcommand=self.v_scroll.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self._scroll_visible = False

        self.content_frame = tk.Frame(self.canvas, bg=COLORS["bg"])
        self.canvas_window = self.canvas.create_window((0, 0), window=self.content_frame, anchor="nw")
        self.content_frame.bind("<Configure>", self._sync_scroll)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.root.bind_all("<MouseWheel>", self._on_mousewheel)
        self.root.bind_all("<Button-4>", self._on_mousewheel_linux)
        self.root.bind_all("<Button-5>", self._on_mousewheel_linux)

    def _sync_scroll(self, _event: Optional[tk.Event] = None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        req_h = self.content_frame.winfo_reqheight()
        avail_h = self.canvas.winfo_height()
        need_scroll = avail_h > 50 and req_h > avail_h + 6
        if need_scroll and not self._scroll_visible:
            self.v_scroll.pack(side="right", fill="y")
            self._scroll_visible = True
        elif not need_scroll and self._scroll_visible:
            self.v_scroll.pack_forget()
            self._scroll_visible = False
            self.canvas.yview_moveto(0)
        y_off = 0 if (need_scroll or avail_h <= req_h + 16) else max(0, (avail_h - req_h) // 2 - 8)
        self.canvas.coords(self.canvas_window, 0, y_off)

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self.canvas_window, width=event.width)
        self._sync_scroll()

    def _on_mousewheel(self, event: tk.Event) -> None:
        if self._scroll_visible and self.canvas.winfo_exists():
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_mousewheel_linux(self, event: tk.Event) -> None:
        if self._scroll_visible and self.canvas.winfo_exists():
            self.canvas.yview_scroll(-1 if event.num == 4 else 1, "units")

    # ------------------------------------------------------------------
    # Flows & step ordering
    # ------------------------------------------------------------------
    def _rebuild_steps(self) -> None:
        mode = self.mode_var.get()
        if mode == "client":
            self.steps = [
                ("welcome", "Welcome"),
                ("player_detect", "Find Launchers"),
                ("player_select", "Select Instance"),
                ("player_compat", "Compatibility"),
                ("player_consent", "Review & Consent"),
                ("progress", "Installing"),
                ("complete", "Complete"),
            ]
        elif mode in ("repair", "update", "uninstall") and getattr(self, "_in_manage_hub", False):
            if mode == "repair":
                self.steps = [
                    ("manage", "Manage"),
                    ("edit_settings", "Edit Settings"),
                    ("progress", "Applying"),
                    ("complete", "Complete"),
                ]
            else:
                self.steps = [
                    ("manage", "Manage"),
                    ("progress", "Applying"),
                    ("complete", "Complete"),
                ]
        else:
            # 6-step Server / Export / Repair wizard + dedicated Progress & Complete views
            self.steps = [
                ("welcome", "Welcome"),
                ("folder", "Server Folder"),
                ("cloudflare", "Cloudflare"),
                ("discord", "Discord"),
                ("ai_plan", "AI Plan"),
                ("review", "Ready to Install"),
                ("progress", "Installing"),
                ("complete", "Complete"),
            ]

    def _step_indicator_count(self) -> int:
        mode = self.mode_var.get()
        if mode == "client":
            return 6
        return 6

    def _show_step(self, index: int) -> None:
        if not self.steps:
            self._rebuild_steps()
        self.current_step_index = max(0, min(index, len(self.steps) - 1))
        step_key, _ = self.steps[self.current_step_index]
        self._clear_validation()

        for ch in self.content_frame.winfo_children():
            ch.destroy()

        stage = tk.Frame(self.content_frame, bg=COLORS["bg"], padx=28, pady=8)
        stage.pack(fill="both", expand=True)

        if BACKEND_IMPORT_ERROR:
            InfoBanner(
                stage,
                f"Backend deployment module unavailable ({BACKEND_IMPORT_ERROR}).",
                tone="danger",
            ).pack(fill="x", pady=(0, 10))

        renderers: Dict[str, Callable[[Any, tk.Frame], None]] = {
            "welcome": render_welcome_step,
            "folder": render_folder_step,
            "cloudflare": render_cloudflare_step,
            "discord": render_discord_step,
            "ai_plan": render_ai_plan_step,
            "review": render_review_step,
            "progress": render_progress_screen,
            "complete": render_complete_screen,
            "player_detect": render_player_detect_step,
            "player_select": render_player_select_step,
            "player_compat": render_player_compat_step,
            "player_consent": render_player_consent_step,
            "manage": render_manage_screen,
            "edit_settings": render_edit_settings_screen,
        }
        renderer = renderers.get(step_key, render_welcome_step)
        renderer(self, stage)

        self._update_chrome(step_key)
        self.canvas.yview_moveto(0)
        self.root.after_idle(self._sync_scroll)

        if step_key == "player_compat" and not self.is_busy:
            folder_key = self.folder_var.get().strip()
            if folder_key and folder_key not in self._auto_fixed_paths:
                checks = self._inspect_player_compat()
                if checks.get("can_auto_install"):
                    self._auto_fixed_paths.add(folder_key)
                    self.root.after(120, self._start_player_auto_fix)
        elif step_key == "manage" and not self.is_busy:
            folder_key = self.folder_var.get().strip()
            if folder_key and folder_key != self._auto_inspected_manage_path and (Path(folder_key) / ".xyran/receipt.json").is_file():
                self._auto_inspected_manage_path = folder_key
                self.root.after(60, self._start_diagnose)

    def _update_chrome(self, step_key: str) -> None:
        mode = self.mode_var.get()
        total = self._step_indicator_count()

        if step_key in ("manage", "edit_settings"):
            self.stepper.pack_forget()
            self.step_caption_var.set("Manage Installation" if step_key == "manage" else "Edit Settings")
        else:
            if not self.stepper.winfo_ismapped():
                self.stepper.pack(pady=(14, 4))
            bar_idx = min(self.current_step_index, total - 1)
            self.stepper.update_state(total, bar_idx)
            if step_key == "welcome":
                self.step_caption_var.set(f"Step 1 of {total}")
            elif step_key in ("progress", "complete"):
                flow_name = MODES.get(mode, MODES["server"])["flow_label"]
                self.step_caption_var.set(f"{flow_name} — {'Completed' if step_key == 'complete' else 'Installing'}")
            else:
                flow_name = MODES.get(mode, MODES["server"])["flow_label"]
                self.step_caption_var.set(f"Step {self.current_step_index + 1} of {total} — {flow_name}")

        self._update_nav_buttons(step_key)

    def _update_nav_buttons(self, step_key: Optional[str] = None) -> None:
        if step_key is None:
            step_key = self.steps[self.current_step_index][0]

        self.back_btn.pack_forget()
        self.next_btn.pack_forget()

        if step_key == "complete":
            return

        if step_key == "welcome":
            self.next_btn.configure(text="Continue", right_arrow=True, command=self._go_next, state="normal")
            return

        if step_key == "manage":
            self.back_btn.configure(text="Welcome", command=self._finish_to_welcome, state="normal")
            self.back_btn.pack(side="left")
            return

        if step_key == "edit_settings":
            self.back_btn.configure(
                text="Back",
                left_arrow=True,
                command=lambda: self._show_step_key("manage"),
                state="normal" if not self.is_busy else "disabled",
            )
            self.back_btn.pack(side="left", padx=(0, 10))
            self.next_btn.configure(
                text="Save & Apply",
                right_arrow=False,
                command=self._apply_edited_settings,
                state="normal" if (not self.is_busy and self._validate_edit_settings() is None) else "disabled",
            )
            self.next_btn.pack(side="right")
            return

        if step_key == "progress":
            if self.is_busy:
                self.next_btn.configure(
                    text="Cancel",
                    right_arrow=False,
                    command=self._request_cancel,
                    state="disabled" if self.cancel_event.is_set() else "normal",
                )
                self.next_btn.pack(side="right")
            else:
                self.back_btn.configure(text="Back", left_arrow=True, command=self._go_back, state="normal")
                self.back_btn.pack(side="left")
            return

        if step_key in ("review", "player_consent"):
            self.back_btn.configure(text="Back", command=self._go_back, state="normal" if not self.is_busy else "disabled")
            self.back_btn.pack(side="right")
            if hasattr(self, "player_install_btn") and self.player_install_btn.winfo_exists():
                ready = (not self.is_busy) and self.player_consent_var.get()
                self.player_install_btn.configure(state="normal" if ready else "disabled")
            return

        # Standard wizard navigation
        if self.current_step_index > 0:
            self.back_btn.configure(
                text="Back",
                command=self._go_back,
                state="normal" if not self.is_busy else "disabled",
            )
            self.back_btn.pack(side="left", padx=(0, 10))

        ready = (not self.is_busy) and self._is_current_step_ready()
        self.next_btn.configure(
            text="Continue",
            right_arrow=True,
            command=self._go_next,
            state="normal" if ready else "disabled",
        )
        self.next_btn.pack(side="right")

    # ------------------------------------------------------------------
    # Helpers, validation feedback & live checks
    # ------------------------------------------------------------------
    def _clear_validation(self) -> None:
        self.validation_banner_var.set("")
        if hasattr(self, "validation_holder") and self.validation_holder.winfo_exists():
            for ch in self.validation_holder.winfo_children():
                ch.destroy()

    def _show_validation(self, message: str, tone: str = "danger") -> None:
        self._clear_validation()
        self.validation_banner_var.set(message)
        if hasattr(self, "validation_holder") and self.validation_holder.winfo_exists():
            InfoBanner(self.validation_holder, message, tone=tone).pack(fill="x")

    def _on_live_field_change(self) -> None:
        if self.steps and hasattr(self, "next_btn"):
            self._update_nav_buttons(self.steps[self.current_step_index][0])

    def _on_folder_text_changed(self) -> None:
        raw = self.folder_var.get().strip()
        if raw != self._auto_inspected_manage_path:
            self.existing_install_info = None
            self.existing_secrets = set()
            self.last_diagnose_result = None
        if self.steps:
            cur = self.steps[self.current_step_index][0]
            if cur == "folder":
                self._refresh_folder_validation_ui()
            elif cur == "manage" and raw and not self.is_busy and (Path(raw) / ".xyran/receipt.json").is_file():
                self._auto_inspected_manage_path = raw
                self.root.after(150, self._start_diagnose)
        self._on_live_field_change()

    def _manual_server_mc_version(self) -> Optional[str]:
        val = self.server_version_var.get().strip()
        return None if (not val or val.startswith("Automatic")) else val

    def _manual_client_mc_version(self) -> Optional[str]:
        val = self.client_version_var.get().strip()
        return None if (not val or val.startswith("Automatic")) else val

    def _supported_mc_versions(self) -> List[str]:
        if compat_catalog is not None:
            return list(compat_catalog.supported_mc_versions())
        return ["26.3"]

    def _refresh_folder_validation_ui(self) -> None:
        if not hasattr(self, "folder_status_slot") or not self.folder_status_slot.winfo_exists():
            return
        for ch in self.folder_status_slot.winfo_children():
            ch.destroy()
        raw = self.folder_var.get().strip()
        if not raw:
            return
        res = validate_server_folder_live(raw, self.mode_var.get(), manual_mc_version=self._manual_server_mc_version())
        if res["message"]:
            InfoBanner(self.folder_status_slot, res["message"], tone=res["tone"]).pack(fill="x")
        srv_res = res.get("resolution")
        if isinstance(srv_res, dict) and srv_res.get("supported"):
            mc_v = srv_res.get("mc_version") or "?"
            java_txt = "Compatible" if srv_res.get("java_ok") else f"Java {srv_res.get('java_required')}+ required"
            art = srv_res.get("artifact") or {}
            bridge_txt = f"Compatible build available ({art.get('artifact_filename', 'XyranBridge.jar')})" if art.get("path") else f"Build unavailable ({art.get('artifact_filename', '?')})"
            via = srv_res.get("via") or {}
            via_txt = "Detected (ViaVersion + ViaBackwards)" if (via.get("viaversion") and via.get("viabackwards")) else ("ViaVersion only" if via.get("viaversion") else "Native version only")
            summary_line = (
                f"Detected server: Paper {mc_v}   ·   Java: {java_txt}\n"
                f"XyranBridge: {bridge_txt}   ·   Cross-version support: {via_txt}"
            )
            tk.Label(
                self.folder_status_slot,
                text=summary_line,
                bg=COLORS["bg_secondary"],
                fg=COLORS["text_secondary"],
                font=("DejaVu Sans", 8),
                justify="left",
                anchor="w",
                padx=10,
                pady=6,
            ).pack(fill="x", pady=(6, 0))
        if res.get("suggested_path"):
            sug = str(res["suggested_path"])
            sug_name = Path(sug).name
            RoundedButton(
                self.folder_status_slot,
                text=f"Use '{sug_name}/' folder",
                command=lambda p=sug: self.folder_var.set(p),
                variant="primary",
                height=32,
                radius=8,
                font=("DejaVu Sans", 9, "bold"),
            ).pack(anchor="w", pady=(6, 0))
        elif res.get("can_setup_paper"):
            target_v = res.get("mc_version") or self._manual_server_mc_version() or "26.3"
            btn_lbl = f"Initialize Paper {target_v} Server" if res.get("has_paper_jar") else f"Download & Setup Paper {target_v}"
            self.paper_setup_btn = RoundedButton(
                self.folder_status_slot,
                text=btn_lbl,
                command=self._start_setup_paper_server,
                variant="primary",
                height=32,
                radius=8,
                font=("DejaVu Sans", 9, "bold"),
            )
            self.paper_setup_btn.pack(anchor="w", pady=(6, 0))

    def _can_preserve_bot1_token(self) -> bool:
        return (
            self.mode_var.get() == "repair"
            and not self.token_var.get().strip()
            and bool(self.ai_bot_id_var.get().strip())
            and (
                "DISCORD_TOKEN" in self.existing_secrets
                or bool((self.existing_install_info or {}).get("has_discord_secret"))
            )
        )

    def _discord_intent_issues(self) -> List[Tuple[str, str]]:
        info = self.discord_inspect_result
        if not isinstance(info, dict):
            return []
        issues: List[Tuple[str, str]] = []
        for key, label in (("ai_bot", "Bot 1 (Xyran AI)"), ("relay_bot", "Bot 2 (Minecraft Relay)")):
            bot = info.get(key)
            if isinstance(bot, dict) and bot.get("message_content_intent") is False:
                bot_id = str(bot.get("app_id") or bot.get("id") or "").strip()
                url = str(bot.get("bot_settings_url") or (f"https://discord.com/developers/applications/{bot_id}/bot" if bot_id else DISCORD_PORTAL_URL))
                issues.append((label, url))
        return issues

    def _discord_intent_issue(self) -> Optional[Tuple[str, str]]:
        issues = self._discord_intent_issues()
        return issues[0] if issues else None

    def _discord_server_issue(self) -> Optional[str]:
        info = self.discord_inspect_result
        if not isinstance(info, dict):
            return None
        if not info.get("shared_guilds"):
            return "Neither server has both bots yet. Invite both bots to your Discord server, then click Test Connection."
        if info.get("channel_verified") is False:
            return str(info.get("channel_error") or "One or both bots cannot access that text channel.")
        return None

    def _is_current_step_ready(self) -> bool:
        step_key, _ = self.steps[self.current_step_index]
        mode = self.mode_var.get()

        if step_key == "welcome":
            return True
        if step_key == "folder":
            return bool(validate_server_folder_live(self.folder_var.get(), mode, manual_mc_version=self._manual_server_mc_version())["valid"])
        if step_key == "cloudflare":
            return bool(self._selected_account_id())
        if step_key == "discord":
            t1_ok = self._can_preserve_bot1_token() or (validate_discord_token(self.token_var.get(), "AI Bot") is None)
            same_tokens = bool(self.token_var.get().strip()) and (self.token_var.get().strip() == self.relay_token_var.get().strip())
            return (
                t1_ok
                and validate_discord_token(self.relay_token_var.get(), "Relay Bot") is None
                and not same_tokens
                and not self._discord_intent_issues()
                and self._discord_server_issue() is None
                and validate_snowflake(self.owner_var.get(), "Owner") is None
                and validate_snowflake(self.guild_var.get(), "Guild") is None
                and validate_snowflake(self.channel_var.get(), "Channel") is None
            )
        if step_key == "ai_plan":
            for val, lbl in (
                (self.gemini_var.get(), "Gemini"),
                (self.openai_var.get(), "OpenAI"),
                (self.openrouter_var.get(), "OpenRouter"),
            ):
                if validate_optional_api_key(val, lbl) is not None:
                    return False
            return True
        if step_key == "player_detect":
            return True
        if step_key == "player_select":
            raw = self.folder_var.get().strip()
            return bool(raw and Path(raw).is_dir())
        if step_key == "player_compat":
            return bool(self._inspect_player_compat()["all_ok"])
        if step_key == "player_consent":
            return bool(self.player_consent_var.get())
        return True

    def _validate_current_step(self) -> Optional[str]:
        step_key, _ = self.steps[self.current_step_index]
        mode = self.mode_var.get()

        if step_key == "folder":
            check = validate_server_folder_live(self.folder_var.get(), mode, manual_mc_version=self._manual_server_mc_version())
            if not check["valid"]:
                return str(check["message"])

        elif step_key == "cloudflare":
            if not self._selected_account_id():
                return "Sign in with Cloudflare and pick your account before continuing."

        elif step_key == "discord":
            t1 = self.token_var.get().strip()
            t2 = self.relay_token_var.get().strip()
            if not self._can_preserve_bot1_token():
                err1 = validate_discord_token(t1, "Xyran AI Bot Token")
                if err1:
                    return err1
            err2 = validate_discord_token(t2, "Minecraft Relay Bot Token")
            if err2:
                return err2
            if t1 and t1 == t2:
                return "Please use two different Discord bot tokens."
            intent_issues = self._discord_intent_issues()
            if intent_issues:
                names = " & ".join(lbl for lbl, _u in intent_issues)
                return (
                    f"{names}: 'Message Content Intent' is OFF. Open Bot → Privileged Gateway Intents → "
                    "turn ON 'Message Content Intent' → Save Changes, then click Test Bots again."
                )
            srv_issue = self._discord_server_issue()
            if srv_issue:
                return srv_issue
            for val, label in (
                (self.owner_var.get(), "Your Discord User ID"),
                (self.guild_var.get(), "Discord Server ID"),
                (self.channel_var.get(), "Minecraft Chat Channel ID"),
            ):
                id_err = validate_snowflake(val, label)
                if id_err:
                    return id_err

        elif step_key == "ai_plan":
            for val, label in (
                (self.gemini_var.get(), "Gemini API Key"),
                (self.openai_var.get(), "OpenAI API Key"),
                (self.openrouter_var.get(), "OpenRouter API Key"),
            ):
                err = validate_optional_api_key(val, label)
                if err:
                    return err

        elif step_key == "player_select":
            raw = self.folder_var.get().strip()
            if not raw or not Path(raw).is_dir():
                return "Select your existing Minecraft Fabric instance folder."

        elif step_key == "player_compat":
            compat = self._inspect_player_compat()
            if not compat["all_ok"]:
                return compat["fix_hint"]

        elif step_key == "player_consent":
            if not self.player_consent_var.get():
                return "Please confirm the consent-based screen-sharing rule to install."

        elif step_key == "review":
            if controller is None:
                return f"Backend unavailable ({BACKEND_IMPORT_ERROR or 'import error'})."

        return None

    # ------------------------------------------------------------------
    # Actions & Sub-view Switches
    # ------------------------------------------------------------------
    def _select_primary_choice(self, kind: str) -> None:
        self._in_manage_hub = False
        if kind == "client":
            self.remote_export_var.set(False)
            self._select_mode("client")
        else:
            self._select_mode("export" if self.remote_export_var.get() else "server")

    def _on_remote_toggle(self) -> None:
        self._select_mode("export" if self.remote_export_var.get() else "server")

    def _select_mode(self, mode_key: str) -> None:
        if mode_key not in MODES:
            return
        self.mode_var.set(mode_key)
        self._in_manage_hub = mode_key in ("repair", "update", "uninstall") and getattr(self, "_in_manage_hub", False)
        self._rebuild_steps()
        if self.steps[min(self.current_step_index, len(self.steps) - 1)][0] == "welcome":
            if hasattr(self, "_welcome_cards"):
                srv, ply = self._welcome_cards
                if srv.winfo_exists() and ply.winfo_exists():
                    srv.set_selected(mode_key in ("server", "export"))
                    ply.set_selected(mode_key == "client")
            self._update_nav_buttons("welcome")
        else:
            self._show_step(self.current_step_index)

    def _apply_existing_install_info(self, info: Dict[str, Any]) -> None:
        self.existing_install_info = info
        self.existing_secrets = set(info.get("saved_secrets") or [])
        vals = info.get("values") or {}
        str_map = (
            ("relay_token", self.relay_token_var),
            ("owner", self.owner_var),
            ("guild", self.guild_var),
            ("channel", self.channel_var),
            ("ai_bot_id", self.ai_bot_id_var),
            ("display_name", self.display_name_var),
            ("trigger", self.trigger_var),
            ("language_mode", self.language_mode_var),
            ("personality_note", self.personality_note_var),
            ("model", self.model_var),
            ("ai_plan", self.ai_plan_var),
            ("ai_providers", self.ai_providers_var),
            ("gemini_model", self.gemini_model_var),
            ("openai_model", self.openai_model_var),
            ("openrouter_model", self.openrouter_model_var),
            ("daily", self.daily_var),
            ("budget", self.budget_var),
            ("days", self.days_var),
            ("output", self.output_var),
            ("context", self.context_var),
        )
        for key, var in str_map:
            v = str(vals.get(key) or "").strip()
            if v:
                var.set(v)
        if "vision_enabled" in vals:
            self.vision_enabled_var.set(str(vals["vision_enabled"]).lower() != "false")
        saved_acct = str(vals.get("account") or "").strip()
        if saved_acct and self.accounts:
            for aid, aname in self.accounts:
                if aid == saved_acct:
                    self.account_display_var.set(f"{aname} ({aid})")
                    break

    def _open_manage_mode(self) -> None:
        self._in_manage_hub = True
        self._pending_repair_after_connect = False
        self._preserve_edits_on_repair_connect = False
        self._auto_inspected_manage_path = ""
        self.mode_var.set("repair")
        self._rebuild_steps()
        self._show_step(0)

    def _open_player_vision_flow(self) -> None:
        self._select_primary_choice("client")
        self._show_step(1)

    def _set_manage_tab(self, tab: str) -> None:
        self.manage_tab_var.set(tab)
        self._show_step(0)

    def _launch_repair_wizard(self) -> None:
        folder = self.folder_var.get().strip()
        if folder and controller is not None and Path(folder).is_dir() and self.existing_install_info is None:
            try:
                self._apply_existing_install_info(controller.load_existing_install_config(folder, check_network=False))
            except Exception:
                pass
        self._in_manage_hub = False
        self.mode_var.set("repair")
        self._rebuild_steps()
        self._show_step(1)  # Go straight to folder step prefilled

    def _show_step_key(self, key: str) -> None:
        for idx, (skey, _lbl) in enumerate(self.steps):
            if skey == key:
                self._show_step(idx)
                return

    def _set_edit_tab(self, tab: str) -> None:
        self.edit_tab_var.set(tab)
        self._show_step(self.current_step_index)

    def _validate_edit_settings(self) -> Optional[str]:
        t1 = self.token_var.get().strip()
        t2 = self.relay_token_var.get().strip()
        if not self._can_preserve_bot1_token():
            err1 = validate_discord_token(t1, "Xyran AI Bot Token")
            if err1:
                return err1
        err2 = validate_discord_token(t2, "Minecraft Relay Bot Token")
        if err2:
            return err2
        if t1 and t1 == t2:
            return "Please use two different Discord bot tokens."
        for val, label in (
            (self.owner_var.get(), "Your Discord User ID"),
            (self.guild_var.get(), "Discord Server ID"),
            (self.channel_var.get(), "Minecraft Chat Channel ID"),
        ):
            id_err = validate_snowflake(val, label)
            if id_err:
                return id_err
        if self.ai_plan_var.get() == "custom":
            for val, label in (
                (self.gemini_var.get(), "Gemini API Key"),
                (self.openai_var.get(), "OpenAI API Key"),
                (self.openrouter_var.get(), "OpenRouter API Key"),
            ):
                err = validate_optional_api_key(val, label)
                if err:
                    return err
        return None

    def _launch_edit_settings(self) -> None:
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir() or not (Path(folder) / ".xyran/receipt.json").is_file():
            self._show_validation("Select an installed Xyran server folder first.")
            return
        if self.existing_install_info is None and controller is not None:
            try:
                self._apply_existing_install_info(controller.load_existing_install_config(folder, check_network=False))
            except Exception:
                pass
        self._clear_validation()
        self._in_manage_hub = True
        self.mode_var.set("repair")
        self._rebuild_steps()
        self._show_step_key("edit_settings")

    def _apply_edited_settings(self) -> None:
        if self.is_busy or controller is None:
            return
        err = self._validate_edit_settings()
        if err:
            self._show_validation(err)
            return
        self._clear_validation()
        if not self.accounts or not self._selected_account_id():
            self._pending_repair_after_connect = True
            self._preserve_edits_on_repair_connect = True
            self._start_cloudflare_connect()
            return
        self._preserve_edits_on_repair_connect = False
        self._in_manage_hub = True
        self.mode_var.set("repair")
        self._rebuild_steps()
        self._show_step_key("progress")
        self._start_execution()

    def _start_quick_repair(self) -> None:
        if self.is_busy or controller is None:
            return
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            self._show_validation("Select an existing Xyran server folder first.")
            return
        if not (Path(folder) / ".xyran/receipt.json").is_file():
            self._show_validation("No .xyran/receipt.json found in this folder to repair.")
            return
        self._clear_validation()
        self._preserve_edits_on_repair_connect = False
        if not self.accounts or not self._selected_account_id():
            self._pending_repair_after_connect = True
            self._start_cloudflare_connect()
            return
        self.is_busy = True
        threading.Thread(
            target=lambda: self._safe_call(lambda: controller.load_existing_install_config(folder), "repair_ready_ok", "diagnose_err"),
            daemon=True,
        ).start()

    def _finish_to_welcome(self) -> None:
        self._in_manage_hub = False
        self.mode_var.set("server" if not self.remote_export_var.get() else "export")
        self._rebuild_steps()
        self._show_step(0)

    def _close_wizard(self) -> None:
        if controller is not None and getattr(controller, "PROFILE", None) is not None:
            try:
                controller.PROFILE.cleanup()
            except Exception:
                pass
            controller.PROFILE = None
        self.root.destroy()

    def _set_discord_substep(self, sub: int) -> None:
        self.discord_substep = max(0, min(sub, 2))
        self._show_step(self.current_step_index)

    def _set_ai_plan(self, plan: str) -> None:
        self.ai_plan_var.set(plan)
        self._show_step(self.current_step_index)

    def _set_provider_tab(self, provider: str) -> None:
        self.active_provider_tab.set(provider)
        self._show_step(self.current_step_index)

    def _pick_player_instance(self, path: str) -> None:
        self.folder_var.set(path)
        self._show_step(self.current_step_index)

    def _reset_recommended_settings(self) -> None:
        self.display_name_var.set("Xyran")
        self.trigger_var.set("xyran")
        self.language_mode_var.set("auto")
        self.personality_note_var.set("")
        self.model_var.set("@cf/meta/llama-3.1-8b-instruct-fp8-fast")
        self.ai_providers_var.set("gemini,openai,openrouter")
        self.gemini_model_var.set("gemini-2.5-flash")
        self.openai_model_var.set("gpt-4o-mini")
        self.openrouter_model_var.set("openrouter/free")
        self.vision_enabled_var.set(True)
        self.daily_var.set("200")
        self.budget_var.set("7800")
        self.days_var.set("7")
        self.output_var.set("128")
        self.context_var.set("3000")

    def _open_url(self, url: str) -> None:
        try:
            if sys.platform.startswith("linux") and shutil.which("xdg-open"):
                env = dict(os.environ)
                meipass = str(getattr(sys, "_MEIPASS", "") or "")
                if meipass and "LD_LIBRARY_PATH" in env:
                    parts = [p for p in env["LD_LIBRARY_PATH"].split(os.pathsep) if meipass not in p]
                    if parts:
                        env["LD_LIBRARY_PATH"] = os.pathsep.join(parts)
                    else:
                        env.pop("LD_LIBRARY_PATH", None)
                subprocess.Popen(["xdg-open", url], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return
            if not webbrowser.open(url, new=2):
                self._show_validation(f"Could not open browser automatically. Visit: {url}", tone="warning")
        except Exception as exc:
            self._show_validation(f"Could not open browser: {exc}")

    def _browse_folder(self) -> None:
        initial = self.folder_var.get().strip() or str(Path.home())
        if not Path(initial).is_dir():
            initial = str(Path.home())
        selected = filedialog.askdirectory(parent=self.root, title="Select Folder", initialdir=initial)
        if selected:
            self.folder_var.set(selected)
            self._clear_validation()

    def _browse_release_dir(self) -> None:
        selected = filedialog.askdirectory(parent=self.root, title="Select Signed Release Folder")
        if selected:
            self.update_release_dir_var.set(selected)

    def _browse_pubkey(self) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Select Ed25519 Public Key (.pem)",
            filetypes=[("PEM Public Key", "*.pem"), ("All files", "*.*")],
        )
        if selected:
            self.update_pubkey_var.set(selected)

    def _selected_account_id(self) -> str:
        val = self.account_display_var.get().strip()
        m = re.search(r"\(([0-9a-f]{32})\)$", val)
        if m:
            return m.group(1)
        if len(self.accounts) == 1:
            return self.accounts[0][0]
        return ""

    def _inspect_player_compat(self) -> Dict[str, Any]:
        raw = self.folder_var.get().strip()
        p = Path(raw) if raw else Path("")
        dir_ok = bool(raw and p.is_dir())
        if not dir_ok:
            return {
                "dir_ok": False,
                "mc_version": None,
                "fabric_ok": False,
                "fapi_ok": False,
                "conflict_ok": True,
                "java_ok": False,
                "is_paper_server": False,
                "is_official_mc": False,
                "can_auto_install": False,
                "shared_profiles": [],
                "duplicate_fapi": [],
                "artifact_filename": "XyranSharing.jar",
                "fabric_msg": "Folder missing",
                "fapi_msg": "Mods folder missing",
                "conflict_msg": "No conflicting mod found",
                "fix_hint": "Select a valid Minecraft Fabric instance folder.",
                "all_ok": False,
            }

        is_paper_server = bool(controller is not None and controller.paper(p))
        java_major = controller.detect_java_version()[0] if controller is not None else None
        manual_mc = self._manual_client_mc_version()
        dist_dir = getattr(controller, "ART", None) if controller is not None else None
        info = (
            compat_resolver.inspect_client_instance(
                p,
                manual_mc_version=manual_mc,
                java_major=java_major,
                dist_dir=dist_dir,
            )
            if compat_resolver is not None
            else {}
        )

        mc_v = info.get("mc_version") or info.get("detected_mc_version") or "Unknown"
        fabric_ok = bool(info.get("fabric_ok"))
        fapi_ok = bool(info.get("fapi_ok"))
        conflict_ok = bool(info.get("conflict_ok"))
        java_ok = bool(info.get("java_ok"))
        is_official_mc = info.get("launcher") == "Minecraft Launcher"
        can_auto_install = bool(info.get("can_auto_install")) and not is_paper_server
        art = info.get("artifact") or {}
        art_name = str(art.get("artifact_filename") or "XyranSharing.jar")
        art_available = art.get("path") is not None

        if fabric_ok:
            fabric_msg = f"{info.get('launcher', 'Fabric')} {mc_v} (Loader {info.get('fabric_loader')})"
        else:
            fabric_msg = info.get("reason") or f"Requires Fabric Loader for {mc_v}"

        fapi_files = info.get("fapi_files") or []
        dup_fapi = info.get("duplicate_fapi") or []
        if dup_fapi:
            fapi_msg = f"Duplicate/wrong Fabric API: {', '.join(dup_fapi)}"
        elif fapi_ok and fapi_files:
            fapi_msg = f"Found {fapi_files[0]}"
        else:
            fapi_msg = f"Install Fabric API for {mc_v} in mods/"

        conflicts = info.get("conflicts") or []
        if is_paper_server:
            fix_hint = f"This folder is a Paper {mc_v} server, not a Minecraft client. Switch to Server Setup or pick a client folder."
            conflict_msg = "Server folder selected"
        elif conflicts:
            conflict_msg = conflicts[0]
            fix_hint = conflicts[0]
        elif not fabric_ok and is_official_mc:
            conflict_msg = "No conflicting mod found"
            fix_hint = f"Missing Fabric Loader {mc_v} / Fabric API {mc_v}. Click 'Auto-Install Missing Requirements' below."
        elif not fabric_ok:
            conflict_msg = "No conflicting mod found"
            fix_hint = f"In PrismLauncher, enable Minecraft {mc_v} + Fabric Loader, or select your .minecraft folder."
        elif not fapi_ok:
            conflict_msg = "No conflicting mod found"
            fix_hint = f"Missing Fabric API {mc_v} in mods/. Click 'Auto-Install Missing Requirements' below."
        elif not art_available:
            conflict_msg = f"{art_name} unavailable"
            fix_hint = f"XyranSharing build for Minecraft {mc_v} ({art_name}) is not present locally."
        else:
            conflict_msg = f"Compatible ({art_name})"
            fix_hint = ""

        return {
            "dir_ok": True,
            "mc_version": mc_v,
            "fabric_ok": fabric_ok,
            "fapi_ok": fapi_ok,
            "conflict_ok": conflict_ok and art_available,
            "java_ok": java_ok,
            "is_paper_server": is_paper_server,
            "is_official_mc": is_official_mc,
            "can_auto_install": can_auto_install,
            "shared_profiles": info.get("shared_profiles") or [],
            "duplicate_fapi": dup_fapi,
            "artifact_filename": art_name,
            "fabric_msg": fabric_msg,
            "fapi_msg": fapi_msg,
            "conflict_msg": conflict_msg,
            "fix_hint": fix_hint,
            "all_ok": bool(fabric_ok and fapi_ok and conflict_ok and java_ok and art_available and not is_paper_server),
        }

    def _switch_to_server_with_folder(self) -> None:
        self._in_manage_hub = False
        self.remote_export_var.set(False)
        self.mode_var.set("server")
        self._rebuild_steps()
        self._show_step(1)

    def _create_isolated_player_profile(self, checks: Optional[Dict[str, Any]] = None) -> None:
        if self.is_busy or controller is None:
            return
        base_dir = self.folder_var.get().strip()
        if not base_dir or not Path(base_dir).is_dir():
            self._show_validation("Select your .minecraft folder first.")
            return
        info = checks if isinstance(checks, dict) else self._inspect_player_compat()
        target_mc = self._manual_client_mc_version() or info.get("mc_version") or "26.3"
        if target_mc == "Unknown":
            target_mc = "26.3"
        try:
            isolated = controller.create_isolated_client_gamedir(base_dir, mc_version=target_mc)
            self.folder_var.set(str(isolated))
            self._clear_validation()
            self._show_step(self.current_step_index)
            self._show_validation(
                f"Prepared isolated Fabric {target_mc} profile folder at {isolated}.",
                tone="info",
            )
        except Exception as exc:
            self._show_validation(f"Could not create isolated profile folder: {exc}")

    def _start_player_auto_fix(self) -> None:
        if self.is_busy or controller is None:
            return
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            self._show_validation("Select your Minecraft client folder first.")
            return
        checks = self._inspect_player_compat()
        self._clear_validation()
        self.is_busy = True
        if hasattr(self, "player_autofix_btn") and self.player_autofix_btn.winfo_exists():
            self.player_autofix_btn.configure(state="disabled", text="Installing...")
        self._update_nav_buttons()

        def _worker() -> None:
            try:
                target_mc = self._manual_client_mc_version() or checks.get("mc_version")
                if not target_mc or target_mc == "Unknown":
                    target_mc = "26.3"
                if checks["is_official_mc"] and not checks["fabric_ok"]:
                    controller.install_fabric_loader_official(folder, mc_version=target_mc)
                if not checks["fapi_ok"]:
                    controller.install_fabric_api(folder, mc_version=target_mc)
                self.ui_queue.put(("player_fix_ok", f"Fabric {target_mc} requirements installed cleanly."))
            except Exception as exc:
                self.ui_queue.put(("player_fix_err", str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def _start_setup_paper_server(self) -> None:
        if self.is_busy or controller is None:
            return
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            self._show_validation("Choose an existing folder first.")
            return
        target_mc = self._manual_server_mc_version() or "26.3"
        if not messagebox.askyesno(
            "Minecraft EULA",
            f"Initializing Paper {target_mc} requires accepting Mojang's Minecraft EULA (https://aka.ms/MinecraftEULA).\n\nAccept EULA and download/prepare Paper {target_mc} here?",
            parent=self.root,
        ):
            return
        self._clear_validation()
        self.is_busy = True
        if hasattr(self, "paper_setup_btn") and self.paper_setup_btn.winfo_exists():
            self.paper_setup_btn.configure(state="disabled", text=f"Setting up Paper {target_mc}...")
        self._update_nav_buttons()

        def _worker() -> None:
            try:
                self.ui_queue.put(("paper_setup_ok", controller.setup_paper_server(folder, accept_eula=True, mc_version=target_mc)))
            except Exception as exc:
                self.ui_queue.put(("paper_setup_err", str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def _open_notices_dialog(self) -> None:
        dlg = tk.Toplevel(self.root)
        dlg.title("About & Privacy — Xyran AI")
        dlg.configure(bg=COLORS["bg"])
        dlg.transient(self.root)
        dlg.grab_set()
        dlg.geometry("660x460")
        dlg.minsize(620, 420)

        tk.Label(
            dlg, text="About Xyran AI & Privacy", bg=COLORS["bg"], fg=COLORS["text"],
            font=("DejaVu Sans", 15, "bold"),
        ).pack(anchor="w", padx=22, pady=(18, 4))
        tk.Label(
            dlg,
            text="Your bots, tokens, keys, Worker, and memory run strictly inside your own accounts.",
            bg=COLORS["bg"], fg=COLORS["text_secondary"], font=("DejaVu Sans", 9),
        ).pack(anchor="w", padx=22, pady=(0, 10))

        # Pack bottom action bar before expanding Text so buttons stay visible at every height
        btn_row = tk.Frame(dlg, bg=COLORS["bg"])
        btn_row.pack(side="bottom", fill="x", padx=22, pady=(0, 16))
        RoundedButton(
            btn_row,
            text="Manage Installation...",
            command=lambda: (dlg.destroy(), self._open_manage_mode()),
            variant="secondary",
            height=34,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        ).pack(side="left", padx=(0, 8))
        RoundedButton(
            btn_row,
            text="Optional: Player Vision Mod...",
            command=lambda: (dlg.destroy(), self._open_player_vision_flow()),
            variant="ghost",
            height=34,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        ).pack(side="left")
        RoundedButton(
            btn_row, text="Close", command=dlg.destroy, variant="primary", width=110, height=34, radius=8
        ).pack(side="right")

        txt = tk.Text(
            dlg, wrap="word", height=12, bg=COLORS["bg_secondary"], fg=COLORS["text"],
            relief="flat", bd=0, padx=14, pady=12, font=("DejaVu Sans", 9),
            highlightthickness=1, highlightbackground=COLORS["border"],
        )
        txt.pack(fill="both", expand=True, padx=22, pady=(0, 12))

        notices_path = PROJECT_ROOT / "docs/LICENSES_AND_NOTICES.md"
        if notices_path.is_file():
            content = notices_path.read_text(encoding="utf-8")
        else:
            content = (
                "Xyran AI — Minecraft Community Edition (Self-Hosted Minecraft AI)\n\n"
                "- Credentials never leave your machine and are stored locally with 0600 permissions.\n"
                "- Screen sharing (XyranSharing) is strictly consent-based: only on /xyran vision + !vision yes.\n"
                "- Xyran AI never auto-restarts or modifies running worlds.\n"
                "- DiscordSRV 1.30.5 runtime files follow DiscordSRV licensing terms."
            )
        txt.insert("1.0", content)
        txt.configure(state="disabled")

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------
    def _go_back(self) -> None:
        if self.is_busy or self.current_step_index <= 0:
            return
        if self.current_step_index == 1 and self.mode_var.get() == "client":
            self.mode_var.set("export" if self.remote_export_var.get() else "server")
            self._rebuild_steps()
        self._show_step(self.current_step_index - 1)

    def _go_next(self) -> None:
        if self.is_busy:
            return
        err = self._validate_current_step()
        if err:
            self._show_validation(err)
            return
        step_key, _ = self.steps[self.current_step_index]
        if step_key in ("review", "player_consent"):
            self._show_step(self.current_step_index + 1)
            self._start_execution()
            return
        if self.current_step_index + 1 < len(self.steps):
            self._show_step(self.current_step_index + 1)

    # ------------------------------------------------------------------
    # Background tasks & execution
    # ------------------------------------------------------------------
    def _start_cloudflare_connect(self) -> None:
        if self.is_busy or controller is None:
            return
        self._clear_validation()
        self.is_busy = True
        self.active_task_kind = "connect"
        self._cf_connect_cancelled = False
        self.cf_status_var.set("Waiting for authentication...")
        if hasattr(self, "cf_connect_btn") and self.cf_connect_btn.winfo_exists():
            self.cf_connect_btn.configure(state="disabled", text="Waiting for authentication...")
        if hasattr(self, "cf_cancel_btn") and self.cf_cancel_btn.winfo_exists():
            self.cf_cancel_btn.pack(side="left", padx=(10, 0))
        self._update_nav_buttons()

        def _worker() -> None:
            try:
                def _on_status(stage: str) -> None:
                    self.ui_queue.put(("connect_stage", stage))

                accts = controller.connect(on_status=_on_status)
                prereq = None
                if accts:
                    self.ui_queue.put(("connect_verifying", None))
                    prereq = controller.check_cloudflare_prerequisites(accts[0][0], known_accounts=accts)
                self.ui_queue.put(("connect_ok", (accts, prereq)))
            except Exception as exc:
                self.ui_queue.put(("connect_err", redact_secrets(str(exc), self._collect_secrets())))

        threading.Thread(target=_worker, daemon=True).start()

    def _cancel_cloudflare_connect(self) -> None:
        self._cf_connect_cancelled = True
        self._pending_repair_after_connect = False
        if controller is not None and hasattr(controller, "cancel_active_cli"):
            controller.cancel_active_cli()
        self.is_busy = False
        self.active_task_kind = None
        self.cf_status_var.set("Sign-in cancelled.")
        if self.steps and self.steps[self.current_step_index][0] in ("cloudflare", "manage"):
            self._show_step(self.current_step_index)

    def _on_account_selected(self) -> None:
        acct_id = self._selected_account_id()
        if not acct_id or self.is_busy or controller is None:
            return
        self.is_busy = True
        threading.Thread(
            target=lambda: self._safe_call(lambda: controller.check_cloudflare_prerequisites(acct_id), "cf_prereq_ok", "connect_err"),
            daemon=True,
        ).start()

    def _start_detect_targets(self) -> None:
        if self.is_busy or controller is None:
            return
        self._clear_validation()
        self.is_busy = True
        if hasattr(self, "detect_btn") and self.detect_btn.winfo_exists():
            self.detect_btn.configure(state="disabled", text="Scanning...")

        def _worker() -> None:
            try:
                res = controller.detect_targets()
                res["checked_empty"] = not res.get("servers")
                self.ui_queue.put(("detect_ok", res))
            except Exception as exc:
                self.ui_queue.put(("detect_err", str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_detected_choice(self) -> None:
        choice = self.detected_choice_var.get().strip()
        if choice:
            self.folder_var.set(choice.split("  (", 1)[0].strip())

    def _start_discord_inspect(self, advance_on_ok: bool = False) -> None:
        if self.is_busy or controller is None:
            return
        t1 = self.token_var.get().strip()
        t2 = self.relay_token_var.get().strip()
        if not self._can_preserve_bot1_token():
            err1 = validate_discord_token(t1, "Xyran AI Bot Token")
            if err1:
                self._show_validation(err1)
                return
        err2 = validate_discord_token(t2, "Minecraft Relay Bot Token")
        if err2:
            self._show_validation(err2)
            return
        if t1 and t1 == t2:
            self._show_validation("Please use two distinct Discord bot tokens.")
            return
        if not t1 and self._can_preserve_bot1_token():
            if advance_on_ok:
                self.discord_substep = 1
                self._show_step(self.current_step_index)
            else:
                self._show_validation("Bot 1 token is saved on Cloudflare. Bot 2 & channel will be verified during Repair.", tone="info")
            return
        self._clear_validation()
        self.is_busy = True
        self._advance_discord_after_inspect = advance_on_ok
        if hasattr(self, "discord_inspect_btn") and self.discord_inspect_btn.winfo_exists():
            self.discord_inspect_btn.configure(state="disabled", text="Testing...")
        gid = self.guild_var.get().strip() or None
        cid = self.channel_var.get().strip() or None

        def _worker() -> None:
            try:
                self.ui_queue.put(("discord_ok", controller.inspect_discord_setup(t1, t2, gid, cid)))
            except Exception as exc:
                self.ui_queue.put(("discord_err", redact_secrets(str(exc), self._collect_secrets())))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_guild_picked(self) -> None:
        m = re.search(r"\((\d{17,20})\)$", self.guild_choice_var.get().strip())
        if m:
            self.guild_var.set(m.group(1))
            self._start_discord_inspect(advance_on_ok=False)

    def _on_channel_picked(self) -> None:
        m = re.search(r"\((\d{17,20})\)$", self.channel_choice_var.get().strip())
        if m:
            self.channel_var.set(m.group(1))
            self._start_discord_inspect(advance_on_ok=False)

    def _apply_suggested_owner(self) -> None:
        info = self.discord_inspect_result or {}
        sug = str(info.get("suggested_owner_id") or "").strip()
        if sug:
            self.owner_var.set(sug)

    def _start_probe_providers(self) -> None:
        if self.is_busy or controller is None:
            return
        self._clear_validation()
        self.is_busy = True
        if hasattr(self, "probe_btn") and self.probe_btn.winfo_exists():
            self.probe_btn.configure(state="disabled", text="Testing...")
        opts = self._build_install_options()
        secrets_list = self._collect_secrets()

        def _worker() -> None:
            try:
                self.ui_queue.put(("probe_ok", controller.probe_providers(opts)))
            except Exception as exc:
                self.ui_queue.put(("probe_err", redact_secrets(str(exc), secrets_list)))

        threading.Thread(target=_worker, daemon=True).start()

    def _start_diagnose(self) -> None:
        if self.is_busy or controller is None:
            return
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            self._show_validation("Select an existing server folder first.")
            return
        self._clear_validation()
        self.is_busy = True
        if hasattr(self, "diag_btn") and self.diag_btn.winfo_exists():
            self.diag_btn.configure(state="disabled", text="Inspecting...")

        def _inspect() -> Dict[str, Any]:
            diag = controller.diagnose(folder)
            existing = controller.load_existing_install_config(folder)
            return {"diagnose": diag, "existing": existing}

        threading.Thread(
            target=lambda: self._safe_call(_inspect, "diagnose_ok", "diagnose_err"),
            daemon=True,
        ).start()

    def _start_rollback(self) -> None:
        if self.is_busy or controller is None:
            return
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            self._show_validation("Select an existing server folder first.")
            return
        if not messagebox.askyesno("Restore Backup", "Restore the local backup for this folder?", parent=self.root):
            return
        self.is_busy = True
        threading.Thread(
            target=lambda: self._safe_call(lambda: controller.rollback(folder), "diagnose_ok", "diagnose_err"),
            daemon=True,
        ).start()

    def _start_manage_update(self) -> None:
        if self.is_busy:
            return
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            self._show_validation("Select an existing server folder first.")
            return
        if not self.update_release_dir_var.get().strip():
            self._show_validation("Select a signed release folder or feed URL.")
            return
        pub = self.update_pubkey_var.get().strip()
        if not pub or not Path(pub).is_file():
            self._show_validation("Select a valid Ed25519 public key (.pem).")
            return
        self.mode_var.set("update")
        self._rebuild_steps()
        self._show_step_key("progress")
        self._start_execution()

    def _start_manage_uninstall(self) -> None:
        if self.is_busy:
            return
        folder = self.folder_var.get().strip()
        if not folder or not Path(folder).is_dir():
            self._show_validation("Select an existing server folder first.")
            return
        extra = " and delete the Cloudflare Worker" if self.uninstall_worker_var.get() else ""
        if not messagebox.askyesno(
            "Confirm Uninstall",
            f"Remove XyranBridge from {folder}{extra}?\nYour Minecraft worlds and saves will stay untouched.",
            parent=self.root,
        ):
            return
        self.mode_var.set("uninstall")
        self._rebuild_steps()
        self._show_step_key("progress")
        self._start_execution()

    def _safe_call(self, fn: Callable[[], Any], ok_kind: str, err_kind: str) -> None:
        try:
            self.ui_queue.put((ok_kind, fn()))
        except Exception as exc:
            self.ui_queue.put((err_kind, redact_secrets(str(exc), self._collect_secrets())))

    def _collect_secrets(self) -> List[str]:
        return [
            self.token_var.get(),
            self.relay_token_var.get(),
            self.gemini_var.get(),
            self.openai_var.get(),
            self.openrouter_var.get(),
        ]

    def _build_install_options(self) -> Dict[str, str]:
        return {
            "account": self._selected_account_id(),
            "folder": self.folder_var.get().strip(),
            "mode": self.mode_var.get(),
            "mc_version": self._manual_server_mc_version() or "",
            "token": self.token_var.get().strip(),
            "relay_token": self.relay_token_var.get().strip(),
            "ai_bot_id": self.ai_bot_id_var.get().strip(),
            "owner": self.owner_var.get().strip(),
            "guild": self.guild_var.get().strip(),
            "channel": self.channel_var.get().strip(),
            "ai_plan": self.ai_plan_var.get().strip(),
            "gemini": self.gemini_var.get().strip() if self.ai_plan_var.get() == "custom" else "",
            "openai": self.openai_var.get().strip() if self.ai_plan_var.get() == "custom" else "",
            "openrouter": self.openrouter_var.get().strip() if self.ai_plan_var.get() == "custom" else "",
            "display_name": self.display_name_var.get().strip(),
            "trigger": self.trigger_var.get().strip(),
            "language_mode": self.language_mode_var.get().strip(),
            "personality_note": self.personality_note_var.get().strip(),
            "model": self.model_var.get().strip(),
            "ai_providers": self.ai_providers_var.get().strip(),
            "gemini_model": self.gemini_model_var.get().strip(),
            "openai_model": self.openai_model_var.get().strip(),
            "openrouter_model": self.openrouter_model_var.get().strip(),
            "vision_enabled": "true" if self.vision_enabled_var.get() else "false",
            "daily": self.daily_var.get().strip(),
            "budget": self.budget_var.get().strip(),
            "days": self.days_var.get().strip(),
            "output": self.output_var.get().strip(),
            "context": self.context_var.get().strip(),
        }

    def _start_execution(self) -> None:
        if self.is_busy or controller is None:
            return
        mode = self.mode_var.get()
        self.cancel_event.clear()
        self.is_busy = True
        self.active_task_kind = mode
        self.completed_ops = []
        self.last_client_result = None
        self.last_install_result = None
        self.progress_stage_var.set("Starting..." if mode != "client" else "Installing XyranSharing.jar...")
        self.progress_pct_var.set("5%")
        if hasattr(self, "progress_bar") and self.progress_bar.winfo_exists():
            self.progress_bar.configure(value=5)
        self._update_nav_buttons("progress")

        options = self._build_install_options()
        secrets_list = self._collect_secrets()

        if mode == "client":
            folder = options["folder"]
            target_mc = self._manual_client_mc_version()
            self._append_log(f"Installing XyranSharing.jar into {folder}")
            threading.Thread(
                target=lambda: self._safe_exec(lambda: ("client_ok", controller.client(folder, mc_version=target_mc)), secrets_list),
                daemon=True,
            ).start()
            return

        if mode == "uninstall":
            folder = options["folder"]
            del_worker = self.uninstall_worker_var.get()
            self._append_log(f"Uninstalling Xyran AI from {folder}")
            threading.Thread(
                target=lambda: self._safe_exec(
                    lambda: ("exec_ok", controller.uninstall(folder, delete_worker=del_worker)), secrets_list
                ),
                daemon=True,
            ).start()
            return

        if mode == "update":
            if updater_release is None:
                self._finish_execution_error("Updater module is unavailable.", "")
                return
            folder = options["folder"]
            rel_src = self.update_release_dir_var.get().strip()
            pub_path = Path(self.update_pubkey_var.get().strip())
            channel = self.update_channel_var.get().strip()

            def _do_update() -> Tuple[str, Any]:
                srv_check = validate_server_folder_live(folder, "repair", manual_mc_version=self._manual_server_mc_version())
                target_mc = srv_check.get("mc_version")
                inst_ver = getattr(controller, "VERSION", "0.2.0")
                self.ui_queue.put(("progress", "Verifying Ed25519 release signature"))
                feed = updater_release.discover_feed(
                    rel_src,
                    pub_path,
                    expected_channel=channel,
                    expected_minecraft=target_mc,
                    installer_version=inst_ver,
                )
                self.ui_queue.put(("progress", f"Applying Xyran v{feed['version']}"))
                argv = [
                    "apply", "--release-dir", rel_src, "--target-dir", folder,
                    "--public-key", str(pub_path), "--channel", channel, "--layout", "server",
                    "--installer-version", inst_ver,
                ]
                if target_mc:
                    argv.extend(["--minecraft-version", str(target_mc)])
                rc = updater_release.main(argv)
                if rc != 0:
                    raise RuntimeError("Update command exited with non-zero status.")
                return (
                    "exec_ok",
                    {
                        "Release Signature": "Verified (Ed25519)",
                        "Version": str(feed["version"]),
                        "Minecraft": str(target_mc or "Auto"),
                        "Paper Bridge": "Updated (restart server)",
                        "Keys & Memory": "Preserved",
                    },
                )

            threading.Thread(target=lambda: self._safe_exec(_do_update, secrets_list), daemon=True).start()
            return

        def _progress_cb(msg: str) -> None:
            self.ui_queue.put(("progress", redact_secrets(str(msg), secrets_list)))

        def _do_install() -> Tuple[str, Any]:
            res = controller.install(options, _progress_cb, self.cancel_event.is_set)
            if self.cancel_event.is_set():
                return ("exec_cancelled", "Cancelled cleanly by user.")
            return ("exec_ok", res)

        threading.Thread(target=lambda: self._safe_exec(_do_install, secrets_list), daemon=True).start()

    def _safe_exec(self, fn: Callable[[], Tuple[str, Any]], secrets_list: List[str]) -> None:
        try:
            self.ui_queue.put(fn())
        except Exception as exc:
            if self.cancel_event.is_set():
                self.ui_queue.put(("exec_cancelled", redact_secrets(str(exc), secrets_list)))
            else:
                self.ui_queue.put(("exec_err", (redact_secrets(str(exc), secrets_list), redact_secrets(traceback.format_exc(), secrets_list))))

    def _request_cancel(self) -> None:
        if not self.is_busy:
            return
        self.cancel_event.set()
        self.progress_stage_var.set("Cancelling at next safe checkpoint...")
        self._update_nav_buttons("progress")

    def _append_log(self, msg: str) -> None:
        safe = redact_secrets(msg, self._collect_secrets())
        if hasattr(self, "log_text") and self.log_text.winfo_exists():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", safe.rstrip() + "\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

    def _finish_execution_error(self, err: str, headline: str = "Installation interrupted") -> None:
        self.is_busy = False
        self.active_task_kind = None
        self.progress_stage_var.set(headline)
        self.progress_pct_var.set("Stopped")
        if hasattr(self, "progress_error_slot") and self.progress_error_slot.winfo_exists():
            for ch in self.progress_error_slot.winfo_children():
                ch.destroy()
            InfoBanner(self.progress_error_slot, err, tone="danger").pack(fill="x")
        if hasattr(self, "action_after_frame") and self.action_after_frame.winfo_exists():
            for ch in self.action_after_frame.winfo_children():
                ch.destroy()
            RoundedButton(
                self.action_after_frame, text="Retry", command=self._start_execution, variant="primary", width=110, height=34
            ).pack(side="left", padx=(0, 8))
            RoundedButton(
                self.action_after_frame, text="Back to Edit", command=self._go_back, variant="secondary", width=120, height=34
            ).pack(side="left")
            low_err = err.lower()
            if "workers.dev" in low_err or "subdomain" in low_err:
                acct = self._selected_account_id()
                cf_url = (
                    f"https://dash.cloudflare.com/{acct}/workers-and-pages"
                    if re.fullmatch(r"[0-9a-f]{32}", acct)
                    else "https://dash.cloudflare.com/?to=/:account/workers-and-pages"
                )
                RoundedButton(
                    self.action_after_frame,
                    text="Open Subdomain Setup ↗",
                    command=lambda u=cf_url: self._open_url(u),
                    variant="soft",
                    width=205,
                    height=34,
                ).pack(side="left", padx=(8, 0))
            elif "verify your cloudflare account email" in low_err:
                RoundedButton(
                    self.action_after_frame,
                    text="Open Cloudflare Dashboard ↗",
                    command=lambda: self._open_url("https://dash.cloudflare.com"),
                    variant="soft",
                    width=225,
                    height=34,
                ).pack(side="left", padx=(8, 0))
        self._update_nav_buttons("progress")

    def _poll_queue(self) -> None:
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                self._handle_queue_event(kind, payload)
        except queue.Empty:
            pass
        self.root.after(80, self._poll_queue)

    def _handle_queue_event(self, kind: str, payload: Any) -> None:
        step_key = self.steps[self.current_step_index][0] if self.steps else ""

        if kind == "connect_stage":
            if payload == "preparing":
                msg = "Preparing Cloudflare tools (first run)..."
            else:
                msg = "Waiting for authentication..."
            self.cf_status_var.set(msg)
            if hasattr(self, "cf_connect_btn") and self.cf_connect_btn.winfo_exists():
                self.cf_connect_btn.configure(state="disabled", text=msg)

        elif kind == "connect_verifying":
            self.cf_status_var.set("Verifying connection...")
            if hasattr(self, "cf_connect_btn") and self.cf_connect_btn.winfo_exists():
                self.cf_connect_btn.configure(state="disabled", text="Verifying connection...")

        elif kind == "connect_ok":
            self.is_busy = False
            self.active_task_kind = None
            accts, prereq = payload
            self.accounts = accts
            self.cf_prereq_result = prereq
            want_repair = bool(getattr(self, "_pending_repair_after_connect", False))
            preserve_edits = bool(getattr(self, "_preserve_edits_on_repair_connect", False))
            self._pending_repair_after_connect = False
            self._preserve_edits_on_repair_connect = False
            if accts:
                first_id, first_name = accts[0]
                self.account_display_var.set(f"{first_name} ({first_id})")
                self.cf_status_var.set(f"Connected: {first_name}")
                if want_repair and preserve_edits:
                    self._in_manage_hub = True
                    self.mode_var.set("repair")
                    self._rebuild_steps()
                    self._show_step_key("progress")
                    self._start_execution()
                    return
                if want_repair and controller is not None:
                    folder = self.folder_var.get().strip()
                    if folder and Path(folder).is_dir():
                        self.is_busy = True
                        threading.Thread(
                            target=lambda: self._safe_call(
                                lambda: controller.load_existing_install_config(folder),
                                "repair_ready_ok",
                                "diagnose_err",
                            ),
                            daemon=True,
                        ).start()
                        return
                if step_key in ("cloudflare", "edit_settings"):
                    self._show_step(self.current_step_index)
                elif step_key == "manage":
                    self._auto_inspected_manage_path = ""
                    self._show_step(self.current_step_index)
            else:
                self.account_display_var.set("")
                self.cf_status_var.set("No eligible Cloudflare account found")
                if step_key in ("cloudflare", "manage", "edit_settings"):
                    self._show_step(self.current_step_index)
                self._show_validation(
                    "No eligible Cloudflare account was found in this session. Sign in with a separate Cloudflare account (protected personal accounts are skipped)."
                )
                self._update_nav_buttons(step_key)

        elif kind == "repair_ready_ok":
            self.is_busy = False
            if isinstance(payload, dict):
                self._apply_existing_install_info(payload)
                if payload.get("can_quick_repair") and self._selected_account_id():
                    self._in_manage_hub = True
                    self.mode_var.set("repair")
                    self._rebuild_steps()
                    self._show_step_key("progress")
                    self._start_execution()
                    return
                missing = ", ".join(payload.get("missing") or [])
                self._launch_edit_settings()
                if missing:
                    self._show_validation(
                        f"Existing settings loaded — only missing items ({missing}) need to be filled.",
                        tone="warning",
                    )

        elif kind == "cf_prereq_ok":
            self.is_busy = False
            self.cf_prereq_result = payload
            if step_key == "cloudflare":
                self._show_step(self.current_step_index)

        elif kind == "connect_err":
            self.is_busy = False
            self.active_task_kind = None
            self._pending_repair_after_connect = False
            self._preserve_edits_on_repair_connect = False
            if getattr(self, "_cf_connect_cancelled", False):
                self._cf_connect_cancelled = False
                return
            self.cf_status_var.set("Connection failed")
            if hasattr(self, "cf_connect_btn") and self.cf_connect_btn.winfo_exists():
                self.cf_connect_btn.configure(state="normal", text="Retry Sign in with Cloudflare")
            if hasattr(self, "cf_cancel_btn") and self.cf_cancel_btn.winfo_exists():
                self.cf_cancel_btn.pack_forget()
            self._show_validation(f"Cloudflare sign-in failed: {payload}")
            self._update_nav_buttons(step_key)

        elif kind == "detect_ok":
            self.is_busy = False
            self.detected_targets = payload
            if step_key == "player_detect" and isinstance(payload, dict) and payload.get("clients"):
                self.folder_var.set(payload["clients"][0]["path"])
            elif step_key in ("folder", "manage") and isinstance(payload, dict) and payload.get("servers"):
                first_srv = str(payload["servers"][0]["path"])
                self.detected_choice_var.set(first_srv)
                cur_dir = self.folder_var.get().strip()
                if not cur_dir or not validate_server_folder_live(cur_dir, self.mode_var.get())["valid"]:
                    self.folder_var.set(first_srv)
            if step_key in ("folder", "player_detect", "manage"):
                self._show_step(self.current_step_index)

        elif kind == "detect_err":
            self.is_busy = False
            self._show_validation(f"Auto-detect failed: {payload}")
            self._update_nav_buttons(step_key)

        elif kind == "discord_ok":
            self.is_busy = False
            self.discord_inspect_result = payload
            if isinstance(payload, dict):
                sug_gid = str(payload.get("suggested_guild_id") or "").strip()
                sug_cid = str(payload.get("suggested_channel_id") or "").strip()
                sug_oid = str(payload.get("suggested_owner_id") or "").strip()
                if sug_gid and not self.guild_var.get().strip():
                    self.guild_var.set(sug_gid)
                    for g in payload.get("shared_guilds", []):
                        if str(g.get("id")) == sug_gid:
                            self.guild_choice_var.set(f"{g.get('name', sug_gid)} ({sug_gid})")
                            break
                if sug_cid and not self.channel_var.get().strip():
                    self.channel_var.set(sug_cid)
                    for c in payload.get("channels", []):
                        if str(c.get("id")) == sug_cid:
                            self.channel_choice_var.set(f"#{c.get('name', sug_cid)} ({sug_cid})")
                            break
                if sug_oid and not self.owner_var.get().strip():
                    self.owner_var.set(sug_oid)
            intent_issues = self._discord_intent_issues()
            if self._advance_discord_after_inspect and self.discord_substep == 0 and not intent_issues:
                self.discord_substep = 1
            self._advance_discord_after_inspect = False
            if step_key == "discord":
                self._show_step(self.current_step_index)
                if intent_issues:
                    names = " & ".join(lbl for lbl, _u in intent_issues)
                    self.validation_banner_var.set(
                        f"{names}: 'Message Content Intent' is OFF! Open Bot → Privileged Gateway Intents → "
                        "turn ON 'Message Content Intent' → click Save Changes, then re-test."
                    )

        elif kind == "discord_err":
            self.is_busy = False
            self._advance_discord_after_inspect = False
            if hasattr(self, "discord_inspect_btn") and self.discord_inspect_btn.winfo_exists():
                self.discord_inspect_btn.configure(state="normal", text="Test Connection")
            self._show_validation(f"Discord test failed: {payload}")
            self._update_nav_buttons(step_key)

        elif kind == "probe_ok":
            self.is_busy = False
            self.provider_probe_result = payload
            if step_key in ("ai_plan", "edit_settings"):
                self._show_step(self.current_step_index)

        elif kind == "probe_err":
            self.is_busy = False
            if hasattr(self, "probe_btn") and self.probe_btn.winfo_exists():
                self.probe_btn.configure(state="normal", text="Test API Connection")
            self._show_validation(f"API test failed: {payload}")
            self._update_nav_buttons(step_key)

        elif kind == "diagnose_ok":
            self.is_busy = False
            if isinstance(payload, dict) and "diagnose" in payload and "existing" in payload:
                self.last_diagnose_result = payload["diagnose"]
                if isinstance(payload["existing"], dict):
                    self._apply_existing_install_info(payload["existing"])
            else:
                self.last_diagnose_result = payload
            if step_key == "manage":
                self._show_step(self.current_step_index)

        elif kind == "diagnose_err":
            self.is_busy = False
            if hasattr(self, "diag_btn") and self.diag_btn.winfo_exists():
                self.diag_btn.configure(state="normal", text="Inspect Folder")
            self._show_validation(str(payload))
            self._update_nav_buttons(step_key)

        elif kind == "player_fix_ok":
            self.is_busy = False
            if step_key == "player_compat":
                self._show_step(self.current_step_index)

        elif kind == "player_fix_err":
            self.is_busy = False
            if hasattr(self, "player_autofix_btn") and self.player_autofix_btn.winfo_exists():
                self.player_autofix_btn.configure(state="normal", text="Auto-Install Missing Requirements")
            self._show_validation(f"Auto-install failed: {payload}")
            self._update_nav_buttons(step_key)

        elif kind == "paper_setup_ok":
            self.is_busy = False
            if step_key == "folder":
                self._refresh_folder_validation_ui()
                self._update_nav_buttons("folder")

        elif kind == "paper_setup_err":
            self.is_busy = False
            if hasattr(self, "paper_setup_btn") and self.paper_setup_btn.winfo_exists():
                self.paper_setup_btn.configure(state="normal", text="Download & Setup Paper 26.3")
            self._show_validation(f"Paper setup failed: {payload}")
            self._update_nav_buttons(step_key)

        elif kind == "progress":
            msg = str(payload)
            prev = self.progress_stage_var.get()
            if prev and prev not in ("Starting...", msg) and prev not in self.completed_ops:
                self.completed_ops.append(prev)
            self.progress_stage_var.set(msg[:88] if msg else "Working...")
            pct = min(96, 12 + len(self.completed_ops) * 14)
            self.progress_pct_var.set(f"{pct}%")
            if hasattr(self, "progress_bar") and self.progress_bar.winfo_exists():
                self.progress_bar.configure(value=pct)
            _refresh_progress_checklist(self)
            self._append_log(msg)

        elif kind == "client_ok":
            self.is_busy = False
            self.active_task_kind = None
            self.last_client_result = payload
            self.progress_pct_var.set("100%")
            self._append_log("XyranSharing.jar installed cleanly.")
            self._show_step(len(self.steps) - 1)  # complete screen

        elif kind == "exec_ok":
            self.is_busy = False
            self.active_task_kind = None
            self.last_install_result = payload
            self.progress_pct_var.set("100%")
            if payload:
                self._append_log("\n".join(f"{k}: {v}" for k, v in payload.items()))
            self._show_step(len(self.steps) - 1)  # complete screen

        elif kind == "exec_cancelled":
            self._append_log(str(payload))
            self._finish_execution_error(str(payload), headline="Cancelled cleanly")

        elif kind == "exec_err":
            err, tb = payload
            self._append_log(f"ERROR: {err}")
            if tb:
                self._append_log(tb)
            self._finish_execution_error(err, headline="Could not complete installation")

    def _on_close(self) -> None:
        if self.is_busy:
            msg = (
                "Cloudflare sign-in is waiting for browser confirmation. Cancel and close?"
                if self.active_task_kind == "connect"
                else "Setup is currently running. Cancel and close?"
            )
            if not messagebox.askyesno("Confirm Exit", msg, parent=self.root):
                return
            self.cancel_event.set()
            if controller is not None and hasattr(controller, "cancel_active_cli"):
                controller.cancel_active_cli()
            # Close immediately if we're not mid-write of installation files
            if self.active_task_kind not in ("server", "export", "repair", "update", "uninstall"):
                self.is_busy = False
                self.active_task_kind = None
                self.root.destroy()
                return
            return
        self.root.destroy()


def main() -> None:
    """Launch the Xyran AI — Minecraft Community Edition setup wizard."""
    root = tk.Tk()
    SetupWizardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
