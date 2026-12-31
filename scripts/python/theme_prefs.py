# -*- coding: utf-8 -*-
"""Light/dark theme and font size preferences."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT

PREFS = ROOT / "profiles" / "ui_prefs.json"

DEFAULTS = {
    "theme": "dark",  # dark | light
    "font_size": 14,
    "scale": 1.0,
}


def load_prefs() -> dict[str, Any]:
    if not PREFS.is_file():
        return dict(DEFAULTS)
    try:
        data = json.loads(PREFS.read_text(encoding="utf-8"))
        out = dict(DEFAULTS)
        out.update({k: data[k] for k in DEFAULTS if k in data})
        return out
    except Exception:
        return dict(DEFAULTS)


def save_prefs(**kwargs) -> dict[str, Any]:
    cur = load_prefs()
    for k, v in kwargs.items():
        if k in DEFAULTS:
            cur[k] = v
    PREFS.parent.mkdir(parents=True, exist_ok=True)
    PREFS.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "prefs": cur}


def apply_to_ctk(prefs: dict[str, Any] | None = None) -> dict[str, Any]:
    prefs = prefs or load_prefs()
    try:
        import customtkinter as ctk
        mode = "Dark" if str(prefs.get("theme", "dark")).lower() != "light" else "Light"
        ctk.set_appearance_mode(mode)
        try:
            ctk.set_widget_scaling(float(prefs.get("scale") or 1.0))
        except Exception:
            pass
        return {"ok": True, "applied": prefs}
    except Exception as e:
        return {"ok": False, "error": str(e), "prefs": prefs}
