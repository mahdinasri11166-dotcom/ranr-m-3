# -*- coding: utf-8 -*-
"""
osint_ui.py — مرکز پیشرفته OSINT + جستجوی وب
Team: توسعه نو
"""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime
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
    messagebox = filedialog = None  # type: ignore

from ui_tool_bridge import run_ui_tool

UI: dict = {
    "card": "#151c2c",
    "panel": "#0b1220",
    "panel2": "#111827",
    "accent": "#a3e635",
    "accent2": "#38bdf8",
    "muted": "#94a3b8",
    "border": "#334155",
    "danger": "#ef4444",
    "nav_hover": "#1e293b",
}
ui_font = None


def bind_ui(ui_dict: dict, font_fn) -> None:
    global UI, ui_font
    UI = ui_dict or UI
    ui_font = font_fn


def _f(size=13, weight="normal"):
    if callable(ui_font):
        try:
            return ui_font(size, weight) if weight != "normal" else ui_font(size)
        except TypeError:
            return ui_font(size)
    return ("Segoe UI", size, "bold") if weight == "bold" else ("Segoe UI", size)


def _detect_target_type(target: str) -> str:
    t = (target or "").strip()
    if not t:
        return "empty"
    if re.match(r"^https?://", t, re.I):
        return "url"
    if "@" in t and re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", t):
        return "email"
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", t):
        return "ip"
    if re.match(r"^\+?\d[\d\s\-()]{6,}$", t):
        return "phone"
    if re.match(r"^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", t) and " " not in t:
        return "domain"
    if re.match(r"^[\w.-]{2,32}$", t):
        return "username"
    return "query"


# tool_id -> (arg_key, preferred_types)
_TOOL_ARG = {
    "osint_dossier": ("target", None),
    "osint_full": ("target", None),
    "osint_dns_all": ("domain", ("domain", "url")),
    "osint_whois": ("domain", ("domain", "url")),
    "osint_rdap": ("domain_or_ip", ("domain", "ip", "url")),
    "osint_ssl_cert": ("host", ("domain", "url")),
    "osint_http_probe": ("url", ("url", "domain")),
    "osint_ip_geo": ("ip", ("ip",)),
    "osint_reverse_dns": ("ip", ("ip",)),
    "osint_asn": ("ip_or_asn", ("ip",)),
    "osint_username_full": ("username", ("username",)),
    "osint_username_parallel": ("username", ("username",)),
    "osint_social_footprint": ("username", ("username",)),
    "osint_social_graph": ("username", ("username",)),
    "osint_github_network": ("username", ("username",)),
    "osint_reddit_user": ("username", ("username",)),
    "osint_crtsh": ("domain", ("domain", "url")),
    "osint_domain_graph": ("domain", ("domain", "url")),
    "osint_email_full": ("email", ("email",)),
    "osint_email_dns": ("email", ("email",)),
    "osint_email_analyze": ("email", ("email",)),
    "osint_email_trace": ("email", ("email",)),
    "osint_email_domain": ("domain", ("domain", "email")),
    "osint_email_headers": ("raw_headers", None),
    "osint_robots": ("domain", ("domain", "url")),
    "osint_google": ("query", None),
    "osint_web_search": ("query", None),
    "web_search": ("query", None),
    "osint_reddit": ("query", None),
    "osint_wikipedia": ("query", None),
    "osint_wayback": ("url", ("url", "domain")),
    "osint_github_user": ("username", ("username",)),
    "osint_phone_basic": ("number", ("phone",)),
    "osint_favicon_hash": ("url", ("url", "domain")),
    "osint_unified_report": ("target", ("domain", "url")),
}




try:
    from osint_format import format_osint_result
except Exception:
    def format_osint_result(res):  # type: ignore
        return str(res) if res is not None else ""



