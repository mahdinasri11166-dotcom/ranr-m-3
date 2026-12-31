# -*- coding: utf-8 -*-
"""List and remember preferred GGUF models for quick switch."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT

STATE = ROOT / "profiles" / "active_model.json"


def list_gguf() -> dict[str, Any]:
    models = ROOT / "models"
    files = sorted(models.glob("*.gguf")) if models.is_dir() else []
    return {
        "ok": True,
        "models": [{"name": f.name, "path": str(f), "mb": round(f.stat().st_size / (1024 * 1024), 1)} for f in files],
    }


def get_active() -> dict[str, Any]:
    if not STATE.is_file():
        return {"ok": True, "active": None}
    try:
        return {"ok": True, **json.loads(STATE.read_text(encoding="utf-8"))}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def set_active(name: str) -> dict[str, Any]:
    models = list_gguf().get("models") or []
    match = next((m for m in models if m["name"] == name or m["path"] == name), None)
    if not match:
        return {"ok": False, "error": "model not found", "available": [m["name"] for m in models]}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    data = {"active": match["name"], "path": match["path"]}
    STATE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, **data}
