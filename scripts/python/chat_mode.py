# -*- coding: utf-8 -*-
"""Chat modes: auto / with_model / tools_rag (no GGUF required)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT

MODE_PATH = ROOT / "profiles" / "chat_mode.json"

# Canonical modes
MODES = ("auto", "with_model", "tools_rag")
# Aliases used in older UI
ALIASES = {
    "model": "with_model",
    "no_model": "tools_rag",
    "tools_rag_only": "tools_rag",
    "rag": "tools_rag",
}


def normalize_mode(mode: str | None) -> str:
    m = (mode or "auto").strip().lower()
    m = ALIASES.get(m, m)
    if m not in MODES:
        return "auto"
    return m


def get_chat_mode() -> dict[str, Any]:
    default = {
        "mode": "auto",
        "note": "auto: مدل اگر لود باشد؛ وگرنه ابزار+RAG+وب",
        "label_fa": "خودکار",
    }
    try:
        if MODE_PATH.is_file():
            data = json.loads(MODE_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                default.update(data)
                default["mode"] = normalize_mode(default.get("mode"))
    except Exception as e:
        default["error"] = str(e)
    default["label_fa"] = mode_label_fa(default["mode"])
    return default


def mode_label_fa(mode: str | None) -> str:
    m = normalize_mode(mode)
    return {
        "auto": "خودکار",
        "with_model": "فقط مدل",
        "tools_rag": "ابزار + RAG",
    }.get(m, "خودکار")


def mode_description_fa(mode: str | None) -> str:
    m = normalize_mode(mode)
    return {
        "auto": "اگر مدل لود باشد با مدل؛ وگرنه RAG + وب + ابزار",
        "with_model": "اجبار پاسخ از مدل محلی/سرور (بدون مدل خطا می‌دهد)",
        "tools_rag": "بدون GGUF — فقط ابزار، کتاب‌ها و جستجو",
    }.get(m, "")


def set_chat_mode(mode: str = "auto") -> dict[str, Any]:
    mode = normalize_mode(mode)
    payload = {
        "mode": mode,
        "note": mode_description_fa(mode),
        "label_fa": mode_label_fa(mode),
    }
    MODE_PATH.parent.mkdir(parents=True, exist_ok=True)
    MODE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, **payload}


def should_use_model(model_loaded: bool, mode: str | None = None) -> bool:
    m = normalize_mode(mode or get_chat_mode().get("mode"))
    if m == "tools_rag":
        return False
    if m == "with_model":
        return True
    return bool(model_loaded)


def resolve_turn(model_loaded: bool, mode: str | None = None) -> dict[str, Any]:
    """What this turn should do."""
    m = normalize_mode(mode or get_chat_mode().get("mode"))
    use = should_use_model(model_loaded, m)
    return {
        "mode": m,
        "label_fa": mode_label_fa(m),
        "use_model": use,
        "use_tools_rag": not use,
        "description": mode_description_fa(m),
    }
