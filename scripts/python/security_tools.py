"""
security_tools.py — UI امنیت / toolbox / redteam (جدا از Hub)
Team:  · 
"""
from __future__ import annotations

import json
import threading
from datetime import datetime
import webbrowser
from pathlib import Path
from typing import Any

try:
    import customtkinter as ctk
    _HAS_CTK = True
except Exception:
    ctk = None  # type: ignore
    _HAS_CTK = False

try:
    from tkinter import messagebox
except Exception:
    messagebox = None  # type: ignore

from ui_tool_bridge import run_ui_tool
from config_loader import ROOT

# Filled by app_hub.bind via bind_ui()
UI: dict = {}
ui_font = None



class ApprovalDialog(ctk.CTkToplevel if _HAS_CTK else object):
    def __init__(self, master, tool_name: str, arguments: dict, require_yes: bool = True):
        super().__init__(master)
        self.result = False
        self.title("تأیید ابزار")
        self.geometry("480x320")
        self.transient(master)
        self.grab_set()
        ctk.CTkLabel(self, text=f"اجرای ابزار: {tool_name}", font=ui_font(16, "bold")).pack(pady=10)
        box = ctk.CTkTextbox(self, height=160)
        box.pack(fill="both", expand=True, padx=12, pady=6)
        box.insert("1.0", json.dumps(arguments, ensure_ascii=False, indent=2))
        box.configure(state="disabled")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=10)
        ctk.CTkButton(row, text="رد", fg_color="#555", command=self._no).pack(side="left", padx=8)
        ctk.CTkButton(row, text="تأیید", fg_color=UI["accent"], command=self._ok).pack(side="left", padx=8)

    def _ok(self):
        self.result = True
        self.destroy()

    def _no(self):
        self.result = False
        self.destroy()







