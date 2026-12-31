# -*- coding: utf-8 -*-
"""Chat phrases to use after installing a tool."""
from __future__ import annotations

HINTS = {
    "ffuf": "در چت: با ffuf این URL را فاز کن — https://target/FUZZ",
    "nuclei": "در چت: nuclei برای https://target",
    "nmap": "در چت: با nmap پورت‌های 192.168.1.1 را اسکن کن",
    "sqlmap": "در چت: sqlmap روی این URL (فقط Lab Mode)",
    "subfinder": "در چت: subfinder برای example.com",
    "httpx": "در چت: httpx روی https://example.com",
    "gobuster": "در چت: gobuster dir برای https://target",
    "apktool": "در چت: apktool d روی مسیر APK",
    "jadx": "در چت: jadx این apk را دی‌کامپایل کن",
    "frida": "در چت: frida --version / لیست پروسه‌ها",
    "amass": "در چت: amass enum برای example.com",
}

def chat_hint_for(tool_id: str) -> str:
    return HINTS.get(tool_id) or f"در چت نام ابزار «{tool_id}» و هدف را بنویسید. ابزارهای تهاجمی نیاز به Lab Mode دارند."
