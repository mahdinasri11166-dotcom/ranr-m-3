# -*- coding: utf-8 -*-
"""
Hub bootstrap — version, mixin binds, shared UI wiring.
Keeps app_hub thinner: one place to register UI mixins.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from config_loader import ROOT


def read_version() -> str:
    try:
        return str(json.loads((ROOT / "version.json").read_text(encoding="utf-8")).get("version") or "0")
    except Exception:
        return "0"


def safe_int(val: Any, default: int = 0, lo: int | None = None, hi: int | None = None) -> int:
    try:
        n = int(float(str(val).strip()))
    except Exception:
        return default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n


def safe_float(val: Any, default: float = 0.0, lo: float | None = None, hi: float | None = None) -> float:
    try:
        n = float(str(val).strip())
    except Exception:
        return default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n


def bind_all_ui(ui: dict, font_fn: Callable) -> None:
    """Bind theme dict + font into every UI mixin module."""
    pairs = []
    try:
        from security_tools import bind_ui as b1
        pairs.append(b1)
    except Exception:
        pass
    for mod_name, attr in (
        ("osint_ui", "bind_ui"),
        ("doctor_ui", "bind_ui"),
        ("agent_ui", "bind_ui"),
        ("git_ui", "bind_ui"),
        ("settings_ui", "bind_ui"),
        ("models_ui", "bind_ui"),
        ("chat_ui", "bind_ui"),
        ("artex_ui", "bind_ui"),
        ("ui.pages.hub_pages", "bind_ui"),
        ("ui.pages.tools_dialogs", "bind_ui"),  # optional no-op if missing
    ):
        try:
            m = __import__(mod_name, fromlist=[attr])
            pairs.append(getattr(m, attr))
        except Exception:
            pass
    try:
        from ui_theme import bind_theme
        bind_theme(ui, font_fn)
    except Exception:
        pass
    for fn in pairs:
        try:
            fn(ui, font_fn)
        except Exception:
            pass


def load_mixins():
    try:
        ordered = load_mixins_ordered()
        if ordered:
            return ordered
    except Exception:
        pass
    try:
        from ui import load_ui_mixins
        got = load_ui_mixins()
        if got:
            return tuple(got)
    except Exception:
        pass
    return _load_mixins_legacy()


def _load_mixins_legacy():
    """Import mixin classes; return tuple of classes (may be empty on failure)."""
    out = []
    for mod_name, cls_name in (
        ("security_tools", "SecurityToolsMixin"),
        ("osint_ui", "OsintUIMixin"),
        ("doctor_ui", "DoctorUIMixin"),
        ("agent_ui", "AgentUIMixin"),
        ("git_ui", "GitUIMixin"),
        ("settings_ui", "SettingsUIMixin"),
        ("models_ui", "ModelsUIMixin"),
        ("chat_ui", "ChatUIMixin"),
        ("artex_ui", "ArtexUIMixin"),
    ):
        try:
            m = __import__(mod_name, fromlist=[cls_name])
            out.append(getattr(m, cls_name))
        except Exception:
            pass
    return tuple(out)

# ArtexUIMixin loaded via MIXIN_MODULES if listed



# Ordered mixin load — keep stable for MRO tests
MIXIN_ORDER_CORE = (
    ("security_tools", "SecurityToolsMixin"),
    ("osint_ui", "OsintUIMixin"),
    ("doctor_ui", "DoctorUIMixin"),
    ("agent_ui", "AgentUIMixin"),
    ("git_ui", "GitUIMixin"),
    ("settings_ui", "SettingsUIMixin"),
    ("models_ui", "ModelsUIMixin"),
    ("chat_ui", "ChatUIMixin"),
    ("artex_ui", "ArtexUIMixin"),
)
MIXIN_ORDER_PAGES = (
    ("ui.pages.hub_pages", "HubPagesMixin"),
    ("ui.pages.terminal_flow", "TerminalFlowMixin"),
    ("ui.pages.sessions_flow", "SessionsFlowMixin"),
    ("ui.pages.agent_commands", "AgentCommandsMixin"),
    ("ui.pages.win7_helpers", "Win7HelpersMixin"),
    ("ui.pages.tools_dialogs", "ToolsDialogsMixin"),
    ("ui.pages.router_ui", "RouterUIMixin"),
    ("ui.pages.agent_tool_flow", "AgentToolFlowMixin"),
)


def load_mixins_ordered():
    """Canonical ordered mixin tuple used by AppHub and selftest."""
    out = []
    for mod, cls in MIXIN_ORDER_CORE + MIXIN_ORDER_PAGES:
        try:
            m = __import__(mod, fromlist=[cls])
            out.append(getattr(m, cls))
        except Exception:
            continue
    return tuple(out)


def critical_methods_report(cls=None) -> dict:
    """Verify critical methods exist on AppHub (or given class) MRO."""
    from page_registry import CRITICAL_METHODS
    if cls is None:
        try:
            from app_hub import AppHub
            cls = AppHub
        except Exception as e:
            return {"ok": False, "error": str(e)}
    found = {}
    missing = []
    for name in CRITICAL_METHODS:
        if hasattr(cls, name):
            found[name] = True
        else:
            found[name] = False
            missing.append(name)
    mro_names = [c.__name__ for c in getattr(cls, "__mro__", ())]
    return {
        "ok": len(missing) == 0,
        "missing": missing,
        "found": found,
        "mro": mro_names,
        "mixin_count": max(0, len(mro_names) - 2),
    }
