# -*- coding: utf-8 -*-
"""Optional local learning from successful OSINT/tool reports."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from config_loader import ROOT, workspace_dir

STORE = workspace_dir() / "learn" / "success_log.jsonl"


def learn_success(kind: str, target: str = "", summary: str = "", data: dict | None = None) -> dict[str, Any]:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "ts": time.time(),
        "kind": kind,
        "target": (target or "")[:200],
        "summary": (summary or "")[:500],
        "keys": list((data or {}).keys())[:30],
    }
    with STORE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"ok": True, "path": str(STORE)}


def learn_list(limit: int = 30) -> dict[str, Any]:
    if not STORE.is_file():
        return {"ok": True, "items": []}
    lines = STORE.read_text(encoding="utf-8", errors="replace").splitlines()
    items = []
    for ln in lines[-limit:]:
        try:
            items.append(json.loads(ln))
        except Exception:
            continue
    return {"ok": True, "items": list(reversed(items))}
