# -*- coding: utf-8 -*-
"""Single source of truth for app version (version.json)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from config_loader import ROOT


def read_version() -> dict[str, Any]:
    p = ROOT / "version.json"
    if not p.is_file():
        return {"version": "0.0.0", "name": "Elf Ranr"}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as e:
        return {"version": "0.0.0", "error": str(e)}


def get_version_string() -> str:
    return str(read_version().get("version") or "0.0.0")


def parse_version(s: str) -> tuple:
    parts = []
    for p in (s or "0").strip().lstrip("vV").split("."):
        try:
            parts.append(int("".join(ch for ch in p if ch.isdigit()) or "0"))
        except Exception:
            parts.append(0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:4])


def compare(a: str, b: str) -> int:
    """Return 1 if a>b, -1 if a<b, 0 if equal."""
    ta, tb = parse_version(a), parse_version(b)
    return (ta > tb) - (ta < tb)


def sync_nsi(nsi_path: Path | None = None) -> dict[str, Any]:
    """Write APP_VERSION in GGUF-Runner.nsi from version.json."""
    ver = get_version_string()
    path = nsi_path or (ROOT / "installer" / "GGUF-Runner.nsi")
    if not path.is_file():
        return {"ok": False, "error": "nsi missing"}
    text = path.read_text(encoding="utf-8", errors="replace")
    new, n = re.subn(r'!define APP_VERSION "[^"]+"', f'!define APP_VERSION "{ver}"', text, count=1)
    if n:
        path.write_text(new, encoding="utf-8")
    return {"ok": True, "version": ver, "replacements": n, "path": str(path)}


def status() -> dict[str, Any]:
    data = read_version()
    ver = str(data.get("version") or "")
    nsi = ROOT / "installer" / "GGUF-Runner.nsi"
    nsi_ver = None
    if nsi.is_file():
        m = re.search(r'APP_VERSION "([^"]+)"', nsi.read_text(encoding="utf-8", errors="replace"))
        nsi_ver = m.group(1) if m else None
    return {
        "ok": True,
        "version": ver,
        "name": data.get("name"),
        "notes": data.get("notes"),
        "nsi_version": nsi_ver,
        "synced": nsi_ver == ver if nsi_ver else False,
    }
