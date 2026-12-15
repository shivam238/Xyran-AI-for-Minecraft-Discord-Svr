"""Progress, Completion, Player Vision Mod, and Manage Installation screens for Xyran AI."""
from __future__ import annotations

import json
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Any, List, Tuple

from installer.components import (
    CollapsibleSection,
    InfoBanner,
    RadioOptionCard,
    RoundedButton,
    RoundedCard,
    RoundedTextField,
    SummaryRowCard,
)
from installer.icons import HeaderIconBadge, VectorIcon
from installer.screens_server import (
    _populate_advanced_ai_controls,
    _short_path,
    render_custom_provider_controls,
    render_step_header,
)
from installer.theme import COLORS


def render_progress_screen(app: Any, parent: tk.Frame) -> None:
    """Dedicated minimalist progress screen reflecting live backend operations."""
    render_step_header(
        parent,
        icon_name="download" if app.mode_var.get() != "client" else "gamepad",
        title="Installing Xyran AI" if app.mode_var.get() != "client" else "Installing Vision Mod",
        subtitle="Please keep this window open while Xyran AI completes setup.",
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    card = RoundedCard(body, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=18, pady=14)
    card.pack(fill="x", pady=(0, 12))
    ci = card.inner

    stage_row = tk.Frame(ci, bg=COLORS["bg"])
    stage_row.pack(fill="x", pady=(0, 8))
    app.progress_stage_lbl = tk.Label(
        stage_row,
        textvariable=app.progress_stage_var,
        bg=COLORS["bg"],
        fg=COLORS["text"],
        font=("DejaVu Sans", 10, "bold"),
        anchor="w",
    )
    app.progress_stage_lbl.pack(side="left", fill="x", expand=True)
    app.progress_pct_lbl = tk.Label(
        stage_row,
        textvariable=app.progress_pct_var,
        bg=COLORS["bg"],
        fg=COLORS["accent"],
        font=("DejaVu Sans", 9, "bold"),
    )
    app.progress_pct_lbl.pack(side="right")

    app.progress_bar = ttk.Progressbar(
        ci,
        style="Xyran.Horizontal.TProgressbar",
        orient="horizontal",
        mode="determinate",
        maximum=100,
    )
    app.progress_bar.pack(fill="x", pady=(0, 10))

    # Completed operations checklist frame
    app.progress_steps_frame = tk.Frame(ci, bg=COLORS["bg"])
    app.progress_steps_frame.pack(fill="x")
    _refresh_progress_checklist(app)

    # Error/cancel banner container (hidden until error or cancel)
    app.progress_error_slot = tk.Frame(body, bg=COLORS["bg"])
    app.progress_error_slot.pack(fill="x", pady=(0, 8))

    app.action_after_frame = tk.Frame(body, bg=COLORS["bg"])
    app.action_after_frame.pack(fill="x", pady=(0, 8))

    logs_sec = CollapsibleSection(body, "Technical logs (secrets automatically redacted)", initially_open=False)
    logs_sec.pack(fill="x")

    log_wrap = tk.Frame(logs_sec.body, bg=COLORS["bg_secondary"])
    log_wrap.pack(fill="x")
    app.log_text = tk.Text(
        log_wrap,
        height=7,
        bg=COLORS["bg"],
        fg=COLORS["text"],
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=COLORS["border"],
        font=("DejaVu Sans Mono", 8),
        wrap="word",
        state="disabled",
    )
    scroll = ttk.Scrollbar(log_wrap, orient="vertical", command=app.log_text.yview)
    app.log_text.configure(yscrollcommand=scroll.set)
    app.log_text.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")


def _refresh_progress_checklist(app: Any) -> None:
    if not hasattr(app, "progress_steps_frame") or not app.progress_steps_frame.winfo_exists():
        return
    for ch in app.progress_steps_frame.winfo_children():
        ch.destroy()
    for step_label in app.completed_ops[-5:]:
        row = tk.Frame(app.progress_steps_frame, bg=COLORS["bg"], pady=2)
        row.pack(fill="x")
        VectorIcon(row, "check_circle", size=14, color=COLORS["success"], bg=COLORS["bg"]).pack(side="left", padx=(0, 8))
        tk.Label(
            row, text=step_label, bg=COLORS["bg"], fg=COLORS["text_secondary"],
            font=("DejaVu Sans", 9), anchor="w",
        ).pack(side="left", fill="x")


def render_complete_screen(app: Any, parent: tk.Frame) -> None:
    """Clean 'You're all set!' completion screen with verified status and real instructions."""
    mode = app.mode_var.get()
    is_client = mode == "client"
    is_export = mode == "export"
    is_uninstall = mode == "uninstall"

    wrap = tk.Frame(parent, bg=COLORS["bg"])
    wrap.pack(fill="x", pady=(0, 10))
    VectorIcon(wrap, "check_badge", size=46, color=COLORS["success"], bg=COLORS["bg"]).pack(pady=(0, 6))
    tk.Label(
        wrap,
        text="You're all set!",
        bg=COLORS["bg"],
        fg=COLORS["text"],
        font=("DejaVu Sans", 20, "bold"),
    ).pack()

    client_mc = (app.last_client_result or {}).get("Minecraft") or "Fabric"
    sub = {
        "client": f"Xyran AI Sharing mod was installed in your Fabric {client_mc} instance.",
        "export": "Your Cloudflare Worker is live and your upload-ready plugins/ bundle was exported.",
        "uninstall": "Xyran AI was safely removed while keeping your worlds, saves, and unrelated plugins intact.",
        "update": "Xyran AI has been verified and updated while preserving your settings and memory.",
    }.get(mode, "Xyran AI has been deployed and configured cleanly.")

    tk.Label(
        wrap, text=sub, bg=COLORS["bg"], fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 10), justify="center", wraplength=540,
    ).pack(pady=(4, 0))

    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    result = (app.last_client_result if is_client else app.last_install_result) or {}
    rows: List[Tuple[str, str, str, str]] = []
    for k, v in list(result.items())[:5]:
        v_str = str(v)
        st = "verified" if any(w in v_str.lower() for w in ("verified", "installed", "updated", "removed")) else "pending"
        icon = "cloud" if "worker" in k.lower() else ("discord" if "discord" in k.lower() else "server")
        rows.append((icon, k, v_str, st))
    if rows:
        SummaryRowCard(body, title="Verified Installation Status", rows=rows[:4]).pack(fill="x", pady=(0, 8))

    # Clear next-step instructions
    guide_card = RoundedCard(body, bg=COLORS["bg_secondary"], border=COLORS["border"], radius=10, padx=14, pady=10)
    guide_card.pack(fill="x", pady=(0, 10))
    gi = guide_card.inner
    tk.Label(gi, text="Next steps", bg=COLORS["bg_secondary"], fg=COLORS["text"], font=("DejaVu Sans", 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))

    if is_client:
        tips = (
            f"1. Restart Minecraft (Fabric {client_mc}) so XyranSharing.jar loads.\n"
            "2. Screen sharing is strictly consent-based: it only captures when you run /xyran vision in-game and confirm with !vision yes."
        )
    elif is_uninstall:
        tips = "Restart your Paper server so Bukkit unloads the removed plugin. Your world saves remain untouched."
    elif is_export:
        tips = (
            "1. Upload the exported plugins/ folder to your Paper server host via SFTP (keep keys private).\n"
            "2. Restart your server manually, then run /xyran in-game and talk in Discord or chat with 'xyran <question>'.\n"
            "3. Players wanting optional Vision screenshots can use 'Optional: Player Vision mod' on the Welcome screen."
        )
    else:
        tips = (
            "1. Restart your Paper server manually when ready (Xyran never restarts a running server automatically).\n"
            "2. In Minecraft: run /xyran to check link status, or type 'xyran hello' in chat.\n"
            "3. In Discord: send a message in your linked channel; players can install the optional Vision mod anytime if needed."
        )

    tk.Label(
        gi, text=tips, bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 9), justify="left", anchor="w", wraplength=550,
    ).pack(fill="x")

    btn_row = tk.Frame(body, bg=COLORS["bg"])
    btn_row.pack(pady=(2, 0))
    RoundedButton(
        btn_row,
        text="Finish",
        command=app._close_wizard,
        variant="primary",
        width=160,
        height=40,
        radius=9,
    ).pack(side="left", padx=(0, 8))
    RoundedButton(
        btn_row,
        text="Back to Welcome",
        command=app._finish_to_welcome,
        variant="secondary",
        width=160,
        height=40,
        radius=9,
    ).pack(side="left")


