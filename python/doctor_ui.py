"""
doctor_ui.py — صفحه Doctor / عیب‌یابی
جدا از app_hub (Orchestrator)
Team: توسعه نو
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

try:
    import customtkinter as ctk
    _HAS_CTK = True
except Exception:
    ctk = None  # type: ignore
    _HAS_CTK = False

try:
    from tkinter import messagebox, filedialog
except Exception:
    messagebox = None  # type: ignore
    filedialog = None  # type: ignore

from agent_tools import execute_tool
try:
    from doctor import run_doctor
except Exception:
    run_doctor = None  # type: ignore


# Bound by app_hub
UI: dict = {"card": "#151c2c", "panel": "#0b1220", "accent": "#a3e635", "muted": "#9ca3af", "border": "#1f2937", "danger": "#ef4444", "nav_active": "#1a2332", "nav_hover": "#1e293b"}
ui_font = None


def bind_ui(ui_dict: dict, font_fn) -> None:
    global UI, ui_font
    UI = ui_dict
    ui_font = font_fn


class DoctorUIMixin:
    def _build_doctor_page(self):
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["doctor"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(fr, text="تشخیص محیط", font=ui_font(18, "bold")).grid(row=0, column=0, sticky="w")
        self.doctor_box = ctk.CTkTextbox(fr)
        self.doctor_box.grid(row=1, column=0, sticky="nsew", pady=8)
        btnrow = ctk.CTkFrame(fr, fg_color="transparent")
        btnrow.grid(row=2, column=0, sticky="ew", pady=4)
        ctk.CTkButton(btnrow, text="اجرای دوباره Doctor", command=self._run_doctor_ui).pack(side="right", padx=4)
        ctk.CTkButton(btnrow, text="مرکز سلامت", command=self._run_health_center).pack(side="right", padx=4)
        ctk.CTkButton(btnrow, text="SHA فایل‌های حیاتی", command=self._run_integrity_hashes).pack(side="right", padx=4)
        ctk.CTkButton(btnrow, text="پروفایل auto سخت‌افزار", command=self._show_auto_profile).pack(side="right", padx=4)


    def _run_doctor_ui(self):
        self.doctor_box.delete("1.0", "end")
        self.doctor_box.insert("end", "در حال بررسی…\n")

        def work():
            try:
                from doctor import run_doctor, model_wizard
                res = run_doctor()
                wiz = model_wizard()
            except Exception as e:
                res = {"summary_fa": str(e), "findings": []}
                wiz = {}
            self.after(0, lambda: self._fill_doctor(res, wiz))

        threading.Thread(target=work, daemon=True).start()


    def _fill_doctor(self, res: dict, wiz: dict):
        self.doctor_box.delete("1.0", "end")
        self.doctor_box.insert("end", (res.get("summary_fa") or "") + "\n\n")
        for f in res.get("findings") or []:
            self.doctor_box.insert("end", f"[{f.get('level')}] {f.get('msg')}\n")
            if f.get("fix"):
                self.doctor_box.insert("end", f"   → {f['fix']}\n")
        if wiz:
            self.doctor_box.insert("end", "\n--- ویزارد مدل ---\n")
            for s in wiz.get("steps_fa") or []:
                self.doctor_box.insert("end", s + "\n")



    def _run_health_center(self):
        try:
            from health_center import health_report
            import json
            from tkinter import messagebox
            rep = health_report()
            messagebox.showinfo("سلامت سیستم", json.dumps(rep, ensure_ascii=False, indent=2, default=str)[:3500])
        except Exception as e:
            try:
                from tkinter import messagebox
                messagebox.showerror("سلامت", str(e))
            except Exception:
                pass


    def _run_integrity_hashes(self):
        try:
            from config_loader import ROOT
            import hashlib
            critical = [
                ROOT / "scripts" / "python" / "app_hub.py",
                ROOT / "scripts" / "python" / "engine.py",
                ROOT / "version.json",
                ROOT / "RUN_GUI.bat",
            ]
            lines = ["SHA256 فایل‌های حیاتی:", ""]
            for p in critical:
                if not p.is_file():
                    lines.append(f"MISSING  {p}")
                    continue
                h = hashlib.sha256(p.read_bytes()).hexdigest()
                lines.append(f"{h[:16]}…  {p.name}")
            text = "\n".join(lines)
            box = getattr(self, "doctor_out", None) or getattr(self, "doc_out", None)
            if box is not None:
                try:
                    box.delete("1.0", "end")
                    box.insert("1.0", text)
                except Exception:
                    pass
            try:
                self.set_status("SHA محاسبه شد")
            except Exception:
                pass
            if messagebox:
                messagebox.showinfo("Integrity", text[:500])
        except Exception as e:
            if messagebox:
                messagebox.showerror("Integrity", str(e))

    def _show_auto_profile(self):
        try:
            from hardware_detect import optimize_for_model, detect_hardware
            hw = detect_hardware() if callable(detect_hardware) else {}
            try:
                opt = optimize_for_model(model_size_bytes=2_000_000_000, prefer_gpu=True)
            except TypeError:
                opt = optimize_for_model()
            import json
            text = json.dumps({"hardware": hw, "profile": opt}, ensure_ascii=False, indent=2)
            box = getattr(self, "doctor_out", None) or getattr(self, "doc_out", None)
            if box is not None:
                try:
                    box.delete("1.0", "end")
                    box.insert("1.0", text)
                except Exception:
                    pass
            try:
                self.set_status("پروفایل سخت‌افزار")
            except Exception:
                pass
            if messagebox:
                messagebox.showinfo("Auto profile", text[:800])
        except Exception as e:
            if messagebox:
                messagebox.showerror("Auto profile", str(e))
