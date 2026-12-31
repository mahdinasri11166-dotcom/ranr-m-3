# -*- coding: utf-8 -*-
"""Page builders for AppHub — all navigation buttons must resolve."""
from __future__ import annotations

import json
from pathlib import Path

try:
    import customtkinter as ctk
except Exception:
    ctk = None  # type: ignore

try:
    from tkinter import messagebox, filedialog
except Exception:
    messagebox = filedialog = None  # type: ignore

try:
    from ui_tool_bridge import run_ui_tool
except Exception:
    def run_ui_tool(name, arguments=None):  # type: ignore
        return {"ok": False, "error": "agent_tools unavailable"}

try:
    from config_loader import ROOT, workspace_dir
except Exception:
    ROOT = Path(".")
    def workspace_dir():
        return Path(".")

UI: dict = {
    "bg": "#030712",
    "panel": "#0b1220",
    "panel2": "#111827",
    "card": "#151c2c",
    "card_hover": "#1e293b",
    "border": "#334155",
    "border_soft": "#1e293b",
    "text": "#f8fafc",
    "muted": "#94a3b8",
    "accent": "#a3e635",
    "accent2": "#38bdf8",
    "accent3": "#c084fc",
}
ui_font = None


def bind_ui(ui_dict: dict, font_fn) -> None:
    global UI, ui_font
    UI = ui_dict or UI
    ui_font = font_fn


def _font(size=13, weight="normal"):
    if callable(ui_font):
        try:
            return ui_font(size, weight) if weight != "normal" else ui_font(size)
        except TypeError:
            return ui_font(size)
    return ("Segoe UI", size, weight) if weight != "normal" else ("Segoe UI", size)


def _ui(key, default=None):
    try:
        return UI.get(key, default if default is not None else "#151c2c")
    except Exception:
        return default or "#151c2c"


