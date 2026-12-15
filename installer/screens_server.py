"""Six-step minimalist light-mode server setup screens for Xyran AI — Minecraft Community Edition."""
from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Any, Dict, List, Tuple

from installer.components import (
    CloudflareAuthButton,
    CollapsibleSection,
    InfoBanner,
    RadioOptionCard,
    RoundedButton,
    RoundedCard,
    RoundedTextField,
    SummaryRowCard,
)
from installer.icons import HeaderIconBadge, VectorIcon
from installer.state import (
    CLOUDFLARE_PLANS_URL,
    DISCORD_DEV_MODE_URL,
    DISCORD_PORTAL_URL,
    GEMINI_PRICING_URL,
    OPENAI_PRICING_URL,
    OPENROUTER_PRICING_URL,
    controller,
)
from installer.theme import COLORS


def _short_path(raw: str, max_len: int = 44) -> str:
    txt = raw.strip()
    if not txt:
        return "Not selected"
    home = str(Path.home())
    if txt.startswith(home) and len(txt) > len(home):
        txt = "~" + txt[len(home):]
    if len(txt) <= max_len:
        return txt
    return "..." + txt[-(max_len - 3):]


def render_step_header(
    parent: tk.Widget,
    icon_name: str,
    title: str,
    subtitle: str,
    *,
    icon_color: str = COLORS["accent"],
    tile_bg: str = "#F5F8FF",
    tile_border: str = "#E6EDF8",
) -> None:
    """Render centered minimalist icon tile + heading + muted subtitle matching the 6 specs."""
    wrap = tk.Frame(parent, bg=COLORS["bg"])
    wrap.pack(fill="x", pady=(2, 14))
    HeaderIconBadge(
        wrap,
        icon_name=icon_name,
        icon_color=icon_color,
        tile_bg=tile_bg,
        tile_border=tile_border,
        size=48,
        icon_size=24,
    ).pack(pady=(0, 10))
    tk.Label(
        wrap,
        text=title,
        bg=COLORS["bg"],
        fg=COLORS["text"],
        font=("DejaVu Sans", 21, "bold"),
        justify="center",
    ).pack()
    tk.Label(
        wrap,
        text=subtitle,
        bg=COLORS["bg"],
        fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 10),
        justify="center",
        wraplength=560,
    ).pack(pady=(6, 0))


def render_welcome_step(app: Any, parent: tk.Frame) -> None:
    """Step 1 — Minimal centered Welcome screen matching the reference specification."""
    wrap = tk.Frame(parent, bg=COLORS["bg"])
    wrap.pack(pady=(24, 24))

    HeaderIconBadge(
        wrap,
        icon_name="logo_x",
        icon_color=COLORS["white"],
        tile_bg=COLORS["accent"],
        tile_border=COLORS["accent"],
        size=66,
        icon_size=34,
        radius=15.0,
    ).pack(pady=(0, 20))

    tk.Label(
        wrap,
        text="Welcome to Xyran AI",
        bg=COLORS["bg"],
        fg=COLORS["text"],
        font=("DejaVu Sans", 26, "bold"),
        justify="center",
    ).pack(pady=(0, 6))

    tk.Label(
        wrap,
        text="Minecraft Community Edition",
        bg=COLORS["bg"],
        fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 11),
        justify="center",
    ).pack(pady=(0, 22))

    app.welcome_continue_btn = RoundedButton(
        wrap,
        text="Continue",
        right_arrow=True,
        command=app._go_next,
        variant="primary",
        width=204,
        height=44,
        radius=10,
        font=("DejaVu Sans", 10, "bold"),
    )
    app.welcome_continue_btn.pack()


