# -*- coding: utf-8 -*-
"""Tool hub dialogs and maintenance actions — all buttons must work."""
from __future__ import annotations

import json

try:
    from tkinter import messagebox
except Exception:
    messagebox = None  # type: ignore

try:
    from ui_tool_bridge import run_ui_tool as execute_tool
except Exception:
    def execute_tool(name, arguments=None):  # type: ignore
        return {"ok": False, "error": "agent_tools unavailable"}


class ToolsDialogsMixin:

    def _show_search_cache(self):
        try:
            stats = execute_tool("search_cache_stats", {})
            listing = execute_tool("search_cache_list", {"limit": 15})
            msg = json.dumps({"stats": stats, "recent": listing}, ensure_ascii=False, indent=2)[:3200]
            if messagebox and messagebox.askyesno("کش جستجو", msg + "\n\nپاک کردن کل کش؟"):
                res = execute_tool("search_cache_clear", {"only_expired": False})
                messagebox.showinfo("کش", json.dumps(res, ensure_ascii=False, indent=2)[:2000])
        except Exception as e:
            if messagebox:
                messagebox.showerror("کش جستجو", str(e))

    def _show_browser_cache(self):
        try:
            stats = execute_tool("browser_cache_scan", {})
            msg = json.dumps(stats, ensure_ascii=False, indent=2)[:3000]
            if messagebox and messagebox.askyesno("کش مرورگر", msg + "\n\nپاک کردن کش همه مرورگرها؟\n(مرورگر را ببندید)"):
                res = execute_tool("browser_cache_clear", {"browser": "all", "confirm": True})
                messagebox.showinfo("کش مرورگر", json.dumps(res, ensure_ascii=False, indent=2)[:2500])
        except Exception as e:
            if messagebox:
                messagebox.showerror("کش مرورگر", str(e))

    def _show_auto_learn(self):
        try:
            stats = execute_tool("auto_learn_dataset_stats", {})
            queue = execute_tool("auto_learn_list_queue", {})
            hint = execute_tool("auto_learn_finetune_hint", {})
            msg = json.dumps({"stats": stats, "queue": queue, "hint": hint}, ensure_ascii=False, indent=2)[:3200]
            if messagebox and messagebox.askyesno("یادگیری خودکار", msg + "\n\nاجرای صف یادگیری (تا ۳ موضوع)؟"):
                res = execute_tool("auto_learn_run_queue", {"max_jobs": 3})
                messagebox.showinfo("یادگیری", json.dumps(res, ensure_ascii=False, indent=2)[:2500])
        except Exception as e:
            if messagebox:
                messagebox.showerror("یادگیری", str(e))

    def _show_finetune(self):
        """Weight growth + LoRA control panel."""
        try:
            import customtkinter as ctk
        except Exception:
            ctk = None
        try:
            from weight_grow import status as wg_status, grow_topic_full, prepare_lora
            st = wg_status()
        except Exception as e:
            if messagebox:
                messagebox.showerror("وزن مدل", str(e))
            return

        if ctk is None:
            if messagebox:
                messagebox.showinfo("وزن مدل", json.dumps(st, ensure_ascii=False, indent=2)[:3000])
            return

        win = ctk.CTkToplevel(self)
        win.title("رشد وزن / تخصص مدل")
        win.geometry("640x520")
        try:
            win.lift()
        except Exception:
            pass

        ctk.CTkLabel(win, text="رشد وزن عصبی (تخصص‌سازی)", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="e", padx=16, pady=(14, 4))
        ctk.CTkLabel(
            win,
            text="وزن باینری GGUF دستی عوض نمی‌شود — دانش جمع می‌شود → LoRA → GGUF جدید",
            text_color="#94a3b8",
        ).pack(anchor="e", padx=16)

        info = ctk.CTkTextbox(win, height=120)
        info.pack(fill="x", padx=16, pady=8)
        info.insert("1.0", json.dumps(st, ensure_ascii=False, indent=2)[:2500])

        row = ctk.CTkFrame(win, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=6)
        ctk.CTkLabel(row, text="موضوع تخصص").pack(side="right", padx=6)
        topic = ctk.CTkEntry(row, width=320, placeholder_text="مثلاً امنیت شبکه / پایتون / پزشکی")
        topic.pack(side="right", padx=4)

        out = ctk.CTkTextbox(win, height=160)
        out.pack(fill="both", expand=True, padx=16, pady=8)

        def _run(fn):
            out.delete("1.0", "end")
            out.insert("1.0", "… در حال اجرا\n")
            try:
                r = fn()
                out.delete("1.0", "end")
                out.insert("1.0", json.dumps(r, ensure_ascii=False, indent=2)[:5000])
                # refresh status
                try:
                    info.delete("1.0", "end")
                    info.insert("1.0", json.dumps(wg_status(), ensure_ascii=False, indent=2)[:2500])
                except Exception:
                    pass
            except Exception as e:
                out.insert("end", str(e))

        bar = ctk.CTkFrame(win, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=(0, 12))
        ctk.CTkButton(
            bar, text="یادگیری کامل موضوع",
            command=lambda: _run(lambda: grow_topic_full(topic.get().strip())),
            fg_color="#a3e635", text_color="#052e16",
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            bar, text="فقط وب",
            command=lambda: _run(lambda: __import__("weight_grow", fromlist=["grow_from_search"]).grow_from_search(topic.get().strip())),
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            bar, text="یوتیوب",
            command=lambda: _run(lambda: __import__("weight_grow", fromlist=["grow_from_youtube"]).grow_from_youtube(topic.get().strip())),
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            bar, text="کتاب‌ها",
            command=lambda: _run(lambda: __import__("weight_grow", fromlist=["grow_from_books"]).grow_from_books(topic.get().strip())),
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            bar, text="آماده‌سازی LoRA",
            command=lambda: _run(lambda: prepare_lora(out_name="elf-specialist-lora")),
            fg_color="#38bdf8", text_color="#0c4a6e",
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            bar, text="خروجی Alpaca",
            command=lambda: _run(lambda: __import__("weight_grow", fromlist=["export_dataset"]).export_dataset("alpaca")),
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            bar, text="تازه‌سازی وضعیت",
            command=lambda: _run(lambda: wg_status()),
        ).pack(side="right", padx=4)


    def _show_audit(self):
        import time as _t
        try:
            res = execute_tool("audit_list", {"limit": 40})
            items = res.get("items") or []
            lines = []
            for it in items[:40]:
                ts = it.get("ts")
                try:
                    tstr = _t.strftime("%H:%M:%S", _t.localtime(float(ts)))
                except Exception:
                    tstr = "?"
                lines.append(f"{tstr}  {it.get('tool')}  ok={it.get('ok')}  err={it.get('error') or '-'}")
            if messagebox:
                messagebox.showinfo("Audit", ("\n".join(lines) if lines else "خالی")[:2500])
        except Exception as e:
            if messagebox:
                messagebox.showerror("Audit", str(e))

    def _check_update(self):
        try:
            res = execute_tool("update_check", {})
            if messagebox:
                messagebox.showinfo("به‌روزرسانی", json.dumps(res, ensure_ascii=False, indent=2)[:1500])
        except Exception as e:
            if messagebox:
                messagebox.showerror("به‌روزرسانی", str(e))

    def _download_update(self):
        if not messagebox or not messagebox.askyesno("به‌روزرسانی", "دانلود آخرین Setup/zip از GitHub Releases؟"):
            return
        try:
            from update_check import download_latest_asset
            res = download_latest_asset()
        except Exception as e:
            res = {"ok": False, "error": str(e)}
        if messagebox:
            messagebox.showinfo("دانلود", json.dumps(res, ensure_ascii=False, indent=2)[:1500])

    def _restore_backup(self):
        try:
            res = execute_tool("backup_restore", {})
            if messagebox:
                messagebox.showinfo("بازیابی", json.dumps(res, ensure_ascii=False, indent=2)[:1500])
            try:
                self._refresh_sessions_ui()
            except Exception:
                pass
        except Exception as e:
            if messagebox:
                messagebox.showerror("بازیابی", str(e))


def bind_ui(ui_dict: dict, font_fn) -> None:
    """Tools dialogs use execute_tool only — hook for theme parity."""
    return