class HubPagesMixin:
    """مرکز ابزار + خانه + سشن + ترمینال + API + RAG + پلاگین."""

    def _hub_action(self, key: str):
        """مسیریابی دکمه‌های مرکز ابزار — همیشه یک عمل معتبر."""
        actions = {
            "secstatus": "_show_security_status",
            "secinstall": "_auto_install_scanners",
            "searchcache": "_show_search_cache",
            "browsecache": "_show_browser_cache",
            "autolearn": "_show_auto_learn",
            "finetune": "_show_finetune",
            "redteam": "_show_redteam_status",
            "zeroday": "_show_zero_day_status",
            "audit": "_show_audit",
        }
        if key in actions:
            fn = getattr(self, actions[key], None)
            if callable(fn):
                try:
                    fn()
                except Exception as e:
                    if messagebox:
                        messagebox.showerror("ابزار", str(e))
            else:
                if messagebox:
                    messagebox.showinfo("ابزار", f"عملیات «{key}» در این ساخت فعال نیست.")
            return
        # real pages
        try:
            self.show_page(key)
        except Exception as e:
            if messagebox:
                messagebox.showerror("صفحه", f"{key}: {e}")

    def _build_tools_hub_page(self):
        """Professional tools hub: categories, quick-run, install, status."""
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["tools"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(2, weight=1)

        # Header
        head = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=16, border_width=1, border_color=UI.get("border_soft", UI["border"]))
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        head.grid_columnconfigure(0, weight=1)
        top = ctk.CTkFrame(head, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 6))
        ctk.CTkLabel(top, text="🛠  مرکز ابزار", font=_font(20, "bold"), text_color=UI.get("accent", "#a3e635")).pack(side="left")
        self._tools_hub_badge = ctk.CTkLabel(
            top, text="Agent Tools", font=_font(11, "bold"), text_color="#052e16",
            fg_color=UI.get("accent", "#a3e635"), corner_radius=999, height=24, width=100,
        )
        self._tools_hub_badge.pack(side="left", padx=10)

        def _hbtn(text, cmd, **kw):
            b = ctk.CTkButton(top, text=text, height=32, corner_radius=10, font=_font(12), command=cmd, **kw)
            b.pack(side="right", padx=3)
            try:
                from ui_widgets import bind_button_feedback
                bind_button_feedback(b, flash=kw.get("fg_color") or UI.get("accent"), press_ms=60, command=cmd)
            except Exception:
                pass
            return b

        _hbtn("🧰 Toolbox", lambda: self._hub_action("toolbox"), width=100, fg_color=UI["accent"], text_color="#0a0a0a")
        _hbtn("امنیت", lambda: self._hub_action("secstatus"), width=80, fg_color="#1e3a5f")
        _hbtn("ایجنت", lambda: self.show_page("agent"), width=70, fg_color=UI.get("panel2", "#1e293b"))
        _hbtn("تازه‌سازی", self._tools_hub_refresh, width=90, fg_color=UI.get("panel", "#0b1220"))

        # Metrics strip
        metrics = ctk.CTkFrame(fr, fg_color="transparent")
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for i in range(4):
            metrics.grid_columnconfigure(i, weight=1)
        self._tools_m_total = self._tools_hub_metric(metrics, 0, "ابزار Agent", "—")
        self._tools_m_groups = self._tools_hub_metric(metrics, 1, "کارت‌ها", "—")
        self._tools_m_agent = self._tools_hub_metric(metrics, 2, "ایجنت", "—")
        self._tools_m_sec = self._tools_hub_metric(metrics, 3, "وضعیت", "آماده")

        # Body: cards + quick run
        body = ctk.CTkFrame(fr, fg_color="transparent")
        body.grid(row=2, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2)
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)

        search_row = ctk.CTkFrame(left, fg_color=UI["card"], corner_radius=12)
        search_row.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(search_row, text="فیلتر", text_color=UI["muted"]).pack(side="right", padx=8, pady=10)
        self._tools_filter = ctk.CTkEntry(search_row, width=220, height=32, placeholder_text="جستجوی کارت…", font=_font(12))
        self._tools_filter.pack(side="right", padx=8, pady=8)
        self._tools_filter.bind("<KeyRelease>", lambda e: self._filter_tools_cards())
        # category chips
        self._tools_cat = ctk.StringVar(value="all")
        chip_fr = ctk.CTkFrame(search_row, fg_color="transparent")
        chip_fr.pack(side="left", padx=8)
        for cid, clabel in (("all", "همه"), ("agent", "ایجنت"), ("intel", "اطلاعات"), ("sec", "امنیت"), ("sys", "سیستم"), ("learn", "یادگیری")):
            ctk.CTkButton(
                chip_fr, text=clabel, width=64, height=28, corner_radius=14, font=_font(11),
                fg_color=UI["accent"] if cid == "all" else UI.get("panel2", "#1e293b"),
                text_color="#0a0a0a" if cid == "all" else ("gray90", "gray10"),
                command=lambda c=cid: self._tools_set_category(c),
            ).pack(side="left", padx=2)

        scroll = ctk.CTkScrollableFrame(left, fg_color="transparent")
        scroll.grid(row=1, column=0, sticky="nsew")
        scroll.grid_columnconfigure((0, 1, 2), weight=1)

        cards = [
            ("ایجنت هوشمند", "اجرای خودکار ابزار با دستور فارسی", "agent", UI["accent"], "agent"),
            ("ARTEX", "عملیات خودران با تأیید", "artex", "#2dd4bf", "agent"),
            ("ترمینال", "دستورات سریع و شل سبک", "term", UI.get("accent2", "#38bdf8"), "sys"),
            ("OSINT", "دامنه، وب، ایمیل، شبکه اجتماعی", "osint", "#38bdf8", "intel"),
            ("دانش / RAG", "جستجو و ایندکس کتاب‌ها", "rag", "#a78bfa", "intel"),
            ("Git", "وضعیت و عملیات مخزن", "git", "#fb923c", "sys"),
            ("پلاگین‌ها", "ابزارهای سفارشی workspace", "plugins", "#f472b6", "sys"),
            ("Doctor", "عیب‌یابی نصب و وابستگی‌ها", "doctor", "#94a3b8", "sys"),
            ("امنیت / اسکن", "Nmap، Nuclei، ffuf و …", "secstatus", "#ef4444", "sec"),
            ("نصب اسکنرها", "دانلود خودکار ابزارهای متن‌باز", "secinstall", "#f97316", "sec"),
            ("نصب ابزار (لیست)", "آمار · فیلتر · لاگ · نصب پیشنهادی", "toolbox", "#22c55e", "sec"),
            ("API محلی", "OpenAI-compatible روی 8787", "api", "#2dd4bf", "sys"),
            ("کش جستجو", "لیست / پاک‌سازی کش وب", "searchcache", "#38bdf8", "sys"),
            ("کش مرورگر", "Chrome/Edge/Firefox", "browsecache", "#a78bfa", "sys"),
            ("یادگیری خودکار", "صف و دیتاست", "autolearn", "#f472b6", "learn"),
            ("مسیر وزن (LoRA)", "آماده‌سازی fine-tune", "finetune", "#e879f9", "learn"),
            ("رشد وزن / تخصص", "چت · وب · یوتیوب · کتاب → LoRA", "finetune", "#a3e635", "learn"),
            ("آزمایشگاه", "BeEF، NetExec، …", "redteam", "#a855f7", "sec"),
            ("مدل‌ها", "بارگذاری GGUF / HF / ONNX", "models", "#a3e635", "sys"),
            ("تنظیمات", "تم، کش، ابر، یادگیری", "settings", "#64748b", "sys"),
        ]
        self._tools_cards = []
        self._tools_card_meta = []  # (title, desc, key, color, cat)
        for i, (title, desc, key, color, cat) in enumerate(cards):
            r, c = divmod(i, 3)
            card = ctk.CTkFrame(scroll, fg_color=UI["card"], corner_radius=14, border_width=1, border_color=UI.get("border_soft", UI["border"]))
            card.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)
            ctk.CTkLabel(card, text=title, font=_font(14, "bold"), anchor="e").pack(anchor="e", padx=14, pady=(12, 2))
            ctk.CTkLabel(card, text=desc, text_color=UI["muted"], font=_font(11), anchor="e", wraplength=200, justify="right").pack(anchor="e", padx=14, pady=(0, 8))
            ctk.CTkButton(
                card, text="باز کردن", height=32, corner_radius=10,
                fg_color=color, text_color="#0a0a0a",
                command=lambda k=key: self._hub_action(k),
            ).pack(anchor="e", padx=14, pady=(0, 12))
            self._tools_cards.append((card, title, desc, key))
            self._tools_card_meta.append((title, desc, key, color, cat, card))

        # Right: quick run + catalog
        right = ctk.CTkFrame(body, fg_color=UI["card"], corner_radius=14, border_width=1, border_color=UI.get("border_soft", UI["border"]))
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(4, weight=1)
        ctk.CTkLabel(right, text="⚡ اجرای سریع ابزار", font=_font(14, "bold")).pack(anchor="e", padx=12, pady=(12, 4))
        ctk.CTkLabel(right, text="نام ابزار Agent + آرگومان JSON", text_color=UI["muted"], font=_font(11)).pack(anchor="e", padx=12)

        self._tools_run_name = ctk.CTkEntry(right, placeholder_text="مثلاً web_search یا list_dir", height=34)
        self._tools_run_name.pack(fill="x", padx=12, pady=6)
        self._tools_run_args = ctk.CTkEntry(right, placeholder_text='آرگومان JSON اختیاری: {"query":"..."}', height=34)
        self._tools_run_args.pack(fill="x", padx=12, pady=4)
        run_row = ctk.CTkFrame(right, fg_color="transparent")
        run_row.pack(fill="x", padx=12, pady=6)
        ctk.CTkButton(run_row, text="اجرا (با تأیید)", height=34, fg_color=UI["accent"], text_color="#0a0a0a",
                      command=lambda: self._tools_quick_run(gated=True)).pack(side="right", padx=3)
        ctk.CTkButton(run_row, text="اجرا مستقیم", height=34, fg_color=UI.get("panel2", "#1e293b"),
                      command=lambda: self._tools_quick_run(gated=False)).pack(side="right", padx=3)
        ctk.CTkButton(run_row, text="لیست ابزار", height=34, fg_color=UI.get("panel", "#0b1220"),
                      command=self._tools_list_agent_tools).pack(side="right", padx=3)

        ctk.CTkLabel(right, text="خروجی", font=_font(12, "bold")).pack(anchor="e", padx=12, pady=(8, 2))
        self._tools_run_out = ctk.CTkTextbox(right, height=220, font=_font(11), fg_color=UI.get("panel2", "#0f172a"), wrap="word")
        self._tools_run_out.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        try:
            self._bind_clipboard(self._tools_run_out)
        except Exception:
            pass
        self._tools_run_out.insert("1.0", "از اینجا می‌توانید هر ابزار ثبت‌شده در Agent را اجرا کنید.\nمثال: web_search با {\"query\":\"python\"}\n")

        try:
            self.after(300, self._tools_hub_refresh)
        except Exception:
            pass

    def _tools_hub_metric(self, parent, col, label, value):
        tile = ctk.CTkFrame(parent, fg_color=UI["card"], corner_radius=12, border_width=1, border_color=UI.get("border_soft", UI["border"]))
        tile.grid(row=0, column=col, sticky="ew", padx=4)
        ctk.CTkLabel(tile, text=label, text_color=UI["muted"], font=_font(11)).pack(anchor="e", padx=12, pady=(10, 0))
        val = ctk.CTkLabel(tile, text=value, text_color=UI.get("accent", "#a3e635"), font=_font(16, "bold"))
        val.pack(anchor="e", padx=12, pady=(2, 10))
        return val

    def _tools_set_category(self, cat: str) -> None:
        self._tools_cat.set(cat)
        self._filter_tools_cards()

    def _filter_tools_cards(self) -> None:
        q = ""
        try:
            q = (self._tools_filter.get() or "").strip().lower()
        except Exception:
            pass
        cat = "all"
        try:
            cat = self._tools_cat.get() if hasattr(self, "_tools_cat") else "all"
        except Exception:
            pass
        meta = getattr(self, "_tools_card_meta", None)
        if not meta:
            # fallback old structure
            for card, title, desc, key in getattr(self, "_tools_cards", []):
                show = (not q) or q in title.lower() or q in desc.lower() or q in key.lower()
                try:
                    if show:
                        card.grid()
                    else:
                        card.grid_remove()
                except Exception:
                    pass
            return
        shown = 0
        for title, desc, key, color, ccat, card in meta:
            show = True
            if cat and cat != "all" and ccat != cat:
                show = False
            if show and q and not (q in title.lower() or q in desc.lower() or q in key.lower() or q in ccat.lower()):
                show = False
            try:
                if show:
                    card.grid()
                    shown += 1
                else:
                    card.grid_remove()
            except Exception:
                pass
        try:
            self._tools_m_groups.configure(text=str(shown))
        except Exception:
            pass

    def _tools_hub_refresh(self) -> None:
        try:
            from tool_manager import get_tool_manager
            cat = get_tool_manager().catalog()
            n = cat.get("count") or len(cat.get("names") or [])
            self._tools_m_total.configure(text=str(n))
            try:
                self._tools_hub_badge.configure(text=f"{n} tools")
            except Exception:
                pass
        except Exception:
            try:
                self._tools_m_total.configure(text="?")
            except Exception:
                pass
        try:
            n_cards = len(getattr(self, "_tools_card_meta", None) or getattr(self, "_tools_cards", []) or [])
            self._tools_m_groups.configure(text=str(n_cards))
        except Exception:
            pass
        try:
            self._tools_m_agent.configure(text="ON" if getattr(self, "agent_mode", True) else "OFF")
        except Exception:
            pass
        try:
            self._tools_m_sec.configure(text="آماده")
        except Exception:
            pass

    def _tools_quick_run(self, gated: bool = True) -> None:
        import json as _json
        name = ""
        try:
            name = (self._tools_run_name.get() or "").strip()
        except Exception:
            pass
        if not name:
            self._tools_run_out_write("نام ابزار را وارد کنید.")
            return
        args = {}
        try:
            raw = (self._tools_run_args.get() or "").strip()
            if raw:
                args = _json.loads(raw)
                if not isinstance(args, dict):
                    self._tools_run_out_write("آرگومان باید JSON object باشد.")
                    return
        except Exception as e:
            self._tools_run_out_write(f"JSON نامعتبر: {e}")
            return
        self._tools_run_out_write(f"… اجرا {name} gated={gated}")
        try:
            from tool_manager import get_tool_manager
            tm = get_tool_manager()
            approve = None
            if gated and hasattr(self, "_ask_tool_approval"):
                approve = lambda n, a: self._ask_tool_approval(n, a)
            elif gated and messagebox:
                approve = lambda n, a: bool(messagebox.askyesno("تأیید ابزار", f"{n}\n{a}"))
            res = tm.run(name, args, gated=gated, skip_approval=not gated, approve_fn=approve)
            self._tools_run_out_write(_json.dumps(res, ensure_ascii=False, indent=2, default=str)[:8000])
        except Exception as e:
            self._tools_run_out_write(f"خطا: {e}")

    def _tools_list_agent_tools(self) -> None:
        try:
            from tool_manager import get_tool_manager
            cat = get_tool_manager().catalog()
            names = cat.get("names") or []
            # force load
            if not names and hasattr(get_tool_manager(), "list_tools"):
                info = get_tool_manager().list_tools()
                names = info.get("names") or []
            text = f"تعداد: {len(names)}\n" + "\n".join(sorted(names)[:400])
            if len(names) > 400:
                text += f"\n… +{len(names)-400} بیشتر"
            self._tools_run_out_write(text)
            try:
                self._tools_m_total.configure(text=str(len(names)))
            except Exception:
                pass
        except Exception as e:
            self._tools_run_out_write(str(e))

    def _tools_run_out_write(self, text: str) -> None:
        try:
            self._tools_run_out.delete("1.0", "end")
            self._tools_run_out.insert("1.0", str(text))
        except Exception:
            pass


    def _build_plugins_page(self):
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["plugins"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=14)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(head, text="🔌  پلاگین‌ها", font=_font(18, "bold")).pack(side="left", padx=16, pady=12)
        ctk.CTkButton(head, text="تازه‌سازی", width=90, command=self._plugins_refresh).pack(side="right", padx=8, pady=10)
        ctk.CTkButton(head, text="نمونه echo", width=100, fg_color=UI["panel"], command=self._plugins_ensure_sample).pack(side="right", padx=4, pady=10)
        ctk.CTkButton(head, text="پوشه plugins", width=110, fg_color=UI["panel"], command=self._plugins_open_dir).pack(side="right", padx=4, pady=10)

        self._plugins_list = ctk.CTkScrollableFrame(fr, fg_color="transparent")
        self._plugins_list.grid(row=1, column=0, sticky="nsew")
        self._plugins_status = ctk.CTkLabel(fr, text="", text_color=UI["muted"], font=_font(11))
        self._plugins_status.grid(row=2, column=0, sticky="w", pady=4)
        try:
            self.after(200, self._plugins_refresh)
        except Exception:
            self._plugins_refresh()

    def _plugins_open_dir(self):
        import os, subprocess
        d = Path(ROOT) / "workspace" / "plugins"
        d.mkdir(parents=True, exist_ok=True)
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(d))
            else:
                subprocess.Popen(["xdg-open", str(d)])
        except Exception as e:
            if messagebox:
                messagebox.showerror("plugins", str(e))

    def _plugins_ensure_sample(self):
        try:
            try:
                from plugin_system import plugin_list_rich
                res = plugin_list_rich()
            except Exception:
                res = run_ui_tool("plugin_list", {})
            # ensure sample via plugin system
            try:
                from plugin_system import ensure_sample_plugin
                ensure_sample_plugin()
            except Exception:
                pass
            self._plugins_refresh()
            if messagebox:
                messagebox.showinfo("پلاگین", "نمونه echo بررسی/ساخته شد.")
        except Exception as e:
            if messagebox:
                messagebox.showerror("پلاگین", str(e))

    def _plugins_refresh(self):
        if not hasattr(self, "_plugins_list"):
            return
        for w in self._plugins_list.winfo_children():
            w.destroy()
        try:
            res = run_ui_tool("plugin_list", {})
        except Exception as e:
            res = {"ok": False, "error": str(e)}
        items = res.get("plugins") or res.get("items") or []
        if isinstance(res, dict) and not items and res.get("ok") is not False:
            # maybe list is top-level list
            if isinstance(res.get("list"), list):
                items = res["list"]
        if not items:
            ctk.CTkLabel(
                self._plugins_list,
                text="پلاگینی نیست. «نمونه echo» را بزنید یا در workspace/plugins اضافه کنید.",
                text_color=UI["muted"], font=_font(13),
            ).pack(pady=24)
            try:
                self._plugins_status.configure(text=json.dumps(res, ensure_ascii=False)[:200])
            except Exception:
                pass
            return
        for it in items:
            if not isinstance(it, dict):
                it = {"id": str(it), "name": str(it)}
            pid = it.get("id") or it.get("name") or "?"
            card = ctk.CTkFrame(self._plugins_list, fg_color=UI["card"], corner_radius=12)
            card.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(card, text=str(it.get("name") or pid), font=_font(14, "bold")).pack(side="left", padx=12, pady=10)
            ctk.CTkLabel(card, text=str(pid), text_color=UI["muted"], font=_font(11)).pack(side="left", padx=6)
            ctk.CTkButton(
                card, text="اجرا", width=70, height=28, fg_color=UI["accent"], text_color="#0a0a0a",
                command=lambda i=pid: self._plugins_run(i),
            ).pack(side="right", padx=10, pady=8)
        try:
            self._plugins_status.configure(text=f"{len(items)} پلاگین")
        except Exception:
            pass

    def _plugins_run(self, plugin_id: str):
        try:
            res = run_ui_tool("plugin_run", {"plugin_id": plugin_id, "arguments": {}})
            if messagebox:
                messagebox.showinfo("اجرای پلاگین", json.dumps(res, ensure_ascii=False, indent=2)[:3000])
        except Exception as e:
            if messagebox:
                messagebox.showerror("پلاگین", str(e))

    def _build_rag_page(self):
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["rag"] = fr
        fr.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=14)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(head, text="📚  دانش / RAG", font=_font(18, "bold")).pack(side="left", padx=16, pady=12)
        ctk.CTkButton(head, text="ساخت ایندکس", width=110, fg_color=UI["accent"], text_color="#0a0a0a",
                      command=self._rag_build).pack(side="right", padx=8, pady=10)
        ctk.CTkButton(head, text="وضعیت", width=80, fg_color=UI["panel"],
                      command=self._rag_show_status).pack(side="right", padx=4, pady=10)
        ctk.CTkButton(head, text="افزودن فایل", width=100, fg_color=UI["panel"],
                      command=self._rag_add_files).pack(side="right", padx=4, pady=10)
        ctk.CTkButton(head, text="پوشه books", width=100, fg_color=UI["panel"],
                      command=self._rag_open_books).pack(side="right", padx=4, pady=10)

        box = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=12)
        box.grid(row=1, column=0, sticky="ew", pady=6)
        ctk.CTkLabel(box, text="جستجو در دانش محلی", font=_font(14, "bold")).pack(anchor="w", padx=12, pady=(12, 4))
        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=8)
        self._rag_query = ctk.CTkEntry(row, height=34, placeholder_text="عبارت جستجو…", font=_font(13))
        self._rag_query.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(row, text="جستجو", width=90, command=self._rag_search).pack(side="left")
        self._rag_out = ctk.CTkTextbox(fr, height=320, fg_color=UI.get("panel2", UI["panel"]), corner_radius=10)
        self._rag_out.grid(row=2, column=0, sticky="nsew", pady=8)
        fr.grid_rowconfigure(2, weight=1)
        self._rag_out.insert("1.0", "ایندکس را بسازید، سپس جستجو کنید.\nفایل‌ها را در پوشه books بگذارید.\n")


    def _rag_show_status(self):
        try:
            from rag_local import rag_status
            st = rag_status()
            lines = [
                "وضعیت دانش / RAG",
                "ایندکس‌شده: %s" % st.get("indexed"),
                "تعداد chunk: %s" % (st.get("chunks") or 0),
                "منابع: %s" % (st.get("sources") or 0),
                "فایل‌های books: %s" % (st.get("books_files") or 0),
                "مسیر ایندکس: %s" % (st.get("path") or "—"),
                "",
                "منابع:",
            ]
            for s in (st.get("source_list") or [])[:25]:
                lines.append("  • %s" % s)
            if hasattr(self, "_rag_out"):
                self._rag_out.delete("1.0", "end")
                self._rag_out.insert("1.0", "\n".join(lines))
            else:
                if messagebox:
                    messagebox.showinfo("RAG", "\n".join(lines))
        except Exception as e:
            if messagebox:
                messagebox.showerror("RAG", str(e))

    def _rag_add_files(self):
        try:
            from tkinter import filedialog
            paths = filedialog.askopenfilenames(
                title="افزودن به دانش (books)",
                filetypes=[
                    ("متون و اسناد", "*.txt *.md *.pdf *.json *.csv *.log"),
                    ("همه", "*.*"),
                ],
            )
            if not paths:
                return
            import shutil
            dest = Path(ROOT) / "books"
            dest.mkdir(parents=True, exist_ok=True)
            n = 0
            for src in paths:
                try:
                    shutil.copy2(src, dest / Path(src).name)
                    n += 1
                except Exception:
                    pass
            if messagebox:
                messagebox.showinfo(
                    "RAG",
                    "%d فایل کپی شد.\nبرای اعمال، «ساخت ایندکس» را بزنید." % n,
                )
            try:
                self._rag_show_status()
            except Exception:
                pass
        except Exception as e:
            if messagebox:
                messagebox.showerror("RAG", str(e))

    def _rag_open_books(self):
        import os, subprocess
        d = Path(ROOT) / "books"
        d.mkdir(parents=True, exist_ok=True)
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(d))
            else:
                subprocess.Popen(["xdg-open", str(d)])
        except Exception as e:
            if messagebox:
                messagebox.showerror("books", str(e))

    def _rag_build(self):
        try:
            self._rag_out.delete("1.0", "end")
            self._rag_out.insert("1.0", "در حال ساخت ایندکس…\n")
            try:
                res = run_ui_tool("rag_build_index", {"max_docs": 600})
            except Exception:
                res = run_ui_tool("rag_build_index", {"max_docs": 600})
            self._rag_out.insert("end", json.dumps(res, ensure_ascii=False, indent=2)[:4000])
        except Exception as e:
            if messagebox:
                messagebox.showerror("RAG", str(e))

    def _rag_search(self):
        try:
            q = (self._rag_query.get() or "").strip()
            if not q:
                if messagebox:
                    messagebox.showinfo("RAG", "عبارت جستجو را وارد کنید.")
                return
            try:
                res = run_ui_tool("rag_local_search", {"query": q, "top_k": 8})
            except Exception:
                res = run_ui_tool("rag_local_search", {"query": q, "top_k": 8})
            self._rag_out.delete("1.0", "end")
            lines = [f"پرس‌وجو: {q}", f"نتایج: {res.get('count', 0)}", ""]
            for i, hit in enumerate(res.get("results") or [], 1):
                if not isinstance(hit, dict):
                    continue
                lines.append(f"{i}. {hit.get('citation') or hit.get('source_name') or ''}  score={hit.get('score')}")
                lines.append(f"   منبع: {hit.get('source')}")
                lines.append(f"   {(hit.get('snippet') or '')[:280]}")
                lines.append("")
            if res.get("sources_used"):
                lines.append("منابع استفاده‌شده:")
                for s in res.get("sources_used") or []:
                    lines.append(f"  • {s}")
            lines.append("")
            lines.append("--- JSON ---")
            lines.append(json.dumps(res, ensure_ascii=False, indent=2)[:4000])
            self._rag_out.insert("1.0", "\n".join(lines))
        except Exception as e:
            if messagebox:
                messagebox.showerror("RAG", str(e))

    def _build_home_page(self):
        """سه ستون حرفه‌ای: چت | مدل‌ها | ابزارها + وضعیت."""
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["home"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(1, weight=1)

        head = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=16)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(head, text="Elf Ranr", font=_font(22, "bold"), text_color=UI.get("accent", "#a3e635")).pack(side="right", padx=16, pady=12)
        ctk.CTkLabel(head, text="خانه · دسترسی سریع", font=_font(13), text_color=UI["muted"]).pack(side="right", padx=4, pady=12)

        body = ctk.CTkFrame(fr, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew")
        for i in range(3):
            body.grid_columnconfigure(i, weight=1)
        body.grid_rowconfigure(0, weight=1)

        def _card(parent, title, subtitle, page, color, btn="ورود"):
            card = ctk.CTkFrame(
                parent, fg_color=UI["card"], corner_radius=18,
                border_width=1, border_color=UI.get("border_soft", UI["border"]),
            )
            ctk.CTkLabel(card, text=title, font=_font(18, "bold"), text_color=color).pack(anchor="e", padx=16, pady=(18, 4))
            ctk.CTkLabel(card, text=subtitle, font=_font(12), text_color=UI["muted"], wraplength=220, justify="right").pack(anchor="e", padx=16, pady=4)
            ctk.CTkButton(
                card, text=btn, height=36, fg_color=color, text_color="#0a0a0a",
                command=lambda pg=page: self.show_page(pg),
            ).pack(anchor="e", padx=16, pady=(12, 18))
            return card

        c1 = _card(body, "💬  چت", "گفتگو با مدل · وب+دانش · ایجنت · تاریخچه", "chat", UI.get("accent", "#a3e635"))
        c1.grid(row=0, column=2, sticky="nsew", padx=6)
        c2 = _card(body, "🧠  مدل‌ها", "لود GGUF · Hugging Face · preset سرعت/کیفیت", "models", UI.get("accent2", "#38bdf8"))
        c2.grid(row=0, column=1, sticky="nsew", padx=6)
        c3 = _card(body, "🧰  ابزارها", "۸۵+ ابزار · پلاگین · OSINT · سیستم", "tools_hub", UI.get("accent", "#a78bfa") if False else "#a78bfa")
        c3.grid(row=0, column=0, sticky="nsew", padx=6)

        foot = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=14)
        foot.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        foot.grid_columnconfigure(0, weight=1)
        self._home_status = ctk.CTkLabel(foot, text="آماده", font=_font(13, "bold"), text_color=UI["accent"])
        self._home_status.pack(side="right", padx=16, pady=10)
        self._home_detail = ctk.CTkLabel(foot, text="", text_color=UI["muted"], font=_font(11))
        self._home_detail.pack(side="right", padx=8, pady=10)
        self._home_mode = ctk.CTkLabel(foot, text="", text_color=UI.get("accent2", "#38bdf8"), font=_font(11))
        self._home_mode.pack(side="right", padx=8, pady=10)
        ctk.CTkButton(foot, text="پشتیبان", width=90, height=30, fg_color=UI["panel2"],
                      command=self._home_backup).pack(side="left", padx=8, pady=8)
        ctk.CTkButton(foot, text="بروزرسانی وضعیت", width=120, height=30, fg_color=UI.get("accent2", "#38bdf8"),
                      text_color="#0c4a6e", command=self._home_refresh_status).pack(side="left", padx=4, pady=8)
        ctk.CTkButton(foot, text="گفتگوها", width=90, height=30, fg_color=UI["panel2"],
                      command=lambda: self.show_page("sessions")).pack(side="left", padx=4, pady=8)
        try:
            self.after(400, self._home_refresh_status)
        except Exception:
            pass

    def _home_backup(self):
        def work():
            try:
                from backup_tools import backup_all_zip
                r = backup_all_zip()
            except Exception as e:
                r = {"ok": False, "error": str(e)}
            def done():
                if messagebox:
                    if r.get("ok"):
                        messagebox.showinfo(
                            "پشتیبان",
                            "پشتیبان ساخته شد.\n%s\nفایل‌ها: %s" % (r.get("path"), r.get("files")),
                        )
                    else:
                        messagebox.showerror("پشتیبان", str(r.get("error")))
            try:
                self.after(0, done)
            except Exception:
                done()
        import threading
        threading.Thread(target=work, daemon=True).start()

    def _home_refresh_status(self):
        try:
            name = "—"
            backend = ""
            eng = getattr(self, "engine", None)
            if eng is not None:
                mp = getattr(eng, "model_path", None) or getattr(eng, "path", None)
                if mp:
                    name = Path(str(mp)).name
                backend = str(getattr(eng, "backend", "") or "")
                if not eng.llm and name == "—":
                    name = "لود نشده"
            cloud = ""
            try:
                from cloud_llm import is_cloud_active, load_cloud_cfg
                if is_cloud_active():
                    c = load_cloud_cfg()
                    cloud = f" · ابر: {c.get('provider')}"
            except Exception:
                pass
            mode_txt = ""
            try:
                from chat_mode import get_chat_mode, mode_description_fa
                cm = get_chat_mode()
                mode_txt = f"چت: {cm.get('label_fa')} — {mode_description_fa(cm.get('mode'))}"
            except Exception:
                mode_txt = f"چت: {getattr(self, 'chat_mode', 'auto')}"
            self._home_status.configure(text=("آماده" if name else "آماده") + cloud)
            detail = f"مدل: {name}"
            if backend:
                detail += f"\nbackend: {backend}"
            self._home_detail.configure(text=detail)
            try:
                self._home_mode.configure(text=mode_txt)
            except Exception:
                pass
        except Exception:
            pass


    def _build_sessions_page(self):
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["sessions"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(2, weight=1)

        hero = ctk.CTkFrame(fr, fg_color=UI["card"], corner_radius=16, border_width=1, border_color=UI.get("border_soft", UI["border"]))
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top = ctk.CTkFrame(hero, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(top, text="تاریخچه گفتگوها", font=_font(20, "bold"), text_color=UI["accent"]).pack(side="right")
        ctk.CTkLabel(top, text="ادامه · ویرایش نام · حذف · سنجاق · خروجی", text_color=UI["muted"], font=_font(12)).pack(side="right", padx=10)
        bar = ctk.CTkFrame(hero, fg_color="transparent")
        bar.pack(fill="x", padx=12, pady=(4, 12))
        ctk.CTkButton(bar, text="گفتگوی جدید", width=110, height=32, fg_color=UI["accent"], text_color="#111",
                      command=lambda: (self._new_session() if hasattr(self, "_new_session") else self._handle_slash("/new"), self.show_page("chat"))).pack(side="right", padx=3)
        ctk.CTkButton(bar, text="تازه‌سازی", width=90, height=32, fg_color=UI["panel2"],
                      command=lambda: self._refresh_sessions_ui(force=True)).pack(side="right", padx=3)
        ctk.CTkButton(bar, text="پشتیبان", width=80, height=32, fg_color=UI["panel2"],
                      command=self._sessions_backup).pack(side="left", padx=3)
        ctk.CTkButton(bar, text="بازیابی ZIP", width=100, height=32, fg_color=UI["panel2"],
                      command=self._sessions_restore).pack(side="left", padx=3)
        ctk.CTkButton(bar, text="پاک‌سازی قدیمی", width=120, height=32, fg_color=UI["panel2"],
                      command=self._enforce_session_limit_ui).pack(side="left", padx=3)

        filt = ctk.CTkFrame(fr, fg_color="transparent")
        filt.grid(row=1, column=0, sticky="ew", pady=6)
        self.session_search = ctk.CTkEntry(filt, placeholder_text="جستجو در عنوان / موضوع / متن…", width=300)
        self.session_search.pack(side="right", padx=4)
        self.session_search.bind("<KeyRelease>", lambda e: self._schedule_session_filter())
        self.session_topic = ctk.CTkOptionMenu(filt, values=["all", "عمومی"], width=120,
                                               command=lambda _=None: self._refresh_sessions_ui(force=True))
        self.session_topic.set("all")
        self.session_topic.pack(side="right", padx=4)
        ctk.CTkLabel(filt, text="موضوع:", text_color=UI["muted"]).pack(side="right")
        self.session_topic_edit = ctk.CTkEntry(filt, placeholder_text="موضوع سشن جاری", width=140)
        self.session_topic_edit.pack(side="left", padx=4)
        ctk.CTkButton(filt, text="اعمال موضوع", width=100, command=self._apply_current_topic).pack(side="left", padx=4)
        ctk.CTkButton(filt, text="پاک فیلتر", width=80, command=self._clear_session_filter).pack(side="left", padx=4)

        self.sessions_list = ctk.CTkScrollableFrame(fr, fg_color="transparent")
        self.sessions_list.grid(row=2, column=0, sticky="nsew", pady=8)
        self._session_filter_after = None
        try:
            self.after(300, lambda: self._refresh_sessions_ui(force=True))
        except Exception:
            pass



    def _backup_sessions(self):
        return self._sessions_backup()

    def _sessions_backup(self):
        try:
            from backup_tools import backup_all_zip
            r = backup_all_zip()
            if messagebox:
                if r.get("ok"):
                    messagebox.showinfo("پشتیبان", "ذخیره شد:\n%s" % r.get("path"))
                else:
                    messagebox.showerror("پشتیبان", str(r.get("error")))
            if hasattr(self, "_refresh_sessions_ui"):
                try:
                    self._refresh_sessions_ui()
                except Exception:
                    pass
        except Exception as e:
            if messagebox:
                messagebox.showerror("پشتیبان", str(e))

    def _sessions_restore(self):
        try:
            from tkinter import filedialog
            path = filedialog.askopenfilename(filetypes=[("ZIP", "*.zip"), ("All", "*.*")])
            if not path:
                return
            from backup_tools import restore_sessions_from_zip
            r = restore_sessions_from_zip(path)
            if messagebox:
                if r.get("ok"):
                    messagebox.showinfo("بازیابی", "بازیابی شد: %s گفتگو" % r.get("restored"))
                else:
                    messagebox.showerror("بازیابی", str(r.get("error")))
            if hasattr(self, "_refresh_sessions_ui"):
                try:
                    self._refresh_sessions_ui()
                except Exception:
                    pass
        except Exception as e:
            if messagebox:
                messagebox.showerror("بازیابی", str(e))


    def _build_about_page(self):
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["about"] = fr
        ctk.CTkLabel(fr, text="درباره ما", font=ctk.CTkFont(size=20, weight="bold")).pack(anchor="e", pady=(8, 4))
        # Team logo — توسعه نو
        try:
            logo_path = ROOT / "assets" / "toseye_no_logo.jpg"
            if not logo_path.is_file():
                logo_path = ROOT / "assets" / "team_logo.jpg"
            if logo_path.is_file():
                from PIL import Image
                import customtkinter as ctk
                img = Image.open(logo_path)
                # square-ish display
                logo = ctk.CTkImage(light_image=img, dark_image=img, size=(160, 160))
                ctk.CTkLabel(fr, image=logo, text="").pack(pady=8)
                self._about_logo_ref = logo  # keep ref
        except Exception:
            pass
        ctk.CTkLabel(fr, text="توسعه نو", font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="center", pady=(4, 2))
        ctk.CTkLabel(fr, text="newdevelopmentir@gmail.com", text_color=UI.get("muted", "#888")).pack(anchor="center")
        about = (
            f"Elf Ranr v{APP_VERSION}\n\n"
            "رانر محلی مدل‌های GGUF برای ویندوز ۷ تا ۱۱.\n"
            "چت · ایجنت · حافظه · مسیر QLoRA/LoRA\n\n"
            "توسعه نو\n"
            "\n"
            "ایمیل: newdevelopmentir@gmail.com\n"
        )
        box = ctk.CTkTextbox(fr, height=200)
        box.pack(fill="both", expand=True, pady=8)
        box.insert("1.0", about)
        box.configure(state="disabled")
        row = ctk.CTkFrame(fr, fg_color="transparent")
        row.pack(fill="x", pady=6)
        ctk.CTkButton(row, text="بررسی به‌روزرسانی", width=140, command=self._check_app_update).pack(side="right", padx=6)
        ctk.CTkButton(row, text="باز کردن پوشه پروژه", command=lambda: self._open_path(ROOT)).pack(side="right", padx=6)
        try:
            from portable_mode import portable_status_text
            ctk.CTkLabel(fr, text=portable_status_text(), text_color=UI.get("muted", "#888")).pack(anchor="e", pady=4)
        except Exception:
            pass



    def _check_app_update(self):
        try:
            if hasattr(self, "set_status"):
                self.set_status("بررسی به‌روزرسانی…")
        except Exception:
            pass
        def work():
            try:
                from update_check import check_github_update
                r = check_github_update()
            except Exception as e:
                r = {"ok": False, "error": str(e)}
            def done():
                try:
                    if not r.get("ok"):
                        if messagebox:
                            messagebox.showwarning(
                                "به‌روزرسانی",
                                "بررسی ناموفق: %s\nنسخه محلی: %s" % (r.get("error"), r.get("local")),
                            )
                        return
                    if r.get("newer"):
                        msg = (
                            "نسخه جدید موجود است.\n"
                            "محلی: %s\nریموت: %s\n\n%s"
                            % (r.get("local"), r.get("remote"), r.get("url") or "")
                        )
                        if messagebox:
                            if messagebox.askyesno("به‌روزرسانی", msg + "\n\nصفحه انتشار باز شود؟"):
                                try:
                                    import webbrowser
                                    webbrowser.open(r.get("url") or "")
                                except Exception:
                                    pass
                    else:
                        if messagebox:
                            messagebox.showinfo(
                                "به‌روزرسانی",
                                "شما به‌روز هستید.\nنسخه: %s" % r.get("local"),
                            )
                except Exception as e:
                    if messagebox:
                        messagebox.showerror("به‌روزرسانی", str(e))
            try:
                self.after(0, done)
            except Exception:
                done()
        import threading
        threading.Thread(target=work, daemon=True).start()


    def _build_term_page(self):
        fr = ctk.CTkFrame(self.main, fg_color="#0c0c0c")
        self.pages["term"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(2, weight=1)
        top = ctk.CTkFrame(fr, fg_color="#0c0c0c")
        top.grid(row=0, column=0, sticky="ew", padx=4, pady=4)
        ctk.CTkLabel(top, text="ترمینال هوشمند  ·  دستورات سریع + چت", text_color=UI["accent"],
                     font=_font(14, "bold")).pack(side="left", padx=6)
        # quick command buttons (no typing)
        row1 = ctk.CTkFrame(top, fg_color="#0c0c0c")
        row1.pack(side="left", fill="x", expand=True)
        for lab, cmd in [
            ("help", "help"),
            ("ls", "ls"),
            ("pwd", "pwd"),
            ("cd ~", "cd ~"),
            ("models", "models"),
            ("clear", "clear"),
            ("status", "status"),
            ("doctor", "doctor"),
            ("whoami", "whoami"),
        ]:
            ctk.CTkButton(
                row1, text=lab, width=70, height=28,
                fg_color="#1a1a1a", text_color="#33ff33", border_width=1, border_color="#33ff33",
                command=lambda c=cmd: self._term_run_line(c),
            ).pack(side="left", padx=2, pady=1)
        self._term_btn_row2 = ctk.CTkFrame(fr, fg_color="#0c0c0c")
        self._term_btn_row2.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 4))
        for lab, cmd in [
            ("AI: سلام", "سلام، خودت را معرفی کن"),
            ("AI: کمک", "چه کارهایی می‌توانی انجام بدهی؟"),
            ("خلاصه", "گفتگوی تا اینجا را خلاصه کن"),
            ("کد Python", "یک hello world کوتاه پایتون بنویس"),
            ("OSINT؟", "ابزارهای OSINT دفاعی را فهرست کن"),
            ("Git؟", "دستورات git داخل این برنامه چیست؟"),
            ("Agent ON", "agent on"),
            ("سشن جدید", "/new"),
        ]:
            ctk.CTkButton(
                self._term_btn_row2, text=lab, width=100, height=28,
                fg_color="#102010", text_color="#66ff66", border_width=1, border_color="#2a5a2a",
                command=lambda c=cmd: self._term_run_line(c),
            ).pack(side="left", padx=2, pady=2)
        self.term_out = ctk.CTkTextbox(
            fr, fg_color="#0c0c0c", text_color="#33ff33",
            font=ctk.CTkFont(family="Consolas", size=13),
        )
        self.term_out.grid(row=2, column=0, sticky="nsew", padx=4, pady=4)
        self.term_out.insert("1.0", self._term_banner())
        self.term_out.configure(state="disabled")
        row = ctk.CTkFrame(fr, fg_color="#0c0c0c")
        row.grid(row=3, column=0, sticky="ew", padx=4, pady=4)
        row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(row, text="user@gguf:~$", text_color="#33ff33",
                     font=ctk.CTkFont(family="Consolas", size=13, weight="bold")).grid(row=0, column=0, padx=(4, 6))
        self.term_in = ctk.CTkEntry(
            row, fg_color="#1a1a1a", text_color="#33ff33", border_color="#33ff33",
            font=ctk.CTkFont(family="Consolas", size=13),
        )
        self.term_in.grid(row=0, column=1, sticky="ew")
        self.term_in.bind("<Return>", lambda e: self._term_submit())
        ctk.CTkButton(row, text="Enter", width=70, fg_color="#1a1a1a", text_color="#33ff33",
                      border_width=1, border_color="#33ff33", command=self._term_submit).grid(row=0, column=2, padx=4)
        self.term_cwd = workspace_dir()
        self._restored_session = False
        self.term_history: list[str] = []
        self.term_hist_idx = -1
        self.term_in.bind("<Up>", self._term_hist_up)
        self.term_in.bind("<Down>", self._term_hist_down)


    def _build_api_page(self):
        """Professional OpenAI-compatible local API console."""
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["api"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(4, weight=1)

        # Hero
        hero = ctk.CTkFrame(fr, fg_color=_ui("card", "#151c2c"), corner_radius=16, border_width=1, border_color=_ui("border", "#1f2937"))
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top = ctk.CTkFrame(hero, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(14, 4))
        ctk.CTkLabel(top, text="API محلی — سازگار با OpenAI", font=_font(20, "bold"), text_color=_ui("accent", "#a3e635")).pack(side="right")
        self._api_badge = ctk.CTkLabel(
            top, text="آفلاین", font=_font(11, "bold"), text_color="#052e16",
            fg_color="#64748b", corner_radius=999, width=90, height=26,
        )
        self._api_badge.pack(side="left", padx=4)
        ctk.CTkLabel(
            hero,
            text="Base URL:  http://127.0.0.1:8787/v1   ·   بدون کلید ابری  ·  برای Continue / Cursor / اسکریپت‌ها",
            text_color=_ui("muted", "#94a3b8"), font=_font(12),
        ).pack(anchor="e", padx=16, pady=(0, 12))

        # Metrics
        metrics = ctk.CTkFrame(fr, fg_color="transparent")
        metrics.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        for i in range(4):
            metrics.grid_columnconfigure(i, weight=1)
        self._api_m_port = self._api_metric(metrics, 0, "پورت", "8787")
        self._api_m_model = self._api_metric(metrics, 1, "مدل", "—")
        self._api_m_status = self._api_metric(metrics, 2, "وضعیت", "خاموش")
        
        self._api_m_lat = self._api_metric(metrics, 3, "پاسخ /health", "—")

        # --- Cloud / Remote model connector ---
        cloud = ctk.CTkFrame(fr, fg_color=_ui("card", "#151c2c"), corner_radius=14, border_width=1, border_color=_ui("border", "#1f2937"))
        cloud.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(cloud, text="☁ اتصال مدل ابری / API خارجی", font=_font(15, "bold"), text_color=_ui("accent2", "#38bdf8")).pack(anchor="e", padx=14, pady=(12, 4))
        ctk.CTkLabel(
            cloud,
            text="ارائه‌دهنده را انتخاب کنید تا آدرس خودکار پر شود — فقط کلید API خودتان را وارد کنید",
            text_color=_ui("muted"), font=_font(11),
        ).pack(anchor="e", padx=14, pady=(0, 6))

        try:
            from cloud_llm import PROVIDERS, load_cloud_cfg, provider_menu_labels
            _cc = load_cloud_cfg()
            _menu = provider_menu_labels()
        except Exception:
            PROVIDERS, _cc, _menu = {}, {}, ["OpenAI|openai", "Grok|grok", "DeepSeek|deepseek"]

        prow = ctk.CTkFrame(cloud, fg_color="transparent")
        prow.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(prow, text="مدل / سرویس", text_color=_ui("muted")).pack(side="right", padx=4)
        labels = [x.split("|")[0] for x in _menu] if _menu else list(PROVIDERS.keys())
        self._cloud_menu_map = {x.split("|")[0]: x.split("|")[-1] for x in (_menu or [])}
        # reverse id→label
        self._cloud_id_to_label = {v: k for k, v in self._cloud_menu_map.items()}
        cur_p = str(_cc.get("provider") or "openai")
        cur_label = self._cloud_id_to_label.get(cur_p, labels[0] if labels else "OpenAI")
        self._cloud_provider_var = ctk.StringVar(value=cur_label)
        self._cloud_provider_menu = ctk.CTkOptionMenu(
            prow, variable=self._cloud_provider_var, values=labels or ["openai"],
            width=220, command=self._cloud_on_provider_change,
            fg_color=_ui("panel2", "#1e293b"), button_color=_ui("panel2", "#1e293b"),
        )
        self._cloud_provider_menu.pack(side="right", padx=4)

        ctk.CTkLabel(prow, text="Model ID", text_color=_ui("muted")).pack(side="right", padx=(12, 4))
        self._cloud_model_var = ctk.StringVar(value=str(_cc.get("model") or ""))
        self._cloud_model_entry = ctk.CTkEntry(prow, textvariable=self._cloud_model_var, width=180, placeholder_text="شناسه مدل")
        self._cloud_model_entry.pack(side="right", padx=4)

        brow = ctk.CTkFrame(cloud, fg_color="transparent")
        brow.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(brow, text="آدرس API (Base URL)", text_color=_ui("muted")).pack(side="right", padx=4)
        self._cloud_base_var = ctk.StringVar(value=str(_cc.get("base_url") or ""))
        self._cloud_base_entry = ctk.CTkEntry(brow, textvariable=self._cloud_base_var, width=420, placeholder_text="https://api..../v1")
        self._cloud_base_entry.pack(side="right", padx=4, fill="x", expand=True)

        krow = ctk.CTkFrame(cloud, fg_color="transparent")
        krow.pack(fill="x", padx=12, pady=4)
        ctk.CTkLabel(krow, text="کلید API", text_color=_ui("muted")).pack(side="right", padx=4)
        self._cloud_key_var = ctk.StringVar(value=str(_cc.get("api_key") or ""))
        self._cloud_key_entry = ctk.CTkEntry(krow, textvariable=self._cloud_key_var, width=420, placeholder_text="sk-... یا کلید سرویس", show="*")
        self._cloud_key_entry.pack(side="right", padx=4, fill="x", expand=True)

        crow = ctk.CTkFrame(cloud, fg_color="transparent")
        crow.pack(fill="x", padx=12, pady=(4, 12))
        self._cloud_status_lbl = ctk.CTkLabel(crow, text="وضعیت ابر: غیرفعال", text_color=_ui("muted"), font=_font(12))
        self._cloud_status_lbl.pack(side="left", padx=8)
        ctk.CTkButton(crow, text="ذخیره", width=90, height=32, command=self._cloud_save_cfg,
                      fg_color=_ui("panel2", "#1e293b")).pack(side="right", padx=3)
        ctk.CTkButton(crow, text="تست و فعال‌سازی", width=130, height=32, command=self._cloud_activate,
                      fg_color=_ui("accent2", "#38bdf8"), text_color="#0c4a6e").pack(side="right", padx=3)
        ctk.CTkButton(crow, text="قطع ابر", width=90, height=32, command=self._cloud_deactivate,
                      fg_color=_ui("danger", "#b91c1c"), text_color="#fff").pack(side="right", padx=3)
        if _cc.get("active"):
            try:
                self._cloud_status_lbl.configure(text=f"وضعیت ابر: فعال ({cur_p})", text_color=_ui("accent", "#a3e635"))
            except Exception:
                pass


        # Controls
        panel = ctk.CTkFrame(fr, fg_color=_ui("card", "#151c2c"), corner_radius=14, border_width=1, border_color=_ui("border", "#1f2937"))
        panel.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        row = ctk.CTkFrame(panel, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=12)

        def _btn(text, cmd, **kw):
            b = ctk.CTkButton(row, text=text, height=34, corner_radius=10, font=_font(12, "bold"), command=cmd, **kw)
            b.pack(side="right", padx=4)
            try:
                from ui_widgets import bind_button_feedback
                bind_button_feedback(b, flash=kw.get("fg_color") or _ui("accent"), press_ms=60, command=cmd)
            except Exception:
                pass
            return b

        _btn("▶ شروع API", self._api_start, width=110, fg_color=_ui("accent", "#a3e635"), text_color="#052e16")
        _btn("■ توقف", self._api_stop, width=80, fg_color=_ui("danger", "#b91c1c"), text_color="#fff")
        _btn("↻ وضعیت", self._api_refresh_status, width=90, fg_color=_ui("panel2", "#1e293b"))
        _btn("تست chat", self._api_test_chat, width=90, fg_color=_ui("accent2", "#38bdf8"), text_color="#0c4a6e")
        _btn("کپی Base URL", self._api_copy_base, width=110, fg_color=_ui("panel2", "#1e293b"))
        _btn("کپی نمونه curl", self._api_copy_curl, width=120, fg_color=_ui("panel2", "#1e293b"))
        _btn("باز کردن scripts", lambda: self._open_path(ROOT / "scripts"), width=120, fg_color=_ui("panel", "#0b1220"))

        port_row = ctk.CTkFrame(panel, fg_color="transparent")
        port_row.pack(fill="x", padx=12, pady=(0, 12))
        ctk.CTkLabel(port_row, text="پورت:", text_color=_ui("muted")).pack(side="right", padx=4)
        self._api_port_var = ctk.StringVar(value="8787")
        ctk.CTkEntry(port_row, textvariable=self._api_port_var, width=80, fg_color=_ui("input_bg", "#0b1220")).pack(side="right", padx=4)
        ctk.CTkLabel(port_row, text="Host: 127.0.0.1 (فقط localhost)", text_color=_ui("muted"), font=_font(11)).pack(side="right", padx=10)

        # Console + docs
        body = ctk.CTkFrame(fr, fg_color=_ui("card", "#151c2c"), corner_radius=14, border_width=1, border_color=_ui("border", "#1f2937"))
        body.grid(row=4, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(body, text="لاگ / خروجی", font=_font(14, "bold")).grid(row=0, column=0, sticky="e", padx=12, pady=(10, 4))
        ctk.CTkLabel(body, text="مستندات endpoint", font=_font(14, "bold")).grid(row=0, column=1, sticky="e", padx=12, pady=(10, 4))

        self._api_log = ctk.CTkTextbox(body, font=_font(12), fg_color=_ui("panel2", "#0f172a"), wrap="word")
        self._api_log.grid(row=1, column=0, sticky="nsew", padx=(10, 6), pady=(0, 10))
        self._api_docs = ctk.CTkTextbox(body, font=_font(12), fg_color=_ui("panel2", "#0f172a"), wrap="word")
        self._api_docs.grid(row=1, column=1, sticky="nsew", padx=(6, 10), pady=(0, 10))
        docs = (
            "Endpoints\n"
            "────────────\n"
            "GET  /health\n"
            "GET  /v1/models\n"
            "POST /v1/models/load\n"
            "     {\"model\": \"file.gguf\"}\n"
            "POST /v1/chat/completions\n"
            "     messages, temperature, max_tokens\n\n"
            "نمونه curl\n"
            "────────────\n"
            "curl http://127.0.0.1:8787/v1/models\n\n"
            "curl http://127.0.0.1:8787/v1/chat/completions \\\n"
            "  -H \"Content-Type: application/json\" \\\n"
            "  -d \"{\\\"model\\\":\\\"local\\\",\\\"messages\\\":[{\\\"role\\\":\\\"user\\\",\\\"content\\\":\\\"سلام\\\"}]}\"\n\n"
            "Python (openai SDK)\n"
            "────────────\n"
            "from openai import OpenAI\n"
            "c = OpenAI(base_url=\"http://127.0.0.1:8787/v1\", api_key=\"local\")\n"
            "c.chat.completions.create(model=\"local\", messages=[...])\n\n"
            "شروع دستی: scripts\\\\start_openai_api.bat\n"
        )
        self._api_docs.insert("1.0", docs)
        self._api_docs.configure(state="disabled")
        try:
            self._bind_clipboard(self._api_log)
            self._bind_clipboard(self._api_docs)
        except Exception:
            pass

        self._api_log.insert("1.0", "کنسول API آماده است. «وضعیت» یا «شروع API» را بزنید.\n")
        try:
            self.after(400, self._api_refresh_status)
        except Exception:
            pass


    def _cloud_provider_id(self) -> str:
        try:
            label = self._cloud_provider_var.get()
            return (getattr(self, "_cloud_menu_map", {}) or {}).get(label) or label
        except Exception:
            return "openai"

    def _cloud_on_provider_change(self, choice=None) -> None:
        try:
            from cloud_llm import apply_provider_preset, PROVIDERS, load_cloud_cfg
            pid = self._cloud_provider_id()
            cfg = apply_provider_preset(pid, load_cloud_cfg())
            # keep key user typed
            try:
                cfg["api_key"] = self._cloud_key_var.get()
            except Exception:
                pass
            self._cloud_base_var.set(str(cfg.get("base_url") or ""))
            self._cloud_model_var.set(str(cfg.get("model") or ""))
            # optional model dropdown values hint in log
            models = (PROVIDERS.get(pid) or {}).get("models") or []
            if models and hasattr(self, "_api_log_line"):
                self._api_log_line("مدل‌های پیشنهادی: " + ", ".join(models[:8]))
        except Exception as e:
            try:
                self._api_log_line(str(e))
            except Exception:
                pass

    def _cloud_collect_cfg(self) -> dict:
        from cloud_llm import load_cloud_cfg
        cfg = load_cloud_cfg()
        cfg["provider"] = self._cloud_provider_id()
        try:
            cfg["base_url"] = (self._cloud_base_var.get() or "").strip()
            cfg["model"] = (self._cloud_model_var.get() or "").strip()
            cfg["api_key"] = (self._cloud_key_var.get() or "").strip()
        except Exception:
            pass
        return cfg

    def _cloud_save_cfg(self) -> None:
        try:
            from cloud_llm import save_cloud_cfg
            cfg = self._cloud_collect_cfg()
            save_cloud_cfg(cfg)
            self._api_log_line("✓ تنظیمات ابر ذخیره شد (profiles/cloud_api.json)")
            try:
                messagebox.showinfo("ابر", "ذخیره شد")
            except Exception:
                pass
        except Exception as e:
            self._api_log_line(f"خطا ذخیره: {e}")

    def _cloud_activate(self) -> None:
        def work():
            try:
                from cloud_llm import save_cloud_cfg, test_connection
                cfg = self._cloud_collect_cfg()
                save_cloud_cfg(cfg)
                r = test_connection(cfg)
                def ui():
                    if r.get("ok"):
                        try:
                            self._cloud_status_lbl.configure(
                                text=f"وضعیت ابر: فعال ({cfg.get('provider')}/{cfg.get('model')})",
                                text_color=_ui("accent", "#a3e635"),
                            )
                        except Exception:
                            pass
                        self._api_log_line("✓ ابر فعال شد — در چت منبع «ابر» را انتخاب کنید")
                        try:
                            messagebox.showinfo("ابر", "اتصال موفق — در چت می‌توانید با این مدل گفتگو کنید")
                        except Exception:
                            pass
                    else:
                        try:
                            self._cloud_status_lbl.configure(text="وضعیت ابر: خطا", text_color="#f87171")
                        except Exception:
                            pass
                        self._api_log_line("✗ " + str(r.get("error")))
                        try:
                            messagebox.showerror("ابر", str(r.get("error")))
                        except Exception:
                            pass
                try:
                    self.after(0, ui)
                except Exception:
                    ui()
            except Exception as e:
                try:
                    self.after(0, lambda: self._api_log_line(str(e)))
                except Exception:
                    pass
        import threading
        threading.Thread(target=work, daemon=True).start()
        self._api_log_line("… در حال تست اتصال (نیاز به اینترنت)")

    def _cloud_deactivate(self) -> None:
        try:
            from cloud_llm import load_cloud_cfg, save_cloud_cfg
            cfg = load_cloud_cfg()
            cfg["active"] = False
            cfg["enabled"] = False
            save_cloud_cfg(cfg)
            self._cloud_status_lbl.configure(text="وضعیت ابر: غیرفعال", text_color=_ui("muted"))
            self._api_log_line("ابر قطع شد")
        except Exception as e:
            self._api_log_line(str(e))


    def _api_metric(self, parent, col, label, value):
        tile = ctk.CTkFrame(parent, fg_color=_ui("card", "#151c2c"), corner_radius=12, border_width=1, border_color=_ui("border", "#1f2937"))
        tile.grid(row=0, column=col, sticky="ew", padx=4)
        ctk.CTkLabel(tile, text=label, text_color=_ui("muted", "#94a3b8"), font=_font(11)).pack(anchor="e", padx=12, pady=(10, 0))
        val = ctk.CTkLabel(tile, text=value, text_color=_ui("accent", "#a3e635"), font=_font(16, "bold"))
        val.pack(anchor="e", padx=12, pady=(2, 10))
        return val

    def _api_log_line(self, msg: str) -> None:
        try:
            self._api_log.insert("end", str(msg) + "\n")
            self._api_log.see("end")
        except Exception:
            pass

    def _api_base(self) -> str:
        try:
            port = int((self._api_port_var.get() or "8787").strip())
        except Exception:
            port = 8787
        return f"http://127.0.0.1:{port}"

    def _api_set_badge(self, online: bool) -> None:
        try:
            if online:
                self._api_badge.configure(text="آنلاین", fg_color="#a3e635", text_color="#052e16")
                self._api_m_status.configure(text="روشن")
            else:
                self._api_badge.configure(text="آفلاین", fg_color="#64748b", text_color="#052e16")
                self._api_m_status.configure(text="خاموش")
        except Exception:
            pass

    def _api_refresh_status(self) -> None:
        import time
        from urllib.request import urlopen, Request
        base = self._api_base()
        t0 = time.perf_counter()
        try:
            req = Request(base + "/health", headers={"User-Agent": "ElfRanr-API-UI"})
            with urlopen(req, timeout=2.5) as r:
                raw = r.read().decode("utf-8", errors="replace")
            ms = round((time.perf_counter() - t0) * 1000)
            import json as _json
            data = _json.loads(raw) if raw else {}
            self._api_set_badge(True)
            try:
                self._api_m_lat.configure(text=f"{ms} ms")
                self._api_m_model.configure(text=str(data.get("model_loaded") or "—")[:18])
                self._api_m_port.configure(text=str(data.get("port") or base.rsplit(":", 1)[-1]))
            except Exception:
                pass
            self._api_log_line(f"✓ health {ms}ms  model={data.get('model_loaded')}  {data}")
        except Exception as e:
            self._api_set_badge(False)
            try:
                self._api_m_lat.configure(text="—")
                self._api_m_model.configure(text="—")
            except Exception:
                pass
            self._api_log_line(f"✗ آفلاین: {e}")

    def _api_start(self) -> None:
        import subprocess, sys, os
        try:
            port = int((self._api_port_var.get() or "8787").strip())
        except Exception:
            port = 8787
        # env override for server
        env = os.environ.copy()
        env["GGUF_API_PORT"] = str(port)
        script = ROOT / "scripts" / "python" / "openai_api_server.py"
        bat = ROOT / "scripts" / "start_openai_api.bat"
        try:
            if script.is_file():
                creation = 0
                try:
                    creation = subprocess.CREATE_NEW_CONSOLE  # type: ignore[attr-defined]
                except Exception:
                    creation = 0
                subprocess.Popen(
                    [sys.executable, str(script)],
                    cwd=str(ROOT / "scripts" / "python"),
                    env=env,
                    creationflags=creation if os.name == "nt" else 0,
                )
                self._api_log_line(f"▶ شروع سرور: {script.name} port={port}")
            elif bat.is_file():
                subprocess.Popen(["cmd", "/c", str(bat)], cwd=str(ROOT / "scripts"), env=env)
                self._api_log_line(f"▶ شروع از bat: {bat}")
            else:
                self._api_log_line("✗ فایل سرور پیدا نشد")
                return
        except Exception as e:
            self._api_log_line(f"✗ شروع ناموفق: {e}")
            return
        try:
            self.after(1200, self._api_refresh_status)
        except Exception:
            pass

    def _api_stop(self) -> None:
        """Best-effort stop of local API on configured port (Windows)."""
        import subprocess, os
        try:
            port = int((self._api_port_var.get() or "8787").strip())
        except Exception:
            port = 8787
        try:
            if os.name == "nt":
                # find PID listening on port
                out = subprocess.check_output(
                    f'netstat -ano | findstr :{port}',
                    shell=True, text=True, errors="replace",
                )
                pids = set()
                for line in out.splitlines():
                    parts = line.split()
                    if parts and parts[-1].isdigit():
                        pids.add(parts[-1])
                for pid in pids:
                    if pid in ("0", "4"):
                        continue
                    subprocess.run(f"taskkill /PID {pid} /F", shell=True, capture_output=True)
                    self._api_log_line(f"■ taskkill PID {pid}")
            else:
                subprocess.run(f"fuser -k {port}/tcp", shell=True, capture_output=True)
                self._api_log_line(f"■ fuser {port}/tcp")
        except Exception as e:
            self._api_log_line(f"توقف: {e}")
        self._api_set_badge(False)
        try:
            self.after(500, self._api_refresh_status)
        except Exception:
            pass

    def _api_copy_base(self) -> None:
        url = self._api_base() + "/v1"
        try:
            self.clipboard_clear()
            self.clipboard_append(url)
            self._api_log_line(f"کپی شد: {url}")
        except Exception as e:
            self._api_log_line(str(e))

    def _api_copy_curl(self) -> None:
        base = self._api_base()
        sample = (
            f'curl {base}/v1/models\n'
            f'curl {base}/v1/chat/completions -H "Content-Type: application/json" '
            f'-d "{{\\"model\\":\\"local\\",\\"messages\\":[{{\\"role\\":\\"user\\",\\"content\\":\\"hi\\"}}]}}"\n'
        )
        try:
            self.clipboard_clear()
            self.clipboard_append(sample)
            self._api_log_line("نمونه curl کپی شد")
        except Exception as e:
            self._api_log_line(str(e))

    def _api_test_chat(self) -> None:
        import json as _json
        from urllib.request import Request, urlopen
        base = self._api_base()
        body = _json.dumps({
            "model": "local",
            "messages": [{"role": "user", "content": "فقط بگو: OK"}],
            "max_tokens": 32,
            "temperature": 0.1,
        }).encode("utf-8")
        try:
            req = Request(
                base + "/v1/chat/completions",
                data=body,
                headers={"Content-Type": "application/json", "User-Agent": "ElfRanr-API-UI"},
                method="POST",
            )
            with urlopen(req, timeout=120) as r:
                raw = r.read().decode("utf-8", errors="replace")
            data = _json.loads(raw)
            if "choices" in data:
                msg = (data["choices"][0].get("message") or {}).get("content") or raw[:300]
                self._api_log_line(f"✓ chat: {msg[:400]}")
            else:
                self._api_log_line(f"پاسخ: {raw[:500]}")
        except Exception as e:
            self._api_log_line(f"✗ تست chat: {e}")