def render_folder_step(app: Any, parent: tk.Frame) -> None:
    """Step 2 — Select your Minecraft server folder (with auto-detect & version selection)."""
    is_export = app.remote_export_var.get()
    subtitle = (
        "Choose an empty folder on your computer to build a plugins bundle for your hosted server."
        if is_export
        else "Choose the folder where your Paper server is installed, or pick an empty folder to set up Paper."
    )
    render_step_header(
        parent,
        icon_name="server",
        title="Select your Minecraft server folder",
        subtitle=subtitle,
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()
    body.pack_propagate(False) if False else None

    field_wrap = tk.Frame(body, bg=COLORS["bg"], width=590)
    field_wrap.pack(fill="x")

    import os
    if is_export:
        example_ph = r"e.g. C:\Xyran\export-bundle" if os.name == "nt" else "e.g. ~/Desktop/xyran-export"
    else:
        example_ph = r"e.g. C:\Minecraft\Paper-Server" if os.name == "nt" else "e.g. ~/Games/paper-server"

    RoundedTextField(
        field_wrap,
        app.folder_var,
        left_icon="folder",
        placeholder=example_ph,
        right_button_text="Browse...",
        right_button_cmd=app._browse_folder,
    ).pack(fill="x")

    ver_row = tk.Frame(body, bg=COLORS["bg"])
    ver_row.pack(fill="x", pady=(8, 2))
    ver_lbl = "Target Paper version:" if is_export else "Version selection:"
    tk.Label(
        ver_row,
        text=ver_lbl,
        bg=COLORS["bg"],
        fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 9),
    ).pack(side="left", padx=(0, 8))
    supported = app._supported_mc_versions() if hasattr(app, "_supported_mc_versions") else ["26.3"]
    ver_choices = list(supported) if is_export else ["Automatic (Recommended)", *supported]
    if is_export and app.server_version_var.get() not in ver_choices:
        app.server_version_var.set(ver_choices[0])
    elif not is_export and app.server_version_var.get() not in ver_choices:
        app.server_version_var.set("Automatic (Recommended)")
    ver_combo = ttk.Combobox(
        ver_row,
        textvariable=app.server_version_var,
        values=ver_choices,
        state="readonly",
        width=26,
    )
    ver_combo.pack(side="left")

    banner_wrap = tk.Frame(body, bg=COLORS["bg"], width=590)
    banner_wrap.pack(fill="x", pady=(10, 8))
    if is_export:
        InfoBanner(
            banner_wrap,
            "Your Worker deploys normally and writes a private",
            tone="info",
            code_pill="plugins/",
            after_pill="bundle to upload via SFTP.",
        ).pack(fill="x")
    else:
        InfoBanner(
            banner_wrap,
            "This should be the main folder that contains the",
            tone="info",
            code_pill="plugins",
            after_pill="folder.",
        ).pack(fill="x")

    # Live validation feedback slot (updated dynamically on folder_var trace)
    app.folder_status_slot = tk.Frame(body, bg=COLORS["bg"])
    app.folder_status_slot.pack(fill="x", pady=(4, 10))
    app._refresh_folder_validation_ui()

    # Quiet progressive tools row: Auto-detect + Remote server switch
    tools_row = tk.Frame(body, bg=COLORS["bg"])
    tools_row.pack(fill="x", pady=(4, 4))

    if not is_export:
        app.detect_btn = RoundedButton(
            tools_row,
            text="Auto-detect server",
            command=app._start_detect_targets,
            variant="secondary",
            height=32,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        )
        app.detect_btn.pack(side="left")

    ttk.Checkbutton(
        tools_row,
        text="My server is hosted remotely (export bundle)",
        variable=app.remote_export_var,
        command=app._on_remote_toggle,
    ).pack(side="right")

    if not is_export and app.detected_targets:
        servers = app.detected_targets.get("servers", [])
        if servers:
            pick_row = tk.Frame(body, bg=COLORS["bg"])
            pick_row.pack(fill="x", pady=(8, 0))
            tk.Label(
                pick_row,
                text="Detected servers:",
                bg=COLORS["bg"],
                fg=COLORS["text_secondary"],
                font=("DejaVu Sans", 9),
            ).pack(side="left", padx=(0, 8))
            choices = [s["path"] for s in servers]
            if app.detected_choice_var.get() not in choices:
                app.detected_choice_var.set(choices[0])
            combo = ttk.Combobox(
                pick_row,
                textvariable=app.detected_choice_var,
                values=choices,
                state="readonly",
                width=42,
            )
            combo.pack(side="left", fill="x", expand=True)
            combo.bind("<<ComboboxSelected>>", lambda _e: app._apply_detected_choice())
            RoundedButton(
                pick_row,
                text="Use",
                command=app._apply_detected_choice,
                variant="secondary",
                width=64,
                height=30,
                radius=7,
                font=("DejaVu Sans", 9, "bold"),
            ).pack(side="left", padx=(8, 0))
        elif app.detected_targets.get("checked_empty"):
            tk.Label(
                body,
                text="No local Paper server was found automatically — click Browse... above.",
                bg=COLORS["bg"],
                fg=COLORS["text_secondary"],
                font=("DejaVu Sans", 9),
                anchor="w",
            ).pack(fill="x", pady=(6, 0))

    manage_row = tk.Frame(body, bg=COLORS["bg"])
    manage_row.pack(fill="x", pady=(14, 0))
    manage_lbl = tk.Label(
        manage_row,
        text="Already installed Xyran? Manage, Repair, Update, or Uninstall →",
        bg=COLORS["bg"],
        fg=COLORS["accent"],
        font=("DejaVu Sans", 9, "bold"),
        cursor="hand2",
        anchor="w",
    )
    manage_lbl.pack(side="left")
    manage_lbl.bind("<Button-1>", lambda _e: app._open_manage_mode())