class OsintUIMixin:
    """صفحه پیشرفته OSINT + جستجوی وب."""



    def _build_osint_page(self):
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["osint"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(5, weight=1)

        # Hero
        head = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=16, border_width=1, border_color=UI.get("border", "#334155"))
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(head, text="🔎  مرکز OSINT و جستجو", font=_f(20, "bold")).pack(side="left", padx=16, pady=12)
        ctk.CTkLabel(
            head, text="منابع عمومی · تحقیق مجاز · بدون brute-force",
            text_color=UI["muted"], font=_f(11),
        ).pack(side="left", padx=8)
        ctk.CTkButton(
            head, text="ذخیره گزارش", width=110, height=32,
            fg_color=UI["accent"], text_color="#0a0a0a",
            command=self._osint_save_report,
        ).pack(side="right", padx=8, pady=10)
        ctk.CTkButton(head, text="خروجی MD", width=90, height=32, fg_color=UI["panel"], command=self._osint_export_md).pack(side="right", padx=4, pady=10)
        ctk.CTkButton(head, text="کپی", width=70, height=32, fg_color=UI["panel"], command=self._osint_copy_out).pack(side="right", padx=4, pady=10)

        # Target row
        row = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=12)
        row.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(row, text="هدف", font=_f(12, "bold")).grid(row=0, column=0, padx=(12, 6), pady=10)
        self.osint_target = ctk.CTkEntry(
            row, height=36,
            placeholder_text="دامنه / IP / ایمیل / یوزرنیم / URL / عبارت جستجو",
            font=_f(13),
        )
        self.osint_target.grid(row=0, column=1, sticky="ew", padx=4, pady=10)
        self.osint_target.bind("<KeyRelease>", lambda e: self._osint_update_type())
        self.osint_target.bind("<Return>", lambda e: self._osint_run("osint_dossier"))
        self.osint_type_lbl = ctk.CTkLabel(row, text="نوع: —", text_color=UI["accent2"], font=_f(11), width=100)
        self.osint_type_lbl.grid(row=0, column=2, padx=8)
        ctk.CTkButton(
            row, text="⚡ تحقیق کامل", width=120, height=34,
            fg_color=UI["accent"], text_color="#0a0a0a",
            command=lambda: self._osint_run("osint_dossier"),
        ).grid(row=0, column=3, padx=(4, 12), pady=10)

        # Category chips
        cat = ctk.CTkFrame(fr, fg_color="transparent")
        cat.grid(row=2, column=0, sticky="ew", pady=(0, 4))
        self._osint_cat = ctk.StringVar(value="all")
        self._osint_cat_btns = {}
        for cid, clabel in [
            ("all", "همه"),
            ("domain", "دامنه"),
            ("ip", "IP"),
            ("identity", "هویت"),
            ("search", "جستجو"),
            ("extra", "بیشتر"),
        ]:
            b = ctk.CTkButton(
                cat, text=clabel, width=72, height=28, corner_radius=14, font=_f(11),
                fg_color=UI["accent"] if cid == "all" else UI["panel"],
                text_color="#0a0a0a" if cid == "all" else ("gray90", "gray10"),
                command=lambda c=cid: self._osint_set_cat(c),
            )
            b.pack(side="left", padx=2)
            self._osint_cat_btns[cid] = b

        # Tool buttons grid
        self._osint_btns_fr = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=12)
        self._osint_btns_fr.grid(row=3, column=0, sticky="ew", pady=4)
        self._osint_tool_defs = [
            # (label, tool, category)
            ("DNS همه", "osint_dns_all", "domain"),
            ("WHOIS", "osint_whois", "domain"),
            ("RDAP", "osint_rdap", "domain"),
            ("SSL/TLS", "osint_ssl_cert", "domain"),
            ("HTTP Probe", "osint_http_probe", "domain"),
            ("crt.sh", "osint_crtsh", "domain"),
            ("گراف دامنه", "osint_domain_graph", "domain"),
            ("robots.txt", "osint_robots", "domain"),
            ("Favicon", "osint_favicon_hash", "domain"),
            ("Wayback", "osint_wayback", "domain"),
            ("IP Geo", "osint_ip_geo", "ip"),
            ("Reverse DNS", "osint_reverse_dns", "ip"),
            ("ASN", "osint_asn", "ip"),
            ("Username", "osint_username_full", "identity"),
            ("Username∥", "osint_username_parallel", "identity"),
            ("ردپای اجتماعی", "osint_social_footprint", "identity"),
            ("گراف اجتماعی", "osint_social_graph", "identity"),
            ("GitHub Network", "osint_github_network", "identity"),
            ("Reddit User", "osint_reddit_user", "identity"),
            ("Email", "osint_email_full", "identity"),
            ("تحلیل ایمیل", "osint_email_analyze", "identity"),
            ("دامنه میل", "osint_email_domain", "identity"),
            ("هدر ایمیل", "osint_email_headers", "identity"),
            ("Email DNS", "osint_email_dns", "identity"),
            ("Phone", "osint_phone_basic", "identity"),
            ("GitHub User", "osint_github_user", "identity"),
            ("جستجوی وب", "web_search", "search"),
            ("گزارش یکپارچه", "osint_unified_report", "domain"),
            ("OSINT Search", "osint_google", "search"),
            ("Reddit", "osint_reddit", "search"),
            ("Wikipedia", "osint_wikipedia", "search"),
            ("تحقیق سریع", "osint_quick", "search"),
            ("تحقیق کامل", "osint_dossier", "extra"),
            ("گزارش OSINT", "osint_report", "extra"),
        ]
        self._osint_tool_widgets = []
        self._osint_rebuild_tools()

        # Search options strip
        srow = ctk.CTkFrame(fr, fg_color="transparent")
        srow.grid(row=4, column=0, sticky="ew", pady=4)
        ctk.CTkLabel(srow, text="نتایج جستجو:", font=_f(11), text_color=UI["muted"]).pack(side="left", padx=(4, 4))
        self.osint_max_results = ctk.CTkOptionMenu(srow, values=["5", "8", "12", "15"], width=70, height=28)
        self.osint_max_results.set("8")
        self.osint_max_results.pack(side="left", padx=2)
        self.osint_use_cache = ctk.CTkCheckBox(srow, text="کش جستجو", font=_f(11))
        self.osint_use_cache.select()
        self.osint_use_cache.pack(side="left", padx=10)
        ctk.CTkButton(srow, text="پاک‌سازی خروجی", width=110, height=28, fg_color=UI["panel"], command=self._osint_clear_out).pack(side="right", padx=4)
        ctk.CTkButton(srow, text="تاریخچه", width=80, height=28, fg_color=UI["panel"], command=self._osint_show_history).pack(side="right", padx=4)

        self.osint_progress = ctk.CTkProgressBar(fr, height=4, progress_color=UI["accent"])
        self.osint_progress.grid(row=5, column=0, sticky="ew")
        self.osint_progress.set(0)
        try:
            self.osint_progress.grid_remove()
        except Exception:
            pass

        # Output + side history
        body = ctk.CTkFrame(fr, fg_color="transparent")
        body.grid(row=6, column=0, sticky="nsew", pady=(6, 0))
        fr.grid_rowconfigure(6, weight=1)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.osint_out = ctk.CTkTextbox(
            body, font=_f(12), fg_color=UI.get("panel2", UI["panel"]),
            border_width=1, border_color=UI.get("border", "#334155"), wrap="word",
        )
        self.osint_out.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.osint_out.insert("1.0", "هدف را وارد کنید و یک ابزار را انتخاب کنید.\nEnter = تحقیق کامل (dossier)\n")
        try:
            self._bind_clipboard(self.osint_out)
        except Exception:
            pass

        side = ctk.CTkFrame(body, fg_color=UI["card"], corner_radius=12)
        side.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(side, text="⏱ تاریخچه نشست", font=_f(12, "bold")).pack(anchor="w", padx=10, pady=(10, 4))
        self.osint_hist_box = ctk.CTkScrollableFrame(side, fg_color="transparent")
        self.osint_hist_box.pack(fill="both", expand=True, padx=6, pady=4)
        ctk.CTkLabel(
            side,
            text="فقط منابع عمومی\nتحقیق با مجوز",
            text_color=UI["muted"], font=_f(10), justify="left",
        ).pack(anchor="w", padx=10, pady=(4, 10))

        self._osint_history: list[dict] = []
        self._osint_running = False

    def _osint_set_cat(self, cid: str):
        self._osint_cat.set(cid)
        for k, b in self._osint_cat_btns.items():
            if k == cid:
                b.configure(fg_color=UI["accent"], text_color="#0a0a0a")
            else:
                b.configure(fg_color=UI["panel"], text_color=("gray90", "gray10"))
        self._osint_rebuild_tools()

    def _osint_rebuild_tools(self):
        for w in getattr(self, "_osint_tool_widgets", []) or []:
            try:
                w.destroy()
            except Exception:
                pass
        self._osint_tool_widgets = []
        cat = "all"
        try:
            cat = self._osint_cat.get() or "all"
        except Exception:
            pass
        fr = self._osint_btns_fr
        # wrap buttons
        wrap = ctk.CTkFrame(fr, fg_color="transparent")
        wrap.pack(fill="x", padx=8, pady=8)
        self._osint_tool_widgets.append(wrap)
        n = 0
        for lab, tool, c in self._osint_tool_defs:
            if cat != "all" and c != cat:
                continue
            b = ctk.CTkButton(
                wrap, text=lab, height=30, width=108, corner_radius=8, font=_f(11),
                fg_color=UI["panel"], hover_color=UI.get("nav_hover", "#1e293b"),
                command=lambda t=tool: self._osint_run(t),
            )
            b.grid(row=n // 6, column=n % 6, padx=3, pady=3, sticky="ew")
            n += 1
        if n == 0:
            ctk.CTkLabel(wrap, text="ابزاری در این گروه نیست", text_color=UI["muted"]).pack(pady=8)

    def _osint_update_type(self):
        t = ""
        try:
            t = (self.osint_target.get() or "").strip()
        except Exception:
            pass
        kind = _detect_target_type(t)
        labels = {
            "empty": "نوع: —",
            "url": "نوع: URL",
            "email": "نوع: ایمیل",
            "ip": "نوع: IP",
            "phone": "نوع: تلفن",
            "domain": "نوع: دامنه",
            "username": "نوع: یوزر",
            "query": "نوع: عبارت",
        }
        try:
            self.osint_type_lbl.configure(text=labels.get(kind, "نوع: —"))
        except Exception:
            pass

    def _osint_normalize_target(self, tool: str, target: str) -> str:
        t = (target or "").strip()
        kind = _detect_target_type(t)
        if tool in ("osint_http_probe", "osint_favicon_hash", "osint_wayback") and kind == "domain":
            return "https://" + t
        if tool in ("osint_dns_all", "osint_whois", "osint_ssl_cert", "osint_crtsh", "osint_domain_graph", "osint_robots") and kind == "url":
            try:
                from urllib.parse import urlparse
                host = urlparse(t).hostname or t
                return host
            except Exception:
                return t
        return t

    def _osint_run(self, tool: str):
        if getattr(self, "_osint_running", False):
            if messagebox:
                messagebox.showinfo("OSINT", "یک عملیات در جریان است.")
            return
        target = ""
        try:
            target = (self.osint_target.get() or "").strip()
        except Exception:
            pass
        if not target:
            if messagebox:
                messagebox.showwarning("OSINT", "هدف یا عبارت جستجو را وارد کنید.")
            return

        target = self._osint_normalize_target(tool, target)
        max_results = 8
        try:
            max_results = int(self.osint_max_results.get() or 8)
        except Exception:
            pass
        use_cache = True
        try:
            use_cache = bool(self.osint_use_cache.get())
        except Exception:
            pass

        # Build args
        meta = _TOOL_ARG.get(tool, ("target", None))
        arg_key = meta[0]
        args: dict[str, Any] = {arg_key: target}
        if tool in ("web_search", "osint_google", "osint_web_search", "osint_reddit", "osint_wikipedia", "osint_quick", "osint_search"):
            args = {"query": target, "max_results": max_results}
            if tool == "web_search":
                args["use_cache"] = use_cache
        elif tool == "osint_ssl_cert":
            args = {"host": target, "port": 443}
        elif tool == "osint_username_parallel":
            args = {"username": target}
        elif tool == "osint_phone_basic":
            args = {"number": target}
        elif tool in ("osint_email_full", "osint_email", "osint_email_dns", "osint_email_analyze", "osint_email_trace"):
            args = {"email": target}
        elif tool == "osint_email_domain":
            args = {"domain_or_email": target}
        elif tool == "osint_email_headers":
            args = {"raw_headers": target}
        elif tool in ("osint_username_full", "osint_username", "osint_username_parallel",
                     "osint_social_footprint", "osint_social_graph",
                     "osint_github_network", "osint_reddit_user"):
            args = {"username": target}
        elif tool in ("osint_dns_all", "osint_whois", "osint_rdap", "osint_robots", "osint_domain_graph", "osint_crtsh"):
            args = {"domain": target} if "host" not in arg_key else {arg_key: target}
            if tool == "osint_rdap":
                args = {"target": target}
            if tool in ("osint_dns_all", "osint_whois", "osint_robots", "osint_domain_graph", "osint_crtsh"):
                args = {"domain": target}
        elif tool in ("osint_ip_geo", "osint_reverse_dns", "osint_asn"):
            args = {"ip": target} if tool != "osint_asn" else {"target": target}
            if tool == "osint_ip_geo":
                args = {"ip": target}
            if tool == "osint_reverse_dns":
                args = {"ip": target}
        elif tool == "osint_http_probe":
            args = {"url": target if target.startswith("http") else "https://" + target}
        elif tool == "osint_github_user":
            args = {"username": target}

        tool_name = tool
        # aliases
        if tool == "osint_reddit":
            tool_name = "osint_reddit"  # may map to osint_reddit_search via registry
        # try common registry names
        alias_try = [tool_name]
        if tool_name == "osint_reddit":
            alias_try = ["osint_reddit", "osint_reddit_search"]
        if tool_name == "osint_whois":
            alias_try = ["osint_whois", "osint_whois_text"]
        if tool_name in ("osint_email_full", "osint_email"):
            alias_try = ["osint_email_full", "osint_email"]
        if tool_name in ("osint_username_full", "osint_username"):
            alias_try = ["osint_username_full", "osint_username", "osint_username_parallel"]
        if tool_name == "osint_dns_all":
            alias_try = ["osint_dns_all", "osint_dns"]

        self._osint_running = True
        try:
            self.osint_out.configure(state="normal")
            self.osint_out.delete("1.0", "end")
            self.osint_out.insert("end", f"▶ {tool_name} → {target}\nلطفاً صبر کنید…\n")
            self.osint_out.configure(state="disabled")
        except Exception:
            pass
        try:
            self.osint_progress.grid()
            self.osint_progress.start()
        except Exception:
            pass
        try:
            self.set_status(f"OSINT: {tool_name}")
        except Exception:
            pass

        def work():
            res = {"ok": False, "error": "no tool"}
            last_err = None
            for name in alias_try:
                try:
                    res = run_ui_tool(name, args)
                    if isinstance(res, dict) and (res.get("ok") or res.get("results") or res.get("error") != "unknown tool"):
                        # if unknown tool style, continue
                        err = str(res.get("error") or "")
                        if "unknown" in err.lower() or "not found" in err.lower():
                            last_err = err
                            continue
                        break
                except Exception as e:
                    last_err = str(e)
                    res = {"ok": False, "error": str(e)}
            if last_err and not res.get("ok") and not res.get("results"):
                res.setdefault("error", last_err)

            try:
                text = format_osint_result(res)
            except Exception:
                text = json.dumps(res, ensure_ascii=False, indent=2)

            def done():
                self._osint_running = False
                try:
                    self.osint_progress.stop()
                    self.osint_progress.grid_remove()
                except Exception:
                    pass
                try:
                    self.osint_out.configure(state="normal")
                    self.osint_out.delete("1.0", "end")
                    self.osint_out.insert("end", text[:150000])
                    self.osint_out.configure(state="disabled")
                except Exception:
                    pass
                ok = bool(res.get("ok") or res.get("results"))
                try:
                    self.set_status("OSINT تمام شد" if ok else "OSINT خطا/خالی")
                except Exception:
                    pass
                # history
                try:
                    entry = {
                        "ts": datetime.now().strftime("%H:%M:%S"),
                        "tool": tool_name,
                        "target": target[:80],
                        "ok": ok,
                    }
                    self._osint_history.append(entry)
                    self._osint_push_hist(entry)
                except Exception:
                    pass

            try:
                self.after(0, done)
            except Exception:
                done()

        threading.Thread(target=work, daemon=True).start()

    def _osint_push_hist(self, entry: dict):
        if not hasattr(self, "osint_hist_box"):
            return
        try:
            mark = "✓" if entry.get("ok") else "·"
            line = f"{mark} {entry.get('ts')}  {entry.get('tool')}"
            b = ctk.CTkButton(
                self.osint_hist_box,
                text=line[:48],
                height=26,
                fg_color=UI["panel"],
                font=_f(10),
                anchor="w",
                command=lambda e=entry: self._osint_hist_reuse(e),
            )
            b.pack(fill="x", pady=2)
        except Exception:
            pass

    def _osint_hist_reuse(self, entry: dict):
        try:
            self.osint_target.delete(0, "end")
            self.osint_target.insert(0, entry.get("target") or "")
            self._osint_update_type()
        except Exception:
            pass

    def _osint_show_history(self):
        hist = getattr(self, "_osint_history", []) or []
        if not hist:
            if messagebox:
                messagebox.showinfo("تاریخچه", "هنوز عملیاتی ثبت نشده.")
            return
        lines = [f"{'✓' if h.get('ok') else '·'}  {h.get('ts')}  {h.get('tool')}  {h.get('target')}" for h in hist[-40:]]
        if messagebox:
            messagebox.showinfo("تاریخچه OSINT", "\n".join(reversed(lines))[:3500])

    def _osint_clear_out(self):
        try:
            self.osint_out.configure(state="normal")
            self.osint_out.delete("1.0", "end")
            self.osint_out.insert("1.0", "خروجی پاک شد.\n")
            self.osint_out.configure(state="disabled")
        except Exception:
            pass

    def _osint_copy_out(self):
        try:
            self.osint_out.configure(state="normal")
            text = self.osint_out.get("1.0", "end-1c")
            self.osint_out.configure(state="disabled")
            self.clipboard_clear()
            self.clipboard_append(text)
            self.set_status("نتیجه OSINT کپی شد")
        except Exception as e:
            self.set_status(f"کپی: {e}")

    def _osint_save_report(self):
        target = ""
        try:
            target = (self.osint_target.get() or "target").strip()
        except Exception:
            target = "target"
        try:
            raw = self.osint_out.get("1.0", "end").strip()
        except Exception:
            raw = ""
        try:
            data = json.loads(raw) if raw.startswith("{") else {"raw": raw}
        except Exception:
            data = {"raw": raw}
        name = f"ui_{int(datetime.now().timestamp())}"
        res = run_ui_tool(
            "generate_osint_report",
            {"name": name, "target": target, "data_json": data},
        )
        if not res.get("ok"):
            # fallback save
            res = run_ui_tool("save_osint_report", {"name": name, "data": data})
        if messagebox:
            messagebox.showinfo("گزارش", json.dumps(res, ensure_ascii=False, indent=2)[:1500])

    def _osint_export_md(self):
        try:
            raw = self.osint_out.get("1.0", "end").strip()
        except Exception:
            raw = ""
        target = ""
        try:
            target = (self.osint_target.get() or "").strip()
        except Exception:
            pass
        try:
            data = json.loads(raw) if raw.startswith("{") else {"raw": raw}
        except Exception:
            data = {"raw": raw}
        lines = [
            f"# OSINT Report",
            f"- target: `{target}`",
            f"- time: {datetime.now().isoformat(timespec='seconds')}",
            "",
            "```json",
            json.dumps(data, ensure_ascii=False, indent=2)[:50000],
            "```",
            "",
        ]
        # pretty results if search
        results = data.get("results") if isinstance(data, dict) else None
        if isinstance(results, list) and results:
            lines.append("## Results")
            for i, r in enumerate(results, 1):
                if not isinstance(r, dict):
                    continue
                lines.append(f"{i}. **{r.get('title') or ''}**")
                lines.append(f"   - {r.get('url') or ''}")
                if r.get("snippet"):
                    lines.append(f"   - {r.get('snippet')}")
        md = "\n".join(lines)
        out_dir = Path(getattr(self, "ROOT", None) or ".")
        try:
            from config_loader import ROOT
            out_dir = Path(ROOT) / "workspace" / "osint"
        except Exception:
            out_dir = Path("workspace") / "osint"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"report_{int(datetime.now().timestamp())}.md"
        path.write_text(md, encoding="utf-8")
        if messagebox:
            messagebox.showinfo("Markdown", f"ذخیره شد:\n{path}")
        try:
            self.set_status(f"MD: {path}")
        except Exception:
            pass
