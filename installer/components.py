"""Reusable light-mode UI components for Xyran Setup."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Tuple

from installer.icons import VectorIcon, draw_round_rect, draw_vector_icon
from installer.theme import COLORS


class StepProgressBar(tk.Canvas):
    """Centered horizontal circular step progress indicator (1 — 2 — ... — N)."""

    def __init__(self, parent: tk.Widget, total_steps: int = 6, current_step: int = 0) -> None:
        super().__init__(parent, width=440, height=44, bg=COLORS["bg"], highlightthickness=0, bd=0)
        self.total_steps = max(1, total_steps)
        self.current_step = max(0, min(current_step, self.total_steps - 1))
        self._redraw()

    def update_state(self, total_steps: int, current_step: int) -> None:
        self.total_steps = max(1, total_steps)
        self.current_step = max(0, min(current_step, self.total_steps - 1))
        self._redraw()

    def _redraw(self) -> None:
        self.delete("all")
        n = self.total_steps
        step_gap = 64 if n <= 6 else max(44, int(360 / max(1, n - 1)))
        total_span = (n - 1) * step_gap
        start_x = (440 - total_span) / 2.0
        cy = 22.0

        # Draw connecting lines first
        for i in range(n - 1):
            x1 = start_x + i * step_gap + 14
            x2 = start_x + (i + 1) * step_gap - 14
            line_col = COLORS["accent"] if i < self.current_step else COLORS["border"]
            self.create_line(x1, cy, x2, cy, fill=line_col, width=2.0)

        # Draw step nodes
        for i in range(n):
            cx = start_x + i * step_gap
            r = 14 if i == self.current_step else 13
            if i < self.current_step:
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=COLORS["accent"], outline="")
                # Crisp white checkmark
                self.create_line(
                    cx - 4.5, cy + 0.5, cx - 1.2, cy + 4.0, cx + 5.0, cy - 3.5,
                    fill=COLORS["white"], width=2.0, capstyle="round", joinstyle="round",
                )
            elif i == self.current_step:
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=COLORS["accent"], outline="")
                self.create_text(
                    cx, cy, text=str(i + 1), fill=COLORS["white"],
                    font=("DejaVu Sans", 10, "bold"),
                )
            else:
                self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=COLORS["step_idle_bg"], outline="")
                self.create_text(
                    cx, cy, text=str(i + 1), fill=COLORS["step_idle_fg"],
                    font=("DejaVu Sans", 9, "bold"),
                )


class RoundedButton(tk.Canvas):
    """Accessible rounded rectangular button supporting primary, secondary, danger, and ghost variants."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        command: Optional[Callable[[], None]] = None,
        variant: str = "primary",
        width: Optional[int] = None,
        height: int = 38,
        radius: int = 9,
        left_icon: Optional[str] = None,
        right_arrow: bool = False,
        left_arrow: bool = False,
        font: Tuple[Any, ...] = ("DejaVu Sans", 10, "bold"),
        bg_parent: str = COLORS["bg"],
    ) -> None:
        self._text = text
        self._command = command
        self._variant = variant
        self._height = height
        self._radius = radius
        self._left_icon = left_icon
        self._right_arrow = right_arrow
        self._left_arrow = left_arrow
        self._font = font
        self._bg_parent = bg_parent
        self._state = "normal"
        self._hover = False
        self._focused = False
        self._auto_width = width is None

        computed_w = width if width is not None else self._measure_width()
        super().__init__(
            parent,
            width=computed_w,
            height=height,
            bg=bg_parent,
            highlightthickness=0,
            bd=0,
            takefocus=1,
            cursor="hand2",
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Return>", lambda _e: self.invoke())
        self.bind("<space>", lambda _e: self.invoke())
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<FocusOut>", self._on_focus_out)
        self.bind("<Configure>", lambda _e: self._redraw())
        self._redraw()

    def _measure_width(self) -> int:
        base = max(72, len(self._text) * 8 + 34)
        if self._left_icon:
            base += 22
        if self._right_arrow or self._left_arrow:
            base += 16
        return base

    def configure(self, cnf: Optional[Dict[str, Any]] = None, **kwargs: Any) -> Any:  # type: ignore[override]
        opts = dict(cnf or {})
        opts.update(kwargs)
        redraw_needed = False
        if "text" in opts:
            self._text = str(opts.pop("text"))
            if self._auto_width:
                super().configure(width=self._measure_width())
            redraw_needed = True
        if "state" in opts:
            self._state = str(opts.pop("state"))
            super().configure(cursor="arrow" if self._state == "disabled" else "hand2")
            redraw_needed = True
        if "right_arrow" in opts:
            self._right_arrow = bool(opts.pop("right_arrow"))
            redraw_needed = True
        if "left_arrow" in opts:
            self._left_arrow = bool(opts.pop("left_arrow"))
            redraw_needed = True
        if "command" in opts:
            self._command = opts.pop("command")
        res = super().configure(**opts) if opts else None
        if redraw_needed:
            self._redraw()
        return res

    config = configure  # type: ignore[assignment]

    def cget(self, key: str) -> Any:
        if key == "state":
            return self._state
        if key == "text":
            return self._text
        return super().cget(key)

    def invoke(self) -> None:
        if self._state != "disabled" and self._command is not None:
            self._command()

    def _on_enter(self, _event: tk.Event) -> None:
        self._hover = True
        self._redraw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hover = False
        self._redraw()

    def _on_focus_in(self, _event: tk.Event) -> None:
        self._focused = True
        self._redraw()

    def _on_focus_out(self, _event: tk.Event) -> None:
        self._focused = False
        self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        if self._state == "disabled":
            return
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        if 0 <= event.x <= w and 0 <= event.y <= h:
            self.invoke()

    def _colors(self) -> Tuple[str, str, str, float]:
        disabled = self._state == "disabled"
        if self._variant == "primary":
            if disabled:
                return COLORS["accent_disabled"], COLORS["white"], "", 0.0
            fill = COLORS["accent_hover"] if self._hover else COLORS["accent"]
            return fill, COLORS["white"], COLORS["accent_pressed"] if self._focused else "", 1.5 if self._focused else 0.0
        if self._variant == "danger":
            if disabled:
                return COLORS["danger_border"], COLORS["white"], "", 0.0
            fill = "#B91C1C" if self._hover else COLORS["danger"]
            return fill, COLORS["white"], "", 0.0
        if self._variant == "soft":
            if disabled:
                return COLORS["bg_secondary"], COLORS["text_muted"], "", 0.0
            fill = "#DCEBFF" if self._hover else COLORS["bg_info"]
            outline = COLORS["accent"] if self._focused else ""
            return fill, COLORS["accent"], outline, 1.2 if self._focused else 0.0
        if self._variant == "ghost":
            fill = COLORS["bg_hover"] if (self._hover and not disabled) else self._bg_parent
            fg = COLORS["text_muted"] if disabled else (COLORS["text"] if self._hover else COLORS["text_secondary"])
            outline = COLORS["accent"] if self._focused else ""
            return fill, fg, outline, 1.0 if self._focused else 0.0
        # secondary
        if disabled:
            return COLORS["bg_secondary"], COLORS["text_muted"], COLORS["border"], 1.0
        fill = COLORS["bg_hover"] if self._hover else COLORS["bg"]
        outline = COLORS["accent"] if self._focused else (COLORS["border_strong"] if self._hover else COLORS["border"])
        return fill, COLORS["text"], outline, 1.4 if self._focused else 1.0

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), int(super().cget("width")))
        h = max(self.winfo_height(), self._height)
        fill, fg, outline, ow = self._colors()
        draw_round_rect(
            self, 1.5, 1.5, w - 1.5, h - 1.5,
            radius=self._radius, fill=fill, outline=outline, width=ow,
        )
        display = self._text
        if self._left_arrow:
            display = f"←  {display}"
        if self._right_arrow:
            display = f"{display}  →"

        cx = w / 2.0
        cy = h / 2.0
        if self._left_icon:
            icon_size = 16
            approx_text_w = len(display) * 7.2
            start_x = max(12.0, (w - (icon_size + 8 + approx_text_w)) / 2.0)
            draw_vector_icon(
                self, self._left_icon, size=icon_size, color=fg,
                offset_x=start_x, offset_y=(h - icon_size) / 2.0, stroke=1.6,
            )
            self.create_text(
                start_x + icon_size + 8, cy, text=display, fill=fg,
                font=self._font, anchor="w",
            )
        else:
            self.create_text(cx, cy, text=display, fill=fg, font=self._font, anchor="center")