def render_cloudflare_step(app: Any, parent: tk.Frame) -> None:
    """Step 3 — Clean centered Connect Cloudflare screen matching the reference specification."""
    render_step_header(
        parent,
        icon_name="cloud",
        title="Connect Cloudflare",
        subtitle="Connect your Cloudflare account to host Xyran in the cloud.",
        tile_bg="#F2F6FD",
        tile_border="#E3ECFA",
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=510)
    body.pack(pady=(2, 8))

    if app.is_busy and app.active_task_kind == "connect":
        btn_text = "Verifying connection..." if "Verifying" in app.cf_status_var.get() else "Waiting for authentication..."
        btn_state = "disabled"
    elif app.accounts:
        btn_text = "Switch Cloudflare account"
        btn_state = "normal"
    elif "failed" in app.cf_status_var.get().lower() or "no eligible" in app.cf_status_var.get().lower():
        btn_text = "Retry Sign in with Cloudflare"
        btn_state = "normal"
    else:
        btn_text = "Sign in with Cloudflare"
        btn_state = "normal"

    app.cf_connect_btn = CloudflareAuthButton(
        body,
        text=btn_text,
        command=app._start_cloudflare_connect,
        width=368,
        height=48,
        radius=10,
    )
    app.cf_connect_btn.configure(state=btn_state)
    app.cf_connect_btn.pack(pady=(6, 10))

    # Small connection status row directly below the button
    status_row = tk.Frame(body, bg=COLORS["bg"])
    status_row.pack(pady=(0, 14))

    if app.accounts and not (app.is_busy and app.active_task_kind == "connect"):
        VectorIcon(status_row, "check_circle", size=16, color=COLORS["success"], bg=COLORS["bg"]).pack(side="left", padx=(0, 6))
        acct_values = [f"{name} ({aid})" for aid, name in app.accounts]
        if not app.account_display_var.get() or app.account_display_var.get() not in acct_values:
            first_id, first_name = app.accounts[0]
            app.account_display_var.set(f"{first_name} ({first_id})")
        if len(app.accounts) == 1:
            acct_name = app.accounts[0][1]
            tk.Label(
                status_row,
                text=f"Connected: {acct_name}",
                bg=COLORS["bg"],
                fg=COLORS["success"],
                font=("DejaVu Sans", 9, "bold"),
            ).pack(side="left")
        else:
            tk.Label(
                status_row,
                text="Connected:",
                bg=COLORS["bg"],
                fg=COLORS["success"],
                font=("DejaVu Sans", 9, "bold"),
            ).pack(side="left", padx=(0, 8))
            combo = ttk.Combobox(
                status_row,
                textvariable=app.account_display_var,
                values=acct_values,
                state="readonly",
                width=28,
            )
            combo.pack(side="left")
            combo.bind("<<ComboboxSelected>>", lambda _e: app._on_account_selected())
    else:
        status_lower = app.cf_status_var.get().lower()
        is_failed = "failed" in status_lower or "no eligible" in status_lower
        status_fg = COLORS["danger"] if is_failed else COLORS["text_secondary"]
        tk.Label(
            status_row,
            textvariable=app.cf_status_var,
            bg=COLORS["bg"],
            fg=status_fg,
            font=("DejaVu Sans", 9),
        ).pack(side="left")
        app.cf_cancel_btn = RoundedButton(
            status_row,
            text="Cancel",
            command=app._cancel_cloudflare_connect,
            variant="ghost",
            width=64,
            height=24,
            radius=6,
            font=("DejaVu Sans", 8, "bold"),
        )
        if app.is_busy and app.active_task_kind == "connect":
            app.cf_cancel_btn.pack(side="left", padx=(10, 0))

    InfoBanner(
        body,
        "Cloudflare hosts your Xyran Worker & SQLite memory under Cloudflare's Free Plan (with 100k requests per day).",
        tone="info",
    ).pack(fill="x", pady=(0, 8))

    adv = CollapsibleSection(body, "Free-tier limits & advanced options", initially_open=False)
    adv.pack(fill="x")
    notes = controller.FREE_TIER_NOTES if controller else "Cloudflare Free Plan limits apply."
    tk.Label(
        adv.body,
        text=notes,
        bg=COLORS["bg_secondary"],
        fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 8),
        justify="left",
        wraplength=470,
    ).pack(anchor="w", pady=(0, 6))
    RoundedButton(
        adv.body,
        text="Cloudflare Plans ↗",
        command=lambda: app._open_url(CLOUDFLARE_PLANS_URL),
        variant="ghost",
        height=26,
        radius=6,
        font=("DejaVu Sans", 8, "bold"),
        bg_parent=COLORS["bg_secondary"],
    ).pack(anchor="w")


