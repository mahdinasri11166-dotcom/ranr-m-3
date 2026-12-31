# -*- coding: utf-8 -*-
"""Risk levels for chat tool approval UI."""
from __future__ import annotations

from typing import Any

# green / yellow / red
RISK_READ = "low"       # green
RISK_WRITE = "medium"   # yellow
RISK_DANGER = "high"    # red

LOW = {
    "list_dir", "read_file", "rag_search", "web_search", "osint_search", "osint_duckduckgo",
    "osint_quick", "todo_plan", "list_exports", "desktop_list_folder", "desktop_search_files",
    "tools_scan", "sys_info", "memory_search", "session_list",
}
HIGH = {
    "desktop_delete_file", "shell_run", "sys_run_cmd", "sys_write_file", "write_file",
    "install_tool_code", "run_nmap", "run_sqlmap", "run_nuclei", "run_nikto", "run_hydra",
    "run_metasploit", "run_ffuf", "run_mimikatz", "run_beef", "run_hashcat",
}
MEDIUM_PREFIX = ("desktop_", "sys_", "write_", "make_", "export_", "run_")


def tool_risk(name: str) -> str:
    n = (name or "").strip()
    if n in HIGH or n.startswith("run_"):
        return RISK_DANGER
    if n in LOW:
        return RISK_READ
    if n.startswith(MEDIUM_PREFIX) or n in ("set_wallpaper", "make_zip", "make_file", "make_document"):
        return RISK_WRITE
    return RISK_WRITE


def risk_label_fa(level: str) -> str:
    return {
        RISK_READ: "🟢 کم‌خطر (خواندن/جستجو)",
        RISK_WRITE: "🟡 متوسط (تغییر فایل/سیستم)",
        RISK_DANGER: "🔴 پرخطر (حذف/شل/اسکن تهاجمی)",
    }.get(level, "🟡 متوسط")


def risk_color(level: str) -> str:
    return {
        RISK_READ: "#22c55e",
        RISK_WRITE: "#eab308",
        RISK_DANGER: "#ef4444",
    }.get(level, "#eab308")


def format_approval_body(name: str, arguments: dict[str, Any] | None) -> tuple[str, str, str]:
    """Returns (title, body, level)."""
    import json
    level = tool_risk(name)
    args = arguments if isinstance(arguments, dict) else {}
    pretty = json.dumps(args, ensure_ascii=False, indent=2)[:600]
    title = f"تأیید ابزار — {risk_label_fa(level)}"
    body = (
        f"ابزار: {name}\n"
        f"سطح ریسک: {risk_label_fa(level)}\n\n"
        f"پارامترها:\n{pretty}\n\n"
    )
    if level == RISK_DANGER:
        body += "⚠ این عملیات می‌تواند سیستم یا امنیت را تحت تأثیر قرار دهد.\n"
    body += "فقط در صورت اطمینان OK را بزنید."
    return title, body, level
