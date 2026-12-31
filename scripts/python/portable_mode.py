# -*- coding: utf-8 -*-
"""Detect portable run (no install): PORTABLE marker next to app root."""
from __future__ import annotations

import os
from pathlib import Path

from config_loader import ROOT


def is_portable() -> bool:
    if os.environ.get("ELF_RANR_PORTABLE", "").strip() in ("1", "true", "yes"):
        return True
    for name in ("PORTABLE", "PORTABLE.txt", ".portable"):
        if (ROOT / name).is_file():
            return True
        # parent of scripts
        try:
            if (ROOT.parent / name).is_file():
                return True
        except Exception:
            pass
    return False


def portable_status_text() -> str:
    if is_portable():
        return "حالت Portable فعال است — داده کنار برنامه ذخیره می‌شود."
    return "حالت نصب‌شده — برای Portable فایل PORTABLE را کنار برنامه بگذارید."
