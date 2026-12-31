# -*- coding: utf-8 -*-
"""Named load profiles + auto select from VRAM/RAM."""
from __future__ import annotations

from typing import Any

PROFILES: dict[str, dict[str, Any]] = {
    "fast": {
        "label": "سریع",
        "n_ctx": 2048,
        "n_gpu_layers": 0,
        "n_threads": 4,
        "note": "CPU سبک، پاسخ سریع‌تر",
    },
    "balanced": {
        "label": "متعادل",
        "n_ctx": 4096,
        "n_gpu_layers": 20,
        "n_threads": 6,
        "note": "تعادل سرعت و کیفیت",
    },
    "quality": {
        "label": "کیفیت",
        "n_ctx": 8192,
        "n_gpu_layers": -1,
        "n_threads": 8,
        "note": "حداکثر کیفیت؛ VRAM بیشتر",
    },
}


def list_profiles() -> dict[str, Any]:
    return {"ok": True, "profiles": PROFILES}


def get_profile(name: str) -> dict[str, Any]:
    key = (name or "balanced").lower()
    p = PROFILES.get(key)
    if not p:
        return {"ok": False, "error": "unknown profile", "available": list(PROFILES)}
    return {"ok": True, "name": key, **p}


def auto_profile() -> dict[str, Any]:
    """Pick profile from detected hardware."""
    vram = 0.0
    ram = 8.0
    try:
        from hardware_detect import detect_hardware
        hw = detect_hardware()
        ram = float(hw.get("ram_gb") or hw.get("ram") or 8)
        vram = float(hw.get("vram_gb") or hw.get("gpu_vram_gb") or 0)
        if not vram and isinstance(hw.get("gpus"), list) and hw["gpus"]:
            vram = float(hw["gpus"][0].get("vram_gb") or 0)
    except Exception:
        hw = {}
    if vram >= 10 or ram >= 32:
        name = "quality"
    elif vram >= 4 or ram >= 16:
        name = "balanced"
    else:
        name = "fast"
    prof = get_profile(name)
    prof["auto"] = True
    prof["hw"] = {"ram_gb": ram, "vram_gb": vram}
    return prof