# ---------------------------------------------------------------------------
# Player Vision Mod Simplified Flow (6 steps)
# ---------------------------------------------------------------------------
def render_player_detect_step(app: Any, parent: tk.Frame) -> None:
    """Player Step 1 — Detect launchers and Minecraft installations."""
    render_step_header(
        parent,
        icon_name="gamepad",
        title="Find Minecraft Installations",
        subtitle="We'll scan PrismLauncher and the official Minecraft folder for Fabric instances.",
    )
    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    InfoBanner(
        body,
        "Screen sharing is 100% user-controlled. Nothing captures silently; Vision only shares a screenshot when you run /xyran vision and reply !vision yes.",
        tone="info",
    ).pack(fill="x", pady=(0, 12))

    card = RoundedCard(body, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=16, pady=14)
    card.pack(fill="x")
    ci = card.inner

    app.detect_btn = RoundedButton(
        ci,
        text="Scan Launchers Now",
        command=app._start_detect_targets,
        variant="primary",
        height=38,
        radius=9,
    )
    app.detect_btn.pack(anchor="w")

    if app.detected_targets:
        clients = app.detected_targets.get("clients", [])
        java_ver = app.detected_targets.get("java_version", "Unknown")
        vers = ", ".join(sorted({str(c.get("mc_version") or "?") for c in clients})) if clients else "none"
        summary = f"Found {len(clients)} Fabric instance(s) ({vers}). Java runtime: {java_ver}."
        tk.Label(
            ci, text=summary, bg=COLORS["bg"],
            fg=COLORS["success"] if clients else COLORS["text_secondary"],
            font=("DejaVu Sans", 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(10, 0))
    else:
        tk.Label(
            ci,
            text="Click Scan Launchers Now, or click Continue to pick your instance folder manually.",
            bg=COLORS["bg"], fg=COLORS["text_secondary"], font=("DejaVu Sans", 9), anchor="w",
        ).pack(fill="x", pady=(10, 0))


def render_player_select_step(app: Any, parent: tk.Frame) -> None:
    """Player Step 2 — Select a compatible Minecraft Fabric instance."""
    render_step_header(
        parent,
        icon_name="folder",
        title="Select Minecraft Instance",
        subtitle="Pick a detected Fabric instance or browse directly to your instance folder.",
    )
    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    clients = (app.detected_targets or {}).get("clients", [])
    current_path = app.folder_var.get().strip()
    if clients and not current_path:
        app.folder_var.set(clients[0]["path"])
        current_path = clients[0]["path"]

    for item in clients[:3]:
        p = item["path"]
        mc_lbl = item.get("mc_version") or "Fabric"
        title_txt = f"Minecraft {mc_lbl} Fabric ({item.get('launcher', 'Instance')})"
        RadioOptionCard(
            body,
            icon_name="gamepad",
            title=title_txt,
            subtitle=_short_path(p, 58),
            selected=(current_path == p),
            command=lambda path=p: app._pick_player_instance(path),
            width=590,
            height=64,
        ).pack(fill="x", pady=(0, 8))

    RoundedTextField(
        body,
        app.folder_var,
        left_icon="folder",
        right_button_text="Browse...",
        right_button_cmd=app._browse_folder,
    ).pack(fill="x", pady=(4, 8))

    ver_row = tk.Frame(body, bg=COLORS["bg"])
    ver_row.pack(fill="x", pady=(2, 8))
    tk.Label(
        ver_row,
        text="Version Selection:",
        bg=COLORS["bg"],
        fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 9),
    ).pack(side="left", padx=(0, 8))
    supported = app._supported_mc_versions() if hasattr(app, "_supported_mc_versions") else ["26.3"]
    ver_choices = ["Automatic (Recommended)", *supported]
    if app.client_version_var.get() not in ver_choices:
        app.client_version_var.set("Automatic (Recommended)")
    ttk.Combobox(
        ver_row,
        textvariable=app.client_version_var,
        values=ver_choices,
        state="readonly",
        width=26,
    ).pack(side="left")

    InfoBanner(
        body,
        "For PrismLauncher, choose the instance root (the folder containing mmc-pack.json). For the default launcher, choose .minecraft.",
        tone="info",
    ).pack(fill="x")


