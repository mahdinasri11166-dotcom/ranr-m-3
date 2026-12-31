# -*- coding: utf-8 -*-
"""Simple multi-step plan: goal → tools → Persian summary."""
from __future__ import annotations

from typing import Any


def plan_goal(goal: str = "") -> dict[str, Any]:
    g = (goal or "").strip()
    if not g:
        return {"ok": False, "error": "goal required"}
    gl = g.lower()
    steps = []
    if any(x in gl for x in ("دامنه", "domain", "whois", "osint", "سایت")):
        steps = [
            {"step": 1, "tool": "session_recall", "why": "سابقه هدف"},
            {"step": 2, "tool": "osint_unified_report", "why": "گزارش یکپارچه DNS/SSL/crt.sh/HTTP"},
            {"step": 3, "tool": "web_search", "why": "جستجوی مکمل"},
        ]
        summary = "برای هدف دامنه‌ای: اول سابقه، بعد گزارش یکپارچه OSINT، سپس جستجوی وب."
    elif any(x in gl for x in ("اسکن", "nmap", "پورت", "nuclei", "ffuf")):
        steps = [
            {"step": 1, "tool": "lab_status", "why": "بررسی Lab Mode"},
            {"step": 2, "tool": "tools_scan", "why": "وضعیت ابزارها"},
            {"step": 3, "tool": "run_nmap یا nuclei/ffuf", "why": "فقط پس از Lab Mode و مجوز"},
        ]
        summary = "ابزار تهاجمی نیاز به Lab Mode روشن و تأیید دارد. اول وضعیت lab و toolbox را چک کن."
    else:
        steps = [
            {"step": 1, "tool": "web_search", "why": "جمع‌آوری اطلاعات عمومی"},
            {"step": 2, "tool": "rag_local_search", "why": "دانش محلی"},
        ]
        summary = "هدف عمومی: جستجوی وب و در صورت نیاز RAG."
    return {
        "ok": True,
        "goal": g,
        "steps": steps,
        "summary_fa": summary,
        "note": "این فقط برنامه است؛ اجرا جداگانه و با تأیید کاربر.",
    }
