# -*- coding: utf-8 -*-
"""
Elf Ranr — Unified desktop hub
Sidebar drawer: Chat | Models | Agent | OSINT/Case | Settings | Doctor
Team: توسعه نو
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    import customtkinter as ctk
    from tkinter import filedialog, messagebox
    _HAS_CTK = True
except ImportError:
    ctk = None  # type: ignore
    _HAS_CTK = False

from config_loader import (
    ROOT,
    list_models,
    load_ini,
    save_ini,
    load_profile,
    workspace_dir,
    sessions_dir,
    identity_system_suffix,
    load_approval_policy,
)
from agent_tools import execute_tool, needs_approval, tools_schema_for_prompt
try:
    from tool_manager import get_tool_manager, run_tool
except Exception:
    def get_tool_manager():
        return None
    def run_tool(name, arguments=None, **kw):
        return execute_tool(name, arguments or {})

# UI mixins loaded via hub_bootstrap.load_mixins (soft-fail each module)
try:
    from security_tools import ApprovalDialog  # dialog helper only
except ImportError:
    ApprovalDialog = None  # type: ignore
try:
    from tool_gate import run_tool_gated, list_callable_tools, format_gate_message
except ImportError:
    def run_tool_gated(name, arguments=None, **kw):
        return execute_tool(name, arguments)
    def list_callable_tools():
        return {"ok": False}

try:
    from intent_router import route_intent, persian_tool_examples
except Exception:
    def route_intent(text): return None
    def persian_tool_examples(): return ""

from app_logging import get_logger
from hub_bootstrap import read_version, bind_all_ui, safe_int as _hub_safe_int
log = get_logger("hub")

try:
    from error_manager import install_sys_hooks, set_ui_error_hook, report_error
    install_sys_hooks()
except Exception:
    def set_ui_error_hook(fn=None):
        pass
    def report_error(*a, **k):
        return {"ok": False}

try:
    from theme_prefs import apply_to_ctk
    apply_to_ctk()
except Exception:
    pass

APP_VERSION = read_version()

try:
    from ui_animate import get_animator, set_animations_enabled
except Exception:
    def get_animator(root=None):
        class _D:
            enabled = False
            def soft_show_frame(self, *a, **k): pass
            def pulse_once(self, *a, **k): pass
            def count_up(self, *a, **k): pass
            def fade_fg(self, *a, **k): pass
        return _D()
    def set_animations_enabled(on=True):
        pass




def _safe_int(val, default=0, lo=None, hi=None):
    try:
        n = int(float(str(val).strip()))
    except Exception:
        return default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n


def _safe_float(val, default=0.0, lo=None, hi=None):
    try:
        n = float(str(val).strip())
    except Exception:
        return default
    if lo is not None:
        n = max(lo, n)
    if hi is not None:
        n = min(hi, n)
    return n


# engine / router imported lazily in AppHub.__init__ for faster cold start

# Unified visual tokens — premium dark shell
UI = {
    "bg": "#020617",
    "panel": "#0a0f1c",
    "panel2": "#0f172a",
    "card": "#121a2b",
    "card_hover": "#1a2438",
    "card_elevated": "#182235",
    "border": "#2a3548",
    "border_soft": "#1a2336",
    "accent": "#a3e635",
    "accent2": "#38bdf8",
    "accent3": "#c084fc",
    "accent_glow": "#bef264",
    "ok": "#4ade80",
    "warn": "#fbbf24",
    "danger": "#fb7185",
    "muted": "#8b9bb4",
    "text": "#f1f5f9",
    "text_dim": "#c5d0e0",
    "nav_hover": "#152033",
    "nav_active": "#132238",
    "user_bubble": "#1a3558",
    "asst_bubble": "#0f172a",
    "system": "#64748b",
    "glow": "#a3e635",
    "input_bg": "#0c1424",
    "topbar": "#080d18",
}

# Fonts with good Persian coverage on Windows 7+
_FA_FONT_CANDIDATES = ("Tahoma", "Segoe UI", "Arial", "B Nazanin", "Tahoma")


def ui_font(size: int = 13, weight: str = "normal"):
    if not _HAS_CTK:
        return None
    for family in _FA_FONT_CANDIDATES:
        try:
            return ctk.CTkFont(family=family, size=size, weight=weight)
        except Exception:
            continue
    try:
        return ctk.CTkFont(size=size, weight=weight)
    except Exception:
        return None


bind_all_ui(UI, ui_font)

def load_router_config(*a, **k):
    from model_router import load_router_config as _f
    return _f(*a, **k)

def save_router_config(*a, **k):
    from model_router import save_router_config as _f
    return _f(*a, **k)

def resolve_model_path(*a, **k):
    from model_router import resolve_model_path as _f
    return _f(*a, **k)

def extract_tool_json(*a, **k):
    from model_router import extract_tool_json as _f
    return _f(*a, **k)



def _app_bases():
    from hub_bootstrap import load_mixins
    bases = list(load_mixins())
    if not bases:
        # minimal shell if all mixins fail to import
        bases = []
    bases.append(ctk.CTk if _HAS_CTK else object)
    return tuple(bases)


class AppHub(*_app_bases()):
    # منوی اصلی کوتاه — بقیه در «مرکز ابزار»
    NAV = [
        ("home", "⌂  خانه"),
        ("chat", "💬  چت"),
        ("models", "🧠  مدل‌ها"),
        ("sessions", "📁  گفتگوها"),
        ("artex", "⚡  ARTEX"),
        ("osint", "🔍  OSINT"),
        ("agent", "🤖  Agent"),
        ("tools", "🛠  مرکز ابزار"),
        ("toolbox", "🧰  Toolbox"),
        ("rag", "📚  دانش"),
        ("term", "⌘  ترمینال"),
        ("api", "☁  API"),
        ("git", "⎇  Git"),
        ("doctor", "🩺  Doctor"),
        ("settings", "⚙  تنظیمات"),
        ("about", "ℹ  درباره"),
    ]
    NAV_GROUPS = [
        ("اصلی", ["home", "chat", "models", "sessions"]),
        ("عملیات", ["artex", "osint", "agent", "tools", "toolbox"]),
        ("سیستم", ["rag", "term", "api", "git", "doctor", "settings", "about"]),
    ]

    def __init__(self):
        super().__init__()
        self.title(f"Elf Ranr  ·  v{APP_VERSION}")
        try:
            get_animator(self)
        except Exception:
            pass
        self.geometry("1360x880")
        self.minsize(1024, 680)
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        try:
            self.configure(fg_color=UI["bg"])
        except Exception:
            pass
        self._rtl = True
        # قلم پیش‌فرض رابط برای فارسی خوانا روی ویندوز ۱۰/۱۱
        try:
            self._ui_font = ui_font(13)
            self._ui_font_bold = ui_font(13, "bold")
            self._ui_font_title = ui_font(18, "bold")
        except Exception:
            self._ui_font = self._ui_font_bold = self._ui_font_title = None

        self.cfg = load_ini()
        from engine import LocalEngine
        from model_router import DualModelRouter
        self.engine = LocalEngine()
        self.router = DualModelRouter()
        self.messages: list[dict] = []
        self.attachments: list[Path] = []
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_title = f"Chat {self.session_id}"
        self.agent_mode = True
        self.osint_mode = False
        self.busy = False
        self._asst_started = False
        self._token_buf = []
        self._token_flush_id = None
        self.system_prompt = self.cfg.get("system_prompt") or ("You are a helpful assistant. When context from books (RAG) or the web is provided, read it carefully and base your final answer on those sources plus tools results.")
        self.current_page = "chat"
        self.drawer_open = True
        self._model_loading = False
        self._last_send_ts = 0.0
        self.term_cwd = workspace_dir()
        self._restored_session = False
        self._restored_session = False
        self._token_buf = []
        self._token_flush_id = None
        self._filter_after = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        # Drawer
        self.drawer = ctk.CTkFrame(self, width=260, corner_radius=0, fg_color=UI.get("nav_rail", UI["panel"]), border_width=0)
        self.drawer.grid(row=0, column=0, sticky="nsw")
        self.drawer.grid_propagate(False)

        self.brand_bar = ctk.CTkFrame(self.drawer, height=4, fg_color=UI["accent"], corner_radius=0)
        self.brand_bar.pack(fill="x", side="top")
        brand = ctk.CTkFrame(self.drawer, fg_color="transparent")
        brand.pack(fill="x", padx=10, pady=(14, 8))
        ctk.CTkLabel(brand, text="Elf Ranr", font=ui_font(22, "bold"), text_color=UI["accent"]).pack(anchor="e")
        ctk.CTkLabel(brand, text=f"AI WORKBENCH  ·  v{APP_VERSION}", font=ui_font(11, "bold"), text_color=UI["muted"]).pack(anchor="e")
        ctk.CTkLabel(brand, text="توسعه نو", text_color=UI.get("text_dim", UI["muted"]), font=ui_font(11)).pack(anchor="e", pady=(2, 0))

        self.nav_scroll = ctk.CTkScrollableFrame(self.drawer, fg_color="transparent", height=520)
        self.nav_scroll.pack(fill="both", expand=True, padx=4, pady=4)
        self.nav_btns = {}
        try:
            from ui_widgets import bind_button_feedback, mark_nav_active, nav_group_label
        except Exception:
            bind_button_feedback = lambda b, **k: b
            mark_nav_active = lambda *a, **k: None
            def nav_group_label(parent, text):
                return ctk.CTkLabel(parent, text=text, text_color=UI["muted"], font=ui_font(10, "bold"), anchor="e")
        label_map = {k: lab for k, lab in self.NAV}
        groups = getattr(self, "NAV_GROUPS", None) or [("منو", [k for k, _ in self.NAV])]
        for gtitle, keys in groups:
            try:
                nav_group_label(self.nav_scroll, gtitle).pack(anchor="e", padx=12, pady=(10, 2))
            except Exception:
                ctk.CTkLabel(self.nav_scroll, text=gtitle, text_color=UI["muted"], font=ui_font(10, "bold")).pack(anchor="e", padx=12, pady=(10, 2))
            for key in keys:
                label = label_map.get(key) or key
                b = ctk.CTkButton(
                    self.nav_scroll,
                    text=label,
                    anchor="e",
                    height=38,
                    corner_radius=12,
                    fg_color="transparent",
                    text_color=UI["text"],
                    hover_color=UI["nav_hover"],
                    border_width=0,
                    font=ui_font(13),
                    command=None,
                )
                bind_button_feedback(
                    b,
                    flash=UI.get("accent", "#a3e635"),
                    press_ms=70,
                    command=lambda k=key: self.show_page(k),
                )
                b.pack(fill="x", padx=6, pady=2)
                self.nav_btns[key] = b

        foot = ctk.CTkFrame(self.drawer, fg_color=UI.get("panel2", "#0f172a"), corner_radius=12)
        foot.pack(side="bottom", fill="x", padx=8, pady=10)
        ctk.CTkButton(
            foot,
            text="☰  منو",
            height=34,
            corner_radius=10,
            fg_color=UI["accent"],
            text_color="#052e16",
            font=ui_font(12, "bold"),
            command=self.toggle_drawer,
        ).pack(fill="x", padx=8, pady=8)

        # Main area
        self.main = ctk.CTkFrame(self, corner_radius=0, fg_color=UI["bg"])
        self.main.grid(row=0, column=1, sticky="nsew", padx=8, pady=8)
        self.main.grid_columnconfigure(0, weight=1)
        self.main.grid_rowconfigure(1, weight=1)

        # Global top bar (always visible above pages)
        self.topbar = ctk.CTkFrame(
            self.main, height=58, fg_color=UI.get("topbar", UI["card"]),
            corner_radius=16, border_width=1, border_color=UI.get("border_soft", UI["border"]),
        )
        self.topbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.topbar.grid_propagate(False)
        self.top_dot = ctk.CTkLabel(self.topbar, text="●", text_color=UI["accent"], font=ctk.CTkFont(size=14))
        self.top_dot.pack(side="left", padx=(16, 4), pady=12)
        self.top_model = ctk.CTkLabel(self.topbar, text="مدل فعال: —", font=ui_font(14, "bold"), text_color=UI["text"])
        self.top_model.pack(side="left", padx=4, pady=12)
        self.top_badges = ctk.CTkLabel(self.topbar, text="", text_color=UI["muted"], font=ui_font(11))
        self.top_badges.pack(side="left", padx=8)
        self.top_session = ctk.CTkLabel(self.topbar, text="", text_color=UI["muted"], font=ui_font(11))
        self.top_session.pack(side="left", padx=8)
        ctk.CTkButton(self.topbar, text="☰", width=40, height=30, corner_radius=10, fg_color=UI["accent"],
                      text_color="#052e16", font=ui_font(14, "bold"), command=self.toggle_drawer).pack(side="right", padx=(4, 10))
        ctk.CTkButton(self.topbar, text="لاگ", width=52, height=30, corner_radius=10, fg_color=UI["panel2"],
                      command=self._copy_launch_log).pack(side="right", padx=3)
        ctk.CTkButton(self.topbar, text="آپدیت", width=56, height=30, corner_radius=10, fg_color=UI["panel2"],
                      command=self._check_for_updates).pack(side="right", padx=3)
        ctk.CTkButton(self.topbar, text="GPU", width=52, height=30, corner_radius=10, fg_color=UI["panel2"],
                      command=self._show_hw_panel).pack(side="right", padx=3)
        ctk.CTkButton(self.topbar, text="🛠 ابزار", width=78, height=30, corner_radius=10, fg_color=UI["panel2"],
                      command=lambda: self.show_page("tools")).pack(side="right", padx=3)
        ctk.CTkButton(self.topbar, text="ARTEX", width=78, height=28, fg_color=UI.get("accent3", "#c084fc"),
                      text_color="#1e1b4b", font=ui_font(12, "bold"),
                      command=lambda: self.show_page("artex")).pack(side="right", padx=4)
        ctk.CTkButton(self.topbar, text="مدل‌ها", width=70, height=28, fg_color=UI["panel"],
                      command=lambda: self.show_page("models")).pack(side="right", padx=4)
        # Topbar button feedback
        try:
            from ui_widgets import bind_button_feedback
            for w in self.topbar.winfo_children():
                try:
                    if w.__class__.__name__ == "CTkButton":
                        bind_button_feedback(w, flash=UI.get("accent_dim", "#3f6212"), press_ms=70)
                except Exception:
                    pass
        except Exception:
            pass



        self.pages: dict[str, ctk.CTkFrame] = {}
        self._pages_built: set[str] = set()
        # Fast first paint: chat only; other pages on demand (critical on Win7)
        self._build_chat_page()
        self._pages_built.add("chat")
        try:
            from engine import is_legacy_windows
            _legacy_boot = bool(is_legacy_windows())
        except Exception:
            _legacy_boot = False
        if not _legacy_boot:
            for _name, _fn in (
                ("models", self._build_models_page),
                ("sessions", self._build_sessions_page),
                ("term", self._build_term_page),
                ("agent", self._build_agent_page),
                ("artex", self._build_artex_page),
                ("osint", self._build_osint_page),
                ("git", self._build_git_page),
                ("rag", self._build_rag_page),
                ("plugins", self._build_plugins_page),
                ("settings", self._build_settings_page),
                ("doctor", self._build_doctor_page),
                ("api", self._build_api_page),
                ("about", self._build_about_page),
                ("tools", self._build_tools_hub_page),
                ("toolbox", self._build_toolbox_page),
                ("home", self._build_home_page),
            ):
                try:
                    _fn()
                    self._pages_built.add(_name)
                except Exception:
                    log.exception("build page %s", _name)
        else:
            # stubs so show_page does not KeyError before lazy build
            try:
                self._build_models_page()
                self._pages_built.add("models")
                self._build_tools_hub_page()
                self._pages_built.add("tools")
                self._build_settings_page()
                self._pages_built.add("settings")
                self._build_about_page()
                self._pages_built.add("about")
            except Exception:
                log.exception("legacy minimal pages")

        # status bar
        self.status = ctk.CTkLabel(self, text="  ●  آماده به کار", anchor="w", height=36, text_color=UI["text_dim"], fg_color=UI["panel"], font=ui_font(12), corner_radius=0)
        self.status.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 4))

        self.show_page("home")

        try:
            set_ui_error_hook(lambda m: self.set_status("⚠ " + m))
        except Exception:
            pass

        try:
            self.after(600, self._maybe_first_run_wizard)
        except Exception:
            pass

        try:
            from pentest_tools import set_approval_callback
            def _pentest_approve(tool_name, target):
                try:
                    return bool(messagebox.askyesno(
                        "تأیید تست نفوذ",
                        f"ابزار: {tool_name}\nهدف: {target}\n\n"
                        "فقط روی دارایی مجاز خودتان.\nادامه؟",
                    ))
                except Exception:
                    return False
            set_approval_callback(_pentest_approve)
        except Exception:
            pass

        # deferred startup — avoid piling UI work on first paint
        self.after(150, self._refresh_models_ui)
        try:
            from engine import is_legacy_windows as _ilw
            if not _ilw():
                self.after(350, self._try_autoload_model)
        except Exception:
            self.after(350, self._try_autoload_model)
        self.after(700, self._restore_last_session_soft)
        self.after(200, self._safe_boot_status)
        self.after(900, self._status_tools_hint)
        try:
            self.after(1200, lambda: self.set_status((self.status.cget('text') if hasattr(self, 'status') else '') or 'آماده'))
        except Exception:
            pass
        self.after(450, self._sync_router_switch)
        self.after(1100, self._maybe_first_run)
        self.bind_all("<Control-Return>", lambda e: self._on_send())
        self.bind_all("<Control-n>", lambda e: self._handle_slash("/new"))
        self.bind_all("<Control-s>", lambda e: self._handle_slash("/save"))
        self.bind_all("<Control-m>", lambda e: self.show_page("models"))
        self.bind_all("<Control-b>", lambda e: self.toggle_drawer())
        try:
            self.protocol("WM_DELETE_WINDOW", self._persist_on_close)
        except Exception:
            pass
        self._log_chat(
            "system",
            f"Elf Ranr v{APP_VERSION}\n"
            "۱) از «مدل‌ها» فایل را لود کنید\n"
            "۲) اینجا چت کنید — ایجنت را روشن بگذارید تا ابزارها خودکار کار کنند\n"
            "۳) قابلیت‌های بیشتر: «مرکز ابزار»",
        )

    # ---------- drawer ----------



    def _bind_clipboard(self, widget):
        """Ctrl+C/V/X/A + right-click menu (copy/paste/cut/select all) on text widgets."""
        if widget is None:
            return

        def _target():
            # CTkTextbox wraps tk Text
            try:
                return widget._textbox  # type: ignore[attr-defined]
            except Exception:
                return widget

        def _get_sel():
            w = _target()
            try:
                return w.get("sel.first", "sel.last")
            except Exception:
                return ""

        def _copy(e=None):
            try:
                sel = _get_sel()
                if not sel:
                    return "break"
                self.clipboard_clear()
                self.clipboard_append(sel)
            except Exception:
                pass
            return "break"

        def _paste(e=None):
            try:
                txt = self.clipboard_get()
            except Exception:
                return "break"
            w = _target()
            try:
                st = None
                try:
                    st = str(widget.cget("state"))
                except Exception:
                    pass
                if st == "disabled":
                    try:
                        widget.configure(state="normal")
                    except Exception:
                        pass
                try:
                    w.delete("sel.first", "sel.last")
                except Exception:
                    pass
                w.insert("insert", txt)
                if st == "disabled":
                    try:
                        widget.configure(state="disabled")
                    except Exception:
                        pass
            except Exception:
                try:
                    widget.insert("insert", txt)
                except Exception:
                    pass
            return "break"

        def _cut(e=None):
            _copy()
            w = _target()
            try:
                st = None
                try:
                    st = str(widget.cget("state"))
                except Exception:
                    pass
                if st == "disabled":
                    return "break"
                try:
                    w.delete("sel.first", "sel.last")
                except Exception:
                    pass
            except Exception:
                pass
            return "break"

        def _select_all(e=None):
            w = _target()
            try:
                w.tag_add("sel", "1.0", "end-1c")
                w.mark_set("insert", "1.0")
                w.see("insert")
            except Exception:
                try:
                    widget.select_range(0, "end")
                except Exception:
                    pass
            return "break"

        def _copy_all(e=None):
            try:
                w = _target()
                try:
                    text = w.get("1.0", "end-1c")
                except Exception:
                    text = w.get() if hasattr(w, "get") else ""
                if text:
                    self.clipboard_clear()
                    self.clipboard_append(text)
            except Exception:
                pass
            return "break"

        def _copy_smart(e=None):
            sel = _get_sel()
            if sel:
                return _copy()
            return _copy_all()

        def _popup(e):
            try:
                import tkinter as tk
                menu = tk.Menu(widget, tearoff=0, font=("Tahoma", 10))
                menu.add_command(label="کپی            Ctrl+C", command=lambda: _copy_smart())
                menu.add_command(label="کپی همه", command=lambda: _copy_all())
                menu.add_command(label="برش            Ctrl+X", command=lambda: _cut())
                menu.add_command(label="جای‌گذاری    Ctrl+V", command=lambda: _paste())
                menu.add_separator()
                menu.add_command(label="انتخاب همه  Ctrl+A", command=lambda: _select_all())
                try:
                    menu.tk_popup(int(getattr(e, "x_root", 0) or 0), int(getattr(e, "y_root", 0) or 0))
                finally:
                    try:
                        menu.grab_release()
                    except Exception:
                        pass
            except Exception:
                pass
            return "break"

        targets = [widget]
        try:
            targets.append(widget._textbox)  # type: ignore[attr-defined]
        except Exception:
            pass
        for w in targets:
            if w is None:
                continue
            for seq, fn in (
                ("<Control-c>", _copy_smart),
                ("<Control-C>", _copy_smart),
                ("<Control-v>", _paste),
                ("<Control-V>", _paste),
                ("<Control-x>", _cut),
                ("<Control-X>", _cut),
                ("<Control-a>", _select_all),
                ("<Control-A>", _select_all),
                ("<Button-3>", _popup),
                ("<Button-2>", _popup),
                ("<Control-Button-1>", _popup),
                ("<Shift-F10>", _popup),
                ("<App>", _popup),
            ):
                try:
                    w.bind(seq, fn)
                except Exception:
                    pass
            # Linux often uses Button-2 for middle; keep Button-3 as primary right-click


    def _maybe_first_run_wizard(self):
        try:
            from first_run_wizard import wizard_needed, run_wizard
            if wizard_needed():
                run_wizard(self)
        except Exception as e:
            try:
                self.set_status(f"wizard: {e}")
            except Exception:
                pass

    def _check_for_updates(self):
        try:
            from update_check import check_github_update
            res = check_github_update()
            if not res.get("ok"):
                messagebox.showwarning("بروزرسانی", f"بررسی نشد:\n{res.get('error')}")
                return
            if res.get("newer"):
                messagebox.showinfo(
                    "بروزرسانی",
                    f"نسخه جدید: {res.get('remote')}\nفعلی: {res.get('local')}\n\n{res.get('url')}",
                )
            else:
                messagebox.showinfo("بروزرسانی", f"به‌روز هستید ({res.get('local')})")
        except Exception as e:
            messagebox.showerror("بروزرسانی", str(e))

    def _copy_launch_log(self):
        try:
            from config_loader import ROOT
            log = ROOT / "logs" / "launch.log"
            if not log.is_file():
                log = ROOT / "logs" / "app.log"
            text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else "(لاگ خالی)"
            self.clipboard_clear()
            self.clipboard_append(text[-12000:])
            self.set_status("لاگ در کلیپ‌بورد کپی شد")
        except Exception as e:
            try:
                messagebox.showerror("لاگ", str(e))
            except Exception:
                pass

    def _show_hw_panel(self):
        try:
            from hardware_detect import detect_hardware, optimize_for_model
            hw = detect_hardware()
            opt = optimize_for_model(prefer_gpu=True)
            import json
            msg = json.dumps({"hardware": hw, "recommend": opt}, ensure_ascii=False, indent=2, default=str)[:3500]
            messagebox.showinfo("سخت‌افزار / GPU", msg)
        except Exception as e:
            messagebox.showerror("سخت‌افزار", str(e))

    def toggle_drawer(self):
        try:
            if self.drawer_open:
                self.drawer.grid_remove()
                self.drawer_open = False
                try:
                    self.set_status("منو بسته — دکمه ☰ را بزنید")
                except Exception:
                    pass
            else:
                self.drawer.grid(row=0, column=0, sticky="nsw")
                self.drawer.grid_propagate(False)
                try:
                    self.drawer.configure(width=260)
                except Exception:
                    pass
                self.drawer_open = True
                try:
                    self.drawer.lift()
                    self.drawer.tkraise()
                except Exception:
                    pass
                try:
                    self.set_status("منو باز است")
                except Exception:
                    pass
        except Exception:
            try:
                self.drawer.grid(row=0, column=0, sticky="nsw")
                self.drawer_open = True
            except Exception:
                pass
            self.set_status(f"منو: {e}")



    def _persist_on_close(self):
        """Save current chat into history before exit."""
        try:
            if hasattr(self, "_autosave_session"):
                self._autosave_session()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            try:
                self.quit()
            except Exception:
                pass

    def set_status(self, text: str) -> None:
        text = str(text or "")[:240]
        try:
            if hasattr(self, "status_lbl") and self.status_lbl is not None:
                self.status_lbl.configure(text=text)
        except Exception:
            pass
        # keep home status tile loosely in sync for short idle labels
        try:
            if hasattr(self, "_home_status") and text and len(text) < 48:
                if any(x in text for x in ("آماده", "مدل", "خطا", "متوقف", "تولید")):
                    self._home_status.configure(text=text[:40])
        except Exception:
            pass
        try:
            if hasattr(self, "chat_status") and self.chat_status is not None:
                # only update chat badge for short mode flags
                if text.startswith("وب") or text.startswith("مدل") or "OSINT" in text or "اوسینت" in text:
                    self.chat_status.configure(text=text[:40])
        except Exception:
            pass
        try:
            log.info("status: %s", text)
        except Exception:
            pass


    def _refresh_plugins(self) -> None:
        """Alias used by show_page — plugins page uses _plugins_refresh."""
        fn = getattr(self, "_plugins_refresh", None)
        if callable(fn):
            try:
                fn()
            except Exception:
                log.exception("refresh_plugins")

    def _refresh_topbar(self):
        try:
            name = self.engine.model_path.name if self.engine.model_path else "—"
            self.top_model.configure(text=f"مدل: {name}")
            badges = []
            if self.agent_mode:
                badges.append("Agent ON")
            if self.osint_mode:
                badges.append("OSINT ON")
            if self.busy:
                badges.append("Busy…")
            self.top_badges.configure(text="  ·  ".join(badges) if badges else "آماده")
            try:
                st = getattr(self, "session_title", "") or ""
                self.top_session.configure(text=(f"·  {st[:36]}" if st else ""))
            except Exception:
                pass
        except Exception:
            pass


    def _ensure_page(self, key: str) -> None:
        """Build page on first open via PageRegistry; always leave a usable frame."""
        if key in getattr(self, "_pages_built", set()) and key in self.pages:
            return
        meth = None
        try:
            from page_registry import get_page_registry
            try:
                import page_controllers  # noqa: F401 — register titles
            except Exception:
                pass
            meth = get_page_registry().resolve(self, key)
        except Exception:
            meth = None
        if meth is None:
            # legacy fallback map
            builders = {
                "chat": "_build_chat_page",
                "models": "_build_models_page",
                "sessions": "_build_sessions_page",
                "term": "_build_term_page",
                "agent": "_build_agent_page",
                "artex": "_build_artex_page",
                "osint": "_build_osint_page",
                "git": "_build_git_page",
                "rag": "_build_rag_page",
                "plugins": "_build_plugins_page",
                "settings": "_build_settings_page",
                "doctor": "_build_doctor_page",
                "api": "_build_api_page",
                "about": "_build_about_page",
                "tools": "_build_tools_hub_page",
                "toolbox": "_build_toolbox_page",
                "home": "_build_home_page",
            }
            fn = builders.get(key)
            meth = getattr(self, fn, None) if fn else None
        err = None
        if callable(meth):
            try:
                meth()
                self._pages_built = getattr(self, "_pages_built", set())
                self._pages_built.add(key)
                if key in self.pages:
                    return
            except Exception as e:
                err = e
                log.exception("ensure_page %s", key)
        # Fallback so nav buttons never open a dead screen
        try:
            import customtkinter as ctk
            fr = ctk.CTkFrame(self.main, fg_color="transparent")
            self.pages[key] = fr
            ctk.CTkLabel(fr, text=f"صفحه «{key}»", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(24, 8))
            msg = "در حال آماده‌سازی…" if not err else f"خطا در ساخت صفحه:\n{err}"
            ctk.CTkLabel(fr, text=msg, wraplength=520).pack(pady=8)
            def _retry(k=key):
                try:
                    self._pages_built.discard(k)
                    self.pages.pop(k, None)
                except Exception:
                    pass
                self.show_page(k, force=True)
            ctk.CTkButton(fr, text="تلاش دوباره", command=_retry).pack(pady=12)
            ctk.CTkButton(fr, text="خانه", command=lambda: self.show_page("home", force=True)).pack(pady=4)
            self._pages_built = getattr(self, "_pages_built", set())
            self._pages_built.add(key)
        except Exception:
            log.exception("fallback page %s", key)

    def show_page(self, key: str, force: bool = False):
        # debounce rapid nav clicks
        try:
            import time as _time
            now = _time.time()
            if not force and now - getattr(self, "_nav_switch_ts", 0) < 0.12:
                return
            self._nav_switch_ts = now
        except Exception:
            pass

        actions = {
            "secstatus": "_show_security_status",
            "secinstall": "_auto_install_scanners",
            "searchcache": "_show_search_cache",
            "browsecache": "_show_browser_cache",
            "autolearn": "_show_auto_learn",
            "finetune": "_show_finetune",
            "redteam": "_show_redteam_status",
            "zeroday": "_show_zero_day_status",
        }
        if key in actions:
            fn = getattr(self, actions[key], None)
            if callable(fn):
                try:
                    fn()
                except Exception as e:
                    try:
                        messagebox.showerror("ابزار", str(e))
                    except Exception:
                        pass
            key = "tools" if "tools" in self.pages else key
        try:
            self._ensure_page(key)
        except Exception:
            pass
        if key not in self.pages:
            key = "chat" if "chat" in getattr(self, "pages", {}) else ("home" if "home" in getattr(self, "pages", {}) else key)

        same = (getattr(self, "current_page", None) == key) and not force
        prev = getattr(self, "current_page", None)
        self.current_page = key

        # Page switch: only hide previous + show current (not all pages)
        if not same:
            try:
                if prev and prev in self.pages and prev != key:
                    self.pages[prev].grid_remove()
            except Exception:
                pass
            try:
                self.pages[key].grid(row=1, column=0, sticky="nsew")
                # re-bind clipboard when showing chat/osint text surfaces
                if key == "chat":
                    try:
                        if hasattr(self, "chat_box"):
                            self._bind_clipboard(self.chat_box)
                        if hasattr(self, "input"):
                            self._bind_clipboard(self.input)
                            if hasattr(self, "_bind_chat_send_keys"):
                                self._bind_chat_send_keys()
                    except Exception:
                        pass

            except Exception:
                for k, fr in self.pages.items():
                    try:
                        if k == key:
                            fr.grid(row=1, column=0, sticky="nsew")
                        else:
                            fr.grid_remove()
                    except Exception:
                        pass
            # Nav highlight: only prev + current
            try:
                if prev and prev in self.nav_btns:
                    self.nav_btns[prev].configure(fg_color="transparent", text_color=UI["text"], hover_color=UI["nav_hover"])
                    try:
                        from ui_widgets import mark_nav_active
                        mark_nav_active(self.nav_btns[prev], False)
                    except Exception:
                        pass
                if key in self.nav_btns:
                    self.nav_btns[key].configure(fg_color=UI["nav_active"], text_color=UI["accent"], hover_color=UI["nav_hover"])
                    try:
                        from ui_widgets import mark_nav_active
                        mark_nav_active(self.nav_btns[key], True)
                    except Exception:
                        pass
                    try:
                        get_animator(self).pulse_once(self.nav_btns[key], UI["nav_active"], UI.get("accent_dim", "#3f6212"), ms=70)
                    except Exception:
                        pass
            except Exception:
                for k, b in self.nav_btns.items():
                    try:
                        if k == key:
                            b.configure(fg_color=UI["nav_active"], text_color=UI["accent"], hover_color=UI["nav_hover"])
                        else:
                            b.configure(fg_color="transparent", text_color=UI["text"], hover_color=UI["nav_hover"])
                    except Exception:
                        pass
            try:
                self.status.configure(text=f"  ●  {key}  ·  v{APP_VERSION}")
            except Exception:
                pass
            try:
                self._refresh_topbar()
            except Exception:
                pass

        if same and key not in ("sessions", "models", "doctor", "git", "plugins"):
            return
        if key == "models":
            self._refresh_models_ui()
        elif key == "sessions":
            self._refresh_sessions_ui()
        elif key == "home":
            self._refresh_home()
        elif key == "git":
            self._refresh_git()
        elif key == "plugins":
            self._refresh_plugins()
        elif key == "doctor":
            self._run_doctor_ui()


    def _filter_tools_cards(self):
        q = ""
        try:
            q = (self._tools_filter.get() or "").strip().lower()
        except Exception:
            return
        cards = getattr(self, "_tools_cards", []) or []
        visible = []
        for card, title, desc, key in cards:
            blob = f"{title} {desc} {key}".lower()
            show = (not q) or (q in blob)
            try:
                if show:
                    visible.append((card, title, desc, key))
                    card.grid()
                else:
                    card.grid_remove()
            except Exception:
                pass
        # reflow visible in 3 columns
        for i, (card, title, desc, key) in enumerate(visible):
            r, c = divmod(i, 3)
            try:
                card.grid(row=r, column=c, sticky="nsew", padx=8, pady=8)
            except Exception:
                pass






    def _refresh_home(self):
        models = list_models()
        lines = [
            f"نسخه: {APP_VERSION}",
            f"تعداد مدل‌ها: {len(models)}",
            f"مدل فعال: {self.engine.model_path.name if self.engine.model_path else '—'}",
            f"ایجنت: {'روشن' if self.agent_mode else 'خاموش'}  |  وب: {'روشن' if self.osint_mode else 'خاموش'}",
            f"صفحه فعلی: {getattr(self, 'current_page', '—')}",
            f"Workspace: {workspace_dir()}",
            f"سشن: {getattr(self, 'session_id', '—')}",
        ]
        self._refresh_topbar()
        if not models:
            lines.append("")
            lines.append("هنوز مدلی ندارید → دکمه «افزودن مدل» را بزنید.")
        marker = ROOT / "workspace" / ".first_run_done.json"
        if not marker.exists():
            lines.append("")
            lines.append("پیشنهاد: از تنظیمات → ویزارد اولین اجرا را یک‌بار طی کنید.")
        self.home_info.configure(state="normal")
        self.home_info.delete("1.0", "end")
        self.home_info.insert("1.0", "\n".join(lines))
        self.home_info.configure(state="disabled")


    # _build_sessions_page -> ui.pages.HubPagesMixin























    def _copy_launch_log_path(self):
        """یک‌کلیکه: مسیر لاگ را کپی می‌کند."""
        try:
            from config_loader import ROOT
            log = ROOT / "logs" / "launch.log"
            log.parent.mkdir(parents=True, exist_ok=True)
            if not log.exists():
                log.write_text("no log yet\n", encoding="utf-8")
            path = str(log.resolve())
            try:
                self.clipboard_clear()
                self.clipboard_append(path)
            except Exception:
                pass
            try:
                from tkinter import messagebox
                messagebox.showinfo("لاگ", f"مسیر لاگ کپی شد:\n{path}")
            except Exception:
                pass
            self.set_status(f"لاگ: {path}")
        except Exception as e:
            try:
                self.set_status(f"لاگ: {e}")
            except Exception:
                pass

    def _status_tools_hint(self):
        try:
            from agent_tools import TOOLS
            n = len(TOOLS)
            mode = "GUI بدون مدل"
            try:
                if getattr(self.engine, "llm", None):
                    mode = "چت با مدل"
            except Exception:
                pass
            installed = ""
            chatm = ""
            try:
                from chat_mode import get_chat_mode
                chatm = f" | حالت:{(get_chat_mode() or {}).get('mode')}"
            except Exception:
                pass
            try:
                from ui_tool_bridge import run_ui_tool
                sc = run_ui_tool("tools_scan", {}) or {}
                tools = sc.get("tools") or {}
                ok = sum(1 for v in tools.values() if isinstance(v, dict) and v.get("available"))
                installed = f" | toolbox {ok}/{len(tools)}"
            except Exception:
                pass
            self.set_status(
                f"آماده | {mode} | {n} ابزار{installed} | Agent="
                f"{'روشن' if getattr(self, 'agent_mode', True) else 'خاموش'}"
            )
        except Exception:
            pass

def main():
    print("[UI] main() enter", flush=True)
    if not _HAS_CTK:
        print("[ERROR] customtkinter / tkinter is not available.")
        print("Run SETUP.bat or reinstall the full offline Setup EXE.")
        try:
            input("Press Enter to close...")
        except Exception:
            pass
        raise SystemExit(1)
    # --- Login gate (required) ---
    try:
        from app_auth import require_login
        print("[UI] login gate...", flush=True)
        if not require_login():
            print("[ERROR] Authentication failed.")
            raise SystemExit(2)
        print("[UI] login OK", flush=True)
    except SystemExit:
        raise
    except Exception as e:
        print("[ERROR] Auth system:", e)
        raise SystemExit(2)
    try:
        for d in ("models", "sessions", "workspace", "memory", "books", "logs"):
            (ROOT / d).mkdir(parents=True, exist_ok=True)
        try:
            from hub_bootstrap import load_mixins as _lm
            print("[UI] mixins", len(_lm()), flush=True)
        except Exception as _e:
            print("[UI] mixins err", _e, flush=True)
        print("[UI] creating AppHub...", flush=True)
        app = AppHub()
        print("[UI] AppHub ready — mainloop", flush=True)
        try:
            models = list_models()
            if not models:
                app.set_status("آماده | بدون مدل — چت با RAG/وب/ابزار فعال است؛ با لود مدل، چت با مدل هم فعال می‌شود")
                app.after(600, lambda: app._log_chat(
                    "system",
                    "مدل GGUF لود نشده. رابط باز است.\n"
                    "• چت بدون مدل: همین الان فعال (کتاب‌ها + وب + ابزار)\n• چت با مدل: فایل .gguf را در مدل‌ها لود کنید\n• تنظیمات → حالت چت: خودکار / با مدل / بدون مدل\n"
                    "• برای چت کامل: یک فایل .gguf در پوشه models بگذارید و از صفحه «مدل‌ها» لود کنید."
                ))
        except Exception:
            pass
        app.protocol("WM_DELETE_WINDOW", app.destroy)
        app.mainloop()
    except Exception:
        traceback.print_exc()
        try:
            log_path = ROOT / "logs" / "launch.log"
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with log_path.open("a", encoding="utf-8") as f:
                f.write("\n--- app_hub crash ---\n")
                traceback.print_exc(file=f)
        except Exception:
            pass
        print("\n[ERROR] UI crashed. See logs\\launch.log")
        try:
            input("Press Enter to close...")
        except Exception:
            pass
        raise SystemExit(1)


if __name__ == "__main__":
    main()