def render_player_compat_step(app: Any, parent: tk.Frame) -> None:
    """Player Step 3 — Verify Minecraft, Fabric Loader, Fabric API, and Java compatibility."""
    checks = app._inspect_player_compat()
    mc_ver = checks.get("mc_version") or "Unknown"
    render_step_header(
        parent,
        icon_name="shield",
        title="Compatibility Check",
        subtitle=f"Verifying Minecraft {mc_ver}, Fabric Loader, Fabric API, and existing mods.",
    )
    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    rows: List[Tuple[str, str, str, str]] = [
        ("folder", "Instance Path", _short_path(app.folder_var.get()), "verified" if checks["dir_ok"] else "error"),
        ("gamepad", f"Minecraft {mc_ver}", checks["fabric_msg"], "verified" if checks["fabric_ok"] else "error"),
        ("chip", f"Fabric API ({mc_ver})", checks["fapi_msg"], "verified" if checks["fapi_ok"] else "error"),
        ("server", "XyranSharing & Mods", checks["conflict_msg"], "verified" if checks["conflict_ok"] else "warn"),
    ]
    SummaryRowCard(body, title="Compatibility Report", rows=rows).pack(fill="x", pady=(0, 12))

    if checks["all_ok"]:
        InfoBanner(body, "All compatibility checks passed. Click Continue to review permissions.", tone="success").pack(fill="x")
    else:
        InfoBanner(body, checks["fix_hint"], tone="warning").pack(fill="x", pady=(0, 10))
        if checks.get("is_paper_server"):
            RoundedButton(
                body,
                text="Switch to Server Setup",
                command=app._switch_to_server_with_folder,
                variant="primary",
                width=220,
                height=36,
                radius=9,
                right_arrow=True,
            ).pack(anchor="w")
        elif checks.get("shared_profiles"):
            btn_row = tk.Frame(body, bg=COLORS["bg"])
            btn_row.pack(anchor="w")
            RoundedButton(
                btn_row,
                text="Create Separate Profile Folder",
                command=lambda c=checks: app._create_isolated_player_profile(c),
                variant="secondary",
                width=245,
                height=36,
                radius=9,
                left_icon="folder",
            ).pack(side="left", padx=(0, 8))
            if checks.get("can_auto_install"):
                app.player_autofix_btn = RoundedButton(
                    btn_row,
                    text="Auto-Install Missing Requirements",
                    command=app._start_player_auto_fix,
                    variant="primary",
                    width=260,
                    height=36,
                    radius=9,
                    left_icon="download",
                )
                app.player_autofix_btn.pack(side="left")
        elif checks.get("can_auto_install"):
            app.player_autofix_btn = RoundedButton(
                body,
                text="Auto-Install Missing Requirements",
                command=app._start_player_auto_fix,
                variant="primary",
                width=270,
                height=38,
                radius=9,
                left_icon="download",
            )
            app.player_autofix_btn.pack(anchor="w")


