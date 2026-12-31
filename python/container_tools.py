# -*- coding: utf-8 -*-
"""Optional Docker/container-backed security tools (not bundled in NSIS)."""
from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any


def docker_available() -> dict[str, Any]:
    exe = shutil.which("docker") or shutil.which("docker.exe")
    if not exe:
        return {"ok": False, "docker": False, "error": "docker not in PATH"}
    try:
        r = subprocess.run([exe, "version", "--format", "{{.Server.Version}}"], capture_output=True, text=True, timeout=20)
        ver = (r.stdout or "").strip() or (r.stderr or "")[:200]
        return {"ok": r.returncode == 0, "docker": True, "path": exe, "server": ver, "returncode": r.returncode}
    except Exception as e:
        return {"ok": False, "docker": True, "path": exe, "error": str(e)}


# Known images — user must pull; we only document and optionally run
CONTAINER_CATALOG = {
    "mobsf": {
        "title": "Mobile Security Framework",
        "image": "opensecurity/mobile-security-framework-mobsf:latest",
        "ports": ["8000:8000"],
        "note": "Web UI http://127.0.0.1:8000",
    },
    "zap": {
        "title": "OWASP ZAP",
        "image": "ghcr.io/zaproxy/zaproxy:stable",
        "ports": ["8080:8080"],
        "note": "Baseline scans via zap-baseline.py inside container",
    },
    "wpscan": {
        "title": "WPScan",
        "image": "wpscanteam/wpscan",
        "ports": [],
        "note": "CLI: docker run --rm wpscanteam/wpscan --url ...",
    },
}


def list_container_tools() -> dict[str, Any]:
    d = docker_available()
    return {
        "ok": True,
        "docker": d,
        "catalog": CONTAINER_CATALOG,
        "hint": "Images are not shipped in Setup EXE — pull when Docker Desktop is installed.",
    }


def docker_pull(tool_id: str = "", confirm: bool = False) -> dict[str, Any]:
    if not confirm:
        return {"ok": False, "error": "confirm=true required (pull may be large)"}
    meta = CONTAINER_CATALOG.get(tool_id or "")
    if not meta:
        return {"ok": False, "error": "unknown tool", "available": list(CONTAINER_CATALOG)}
    d = docker_available()
    if not d.get("ok"):
        return {"ok": False, "error": "docker not ready", "docker": d}
    image = meta["image"]
    try:
        r = subprocess.run([d["path"], "pull", image], capture_output=True, text=True, timeout=600)
        return {
            "ok": r.returncode == 0,
            "tool": tool_id,
            "image": image,
            "stdout_tail": (r.stdout or "")[-1500:],
            "stderr_tail": (r.stderr or "")[-800:],
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def docker_run_detached(tool_id: str = "", confirm: bool = False, name: str = "") -> dict[str, Any]:
    """Start a simple published-port container (mobsf/zap)."""
    if not confirm:
        return {"ok": False, "error": "confirm=true required"}
    meta = CONTAINER_CATALOG.get(tool_id or "")
    if not meta:
        return {"ok": False, "error": "unknown tool", "available": list(CONTAINER_CATALOG)}
    d = docker_available()
    if not d.get("ok"):
        return {"ok": False, "error": "docker not ready", "docker": d}
    cname = name or f"elf-{tool_id}"
    cmd = [d["path"], "run", "-d", "--name", cname, "--rm"]
    for p in meta.get("ports") or []:
        cmd.extend(["-p", p])
    cmd.append(meta["image"])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return {
            "ok": r.returncode == 0,
            "tool": tool_id,
            "name": cname,
            "cmd": cmd,
            "stdout": (r.stdout or "").strip()[:500],
            "stderr": (r.stderr or "").strip()[:500],
            "note": meta.get("note"),
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _compose_cmd(docker_path: str) -> list:
    return [docker_path, "compose"]


def compose_up(file: str = "mobsf", confirm: bool = False) -> dict:
    if not confirm:
        return {"ok": False, "error": "confirm=true required"}
    d = docker_available()
    if not d.get("ok"):
        return {"ok": False, "error": "docker not ready", "docker": d}
    from config_loader import ROOT
    name = (file or "mobsf").replace(".yml", "").strip()
    yml = ROOT / "docker" / "compose" / f"{name}.yml"
    if not yml.is_file():
        return {"ok": False, "error": f"missing {yml}", "available": ["mobsf", "zap"]}
    cmd = _compose_cmd(d["path"]) + ["-f", str(yml), "up", "-d"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        return {"ok": r.returncode == 0, "cmd": cmd, "stdout_tail": (r.stdout or "")[-1200:], "stderr_tail": (r.stderr or "")[-800:]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def compose_down(file: str = "mobsf", confirm: bool = False) -> dict:
    if not confirm:
        return {"ok": False, "error": "confirm=true required"}
    d = docker_available()
    if not d.get("ok"):
        return {"ok": False, "error": "docker not ready", "docker": d}
    from config_loader import ROOT
    name = (file or "mobsf").replace(".yml", "").strip()
    yml = ROOT / "docker" / "compose" / f"{name}.yml"
    if not yml.is_file():
        return {"ok": False, "error": f"missing {yml}"}
    cmd = _compose_cmd(d["path"]) + ["-f", str(yml), "down"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        return {"ok": r.returncode == 0, "cmd": cmd, "stdout_tail": (r.stdout or "")[-800:]}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def compose_ps(file: str = "mobsf") -> dict:
    d = docker_available()
    if not d.get("ok"):
        return {"ok": False, "error": "docker not ready", "docker": d}
    from config_loader import ROOT
    name = (file or "mobsf").replace(".yml", "").strip()
    yml = ROOT / "docker" / "compose" / f"{name}.yml"
    if not yml.is_file():
        return {"ok": False, "error": f"missing {yml}"}
    cmd = _compose_cmd(d["path"]) + ["-f", str(yml), "ps"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return {"ok": r.returncode == 0, "output": (r.stdout or r.stderr or "")[:2000]}
    except Exception as e:
        return {"ok": False, "error": str(e)}
