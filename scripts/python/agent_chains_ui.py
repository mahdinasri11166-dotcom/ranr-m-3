# -*- coding: utf-8 -*-
"""Predefined agent chains for toolbox / chat."""
from __future__ import annotations

from typing import Any, Callable


CHAINS: dict[str, dict[str, Any]] = {
    "web_recon": {
        "title": "وب‌ریکون",
        "steps": ["web_search", "osint_quick"],
        "desc": "جستجو + خلاصه OSINT",
    },
    "port_scan_lab": {
        "title": "اسکن پورت (lab)",
        "steps": ["run_nmap"],
        "desc": "نیاز به وایت‌لیست و تأیید",
    },
    "mobile_static": {
        "title": "موبایل استاتیک",
        "steps": ["run_apktool", "run_jadx"],
        "desc": "در صورت نصب باینری",
    },
    "sys_health": {
        "title": "سلامت سیستم",
        "steps": ["monitor_system"],
        "desc": "CPU/RAM بدون مدل",
    },
}


def list_chains() -> dict[str, Any]:
    return {"ok": True, "chains": {k: {"title": v["title"], "steps": v["steps"], "desc": v["desc"]} for k, v in CHAINS.items()}}


def run_named_chain(chain_id: str, target: str = "", execute_fn: Callable | None = None) -> dict[str, Any]:
    ch = CHAINS.get(chain_id)
    if not ch:
        return {"ok": False, "error": "unknown chain", "available": list(CHAINS)}
    if execute_fn is None:
        from agent_tools import execute_tool
        execute_fn = execute_tool
    out = []
    for name in ch["steps"]:
        args: dict[str, Any] = {}
        if target:
            if "nmap" in name or "scan" in name:
                args = {"target": target}
            elif "search" in name or "osint" in name:
                args = {"query": target}
            elif "apk" in name or "jadx" in name:
                args = {"apk": target}
        try:
            res = execute_fn(name, args)
        except Exception as e:
            res = {"ok": False, "error": str(e)}
        out.append({"tool": name, "result": res})
    return {"ok": True, "chain": chain_id, "steps": out}