def render_player_consent_step(app: Any, parent: tk.Frame) -> None:
    """Player Step 4 — Review installation & consent-based Vision permissions."""
    checks = app._inspect_player_compat()
    mc_ver = checks.get("mc_version") or "26.3"
    art_name = checks.get("artifact_filename") or "XyranSharing.jar"
    render_step_header(
        parent,
        icon_name="check_circle",
        title="Consent & Ready to Install",
        subtitle="XyranSharing.jar only sends your view when you ask and explicitly say yes.",
    )
    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    rows: List[Tuple[str, str, str, str]] = [
        ("gamepad", "Mod Artifact", f"{art_name} → mods/XyranSharing.jar (Fabric {mc_ver})", "verified"),
        ("folder", "Destination", _short_path(app.folder_var.get()), "verified"),
        ("shield", "Privacy Rule", "Captures only on /xyran vision + !vision yes", "verified"),
    ]
    SummaryRowCard(body, title="Player Vision Summary", rows=rows).pack(fill="x", pady=(0, 12))

    chk_card = RoundedCard(body, bg=COLORS["bg_secondary"], border=COLORS["border"], radius=10, padx=14, pady=10)
    chk_card.pack(fill="x", pady=(0, 14))
    ttk.Checkbutton(
        chk_card.inner,
        text="I understand screen sharing stays off unless I confirm /xyran vision in-game.",
        variable=app.player_consent_var,
        command=lambda: app._update_nav_buttons(),
    ).pack(anchor="w")

    cta = tk.Frame(body, bg=COLORS["bg"])
    cta.pack()
    app.player_install_btn = RoundedButton(
        cta,
        text="Install Vision Mod",
        command=app._go_next,
        variant="primary",
        width=240,
        height=42,
        radius=10,
        left_icon="download",
        right_arrow=True,
    )
    app.player_install_btn.pack()