class CloudflareAuthButton(tk.Canvas):
    """Minimal consumer SSO-style button matching the Connect Cloudflare reference screen."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str = "Sign in with Cloudflare",
        command: Optional[Callable[[], None]] = None,
        width: int = 368,
        height: int = 48,
        radius: int = 10,
    ) -> None:
        super().__init__(
            parent,
            width=width,
            height=height,
            bg=COLORS["bg"],
            highlightthickness=0,
            bd=0,
            takefocus=1,
            cursor="hand2",
        )
        self._text = text
        self._command = command
        self._height = height
        self._radius = radius
        self._state = "normal"
        self._hover = False
        self._focused = False

        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._on_click)
        self.bind("<Return>", lambda _e: self.invoke())
        self.bind("<space>", lambda _e: self.invoke())
        self.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.bind("<FocusOut>", lambda _e: self._set_focus(False))
        self.bind("<Configure>", lambda _e: self._redraw())
        self._redraw()

    def configure(self, cnf: Optional[Dict[str, Any]] = None, **kwargs: Any) -> Any:  # type: ignore[override]
        opts = dict(cnf or {})
        opts.update(kwargs)
        redraw = False
        if "text" in opts:
            self._text = str(opts.pop("text"))
            redraw = True
        if "state" in opts:
            self._state = str(opts.pop("state"))
            super().configure(cursor="arrow" if self._state == "disabled" else "hand2")
            redraw = True
        if "command" in opts:
            self._command = opts.pop("command")
        res = super().configure(**opts) if opts else None
        if redraw:
            self._redraw()
        return res

    config = configure  # type: ignore[assignment]

    def cget(self, key: str) -> Any:
        if key == "state":
            return self._state
        if key == "text":
            return self._text
        return super().cget(key)

    def invoke(self) -> None:
        if self._state != "disabled" and self._command is not None:
            self._command()

    def _set_hover(self, val: bool) -> None:
        self._hover = val
        self._redraw()

    def _set_focus(self, val: bool) -> None:
        self._focused = val
        self._redraw()

    def _on_click(self, event: tk.Event) -> None:
        if self._state == "disabled":
            return
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        if 0 <= event.x <= w and 0 <= event.y <= h:
            self.invoke()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), int(super().cget("width")))
        h = max(self.winfo_height(), self._height)
        disabled = self._state == "disabled"

        fill = COLORS["bg_secondary"] if disabled else (COLORS["bg_selected"] if self._hover else "#F5F9FF")
        outline = COLORS["border"] if disabled else (COLORS["accent_pressed"] if self._focused else COLORS["accent"])
        ow = 1.1 if disabled else (1.7 if (self._hover or self._focused) else 1.2)
        draw_round_rect(self, 1.5, 1.5, w - 1.5, h - 1.5, radius=self._radius, fill=fill, outline=outline, width=ow)

        # Left Cloudflare cloud glyph + vertical hairline divider
        icon_size = 28
        draw_vector_icon(
            self,
            "cloudflare_orange",
            size=icon_size,
            color="#F38020",
            offset_x=22,
            offset_y=(h - icon_size) / 2.0,
            stroke=1.6,
        )
        div_x = 68
        self.create_line(div_x, 12, div_x, h - 12, fill=COLORS["border"], width=1.0)

        fg = COLORS["text_muted"] if disabled else COLORS["text"]
        text_cx = (div_x + w - 34) / 2.0
        self.create_text(text_cx, h / 2.0, text=self._text, fill=fg, font=("DejaVu Sans", 10, "bold"), anchor="center")

        if not disabled:
            arrow_col = COLORS["accent"]
            ax = w - 26
            ay = h / 2.0
            self.create_line(ax - 7, ay, ax + 5, ay, fill=arrow_col, width=1.8, capstyle="round")
            self.create_line(ax + 1, ay - 4, ax + 5, ay, ax + 1, ay + 4, fill=arrow_col, width=1.8, capstyle="round", joinstyle="round")


class HeroOptionCard(tk.Canvas):
    """Side-by-side large selectable mode card for Step 1 (Set up a server / Join as a player)."""

    def __init__(
        self,
        parent: tk.Widget,
        icon_name: str,
        title: str,
        subtitle: str,
        selected: bool = False,
        command: Optional[Callable[[], None]] = None,
        width: int = 290,
        height: int = 148,
    ) -> None:
        super().__init__(
            parent, width=width, height=height, bg=COLORS["bg"],
            highlightthickness=0, bd=0, takefocus=1, cursor="hand2",
        )
        self._icon_name = icon_name
        self._title = title
        self._subtitle = subtitle
        self._selected = selected
        self._command = command
        self._hover = False
        self._focused = False

        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", lambda _e: self._activate())
        self.bind("<Return>", lambda _e: self._activate())
        self.bind("<space>", lambda _e: self._activate())
        self.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.bind("<FocusOut>", lambda _e: self._set_focus(False))
        self.bind("<Configure>", lambda _e: self._redraw())
        self._redraw()

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self._redraw()

    def _set_hover(self, val: bool) -> None:
        self._hover = val
        self._redraw()

    def _set_focus(self, val: bool) -> None:
        self._focused = val
        self._redraw()

    def _activate(self) -> None:
        if self._command:
            self._command()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), int(super().cget("width")))
        h = max(self.winfo_height(), int(super().cget("height")))
        fill = COLORS["bg_selected"] if self._selected else (COLORS["bg_hover"] if self._hover else COLORS["bg_card"])
        outline = COLORS["accent"] if (self._selected or self._focused) else COLORS["border"]
        ow = 1.6 if self._selected else 1.1
        draw_round_rect(self, 2, 2, w - 2, h - 2, radius=12, fill=fill, outline=outline, width=ow)

        # Left icon
        icon_col = COLORS["accent"] if self._selected else COLORS["text_secondary"]
        draw_vector_icon(self, self._icon_name, size=26, color=icon_col, offset_x=22, offset_y=20, stroke=1.8)

        # Top-right radio/check circle
        rx, ry, rr = w - 28, 30, 10
        if self._selected:
            self.create_oval(rx - rr, ry - rr, rx + rr, ry + rr, fill=COLORS["accent"], outline="")
            self.create_line(
                rx - 4, ry + 0.5, rx - 1, ry + 3.5, rx + 4.5, ry - 3,
                fill=COLORS["white"], width=1.8, capstyle="round", joinstyle="round",
            )
        else:
            self.create_oval(rx - rr, ry - rr, rx + rr, ry + rr, fill=COLORS["bg"], outline=COLORS["border_strong"], width=1.4)

        # Title + subtitle
        self.create_text(
            22, 74, text=self._title, fill=COLORS["text"],
            font=("DejaVu Sans", 12, "bold"), anchor="nw",
        )
        self.create_text(
            22, 102, text=self._subtitle, fill=COLORS["text_secondary"],
            font=("DejaVu Sans", 9), anchor="nw", width=w - 44,
        )


class RadioOptionCard(tk.Canvas):
    """Full-width horizontal radio selection card matching Steps 3, 4, and 5."""

    def __init__(
        self,
        parent: tk.Widget,
        icon_name: str,
        title: str,
        subtitle: str,
        selected: bool = False,
        command: Optional[Callable[[], None]] = None,
        width: int = 580,
        height: int = 72,
    ) -> None:
        super().__init__(
            parent, width=width, height=height, bg=COLORS["bg"],
            highlightthickness=0, bd=0, takefocus=1, cursor="hand2",
        )
        self._icon_name = icon_name
        self._title = title
        self._subtitle = subtitle
        self._selected = selected
        self._command = command
        self._hover = False
        self._focused = False

        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", lambda _e: self._activate())
        self.bind("<Return>", lambda _e: self._activate())
        self.bind("<space>", lambda _e: self._activate())
        self.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.bind("<FocusOut>", lambda _e: self._set_focus(False))
        self.bind("<Configure>", lambda _e: self._redraw())
        self._redraw()

    def set_selected(self, selected: bool) -> None:
        if self._selected != selected:
            self._selected = selected
            self._redraw()

    def _set_hover(self, val: bool) -> None:
        self._hover = val
        self._redraw()

    def _set_focus(self, val: bool) -> None:
        self._focused = val
        self._redraw()

    def _activate(self) -> None:
        if self._command:
            self._command()

    def _redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), int(super().cget("width")))
        h = max(self.winfo_height(), int(super().cget("height")))
        fill = COLORS["bg_selected"] if self._selected else (COLORS["bg_hover"] if self._hover else COLORS["bg_card"])
        outline = COLORS["accent"] if (self._selected or self._focused) else COLORS["border"]
        ow = 1.6 if self._selected else 1.0
        draw_round_rect(self, 1.5, 1.5, w - 1.5, h - 1.5, radius=10, fill=fill, outline=outline, width=ow)

        icon_col = COLORS["accent"] if self._selected else COLORS["text_secondary"]
        draw_vector_icon(self, self._icon_name, size=24, color=icon_col, offset_x=20, offset_y=(h - 24) / 2.0, stroke=1.7)

        self.create_text(
            60, 17, text=self._title, fill=COLORS["text"],
            font=("DejaVu Sans", 11, "bold"), anchor="nw",
        )
        self.create_text(
            60, 41, text=self._subtitle, fill=COLORS["text_secondary"],
            font=("DejaVu Sans", 9), anchor="nw", width=w - 110,
        )

        rx, ry = w - 28, h / 2.0
        if self._selected:
            self.create_oval(rx - 10, ry - 10, rx + 10, ry + 10, fill=COLORS["bg"], outline=COLORS["accent"], width=2.0)
            self.create_oval(rx - 5.5, ry - 5.5, rx + 5.5, ry + 5.5, fill=COLORS["accent"], outline="")
        else:
            self.create_oval(rx - 10, ry - 10, rx + 10, ry + 10, fill=COLORS["bg"], outline=COLORS["border_strong"], width=1.4)


class RoundedCard(tk.Frame):
    """White rounded container card with subtle 1px #E1E5EB border."""

    def __init__(
        self,
        parent: tk.Widget,
        bg: str = COLORS["bg_card"],
        border: str = COLORS["border"],
        radius: int = 10,
        padx: int = 16,
        pady: int = 12,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self._bg_fill = bg
        self._border = border
        self._radius = radius
        self._canvas = tk.Canvas(self, bg=COLORS["bg"], highlightthickness=0, bd=0)
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.inner = tk.Frame(self, bg=bg, padx=padx, pady=pady)
        self.inner.pack(fill="both", expand=True, padx=2, pady=2)
        self.bind("<Configure>", self._redraw)
        self.inner.bind("<Configure>", self._redraw)

    def _redraw(self, _event: Optional[tk.Event] = None) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10 or h < 10:
            return
        self._canvas.delete("all")
        draw_round_rect(
            self._canvas, 1, 1, w - 1, h - 1,
            radius=self._radius, fill=self._bg_fill, outline=self._border, width=1.0,
        )


class InfoBanner(tk.Frame):
    """Light blue #EEF5FF rounded informational callout banner with circle-i icon."""

    def __init__(
        self,
        parent: tk.Widget,
        text: str,
        tone: str = "info",
        code_pill: Optional[str] = None,
        after_pill: str = "",
    ) -> None:
        tones = {
            "info": (COLORS["bg_info"], COLORS["accent"], COLORS["text"], "info"),
            "success": (COLORS["success_bg"], COLORS["success"], COLORS["text"], "check_circle"),
            "warning": (COLORS["warning_bg"], COLORS["warning"], COLORS["text"], "info"),
            "danger": (COLORS["danger_bg"], COLORS["danger"], COLORS["text"], "info"),
            "neutral": (COLORS["bg_secondary"], COLORS["text_secondary"], COLORS["text_secondary"], "info"),
        }
        bg_fill, icon_col, fg_col, icon_name = tones.get(tone, tones["info"])
        super().__init__(parent, bg=COLORS["bg"])
        self._bg_fill = bg_fill
        self._canvas = tk.Canvas(self, bg=COLORS["bg"], highlightthickness=0, bd=0)
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)

        row = tk.Frame(self, bg=bg_fill, padx=14, pady=10)
        row.pack(fill="x", padx=2, pady=2)

        VectorIcon(row, icon_name, size=18, color=icon_col, bg=bg_fill, stroke=1.7).pack(side="left", padx=(0, 10))
        self.label = tk.Label(
            row, text=text, bg=bg_fill, fg=fg_col,
            font=("DejaVu Sans", 9), justify="left", wraplength=500,
        )
        self.label.pack(side="left")

        if code_pill:
            tk.Label(
                row, text=f" {code_pill} ", bg="#DCEBFF", fg=COLORS["accent"],
                font=("DejaVu Sans Mono", 9), padx=4, pady=1,
            ).pack(side="left", padx=(4, 4))
            if after_pill:
                tk.Label(
                    row, text=after_pill, bg=bg_fill, fg=fg_col,
                    font=("DejaVu Sans", 9),
                ).pack(side="left")

        self.bind("<Configure>", self._redraw)
        row.bind("<Configure>", self._redraw)

    def _redraw(self, _event: Optional[tk.Event] = None) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10 or h < 10:
            return
        self._canvas.delete("all")
        draw_round_rect(
            self._canvas, 1, 1, w - 1, h - 1,
            radius=10, fill=self._bg_fill, outline="", width=0,
        )


