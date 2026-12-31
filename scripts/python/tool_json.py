# -*- coding: utf-8 -*-
"""Uniform JSON envelope for tool results (agent-friendly)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def envelope(
    tool: str,
    *,
    ok: bool,
    data: Any = None,
    error: str | None = None,
    meta: dict | None = None,
) -> dict[str, Any]:
    return {
        "ok": bool(ok),
        "tool": tool,
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data": data,
        "error": error,
        "meta": meta or {},
    }


def wrap_result(tool: str, result: Any) -> dict[str, Any]:
    if isinstance(result, dict) and "ok" in result:
        return envelope(
            tool,
            ok=bool(result.get("ok")),
            data=result,
            error=result.get("error") if not result.get("ok") else None,
        )
    return envelope(tool, ok=True, data=result)
