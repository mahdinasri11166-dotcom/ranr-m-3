# -*- coding: utf-8 -*-
"""Check GitHub Releases for newer Elf Ranr version (optional network)."""
from __future__ import annotations

import json
import urllib.request
from typing import Any

from config_loader import ROOT


def _local_version() -> str:
    try:
        data = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
        return str(data.get("version") or "0")
    except Exception:
        return "0"


def _parse_ver(s: str) -> tuple:
    parts = []
    for p in (s or "0").strip().lstrip("vV").split("."):
        try:
            parts.append(int(p))
        except Exception:
            parts.append(0)
    return tuple(parts + [0, 0, 0])[:4]


def check_github_update(
    repo: str = "newdevelopmentir/Elf-Ranr",
    timeout: int = 12,
) -> dict[str, Any]:
    """Compare local version.json with latest GitHub release tag."""
    local = _local_version()
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ElfRanr-UpdateCheck"})
        with urllib.request.urlopen(req, timeout=max(5, int(timeout))) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        tag = str(data.get("tag_name") or data.get("name") or "")
        remote = tag.lstrip("vV")
        html = data.get("html_url") or f"https://github.com/{repo}/releases"
        newer = _parse_ver(remote) > _parse_ver(local)
        return {
            "ok": True,
            "local": local,
            "remote": remote,
            "tag": tag,
            "newer": newer,
            "url": html,
            "name": data.get("name"),
        }
    except Exception as e:
        return {"ok": False, "local": local, "error": str(e)}
