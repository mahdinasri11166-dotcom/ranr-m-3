# -*- coding: utf-8 -*-
"""First-run wizard: language, models path, GPU check, tools tip."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from config_loader import ROOT


def wizard_needed() -> bool:
    return not (ROOT / "profiles" / "first_run_done.flag").is_file()


def mark_done() -> None:
    p = ROOT / "profiles"
    p.mkdir(parents=True, exist_ok=True)
    (p / "first_run_done.flag").write_text("ok\n", encoding="utf-8")


def run_wizard(parent=None) -> dict[str, Any]:
    try:
        import customtkinter as ctk
    except Exception as e:
        mark_done()
        return {"ok": False, "error": str(e)}

    result: dict[str, Any] = {"ok": True, "steps": []}
    win = ctk.CTkToplevel(parent) if parent is not None else ctk.CTk()
    win.title("اولین اجرا — Elf Ranr")
    win.geometry("560x520")
    try:
        win.grab_set()
    except Exception:
        pass

    ctk.CTkLabel(win, text="راه‌اندازی اولیه (ویندوز ۱۰/۱۱)", font=ctk.CTkFont(size=16, weight="bold")).pack(pady=10)

    # language
    row1 = ctk.CTkFrame(win, fg_color="transparent")
    row1.pack(fill="x", padx=16, pady=4)
    ctk.CTkLabel(row1, text="زبان رابط:").pack(side="right", padx=8)
    lang = ctk.CTkOptionMenu(row1, values=["fa", "en"])
    lang.set("fa")
    lang.pack(side="right")

    # models path info
    models = ROOT / "models"
    models.mkdir(parents=True, exist_ok=True)
    ctk.CTkLabel(win, text=f"مسیر مدل‌ها: {models}", wraplength=500).pack(anchor="e", padx=16, pady=4)

    info = ctk.CTkTextbox(win, height=200)
    info.pack(fill="both", expand=True, padx=16, pady=8)
    lines = [
        "۱) فایل .gguf را در پوشه models بگذارید.",
        "۲) از صفحه مدل‌ها Load کنید یا پروفایل fast/balanced/quality را بزنید.",
        "۳) Toolbox بدون مدل هم کار می‌کند.",
        "۴) برای ابزارهای شبکه، در صورت نیاز Docker Desktop نصب کنید.",
    ]
    # GPU
    try:
        from hardware_detect import detect_hardware
        hw = detect_hardware()
        lines.append(f"۵) سخت‌افزار: RAM≈{hw.get('ram_gb')}GB GPU={hw.get('gpu_name') or hw.get('gpus') or '—'}")
        result["steps"].append({"gpu": hw})
    except Exception as e:
        lines.append(f"۵) تشخیص GPU: {e}")
    # tools
    try:
        from tools_bootstrap import scan_tools
        sc = scan_tools(force=True)
        lines.append(f"۶) ابزار auto موجود: {sum(1 for v in (sc.get('tools') or {}).values() if v.get('available'))}")
    except Exception:
        pass
    info.insert("1.0", "\n".join(lines))

    def _finish():
        try:
            from theme_prefs import save_prefs
            save_prefs()  # ensure prefs file
        except Exception:
            pass
        (ROOT / "profiles").mkdir(parents=True, exist_ok=True)
        (ROOT / "profiles" / "ui_lang.txt").write_text(lang.get() + "\n", encoding="utf-8")
        mark_done()
        result["lang"] = lang.get()
        try:
            win.destroy()
        except Exception:
            pass

    ctk.CTkButton(win, text="شروع", command=_finish).pack(pady=12)
    if parent is None:
        try:
            win.mainloop()
        except Exception:
            pass
    return result
