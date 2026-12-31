# -*- coding: utf-8 -*-
"""Bootstrap optional security CLI tools into tools/ (GitHub Actions + GUI)."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tarfile
import zipfile
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from config_loader import ROOT

UA = "Elf-Ranr-Bootstrap/4.71"
TOOLS_DIR = ROOT / "tools"
_SCAN_CACHE: dict = {"t": 0.0, "data": None}


def _which(names: list[str]) -> str | None:
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def _find_local(*rel_parts: str) -> str | None:
    path = TOOLS_DIR.joinpath(*rel_parts)
    if path.is_file():
        return str(path)
    if rel_parts:
        base = TOOLS_DIR / rel_parts[0]
        if base.is_dir():
            hits = list(base.rglob(rel_parts[-1]))
            if hits:
                return str(hits[0])
    return None


def _get_json(url: str, timeout: int = 90) -> dict:
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    tok = os.environ.get("ELF_GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    req = Request(url, headers=headers)
    with urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def _download(url: str, dest: Path, timeout: int = 300) -> dict[str, Any]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": UA}
    tok = os.environ.get("ELF_GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if tok and "github.com" in url:
        headers["Authorization"] = f"Bearer {tok}"
    req = Request(url, headers=headers)
    with urlopen(req, timeout=timeout) as resp, open(dest, "wb") as f:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
    return {"ok": True, "path": str(dest), "bytes": dest.stat().st_size}


def _download_retry(url: str, dest: Path, timeout: int = 300, tries: int = 3) -> dict[str, Any]:
    last: Exception | None = None
    for _ in range(max(1, tries)):
        try:
            return _download(url, dest, timeout=timeout)
        except Exception as e:
            last = e
    raise RuntimeError(str(last))


# auto=True → GitHub Actions bootstrap_ci installs these when possible
CATALOG: dict[str, dict[str, Any]] = {
    "ffuf": {
        "title": "ffuf",
        "check": lambda: _which(["ffuf", "ffuf.exe"]) or _find_local("ffuf", "ffuf.exe"),
        "github": "ffuf/ffuf",
        "asset_re": r"windows_amd64\.zip$",
        "extract_exe": "ffuf.exe",
        "dest_dir": "ffuf",
        "auto": True,
    },
    "nuclei": {
        "title": "Nuclei",
        "check": lambda: _which(["nuclei", "nuclei.exe"]) or _find_local("nuclei", "nuclei.exe"),
        "github": "projectdiscovery/nuclei",
        "asset_re": r"windows_amd64\.zip$",
        "extract_exe": "nuclei.exe",
        "dest_dir": "nuclei",
        "auto": True,
    },
    "amass": {
        "title": "OWASP Amass",
        "check": lambda: _which(["amass", "amass.exe"]) or _find_local("amass", "amass.exe"),
        "github": "owasp-amass/amass",
        "asset_re": r"windows_amd64\.(zip|tar\.gz)$",
        "extract_exe": "amass.exe",
        "dest_dir": "amass",
        "auto": True,
    },
    "subfinder": {
        "title": "subfinder",
        "check": lambda: _which(["subfinder", "subfinder.exe"]) or _find_local("subfinder", "subfinder.exe"),
        "github": "projectdiscovery/subfinder",
        "asset_re": r"windows_amd64\.zip$",
        "extract_exe": "subfinder.exe",
        "dest_dir": "subfinder",
        "auto": True,
    },
    "httpx": {
        "title": "httpx",
        "check": lambda: _which(["httpx", "httpx.exe"]) or _find_local("httpx", "httpx.exe"),
        "github": "projectdiscovery/httpx",
        "asset_re": r"windows_amd64\.zip$",
        "extract_exe": "httpx.exe",
        "dest_dir": "httpx",
        "auto": True,
    },
    "katana": {
        "title": "katana",
        "check": lambda: _which(["katana", "katana.exe"]) or _find_local("katana", "katana.exe"),
        "github": "projectdiscovery/katana",
        "asset_re": r"windows_amd64\.zip$",
        "extract_exe": "katana.exe",
        "dest_dir": "katana",
        "auto": True,
    },
    "naabu": {
        "title": "naabu",
        "check": lambda: _which(["naabu", "naabu.exe"]) or _find_local("naabu", "naabu.exe"),
        "github": "projectdiscovery/naabu",
        "asset_re": r"windows_amd64\.zip$",
        "extract_exe": "naabu.exe",
        "dest_dir": "naabu",
        "auto": True,
    },
    "gitleaks": {
        "title": "gitleaks",
        "check": lambda: _which(["gitleaks", "gitleaks.exe"]) or _find_local("gitleaks", "gitleaks.exe"),
        "github": "gitleaks/gitleaks",
        "asset_re": r"windows_x64\.zip$",
        "extract_exe": "gitleaks.exe",
        "dest_dir": "gitleaks",
        "auto": True,
    },
    "gobuster": {
        "title": "Gobuster",
        "check": lambda: _which(["gobuster", "gobuster.exe"]) or _find_local("gobuster", "gobuster.exe"),
        "github": "OJ/gobuster",
        "asset_re": r"(Windows_x86_64|windows.*amd64).*\.zip$",
        "extract_exe": "gobuster.exe",
        "dest_dir": "gobuster",
        "auto": True,
    },
    "feroxbuster": {
        "title": "Feroxbuster",
        "check": lambda: _which(["feroxbuster", "feroxbuster.exe"]) or _find_local("feroxbuster", "feroxbuster.exe"),
        "github": "epi052/feroxbuster",
        "asset_re": r"x86_64-pc-windows-msvc\.zip$",
        "extract_exe": "feroxbuster.exe",
        "dest_dir": "feroxbuster",
        "auto": True,
    },
    "apktool": {
        "title": "Apktool",
        "check": lambda: _which(["apktool", "apktool.bat"]) or _find_local("apktool", "apktool.bat") or _find_local("apktool", "apktool.jar"),
        "github": "iBotPeaches/Apktool",
        "asset_re": r"apktool_.*\.jar$",
        "extract_kind": "jar",
        "extract_exe": "apktool.jar",
        "dest_dir": "apktool",
        "auto": True,
    },
    "jadx": {
        "title": "JADX",
        "check": lambda: _which(["jadx", "jadx.bat"]) or _find_local("jadx", "bin", "jadx.bat") or _find_local("jadx", "jadx.bat"),
        "github": "skylot/jadx",
        "asset_re": r"jadx-.*-win\.zip$|jadx-[0-9][\w.\-]*\.zip$",
        "extract_exe": "jadx.bat",
        "dest_dir": "jadx",
        "auto": True,
    },
    "sqlmap": {
        "title": "sqlmap",
        "check": lambda: _which(["sqlmap"]) or _find_local("sqlmap", "sqlmap.py"),
        "git_zip": "https://github.com/sqlmapproject/sqlmap/archive/refs/heads/master.zip",
        "auto": True,
    },
    "nikto": {
        "title": "Nikto",
        "check": lambda: _which(["nikto"]) or _find_local("nikto", "program", "nikto.pl") or _find_local("nikto", "nikto.pl"),
        "git_zip": "https://github.com/sullo/nikto/archive/refs/heads/master.zip",
        "auto": True,
    },
    "frida": {
        "title": "frida-tools",
        "check": lambda: _which(["frida", "frida.exe", "frida-ps"]),
        "pip": "frida-tools",
        "auto": True,
    },
    "netexec": {
        "title": "NetExec",
        "check": lambda: _which(["nxc", "netexec"]),
        "pip": "netexec",
        "auto": True,
    },
    "nmap": {
        "title": "Nmap",
        "check": lambda: _which(["nmap", "nmap.exe"]),
        "auto": False,
        "manual": "Install from nmap.org — not redistributed in CI",
    },
    "hashcat": {
        "title": "Hashcat",
        "check": lambda: _which(["hashcat", "hashcat.exe"]),
        "auto": False,
        "manual": "Download from hashcat.net",
    },
    "ghidra": {
        "title": "Ghidra",
        "check": lambda: _find_local("ghidra", "ghidraRun.bat"),
        "auto": False,
        "manual": "Large ZIP from NSA GitHub — manual",
    },
}


def scan_tools(force: bool = False) -> dict[str, Any]:
    import time
    global _SCAN_CACHE
    now = time.time()
    if (not force) and _SCAN_CACHE.get("data") is not None and (now - float(_SCAN_CACHE.get("t") or 0)) < 12:
        return _SCAN_CACHE["data"]
    rows = {}
    missing_auto, missing_manual = [], []
    for tid, meta in CATALOG.items():
        try:
            path = meta["check"]()
        except Exception:
            path = None
        rows[tid] = {
            "title": meta.get("title") or tid,
            "available": bool(path),
            "path": path,
            "auto": bool(meta.get("auto")),
            "manual": meta.get("manual"),
        }
        if not path:
            (missing_auto if meta.get("auto") else missing_manual).append(tid)
    result = {"ok": True, "tools": rows, "missing_auto": missing_auto, "missing_manual": missing_manual}
    _SCAN_CACHE = {"t": time.time(), "data": result}
    return result


def _latest_release_asset(repo: str, asset_re: str) -> dict[str, Any]:
    data = _get_json(f"https://api.github.com/repos/{repo}/releases/latest")
    pat = re.compile(asset_re, re.I)
    for asset in data.get("assets") or []:
        name = asset.get("name") or ""
        if pat.search(name):
            return {"ok": True, "tag": data.get("tag_name"), "name": name, "url": asset.get("browser_download_url"), "size": asset.get("size")}
    return {"ok": False, "error": f"no asset matching {asset_re}", "tag": data.get("tag_name")}


def _extract_exe_from_zip(zip_path: Path, exe_name: str, dest_dir: Path) -> Path | None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        member = None
        for n in names:
            if n.replace("\\", "/").endswith(exe_name) or Path(n).name.lower() == exe_name.lower():
                member = n
                break
        if not member:
            # any .exe
            for n in names:
                if n.lower().endswith(".exe") and not n.endswith("/"):
                    member = n
                    break
        if not member:
            zf.extractall(dest_dir)
            return None
        target = dest_dir / Path(member).name
        with zf.open(member) as src, open(target, "wb") as out:
            shutil.copyfileobj(src, out)
        # also extract full tree for jadx-like packages
        if exe_name.endswith(".bat") or "jadx" in str(dest_dir):
            zf.extractall(dest_dir)
            hits = list(dest_dir.rglob(exe_name))
            if hits:
                return hits[0]
        return target


def install_one(tool_id: str, approve: bool = False) -> dict[str, Any]:
    global _SCAN_CACHE
    _SCAN_CACHE["data"] = None
    if not approve:
        return {"ok": False, "error": "approval required", "tool": tool_id}
    meta = CATALOG.get(tool_id)
    if not meta:
        return {"ok": False, "error": f"unknown {tool_id}"}
    try:
        existing = meta["check"]()
    except Exception:
        existing = None
    if existing:
        return {"ok": True, "tool": tool_id, "already": True, "path": existing}

    if meta.get("pip"):
        r = subprocess.run([sys.executable, "-m", "pip", "install", meta["pip"], "--upgrade"], capture_output=True, text=True, timeout=600)
        path = None
        try:
            path = meta["check"]()
        except Exception:
            pass
        return {"ok": r.returncode == 0 or bool(path), "tool": tool_id, "method": "pip", "path": path, "stderr_tail": (r.stderr or "")[-800:]}

    if meta.get("github") and meta.get("asset_re"):
        asset = _latest_release_asset(meta["github"], meta["asset_re"])
        if not asset.get("ok"):
            return {"ok": False, "tool": tool_id, "error": asset.get("error")}
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / (asset["name"] or "tool.bin")
            _download_retry(asset["url"], zpath)
            dest = TOOLS_DIR / meta.get("dest_dir", tool_id)
            dest.mkdir(parents=True, exist_ok=True)
            name = asset.get("name") or ""
            if name.lower().endswith(".jar") or meta.get("extract_kind") == "jar":
                jar_dest = dest / (meta.get("extract_exe") or name)
                shutil.copy2(zpath, jar_dest)
                bat = dest / f"{tool_id}.bat"
                bat.write_text("@echo off\r\njava -jar \"%~dp0" + jar_dest.name + "\" %*\r\n", encoding="utf-8")
                return {"ok": True, "tool": tool_id, "method": "github_jar", "path": str(jar_dest), "tag": asset.get("tag")}
            if name.lower().endswith(".zip") or zipfile.is_zipfile(zpath):
                exe = _extract_exe_from_zip(zpath, meta.get("extract_exe") or f"{tool_id}.exe", dest)
                if exe:
                    return {"ok": True, "tool": tool_id, "method": "github_zip", "path": str(exe), "tag": asset.get("tag")}
                return {"ok": True, "tool": tool_id, "method": "github_zip_full", "path": str(dest), "tag": asset.get("tag")}
            exe_path = dest / (meta.get("extract_exe") or name)
            shutil.copy2(zpath, exe_path)
            return {"ok": True, "tool": tool_id, "method": "github_bin", "path": str(exe_path)}

    if meta.get("git_zip"):
        with tempfile.TemporaryDirectory() as td:
            zpath = Path(td) / "src.zip"
            _download_retry(meta["git_zip"], zpath)
            dest = TOOLS_DIR / tool_id
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            dest.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zpath, "r") as zf:
                zf.extractall(dest)
            kids = list(dest.iterdir())
            if len(kids) == 1 and kids[0].is_dir():
                for p in kids[0].iterdir():
                    shutil.move(str(p), str(dest / p.name))
            path = None
            try:
                path = meta["check"]()
            except Exception:
                path = str(dest)
            return {"ok": True, "tool": tool_id, "method": "git_zip", "path": path}

    return {"ok": False, "tool": tool_id, "error": "auto-install not available", "manual": meta.get("manual")}


def bootstrap_missing(approve: bool = False, only_auto: bool = True) -> dict[str, Any]:
    report = scan_tools(force=True)
    results = []
    for tid in report.get("missing_auto") or []:
        try:
            results.append(install_one(tid, approve=approve))
        except Exception as e:
            results.append({"ok": False, "tool": tid, "error": str(e)})
    after = scan_tools(force=True)
    return {
        "ok": True,
        "approved": bool(approve),
        "installed": results,
        "before_missing_auto": report.get("missing_auto"),
        "after_missing_auto": after.get("missing_auto"),
        "after": after,
    }



def _tools_manifest_path() -> Path:
    return TOOLS_DIR / "_cache_manifest.json"


def write_tools_manifest(extra: dict | None = None) -> dict[str, Any]:
    """Record which tools are present for Actions cache reuse."""
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    scan = scan_tools(force=True)
    files = []
    total = 0
    if TOOLS_DIR.is_dir():
        for f in TOOLS_DIR.rglob("*"):
            if f.is_file() and f.name not in ("_bootstrap_ci.json",):
                try:
                    sz = f.stat().st_size
                except Exception:
                    sz = 0
                total += sz
                files.append({"rel": str(f.relative_to(TOOLS_DIR)).replace("\\", "/"), "bytes": sz})
    man = {
        "ok": True,
        "tools_present": [k for k, v in (scan.get("tools") or {}).items() if v.get("available")],
        "missing_auto": scan.get("missing_auto") or [],
        "file_count": len(files),
        "total_bytes": total,
        "files": files[:500],
    }
    if extra:
        man.update(extra)
    _tools_manifest_path().write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    return man


def bootstrap_ci(force: bool = False) -> dict[str, Any]:
    """
    GitHub Actions entrypoint: install every CATALOG tool with auto=True.

    Caching:
    - tools/ restored via actions/cache → check() hits → cache_hits (no re-download)
    - only missing auto tools are downloaded
    - writes tools/_cache_manifest.json and tools/_bootstrap_ci.json

    Env: GITHUB_TOKEN or ELF_GH_TOKEN for API rate limits.
    """
    TOOLS_DIR.mkdir(parents=True, exist_ok=True)
    if not force:
        force = str(os.environ.get("FORCE_TOOLS") or "").strip().lower() in ("1", "true", "yes")
    before = scan_tools(force=True)
    cached_hit = []
    need = []
    for tid, meta in CATALOG.items():
        if not meta.get("auto"):
            continue
        try:
            path = meta["check"]()
        except Exception:
            path = None
        if path and not force:
            cached_hit.append({"tool": tid, "path": path})
        else:
            need.append(tid)

    results = []
    for tid in need:
        try:
            results.append(install_one(tid, approve=True))
        except Exception as e:
            results.append({"ok": False, "tool": tid, "error": str(e)})

    after = scan_tools(force=True)
    ok_n = sum(1 for r in results if r.get("ok"))
    fail_n = sum(1 for r in results if not r.get("ok"))
    report: dict[str, Any] = {
        "ok": True,
        "mode": "bootstrap_ci",
        "force": bool(force),
        "tools_dir": str(TOOLS_DIR),
        "auto_catalog": [k for k, m in CATALOG.items() if m.get("auto")],
        "cache_hits": cached_hit,
        "cache_hit_count": len(cached_hit),
        "attempted": need,
        "installed": results,
        "downloaded_ok": ok_n,
        "downloaded_fail": fail_n,
        "before_missing_auto": before.get("missing_auto"),
        "after_missing_auto": after.get("missing_auto"),
        "after": after,
    }
    man = write_tools_manifest({
        "bootstrap": {
            "downloaded_ok": ok_n,
            "downloaded_fail": fail_n,
            "cache_hits": len(cached_hit),
        }
    })
    report["manifest"] = {
        "file_count": man.get("file_count"),
        "total_bytes": man.get("total_bytes"),
    }
    try:
        (TOOLS_DIR / "_bootstrap_ci.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2, default=str)[:500000],
            encoding="utf-8",
        )
    except Exception:
        pass
    return report


def tools_scan() -> dict[str, Any]:
    return scan_tools()


def tools_auto_install(confirm: bool = False) -> dict[str, Any]:
    if not confirm:
        scan = scan_tools()
        return {"ok": False, "error": "set confirm=true", "would_install": scan.get("missing_auto"), "scan": scan}
    return bootstrap_missing(approve=True, only_auto=True)


def tools_install_one(tool_id: str = "", confirm: bool = False) -> dict:
    if not confirm:
        return {"ok": False, "error": "confirm=true required", "tool_id": tool_id}
    return install_one(tool_id, approve=True)


def bootstrap_mobile_tools(confirm: bool = False) -> dict:
    if not confirm:
        return {"ok": False, "error": "confirm=true required"}
    out = []
    for tid in ("apktool", "jadx", "frida"):
        out.append(install_one(tid, approve=True))
    return {"ok": True, "results": out}


def check_prereqs() -> dict[str, Any]:
    return {"ok": True, "scanners": scan_tools()}
