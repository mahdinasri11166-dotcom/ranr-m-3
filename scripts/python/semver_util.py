# -*- coding: utf-8 -*-
"""Compatibility shim — prefer version_mgr."""
from version_mgr import parse_version as parse, compare

def valid(s: str) -> bool:
    try:
        parse(s)
        return True
    except Exception:
        return False
