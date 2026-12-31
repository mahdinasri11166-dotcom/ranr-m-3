# -*- coding: utf-8 -*-
"""LoRA path outline: dataset → train → GGUF → reload (local orchestration)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT

STATE = ROOT / "workspace" / "lora_state.json"
DATASET = ROOT / "dataset"


def status() -> dict[str, Any]:
    st = {}
    if STATE.is_file():
        try:
            st = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            st = {}
    pairs = list(DATASET.glob("**/*")) if DATASET.is_dir() else []
    return {
        "ok": True,
        "state": st,
        "dataset_files": len([p for p in pairs if p.is_file()]),
        "steps": [
            "1. Put instruction JSONL under dataset/",
            "2. prepare() writes train config",
            "3. Run external train (unsloth/llama.cpp finetune) offline",
            "4. Convert adapter/merge to GGUF",
            "5. Place GGUF in models/ and reload in UI",
        ],
    }


def prepare(base_model: str = "", out_name: str = "elf-lora") -> dict[str, Any]:
    DATASET.mkdir(parents=True, exist_ok=True)
    cfg = {
        "base_model": base_model or "local-gguf",
        "out_name": out_name,
        "dataset_dir": str(DATASET),
        "status": "prepared",
    }
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    readme = DATASET / "README_LORA.txt"
    if not readme.is_file():
        readme.write_text(
            "JSONL lines: {\"instruction\":\"...\",\"input\":\"\",\"output\":\"...\"}\n",
            encoding="utf-8",
        )
    return {"ok": True, "config": cfg, "note": "Training runs externally; this prepares paths and state."}
