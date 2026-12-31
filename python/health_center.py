# -*- coding: utf-8 -*-
"""Unified health status: model, API, tools, Docker, disk."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from config_loader import ROOT


def _disk(path: Path) -> dict[str, Any]:
    try:
        u = shutil.disk_usage(str(path))
        return {
            "ok": True,
            "total_gb": round(u.total / (1024**3), 2),
            "free_gb": round(u.free / (1024**3), 2),
            "used_pct": round(100 * u.used / u.total, 1) if u.total else 0,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def health_report() -> dict[str, Any]:
    out: dict[str, Any] = {"ok": True, "checks": {}}

    # Python / GUI
    try:
        import customtkinter  # noqa: F401
        out["checks"]["customtkinter"] = {"ok": True}
    except Exception as e:
        out["checks"]["customtkinter"] = {"ok": False, "error": str(e)}
        out["ok"] = False

    try:
        import tkinter  # noqa: F401
        out["checks"]["tkinter"] = {"ok": True}
    except Exception as e:
        out["checks"]["tkinter"] = {"ok": False, "error": str(e)}
        out["ok"] = False

    # llama
    try:
        from llama_cpp import Llama  # noqa: F401
        out["checks"]["llama_cpp"] = {"ok": True}
    except Exception as e:
        out["checks"]["llama_cpp"] = {"ok": False, "error": str(e), "hint": "SETUP.bat or requirements-modern.txt"}

    # models folder
    models = ROOT / "models"
    ggufs = list(models.glob("*.gguf")) if models.is_dir() else []
    out["checks"]["models"] = {"ok": True, "count": len(ggufs), "path": str(models)}

    # tools scan
    try:
        from tools_bootstrap import scan_tools
        sc = scan_tools(force=True)
        missing = sc.get("missing_auto") or []
        out["checks"]["tools"] = {
            "ok": len(missing) < 8,
            "available": sum(1 for v in (sc.get("tools") or {}).values() if v.get("available")),
            "missing_auto": missing[:20],
        }
    except Exception as e:
        out["checks"]["tools"] = {"ok": False, "error": str(e)}

    # docker
    try:
        from container_tools import docker_available
        out["checks"]["docker"] = docker_available()
    except Exception as e:
        out["checks"]["docker"] = {"ok": False, "error": str(e)}

    # disk
    out["checks"]["disk"] = _disk(ROOT)

    # integrity markers
    try:
        from installer_security import hash_install_markers
        out["checks"]["integrity"] = hash_install_markers()
    except Exception as e:
        out["checks"]["integrity"] = {"ok": False, "error": str(e)}

    # version
    try:
        from version_mgr import status as ver_status
        out["checks"]["version"] = ver_status()
    except Exception as e:
        out["checks"]["version"] = {"ok": False, "error": str(e)}

    return out
