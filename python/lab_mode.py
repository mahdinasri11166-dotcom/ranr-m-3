# -*- coding: utf-8 -*-
"""Lab Mode gate — offensive tools require explicit opt-in."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT

LAB_FLAG = ROOT / "profiles" / "lab_mode.json"
LAB_TOOLS_PREFIXES = (
    "run_", "redteam_", "psexec", "mimikatz", "sqlmap", "nuclei",
    "nmap", "hydra", "hashcat", "msf", "sliver", "havoc", "empire",
)


def lab_status() -> dict[str, Any]:
    data = {"enabled": False, "confirmed_at": None, "note": "safe default"}
    try:
        if LAB_FLAG.is_file():
            data.update(json.loads(LAB_FLAG.read_text(encoding="utf-8")))
    except Exception as e:
        data["error"] = str(e)
    data["enabled"] = bool(data.get("enabled"))
    return data


def set_lab_mode(enabled: bool, confirm_text: str = "") -> dict[str, Any]:
    from datetime import datetime, timezone
    if enabled:
        token = (confirm_text or "").strip().upper()
        if token not in ("LAB", "YES LAB", "ENABLE LAB", "تایید", "LAB MODE"):
            return {
                "ok": False,
                "error": "برای فعال‌سازی Lab Mode عبارت LAB را تأیید کنید",
                "hint": "set_lab_mode(True, confirm_text='LAB')",
            }
    payload = {
        "enabled": bool(enabled),
        "confirmed_at": datetime.now(timezone.utc).isoformat(timespec="seconds") if enabled else None,
        "note": "authorized lab / own assets only" if enabled else "safe default — offensive tools blocked",
    }
    LAB_FLAG.parent.mkdir(parents=True, exist_ok=True)
    LAB_FLAG.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, **payload}


def requires_lab(tool_name: str) -> bool:
    n = (tool_name or "").lower()
    if n in ("lab_status", "set_lab_mode", "tools_scan", "web_search", "osint_dossier"):
        return False
    # soft allow pure OSINT
    if n.startswith("osint_") or n.startswith("rag_") or n in ("web_search", "web_read"):
        return False
    for p in LAB_TOOLS_PREFIXES:
        if n.startswith(p) or p.rstrip("_") in n:
            # allow mild scanners? still lab
            if n in ("run_httpx", "run_subfinder", "tools_scan", "tools_install_one"):
                return False
            if n.startswith("run_") or n.startswith("redteam"):
                return True
    return False


def assert_lab_allowed(tool_name: str) -> dict[str, Any] | None:
    """Return error dict if blocked, else None."""
    if not requires_lab(tool_name):
        return None
    st = lab_status()
    if st.get("enabled"):
        return None
    return {
        "ok": False,
        "error": "Lab Mode خاموش است — ابزار تهاجمی مسدود شد",
        "tool": tool_name,
        "hint": "در تنظیمات Agent یا با set_lab_mode و تأیید LAB فعال کنید. فقط محیط مجاز.",
        "lab": st,
    }
