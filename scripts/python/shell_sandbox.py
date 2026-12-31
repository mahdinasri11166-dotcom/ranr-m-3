# -*- coding: utf-8 -*-
"""Restricted shell runner: timeout, cwd jail, deny dangerous patterns."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from config_loader import ROOT

# Block clearly destructive / privilege patterns (best-effort, not a full security boundary)
DENY_PATTERNS = [
    r"\brm\s+(-[a-zA-Z]*f|-[a-zA-Z]*r).*[\\/]",
    r"\bformat\b",
    r"\bmkfs\b",
    r"\bdd\s+if=",
    r"\b(shutdown|reboot|poweroff)\b",
    r"\breg\s+delete\b",
    r"\bRemove-Item\s+-Recurse\s+-Force\s+[A-Z]:\\",
    r"\bcurl\b.*\|\s*(sh|bash|powershell)",
    r"\bwget\b.*\|\s*(sh|bash)",
    r"\bnet\s+user\b",
    r"\bchmod\s+-R\s+777\s+/",
]


def _denied(cmd: str) -> str | None:
    c = cmd or ""
    for pat in DENY_PATTERNS:
        if re.search(pat, c, re.I):
            return f"blocked pattern: {pat}"
    return None


def run_sandboxed(
    command: str,
    *,
    timeout: int = 30,
    cwd: str | None = None,
    shell: bool = True,
    confirm: bool = False,
) -> dict[str, Any]:
    if not confirm:
        return {"ok": False, "error": "confirm=true required"}
    reason = _denied(command)
    if reason:
        return {"ok": False, "error": "denied", "reason": reason}
    base = ROOT / "workspace" / "shell_jail"
    base.mkdir(parents=True, exist_ok=True)
    work = Path(cwd) if cwd else base
    try:
        work = work.resolve()
        base_res = base.resolve()
        # must stay under ROOT or shell_jail
        root_res = ROOT.resolve()
        if root_res not in work.parents and work != root_res and base_res not in work.parents and work != base_res:
            # allow subdirs of ROOT
            if not str(work).startswith(str(root_res)):
                return {"ok": False, "error": "cwd outside project root"}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    try:
        r = subprocess.run(
            command,
            shell=shell,
            cwd=str(work),
            capture_output=True,
            text=True,
            timeout=max(1, min(int(timeout), 120)),
        )
        return {
            "ok": r.returncode == 0,
            "returncode": r.returncode,
            "stdout": (r.stdout or "")[-8000:],
            "stderr": (r.stderr or "")[-4000:],
            "cwd": str(work),
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "timeout": timeout}
    except Exception as e:
        return {"ok": False, "error": str(e)}