# ---------------------------------------------------------------------------
# Manage Installation Hub (Repair, Update, Installation Info, Uninstall)
# ---------------------------------------------------------------------------
def render_manage_screen(app: Any, parent: tk.Frame) -> None:
    """Unified light-mode management view accessed via 'Manage installation'."""
    render_step_header(
        parent,
        icon_name="wrench",
        title="Manage Installation",
        subtitle="Repair, update, inspect installation info, or uninstall Xyran AI.",
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=610)
    body.pack()

    # Folder selector + Diagnose bar
    top_card = RoundedCard(body, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=14, pady=10)
    top_card.pack(fill="x", pady=(0, 10))
    ti = top_card.inner

    RoundedTextField(
        ti,
        app.folder_var,
        left_icon="folder",
        right_button_text="Browse...",
        right_button_cmd=app._browse_folder,
        height=40,
    ).pack(fill="x", pady=(0, 8))

    act_bar = tk.Frame(ti, bg=COLORS["bg"])
    act_bar.pack(fill="x")
    app.diag_btn = RoundedButton(
        act_bar, text="Inspect Folder", command=app._start_diagnose, variant="secondary", height=32, radius=8, font=("DejaVu Sans", 9, "bold")
    )
    app.diag_btn.pack(side="left", padx=(0, 8))
    app.detect_btn = RoundedButton(
        act_bar, text="Auto-Detect", command=app._start_detect_targets, variant="ghost", height=32, radius=8, font=("DejaVu Sans", 9)
    )
    app.detect_btn.pack(side="left")

    if app.detected_targets and app.detected_targets.get("servers"):
        first_srv = app.detected_targets["servers"][0]["path"]
        RoundedButton(
            act_bar,
            text="Fill Detected",
            command=lambda p=first_srv: app.folder_var.set(p),
            variant="ghost",
            height=30,
            radius=7,
            font=("DejaVu Sans", 8, "bold"),
        ).pack(side="right")

    # Section tabs inside Manage view
    tab = app.manage_tab_var.get()
    tabs_row = tk.Frame(body, bg=COLORS["bg"])
    tabs_row.pack(fill="x", pady=(0, 10))
    for t_key, t_label in (
        ("overview", "Overview & Repair"),
        ("update", "Update Xyran AI"),
        ("config", "Installation Info"),
        ("uninstall", "Uninstall"),
    ):
        sel = t_key == tab
        pill = tk.Label(
            tabs_row,
            text=t_label,
            bg=COLORS["bg_selected"] if sel else COLORS["bg_secondary"],
            fg=COLORS["accent"] if sel else COLORS["text_secondary"],
            font=("DejaVu Sans", 9, "bold"),
            padx=14,
            pady=6,
            cursor="hand2",
        )
        pill.pack(side="left", padx=(0, 8))
        pill.bind("<Button-1>", lambda _e, k=t_key: app._set_manage_tab(k))

    panel = RoundedCard(body, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=16, pady=12)
    panel.pack(fill="x")
    pi = panel.inner

    if tab == "overview":
        info = app.existing_install_info
        diag = app.last_diagnose_result
        if info and info.get("has_receipt"):
            cf_ok = bool(app.accounts and app._selected_account_id())
            gw_ok = info.get("discord_live")
            gw_fatal = info.get("discord_fatal")
            if gw_ok:
                gw_txt, gw_col = "Connected", COLORS["success"]
            elif gw_fatal == 4014:
                gw_txt, gw_col = "Enable Message Content Intent in Discord Portal, then Repair", COLORS["danger"]
            elif info.get("worker_live") is False:
                gw_txt, gw_col = "Worker unreachable — will re-deploy on repair", COLORS["warning"]
            else:
                gw_txt, gw_col = "Verified on repair", COLORS["text_secondary"]

            rows = [
                ("Server & Keys", "Already configured (skipped)" if (info.get("paper_ok") and info.get("keys_ok")) else "Will restore local files", COLORS["success"] if (info.get("paper_ok") and info.get("keys_ok")) else COLORS["warning"]),
                ("DiscordSRV & Bot 2", "Already configured (skipped)" if info.get("has_relay_config") else "Missing — edit settings", COLORS["success"] if info.get("has_relay_config") else COLORS["danger"]),
                ("Bot 1 & AI Keys", "Saved on Cloudflare (kept intact — skipped)" if info.get("has_discord_secret") else "Required in settings", COLORS["success"] if info.get("has_discord_secret") else COLORS["warning"]),
                ("Cloudflare Session", f"Connected ({app.accounts[0][1]})" if cf_ok else "Sign in once when you click Repair Now", COLORS["success"] if cf_ok else COLORS["text_secondary"]),
                ("Discord Gateway", gw_txt, gw_col),
            ]
            for label, val, color in rows:
                r = tk.Frame(pi, bg=COLORS["bg"], pady=2)
                r.pack(fill="x")
                tk.Label(r, text=f"{label}:", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 9, "bold"), width=18, anchor="w").pack(side="left")
                tk.Label(r, text=val, bg=COLORS["bg"], fg=color, font=("DejaVu Sans", 9), anchor="w").pack(side="left", fill="x", expand=True)
        elif diag:
            for k, v in diag.items():
                r = tk.Frame(pi, bg=COLORS["bg"], pady=2)
                r.pack(fill="x")
                tk.Label(r, text=f"{k}:", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 9, "bold"), width=20, anchor="w").pack(side="left")
                tk.Label(r, text=str(v), bg=COLORS["bg"], fg=COLORS["text_secondary"], font=("DejaVu Sans", 9), anchor="w").pack(side="left")
        else:
            tk.Label(
                pi,
                text="Select your existing Xyran server folder above. Settings, keys, and tokens already on disk or Cloudflare are reused automatically.",
                bg=COLORS["bg"], fg=COLORS["text_secondary"], font=("DejaVu Sans", 9), wraplength=560, justify="left",
            ).pack(anchor="w", pady=(0, 6))

        btn_row = tk.Frame(pi, bg=COLORS["bg"])
        btn_row.pack(fill="x", pady=(10, 0))
        RoundedButton(
            btn_row,
            text="Repair Now (Skip Setup)",
            command=app._start_quick_repair,
            variant="primary",
            height=34,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        ).pack(side="left", padx=(0, 8))
        RoundedButton(
            btn_row,
            text="Edit Settings...",
            command=app._launch_edit_settings,
            variant="secondary",
            height=34,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        ).pack(side="left", padx=(0, 8))
        RoundedButton(
            btn_row,
            text="Restore Backup",
            command=app._start_rollback,
            variant="ghost",
            height=34,
            radius=8,
            font=("DejaVu Sans", 9),
        ).pack(side="left")

    elif tab == "update":
        tk.Label(pi, text="Signed Release Folder or Feed URL", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold"), anchor="w").pack(fill="x")
        RoundedTextField(pi, app.update_release_dir_var, right_button_text="Browse...", right_button_cmd=app._browse_release_dir, height=38).pack(fill="x", pady=(2, 8))

        tk.Label(pi, text="Ed25519 Verification Public Key (.pem)", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold"), anchor="w").pack(fill="x")
        RoundedTextField(pi, app.update_pubkey_var, right_button_text="Browse...", right_button_cmd=app._browse_pubkey, height=38).pack(fill="x", pady=(2, 8))

        bottom = tk.Frame(pi, bg=COLORS["bg"])
        bottom.pack(fill="x", pady=(2, 4))
        tk.Label(bottom, text="Channel:", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 9)).pack(side="left")
        ttk.Combobox(bottom, textvariable=app.update_channel_var, values=["stable", "beta"], state="readonly", width=10).pack(side="left", padx=(6, 12))
        RoundedButton(
            bottom, text="Verify Signature & Apply Update", command=app._start_manage_update, variant="primary", height=34, radius=8, font=("DejaVu Sans", 9, "bold")
        ).pack(side="right")

        InfoBanner(pi, "Updates keep your keys, config, worlds, and AI memory intact and rollback automatically on error.", tone="info").pack(fill="x", pady=(8, 0))

    elif tab == "config":
        receipt_summary = "No .xyran/receipt.json loaded in selected folder."
        folder = app.folder_var.get().strip()
        if folder:
            rec_path = Path(folder) / ".xyran/receipt.json"
            if rec_path.is_file():
                try:
                    data = json.loads(rec_path.read_text(encoding="utf-8"))
                    receipt_summary = (
                        f"Install ID: {data.get('install_id', '?')}\n"
                        f"Version: {data.get('version', '?')}   |   Stage: {data.get('stage', '?')}\n"
                        f"Worker URL: {data.get('endpoint', 'Not deployed yet')}"
                    )
                except Exception:
                    receipt_summary = "Could not read .xyran/receipt.json."
        InfoBanner(pi, receipt_summary, tone="neutral").pack(fill="x", pady=(0, 6))
        InfoBanner(
            pi,
            "All bridge keys, Discord tokens, and AI keys are stored privately with owner-only permissions (0600).",
            tone="info",
        ).pack(fill="x")

    else:  # uninstall
        InfoBanner(
            pi,
            "Removes XyranBridge from your Paper folder cleanly. Your worlds, player saves, and non-Xyran plugins are never touched.",
            tone="warning",
        ).pack(fill="x", pady=(0, 10))
        ttk.Checkbutton(
            pi,
            text="Also delete the remote Cloudflare Worker & SQLite memory for this install",
            variable=app.uninstall_worker_var,
        ).pack(anchor="w", pady=(0, 12))
        RoundedButton(
            pi, text="Uninstall Xyran AI...", command=app._start_manage_uninstall, variant="danger", height=36, radius=9
        ).pack(anchor="w")


def render_edit_settings_screen(app: Any, parent: tk.Frame) -> None:
    """Direct single-page settings editor so users change only what they want without redoing the wizard."""
    folder_name = Path(app.folder_var.get().strip()).name or "Server"
    render_step_header(
        parent,
        icon_name="wrench",
        title="Edit Settings",
        subtitle=f"Only change what you want for '{folder_name}'. Everything else stays untouched.",
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=610)
    body.pack()

    etab = app.edit_tab_var.get()
    tabs_row = tk.Frame(body, bg=COLORS["bg"])
    tabs_row.pack(fill="x", pady=(0, 10))
    for k, label in (
        ("ai", "AI Plan & Keys"),
        ("behavior", "AI Behavior"),
        ("discord", "Discord"),
        ("cloudflare", "Cloudflare"),
    ):
        sel = k == etab
        pill = tk.Label(
            tabs_row,
            text=label,
            bg=COLORS["bg_selected"] if sel else COLORS["bg_secondary"],
            fg=COLORS["accent"] if sel else COLORS["text_secondary"],
            font=("DejaVu Sans", 9, "bold"),
            padx=14,
            pady=6,
            cursor="hand2",
        )
        pill.pack(side="left", padx=(0, 8))
        pill.bind("<Button-1>", lambda _e, t=k: app._set_edit_tab(t))

    card = RoundedCard(body, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=16, pady=12)
    card.pack(fill="x")
    ci = card.inner

    if etab == "ai":
        plan = app.ai_plan_var.get()
        toggle_row = tk.Frame(ci, bg=COLORS["bg"])
        toggle_row.pack(fill="x", pady=(0, 10))
        tk.Label(toggle_row, text="Plan:", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 9, "bold")).pack(side="left", padx=(0, 10))
        for p_key, p_lbl in (("free", "Free Plan (Workers AI)"), ("custom", "Custom API (Gemini / OpenAI / OpenRouter)")):
            sel_p = plan == p_key
            p_btn = tk.Label(
                toggle_row,
                text=p_lbl,
                bg=COLORS["bg_selected"] if sel_p else COLORS["bg_secondary"],
                fg=COLORS["accent"] if sel_p else COLORS["text_secondary"],
                font=("DejaVu Sans", 8, "bold"),
                padx=12,
                pady=5,
                cursor="hand2",
            )
            p_btn.pack(side="left", padx=(0, 8))
            p_btn.bind("<Button-1>", lambda _e, k=p_key: app._set_ai_plan(k))
        if plan == "custom":
            render_custom_provider_controls(app, ci)
        else:
            InfoBanner(
                ci,
                "Uses built-in Cloudflare Workers AI free tier. No external API keys required.",
                tone="info",
            ).pack(fill="x")

    elif etab == "behavior":
        top = tk.Frame(ci, bg=COLORS["bg"])
        top.pack(fill="x", pady=(0, 8))
        top.columnconfigure(0, weight=1)
        top.columnconfigure(1, weight=1)

        c1 = tk.Frame(top, bg=COLORS["bg"])
        c1.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        tk.Label(c1, text="AI Display Name", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(anchor="w", pady=(0, 2))
        RoundedTextField(c1, app.display_name_var, height=34).pack(fill="x")

        c2 = tk.Frame(top, bg=COLORS["bg"])
        c2.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        tk.Label(c2, text="Personality Note (optional)", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(anchor="w", pady=(0, 2))
        RoundedTextField(c2, app.personality_note_var, placeholder="e.g. Friendly survival helper", height=34).pack(fill="x")

        _populate_advanced_ai_controls(app, ci, bg=COLORS["bg"])

    elif etab == "discord":
        preserve_bot1 = bool(getattr(app, "_can_preserve_bot1_token", lambda: False)())
        tk.Label(
            ci,
            text="Bot 1 Token (Xyran AI — saved on Cloudflare, leave blank to keep)" if preserve_bot1 else "Bot 1 Token (Xyran AI)",
            bg=COLORS["bg"],
            fg=COLORS["success"] if preserve_bot1 else COLORS["text"],
            font=("DejaVu Sans", 8, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 2))
        RoundedTextField(
            ci,
            app.token_var,
            left_icon="key",
            placeholder="Leave blank to keep existing Bot 1 token..." if preserve_bot1 else "Paste Bot 1 token...",
            secret=True,
            height=33,
        ).pack(fill="x", pady=(0, 6))

        tk.Label(ci, text="Bot 2 Token (Minecraft Relay — pre-filled)", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold"), anchor="w").pack(fill="x", pady=(0, 2))
        RoundedTextField(ci, app.relay_token_var, left_icon="key", secret=True, height=33).pack(fill="x", pady=(0, 8))

        ids = tk.Frame(ci, bg=COLORS["bg"])
        ids.pack(fill="x")
        for idx, (lbl, var) in enumerate((
            ("Discord Server ID", app.guild_var),
            ("Chat Channel ID", app.channel_var),
            ("Owner User ID", app.owner_var),
        )):
            col = tk.Frame(ids, bg=COLORS["bg"])
            col.pack(side="left", fill="x", expand=True, padx=(0 if idx == 0 else 6, 6 if idx < 2 else 0))
            tk.Label(col, text=lbl, bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(anchor="w", pady=(0, 2))
            RoundedTextField(col, var, height=34).pack(fill="x")

    else:  # cloudflare
        cf_ok = bool(app.accounts and app._selected_account_id())
        saved_acct = ""
        if isinstance(app.existing_install_info, dict):
            saved_acct = str((app.existing_install_info.get("values") or {}).get("account") or "")
        msg = (
            f"Connected: {app.account_display_var.get()}"
            if cf_ok
            else f"Saved Cloudflare Account ID: {saved_acct or 'Unknown'} (will sign in once when you click Save & Apply)"
        )
        InfoBanner(ci, msg, tone="success" if cf_ok else "info").pack(fill="x", pady=(0, 10))
        app.cf_connect_btn = RoundedButton(
            ci,
            text="Switch Account / Re-Sign In" if cf_ok else "Sign in with Cloudflare Now",
            command=app._start_cloudflare_connect,
            variant="secondary" if cf_ok else "primary",
            left_icon="cloud",
            height=34,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        )
        app.cf_connect_btn.pack(anchor="w")
