# -*- coding: utf-8 -*-
"""CPU / weak-machine chat load profiles."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT

PROFILE_PATH = ROOT / "profiles" / "cpu_profile.json"

PROFILES = {
    "auto": {"n_ctx": 2048, "n_threads": 4, "n_gpu_layers": 0, "max_tokens": 512},
    "light": {"n_ctx": 1024, "n_threads": 2, "n_gpu_layers": 0, "max_tokens": 256},
    "balanced": {"n_ctx": 2048, "n_threads": 4, "n_gpu_layers": 0, "max_tokens": 512},
    "strong": {"n_ctx": 4096, "n_threads": 8, "n_gpu_layers": 0, "max_tokens": 1024},
}


def get_cpu_profile() -> dict[str, Any]:
    name = "auto"
    try:
        if PROFILE_PATH.is_file():
            data = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
            name = str(data.get("profile") or "auto")
    except Exception:
        pass
    base = dict(PROFILES.get(name) or PROFILES["auto"])
    base["profile"] = name
    return base


def set_cpu_profile(name: str = "light") -> dict[str, Any]:
    name = (name or "light").strip().lower()
    if name not in PROFILES:
        return {"ok": False, "error": f"unknown profile: {name}", "options": list(PROFILES)}
    PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {"profile": name, **PROFILES[name]}
    PROFILE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    # also patch config.ini soft keys if present
    try:
        from config_loader import load_config, save_config
        cfg = load_config()
        cfg["ctx_size"] = PROFILES[name]["n_ctx"]
        cfg["threads"] = PROFILES[name]["n_threads"]
        cfg["n_gpu_layers"] = PROFILES[name]["n_gpu_layers"]
        cfg["max_tokens"] = PROFILES[name]["max_tokens"]
        save_config(cfg)
    except Exception:
        pass
    return {"ok": True, **payload}
