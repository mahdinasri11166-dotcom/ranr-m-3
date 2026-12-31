# -*- coding: utf-8 -*-
"""Export simple Python dependency SBOM for CI."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from config_loader import ROOT


def export_sbom(path: str | None = None) -> dict[str, Any]:
    out = Path(path) if path else ROOT / "workspace" / "sbom-pip.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pip", "list", "--format=json"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        pkgs = json.loads(r.stdout or "[]") if r.returncode == 0 else []
    except Exception as e:
        return {"ok": False, "error": str(e)}
    doc = {
        "bomFormat": "ElfRanr-pip-list",
        "specVersion": "1.0",
        "packages": pkgs,
        "count": len(pkgs),
    }
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": str(out), "count": len(pkgs)}
