# -*- coding: utf-8 -*-
"""Shared UI theme — premium dark design system (Elf Ranr)."""
from __future__ import annotations
from typing import Any, Callable

DEFAULT_UI: dict[str, str] = {
    # Shell
    "bg": "#020617",
    "panel": "#0a0f1c",
    "panel2": "#0f172a",
    "card": "#121a2b",
    "card_hover": "#1a2438",
    "card_elevated": "#182235",
    # Borders / glass
    "border": "#2a3548",
    "border_soft": "#1a2336",
    "border_focus": "#a3e635",
    # Text
    "text": "#f1f5f9",
    "muted": "#8b9bb4",
    "text_dim": "#c5d0e0",
    # Accents
    "accent": "#a3e635",
    "accent2": "#38bdf8",
    "accent3": "#c084fc",
    "accent_dim": "#3f6212",
    "accent_glow": "#bef264",
    # Status
    "danger": "#fb7185",
    "ok": "#4ade80",
    "warn": "#fbbf24",
    # Nav
    "nav_active": "#132238",
    "nav_hover": "#152033",
    "nav_rail": "#070b14",
    # Chat
    "user_bubble": "#1a3558",
    "asst_bubble": "#0f172a",
    "system": "#64748b",
    # Controls
    "input_bg": "#0c1424",
    "topbar": "#080d18",
    "shadow": "#000000",
    "glow": "#a3e635",
}

_UI: dict[str, str] = dict(DEFAULT_UI)
_font: Callable[..., Any] | None = None


def bind_theme(ui_dict: dict | None, font_fn=None) -> None:
    global _UI, _font
    if ui_dict:
        _UI = {**DEFAULT_UI, **ui_dict}
    if font_fn is not None:
        _font = font_fn


def ui(key: str, default: str | None = None) -> str:
    if default is None:
        default = DEFAULT_UI.get(key, "#151c2c")
    return _UI.get(key, default)


def font(*args, **kwargs):
    if _font:
        return _font(*args, **kwargs)
    try:
        import customtkinter as ctk
        return ctk.CTkFont(*args, **kwargs)
    except Exception:
        return None


def radius(level: str = "md") -> int:
    return {"xs": 6, "sm": 8, "md": 12, "lg": 16, "xl": 20, "pill": 999}.get(level, 12)