def render_discord_step(app: Any, parent: tk.Frame) -> None:
    """Step 4 — Connect Discord with sequential sub-step disclosure & live connection test."""
    render_step_header(
        parent,
        icon_name="discord",
        title="Connect Discord",
        subtitle="Link your Discord server to chat with Xyran from both Minecraft and Discord.",
        icon_color=COLORS["discord"],
        tile_bg=COLORS["discord_bg"],
        tile_border="#E0E3FC",
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    # Contextual sequential configuration card (1. Bots -> 2. Server & Channel -> 3. Your ID)
    sub = app.discord_substep
    card = RoundedCard(body, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=18, pady=12)
    card.pack(fill="x", pady=(0, 0))
    ci = card.inner

    # Sequential sub-step indicator bar (always visible so tabs stay consistent across steps 1–3)
    nav_pills = tk.Frame(ci, bg=COLORS["bg"])
    nav_pills.pack(fill="x", pady=(0, 9))
    sub_labels = ((0, "1. Bot Tokens"), (1, "2. Server & Channel"), (2, "3. Owner ID"))
    for idx, text in sub_labels:
        active = idx == sub
        pill = tk.Label(
            nav_pills,
            text=text,
            bg=COLORS["bg_selected"] if active else COLORS["bg_secondary"],
            fg=COLORS["accent"] if active else COLORS["text_secondary"],
            font=("DejaVu Sans", 8, "bold"),
            padx=10,
            pady=4,
            cursor="hand2",
        )
        pill.pack(side="left", padx=(0, 6))
        pill.bind("<Button-1>", lambda _e, i=idx: app._set_discord_substep(i))

    if sub == 0:
        bots = (
            ("Bot 1 — Xyran AI", "Main AI bot (Worker gateway)"),
            ("Bot 2 — Minecraft Relay", "Relay bot (DiscordSRV integration)"),
        )
        for idx, (bot_title, bot_desc) in enumerate(bots):
            row = tk.Frame(ci, bg=COLORS["bg"])
            row.pack(fill="x", pady=(0 if idx == 0 else 3, 3 if idx == 0 else 0))
            HeaderIconBadge(
                row,
                icon_name="bot",
                icon_color=COLORS["discord"],
                tile_bg=COLORS["discord_bg"],
                tile_border="#E0E3FC",
                size=32,
                icon_size=16,
                radius=8.0,
            ).pack(side="left")
            meta = tk.Frame(row, bg=COLORS["bg"])
            meta.pack(side="left", fill="x", expand=True, padx=(10, 10))
            tk.Label(
                meta,
                text=bot_title,
                bg=COLORS["bg"],
                fg=COLORS["text"],
                font=("DejaVu Sans", 9, "bold"),
                anchor="w",
            ).pack(fill="x")
            tk.Label(
                meta,
                text=bot_desc,
                bg=COLORS["bg"],
                fg=COLORS["text_secondary"],
                font=("DejaVu Sans", 8),
                anchor="w",
            ).pack(fill="x")
            RoundedButton(
                row,
                text="Open Developer Portal",
                command=lambda: app._open_url(DISCORD_PORTAL_URL),
                variant="soft",
                left_icon="external",
                height=28,
                radius=7,
                font=("DejaVu Sans", 8, "bold"),
            ).pack(side="right")
            if idx == 0:
                tk.Frame(ci, bg="#EEF0F4", height=1).pack(fill="x")

        guide_txt = (
            "1. Click Open Developer Portal → New Application (top right) → name it 'Xyran AI'.\n"
            "2. Click Bot (left menu) → Reset Token → copy & paste into Bot 1 below.\n"
            "3. On Bot page, scroll down → turn ON 'Message Content Intent' → Save Changes.\n"
            "4. Repeat for a 2nd app ('Minecraft Relay') → paste in Bot 2 → Test Bots."
        )
        InfoBanner(ci, text=guide_txt, tone="warning").pack(fill="x", pady=(5, 4))

        intent_issues = getattr(app, "_discord_intent_issues", lambda: [])()
        if intent_issues:
            warn_box = tk.Frame(ci, bg="#FEF2F2", highlightbackground="#FECACA", highlightthickness=1, padx=8, pady=5)
            warn_box.pack(fill="x", pady=(0, 5))
            names = " & ".join(lbl.split(" (", 1)[0] for lbl, _u in intent_issues)
            tk.Label(
                warn_box,
                text=f"{names}: 'Message Content Intent' is OFF — turn ON + Save Changes!",
                bg="#FEF2F2",
                fg=COLORS["danger"],
                font=("DejaVu Sans", 8, "bold"),
                anchor="w",
            ).pack(side="left", fill="x", expand=True)
            for lbl, url in reversed(intent_issues):
                short = lbl.split(" (", 1)[0]
                RoundedButton(
                    warn_box,
                    text=f"Fix {short} ↗",
                    command=lambda u=url: app._open_url(u),
                    variant="danger",
                    height=24,
                    radius=6,
                    font=("DejaVu Sans", 8, "bold"),
                ).pack(side="right", padx=(4, 0))

        preserve_bot1 = bool(getattr(app, "_can_preserve_bot1_token", lambda: False)())
        bot1_title = (
            "Bot 1 Token (Xyran AI — saved on Cloudflare, leave blank to keep)"
            if preserve_bot1
            else "Bot 1 Token (Xyran AI)"
        )
        tk.Label(
            ci,
            text=bot1_title,
            bg=COLORS["bg"],
            fg=COLORS["success"] if preserve_bot1 else COLORS["text"],
            font=("DejaVu Sans", 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 2))
        RoundedTextField(
            ci,
            app.token_var,
            left_icon="key",
            placeholder="Leave blank to keep existing Bot 1 token..." if preserve_bot1 else "Paste Bot 1 token here...",
            secret=True,
            height=31,
        ).pack(fill="x", pady=(0, 4))

        tk.Label(
            ci,
            text="Bot 2 Token (Minecraft Relay)",
            bg=COLORS["bg"],
            fg=COLORS["text"],
            font=("DejaVu Sans", 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 2))
        RoundedTextField(
            ci,
            app.relay_token_var,
            left_icon="key",
            placeholder="Paste Bot 2 token here...",
            secret=True,
            height=31,
        ).pack(fill="x", pady=(0, 6))

        app.discord_inspect_btn = RoundedButton(
            ci,
            text="Test Bots & Auto-Setup",
            command=lambda: app._start_discord_inspect(advance_on_ok=True),
            variant="primary",
            left_icon="discord",
            width=550,
            height=34,
            radius=9,
            font=("DejaVu Sans", 10, "bold"),
        )
        app.discord_inspect_btn.pack(fill="x")

    elif sub == 1:
        guide2_open = not (app.guild_var.get().strip() and app.channel_var.get().strip())
        guide2 = CollapsibleSection(ci, "How to copy Server & Channel IDs", initially_open=guide2_open)
        guide2.pack(fill="x", pady=(0, 8))
        guide2_txt = (
            "1. Open Discord → Settings (gear icon, bottom-left) → Advanced → turn ON Developer Mode.\n"
            "2. Right-click your server icon → Copy Server ID; right-click your chat channel → Copy Channel ID."
        )
        tk.Label(
            guide2.body,
            text=guide2_txt,
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"],
            font=("DejaVu Sans", 8),
            justify="left",
            wraplength=540,
        ).pack(anchor="w")

        info = app.discord_inspect_result
        if info:
            ai_bot = info.get("ai_bot", {})
            rel_bot = info.get("relay_bot", {})
            guilds = info.get("shared_guilds", [])
            channels = info.get("channels", [])
            status_txt = f"Bots verified: @{ai_bot.get('username', 'AI')} & @{rel_bot.get('username', 'Relay')}"
            intent_issues = getattr(app, "_discord_intent_issues", lambda: [])()
            srv_issue = getattr(app, "_discord_server_issue", lambda: None)()
            tone = "success"
            if intent_issues:
                names = " & ".join(lbl for lbl, _u in intent_issues)
                status_txt = (
                    f"{names}: 'Message Content Intent' is OFF! Bot tab → Privileged Gateway Intents → "
                    "turn ON 'Message Content Intent' → Save Changes, then re-test."
                )
                tone = "danger"
            elif srv_issue:
                status_txt = srv_issue
                tone = "warning" if not guilds else "danger"
            elif info.get("suggested_channel_id") and info.get("suggested_guild_id"):
                status_txt += " — Server & channel auto-filled!"
            InfoBanner(ci, status_txt, tone=tone).pack(
                fill="x", pady=(0, 6)
            )
            if intent_issues:
                fix_row = tk.Frame(ci, bg=COLORS["bg"])
                fix_row.pack(fill="x", pady=(0, 6))
                for lbl, url in intent_issues:
                    RoundedButton(
                        fix_row,
                        text=f"Fix {lbl.split(' (', 1)[0]} Intent ↗",
                        command=lambda u=url: app._open_url(u),
                        variant="danger",
                        height=28,
                        radius=7,
                        font=("DejaVu Sans", 8, "bold"),
                    ).pack(side="left", padx=(0, 6))

            if not guilds:
                inv_row = tk.Frame(ci, bg=COLORS["bg"])
                inv_row.pack(fill="x", pady=(0, 8))
                tk.Label(
                    inv_row,
                    text="Invite both bots to your Discord server, then click Refresh:",
                    bg=COLORS["bg"], fg=COLORS["text_secondary"], font=("DejaVu Sans", 8),
                ).pack(side="left")
                if ai_bot.get("invite_url"):
                    RoundedButton(
                        inv_row, text="Invite AI Bot ↗", command=lambda u=ai_bot["invite_url"]: app._open_url(u),
                        variant="secondary", height=26, radius=6, font=("DejaVu Sans", 8, "bold"),
                    ).pack(side="right", padx=(6, 0))
                if rel_bot.get("invite_url"):
                    RoundedButton(
                        inv_row, text="Invite Relay Bot ↗", command=lambda u=rel_bot["invite_url"]: app._open_url(u),
                        variant="secondary", height=26, radius=6, font=("DejaVu Sans", 8, "bold"),
                    ).pack(side="right")
            else:
                pick_grid = tk.Frame(ci, bg=COLORS["bg"])
                pick_grid.pack(fill="x", pady=(0, 6))
                g_vals = [f"{g['name']} ({g['id']})" for g in guilds]
                g_combo = ttk.Combobox(pick_grid, textvariable=app.guild_choice_var, values=g_vals, state="readonly", width=26)
                g_combo.pack(side="left", fill="x", expand=True, padx=(0, 8))
                g_combo.bind("<<ComboboxSelected>>", lambda _e: app._on_guild_picked())

                c_vals = [f"#{c['name']} ({c['id']})" for c in channels]
                c_combo = ttk.Combobox(pick_grid, textvariable=app.channel_choice_var, values=c_vals, state="readonly", width=26)
                c_combo.pack(side="left", fill="x", expand=True)
                c_combo.bind("<<ComboboxSelected>>", lambda _e: app._on_channel_picked())

        ids_row = tk.Frame(ci, bg=COLORS["bg"])
        ids_row.pack(fill="x", pady=(2, 6))
        col1 = tk.Frame(ids_row, bg=COLORS["bg"])
        col1.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Label(col1, text="Discord Server (Guild) ID", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(anchor="w")
        RoundedTextField(col1, app.guild_var, height=36).pack(fill="x", pady=(2, 0))

        col2 = tk.Frame(ids_row, bg=COLORS["bg"])
        col2.pack(side="left", fill="x", expand=True, padx=(6, 0))
        tk.Label(col2, text="Minecraft Chat Channel ID", bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(anchor="w")
        RoundedTextField(col2, app.channel_var, height=36).pack(fill="x", pady=(2, 0))

        row_btns = tk.Frame(ci, bg=COLORS["bg"])
        row_btns.pack(fill="x", pady=(6, 0))
        app.discord_inspect_btn = RoundedButton(
            row_btns,
            text="Test Connection",
            command=lambda: app._start_discord_inspect(advance_on_ok=False),
            variant="secondary",
            height=32,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        )
        app.discord_inspect_btn.pack(side="left")
        RoundedButton(
            row_btns,
            text="Next: Owner ID →",
            command=lambda: app._set_discord_substep(2),
            variant="primary",
            height=32,
            radius=8,
            font=("DejaVu Sans", 9, "bold"),
        ).pack(side="right")

    else:
        guide3_open = not bool(app.owner_var.get().strip())
        guide3 = CollapsibleSection(ci, "How to copy your Discord User ID", initially_open=guide3_open)
        guide3.pack(fill="x", pady=(0, 8))
        guide3_txt = (
            "1. Open Discord → Settings (gear icon, bottom-left) → Advanced → turn ON Developer Mode.\n"
            "2. Click your profile picture (bottom-left) or right-click your name → Copy User ID, then paste below."
        )
        tk.Label(
            guide3.body,
            text=guide3_txt,
            bg=COLORS["bg_secondary"],
            fg=COLORS["text_secondary"],
            font=("DejaVu Sans", 8),
            justify="left",
            wraplength=540,
        ).pack(anchor="w")

        owner_hdr = tk.Frame(ci, bg=COLORS["bg"])
        owner_hdr.pack(fill="x", pady=(0, 4))
        tk.Label(
            owner_hdr,
            text="Your Discord User ID (Owner — admin controls)",
            bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 9, "bold"),
        ).pack(side="left")
        RoundedButton(
            owner_hdr,
            text="How to copy ID ↗",
            command=lambda: app._open_url(DISCORD_DEV_MODE_URL),
            variant="ghost",
            height=24,
            radius=6,
            font=("DejaVu Sans", 8, "bold"),
        ).pack(side="right")
        if app.discord_inspect_result and app.discord_inspect_result.get("suggested_owner_id"):
            RoundedButton(
                owner_hdr,
                text="Auto-Fill Server Owner",
                command=app._apply_suggested_owner,
                variant="secondary",
                height=24,
                radius=6,
                font=("DejaVu Sans", 8, "bold"),
            ).pack(side="right", padx=(0, 6))

        RoundedTextField(ci, app.owner_var, height=38).pack(fill="x", pady=(2, 6))

        sug_owner = (app.discord_inspect_result or {}).get("suggested_owner_id", "")
        if sug_owner and app.owner_var.get().strip() == sug_owner:
            InfoBanner(ci, "Server Owner ID auto-filled cleanly. Verify above and click Continue.", tone="success").pack(fill="x", pady=(2, 0))
        elif app.discord_inspect_result and app.discord_inspect_result.get("channel_verified"):
            InfoBanner(ci, "Discord connection tested and ready.", tone="success").pack(fill="x", pady=(2, 0))


def render_ai_plan_step(app: Any, parent: tk.Frame) -> None:
    """Step 5 — Choose your AI Plan (Free Cloudflare Workers AI vs Custom Gemini/OpenAI/OpenRouter)."""
    render_step_header(
        parent,
        icon_name="chip",
        title="Choose your AI Plan",
        subtitle="Pick how you want Xyran to run. You can change this later.",
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    plan = app.ai_plan_var.get()
    RadioOptionCard(
        body,
        icon_name="bolt",
        title="Use Free Plan (Recommended)",
        subtitle="Runs on Cloudflare Workers AI. Free-tier limits apply; good for most servers.",
        selected=(plan == "free"),
        command=lambda: app._set_ai_plan("free"),
        width=590,
        height=66,
    ).pack(fill="x", pady=(0, 8))

    RadioOptionCard(
        body,
        icon_name="sliders",
        title="Use Custom API (Advanced)",
        subtitle="Use your own Gemini, OpenAI, or OpenRouter key for more control.",
        selected=(plan == "custom"),
        command=lambda: app._set_ai_plan("custom"),
        width=590,
        height=66,
    ).pack(fill="x", pady=(0, 8))

    InfoBanner(
        body,
        "You can always start with the Free Plan and switch to a custom API later.",
        tone="info",
    ).pack(fill="x", pady=(0, 8))

    if plan == "custom":
        custom_card = RoundedCard(body, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=14, pady=10)
        custom_card.pack(fill="x", pady=(0, 6))
        render_custom_provider_controls(app, custom_card.inner)

    adv = CollapsibleSection(body, "Advanced AI fallback & chat behavior", initially_open=False)
    adv.pack(fill="x", pady=(0, 4))
    _populate_advanced_ai_controls(app, adv.body)


def render_custom_provider_controls(app: Any, ci: tk.Frame) -> None:
    """Shared custom API provider tabs, key/model fields, and connection probe."""
    tab_row = tk.Frame(ci, bg=COLORS["bg"])
    tab_row.pack(fill="x", pady=(0, 8))
    active_prov = app.active_provider_tab.get()
    prov_specs = (
        ("gemini", "Gemini", GEMINI_PRICING_URL),
        ("openai", "OpenAI", OPENAI_PRICING_URL),
        ("openrouter", "OpenRouter", OPENROUTER_PRICING_URL),
    )
    label_map = {k: l for k, l, _u in prov_specs}
    for pkey, plabel, _purl in prov_specs:
        is_sel = pkey == active_prov
        has_key = bool(getattr(app, f"{pkey}_var").get().strip()) or (
            app.mode_var.get() == "repair"
            and f"{pkey.upper()}_API_KEY" in getattr(app, "existing_secrets", set())
        )
        suffix = " ✓" if has_key else ""
        btn = tk.Label(
            tab_row,
            text=f"{plabel}{suffix}",
            bg=COLORS["bg_selected"] if is_sel else COLORS["bg_secondary"],
            fg=COLORS["accent"] if is_sel else COLORS["text_secondary"],
            font=("DejaVu Sans", 9, "bold"),
            padx=12,
            pady=5,
            cursor="hand2",
        )
        btn.pack(side="left", padx=(0, 6))
        btn.bind("<Button-1>", lambda _e, k=pkey: app._set_provider_tab(k))

    pricing_map = {k: u for k, _l, u in prov_specs}
    RoundedButton(
        tab_row,
        text="Pricing ↗",
        command=lambda: app._open_url(pricing_map[active_prov]),
        variant="ghost",
        height=26,
        radius=6,
        font=("DejaVu Sans", 8, "bold"),
    ).pack(side="right")

    key_var = getattr(app, f"{active_prov}_var")
    model_var = getattr(app, f"{active_prov}_model_var")
    active_label = label_map[active_prov]

    row_inputs = tk.Frame(ci, bg=COLORS["bg"])
    row_inputs.pack(fill="x", pady=(0, 8))
    row_inputs.columnconfigure(0, weight=1)
    row_inputs.columnconfigure(1, weight=0, minsize=190)

    left_k = tk.Frame(row_inputs, bg=COLORS["bg"])
    left_k.grid(row=0, column=0, sticky="ew", padx=(0, 10))
    secret_env_name = f"{active_prov.upper()}_API_KEY"
    has_saved_ai_key = (
        app.mode_var.get() == "repair"
        and secret_env_name in getattr(app, "existing_secrets", set())
    )
    tk.Label(
        left_k,
        text=(
            f"{active_label} API Key (saved on Cloudflare — leave blank to keep)"
            if has_saved_ai_key
            else f"{active_label} API Key (paid per your provider plan)"
        ),
        bg=COLORS["bg"],
        fg=COLORS["success"] if has_saved_ai_key else COLORS["text"],
        font=("DejaVu Sans", 8, "bold"),
    ).pack(anchor="w", pady=(0, 2))
    RoundedTextField(
        left_k,
        key_var,
        placeholder="Leave blank to keep existing key..." if has_saved_ai_key else "",
        secret=True,
        height=36,
    ).pack(fill="x")

    right_m = tk.Frame(row_inputs, bg=COLORS["bg"])
    right_m.grid(row=0, column=1, sticky="ew")
    tk.Label(
        right_m, text="Model",
        bg=COLORS["bg"], fg=COLORS["text"], font=("DejaVu Sans", 8, "bold"),
    ).pack(anchor="w", pady=(0, 2))
    RoundedTextField(right_m, model_var, height=36).pack(fill="x")

    probe_row = tk.Frame(ci, bg=COLORS["bg"])
    probe_row.pack(fill="x", pady=(0, 2))
    app.probe_btn = RoundedButton(
        probe_row,
        text="Test API Connection",
        command=app._start_probe_providers,
        variant="secondary",
        height=32,
        radius=7,
        font=("DejaVu Sans", 9, "bold"),
    )
    app.probe_btn.pack(side="left", pady=1)

    if app.provider_probe_result:
        parts = []
        for p_name, info in app.provider_probe_result.items():
            if info.get("status") != "unconfigured":
                parts.append(f"{p_name}: {info.get('status')}")
        summary = " | ".join(parts) if parts else "No keys tested yet."
        tk.Label(
            probe_row, text=summary, bg=COLORS["bg"],
            fg=COLORS["success"] if ": verified" in summary else COLORS["text_secondary"],
            font=("DejaVu Sans", 8, "bold"),
        ).pack(side="left", padx=(10, 0))


def _populate_advanced_ai_controls(app: Any, host: tk.Frame, bg: str = COLORS["bg_secondary"]) -> None:
    row1 = tk.Frame(host, bg=bg)
    row1.pack(fill="x", pady=(0, 6))
    tk.Label(row1, text="Trigger:", bg=bg, fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(side="left")
    ttk.Combobox(row1, textvariable=app.trigger_var, values=["xyran", "ai"], state="readonly", width=8).pack(side="left", padx=(6, 14))
    tk.Label(row1, text="Language:", bg=bg, fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(side="left")
    ttk.Combobox(row1, textvariable=app.language_mode_var, values=["auto", "hinglish", "english"], state="readonly", width=10).pack(side="left", padx=(6, 14))
    ttk.Checkbutton(row1, text="Enable Player Vision", variable=app.vision_enabled_var).pack(side="left")

    row2 = tk.Frame(host, bg=bg)
    row2.pack(fill="x", pady=(0, 6))
    tk.Label(row2, text="Fallback Model:", bg=bg, fg=COLORS["text"], font=("DejaVu Sans", 8, "bold")).pack(side="left")
    models = list(controller.SUPPORTED_MODELS) if controller else ["@cf/meta/llama-3.1-8b-instruct-fp8-fast"]
    ttk.Combobox(row2, textvariable=app.model_var, values=models, state="readonly", width=40).pack(side="left", padx=(6, 8), fill="x", expand=True)

    row3 = tk.Frame(host, bg=bg)
    row3.pack(fill="x")
    tk.Label(row3, text="Fallback order:", bg=bg, fg=COLORS["text"], font=("DejaVu Sans", 8)).pack(side="left")
    ttk.Entry(row3, textvariable=app.ai_providers_var, width=22).pack(side="left", padx=(6, 12))
    tk.Label(row3, text="Daily cap:", bg=bg, fg=COLORS["text"], font=("DejaVu Sans", 8)).pack(side="left")
    ttk.Entry(row3, textvariable=app.daily_var, width=5).pack(side="left", padx=(4, 10))
    tk.Label(row3, text="Neurons:", bg=bg, fg=COLORS["text"], font=("DejaVu Sans", 8)).pack(side="left")
    ttk.Entry(row3, textvariable=app.budget_var, width=6).pack(side="left", padx=(4, 8))
    RoundedButton(
        row3, text="Defaults", command=app._reset_recommended_settings,
        variant="secondary", width=70, height=26, radius=6, font=("DejaVu Sans", 8),
        bg_parent=bg,
    ).pack(side="right")


def render_review_step(app: Any, parent: tk.Frame) -> None:
    """Step 6 — Ready to Install summary screen matching Reference Image 6."""
    render_step_header(
        parent,
        icon_name="download",
        title="Ready to Install",
        subtitle="Everything is set up. Review your choices below before installing.",
    )

    body = tk.Frame(parent, bg=COLORS["bg"], width=590)
    body.pack()

    mode = app.mode_var.get()
    folder = app.folder_var.get().strip()
    from installer.state import validate_server_folder_live

    folder_check = validate_server_folder_live(folder, mode, manual_mc_version=app._manual_server_mc_version())
    folder_status = "verified" if folder_check["valid"] else "error"
    mc_ver = folder_check.get("mc_version") or app._manual_server_mc_version() or "26.3"

    cf_id = app._selected_account_id()
    cf_name = next((n for aid, n in app.accounts if aid == cf_id), "")
    cf_val = f"Connected ({cf_name})" if (cf_id and cf_name) else ("Connected" if cf_id else "Not connected")
    cf_status = "verified" if (cf_id and app.cf_prereq_result) else ("pending" if cf_id else "error")

    dc_res = app.discord_inspect_result
    if dc_res and dc_res.get("channel_verified"):
        dc_val = "Connected & channel verified"
        dc_status = "verified"
    elif app.token_var.get().strip() and app.relay_token_var.get().strip() and app.channel_var.get().strip():
        dc_val = "Configured (not tested yet)"
        dc_status = "pending"
    else:
        dc_val = "Missing required Discord setup"
        dc_status = "error"

    configured_custom = [
        name.title()
        for name in ("gemini", "openai", "openrouter")
        if getattr(app, f"{name}_var").get().strip()
    ]
    if app.ai_plan_var.get() == "custom" and configured_custom:
        ai_val = f"Custom API ({', '.join(configured_custom)}) + Workers AI fallback"
        any_ok = bool(
            app.provider_probe_result
            and any(v.get("status") == "ok" for v in app.provider_probe_result.values())
        )
        ai_status = "verified" if any_ok else "pending"
    else:
        ai_val = "Free Plan (Cloudflare Workers AI)"
        ai_status = "verified"

    mode_val = f"Remote Export Bundle (Paper {mc_ver})" if mode == "export" else f"Local Paper {mc_ver} Server"
    rows: List[Tuple[str, str, str, str]] = [
        ("server", "Mode", mode_val, folder_status),
        ("folder", "Destination", _short_path(folder), folder_status),
        ("cloud", "Cloudflare", cf_val, cf_status),
        ("discord", "Discord", dc_val, dc_status),
        ("bolt", "AI Plan", ai_val, ai_status),
    ]

    SummaryRowCard(body, title="Setup Summary", rows=rows).pack(fill="x", pady=(0, 18))

    cta_wrap = tk.Frame(body, bg=COLORS["bg"])
    cta_wrap.pack()
    RoundedButton(
        cta_wrap,
        text="Install Xyran AI",
        command=app._go_next,
        variant="primary",
        width=260,
        height=44,
        radius=10,
        left_icon="cube",
        right_arrow=True,
        font=("DejaVu Sans", 11, "bold"),
    ).pack()

    note_txt = (
        "This deploys your Cloudflare Worker and writes plugins/ privately. Your server will not be restarted."
        if mode != "export"
        else "This deploys your Cloudflare Worker and writes an upload-ready plugins/ folder."
    )
    tk.Label(
        body,
        text=note_txt,
        bg=COLORS["bg"],
        fg=COLORS["text_secondary"],
        font=("DejaVu Sans", 9),
        justify="center",
    ).pack(pady=(10, 0))
