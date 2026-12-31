# -*- coding: utf-8 -*-
"""JSON audit trail for tool runs and sensitive chat actions."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config_loader import workspace_dir


def _path() -> Path:
    d = workspace_dir() / "audit"
    d.mkdir(parents=True, exist_ok=True)
    return d / "audit.log.jsonl"


def audit(event: str, **fields: Any) -> None:
    row = {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **fields}
    try:
        with _path().open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    except Exception:
        pass


def audit_tool(
    name: str,
    *,
    approved: bool | None = None,
    ok: bool | None = None,
    risk: str = "",
    arguments: dict | None = None,
    error: str = "",
) -> None:
    safe_args = {}
    if isinstance(arguments, dict):
        for k, v in list(arguments.items())[:20]:
            s = str(v)
            safe_args[k] = s[:200] + ("…" if len(s) > 200 else "")
    audit(
        "tool",
        tool=name,
        approved=approved,
        ok=ok,
        risk=risk,
        arguments=safe_args,
        error=(error or "")[:300],
    )


def recent(limit: int = 50) -> dict[str, Any]:
    p = _path()
    if not p.is_file():
        return {"ok": True, "rows": []}
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()[-limit:]
    rows = []
    for ln in lines:
        try:
            rows.append(json.loads(ln))
        except Exception:
            pass
    return {"ok": True, "rows": rows, "path": str(p)}
