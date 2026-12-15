"""Minimal vector outline icons and rounded-shape drawing primitives for Xyran AI."""
from __future__ import annotations

import struct
import sys
import zlib
import tkinter as tk
from pathlib import Path
from typing import List, Optional, Tuple

from installer.theme import COLORS


def round_rect_points(x1: float, y1: float, x2: float, y2: float, r: float) -> List[float]:
    """Return polygon vertices approximating a crisp rounded rectangle."""
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    return [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]


def draw_round_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 10.0,
    fill: str = "",
    outline: str = "",
    width: float = 1.0,
    tags: str = "shape",
) -> int:
    """Draw a smooth rounded rectangle onto a Tkinter Canvas."""
    pts = round_rect_points(x1, y1, x2, y2, radius)
    return canvas.create_polygon(
        pts,
        smooth=True,
        splinesteps=16,
        fill=fill,
        outline=outline,
        width=width,
        tags=tags,
    )


def build_app_icon_png(size: int = 48) -> bytes:
    """Return official Xyran Neon Cyber X logo PNG (falls back to minimal generated icon)."""
    for cand in (
        Path(__file__).resolve().parent / "assets/xyran-logo.png",
        Path(getattr(sys, "_MEIPASS", "")) / "installer/assets/xyran-logo.png",
    ):
        if cand.is_file():
            return cand.read_bytes()
    width = height = size
    bg_r, bg_g, bg_b = (0x0D, 0x6E, 0xFD)
    radius = size * 0.22
    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)
        for x in range(width):
            # Signed-distance rounded square mask
            dx = max(0.0, abs(x + 0.5 - width / 2.0) - (width / 2.0 - radius))
            dy = max(0.0, abs(y + 0.5 - height / 2.0) - (height / 2.0 - radius))
            dist = (dx * dx + dy * dy) ** 0.5
            if dist > radius:
                raw_rows.extend((0, 0, 0, 0))
                continue
            alpha = 255
            if dist > radius - 1.2:
                alpha = max(0, min(255, int(255 * (radius - dist) / 1.2)))
            # Crisp centered 'X' strokes
            nx = (x + 0.5) / width - 0.5
            ny = (y + 0.5) / height - 0.5
            in_bounds = abs(nx) <= 0.23 and abs(ny) <= 0.23
            on_diag1 = abs(nx - ny) <= 0.085
            on_diag2 = abs(nx + ny) <= 0.085
            if in_bounds and (on_diag1 or on_diag2):
                raw_rows.extend((255, 255, 255, alpha))
            else:
                raw_rows.extend((bg_r, bg_g, bg_b, alpha))

    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw_rows), 9)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def draw_vector_icon(
    canvas: tk.Canvas,
    name: str,
    size: int = 24,
    color: str = COLORS["accent"],
    offset_x: float = 0.0,
    offset_y: float = 0.0,
    stroke: float = 1.8,
) -> None:
    """Draw a scalable minimalist outline icon in the [offset_x..offset_x+size] box."""
    s = float(size)
    ox = float(offset_x)
    oy = float(offset_y)

    def p(x: float, y: float) -> Tuple[float, float]:
        return (ox + x * s, oy + y * s)

    def line(*coords: Tuple[float, float], col: str = color, w: float = stroke, cap: str = "round") -> None:
        flat: List[float] = []
        for cx, cy in coords:
            flat.extend((cx, cy))
        canvas.create_line(*flat, fill=col, width=w, capstyle=cap, joinstyle="round")

    def rrect(x1: float, y1: float, x2: float, y2: float, r: float = 0.08, fill: str = "", out: str = color, w: float = stroke) -> None:
        a, b = p(x1, y1)
        c, d = p(x2, y2)
        draw_round_rect(canvas, a, b, c, d, radius=r * s, fill=fill, outline=out, width=w, tags="icon")

    def circle(cx: float, cy: float, r: float, fill: str = "", out: str = color, w: float = stroke) -> None:
        x1, y1 = p(cx - r, cy - r)
        x2, y2 = p(cx + r, cy + r)
        canvas.create_oval(x1, y1, x2, y2, fill=fill, outline=out, width=w)

    if name == "logo_x":
        line(p(0.24, 0.24), p(0.76, 0.76), w=max(2.6, s * 0.14), col=color)
        line(p(0.76, 0.24), p(0.24, 0.76), w=max(2.6, s * 0.14), col=color)

    elif name == "server":
        rrect(0.14, 0.18, 0.86, 0.44, r=0.07)
        rrect(0.14, 0.56, 0.86, 0.82, r=0.07)
        circle(0.27, 0.31, 0.032, fill=color, out="")
        circle(0.39, 0.31, 0.025, fill=color, out="")
        circle(0.27, 0.69, 0.032, fill=color, out="")
        circle(0.39, 0.69, 0.025, fill=color, out="")

    elif name == "gamepad":
        rrect(0.12, 0.30, 0.88, 0.74, r=0.22)
        # D-pad left
        line(p(0.26, 0.52), p(0.38, 0.52), w=stroke)
        line(p(0.32, 0.46), p(0.32, 0.58), w=stroke)
        # Buttons right
        circle(0.68, 0.46, 0.035, fill=color, out="")
        circle(0.75, 0.54, 0.035, fill=color, out="")

    elif name == "folder":
        pts = [
            *p(0.12, 0.26),
            *p(0.40, 0.26),
            *p(0.48, 0.35),
            *p(0.88, 0.35),
            *p(0.88, 0.78),
            *p(0.12, 0.78),
        ]
        canvas.create_polygon(pts, fill="", outline=color, width=stroke, joinstyle="round")

    elif name == "cloud":
        # Smooth outline cloud
        pts = [
            *p(0.25, 0.73),
            *p(0.76, 0.73),
            *p(0.86, 0.69),
            *p(0.88, 0.56),
            *p(0.80, 0.47),
            *p(0.70, 0.46),
            *p(0.63, 0.31),
            *p(0.46, 0.27),
            *p(0.33, 0.36),
            *p(0.29, 0.47),
            *p(0.17, 0.49),
            *p(0.13, 0.60),
            *p(0.18, 0.71),
        ]
        canvas.create_polygon(pts, smooth=True, fill="", outline=color, width=stroke)

    elif name == "cloudflare_orange":
        # Stylized filled Cloudflare cloud glyph matching consumer SSO button
        pts = [
            *p(0.18, 0.72),
            *p(0.78, 0.72),
            *p(0.88, 0.69),
            *p(0.91, 0.57),
            *p(0.83, 0.49),
            *p(0.73, 0.48),
            *p(0.67, 0.33),
            *p(0.50, 0.29),
            *p(0.36, 0.38),
            *p(0.32, 0.50),
            *p(0.20, 0.51),
            *p(0.14, 0.61),
        ]
        canvas.create_polygon(pts, smooth=True, fill="#F38020", outline="")
        # Warm golden-orange right sun highlight rays
        canvas.create_arc(
            *p(0.60, 0.36), *p(0.86, 0.62),
            start=-15, extent=135, style="arc", outline="#FAAD3F", width=max(1.8, stroke),
        )
        canvas.create_line(*p(0.68, 0.59), *p(0.88, 0.56), fill="#FBAE40", width=max(1.4, stroke * 0.8), capstyle="round")

    elif name == "user_plus":
        circle(0.38, 0.34, 0.14)
        canvas.create_arc(
            *p(0.16, 0.56),
            *p(0.60, 0.94),
            start=0,
            extent=180,
            style="arc",
            outline=color,
            width=stroke,
        )
        line(p(0.78, 0.38), p(0.78, 0.62))
        line(p(0.66, 0.50), p(0.90, 0.50))

    elif name == "discord":
        # Stylized clean Discord rounded mask icon
        pts = [
            *p(0.26, 0.27),
            *p(0.40, 0.24),
            *p(0.44, 0.30),
            *p(0.56, 0.30),
            *p(0.60, 0.24),
            *p(0.74, 0.27),
            *p(0.86, 0.64),
            *p(0.71, 0.76),
            *p(0.61, 0.70),
            *p(0.50, 0.72),
            *p(0.39, 0.70),
            *p(0.29, 0.76),
            *p(0.14, 0.64),
        ]
        canvas.create_polygon(pts, smooth=True, fill=color, outline="")
        circle(0.38, 0.52, 0.065, fill=COLORS["white"], out="")
        circle(0.62, 0.52, 0.065, fill=COLORS["white"], out="")

    elif name == "plus_box":
        rrect(0.16, 0.16, 0.84, 0.84, r=0.14)
        line(p(0.50, 0.33), p(0.50, 0.67))
        line(p(0.33, 0.50), p(0.67, 0.50))

    elif name == "chip":
        rrect(0.25, 0.25, 0.75, 0.75, r=0.08)
        rrect(0.39, 0.39, 0.61, 0.61, r=0.04)
        for pos in (0.37, 0.50, 0.63):
            line(p(pos, 0.12), p(pos, 0.24))
            line(p(pos, 0.76), p(pos, 0.88))
            line(p(0.12, pos), p(0.24, pos))
            line(p(0.76, pos), p(0.88, pos))

    elif name == "bolt":
        pts = [
            *p(0.56, 0.12),
            *p(0.22, 0.56),
            *p(0.49, 0.56),
            *p(0.43, 0.88),
            *p(0.78, 0.44),
            *p(0.51, 0.44),
        ]
        canvas.create_polygon(pts, fill="", outline=color, width=stroke, joinstyle="round")

    elif name == "sliders":
        for y, kx in ((0.30, 0.36), (0.50, 0.66), (0.70, 0.44)):
            line(p(0.14, y), p(0.86, y))
            circle(kx, y, 0.065, fill=COLORS["white"], out=color, w=stroke)

    elif name == "download":
        line(p(0.50, 0.18), p(0.50, 0.62))
        line(p(0.34, 0.46), p(0.50, 0.62), p(0.66, 0.46))
        line(p(0.20, 0.66), p(0.20, 0.80), p(0.80, 0.80), p(0.80, 0.66))

    elif name == "cube":
        # Hexagonal outline cube
        pts = [
            *p(0.50, 0.16),
            *p(0.80, 0.33),
            *p(0.80, 0.67),
            *p(0.50, 0.84),
            *p(0.20, 0.67),
            *p(0.20, 0.33),
        ]
        canvas.create_polygon(pts, fill="", outline=color, width=stroke, joinstyle="round")
        line(p(0.20, 0.33), p(0.50, 0.50), p(0.80, 0.33))
        line(p(0.50, 0.50), p(0.50, 0.84))

    elif name == "info":
        circle(0.50, 0.50, 0.38)
        circle(0.50, 0.33, 0.032, fill=color, out="")
        line(p(0.50, 0.46), p(0.50, 0.68))

    elif name == "check_circle":
        circle(0.50, 0.50, 0.40, fill=color, out="")
        line(p(0.30, 0.52), p(0.45, 0.66), p(0.71, 0.35), col=COLORS["white"], w=max(2.0, s * 0.11))

    elif name == "check_badge":
        circle(0.50, 0.50, 0.42, fill=color, out="")
        line(p(0.31, 0.52), p(0.45, 0.66), p(0.70, 0.36), col=COLORS["white"], w=max(2.6, s * 0.11))

    elif name == "external":
        line(p(0.54, 0.22), p(0.24, 0.22), p(0.24, 0.76), p(0.78, 0.76), p(0.78, 0.46))

    elif name == "bot":
        # Rounded robot badge icon matching the mockup's Bot 1 / Bot 2 tiles
        line(p(0.50, 0.16), p(0.50, 0.27), col=color, w=max(1.8, stroke))
        circle(0.50, 0.14, 0.045, fill=color, out="")
        rrect(0.22, 0.28, 0.78, 0.76, r=0.16, fill=color, out="")
        # Ear pads
        rrect(0.11, 0.43, 0.19, 0.61, r=0.04, fill=color, out="")
        rrect(0.81, 0.43, 0.89, 0.61, r=0.04, fill=color, out="")
        # Crisp white eyes
        circle(0.39, 0.50, 0.06, fill=COLORS["white"], out="")
        circle(0.61, 0.50, 0.06, fill=COLORS["white"], out="")
        # Mouth visor line
        line(p(0.39, 0.64), p(0.61, 0.64), col=COLORS["white"], w=max(1.5, stroke * 0.85))

    elif name == "key":
        # Diagonal minimal outline key icon
        circle(0.64, 0.36, 0.15)
        circle(0.66, 0.34, 0.04, fill=color, out="")
        line(p(0.53, 0.47), p(0.22, 0.78))
        line(p(0.27, 0.73), p(0.35, 0.81))
        line(p(0.37, 0.63), p(0.43, 0.69))

    elif name == "eye":
        pts_top = [*p(0.12, 0.50), *p(0.32, 0.30), *p(0.68, 0.30), *p(0.88, 0.50)]
        pts_bot = [*p(0.12, 0.50), *p(0.32, 0.70), *p(0.68, 0.70), *p(0.88, 0.50)]
        canvas.create_line(*pts_top, smooth=True, fill=color, width=stroke, capstyle="round")
        canvas.create_line(*pts_bot, smooth=True, fill=color, width=stroke, capstyle="round")
        circle(0.50, 0.50, 0.11)

    elif name == "eye_off":
        pts_top = [*p(0.12, 0.50), *p(0.32, 0.30), *p(0.68, 0.30), *p(0.88, 0.50)]
        pts_bot = [*p(0.12, 0.50), *p(0.32, 0.70), *p(0.68, 0.70), *p(0.88, 0.50)]
        canvas.create_line(*pts_top, smooth=True, fill=color, width=stroke, capstyle="round")
        canvas.create_line(*pts_bot, smooth=True, fill=color, width=stroke, capstyle="round")
        circle(0.50, 0.50, 0.10)
        line(p(0.20, 0.22), p(0.80, 0.78), col=color, w=stroke)
        line(p(0.48, 0.52), p(0.82, 0.18))
        line(p(0.60, 0.18), p(0.82, 0.18), p(0.82, 0.40))

    elif name == "wrench":
        line(p(0.24, 0.76), p(0.62, 0.38), w=stroke * 1.15)
        circle(0.69, 0.31, 0.14)
        circle(0.69, 0.31, 0.045, fill=COLORS["bg"], out="")

    elif name == "shield":
        pts = [
            *p(0.50, 0.14),
            *p(0.82, 0.26),
            *p(0.78, 0.58),
            *p(0.50, 0.86),
            *p(0.22, 0.58),
            *p(0.18, 0.26),
        ]
        canvas.create_polygon(pts, fill="", outline=color, width=stroke, joinstyle="round")
        line(p(0.36, 0.50), p(0.47, 0.61), p(0.66, 0.40))


