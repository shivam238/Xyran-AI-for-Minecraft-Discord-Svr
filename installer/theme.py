"""Centralized light-mode design tokens, typography, and ttk styling for Xyran Setup."""
from __future__ import annotations

import platform
import sys
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, Tuple

# Spacing grid (8px base unit)
SPACE = {
    "xs": 4,
    "sm": 8,
    "md": 16,
    "lg": 24,
    "xl": 32,
    "xxl": 40,
}

RADIUS = {
    "sm": 8,
    "md": 10,
    "lg": 12,
    "pill": 999,
}

# Consumer light-mode color palette matching Xyran visual specification
COLORS: Dict[str, str] = {
    "bg": "#FFFFFF",
    "bg_secondary": "#F7F8FA",
    "bg_card": "#FFFFFF",
    "bg_selected": "#EEF5FF",
    "bg_hover": "#F3F6FA",
    "bg_info": "#EEF5FF",
    "border": "#E1E5EB",
    "border_strong": "#CBD5E1",
    "accent": "#0D6EFD",
    "accent_hover": "#0B5ED7",
    "accent_pressed": "#0A58CA",
    "accent_disabled": "#9EC5FE",
    "accent_soft": "#E7F1FF",
    "text": "#111111",
    "text_secondary": "#667085",
    "text_muted": "#98A2B3",
    "white": "#FFFFFF",
    "success": "#22A35A",
    "success_bg": "#ECFDF3",
    "success_border": "#A7F3D0",
    "warning": "#B45309",
    "warning_bg": "#FFFBEB",
    "warning_border": "#FDE68A",
    "danger": "#DC2626",
    "danger_bg": "#FEF2F2",
    "danger_border": "#FECACA",
    "discord": "#5865F2",
    "discord_bg": "#F2F3FE",
    "step_idle_bg": "#ECEFF4",
    "step_idle_fg": "#667085",
}

# Backwards-compatible alias dictionary referenced by existing UI utilities/tests
PALETTE: Dict[str, str] = {
    "bg_root": COLORS["bg"],
    "bg_sidebar": COLORS["bg_secondary"],
    "bg_card": COLORS["bg_card"],
    "bg_card_alt": COLORS["bg_secondary"],
    "bg_input": COLORS["bg"],
    "bg_hover": COLORS["bg_hover"],
    "border": COLORS["border"],
    "border_focus": COLORS["accent"],
    "purple": COLORS["accent"],
    "purple_dark": COLORS["accent_pressed"],
    "purple_glow": COLORS["accent_hover"],
    "cyan": COLORS["accent"],
    "cyan_bright": COLORS["accent"],
    "text": COLORS["text"],
    "text_muted": COLORS["text_secondary"],
    "text_dim": COLORS["text_muted"],
    "success": COLORS["success"],
    "success_bg": COLORS["success_bg"],
    "warning": COLORS["warning"],
    "warning_bg": COLORS["warning_bg"],
    "error": COLORS["danger"],
    "error_bg": COLORS["danger_bg"],
}


def pick_font_family() -> Tuple[str, str]:
    """Choose crisp system sans-serif and monospace fonts."""
    sys_name = platform.system()
    if sys_name == "Windows":
        return ("Segoe UI", "Consolas")
    if sys_name == "Darwin":
        return ("SF Pro Text", "Menlo")
    return ("DejaVu Sans", "DejaVu Sans Mono")


def build_fonts() -> Dict[str, Tuple[Any, ...]]:
    sans, mono = pick_font_family()
    return {
        "h1": (sans, 21, "bold"),
        "h2": (sans, 14, "bold"),
        "card_title": (sans, 12, "bold"),
        "body": (sans, 10),
        "body_bold": (sans, 10, "bold"),
        "small": (sans, 9),
        "small_bold": (sans, 9, "bold"),
        "caption": (sans, 8),
        "btn": (sans, 10, "bold"),
        "mono": (mono, 9),
        "mono_small": (mono, 8),
    }


def apply_dpi_scaling(root: tk.Tk) -> None:
    """Enable clean cross-platform DPI awareness without blowing up layouts."""
    if platform.system() == "Windows":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
        except Exception:
            pass


