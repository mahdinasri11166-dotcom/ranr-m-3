# -*- coding: utf-8 -*-
"""
UI → tools bridge. GUI code should call run_ui_tool() only.
"""
from __future__ import annotations

import time
from typing import Any


def run_ui_tool(name: str, arguments: dict | None = None) -> dict[str, Any]:
    """Single entry for GUI → agent tools."""
    t0 = time.time()
    args = arguments or {}
    try:
        from agent_tools import execute_tool
        res = execute_tool(name, args)
        if not isinstance(res, dict):
            res = {"ok": True, "data": res}
        res.setdefault("ok", True)
        res["_meta"] = {
            "tool": name,
            "seconds": round(time.time() - t0, 3),
            "via": "ui_tool_bridge",
        }
        return res
    except Exception as e:
        return {
            "ok": False,
            "error": str(e),
            "tool": name,
            "_meta": {"seconds": round(time.time() - t0, 3), "via": "ui_tool_bridge"},
        }


def tool_available(name: str) -> bool:
    try:
        from agent_tools import TOOLS
        return name in TOOLS
    except Exception:
        return False
