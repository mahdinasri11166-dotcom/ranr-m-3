# -*- coding: utf-8 -*-
from __future__ import annotations
import hashlib
from pathlib import Path
from typing import Any
from config_loader import ROOT

def sha256_file(path: Path, max_mb: int = 512) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        return {"ok": False, "error": "not a file"}
    size = p.stat().st_size
    if size > max_mb * 1024 * 1024:
        return {"ok": False, "error": "too large", "bytes": size}
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return {"ok": True, "path": str(p), "sha256": h.hexdigest(), "bytes": size}

def hash_install_markers() -> dict[str, Any]:
    rels = ["version.json", "RUN_GUI.bat", "CHAT.bat", "SETUP.bat", "config.ini"]
    out = {}
    for r in rels:
        p = ROOT / r
        out[r] = sha256_file(p, max_mb=20) if p.is_file() else {"ok": False, "missing": True}
    return {"ok": True, "files": out}

def security_checklist() -> dict[str, Any]:
    return {
        "ok": True,
        "checklist": [
            "Download Setup only from GitHub Actions artifact or signed Release",
            "Prefer code-signed EXE when secrets configured",
            "Install under %LOCALAPPDATA% (per-user)",
            "Verify hashes via hash_install_markers after install",
            "ZAP compose binds 127.0.0.1 only",
        ],
    }
