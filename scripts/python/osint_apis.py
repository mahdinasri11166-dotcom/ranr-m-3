# -*- coding: utf-8 -*-
"""Optional user API keys for OSINT enrichment."""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any
from config_loader import ROOT

def load_osint_apis() -> dict[str, Any]:
    p = ROOT / "profiles" / "osint_apis.json"
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if v and k != "comment"}
    except Exception:
        return {}
