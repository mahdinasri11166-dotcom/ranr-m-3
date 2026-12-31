# -*- coding: utf-8 -*-
"""Customizable keyboard shortcut map."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT

PATH = ROOT / "profiles" / "shortcuts.json"

DEFAULTS = {
    "send": "Control-Return",
    "new_chat": "Control-n",
    "save": "Control-s",
    "toggle_menu": "Control-m",
    "focus_input": "Control-l",
}


def load() -> dict[str, str]:
    if not PATH.is_file():
        return dict(DEFAULTS)
    try:
        data = json.loads(PATH.read_text(encoding="utf-8"))
        out = dict(DEFAULTS)
        out.update({k: str(v) for k, v in data.items() if k in DEFAULTS})
        return out
    except Exception:
        return dict(DEFAULTS)


def save(mapping: dict[str, str]) -> dict[str, Any]:
    cur = load()
    for k, v in (mapping or {}).items():
        if k in DEFAULTS and v:
            cur[k] = str(v)
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "shortcuts": cur}
