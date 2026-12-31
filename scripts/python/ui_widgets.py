# -*- coding: utf-8 -*-
"""Reusable professional UI widgets for Elf Ranr."""
from __future__ import annotations
from typing import Any, Callable, Optional

try:
    import customtkinter as ctk
except Exception:
    ctk = None  # type: ignore

from ui_theme import ui as theme_ui, font as theme_font, radius


def _font(size=13, weight=None):
    try:
        if weight:
            return theme_font(size, weight)
        return theme_font(size)
    except Exception:
        return None


def section_header(parent, title: str, subtitle: str = "", *, accent: bool = True):
    """Title row with optional subtitle — used across pages."""
    fr = ctk.CTkFrame(parent, fg_color="transparent")
    ctk.CTkLabel(
        fr, text=title,
        font=_font(18, "bold"),
        text_color=theme_ui("accent") if accent else theme_ui("text"),
    ).pack(side="right", padx=(0, 4))
    if subtitle:
        ctk.CTkLabel(fr, text=subtitle, font=_font(12), text_color=theme_ui("muted")).pack(side="right", padx=8)
    return fr


def glass_card(parent, **kw):
    """Elevated card with soft border."""
    opts = dict(
        fg_color=theme_ui("card"),
        corner_radius=radius("lg"),
        border_width=1,
        border_color=theme_ui("border_soft"),
    )
    opts.update(kw)
    return ctk.CTkFrame(parent, **opts)


def metric_tile(parent, label: str, value: str = "—", *, color: str | None = None):
    tile = glass_card(parent)
    ctk.CTkLabel(tile, text=label, text_color=theme_ui("muted"), font=_font(11)).pack(anchor="e", padx=12, pady=(10, 0))
    val = ctk.CTkLabel(
        tile, text=value,
        text_color=color or theme_ui("accent"),
        font=_font(17, "bold"),
    )
    val.pack(anchor="e", padx=12, pady=(2, 10))
    return tile, val


def status_pill(parent, text: str, *, kind: str = "muted"):
    colors = {
        "ok": (theme_ui("ok"), "#052e16"),
        "warn": (theme_ui("warn"), "#1c1917"),
        "danger": (theme_ui("danger"), "#fff"),
        "info": (theme_ui("accent2"), "#0c4a6e"),
        "accent": (theme_ui("accent"), "#052e16"),
        "muted": (theme_ui("panel2"), theme_ui("muted")),
    }
    bg, fg = colors.get(kind, colors["muted"])
    return ctk.CTkLabel(
        parent, text=text, font=_font(11, "bold"),
        fg_color=bg, text_color=fg, corner_radius=radius("pill"),
        height=26, width=max(64, 10 * len(text)),
    )


def primary_btn(parent, text: str, command=None, **kw):
    opts = dict(
        text=text, command=command, height=36, corner_radius=radius("md"),
        fg_color=theme_ui("accent"), text_color="#052e16",
        hover_color=theme_ui("accent_glow"), font=_font(13, "bold"),
    )
    opts.update(kw)
    b = ctk.CTkButton(parent, **opts)
    bind_button_feedback(b, flash=opts.get("fg_color"), press_ms=70, command=command)
    return b


def ghost_btn(parent, text: str, command=None, **kw):
    opts = dict(
        text=text, command=command, height=34, corner_radius=radius("md"),
        fg_color=theme_ui("panel2"), text_color=theme_ui("text"),
        hover_color=theme_ui("card_hover"), font=_font(12),
        border_width=1, border_color=theme_ui("border_soft"),
    )
    opts.update(kw)
    b = ctk.CTkButton(parent, **opts)
    bind_button_feedback(b, flash=theme_ui("card_hover"), press_ms=60, command=command)
    return b


def bind_button_feedback(btn, flash=None, press_ms: int = 80, command=None):
    """Visual press feedback without breaking the real command."""
    if btn is None:
        return btn
    try:
        base_fg = btn.cget("fg_color")
        base_hover = btn.cget("hover_color") if hasattr(btn, "cget") else base_fg
    except Exception:
        base_fg = theme_ui("panel2")
        base_hover = base_fg
    flash = flash or theme_ui("accent")

    def _run(cmd=command):
        try:
            btn.configure(fg_color=flash)
        except Exception:
            pass
        def _restore():
            try:
                btn.configure(fg_color=base_fg)
            except Exception:
                pass
        try:
            btn.after(press_ms, _restore)
        except Exception:
            pass
        if callable(cmd):
            try:
                cmd()
            except Exception:
                pass

    try:
        if command is not None:
            btn.configure(command=lambda: _run(command))
    except Exception:
        pass
    return btn


def mark_nav_active(btn, active: bool = True) -> None:
    try:
        if active:
            btn.configure(
                fg_color=theme_ui("nav_active"),
                text_color=theme_ui("accent"),
                border_width=1,
                border_color=theme_ui("accent_dim"),
            )
        else:
            btn.configure(
                fg_color="transparent",
                text_color=theme_ui("text"),
                border_width=0,
            )
    except Exception:
        pass


def nav_group_label(parent, text: str):
    return ctk.CTkLabel(
        parent, text=text, font=_font(10, "bold"),
        text_color=theme_ui("muted"), anchor="e",
    )
