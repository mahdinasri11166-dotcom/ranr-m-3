# -*- coding: utf-8 -*-
"""
Desktop / web operations for chat agent — always Human-in-the-Loop.

These tools touch the user's machine or open the browser.
They must only run after explicit UI confirmation (tool_gate / _ask_tool_approval).
No silent destructive actions. No credential access. No AV kill.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from config_loader import workspace_dir

AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".wma", ".opus"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def _expand(path: str) -> Path:
    p = Path(path or "").expanduser()
    if not p.is_absolute():
        # allow relative to home or workspace
        home = Path.home()
        cand = (home / path).resolve() if path else workspace_dir()
        if path and cand.exists():
            return cand
        return (workspace_dir() / path).resolve()
    return p.resolve()


def desktop_set_wallpaper(image_path: str = "") -> dict[str, Any]:
    """Set Windows desktop wallpaper (requires confirmation)."""
    p = _expand(image_path)
    if not p.is_file():
        return {"ok": False, "error": f"فایل تصویر پیدا نشد: {p}"}
    if p.suffix.lower() not in IMAGE_EXT | {".jpg", ".jpeg", ".png", ".bmp"}:
        return {"ok": False, "error": "فرمت تصویر پشتیبانی نمی‌شود (jpg/png/bmp)"}
    try:
        if sys.platform.startswith("win"):
            import ctypes
            # SPI_SETDESKWALLPAPER = 20, SPIF_UPDATEINIFILE | SPIF_SENDCHANGE = 3
            ok = ctypes.windll.user32.SystemParametersInfoW(20, 0, str(p), 3)
            if not ok:
                return {"ok": False, "error": "SystemParametersInfo ناموفق", "path": str(p)}
            return {"ok": True, "action": "set_wallpaper", "path": str(p)}
        if sys.platform == "darwin":
            script = f'tell application "System Events" to set picture of every desktop to POSIX file "{p}"'
            subprocess.run(["osascript", "-e", script], check=False)
            return {"ok": True, "action": "set_wallpaper", "path": str(p)}
        # linux best-effort
        for cmd in (
            ["gsettings", "set", "org.gnome.desktop.background", "picture-uri", f"file://{p}"],
            ["feh", "--bg-scale", str(p)],
        ):
            try:
                subprocess.run(cmd, check=False, capture_output=True)
                return {"ok": True, "action": "set_wallpaper", "path": str(p), "via": cmd[0]}
            except Exception:
                continue
        return {"ok": False, "error": "تنظیم پس‌زمینه در این سیستم پشتیبانی نشد"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def desktop_open_path(path: str = "") -> dict[str, Any]:
    p = _expand(path)
    if not p.exists():
        return {"ok": False, "error": f"یافت نشد: {p}"}
    try:
        if hasattr(os, "startfile"):
            os.startfile(str(p))  # type: ignore
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
        return {"ok": True, "opened": str(p)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def desktop_open_url(url: str = "") -> dict[str, Any]:
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        if url and "." in url and " " not in url:
            url = "https://" + url
        else:
            return {"ok": False, "error": "آدرس باید http/https باشد"}
    try:
        import webbrowser
        webbrowser.open(url)
        return {"ok": True, "opened": url}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def desktop_list_folder(path: str = "", max_items: int = 200) -> dict[str, Any]:
    p = _expand(path or str(Path.home() / "Music"))
    if not p.is_dir():
        return {"ok": False, "error": f"پوشه نیست: {p}"}
    items = []
    try:
        for child in sorted(p.iterdir())[: max(1, min(int(max_items or 200), 1000))]:
            try:
                items.append({
                    "name": child.name,
                    "type": "dir" if child.is_dir() else "file",
                    "size": child.stat().st_size if child.is_file() else None,
                    "suffix": child.suffix.lower() if child.is_file() else "",
                })
            except OSError:
                items.append({"name": child.name, "type": "?"})
    except PermissionError as e:
        return {"ok": False, "error": f"دسترسی ندارم: {e}"}
    return {"ok": True, "path": str(p), "count": len(items), "items": items}


def desktop_rename_file(src: str = "", dst: str = "") -> dict[str, Any]:
    s = _expand(src)
    if not s.exists():
        return {"ok": False, "error": f"مبدأ نیست: {s}"}
    d = Path(dst).expanduser()
    if not d.is_absolute():
        d = s.parent / dst
    d = d.resolve()
    if d.exists():
        return {"ok": False, "error": f"مقصد از قبل هست: {d}"}
    try:
        s.rename(d)
        return {"ok": True, "from": str(s), "to": str(d), "path": str(d)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def desktop_delete_file(path: str = "", to_recycle: bool = True) -> dict[str, Any]:
    """Delete a file. Prefer recycle bin on Windows when possible."""
    p = _expand(path)
    if not p.exists():
        return {"ok": False, "error": f"یافت نشد: {p}"}
    if p.is_dir():
        return {"ok": False, "error": "حذف پوشه از این ابزار پشتیبانی نمی‌شود (فقط فایل)"}
    try:
        if to_recycle and sys.platform.startswith("win"):
            try:
                from send2trash import send2trash  # type: ignore
                send2trash(str(p))
                return {"ok": True, "deleted": str(p), "recycle": True}
            except Exception:
                pass
        p.unlink()
        return {"ok": True, "deleted": str(p), "recycle": False}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def desktop_find_duplicate_audio(folder: str = "", max_files: int = 2000) -> dict[str, Any]:
    """Find duplicate songs by size+hash (partial) under a folder."""
    root = _expand(folder or str(Path.home() / "Music"))
    if not root.is_dir():
        return {"ok": False, "error": f"پوشه نیست: {root}"}
    by_sig: dict[str, list[str]] = {}
    scanned = 0
    for f in root.rglob("*"):
        if scanned >= max_files:
            break
        if not f.is_file() or f.suffix.lower() not in AUDIO_EXT:
            continue
        try:
            st = f.stat()
            # quick signature: size + first 64KB hash
            h = hashlib.md5()
            with f.open("rb") as fh:
                h.update(fh.read(65536))
            sig = f"{st.st_size}:{h.hexdigest()}"
            by_sig.setdefault(sig, []).append(str(f))
            scanned += 1
        except OSError:
            continue
    dups = [{"signature": k, "files": v, "count": len(v)} for k, v in by_sig.items() if len(v) > 1]
    dups.sort(key=lambda x: -x["count"])
    return {
        "ok": True,
        "folder": str(root),
        "scanned": scanned,
        "duplicate_groups": len(dups),
        "duplicates": dups[:50],
        "hint": "برای حذف هر فایل تکراری از desktop_delete_file با تأیید جداگانه استفاده کنید.",
    }


def desktop_rename_audio(
    path: str = "",
    new_name: str = "",
    folder: str = "",
    replace_from: str = "",
    replace_to: str = "",
) -> dict[str, Any]:
    """Rename one audio file, or batch-replace substring in names within a folder (non-recursive)."""
    if path and new_name:
        return desktop_rename_file(path, new_name)
    root = _expand(folder) if folder else None
    if not root or not root.is_dir():
        return {"ok": False, "error": "path+new_name یا folder+replace_from لازم است"}
    if not replace_from:
        return {"ok": False, "error": "replace_from خالی است"}
    changed = []
    for f in sorted(root.iterdir()):
        if not f.is_file() or f.suffix.lower() not in AUDIO_EXT:
            continue
        if replace_from not in f.stem:
            continue
        nn = f.stem.replace(replace_from, replace_to or "") + f.suffix
        dest = f.with_name(nn)
        if dest.exists():
            continue
        try:
            f.rename(dest)
            changed.append({"from": f.name, "to": dest.name})
        except OSError:
            continue
    return {"ok": True, "folder": str(root), "renamed": changed, "count": len(changed), "path": str(root)}


def desktop_search_files(folder: str = "", pattern: str = "*", max_items: int = 100) -> dict[str, Any]:
    root = _expand(folder or str(Path.home()))
    if not root.is_dir():
        return {"ok": False, "error": f"پوشه نیست: {root}"}
    pat = pattern or "*"
    hits = []
    try:
        for f in root.rglob(pat):
            if len(hits) >= max_items:
                break
            if f.is_file():
                hits.append(str(f))
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "folder": str(root), "pattern": pat, "count": len(hits), "files": hits}


def desktop_copy_file(src: str = "", dst: str = "") -> dict[str, Any]:
    s = _expand(src)
    if not s.is_file():
        return {"ok": False, "error": f"مبدأ فایل نیست: {s}"}
    d = Path(dst).expanduser()
    if not d.is_absolute():
        d = s.parent / dst
    d.parent.mkdir(parents=True, exist_ok=True)
    try:
        shutil.copy2(str(s), str(d))
        return {"ok": True, "from": str(s), "to": str(d), "path": str(d)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def desktop_web_search_open(query: str = "") -> dict[str, Any]:
    """Open a web search in the default browser (user-approved)."""
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "query خالی"}
    from urllib.parse import quote_plus
    url = "https://www.google.com/search?q=" + quote_plus(q)
    return desktop_open_url(url)


DESKTOP_OPS_TOOLS = {
    "desktop_set_wallpaper": desktop_set_wallpaper,
    "set_wallpaper": desktop_set_wallpaper,
    "desktop_open_path": desktop_open_path,
    "desktop_open_url": desktop_open_url,
    "desktop_list_folder": desktop_list_folder,
    "desktop_rename_file": desktop_rename_file,
    "desktop_delete_file": desktop_delete_file,
    "desktop_find_duplicate_audio": desktop_find_duplicate_audio,
    "desktop_rename_audio": desktop_rename_audio,
    "desktop_search_files": desktop_search_files,
    "desktop_copy_file": desktop_copy_file,
    "desktop_web_search_open": desktop_web_search_open,
}

# All of these must be confirmed in UI
DESKTOP_OPS_REQUIRE_APPROVAL = set(DESKTOP_OPS_TOOLS.keys())