class VectorIcon(tk.Canvas):
    """Fixed-size transparent-feeling Canvas holding a crisp vector outline icon."""

    def __init__(
        self,
        parent: tk.Widget,
        name: str,
        size: int = 24,
        color: str = COLORS["accent"],
        bg: str = COLORS["bg"],
        stroke: float = 1.8,
        pad: int = 0,
    ) -> None:
        total = size + pad * 2
        super().__init__(
            parent,
            width=total,
            height=total,
            bg=bg,
            highlightthickness=0,
            bd=0,
        )
        self._icon_name = name
        self._size = size
        self._color = color
        self._stroke = stroke
        self._pad = pad
        self._redraw()

    def set_appearance(self, *, color: Optional[str] = None, bg: Optional[str] = None) -> None:
        if color is not None:
            self._color = color
        if bg is not None:
            self.configure(bg=bg)
        self._redraw()

    def _redraw(self) -> None:
        self.delete("all")
        draw_vector_icon(
            self,
            self._icon_name,
            size=self._size,
            color=self._color,
            offset_x=self._pad,
            offset_y=self._pad,
            stroke=self._stroke,
        )


class HeaderIconBadge(tk.Canvas):
    """Rounded-square light or branded icon tile displayed above screen titles."""

    def __init__(
        self,
        parent: tk.Widget,
        icon_name: str,
        icon_color: str = COLORS["accent"],
        tile_bg: str = "#F5F8FF",
        tile_border: str = "#E6EDF8",
        size: int = 52,
        icon_size: int = 26,
        radius: float = 12.0,
    ) -> None:
        super().__init__(parent, width=size, height=size, bg=COLORS["bg"], highlightthickness=0, bd=0)
        draw_round_rect(
            self,
            1,
            1,
            size - 1,
            size - 1,
            radius=radius,
            fill=tile_bg,
            outline=tile_border,
            width=1,
        )
        offset = (size - icon_size) / 2.0
        draw_vector_icon(
            self,
            icon_name,
            size=icon_size,
            color=icon_color,
            offset_x=offset,
            offset_y=offset,
            stroke=2.0,
        )
