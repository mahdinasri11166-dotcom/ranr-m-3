# -*- coding: utf-8 -*-
"""Simple install queue with priority and cancel flag."""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from config_loader import ROOT

QPATH = ROOT / "workspace" / "install_queue.json"
_lock = threading.Lock()
_cancel = threading.Event()


def queue_status() -> dict[str, Any]:
    try:
        if QPATH.is_file():
            return json.loads(QPATH.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "items": [], "running": False}


def queue_cancel() -> dict[str, Any]:
    _cancel.set()
    return {"ok": True, "cancelled": True}


def queue_add(tool_ids: list[str] | None = None) -> dict[str, Any]:
    ids = [str(x) for x in (tool_ids or []) if x]
    data = queue_status()
    items = list(data.get("items") or [])
    for t in ids:
        if t not in items:
            items.append(t)
    out = {"ok": True, "items": items, "running": False}
    QPATH.parent.mkdir(parents=True, exist_ok=True)
    QPATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def queue_run(priority: list[str] | None = None) -> dict[str, Any]:
    """Run installs sequentially; stop if cancel flag set."""
    _cancel.clear()
    from agent_tools import execute_tool
    data = queue_status()
    items = list(priority or data.get("items") or [])
    # priority order: critical first
    crit = ["ffuf", "nuclei", "subfinder", "httpx", "apktool", "jadx", "frida"]
    items = sorted(items, key=lambda x: (0 if x in crit else 1, x))
    results = []
    for tid in items:
        if _cancel.is_set():
            results.append({"id": tid, "skipped": True, "reason": "cancelled"})
            break
        res = execute_tool("tools_install_one", {"tool_id": tid, "confirm": True})
        results.append({"id": tid, "res": res})
        # version detect soft
        try:
            ver = execute_tool("tools_scan", {})
            # no-op; scan refreshes availability
        except Exception:
            pass
    out = {"ok": True, "results": results, "cancelled": _cancel.is_set()}
    QPATH.write_text(json.dumps({"ok": True, "items": [], "running": False, "last": out}, ensure_ascii=False, indent=2), encoding="utf-8")
    return out