class RoundedTextField(tk.Frame):
    """Clean rounded input box with optional left icon, inline right action button, and secret masking."""

    def __init__(
        self,
        parent: tk.Widget,
        textvariable: tk.StringVar,
        *,
        left_icon: Optional[str] = None,
        secret: bool = False,
        placeholder: str = "",
        right_button_text: Optional[str] = None,
        right_button_cmd: Optional[Callable[[], None]] = None,
        bg_parent: str = COLORS["bg"],
        height: int = 46,
    ) -> None:
        super().__init__(parent, bg=bg_parent, height=height)
        self.pack_propagate(False)
        self._bg_parent = bg_parent
        self._focused = False
        self._var = textvariable
        self._placeholder = placeholder
        self._canvas = tk.Canvas(self, bg=bg_parent, highlightthickness=0, bd=0)
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)

        inner = tk.Frame(self, bg=COLORS["bg"], padx=12, pady=4)
        inner.pack(fill="both", expand=True, padx=4, pady=4)

        if left_icon:
            VectorIcon(inner, left_icon, size=18, color=COLORS["text_secondary"], bg=COLORS["bg"], stroke=1.6).pack(
                side="left", padx=(2, 8)
            )

        self.show_var = tk.BooleanVar(master=self, value=False)
        self._is_secret = secret
        entry_host = tk.Frame(inner, bg=COLORS["bg"])
        entry_host.pack(side="left", fill="both", expand=True)

        self.entry = tk.Entry(
            entry_host,
            textvariable=textvariable,
            width=1,
            bg=COLORS["bg"],
            fg=COLORS["text"],
            insertbackground=COLORS["text"],
            selectbackground=COLORS["bg_selected"],
            selectforeground=COLORS["accent"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            font=("DejaVu Sans Mono" if secret else "DejaVu Sans", 10),
            show="•" if secret else "",
        )
        self.entry.pack(fill="both", expand=True, pady=2)
        self.entry.bind("<FocusIn>", lambda _e: self._set_focus(True))
        self.entry.bind("<FocusOut>", lambda _e: self._set_focus(False))

        self._ph_label: Optional[tk.Label] = None
        if placeholder:
            self._ph_label = tk.Label(
                entry_host,
                text=placeholder,
                bg=COLORS["bg"],
                fg=COLORS["text_muted"],
                font=("DejaVu Sans", 10),
                anchor="w",
                cursor="xterm",
            )
            self._ph_label.bind("<Button-1>", lambda _e: self.entry.focus_set())
            self._var.trace_add("write", lambda *_a: self._sync_placeholder())
            self._sync_placeholder()

        if right_button_text and right_button_cmd:
            RoundedButton(
                inner,
                text=right_button_text,
                command=right_button_cmd,
                variant="secondary",
                width=max(88, len(right_button_text) * 8 + 24),
                height=28,
                radius=7,
                font=("DejaVu Sans", 9, "bold"),
                bg_parent=COLORS["bg"],
            ).pack(side="right", padx=(8, 2))
        elif secret:
            self._eye_icon = VectorIcon(inner, "eye", size=18, color=COLORS["text_secondary"], bg=COLORS["bg"], stroke=1.6)
            self._eye_icon.configure(cursor="hand2")
            self._eye_icon.pack(side="right", padx=(6, 4))
            self._eye_icon.bind("<Button-1>", lambda _e: self._toggle_secret())

        self.bind("<Configure>", self._redraw)

    def _toggle_secret(self) -> None:
        visible = not self.show_var.get()
        self.show_var.set(visible)
        self.entry.configure(show="" if visible else "•")
        if hasattr(self, "_eye_icon") and self._eye_icon.winfo_exists():
            self._eye_icon._icon_name = "eye_off" if visible else "eye"
            self._eye_icon._redraw()

    def _sync_placeholder(self) -> None:
        if self._ph_label is None or not self._ph_label.winfo_exists():
            return
        if self._var.get() or self._focused:
            self._ph_label.place_forget()
        else:
            self._ph_label.place(x=2, rely=0.5, anchor="w")

    def _set_focus(self, focused: bool) -> None:
        self._focused = focused
        self._sync_placeholder()
        self._redraw()

    def _redraw(self, _event: Optional[tk.Event] = None) -> None:
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 10 or h < 10:
            return
        self._canvas.delete("all")
        outline = COLORS["accent"] if self._focused else COLORS["border"]
        ow = 1.6 if self._focused else 1.1
        draw_round_rect(
            self._canvas, 1.5, 1.5, w - 1.5, h - 1.5,
            radius=10, fill=COLORS["bg"], outline=outline, width=ow,
        )


class SummaryRowCard(RoundedCard):
    """Setup Summary / Verified Status card matching Reference Image 6."""

    def __init__(
        self,
        parent: tk.Widget,
        title: Optional[str],
        rows: List[Tuple[str, str, str, str]],
    ) -> None:
        """rows: list of (icon_name, label, value_text, status_state ['verified'|'pending'|'warn'|'error'])."""
        super().__init__(parent, bg=COLORS["bg"], border=COLORS["border"], radius=10, padx=18, pady=12)
        if title:
            tk.Label(
                self.inner, text=title, bg=COLORS["bg"], fg=COLORS["text"],
                font=("DejaVu Sans", 11, "bold"), anchor="w",
            ).pack(fill="x", pady=(2, 8))

        max_label = max((len(r[1]) for r in rows), default=12)
        label_w = max(13, min(22, max_label + 1))

        for idx, (icon_name, label, value, status) in enumerate(rows):
            if idx > 0:
                tk.Frame(self.inner, bg=COLORS["border"], height=1).pack(fill="x")
            row = tk.Frame(self.inner, bg=COLORS["bg"], pady=8)
            row.pack(fill="x")

            VectorIcon(row, icon_name, size=18, color=COLORS["text_secondary"], bg=COLORS["bg"], stroke=1.6).pack(
                side="left", padx=(0, 12)
            )
            tk.Label(
                row, text=label, bg=COLORS["bg"], fg=COLORS["text"],
                font=("DejaVu Sans", 10, "bold"), width=label_w, anchor="w",
            ).pack(side="left")
            tk.Label(
                row, text=value, bg=COLORS["bg"], fg=COLORS["text_secondary"],
                font=("DejaVu Sans", 9), anchor="w",
            ).pack(side="left", fill="x", expand=True, padx=(4, 8))

            if status == "verified":
                VectorIcon(row, "check_circle", size=18, color=COLORS["success"], bg=COLORS["bg"]).pack(side="right")
            elif status == "warn":
                tk.Label(
                    row, text="Optional", bg=COLORS["warning_bg"], fg=COLORS["warning"],
                    font=("DejaVu Sans", 8, "bold"), padx=6, pady=2,
                ).pack(side="right")
            elif status == "error":
                tk.Label(
                    row, text="Required", bg=COLORS["danger_bg"], fg=COLORS["danger"],
                    font=("DejaVu Sans", 8, "bold"), padx=6, pady=2,
                ).pack(side="right")
            elif status == "pending":
                tk.Label(
                    row, text="Pending check", bg=COLORS["bg_secondary"], fg=COLORS["text_secondary"],
                    font=("DejaVu Sans", 8), padx=6, pady=2,
                ).pack(side="right")


class CollapsibleSection(tk.Frame):
    """Expandable progressive-disclosure section for optional advanced settings or logs."""

    def __init__(
        self,
        parent: tk.Widget,
        title: str,
        initially_open: bool = False,
        on_toggle: Optional[Callable[[bool], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self._title = title
        self._is_open = initially_open
        self._on_toggle = on_toggle

        hdr = tk.Frame(self, bg=COLORS["bg"], cursor="hand2")
        hdr.pack(fill="x")
        self._hdr_label = tk.Label(
            hdr,
            text=f"{'▾' if self._is_open else '▸'}  {self._title}",
            bg=COLORS["bg"],
            fg=COLORS["accent"],
            font=("DejaVu Sans", 9, "bold"),
            anchor="w",
            cursor="hand2",
        )
        self._hdr_label.pack(side="left", pady=4)
        self._hdr_label.bind("<Button-1>", lambda _e: self.toggle())

        self.body_card = RoundedCard(
            self, bg=COLORS["bg_secondary"], border=COLORS["border"], radius=10, padx=14, pady=12
        )
        self.body = self.body_card.inner
        if self._is_open:
            self.body_card.pack(fill="x", pady=(6, 4))

    def toggle(self) -> None:
        self._is_open = not self._is_open
        self._hdr_label.configure(text=f"{'▾' if self._is_open else '▸'}  {self._title}")
        if self._is_open:
            self.body_card.pack(fill="x", pady=(6, 4))
        else:
            self.body_card.pack_forget()
        if self._on_toggle:
            self._on_toggle(self._is_open)