def configure_ttk_styles(root: tk.Tk, fonts: Dict[str, Tuple]) -> ttk.Style:
    """Configure light-mode ttk styles including native filedialogs, Treeviews, and scrollbars."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        ".",
        background=COLORS["bg"],
        foreground=COLORS["text"],
        fieldbackground=COLORS["bg"],
        selectbackground=COLORS["accent"],
        selectforeground=COLORS["white"],
        bordercolor=COLORS["border"],
        insertcolor=COLORS["text"],
        font=fonts["body"],
    )
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Secondary.TFrame", background=COLORS["bg_secondary"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=fonts["body"])
    style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["text_secondary"], font=fonts["small"])

    style.configure(
        "TButton",
        background=COLORS["bg"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["bg"],
        darkcolor=COLORS["border"],
        relief="solid",
        borderwidth=1,
        padding=(14, 7),
        font=fonts["body"],
    )
    style.map(
        "TButton",
        background=[
            ("disabled", COLORS["bg_secondary"]),
            ("pressed", COLORS["bg_hover"]),
            ("active", COLORS["bg_hover"]),
        ],
        foreground=[("disabled", COLORS["text_muted"])],
    )

    style.configure(
        "Primary.TButton",
        background=COLORS["accent"],
        foreground=COLORS["white"],
        bordercolor=COLORS["accent"],
        borderwidth=0,
        padding=(18, 9),
        font=fonts["btn"],
    )
    style.map(
        "Primary.TButton",
        background=[
            ("disabled", COLORS["accent_disabled"]),
            ("pressed", COLORS["accent_pressed"]),
            ("active", COLORS["accent_hover"]),
        ],
        foreground=[("disabled", COLORS["white"])],
    )

    style.configure(
        "Secondary.TButton",
        background=COLORS["bg"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        borderwidth=1,
        padding=(14, 8),
        font=fonts["body_bold"],
    )
    style.map(
        "Secondary.TButton",
        background=[("disabled", COLORS["bg_secondary"]), ("active", COLORS["bg_hover"])],
        foreground=[("disabled", COLORS["text_muted"])],
    )

    style.configure(
        "Danger.TButton",
        background=COLORS["danger"],
        foreground=COLORS["white"],
        borderwidth=0,
        padding=(14, 8),
        font=fonts["btn"],
    )
    style.map(
        "Danger.TButton",
        background=[("disabled", COLORS["danger_border"]), ("active", "#B91C1C")],
        foreground=[("disabled", COLORS["white"])],
    )

    style.configure(
        "TEntry",
        fieldbackground=COLORS["bg"],
        foreground=COLORS["text"],
        insertcolor=COLORS["text"],
        selectbackground=COLORS["accent"],
        selectforeground=COLORS["white"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=(8, 6),
    )
    style.map(
        "TEntry",
        fieldbackground=[("readonly", COLORS["bg_secondary"]), ("focus", COLORS["bg"])],
        bordercolor=[("focus", COLORS["accent"])],
        lightcolor=[("focus", COLORS["accent"])],
    )

    style.configure(
        "TCombobox",
        fieldbackground=COLORS["bg"],
        background=COLORS["bg_secondary"],
        foreground=COLORS["text"],
        arrowcolor=COLORS["text_secondary"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        padding=6,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", COLORS["bg"])],
        foreground=[("readonly", COLORS["text"])],
        selectbackground=[("readonly", COLORS["accent_soft"])],
        selectforeground=[("readonly", COLORS["text"])],
    )

    style.configure(
        "TMenubutton",
        background=COLORS["bg"],
        foreground=COLORS["text"],
        arrowcolor=COLORS["text_secondary"],
        bordercolor=COLORS["border"],
        padding=(10, 6),
    )
    style.map("TMenubutton", background=[("active", COLORS["bg_hover"]), ("pressed", COLORS["bg_secondary"])])

    style.configure(
        "TCheckbutton",
        background=COLORS["bg"],
        foreground=COLORS["text"],
        indicatorbackground=COLORS["bg"],
        indicatorforeground=COLORS["accent"],
    )
    style.map(
        "TCheckbutton",
        background=[("active", COLORS["bg"])],
        indicatorbackground=[("selected", COLORS["accent_soft"]), ("active", COLORS["bg_hover"])],
    )

    style.configure(
        "Treeview",
        background=COLORS["bg"],
        fieldbackground=COLORS["bg"],
        foreground=COLORS["text"],
        bordercolor=COLORS["border"],
        rowheight=28,
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["bg_selected"])],
        foreground=[("selected", COLORS["text"])],
    )

    style.configure(
        "Xyran.Horizontal.TProgressbar",
        troughcolor=COLORS["step_idle_bg"],
        background=COLORS["accent"],
        bordercolor=COLORS["step_idle_bg"],
        lightcolor=COLORS["accent"],
        darkcolor=COLORS["accent"],
        thickness=8,
    )

    for sb_style in ("TScrollbar", "Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(
            sb_style,
            background=COLORS["border_strong"],
            troughcolor=COLORS["bg_secondary"],
            bordercolor=COLORS["bg_secondary"],
            arrowcolor=COLORS["text_secondary"],
        )
        style.map(
            sb_style,
            background=[("pressed", COLORS["text_secondary"]), ("active", COLORS["text_muted"])],
        )

    root.option_add("*TCombobox*Listbox.background", COLORS["bg"])
    root.option_add("*TCombobox*Listbox.foreground", COLORS["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLORS["bg_selected"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLORS["accent"])
    root.option_add("*Menu.background", COLORS["bg"])
    root.option_add("*Menu.foreground", COLORS["text"])
    root.option_add("*Menu.activeBackground", COLORS["bg_selected"])
    root.option_add("*Menu.activeForeground", COLORS["accent"])
    root.option_add("*Menu.selectColor", COLORS["accent"])
    if sys.platform.startswith("linux"):
        try:
            # Force-load Tk's file dialog script first so its default showHiddenVar=1 doesn't overwrite ours
            root.tk.eval("catch {auto_load ::tk::dialog::file::Create}")
            root.tk.eval("namespace eval ::tk::dialog::file {variable showHiddenVar 0}")
        except tk.TclError:
            pass
    return style
