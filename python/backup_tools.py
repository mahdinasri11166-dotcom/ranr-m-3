# -*- coding: utf-8 -*-
"""Backup sessions, profiles, and settings to workspace/backups."""
from __future__ import annotations

import json
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any

from config_loader import ROOT, sessions_dir, workspace_dir


def _stamp() -> str:
    return time.strftime("%Y%m%d_%H%M%S")


def backup_sessions() -> dict[str, Any]:
    src = sessions_dir()
    dest_root = workspace_dir() / "backups"
    dest_root.mkdir(parents=True, exist_ok=True)
    stamp = _stamp()
    dest = dest_root / f"sessions_{stamp}"
    if src.exists():
        shutil.copytree(src, dest, dirs_exist_ok=True)
    count = len(list(dest.glob("*.json"))) if dest.exists() else 0
    return {"ok": True, "path": str(dest), "files": count}


def backup_profiles() -> dict[str, Any]:
    src = ROOT / "profiles"
    dest_root = workspace_dir() / "backups"
    dest_root.mkdir(parents=True, exist_ok=True)
    stamp = _stamp()
    dest = dest_root / f"profiles_{stamp}"
    if src.exists():
        shutil.copytree(src, dest, dirs_exist_ok=True)
    return {"ok": True, "path": str(dest)}


def backup_all_zip(include_settings: bool = True) -> dict[str, Any]:
    """One ZIP: sessions + profiles + optional settings/ini."""
    dest_root = workspace_dir() / "backups"
    dest_root.mkdir(parents=True, exist_ok=True)
    zip_path = dest_root / f"elf_ranr_backup_{_stamp()}.zip"
    n = 0
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # sessions
        src = sessions_dir()
        if src.exists():
            for f in src.rglob("*"):
                if f.is_file():
                    zf.write(f, arcname=f"sessions/{f.relative_to(src).as_posix()}")
                    n += 1
        # profiles
        pr = ROOT / "profiles"
        if pr.exists():
            for f in pr.rglob("*"):
                if f.is_file():
                    zf.write(f, arcname=f"profiles/{f.relative_to(pr).as_posix()}")
                    n += 1
        if include_settings:
            for name in ("settings.json", "config.ini", "version.json"):
                for base in (ROOT, workspace_dir()):
                    p = base / name
                    if p.is_file():
                        zf.write(p, arcname=f"settings/{name}")
                        n += 1
        # manifest
        meta = {"created": time.strftime("%Y-%m-%dT%H:%M:%S"), "files": n, "app": "Elf Ranr"}
        zf.writestr("backup_manifest.json", json.dumps(meta, ensure_ascii=False, indent=2))
    return {
        "ok": True,
        "path": str(zip_path),
        "files": n,
        "bytes": zip_path.stat().st_size if zip_path.is_file() else 0,
    }


def restore_sessions_from_zip(zip_path: str) -> dict[str, Any]:
    p = Path(zip_path)
    if not p.is_file():
        return {"ok": False, "error": "zip not found"}
    dest = sessions_dir()
    dest.mkdir(parents=True, exist_ok=True)
    restored = 0
    with zipfile.ZipFile(p, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            if not name.startswith("sessions/"):
                continue
            rel = name[len("sessions/") :]
            if not rel or ".." in rel:
                continue
            out = dest / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, out.open("wb") as dst:
                dst.write(src.read())
            restored += 1
    return {"ok": True, "restored": restored, "path": str(dest)}