class SecurityToolsMixin:
    """Toolbox پیشرفته: لینک دانلود، نصب، راهنما، فیلتر گروه، لاگ نصب، وضعیت پیشرفته."""

    # ---------- صفحه نصب ابزار (پیشرفته) ----------
    def _build_toolbox_page(self):
        """صفحه Toolbox با UI مدرن: آمار، چیپ فیلتر، کارت، لاگ، نوار پیشرفت."""
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["toolbox"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(4, weight=1)

        head = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=16, border_width=1, border_color=UI.get("border_soft", UI["border"]))
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        head.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(head, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 4))
        ctk.CTkLabel(top, text="🧰  Toolbox — نصب و مدیریت ابزار", font=ui_font(20, "bold")).pack(side="left")
        ctk.CTkLabel(top, text="دانلود · نصب · لینک · راهنما", text_color=UI["muted"], font=ui_font(11)).pack(side="left", padx=10)

        bar = ctk.CTkFrame(head, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", padx=12, pady=(4, 12))

        def _tb(text, cmd, *, accent=False, color=None, width=100):
            kw = dict(width=width, height=32, command=cmd, font=ui_font(12), corner_radius=8)
            if accent:
                kw.update(fg_color=UI["accent"], text_color="#0a0a0a", hover_color="#c8f04a")
            elif color:
                kw.update(fg_color=color)
            else:
                kw.update(fg_color=UI["panel"], hover_color=UI.get("card_hover", "#1e293b"))
            return ctk.CTkButton(bar, text=text, **kw)

        _tb("🛠 مرکز ابزار", lambda: self.show_page("tools"), width=100).pack(side="right", padx=3)
        _tb("🔄 تازه‌سازی", self._toolbox_refresh, width=100).pack(side="right", padx=3)
        _tb("✓ پیش‌نیاز", self._toolbox_check_prereqs, width=90).pack(side="right", padx=3)
        _tb("⚡ نصب پیشنهادی", self._toolbox_install_recommended, accent=True, width=120).pack(side="right", padx=3)
        _tb("📦 همهٔ خودکار", self._auto_install_scanners, color="#14532d", width=110).pack(side="right", padx=3)
        _tb("📊 وضعیت", self._show_extended_security_status, color="#1e3a5f", width=90).pack(side="right", padx=3)
        _tb("💾 خروجی JSON", self._toolbox_export_status, color="#0f766e", width=105).pack(side="right", padx=3)
        _tb("📁 tools", self._toolbox_open_tools_root, width=80).pack(side="right", padx=3)
        _tb("📱 موبایل", self._toolbox_bootstrap_mobile, color="#3b0764", width=85).pack(side="right", padx=3)

        stats = ctk.CTkFrame(fr, fg_color=UI.get("panel2", UI["panel"]), corner_radius=12)
        stats.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for i in range(4):
            stats.grid_columnconfigure(i, weight=1)

        def _cell(col, title):
            c = ctk.CTkFrame(stats, fg_color="transparent")
            c.grid(row=0, column=col, sticky="ew", padx=10, pady=10)
            ctk.CTkLabel(c, text=title, text_color=UI["muted"], font=ui_font(10)).pack(anchor="w")
            lbl = ctk.CTkLabel(c, text="—", font=ui_font(18, "bold"))
            lbl.pack(anchor="w")
            return lbl

        self._stat_installed = _cell(0, "✓ نصب‌شده")
        self._stat_total = _cell(1, "کاتالوگ")
        self._stat_shown = _cell(2, "نمایش")
        hint_fr = ctk.CTkFrame(stats, fg_color="transparent")
        hint_fr.grid(row=0, column=3, sticky="e", padx=10, pady=10)
        self._stat_hint = ctk.CTkLabel(hint_fr, text="", text_color="#fbbf24", font=ui_font(11), anchor="e", justify="right")
        self._stat_hint.pack(anchor="e")

        self.toolbox_progress = ctk.CTkProgressBar(fr, height=5, corner_radius=3, progress_color=UI["accent"])
        self.toolbox_progress.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        self.toolbox_progress.set(0)
        try:
            self.toolbox_progress.grid_remove()
        except Exception:
            pass

        filt = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=12)
        filt.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        filt.grid_columnconfigure(1, weight=1)
        # col0 chips · col1 search · col2 sort

        self._toolbox_group = ctk.StringVar(value="all")
        groups = [
            ("all", "همه"), ("scanner", "اسکنر"), ("mobile", "موبایل"), ("fuzzer", "فازی"),
            ("re", "ریورس"), ("lab", "آزمایشگاه"), ("missing", "نصب‌نشده"), ("installed", "نصب‌شده"),
        ]
        chip_fr = ctk.CTkFrame(filt, fg_color="transparent")
        chip_fr.grid(row=0, column=0, sticky="w", padx=8, pady=8)
        self._toolbox_chips = {}
        for gid, glabel in groups:
            b = ctk.CTkButton(
                chip_fr, text=glabel, width=70, height=28, font=ui_font(11), corner_radius=14,
                fg_color=UI["accent"] if gid == "all" else UI["panel"],
                text_color="#0a0a0a" if gid == "all" else ("gray90", "gray10"),
                hover_color=UI.get("card_hover", "#1e293b"),
                command=lambda g=gid: self._toolbox_set_group(g),
            )
            b.pack(side="left", padx=2)
            self._toolbox_chips[gid] = b

        self.toolbox_filter = ctk.CTkEntry(
            filt, height=32, placeholder_text="🔍  جستجو: apktool, nuclei, sliver, cdk…",
            font=ui_font(12), corner_radius=8,
        )
        self.toolbox_filter.grid(row=0, column=1, sticky="ew", padx=(4, 6), pady=8)
        self.toolbox_filter.bind("<KeyRelease>", lambda e: self._toolbox_schedule_refresh())
        self.toolbox_filter.bind("<Return>", lambda e: self._toolbox_refresh())
        self._toolbox_sort = ctk.StringVar(value="status")
        self.toolbox_sort_menu = ctk.CTkOptionMenu(
            filt,
            values=["status", "name", "group"],
            variable=self._toolbox_sort,
            width=100, height=32, font=ui_font(11),
            command=lambda _=None: self._toolbox_refresh(),
        )
        self.toolbox_sort_menu.grid(row=0, column=2, padx=(0, 10), pady=8)

        body = ctk.CTkFrame(fr, fg_color="transparent")
        body.grid(row=4, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.toolbox_list = ctk.CTkScrollableFrame(body, fg_color="transparent", corner_radius=8)
        self.toolbox_list.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        side = ctk.CTkFrame(body, fg_color=UI["card"], corner_radius=14, border_width=1, border_color=UI.get("border_soft", UI["border"]))
        side.grid(row=0, column=1, sticky="nsew")
        side.grid_rowconfigure(1, weight=1)

        log_hdr = ctk.CTkFrame(side, fg_color="transparent")
        log_hdr.grid(row=0, column=0, sticky="ew", padx=8, pady=(10, 2))
        ctk.CTkLabel(log_hdr, text="📋  لاگ عملیات", font=ui_font(13, "bold")).pack(side="left", padx=4)
        ctk.CTkButton(log_hdr, text="پاک", width=48, height=24, font=ui_font(10), fg_color=UI["panel"],
                      command=self._toolbox_clear_log).pack(side="right", padx=4)
        ctk.CTkButton(log_hdr, text="تاریخچه", width=64, height=24, font=ui_font(10), fg_color=UI["panel"],
                      command=self._toolbox_show_history).pack(side="right", padx=2)
        self.toolbox_log = ctk.CTkTextbox(side, font=ui_font(11), wrap="word", corner_radius=8, fg_color=UI.get("panel2", UI["panel"]))
        self.toolbox_log.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)
        self.toolbox_log.insert(
            "1.0",
            "آماده.\n"
            "• جستجو / فیلتر گروه\n"
            "• نصب پیشنهادی یا نصب تکی\n"
            "• دانلود دستی → کپی در tools\\<id>\\\n"
            "• بعد از نصب: دکمه ▶ اجرا روی کارت\n"
            "• جزئیات = توضیح + نمونه + لینک\n",
        )
        self.toolbox_log.configure(state="disabled")

        tips = ctk.CTkFrame(side, fg_color=UI.get("panel2", UI["panel"]), corner_radius=10)
        tips.grid(row=2, column=0, sticky="ew", padx=10, pady=(6, 12))
        ctk.CTkLabel(tips, text="💡 راهنما", font=ui_font(12, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        ctk.CTkLabel(
            tips,
            text="لینک آبی = دانلود رسمی\nنصب = تلاش خودکار یا دستی\nاستفاده = نمونه دستور چت\nفقط آزمایشگاه / دارایی خودتان",
            font=ui_font(10), text_color=UI["muted"], justify="left", anchor="w",
        ).pack(anchor="w", padx=10, pady=(0, 8))

        self.toolbox_status = ctk.CTkLabel(fr, text="", text_color=UI["muted"], font=ui_font(11))
        self.toolbox_status.grid(row=5, column=0, sticky="w", pady=(4, 0))
        self._toolbox_installing = False
        self._toolbox_history = []
        try:
            fr.bind("<F5>", lambda e: self._toolbox_refresh(force=True))
            self.toolbox_filter.bind("<F5>", lambda e: self._toolbox_refresh(force=True))
        except Exception:
            pass
        try:
            def _esc(_e=None):
                try:
                    self.toolbox_filter.delete(0, "end")
                    self._toolbox_set_group("all")
                except Exception:
                    self._toolbox_refresh(force=False)
            fr.bind("<Escape>", _esc)
            self.toolbox_filter.bind("<Escape>", _esc)
        except Exception:
            pass
        self.after(150, lambda: self._toolbox_refresh(force=True))



    # ---------- helpers ----------
    def _toolbox_log_msg(self, msg: str):
        try:
            self.toolbox_log.configure(state="normal")
            ts = datetime.now().strftime("%H:%M:%S")
            self.toolbox_log.insert("end", f"[{ts}] {msg}\n")
            self.toolbox_log.see("end")
            self.toolbox_log.configure(state="disabled")
        except Exception:
            pass


    def _toolbox_schedule_refresh(self):
        """جستجوی با تأخیر — رفرش‌های قدیمی لغو می‌شوند."""
        try:
            job = getattr(self, "_toolbox_refresh_job", None)
            if job is not None:
                self.after_cancel(job)
        except Exception:
            pass
        try:
            self._toolbox_render_gen = int(getattr(self, "_toolbox_render_gen", 0)) + 1
        except Exception:
            self._toolbox_render_gen = 1
        for job in list(getattr(self, "_toolbox_batch_jobs", []) or []):
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._toolbox_batch_jobs = []
        try:
            self._toolbox_refresh_job = self.after(400, lambda: self._toolbox_refresh(force=False))
        except Exception:
            self._toolbox_refresh(force=False)

    def _toolbox_clear_log(self):
        try:
            self.toolbox_log.configure(state="normal")
            self.toolbox_log.delete("1.0", "end")
            self.toolbox_log.insert("1.0", "لاگ پاک شد.\n")
            self.toolbox_log.configure(state="disabled")
        except Exception:
            pass

    def _toolbox_show_history(self):
        hist = list(getattr(self, "_toolbox_history", []) or [])
        if not hist:
            messagebox.showinfo("تاریخچه", "هنوز نصبی ثبت نشده است.")
            return
        lines = []
        for h in hist[-30:]:
            mark = "✓" if h.get("ok") else "·"
            lines.append(f"{mark}  {h.get('ts', '?')}  {h.get('id', '?')}")
        messagebox.showinfo("تاریخچه نصب", "\n".join(reversed(lines))[:3500])

    def _toolbox_get_catalog_cached(self, force: bool = False):
        """کش ۱۵ثانیه‌ای کاتالوگ + ایندکس جستجو + شمارنده‌ها."""
        import time
        now = time.time()
        cache = getattr(self, "_toolbox_catalog_cache", None)
        if (not force) and cache and (now - cache[0]) < 15.0:
            return list(cache[1])
        rows = self._toolbox_catalog()
        for r in rows:
            r["_q"] = " ".join([
                str(r.get("title") or ""),
                str(r.get("id") or ""),
                str(r.get("desc") or ""),
                str(r.get("group") or ""),
                str(r.get("manual") or ""),
            ]).lower()
        counts = {"all": len(rows), "missing": 0, "installed": 0}
        for r in rows:
            counts["installed" if r.get("available") else "missing"] += 1
            g = r.get("group") or "lab"
            counts[g] = counts.get(g, 0) + 1
        self._toolbox_counts_cache = counts
        self._toolbox_catalog_cache = (now, list(rows))
        return list(rows)


    def _toolbox_set_group(self, gid: str):
        self._toolbox_group.set(gid)
        for k, b in (getattr(self, "_toolbox_chips", {}) or {}).items():
            if k == gid:
                b.configure(fg_color=UI["accent"], text_color="#0a0a0a")
            else:
                b.configure(fg_color=UI["panel"], text_color=("gray90", "gray10"))
        self._toolbox_refresh(force=False)

    def _toolbox_open_tools_root(self):
        try:
            d = ROOT / "tools"
            d.mkdir(parents=True, exist_ok=True)
            self._toolbox_open_path(str(d))
            self._toolbox_log_msg(f"باز شد: {d}")
        except Exception as e:
            messagebox.showerror("tools", str(e))

    def _toolbox_bootstrap_mobile(self):
        if not messagebox.askyesno(
            "Bootstrap موبایل",
            "نصب frida-tools + راهنمای apktool/jadx؟\n(نیاز به تأیید و اینترنت)",
        ):
            return
        self._toolbox_log_msg("شروع bootstrap_mobile_tools…")
        self.set_status("bootstrap موبایل…")

        def work():
            try:
                res = run_ui_tool("bootstrap_mobile_tools", {"confirm": True})
            except Exception as e:
                res = {"ok": False, "error": str(e)}

            def done():
                self._toolbox_log_msg(json.dumps(res, ensure_ascii=False)[:500])
                messagebox.showinfo("Bootstrap موبایل", json.dumps(res, ensure_ascii=False, indent=2)[:2500])
                self._toolbox_refresh()
                self.set_status("bootstrap موبایل تمام شد")
            self.after(0, done)

        threading.Thread(target=work, daemon=True).start()

    def _toolbox_catalog(self) -> list[dict]:
        rows: list[dict] = []
        have_ids: set[str] = set()

        try:
            scan = run_ui_tool("tools_scan", {}) or {}
            tools = scan.get("tools") or {}
            for tid, info in tools.items():
                dl = info.get("download")
                if isinstance(dl, dict):
                    dl = dl.get("download") or dl.get("manual") or ""
                rows.append({
                    "id": tid,
                    "title": info.get("title") or tid,
                    "available": bool(info.get("available")),
                    "path": info.get("path"),
                    "auto": bool(info.get("auto")),
                    "download": dl or info.get("manual") or "",
                    "manual": info.get("manual") or "",
                    "group": "scanner",
                    "desc": info.get("desc") or info.get("manual") or "",
                })
                have_ids.add(tid)
        except Exception as e:
            rows.append({
                "id": "_err", "title": f"خطای scan: {e}", "available": False,
                "auto": False, "group": "error", "desc": str(e), "download": "",
            })

        lab = [
            # --- scanner / web ---
            ("ffuf", "ffuf", "https://github.com/ffuf/ffuf/releases", "فازر وب سریع — مسیر/پارامتر با wordlist؛ از UI اجرا کنید", "scanner", True),
            ("nuclei", "Nuclei", "https://github.com/projectdiscovery/nuclei/releases", "اسکنر آسیب‌پذیری با هزاران تمپلیت — نصب خودکار + اجرا از UI", "scanner", True),
            ("amass", "Amass", "https://github.com/owasp-amass/amass/releases", "جمع‌آوری ساب‌دامین و نقشه سطح حمله", "scanner", True),
            ("subfinder", "Subfinder", "https://github.com/projectdiscovery/subfinder/releases", "کشف ساب‌دامین غیرفعال و سریع", "scanner", True),
            ("httpx", "httpx", "https://github.com/projectdiscovery/httpx/releases", "پروب HTTP — عنوان، کد وضعیت، تکنولوژی", "scanner", True),
            ("nmap", "Nmap", "https://nmap.org/download.html", "اسکن پورت و سرویس (نصب دستی از سایت رسمی)", "scanner", False),
            ("sqlmap", "SQLMap", "https://github.com/sqlmapproject/sqlmap", "تست تزریق SQL خودکار — فقط روی اهداف مجاز", "scanner", True),
            ("nikto", "Nikto", "https://github.com/sullo/nikto", "اسکنر قدیمی ولی مفید وب‌سرور", "scanner", True),
            ("gobuster", "Gobuster", "https://github.com/OJ/gobuster/releases", "بروت‌فورس مسیر، DNS و vhost", "scanner", True),
            ("dirsearch", "Dirsearch", "https://github.com/maurosoria/dirsearch", "کشف مسیر وب با wordlist (پایتون)", "scanner", False),
            ("feroxbuster", "Feroxbuster", "https://github.com/epi052/feroxbuster/releases", "کشف محتوای وب بسیار سریع (Rust)", "scanner", True),
            ("arjun", "Arjun", "https://github.com/s0md3v/Arjun", "کشف پارامترهای HTTP", "scanner", False),
            ("kiterunner", "Kiterunner", "https://github.com/assetnote/kiterunner/releases", "کشف API/مسیر با wordlist هوشمند", "scanner", True),
            ("xsstrike", "XSStrike", "https://github.com/s0md3v/XSStrike", "اسکنر XSS پیشرفته", "scanner", False),
            ("xsser", "XSSer", "https://github.com/epsylon/xsser", "فریم‌ورک XSS", "scanner", False),
            ("commix", "Commix", "https://github.com/commixproject/commix", "تست Command Injection", "scanner", False),
            ("sstimap", "SSTImap", "https://github.com/vladko312/SSTImap", "اسکنر SSTI", "scanner", False),
            ("nosqlmap", "NoSQLMap", "https://github.com/codingo/NoSQLMap", "تست NoSQL Injection", "scanner", False),
            ("lfisuite", "LFISuite", "https://github.com/D35m0nd142/LFISuite", "ابزار LFI/RFI", "scanner", False),
            ("wpscan", "WPScan", "https://github.com/wpscanteam/wpscan", "اسکنر وردپرس", "scanner", False),
            ("joomscan", "JoomScan", "https://github.com/OWASP/joomscan", "اسکنر جوملا", "scanner", False),
            ("droopescan", "Droopescan", "https://github.com/droope/droopescan", "اسکنر Drupal و CMS", "scanner", False),
            ("ysoserial", "ysoserial", "https://github.com/frohoff/ysoserial", "payload سریال‌سازی جاوا", "scanner", False),
            ("zap", "OWASP ZAP", "https://www.zaproxy.org/download/", "پروکسی و اسکنر وب رایگان", "scanner", False),
            ("burp", "Burp Suite", "https://portswigger.net/burp/communitydownload", "پروکسی تست وب (Community)", "scanner", False),
            ("acunetix", "Acunetix / Invicti", "https://www.invicti.com/", "اسکنر تجاری وب (لایسنس)", "scanner", False),
            ("postman", "Postman", "https://www.postman.com/downloads/", "تست API", "scanner", False),
            ("insomnia", "Insomnia", "https://insomnia.rest/download", "کلاینت REST/GraphQL", "scanner", False),

            # --- mobile ---
            ("apktool", "Apktool", "https://github.com/iBotPeaches/Apktool/releases", "دی‌کامپایل و ری‌بیلد APK — دکمه اجرا پس از نصب", "mobile", True),
            ("jadx", "JADX", "https://github.com/skylot/jadx/releases", "دی‌کامپایلر جاوا/اندروید به سورس خوانا", "mobile", True),
            ("drozer", "Drozer", "https://github.com/WithSecureLabs/drozer", "تست امنیت اندروید (کنسول)", "mobile", True),
            ("frida", "Frida", "https://github.com/frida/frida/releases", "Hook و ابزار داینامیک — frida-tools", "mobile", True),
            ("mobsf", "MobSF", "https://github.com/MobSF/Mobile-Security-Framework-MobSF", "تحلیل APK", "mobile", False),
            ("mobile_security_mcp", "mobile-security-mcp", "https://github.com/search?q=mobile-security-mcp", "MCP امنیت موبایل", "mobile", False),
            ("nightowl", "NightOwl", "https://github.com/search?q=NightOwl+security", "ابزار تحقیق موبایل/امنیت", "mobile", False),
            ("iospy", "IoSpy", "", "ابزار iOS (دستی)", "mobile", False),
            ("ioattack", "IoAttack", "", "ابزار iOS (دستی)", "mobile", False),
            ("ahmyth", "AhMyth", "https://github.com/AhMyth/AhMyth-Android-RAT", "Android RAT متن‌باز — فقط آزمایشگاه مجاز", "mobile", False),

            # --- fuzzer / binary ---
            ("honggfuzz", "Honggfuzz", "https://github.com/google/honggfuzz", "فازر قدرتمند", "fuzzer", False),
            ("winafl", "WinAFL", "https://github.com/googleprojectzero/winafl", "فازینگ ویندوز", "fuzzer", False),
            ("aflpp", "AFL++", "https://github.com/AFLplusplus/AFLplusplus", "فازینگ Native", "fuzzer", False),
            ("libfuzzer", "libFuzzer", "https://llvm.org/docs/LibFuzzer.html", "Fuzz با clang", "fuzzer", False),
            ("syzkaller", "Syzkaller", "https://github.com/google/syzkaller", "فازینگ کرنل", "fuzzer", False),

            # --- RE / analysis ---
            ("ghidra", "Ghidra", "https://github.com/NationalSecurityAgency/Ghidra/releases", "ریورس‌انجینری NSA", "re", False),
            ("ida", "IDA Free / Pro", "https://hex-rays.com/ida-free/", "دی‌اسمبلر تجاری/رایگان", "re", False),
            ("x64dbg", "x64dbg", "https://github.com/x64dbg/x64dbg/releases", "دیباگر ویندوز", "re", False),
            ("radare2", "Radare2", "https://github.com/radareorg/radare2", "تحلیل باینری CLI", "re", False),
            ("yara", "YARA", "https://github.com/VirusTotal/yara/releases", "شناسایی الگو بدافزار", "re", True),
            ("die", "Detect It Easy", "https://github.com/horsicq/Detect-It-Easy/releases", "تشخیص پکر/کامپایلر", "re", True),
            ("pestudio", "PEStudio", "https://www.winitor.com/", "تحلیل استاتیک PE", "re", False),
            ("cuckoo", "Cuckoo Sandbox", "https://github.com/cuckoosandbox/cuckoo", "سندباکس بدافزار", "re", False),
            ("cape", "CAPEv2", "https://github.com/kevoreilly/CAPEv2", "سندباکس پیشرفته", "re", False),

            # --- container / cloud ---
            ("cdk", "CDK (Container Toolkit)", "https://github.com/cdk-team/CDK/releases", "نفوذ کانتینر — فقط آزمایشگاه", "lab", True),
            ("kubexhunt", "KubeXHunt", "https://github.com/search?q=KubeXHunt", "امنیت Kubernetes (تحقیق)", "lab", False),

            # --- C2 / red team open-source (lab only) ---
            ("metasploit", "Metasploit", "https://www.metasploit.com/download", "فریم‌ورک اکسپلویت", "lab", False),
            ("beef", "BeEF", "https://github.com/beefproject/beef", "Browser Exploitation", "lab", False),
            ("empire", "Empire / Starkiller", "https://github.com/BC-SECURITY/Empire", "C2 مبتنی بر PowerShell — آزمایشگاه", "lab", False),
            ("sliver", "Sliver", "https://github.com/BishopFox/sliver/releases", "C2 متن‌باز مدرن", "lab", True),
            ("havoc", "Havoc", "https://github.com/HavocFramework/Havoc", "C2 متن‌باز", "lab", False),
            ("mythic", "Mythic", "https://github.com/its-a-feature/Mythic", "C2 مشارکتی متن‌باز", "lab", False),
            ("merlin", "Merlin", "https://github.com/Ne0nd0g/merlin/releases", "C2 با HTTP/2", "lab", True),
            ("pupy", "Pupy", "https://github.com/n1nj4sec/pupy", "RAT/C2 چندپلتفرمه متن‌باز — آزمایشگاه", "lab", False),
            ("netexec", "NetExec (nxc)", "https://github.com/Pennyw0rth/NetExec", "تست شبکه و AD", "lab", True),
            ("bloodhound", "BloodHound", "https://github.com/SpecterOps/BloodHound", "تحلیل مسیر حمله AD", "lab", False),
            ("searchsploit", "SearchSploit", "https://gitlab.com/exploit-database/exploitdb", "جستجوی اکسپلویت", "lab", False),
            ("mimikatz", "Mimikatz", "https://github.com/gentilkiwi/mimikatz", "فقط آزمایشگاه مجاز", "lab", False),
            ("ghostpack", "GhostPack", "https://github.com/GhostPack", "Rubeus / Seatbelt", "lab", False),

            # --- payload research (manual only) ---
            ("thefatrat", "TheFatRat", "https://github.com/screetsec/TheFatRat", "سازنده payload — فقط آزمایشگاه مجاز", "lab", False),
            ("veil", "Veil-Evasion", "https://github.com/Veil-Framework/Veil", "پژوهش دور زدن AV — آزمایشگاه", "lab", False),
            ("donut", "Donut", "https://github.com/TheWover/donut/releases", "تبدیل .NET به shellcode", "lab", True),
            ("sharpshooter", "SharpShooter", "https://github.com/mdsecactivebreach/SharpShooter", "payload .NET — آزمایشگاه", "lab", False),
            ("invoke_obfuscation", "Invoke-Obfuscation", "https://github.com/danielbohannon/Invoke-Obfuscation", "ابهام‌سازی PowerShell", "lab", False),

            # --- AI / research names from user list ---
            ("hexstrike_ai", "HexStrike AI", "https://github.com/search?q=HexStrike+AI", "ابزار تحقیق AI-pentest", "lab", False),
            ("pentestmcp", "pentestMCP", "https://github.com/search?q=pentestMCP", "MCP تست نفوذ", "lab", False),
            ("pentest_swarm_ai", "Pentest-Swarm-AI", "https://github.com/search?q=Pentest-Swarm-AI", "swarm AI تست نفوذ", "lab", False),
            ("khopesh", "Khopesh", "https://github.com/search?q=Khopesh+security", "ابزار تحقیق امنیتی", "lab", False),
            ("cepheus", "Cepheus", "https://github.com/search?q=Cepheus+security", "ابزار تحقیق امنیتی", "lab", False),
            ("pwnrm", "pwnrm", "https://github.com/search?q=pwnrm", "ابزار تحقیق", "lab", False),
            ("adpentestai", "AdPentestAI", "https://github.com/search?q=AdPentestAI", "AI تست AD", "lab", False),
            ("php2shell_scanner", "php2shell-scanner", "https://github.com/search?q=php2shell-scanner", "اسکنر webshell PHP", "scanner", False),
            ("yy22ff", "yy22ff", "https://github.com/search?q=yy22ff", "ابزار تحقیق (نام کاربر)", "lab", False),
        ]

        for tid, title, url, desc, group, auto in lab:
            if tid in have_ids:
                for r in rows:
                    if r["id"] == tid:
                        if not r.get("download") and url:
                            r["download"] = url
                        if not r.get("desc"):
                            r["desc"] = desc
                        r["group"] = r.get("group") or group
                        if auto:
                            r["auto"] = True
                        break
                continue
            rows.append({
                "id": tid, "title": title, "available": False, "path": None,
                "auto": auto, "download": url, "manual": desc, "group": group, "desc": desc,
            })

        group_order = {"scanner": 0, "mobile": 1, "fuzzer": 2, "re": 3, "lab": 4, "error": 9}
        rows.sort(key=lambda r: (
            0 if r.get("available") else 1,
            group_order.get(r.get("group") or "", 9),
            (r.get("title") or "").lower(),
        ))
        return rows

    def _toolbox_refresh(self, force: bool = False):
        """رفرش بهینه: کش، جستجوی سبک، رندر دسته‌ای."""
        if not hasattr(self, "toolbox_list"):
            return

        gen = int(getattr(self, "_toolbox_render_gen", 0)) + 1
        self._toolbox_render_gen = gen
        for job in list(getattr(self, "_toolbox_batch_jobs", []) or []):
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._toolbox_batch_jobs = []

        try:
            for w in list(self.toolbox_list.winfo_children()):
                try:
                    w.destroy()
                except Exception:
                    pass
        except Exception:
            pass

        q = ""
        try:
            q = (self.toolbox_filter.get() or "").strip().lower()
        except Exception:
            pass
        group = "all"
        try:
            group = self._toolbox_group.get() or "all"
        except Exception:
            pass

        all_rows = self._toolbox_get_catalog_cached(force=bool(force))
        total = len(all_rows)
        ok_n = sum(1 for r in all_rows if r.get("available"))

        rows = all_rows
        if group == "missing":
            rows = [r for r in rows if not r.get("available")]
        elif group == "installed":
            rows = [r for r in rows if r.get("available")]
        elif group != "all":
            rows = [r for r in rows if (r.get("group") or "") == group]
        if q:
            rows = [r for r in rows if q in (r.get("_q") or "")]

        sort_mode = "status"
        try:
            sort_mode = self._toolbox_sort.get() or "status"
        except Exception:
            pass
        if sort_mode == "name":
            rows.sort(key=lambda r: (r.get("title") or r.get("id") or "").lower())
        elif sort_mode == "group":
            rows.sort(key=lambda r: ((r.get("group") or ""), (r.get("title") or "").lower()))
        else:
            rows.sort(key=lambda r: (0 if r.get("available") else 1, (r.get("title") or "").lower()))

        try:
            counts = getattr(self, "_toolbox_counts_cache", None) or {"all": total}
            labels = {
                "all": "همه", "scanner": "اسکنر", "mobile": "موبایل", "fuzzer": "فازی",
                "re": "ریورس", "lab": "آزمایشگاه", "missing": "نصب‌نشده", "installed": "نصب‌شده",
            }
            prev = getattr(self, "_toolbox_chip_text", {})
            chip_text = {}
            for gid, btn in (getattr(self, "_toolbox_chips", {}) or {}).items():
                base = labels.get(gid, gid)
                n = counts.get(gid, 0)
                text = f"{base} {n}" if n else base
                chip_text[gid] = text
                if prev.get(gid) != text:
                    btn.configure(text=text)
            self._toolbox_chip_text = chip_text
        except Exception:
            pass

        try:
            self._stat_installed.configure(text=str(ok_n), text_color=UI["accent"])
            self._stat_total.configure(text=str(total))
            self._stat_shown.configure(text=str(len(rows)))
            crit = ("ffuf", "nuclei", "apktool", "jadx", "frida", "subfinder", "httpx", "gobuster")
            miss = [r["title"] for r in all_rows if not r.get("available") and r.get("id") in crit]
            if miss:
                self._stat_hint.configure(text="پیشنهادی: " + "، ".join(miss[:5]), text_color="#fbbf24")
            else:
                self._stat_hint.configure(text="ابزارهای کلیدی آماده ✓", text_color=UI["accent"])
        except Exception:
            pass

        try:
            self.toolbox_status.configure(
                text=f"نمایش {len(rows)}/{total} · فیلتر از کش · F5 = اسکن تازه"
            )
        except Exception:
            pass

        if not rows:
            empty = ctk.CTkFrame(self.toolbox_list, fg_color=UI["card"], corner_radius=14)
            empty.pack(fill="x", padx=8, pady=24)
            ctk.CTkLabel(empty, text="نتیجه‌ای نیست", font=ui_font(16, "bold")).pack(pady=(20, 4))
            ctk.CTkLabel(empty, text="فیلتر را عوض کنید", text_color=UI["muted"], font=ui_font(12)).pack(pady=(0, 12))
            ctk.CTkButton(
                empty, text="نمایش همه", width=120, fg_color=UI["accent"], text_color="#0a0a0a",
                command=lambda: self._toolbox_set_group("all"),
            ).pack(pady=(0, 20))
            return

        prefix = []
        if group == "all" and not q:
            crit_ids = ("ffuf", "nuclei", "subfinder", "httpx", "apktool", "jadx", "frida")
            crit_missing = [r for r in all_rows if r.get("id") in crit_ids and not r.get("available")]
            if crit_missing:
                prefix.append(crit_missing)

        self._toolbox_render_rows_batched(rows, prefix, gen, group)

    def _toolbox_render_rows_batched(self, rows, prefix, gen, group):
        group_labels = {
            "scanner": ("اسکنر و وب", "#38bdf8"),
            "mobile": ("موبایل و ریورس", "#c084fc"),
            "fuzzer": ("فازی و باینری", "#fb923c"),
            "re": ("ریورس‌انجینری", "#2dd4bf"),
            "lab": ("آزمایشگاه", "#f472b6"),
            "error": ("خطا", "#f87171"),
        }
        if prefix and gen == getattr(self, "_toolbox_render_gen", 0):
            for crit_missing in prefix:
                ban = ctk.CTkFrame(
                    self.toolbox_list, fg_color="#1c1917", corner_radius=12,
                    border_width=1, border_color="#a3e635",
                )
                ban.pack(fill="x", padx=4, pady=(4, 10))
                ctk.CTkLabel(
                    ban, text="⚡ ابزارهای کلیدی نصب نشده",
                    font=ui_font(13, "bold"), text_color=UI["accent"],
                ).pack(anchor="w", padx=12, pady=(10, 2))
                names = " · ".join((r.get("title") or r.get("id")) for r in crit_missing[:8])
                ctk.CTkLabel(ban, text=names, text_color=UI["muted"], font=ui_font(11)).pack(
                    anchor="w", padx=12, pady=(0, 6)
                )
                ctk.CTkButton(
                    ban, text="نصب پیشنهادی همین‌ها", width=160, height=30,
                    fg_color=UI["accent"], text_color="#0a0a0a", corner_radius=8,
                    command=self._toolbox_install_recommended,
                ).pack(anchor="w", padx=12, pady=(0, 12))

        batch_size = 10
        state = {"i": 0, "last_group": None}

        def paint_batch():
            if gen != getattr(self, "_toolbox_render_gen", 0):
                return
            if not hasattr(self, "toolbox_list"):
                return
            start, end = state["i"], min(state["i"] + batch_size, len(rows))
            last_group = state["last_group"]
            for r in rows[start:end]:
                g = r.get("group") or "lab"
                if g != last_group and group in ("all", "missing", "installed"):
                    last_group = g
                    glabel, gcolor = group_labels.get(g, (g, UI.get("accent2", "#38bdf8")))
                    hdr = ctk.CTkFrame(self.toolbox_list, fg_color="transparent")
                    hdr.pack(fill="x", padx=6, pady=(14, 4))
                    ctk.CTkLabel(hdr, text="●", text_color=gcolor, font=ui_font(12, "bold")).pack(side="left")
                    ctk.CTkLabel(hdr, text=f"  {glabel}", font=ui_font(12, "bold"), text_color=gcolor).pack(side="left")
                self._toolbox_build_card(r)
            state["i"] = end
            state["last_group"] = last_group
            if end < len(rows):
                job = self.after(1, paint_batch)
                self._toolbox_batch_jobs.append(job)

        paint_batch()

    def _toolbox_build_card(self, r: dict):
        avail = bool(r.get("available"))
        card = ctk.CTkFrame(
            self.toolbox_list, fg_color=UI["card"], corner_radius=12,
            border_width=1, border_color=UI["accent"] if avail else UI["border"],
        )
        card.pack(fill="x", padx=4, pady=4)
        ctk.CTkFrame(card, width=4, fg_color=UI["accent"] if avail else "#475569", corner_radius=0).pack(side="left", fill="y")
        left = ctk.CTkFrame(card, fg_color="transparent")
        left.pack(side="left", fill="x", expand=True, padx=10, pady=8)
        title_row = ctk.CTkFrame(left, fg_color="transparent")
        title_row.pack(fill="x", anchor="w")
        ctk.CTkLabel(title_row, text=str(r.get("title") or r.get("id")), font=ui_font(13, "bold"), anchor="w").pack(side="left")
        ctk.CTkLabel(title_row, text=f"  {r.get('id')}", font=ui_font(10), text_color=UI["muted"]).pack(side="left")
        grp = (r.get("group") or "").strip()
        if grp and grp not in ("error",):
            ctk.CTkLabel(
                title_row, text=f" {grp} ", font=ui_font(9),
                fg_color="#1e3a5f", text_color="#93c5fd", corner_radius=6,
            ).pack(side="left", padx=4)
        if r.get("auto"):
            ctk.CTkLabel(title_row, text=" خودکار ", font=ui_font(9), fg_color="#14532d", text_color="#86efac", corner_radius=6).pack(side="left", padx=4)
        ctk.CTkLabel(
            title_row, text=("  ✓ آماده اجرا" if avail else "  ✗ نیاز به نصب"),
            text_color=UI["accent"] if avail else "#f87171", font=ui_font(11, "bold"),
        ).pack(side="left")
        desc = (r.get("desc") or r.get("manual") or "").strip()
        if desc:
            ctk.CTkLabel(left, text=desc[:160], text_color=UI["muted"], font=ui_font(10), anchor="w").pack(anchor="w", pady=(2, 0))
        else:
            ctk.CTkLabel(
                left,
                text="از نصب / دانلود استفاده کنید؛ بعد از نصب دکمه ▶ اجرا فعال می‌شود.",
                text_color=UI["muted"], font=ui_font(10), anchor="w",
            ).pack(anchor="w", pady=(2, 0))
        dl = (r.get("download") or "").strip()
        if isinstance(dl, str) and dl.startswith("http"):
            link_row = ctk.CTkFrame(left, fg_color="transparent")
            link_row.pack(fill="x", anchor="w", pady=(3, 0))
            short = dl if len(dl) <= 55 else dl[:55] + "…"
            ctk.CTkButton(
                link_row, text=f"🔗 {short}", height=22, fg_color="transparent",
                text_color="#60a5fa", hover_color=UI["panel"], font=ui_font(10), anchor="w",
                command=lambda u=dl: self._toolbox_open_url(u),
            ).pack(side="left")
            ctk.CTkButton(
                link_row, text="کپی", width=40, height=22, fg_color=UI["panel"], font=ui_font(10), corner_radius=6,
                command=lambda u=dl: self._toolbox_copy_link(u),
            ).pack(side="left", padx=4)
        elif r.get("path"):
            ctk.CTkLabel(left, text=f"📁 {str(r.get('path'))[:80]}", text_color=UI["muted"], font=ui_font(10), anchor="w").pack(anchor="w")
        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.pack(side="right", padx=8, pady=8)
        if avail:
            ctk.CTkButton(
                btns, text="▶ اجرا", width=70, height=30,
                fg_color=UI.get("accent", "#a3e635"), text_color="#0a0a0a", corner_radius=8,
                command=lambda item=r: self._toolbox_run_dialog(item),
            ).pack(side="left", padx=2)
            ctk.CTkButton(btns, text="📁", width=36, height=30, fg_color=UI["panel"], corner_radius=8, command=lambda p=r.get("path"): self._toolbox_open_path(p)).pack(side="left", padx=2)
            ctk.CTkButton(btns, text="ℹ", width=36, height=30, fg_color="#1e3a5f", corner_radius=8, command=lambda item=r: self._toolbox_show_detail(item)).pack(side="left", padx=2)
        else:
            ctk.CTkButton(btns, text="⬇ نصب", width=70, height=30, fg_color=UI["accent"], text_color="#0a0a0a", corner_radius=8, command=lambda item=r: self._toolbox_install_one(item)).pack(side="left", padx=2)
            if isinstance(dl, str) and dl.startswith("http"):
                ctk.CTkButton(btns, text="دانلود", width=65, height=30, fg_color=UI["panel"], corner_radius=8, command=lambda u=dl: self._toolbox_open_url(u)).pack(side="left", padx=2)
            ctk.CTkButton(btns, text="؟", width=32, height=30, fg_color="#334155", corner_radius=8, command=lambda item=r: self._toolbox_show_detail(item)).pack(side="left", padx=2)




    def _toolbox_copy_link(self, url: str):
        try:
            self.clipboard_clear()
            self.clipboard_append(url)
            self._toolbox_log_msg(f"لینک کپی شد: {url[:80]}")
            self.set_status("لینک در کلیپ‌بورد کپی شد")
        except Exception as e:
            # fallback
            try:
                self.master.clipboard_clear()
                self.master.clipboard_append(url)
            except Exception:
                messagebox.showinfo("لینک", url)

    def _toolbox_show_usage(self, item: dict):
        tid = item.get("id") or ""
        title = item.get("title") or tid
        dl = item.get("download") or ""
        manual = item.get("manual") or item.get("desc") or ""
        avail = item.get("available")

        examples = {
            "apktool": "apktool d app.apk   یا در چت: با apktool این apk را باز کن",
            "jadx": "jadx -d out app.apk   یا: jadx این فایل را دی‌کامپایل کن",
            "drozer": "drozer console connect   /  drozer list",
            "honggfuzz": "honggfuzz -i in -o out -- /path/target @@",
            "ghostpack": "در چت: ghostpack Rubeus   یا Seatbelt",
            "frida": "frida --version   /  frida -U -f com.app",
            "winafl": "هدف exe + پوشه in/out را مشخص کنید",
            "nuclei": "nuclei -u https://target",
            "ffuf": "ffuf -u https://target/FUZZ -w wordlist.txt",
            "nmap": "nmap -sV target",
            "sqlmap": "sqlmap -u \"https://target/x?id=1\"",
            "netexec": "nxc smb 192.168.1.0/24",
        }

        lines = [
            f"🛠  {title}  ({tid})",
            f"وضعیت: {'✓ نصب‌شده' if avail else '✗ نصب نشده'}",
            f"گروه: {item.get('group') or '-'}",
            "",
        ]
        if dl and str(dl).startswith("http"):
            lines += [f"لینک دانلود:\n{dl}", ""]
        if manual:
            lines += [f"توضیح:\n{manual}", ""]
        lines.append("نحوه استفاده:")
        lines.append("• از چت با زبان فارسی/انگلیسی دستور بدهید")
        lines.append("• یا از «مرکز ابزار» ابزار را اجرا کنید")
        if tid in examples:
            lines += ["", "نمونه:", f"  {examples[tid]}"]
        if not avail:
            lines += [
                "",
                "نصب:",
                "۱) دکمه نصب یا دانلود را بزنید",
                f"۲) فایل را در tools\\{tid}\\ قرار دهید",
                "۳) تازه‌سازی کنید",
            ]

        messagebox.showinfo(f"راهنما · {title}", "\n".join(lines)[:3800])
        self._toolbox_log_msg(f"راهنما باز شد: {tid}")

    def _toolbox_open_path(self, path: str | None):
        import os, subprocess
        if not path:
            try:
                path = str(ROOT / "tools")
            except Exception:
                return
        p = Path(path)
        d = p if p.is_dir() else p.parent
        try:
            d.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(d))
            else:
                subprocess.Popen(["xdg-open", str(d)])
        except Exception as e:
            messagebox.showerror("پوشه", str(e))

    def _toolbox_open_url(self, url: str | None):
        if not url:
            return
        if not str(url).startswith("http"):
            messagebox.showinfo("راهنما", str(url)[:800])
            return
        try:
            webbrowser.open(str(url))
            self._toolbox_log_msg(f"باز شد در مرورگر: {url[:90]}")
        except Exception as e:
            messagebox.showerror("لینک", str(e))

    def _toolbox_install_one(self, item: dict):
        if getattr(self, "_toolbox_installing", False):
            messagebox.showinfo("نصب", "یک نصب در حال اجراست. صبر کنید.")
            return

        tid = item.get("id") or ""
        title = item.get("title") or tid
        auto_ids = (
            "ffuf", "nuclei", "amass", "sqlmap", "nikto", "frida",
            "netexec", "apktool", "jadx", "drozer",
        )
        is_auto = bool(item.get("auto") or tid in auto_ids)

        if is_auto:
            if not messagebox.askyesno(
                "نصب خودکار",
                f"«{title}» به‌صورت خودکار دانلود/نصب شود؟\n\nدر صورت نیاز لینک رسمی هم پیشنهاد می‌شود.",
            ):
                return
            self._toolbox_installing = True
            self._toolbox_log_msg(f"شروع نصب خودکار: {title} ({tid})")
            try:
                self.toolbox_progress.grid()
                self.toolbox_progress.start()
            except Exception:
                pass
            self.set_status(f"نصب {title}…")

            def work():
                try:
                    res = run_ui_tool("tools_install_one", {"tool_id": tid, "confirm": True})
                    if not res.get("ok") and tid in ("apktool", "jadx", "drozer", "frida"):
                        res2 = run_ui_tool("bootstrap_mobile_tools", {"confirm": True})
                        res = {"install": res, "mobile_bootstrap": res2}
                except Exception as e:
                    res = {"ok": False, "error": str(e)}

                def done():
                    self._toolbox_installing = False
                    try:
                        self.toolbox_progress.stop()
                        self.toolbox_progress.grid_remove()
                    except Exception:
                        pass
                    ok = bool(res.get("ok")) if isinstance(res, dict) else False
                    self._toolbox_log_msg(
                        f"{'✓ موفق' if ok else '✗ نتیجه'}: {json.dumps(res, ensure_ascii=False)[:400]}"
                    )
                    summary = json.dumps(res, ensure_ascii=False, indent=2)[:2200]
                    if ok:
                        messagebox.showinfo(
                            "نصب موفق",
                            f"«{title}» نصب شد.\n\n{summary}\n\nاز دکمه ▶ اجرا روی کارت ابزار استفاده کنید.",
                        )
                    else:
                        messagebox.showwarning(
                            "نتیجه نصب",
                            f"نصب کامل نشد یا جزئی بود.\n\n{summary}\n\n"
                            f"می‌توانید لینک دانلود را باز کنید و فایل را در tools\\{tid}\\ بگذارید.",
                        )
                    try:
                        self._toolbox_catalog_cache = None
                        self._toolbox_counts_cache = None
                    except Exception:
                        pass
                    self._toolbox_refresh(force=True)
                    self.set_status(f"نصب {title} تمام شد")
                    if ok:
                        # تلاش برای پیدا کردن آیتم تازه‌شده و پیشنهاد اجرا
                        try:
                            rows = self._toolbox_get_catalog_cached(force=True) or []
                            fresh = next((x for x in rows if x.get("id") == tid), None)
                            if fresh and fresh.get("available"):
                                if messagebox.askyesno("اجرا", f"«{title}» آماده است. همین الان اجرا شود؟"):
                                    self._toolbox_run_dialog(fresh)
                                    return
                        except Exception:
                            pass
                    dl = item.get("download")
                    if (not ok) and dl and str(dl).startswith("http"):
                        if messagebox.askyesno("لینک", "صفحه دانلود رسمی باز شود؟"):
                            self._toolbox_open_url(dl)
                self.after(0, done)

            threading.Thread(target=work, daemon=True).start()
            return

        # دستی
        msg = (
            f"«{title}» نصب کاملاً خودکار ندارد.\n\n"
            f"۱) لینک دانلود در مرورگر باز می‌شود\n"
            f"۲) فایل را در  tools\\{tid}\\  بگذارید\n"
            f"۳) تازه‌سازی را بزنید\n\n"
            f"بعد از نصب، دکمه «▶ اجرا» در کارت ابزار را بزنید یا از چت استفاده کنید."
        )
        if messagebox.askyesno("افزودن دستی", msg):
            self._toolbox_log_msg(f"نصب دستی: {title} → tools\\{tid}")
            self._toolbox_open_url(item.get("download"))
            try:
                d = ROOT / "tools" / tid
                d.mkdir(parents=True, exist_ok=True)
                self._toolbox_open_path(str(d))
            except Exception:
                pass
            self.set_status(f"پوشه tools\\{tid} آماده است")

    def _toolbox_install_recommended(self):
        """نصب دسته‌ای ابزارهای کلیدی خودکار که موجود نیستند."""
        if getattr(self, "_toolbox_installing", False):
            messagebox.showinfo("نصب", "نصب دیگری در جریان است.")
            return
        critical = ("ffuf", "nuclei", "subfinder", "httpx", "gobuster", "feroxbuster", "sqlmap", "frida", "apktool", "jadx")
        rows = self._toolbox_catalog()
        missing = [r for r in rows if r.get("id") in critical and not r.get("available")]
        if not missing:
            messagebox.showinfo("پیشنهادی", "همه ابزارهای کلیدی نصب هستند ✓")
            return
        names = "، ".join(r.get("title") or r.get("id") for r in missing)
        if not messagebox.askyesno("نصب پیشنهادی", f"این ابزارهای کلیدی نصب شوند؟\n\n{names}"):
            return
        self._toolbox_installing = True
        self._toolbox_log_msg(f"نصب پیشنهادی: {names}")
        try:
            self.toolbox_progress.grid()
            self.toolbox_progress.start()
        except Exception:
            pass
        self.set_status("نصب پیشنهادی…")

        def work():
            results = []
            for r in missing:
                tid = r.get("id")
                try:
                    res = run_ui_tool("tools_install_one", {"tool_id": tid, "confirm": True})
                    results.append({"id": tid, "res": res})
                    self.after(0, lambda t=tid, ok=bool(res.get("ok")): self._toolbox_log_msg(
                        f"{'✓' if ok else '·'} {t}: {str(res)[:120]}"
                    ))
                except Exception as e:
                    results.append({"id": tid, "error": str(e)})

            def done():
                self._toolbox_installing = False
                try:
                    self.toolbox_progress.stop()
                    self.toolbox_progress.grid_remove()
                except Exception:
                    pass
                messagebox.showinfo("نصب پیشنهادی", json.dumps(results, ensure_ascii=False, indent=2)[:3200])
                try:
                    self._toolbox_catalog_cache = None
                    self._toolbox_counts_cache = None
                except Exception:
                    pass
                self._toolbox_refresh(force=True)
                self.set_status("نصب پیشنهادی تمام شد")
            self.after(0, done)

        threading.Thread(target=work, daemon=True).start()

    def _toolbox_check_prereqs(self):
        self._toolbox_log_msg("بررسی پیش‌نیازها…")
        self.set_status("بررسی پیش‌نیازها…")

        def work():
            try:
                res = run_ui_tool("check_prereqs", {})
            except Exception as e:
                res = {"ok": False, "error": str(e)}

            def done():
                self._toolbox_log_msg(json.dumps(res, ensure_ascii=False)[:500])
                messagebox.showinfo("پیش‌نیازها", json.dumps(res, ensure_ascii=False, indent=2)[:4000])
                self._toolbox_refresh()
                self.set_status("بررسی پیش‌نیاز تمام شد")
            self.after(0, done)

        threading.Thread(target=work, daemon=True).start()

    def _auto_install_scanners(self):
        if getattr(self, "_toolbox_installing", False):
            messagebox.showinfo("نصب", "نصب دیگری در جریان است.")
            return
        if not messagebox.askyesno("نصب خودکار", "ابزارهای خودکار (ffuf, nuclei, apktool, …) نصب شوند؟"):
            return
        self._toolbox_installing = True
        self._toolbox_log_msg("شروع tools_auto_install…")
        try:
            self.toolbox_progress.grid()
            self.toolbox_progress.start()
        except Exception:
            pass
        self.set_status("نصب خودکار اسکنرها…")

        def work():
            try:
                res = run_ui_tool("tools_auto_install", {"confirm": True})
            except Exception as e:
                res = {"ok": False, "error": str(e)}

            def done():
                self._toolbox_installing = False
                try:
                    self.toolbox_progress.stop()
                    self.toolbox_progress.grid_remove()
                except Exception:
                    pass
                self._toolbox_log_msg(json.dumps(res, ensure_ascii=False)[:500])
                messagebox.showinfo("نصب خودکار", json.dumps(res, ensure_ascii=False, indent=2)[:3000])
                try:
                    self._toolbox_catalog_cache = None
                    self._toolbox_counts_cache = None
                except Exception:
                    pass
                self._toolbox_refresh(force=True)
                self.set_status("نصب خودکار تمام شد")
            self.after(0, done)

        threading.Thread(target=work, daemon=True).start()

    # ---------- وضعیت‌ها ----------
    def _show_security_status(self):
        try:
            res = run_ui_tool("security_suite_status", {})
            try:
                res2 = run_ui_tool("pentest_list_tools", {})
                res["pentest"] = res2
            except Exception:
                pass
            messagebox.showinfo("وضعیت ابزارهای امنیتی", json.dumps(res, ensure_ascii=False, indent=2)[:3500])
        except Exception as e:
            messagebox.showerror("امنیت", str(e))

    def _show_redteam_status(self):
        try:
            res = run_ui_tool("redteam_lab_status", {})
            messagebox.showinfo("آزمایشگاه", json.dumps(res, ensure_ascii=False, indent=2)[:3500])
        except Exception as e:
            messagebox.showerror("آزمایشگاه", str(e))

    def _show_extended_security_status(self):
        self._toolbox_log_msg("extended_security_status…")
        try:
            res = run_ui_tool("extended_security_status", {})
            messagebox.showinfo(
                "ابزارهای پیشرفته (فازی / موبایل / GhostPack / …)",
                json.dumps(res, ensure_ascii=False, indent=2)[:4200],
            )
            self._toolbox_log_msg("وضعیت پیشرفته دریافت شد")
        except Exception as e:
            try:
                from extended_security_tools import extended_security_status
                res = extended_security_status()
                messagebox.showinfo("ابزارهای پیشرفته", json.dumps(res, ensure_ascii=False, indent=2)[:4200])
            except Exception as e2:
                messagebox.showerror("پیشرفته", f"{e}\n{e2}")

    def _show_zero_day_status(self):
        try:
            from zero_day_tools import zero_day_status
            res = zero_day_status()
            lines = []
            for it in res.get("tools") or []:
                st = "OK" if it.get("present") else ("?" if it.get("present") is None else "—")
                lines.append(f"{st}  {it.get('name')}  ({it.get('platform')})  {it.get('path') or ''}")
            messagebox.showinfo("Zero-day / Fuzz tools", "\n".join(lines)[:3500] if lines else "خالی")
        except Exception as e:
            messagebox.showerror("Zero-day", str(e))



    def _toolbox_export_status(self):
        """خروجی JSON وضعیت کاتالوگ به workspace."""
        try:
            rows = self._toolbox_catalog()
            payload = {
                "exported_at": datetime.now().isoformat(timespec="seconds"),
                "installed": sum(1 for r in rows if r.get("available")),
                "total": len(rows),
                "tools": [
                    {
                        "id": r.get("id"),
                        "title": r.get("title"),
                        "available": bool(r.get("available")),
                        "group": r.get("group"),
                        "path": r.get("path"),
                        "download": r.get("download"),
                        "auto": bool(r.get("auto")),
                    }
                    for r in rows
                ],
            }
            out_dir = ROOT / "workspace" / "toolbox"
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / "toolbox_status.json"
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            self._toolbox_log_msg(f"خروجی ذخیره شد: {out}")
            messagebox.showinfo("خروجی JSON", f"ذخیره شد:\n{out}\n\nنصب‌شده: {payload['installed']} / {payload['total']}")
            try:
                self._toolbox_open_path(str(out_dir))
            except Exception:
                pass
        except Exception as e:
            messagebox.showerror("خروجی", str(e))

    def _toolbox_example_cmd(self, tid: str) -> str:
        """نمونه آرگومان/دستور برای اجرای سریع از UI."""
        examples = {
            "apktool": "d app.apk -o out_apk",
            "jadx": "-d out_jadx app.apk",
            "drozer": "console connect",
            "honggfuzz": "--help",
            "ghostpack": "--help",
            "frida": "--version",
            "winafl": "--help",
            "nuclei": "-u https://example.com -silent",
            "ffuf": "-u https://example.com/FUZZ -w wordlist.txt -mc 200",
            "nmap": "-sV -T4 127.0.0.1",
            "sqlmap": '-u "https://example.com/?id=1" --batch --level=1',
            "netexec": "smb 127.0.0.1 --shares",
            "subfinder": "-d example.com -silent",
            "httpx": "-u https://example.com -title -status-code",
            "gobuster": "dir -u https://example.com -w wordlist.txt",
            "amass": "enum -d example.com -silent",
            "nikto": "-h https://example.com",
            "dirsearch": "-u https://example.com",
            "feroxbuster": "-u https://example.com -w wordlist.txt",
            "masscan": "127.0.0.1 -p80,443 --rate 100",
            "hydra": "-h",
            "hashcat": "--help",
            "john": "--help",
            "wireshark": "",
            "ghidra": "",
            "radare2": "-v",
            "binwalk": "-h",
            "exiftool": "-h",
            "yara": "--version",
            "trufflehog": "--help",
            "semgrep": "--version",
            "cdk": "--help",
            "sliver": "version",
            "impacket": "-h",
            "responder": "-h",
            "bloodhound": "--help",
            "mimikatz": "",
            "seclists": "",
            "wordlists": "",
        }
        return examples.get(tid, "--help")

    def _toolbox_run_dialog(self, item: dict):
        """پنجره اجرای واقعی ابزار با آرگومان، خروجی زنده و لاگ."""
        if not _HAS_CTK:
            return self._toolbox_show_usage(item)
        tid = item.get("id") or ""
        title = item.get("title") or tid
        path = item.get("path") or ""
        if not item.get("available") or not path:
            messagebox.showwarning(
                "اجرا",
                f"«{title}» هنوز نصب نیست.\n\nاول «نصب» یا «دانلود» را بزنید،\nفایل را در tools\\{tid}\\ بگذارید، سپس تازه‌سازی کنید.",
            )
            return self._toolbox_show_detail(item)

        win = ctk.CTkToplevel(self)
        win.title(f"اجرا · {title}")
        win.geometry("720x560")
        try:
            win.transient(self)
            win.lift()
        except Exception:
            pass

        hdr = ctk.CTkFrame(win, fg_color=UI.get("card", "#151c2c"), corner_radius=0)
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text=f"▶  اجرای {title}", font=ui_font(17, "bold")).pack(side="left", padx=16, pady=12)
        ctk.CTkLabel(hdr, text=tid, text_color=UI.get("muted", "#94a3b8"), font=ui_font(11)).pack(side="left", padx=6)

        info = ctk.CTkFrame(win, fg_color="transparent")
        info.pack(fill="x", padx=14, pady=(8, 0))
        ctk.CTkLabel(info, text=f"مسیر: {path}", text_color=UI.get("muted"), font=ui_font(11), anchor="w").pack(fill="x")
        desc = (item.get("desc") or item.get("manual") or "").strip()
        if desc:
            ctk.CTkLabel(info, text=desc[:180], text_color=UI.get("muted"), font=ui_font(10), anchor="w").pack(fill="x", pady=(2, 0))

        arg_fr = ctk.CTkFrame(win, fg_color=UI.get("panel", "#0b1220"), corner_radius=10)
        arg_fr.pack(fill="x", padx=14, pady=10)
        ctk.CTkLabel(arg_fr, text="آرگومان‌ها (بدون نام باینری)", font=ui_font(11, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        args_entry = ctk.CTkEntry(arg_fr, height=34, font=ui_font(12))
        args_entry.pack(fill="x", padx=10, pady=(0, 4))
        sample = self._toolbox_example_cmd(tid)
        if sample:
            args_entry.insert(0, sample)

        # preset chips
        presets_map = {
            "nuclei": [("--help", "--help"), ("مثال دامنه", "-u https://example.com -silent"), ("severity", "-u https://example.com -severity")],
            "ffuf": [("--help", "--help"), ("FUZZ ساده", "-u https://example.com/FUZZ -w wordlist.txt -mc 200")],
            "nmap": [("-h", "-h"), ("لوکال", "-sV -T4 127.0.0.1"), ("پورت‌های رایج", "-sT -F 127.0.0.1")],
            "subfinder": [("-h", "-h"), ("مثال", "-d example.com -silent")],
            "httpx": [("-h", "-h"), ("عنوان+کد", "-u https://example.com -title -status-code")],
            "sqlmap": [("-h", "-h"), ("batch", '-u "https://example.com/?id=1" --batch --level=1')],
            "frida": [("--version", "--version"), ("help", "--help")],
            "apktool": [("--version", "--version"), ("decode", "d app.apk -o out_apk")],
            "jadx": [("--version", "--version"), ("decode", "-d out_jadx app.apk")],
            "gobuster": [("--help", "--help"), ("dir", "dir -u https://example.com -w wordlist.txt")],
            "amass": [("-h", "-h"), ("enum", "enum -d example.com -silent")],
        }
        presets = presets_map.get(tid) or [("--help", "--help"), ("خالی", "")]
        chip_row = ctk.CTkFrame(arg_fr, fg_color="transparent")
        chip_row.pack(fill="x", padx=8, pady=(0, 8))
        ctk.CTkLabel(chip_row, text="میانبر:", text_color=UI.get("muted"), font=ui_font(10)).pack(side="left", padx=(2, 6))

        def _apply_preset(val: str):
            args_entry.delete(0, "end")
            if val:
                args_entry.insert(0, val)

        for label, val in presets[:5]:
            ctk.CTkButton(
                chip_row, text=label, width=max(64, len(label) * 9), height=26, font=ui_font(10),
                fg_color=UI.get("panel2", "#1e293b"), corner_radius=8,
                command=lambda v=val: _apply_preset(v),
            ).pack(side="left", padx=2)

        out = ctk.CTkTextbox(win, font=ui_font(11), wrap="word", fg_color=UI.get("panel2", "#0f172a"))
        out.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        out.insert("1.0", "خروجی اینجا نمایش داده می‌شود.\nبرای دستورات طولانی ممکن است چند ثانیه طول بکشد.\n")

        status_lbl = ctk.CTkLabel(win, text="آماده", text_color=UI.get("muted"), font=ui_font(11))
        status_lbl.pack(anchor="w", padx=16)

        def _write(txt: str):
            try:
                out.delete("1.0", "end")
                out.insert("1.0", txt)
            except Exception:
                pass

        def _run():
            import shlex
            import subprocess
            import threading
            from pathlib import Path as _P

            extra = (args_entry.get() or "").strip()
            exe = str(path)
            p = _P(exe)
            # اگر path پوشه است، اولین exe/bat داخلش
            if p.is_dir():
                cand = None
                for pat in (f"{tid}.exe", f"{tid}.bat", f"{tid}.cmd", "*.exe", "*.bat"):
                    found = list(p.glob(pat))
                    if found:
                        cand = found[0]
                        break
                if cand is None:
                    _write(f"در پوشه {exe} فایل اجرایی پیدا نشد.\nمحتوا:\n" + "\n".join(x.name for x in list(p.iterdir())[:20]))
                    status_lbl.configure(text="خطا: باینری نیست")
                    return
                exe = str(cand)

            try:
                argv = [exe] + (shlex.split(extra, posix=False) if extra else [])
            except Exception:
                argv = [exe] + (extra.split() if extra else [])

            status_lbl.configure(text="در حال اجرا…")
            self._toolbox_log_msg(f"اجرا: {' '.join(argv)[:200]}")
            _write("… در حال اجرا:\n" + " ".join(argv) + "\n\n")

            def work():
                try:
                    # timeout محافظ — ابزارهای تعاملی را kill می‌کند
                    cp = subprocess.run(
                        argv,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=90,
                        cwd=str(_P(exe).parent),
                        shell=False,
                    )
                    chunks = []
                    chunks.append(f"$ {' '.join(argv)}\n")
                    chunks.append(f"exit={cp.returncode}\n")
                    if cp.stdout:
                        chunks.append("--- stdout ---\n" + cp.stdout[:12000])
                    if cp.stderr:
                        chunks.append("\n--- stderr ---\n" + cp.stderr[:6000])
                    if not cp.stdout and not cp.stderr:
                        chunks.append("(خروجی خالی — ممکن است GUI باشد یا نیاز به آرگومان دیگر)")
                    text = "\n".join(chunks)
                    ok = cp.returncode == 0

                    def done():
                        _write(text)
                        status_lbl.configure(text=("✓ موفق" if ok else f"کد خروج {cp.returncode}"))
                        self._toolbox_log_msg(f"اجرا تمام: {tid} exit={cp.returncode}")
                        self.set_status(f"اجرای {title}: exit={cp.returncode}")

                    self.after(0, done)
                except subprocess.TimeoutExpired:
                    self.after(0, lambda: (_write("⏱ زمان تمام شد (۹۰ ثانیه). برای ابزارهای طولانی از ترمینال یا چت استفاده کنید."), status_lbl.configure(text="timeout")))
                except Exception as e:
                    self.after(0, lambda: (_write(f"خطا: {e}"), status_lbl.configure(text="خطا")))

            threading.Thread(target=work, daemon=True).start()

        def _copy_cmd():
            import shlex
            from pathlib import Path as _P
            extra = (args_entry.get() or "").strip()
            exe = str(path)
            p = _P(exe)
            if p.is_dir():
                for pat in (f"{tid}.exe", f"{tid}.bat", "*.exe", "*.bat"):
                    found = list(p.glob(pat))
                    if found:
                        exe = str(found[0])
                        break
            try:
                parts = [exe] + (shlex.split(extra, posix=False) if extra else [])
            except Exception:
                parts = [exe] + (extra.split() if extra else [])
            cmd = " ".join(f'"{x}"' if " " in x else x for x in parts)
            try:
                self.clipboard_clear()
                self.clipboard_append(cmd)
            except Exception:
                pass
            self._toolbox_log_msg(f"دستور کپی شد: {cmd[:120]}")
            status_lbl.configure(text="دستور در کلیپ‌بورد کپی شد")

        actions = ctk.CTkFrame(win, fg_color="transparent")
        actions.pack(fill="x", padx=14, pady=10)
        ctk.CTkButton(
            actions, text="▶ اجرا", width=110, height=34,
            fg_color=UI.get("accent", "#a3e635"), text_color="#0a0a0a",
            command=_run,
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text="--help", width=80, height=34, fg_color=UI.get("panel"),
            command=lambda: (args_entry.delete(0, "end"), args_entry.insert(0, "--help"), _run()),
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text="کپی دستور", width=100, height=34, fg_color=UI.get("panel"),
            command=_copy_cmd,
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text="📁 پوشه", width=90, height=34, fg_color=UI.get("panel"),
            command=lambda: self._toolbox_open_path(path),
        ).pack(side="left", padx=4)
        ctk.CTkButton(
            actions, text="جزئیات", width=80, height=34, fg_color="#1e3a5f",
            command=lambda: self._toolbox_show_detail(item),
        ).pack(side="left", padx=4)
        ctk.CTkButton(actions, text="بستن", width=80, height=34, fg_color="#334155", command=win.destroy).pack(side="right", padx=4)
        self._toolbox_log_msg(f"پنجره اجرا: {tid}")

    def _toolbox_show_detail(self, item: dict):
        """پنجره جزئیات پیشرفته ابزار + نصب / دانلود / اجرا."""
        if not _HAS_CTK:
            return self._toolbox_show_usage(item)
        tid = item.get("id") or ""
        title = item.get("title") or tid
        win = ctk.CTkToplevel(self)
        win.title(f"جزئیات · {title}")
        win.geometry("600x540")
        win.transient(self)
        try:
            win.grab_set()
        except Exception:
            pass

        hdr = ctk.CTkFrame(win, fg_color=UI.get("card", "#151c2c"), corner_radius=0)
        hdr.pack(fill="x")
        ctk.CTkLabel(hdr, text=f"🛠  {title}", font=ui_font(18, "bold")).pack(side="left", padx=16, pady=12)
        st = "✓ نصب‌شده" if item.get("available") else "✗ نصب نشده"
        ctk.CTkLabel(
            hdr, text=st,
            text_color=UI.get("accent", "#a3e635") if item.get("available") else "#f87171",
            font=ui_font(13, "bold"),
        ).pack(side="right", padx=16)

        body = ctk.CTkScrollableFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=12, pady=8)

        def row(label, value):
            f = ctk.CTkFrame(body, fg_color=UI.get("panel", "#0b1220"), corner_radius=8)
            f.pack(fill="x", pady=4)
            ctk.CTkLabel(f, text=label, text_color=UI.get("muted", "#94a3b8"), font=ui_font(10)).pack(anchor="w", padx=10, pady=(6, 0))
            ctk.CTkLabel(f, text=str(value or "—")[:500], font=ui_font(12), wraplength=520, justify="left", anchor="w").pack(anchor="w", padx=10, pady=(0, 8))

        row("شناسه", tid)
        row("گروه", item.get("group"))
        row("توضیح", item.get("desc") or item.get("manual") or "—")
        row("مسیر نصب", item.get("path") or f"tools\\{tid}\\ (پس از نصب)")
        row("لینک دانلود", item.get("download") or "—")
        row("نصب خودکار", "بله — دکمه نصب را بزنید" if item.get("auto") else "دستی — دانلود و کپی در tools")
        sample = self._toolbox_example_cmd(tid)
        if sample:
            row("نمونه اجرا از UI", f"{tid} {sample}".strip())
        row("راهنمای نصب", (
            "۱) دکمه نصب (خودکار) یا دانلود\n"
            f"۲) فایل را در پوشه tools\\{tid}\\ قرار دهید\n"
            "۳) تازه‌سازی Toolbox\n"
            "۴) دکمه ▶ اجرا را بزنید"
        ))
        try:
            from tool_chat_hints import chat_hint_for
            row("استفاده در چت", chat_hint_for(tid))
        except Exception:
            row("چت", f"در چت بنویسید: با {tid} … یا وضعیت {title}")

        actions = ctk.CTkFrame(win, fg_color="transparent")
        actions.pack(fill="x", padx=12, pady=10)
        dl = item.get("download")
        if item.get("available"):
            ctk.CTkButton(
                actions, text="▶ اجرا", width=100, height=32,
                fg_color=UI.get("accent"), text_color="#0a0a0a",
                command=lambda: (win.destroy(), self._toolbox_run_dialog(item)),
            ).pack(side="left", padx=4)
            ctk.CTkButton(actions, text="باز کردن پوشه", width=120, height=32, fg_color=UI.get("panel"), command=lambda: self._toolbox_open_path(item.get("path"))).pack(side="left", padx=4)
        else:
            ctk.CTkButton(
                actions, text="⬇ نصب", width=100, height=32, fg_color=UI.get("accent"), text_color="#0a0a0a",
                command=lambda: (win.destroy(), self._toolbox_install_one(item)),
            ).pack(side="left", padx=4)
            if dl and str(dl).startswith("http"):
                ctk.CTkButton(actions, text="دانلود", width=90, height=32, fg_color=UI.get("panel"), command=lambda: self._toolbox_open_url(dl)).pack(side="left", padx=4)
        if dl and str(dl).startswith("http"):
            ctk.CTkButton(actions, text="کپی لینک", width=90, height=32, fg_color=UI.get("panel"), command=lambda: self._toolbox_copy_link(dl)).pack(side="left", padx=4)
        ctk.CTkButton(actions, text="بستن", width=80, height=32, fg_color="#334155", command=win.destroy).pack(side="right", padx=4)
        self._toolbox_log_msg(f"جزئیات: {tid}")


def bind_ui(ui_dict: dict, font_fn) -> None:
    global UI, ui_font
    UI = ui_dict
    ui_font = font_fn
