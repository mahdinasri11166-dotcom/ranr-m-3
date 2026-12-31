# -*- coding: utf-8 -*-
"""Lightweight session memory for agent (OSINT targets, last tools)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from config_loader import ROOT

CTX_PATH = ROOT / "workspace" / "session_context.json"
_MAX = 80


def _load() -> dict[str, Any]:
    try:
        if CTX_PATH.is_file():
            return json.loads(CTX_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"events": [], "targets": {}}


def _save(data: dict[str, Any]) -> None:
    CTX_PATH.parent.mkdir(parents=True, exist_ok=True)
    CTX_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def record_event(kind: str, target: str = "", tool: str = "", summary: str = "") -> dict[str, Any]:
    data = _load()
    ev = {
        "ts": time.time(),
        "kind": kind,
        "target": (target or "")[:200],
        "tool": tool or "",
        "summary": (summary or "")[:300],
    }
    data.setdefault("events", []).append(ev)
    data["events"] = data["events"][-_MAX:]
    t = (target or "").strip().lower()
    if t:
        tg = data.setdefault("targets", {})
        info = tg.setdefault(t, {"tools": [], "count": 0, "last_ts": 0})
        info["count"] = int(info.get("count") or 0) + 1
        info["last_ts"] = ev["ts"]
        tools = list(info.get("tools") or [])
        if tool and tool not in tools:
            tools.append(tool)
        info["tools"] = tools[-20:]
        tg[t] = info
    _save(data)
    return {"ok": True, "event": ev}


def recall_target(target: str) -> dict[str, Any]:
    t = (target or "").strip().lower()
    data = _load()
    info = (data.get("targets") or {}).get(t)
    if not info:
        return {"ok": True, "known": False, "target": target, "message": "سابقهٔ قبلی نیست"}
    tools = info.get("tools") or []
    msg = f"قبلاً روی «{target}» کار شده ({info.get('count')} بار)"
    if tools:
        msg += " — ابزارها: " + "، ".join(tools[-8:])
    return {"ok": True, "known": True, "target": target, "info": info, "message": msg}


def recent_events(limit: int = 15) -> dict[str, Any]:
    data = _load()
    ev = list(data.get("events") or [])[-limit:]
    return {"ok": True, "events": list(reversed(ev))}
