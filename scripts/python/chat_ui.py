from __future__ import annotations

try:
    from cpu_profile import get_cpu_profile
except Exception:
    def get_cpu_profile():
        return {"n_ctx": 2048, "n_threads": 4, "n_gpu_layers": 0, "max_tokens": 512}

"""
chat_ui.py — چت و استریم
Team: توسعه نو
"""
import json
import os
import subprocess
import threading
from pathlib import Path
from typing import Any

try:
    import customtkinter as ctk
except Exception:
    ctk = None  # type: ignore

try:
    from tkinter import messagebox, filedialog, simpledialog
except Exception:
    messagebox = filedialog = simpledialog = None  # type: ignore

from agent_tools import execute_tool
from config_loader import workspace_dir, sessions_dir
try:
    from ui_theme import DEFAULT_UI, bind_theme, ui as theme_ui
except Exception:
    DEFAULT_UI = {}
    def bind_theme(*a, **k): pass
    def theme_ui(k, d="#151c2c"): return d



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
    "danger": "#fb7185",
    "ok": "#4ade80",
    "warn": "#fbbf24",
    "nav_active": "#1e3a5f",
    "nav_hover": "#1e293b",
    "text_dim": "#cbd5e1",
    "user_bubble": "#1e3a5f",
    "asst_bubble": "#0f172a",
    "system": "#64748b",
    "input_bg": "#0f172a",
}
ui_font = None


def bind_ui(ui_dict: dict, font_fn) -> None:
    global UI, ui_font
    base = dict(DEFAULT_UI) if DEFAULT_UI else {}
    UI = {**base, **(UI or {}), **(ui_dict or {})}
    ui_font = font_fn
    try:
        bind_theme(UI, font_fn)
    except Exception:
        pass


def _ui(key: str, default: str = "#151c2c") -> str:
    return (UI or {}).get(key, default)


class ChatUIMixin:
    def _build_chat_page(self):
        """Professional chat: transcript + composer, Enter-to-send, rich attach."""
        fr = ctk.CTkFrame(self.main, fg_color="transparent")
        self.pages["chat"] = fr
        fr.grid_columnconfigure(0, weight=1)
        fr.grid_rowconfigure(1, weight=1)

        # --- Header ---
        head = ctk.CTkFrame(fr, fg_color=_ui("card", "#151c2c"), corner_radius=16, height=56)
        head.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        head.grid_propagate(False)

        left_h = ctk.CTkFrame(head, fg_color="transparent")
        left_h.pack(side="left", fill="y", padx=(12, 4))
        self.model_label = ctk.CTkLabel(left_h, text="مدل: —", font=ui_font(13, "bold"), text_color=_ui("accent", "#a3e635"))
        self.model_label.pack(side="left", padx=4, pady=12)
        self.chat_status = ctk.CTkLabel(left_h, text="", font=ui_font(11), text_color=_ui("muted", "#9ca3af"))
        self.chat_status.pack(side="left", padx=8)
        # Local vs Cloud API source
        try:
            from cloud_llm import is_cloud_active, load_cloud_cfg
            _active = is_cloud_active()
            _cc = load_cloud_cfg()
            _cloud_lbl = f"☁ ابر ({_cc.get('provider') or 'api'})"
        except Exception:
            _active, _cloud_lbl = False, "☁ ابر"
        self._chat_source_var = ctk.StringVar(value=_cloud_lbl if _active else "محلی")
        self._chat_source_menu = ctk.CTkOptionMenu(
            left_h,
            variable=self._chat_source_var,
            values=["محلی", _cloud_lbl if _cloud_lbl else "☁ ابر"],
            width=140, height=28, font=ui_font(11),
            command=self._on_chat_source_change,
            fg_color=_ui("panel2", "#1e293b"), button_color=_ui("panel2", "#1e293b"),
        )
        self._chat_source_menu.pack(side="left", padx=8)

        # حالت گفتگو: خودکار / فقط مدل / ابزار+RAG
        try:
            from chat_mode import get_chat_mode
            _cm = get_chat_mode()
            _mode0 = (_cm.get("mode") or self.cfg.get("chat_mode") or getattr(self, "chat_mode", None) or "auto")
        except Exception:
            _mode0 = getattr(self, "chat_mode", None) or "auto"
        _mode0 = str(_mode0).lower()
        if _mode0 in ("no_model", "tools_rag_only", "rag"):
            _mode0 = "tools_rag"
        if _mode0 == "model":
            _mode0 = "with_model"
        if _mode0 not in ("auto", "with_model", "tools_rag"):
            _mode0 = "auto"
        self.chat_mode = _mode0
        _mode_ui = {"auto": "خودکار", "with_model": "فقط مدل", "tools_rag": "ابزار+RAG"}.get(_mode0, "خودکار")
        self._chat_mode_var = ctk.StringVar(value=_mode_ui)
        self._chat_mode_menu = ctk.CTkOptionMenu(
            left_h,
            variable=self._chat_mode_var,
            values=["خودکار", "فقط مدل", "ابزار+RAG"],
            width=118, height=28, font=ui_font(11),
            command=self._on_chat_mode_menu,
            fg_color=_ui("panel2", "#1e293b"), button_color=_ui("panel2", "#1e293b"),
        )
        self._chat_mode_menu.pack(side="left", padx=6)

        def _hdr_btn(text, cmd, width=78):
            b = ctk.CTkButton(
                head, text=text, width=width, height=32, corner_radius=10,
                fg_color=_ui("panel", "#0b1220"), hover_color=_ui("nav_hover", "#1e293b"),
                font=ui_font(12), command=cmd,
            )
            b.pack(side="right", padx=3, pady=10)
            try:
                from ui_widgets import bind_button_feedback
                bind_button_feedback(b, flash=_ui("accent", "#a3e635"), press_ms=60, command=cmd)
            except Exception:
                pass
            return b

        _hdr_btn("مدل‌ها", lambda: self.show_page("models"), 70)
        _hdr_btn("ابزارها", lambda: self.show_page("tools"), 70)
        _hdr_btn("گفتگوی جدید", lambda: self._handle_slash("/new"), 100)
        _hdr_btn("کپی چت", self._copy_chat_all, 70)
        _hdr_btn("پاک کردن", self._clear_chat_view, 80)

        self.osint_sw = ctk.CTkSwitch(head, text="وب + دانش", width=120, command=self._toggle_osint)
        self.osint_sw.pack(side="right", padx=6)
        self.agent_sw = ctk.CTkSwitch(head, text="ایجنت", width=80, command=self._toggle_agent)
        self.agent_sw.pack(side="right", padx=4)
        try:
            self.agent_sw.select()
            self.agent_mode = True
        except Exception:
            self.agent_mode = True

        # --- Transcript ---
        self.chat_box = ctk.CTkTextbox(
            fr, wrap="word", font=ui_font(14),
            fg_color=_ui("panel2", "#0f172a"), corner_radius=18,
            border_width=1, border_color=_ui("border", "#1f2937"),
            text_color=_ui("text", "#e5e7eb"),
        )
        self.chat_box.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        self.chat_box.configure(state="disabled")
        try:
            self._bind_clipboard(self.chat_box)
        except Exception:
            pass

        # --- Download tray (generated zip/docx/pdf/…) ---
        self._download_wrap = ctk.CTkFrame(fr, fg_color="transparent")
        self._download_wrap.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        dl_head = ctk.CTkFrame(self._download_wrap, fg_color="transparent")
        dl_head.pack(fill="x")
        ctk.CTkLabel(
            dl_head, text="فایل‌های آماده‌ی دانلود",
            font=ui_font(12, "bold"), text_color=_ui("accent2", "#38bdf8"),
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            dl_head, text="پاک کردن کارت‌ها", width=120, height=26,
            fg_color=_ui("panel2", "#1e293b"),
            command=lambda: self._clear_download_tray() if hasattr(self, "_clear_download_tray") else None,
        ).pack(side="left", padx=4)
        self._download_tray = ctk.CTkScrollableFrame(
            self._download_wrap, height=100,
            fg_color=_ui("panel", "#0b1220"), corner_radius=12,
        )
        self._download_tray.pack(fill="x", padx=2, pady=2)
        # placeholder
        self._download_empty = ctk.CTkLabel(
            self._download_tray,
            text="وقتی مدل ZIP، ورد، PDF یا کد بسازد، اینجا دکمهٔ دانلود ظاهر می‌شود.",
            text_color=_ui("muted", "#9ca3af"), font=ui_font(11),
        )
        self._download_empty.pack(anchor="e", padx=8, pady=6)

        # --- Composer ---
        composer = ctk.CTkFrame(
            fr, fg_color=_ui("card", "#151c2c"), corner_radius=20,
            border_width=1, border_color=_ui("border", "#1f2937"),
        )
        composer.grid(row=3, column=0, sticky="ew")
        composer.grid_columnconfigure(0, weight=1)

        self.attach_label = ctk.CTkLabel(
            composer, text="", text_color=_ui("muted", "#9ca3af"),
            anchor="e", font=ui_font(11),
        )
        self.attach_label.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 0))

        self.input = ctk.CTkTextbox(
            composer, height=88, font=ui_font(14),
            fg_color=_ui("input_bg", "#0b1220"), corner_radius=14,
            border_width=1, border_color=_ui("border_soft", "#334155"),
            text_color=_ui("text", "#e5e7eb"),
        )
        self.input.grid(row=1, column=0, sticky="ew", padx=12, pady=(6, 4))
        try:
            self._bind_clipboard(self.input)
        except Exception:
            pass

        # Enter = send, Shift+Enter = newline, Ctrl+Enter = send
        self._bind_chat_send_keys()
        try:
            self.after(300, self._show_chat_empty_hint)
        except Exception:
            pass

        tools = ctk.CTkFrame(composer, fg_color="transparent")
        tools.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 6))

        def _tool_btn(parent, text, cmd, side="left", **kw):
            b = ctk.CTkButton(
                parent, text=text, height=34, corner_radius=10,
                font=ui_font(12), command=cmd, **kw,
            )
            b.pack(side=side, padx=3, pady=4)
            try:
                from ui_widgets import bind_button_feedback
                bind_button_feedback(b, flash=kw.get("fg_color") or _ui("accent"), press_ms=60, command=cmd)
            except Exception:
                pass
            return b

        _tool_btn(tools, "📎 فایل", self._attach_files, width=78,
                  fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))
        _tool_btn(tools, "🖼 تصویر/PDF", self._attach_docs, width=100,
                  fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))
        _tool_btn(tools, "📁 پوشه", self._attach_folder, width=78,
                  fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))
        _tool_btn(tools, "🗜 زیپ", self._attach_zip, width=70,
                  fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))
        _tool_btn(tools, "✖ پیوست", self._clear_attachments, width=78,
                  fg_color=_ui("panel", "#0b1220"), text_color=_ui("muted"))

        self.send_btn = _tool_btn(
            tools, "ارسال ↵", self._on_send, side="right", width=110,
            fg_color=_ui("accent", "#a3e635"), text_color="#052e16",
        )
        _tool_btn(tools, "توقف", self._on_stop, side="right", width=70,
                  fg_color="#333", text_color="#fff")

        # Quick chips
        chips = ctk.CTkFrame(composer, fg_color="transparent")
        chips.grid(row=3, column=0, sticky="ew", padx=10, pady=(0, 10))
        for cmd, label in (
            ("/help", "راهنما"),
            ("/status", "وضعیت"),
            ("/tools", "ابزارها"),
            ("/clear", "پاک‌سازی"),
        ):
            _tool_btn(chips, label, lambda c=cmd: self._chat_cmd_btn(c), width=72, height=28,
                      fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))
        _tool_btn(chips, "👍", lambda: self._rate_last(5), width=48, height=28,
                  fg_color=_ui("panel2"), text_color=_ui("text"))
        _tool_btn(chips, "👎", lambda: self._rate_last(1), width=48, height=28,
                  fg_color=_ui("panel2"), text_color=_ui("text"))
        _tool_btn(chips, "☁ ابری", self._cloud_reply, width=72, height=28,
                  fg_color=_ui("accent2", "#38bdf8"), text_color="#0c4a6e")
        _tool_btn(chips, "↻ تولید مجدد", self._regenerate_last, width=100, height=28,
                  fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))
        _tool_btn(chips, "✎ ویرایش سؤال", self._edit_last_user, width=100, height=28,
                  fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))
        _tool_btn(chips, "⚡ آمار", self._show_token_stats, width=70, height=28,
                  fg_color=_ui("panel2", "#1e293b"), text_color=_ui("text"))

        # init attachments list
        if not hasattr(self, "attachments") or self.attachments is None:
            self.attachments = []

        # welcome once
        try:
            if not getattr(self, "_chat_welcome_shown", False):
                self._chat_welcome_shown = True
                self._append_chat(
                    "سیستم",
                    "گفتگو آماده است.\n"
                    "• Enter = ارسال  ·  Shift+Enter = خط جدید  ·  Ctrl+Enter = ارسال\n"
                    "• حالت: خودکار | فقط مدل | ابزار+RAG (منوی هدر)\n"
                    "• پیوست: فایل، پوشه، زیپ، تصویر، PDF\n"
                    "• مدل: صفحه «مدل‌ها» → لود GGUF یا ⬇ Hugging Face\n"
                    "• دستورات: /help  /status  /tools  /clear  /mode",
                )
                try:
                    self._refresh_chat_status()
                except Exception:
                    pass
        except Exception:
            pass

    def _bind_chat_send_keys(self) -> None:
        """Enter sends; Shift+Enter inserts newline; Ctrl+Enter sends."""
        try:
            w = self.input
        except Exception:
            return

        def _on_return(event):
            try:
                # Shift held → newline
                if getattr(event, "state", 0) & 0x0001:
                    return None
                self._on_send()
                return "break"
            except Exception:
                return "break"

        def _on_ctrl_return(event):
            try:
                self._on_send()
            except Exception:
                pass
            return "break"

        for seq in ("<Return>", "<KP_Enter>"):
            try:
                w.bind(seq, _on_return)
            except Exception:
                pass
        for seq in ("<Control-Return>", "<Control-KP_Enter>"):
            try:
                w.bind(seq, _on_ctrl_return)
            except Exception:
                pass
        # CTkTextbox internal sometimes uses Text widget
        try:
            inner = w._textbox  # type: ignore[attr-defined]
            for seq in ("<Return>", "<KP_Enter>"):
                inner.bind(seq, _on_return)
            for seq in ("<Control-Return>",):
                inner.bind(seq, _on_ctrl_return)
        except Exception:
            pass
        try:
            self.bind_all("<Control-n>", lambda e: self._new_session() if hasattr(self, "_new_session") else None)
            self.bind_all("<Control-N>", lambda e: self._new_session() if hasattr(self, "_new_session") else None)
        except Exception:
            pass


    def _clear_chat_view(self):
        try:
            if messagebox and not messagebox.askyesno("پاک کردن", "متن چت پاک شود؟"):
                return
        except Exception:
            pass
        try:
            self.chat_box.configure(state="normal")
            self.chat_box.delete("1.0", "end")
            self.chat_box.configure(state="disabled")
        except Exception:
            pass
        try:
            self.messages = []
        except Exception:
            pass
        try:
            self.set_status("چت پاک شد")
        except Exception:
            pass

    def _attach_files(self):
        if filedialog is None:
            return
        paths = filedialog.askopenfilenames(
            title="افزودن هر نوع فایل",
            filetypes=[
                ("همه فایل‌ها", "*.*"),
                ("متن و کد", "*.txt *.md *.py *.js *.ts *.json *.csv *.log *.yml *.yaml *.toml *.xml *.html *.css *.java *.c *.cpp *.h *.rs *.go *.php"),
                ("آرشیو", "*.zip *.rar *.7z *.tar *.gz *.tgz"),
                ("سند", "*.pdf *.doc *.docx *.rtf *.odt"),
                ("تصویر", "*.png *.jpg *.jpeg *.webp *.gif *.bmp *.svg"),
            ],
        )
        self._add_attachment_paths(paths)

    def _attach_docs(self):
        if filedialog is None:
            return
        paths = filedialog.askopenfilenames(
            title="تصویر یا سند",
            filetypes=[
                ("تصویر و PDF", "*.pdf *.png *.jpg *.jpeg *.webp *.gif *.bmp"),
                ("همه", "*.*"),
            ],
        )
        self._add_attachment_paths(paths)

    def _attach_folder(self):
        if filedialog is None:
            return
        d = filedialog.askdirectory(title="افزودن پوشه (فایل‌های داخل آن)")
        if not d:
            return
        root = Path(d)
        added = 0
        try:
            for f in sorted(root.rglob("*")):
                if not f.is_file():
                    continue
                if f.stat().st_size > 8_000_000:
                    continue
                if f.suffix.lower() in {".exe", ".dll", ".so", ".pyc", ".class"}:
                    continue
                if f not in self.attachments:
                    self.attachments.append(f)
                    added += 1
                if added >= 40:
                    break
        except Exception as e:
            try:
                messagebox.showerror("پوشه", str(e))
            except Exception:
                pass
        self._refresh_attach_label()
        try:
            self.set_status(f"پیوست پوشه: {added} فایل")
        except Exception:
            pass

    def _attach_zip(self):
        if filedialog is None:
            return
        paths = filedialog.askopenfilenames(
            title="فایل زیپ / آرشیو",
            filetypes=[("Archive", "*.zip *.tar *.gz *.tgz *.7z"), ("All", "*.*")],
        )
        self._add_attachment_paths(paths)

    def _add_attachment_paths(self, paths) -> None:
        if not hasattr(self, "attachments") or self.attachments is None:
            self.attachments = []
        for pth in paths or []:
            path = Path(pth)
            if path not in self.attachments:
                self.attachments.append(path)
        self._refresh_attach_label()

    def _clear_attachments(self):
        if not hasattr(self, "attachments") or self.attachments is None:
            self.attachments = []
        else:
            self.attachments.clear()
        self._refresh_attach_label()

    def _refresh_attach_label(self):
        if not hasattr(self, "attach_label"):
            return
        if not getattr(self, "attachments", None):
            try:
                self.attach_label.configure(text="")
            except Exception:
                pass
            return
        names = ", ".join(p.name for p in self.attachments[:8])
        more = f"  (+{len(self.attachments)-8})" if len(self.attachments) > 8 else ""
        try:
            self.attach_label.configure(text=f"پیوست‌ها ({len(self.attachments)}): {names}{more}")
        except Exception:
            pass

    def _read_attachments_text(self) -> str:
        """Extract text from any attachments for context injection."""
        try:
            from continuous_learn import learn_from_file
            for _ap in getattr(self, "attachments", []) or []:
                try:
                    learn_from_file(_ap)
                except Exception:
                    pass
        except Exception:
            pass

        chunks: list[str] = []
        for path in list(getattr(self, "attachments", []) or [])[:12]:
            try:
                path = Path(path)
                suffix = path.suffix.lower()
                if not path.exists():
                    chunks.append(f"[MISSING {path.name}]")
                    continue
                if path.is_dir():
                    names = [x.name for x in sorted(path.iterdir())[:30]]
                    chunks.append(f"[DIR {path.name}] files={names}")
                    continue
                if suffix in {
                    ".txt", ".md", ".py", ".json", ".csv", ".log", ".yml", ".yaml",
                    ".toml", ".xml", ".html", ".css", ".js", ".ts", ".java", ".c",
                    ".cpp", ".h", ".rs", ".go", ".php", ".ini", ".cfg", ".bat", ".ps1",
                    ".sh", ".sql", ".r", ".rb", ".kt", ".swift",
                }:
                    text = path.read_text(encoding="utf-8", errors="replace")[:16000]
                    chunks.append(f"[FILE {path.name}]\n{text}")
                elif suffix == ".pdf":
                    try:
                        from file_extract import extract_text
                        text = (extract_text(str(path)) or "")[:12000]
                    except Exception:
                        text = "(pdf extract unavailable)"
                    chunks.append(f"[PDF {path.name}]\n{text}")
                elif suffix in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}:
                    note = f"[IMAGE {path.name} size={path.stat().st_size}]"
                    try:
                        # optional OCR
                        from file_extract import extract_text
                        ocr = (extract_text(str(path)) or "").strip()
                        if ocr:
                            note += "\n" + ocr[:4000]
                    except Exception:
                        pass
                    chunks.append(note)
                elif suffix == ".zip":
                    import zipfile
                    names = []
                    texts = []
                    try:
                        with zipfile.ZipFile(path, "r") as zf:
                            for info in zf.infolist()[:40]:
                                if info.is_dir():
                                    continue
                                names.append(info.filename)
                                if info.file_size < 200_000 and info.filename.lower().endswith(
                                    (".txt", ".md", ".py", ".json", ".csv", ".log", ".yml", ".xml", ".html")
                                ):
                                    try:
                                        data = zf.read(info)[:8000]
                                        texts.append(f"  -- {info.filename} --\n{data.decode('utf-8', errors='replace')}")
                                    except Exception:
                                        pass
                        body = "\n".join(texts[:8])
                        chunks.append(f"[ZIP {path.name}] entries={names[:30]}\n{body}")
                    except Exception as e:
                        chunks.append(f"[ZIP {path.name} error={e}]")
                else:
                    chunks.append(f"[FILE {path.name} type={suffix or 'bin'} size={path.stat().st_size}]")
            except Exception as e:
                chunks.append(f"[ATTACH_ERR {path}: {e}]")
        return "\n\n".join(chunks)


    def _log_chat(self, role: str, text: str):
        if role == "tool" and text and len(text) > 6000:
            text = text[:6000] + "\n… [truncated]"
        if role == "user":
            head = "╭─  شما"
            body_prefix = "│  "
            foot = "╰────────"
        elif role == "assistant":
            head = "╭─  دستیار"
            body_prefix = "│  "
            foot = "╰────────"
        elif role == "system":
            head = "· سیستم"
            body_prefix = "  "
            foot = ""
        else:
            head = f"╭─  {role}"
            body_prefix = "│  "
            foot = "╰────────"
        lines = str(text).splitlines() or [""]
        body = "\n".join(body_prefix + ln for ln in lines)
        block = f"\n{head}\n{body}\n{foot}\n" if foot else f"\n{head}\n{body}\n"
        try:
            self.chat_box.configure(state="normal")
            self.chat_box.insert("end", block)
            # trim rarely (every ~80 inserts) to avoid index cost
            n = getattr(self, "_log_count", 0) + 1
            self._log_count = n
            if n % 80 == 0:
                try:
                    line_count = int(float(self.chat_box.index("end-1c").split(".")[0]))
                    if line_count > 2400:
                        self.chat_box.delete("1.0", f"{line_count - 1800}.0")
                except Exception:
                    pass
            self.chat_box.see("end")
            self.chat_box.configure(state="disabled")
        except Exception:
            pass



    def _chat_mode_label(self) -> str:
        try:
            from chat_mode import resolve_turn, mode_label_fa
            rt = resolve_turn(bool(getattr(self.engine, "llm", None)), getattr(self, "chat_mode", "auto"))
            base = f"حالت: {rt.get('label_fa')} — {rt.get('description')}"
            if rt.get("use_model") and self.engine.llm:
                backend = getattr(self.engine, "backend", "") or "model"
                name = getattr(getattr(self.engine, "model_path", None), "name", None) or ""
                return f"{base} · {backend}" + (f" · {name}" if name else "")
            return base
        except Exception:
            if getattr(self, "chat_mode", "auto") in ("no_model", "tools_rag"):
                return "حالت: ابزار + RAG + وب"
            if self.engine.llm:
                return f"حالت: با مدل ({getattr(self.engine, 'backend', 'model')})"
            return "حالت: خودکار — مدل لود نشده (RAG + وب + ابزار)"

    def _on_chat_mode_menu(self, choice=None) -> None:
        label = (choice or (self._chat_mode_var.get() if hasattr(self, "_chat_mode_var") else "") or "").strip()
        mapping = {"خودکار": "auto", "فقط مدل": "with_model", "ابزار+RAG": "tools_rag"}
        self._set_chat_mode(mapping.get(label, "auto"))

    def _set_chat_mode(self, mode: str):
        try:
            from chat_mode import normalize_mode, set_chat_mode, mode_label_fa
            mode = normalize_mode(mode)
            set_chat_mode(mode)
            self.chat_mode = mode
            fa = mode_label_fa(mode)
        except Exception:
            mode = mode if mode in ("auto", "with_model", "tools_rag", "no_model", "model") else "auto"
            if mode == "model":
                mode = "with_model"
            if mode == "no_model":
                mode = "tools_rag"
            self.chat_mode = mode
            fa = {"auto": "خودکار", "with_model": "فقط مدل", "tools_rag": "ابزار+RAG"}.get(mode, mode)
        try:
            self.cfg["chat_mode"] = self.chat_mode
            save_ini(self.cfg)
        except Exception:
            pass
        try:
            if hasattr(self, "_chat_mode_var"):
                self._chat_mode_var.set(fa)
        except Exception:
            pass
        try:
            self._refresh_chat_status()
        except Exception:
            self.set_status(self._chat_mode_label())
        self._log_chat("system", self._chat_mode_label())

    def _refresh_chat_status(self) -> None:
        """Update header status line + bottom status consistently."""
        try:
            label = self._chat_mode_label()
            self.set_status(label)
            if hasattr(self, "chat_status"):
                short = label
                if len(short) > 64:
                    short = short[:61] + "…"
                self.chat_status.configure(text=short)
            if hasattr(self, "model_label") and getattr(self, "engine", None):
                mp = getattr(self.engine, "model_path", None)
                if mp:
                    self.model_label.configure(text=f"مدل: {getattr(mp, 'name', mp)}")
                elif not self.engine.llm:
                    self.model_label.configure(text="مدل: —")
        except Exception:
            pass

    def _set_chat_busy(self, busy: bool, status: str | None = None) -> None:
        self.busy = bool(busy)
        try:
            self.send_btn.configure(state="disabled" if busy else "normal")
        except Exception:
            pass
        try:
            if hasattr(self, "input"):
                self.input.configure(state="disabled" if busy else "normal")
        except Exception:
            pass
        if status is not None:
            try:
                self.set_status(status)
            except Exception:
                pass
            try:
                if hasattr(self, "chat_status"):
                    self.chat_status.configure(text=status[:64])
            except Exception:
                pass

    def _on_send(self):
        if getattr(self, "busy", False):
            try:
                self.set_status("در حال پردازش… صبر کنید یا توقف بزنید")
            except Exception:
                pass
            return

        if self.busy:
            return
        import time as _time
        now = _time.time()
        if now - getattr(self, "_last_send_ts", 0) < 0.35:
            return
        self._last_send_ts = now
        text = self._get_input_text()
        if not text:
            try:
                self.set_status("پیامی وارد کنید")
            except Exception:
                pass
            return
        self._clear_input()
        if text.startswith("/"):
            self._handle_slash(text)
            return
        if self._try_chat_command(text):
            return
        # Resolve mode for this turn
        try:
            from chat_mode import resolve_turn, normalize_mode
            self.chat_mode = normalize_mode(getattr(self, "chat_mode", "auto"))
            turn = resolve_turn(bool(self.engine.llm), self.chat_mode)
            force_no = not turn.get("use_model")
        except Exception:
            force_no = getattr(self, "chat_mode", "auto") in ("no_model", "tools_rag") or not self.engine.llm
        if force_no and getattr(self, "chat_mode", "") in ("with_model", "model") and not self.engine.llm:
            self._log_chat("system", "حالت «فقط مدل» است ولی مدلی لود نشده. از صفحه مدل‌ها لود کنید یا حالت را به خودکار تغییر دهید.")
            return
        if force_no or not self.engine.llm:
            # No local model (or user chose بدون مدل): intent → tool, else RAG+web
            self.messages.append({"role": "user", "content": text})
            self._log_chat("user", text)
            try:
                if hasattr(self, "_title_from_messages"):
                    self.session_title = self._title_from_messages()
            except Exception:
                pass
            try:
                if hasattr(self, "_autosave_session"):
                    self._autosave_session()
            except Exception:
                pass
            try:
                if hasattr(self, "_run_multi_intent") and self._run_multi_intent(text):
                    return
            except Exception:
                pass
            try:
                routed = route_intent(text)
            except Exception:
                routed = None
            if routed:
                self.busy = True
                self.send_btn.configure(state="disabled")
                self.set_status("اجرای ابزار…")
                if self._run_routed_tool(routed):
                    self.busy = False
                    try:
                        self.send_btn.configure(state="normal")
                    except Exception:
                        pass
                    self.set_status("آماده")
                    return
            self.busy = True
            self.send_btn.configure(state="disabled")
            self.set_status("بدون مدل محلی — پاسخ از RAG + وب…")
            threading.Thread(target=self._generate_no_model, args=(text,), daemon=True).start()
            return
        att_ctx = self._read_attachments_text()
        if att_ctx:
            text = text + "\n\n# Attachments\n" + att_ctx
            self._log_chat("system", f"پیوست: {len(self.attachments)} فایل")
            self.attachments.clear()
            self._refresh_attach_label()
        self.messages.append({"role": "user", "content": text})
        self._log_chat("user", text)
        try:
            if hasattr(self, "_title_from_messages"):
                self.session_title = self._title_from_messages()
            elif not getattr(self, "session_title", None):
                self.session_title = (text.strip().splitlines()[0][:56] or f"گفتگوی {getattr(self, 'session_id', '')}")
        except Exception:
            pass
        try:
            # save early so history has the turn even if app closes mid-reply
            if hasattr(self, "_autosave_session"):
                self._autosave_session()
        except Exception:
            pass
        try:
            from tool_budget import reset_turn
            reset_turn()
        except Exception:
            pass
        # Persian natural language → tool (fast path; model then summarizes)
        try:
            routed = route_intent(text)
        except Exception:
            routed = None
        if routed:
            self.busy = True
            self._asst_started = False
            self.send_btn.configure(state="disabled")
            self.set_status("اجرای ابزار…")
            if self._run_routed_tool(routed):
                return
        self.busy = True
        self._asst_started = False
        self.send_btn.configure(state="disabled")
        self.set_status("در حال پاسخ…")
        threading.Thread(target=self._generate, daemon=True).start()



    def _generate_no_model(self, query: str):
        """Fallback when no GGUF is loaded: answer from books (RAG) + web search."""
        parts = []
        parts.append("💬 حالت بدون مدل فعال است. پاسخ از کتاب‌های محلی (RAG)، وب و ابزارها.\n""برای چت با GGUF: صفحه مدل‌ها → لود. در تنظیمات می‌توانید حالت را عوض کنید.\n")
        # 1) Local RAG from books/
        try:
            from rag_local import rag_search, build_index, INDEX_PATH
            if not INDEX_PATH.exists():
                try:
                    build_index()
                except Exception:
                    pass
            res = rag_search(query, top_k=5)
            hits = []
            if isinstance(res, dict):
                hits = res.get("results") or res.get("hits") or []
                if not res.get("ok") and not hits:
                    hits = []
            if hits:
                parts.append("## از کتاب‌ها / دانش محلی\n")
                for i, h in enumerate(hits[:5], 1):
                    if isinstance(h, dict):
                        src = h.get("source") or h.get("id") or ""
                        snip = (h.get("text") or h.get("snippet") or "")[:500]
                        parts.append(f"{i}. ({src})\n{snip}\n")
                    else:
                        parts.append(f"{i}. {str(h)[:500]}\n")
            else:
                parts.append("## دانش محلی\nنتیجه‌ای در books/ و memory یافت نشد. فایل‌های txt/md را در پوشه books قرار دهید و ایندکس بسازید.\n")
        except Exception as e:
            parts.append(f"## دانش محلی\nخطا در RAG: {e}\n")

        # 2) Real web search (+ OSINT tools)
        try:
            res = {"ok": False}
            for _tn in ("web_search", "osint_search", "osint_duckduckgo"):
                try:
                    res = execute_tool(_tn, {"query": query, "max_results": 6})
                    if isinstance(res, dict) and (res.get("ok") or res.get("results") or res.get("items")):
                        break
                except Exception:
                    continue
            if res.get("ok"):
                data = res.get("results") or res.get("items") or res.get("data") or res
                parts.append("## نتایج جستجوی وب\n")
                if isinstance(data, list):
                    for i, item in enumerate(data[:5], 1):
                        if isinstance(item, dict):
                            title = item.get("title") or item.get("name") or ""
                            url = item.get("url") or item.get("href") or item.get("link") or ""
                            snip = item.get("snippet") or item.get("body") or item.get("description") or ""
                            parts.append(f"{i}. {title}\n{url}\n{str(snip)[:300]}\n")
                        else:
                            parts.append(f"{i}. {str(item)[:400]}\n")
                elif isinstance(data, dict) and data.get("results"):
                    for i, item in enumerate(data["results"][:5], 1):
                        parts.append(f"{i}. {item}\n")
                elif isinstance(data, str):
                    parts.append(data[:2000])
                else:
                    parts.append(str(data)[:2000])
            else:
                err = res.get("error") or res.get("message") or "جستجوی وب در دسترس نیست (اینترنت یا پروکسی را بررسی کنید)"
                parts.append(f"## جستجوی وب\n{err}\n")
        except Exception as e:
            parts.append(f"## جستجوی وب\nخطا: {e}\n")
        parts.append("\n---\nبرای پاسخ کامل‌تر یک فایل .gguf در پوشه models قرار دهید و از صفحه «مدل‌ها» لود کنید.")
        reply = "\n".join(parts)
        self.messages.append({"role": "assistant", "content": reply})
        try:
            from continuous_learn import learn_from_chat
            _u = ""
            for _m in reversed(self.messages):
                if _m.get("role") == "user":
                    _u = str(_m.get("content") or "")
                    break
            learn_from_chat(_u, reply)
        except Exception:
            pass
        def _done():
            self._log_chat("assistant", reply)
            try:
                self._set_chat_busy(False, "آماده | RAG+وب")
                self._refresh_chat_status()
            except Exception:
                self.busy = False
                try:
                    self.send_btn.configure(state="normal")
                except Exception:
                    pass
                self.set_status("آماده | مدل: — (حالت RAG+وب)")
        try:
            self.after(0, _done)
        except Exception:
            _done()

    def _generate(self):
        try:
            try:
                self.after(0, lambda: self.set_status("در حال تولید پاسخ…"))
                if hasattr(self, "chat_status"):
                    self.after(0, lambda: self.chat_status.configure(text="● تولید…"))
            except Exception:
                pass
            # Augment: RAG (books) + web → inject for model to read, then answer
            try:
                last_user = ""
                for m in reversed(self.messages):
                    if m.get("role") == "user" and not str(m.get("content", "")).startswith("[tool result"):
                        last_user = str(m.get("content") or "")
                        break
                if last_user and not last_user.startswith("{"):
                    _lu = last_user.strip()
                    web_on = bool(getattr(self, "osint_mode", False) or getattr(self, "web_search_mode", False))
                    # وب روشن → همیشه Google/وب + RAG برای پاسخ نهایی
                    _skip_aug = (not web_on) and (
                        len(_lu) < 12
                        or _lu.lower() in ("hi", "hello", "سلام", "درود", "خوبی", "hi!", "hey")
                        or _lu.startswith("/")
                    )
                    if not _skip_aug:
                        try:
                            self.after(0, lambda: self.set_status("جمع‌آوری وب + RAG…"))
                        except Exception:
                            pass
                        ctx = self._gather_augment_context(
                            last_user,
                            use_web=web_on,
                            use_rag=True,
                        )
                    else:
                        ctx = ""
                    if ctx:
                        self.messages.append({
                            "role": "system",
                            "content": (
                                "[منابع برای پاسخ نهایی]\n"
                                "از ترکیب این منابع یک پاسخ کامل و نهایی بده: "
                                "(1) نتایج وب/گوگل (2) دانش محلی RAG (3) دانش خودت.\n"
                                "تعارض منابع را بگو؛ منبع معتبرتر را ترجیح بده؛ در پایان منابع مهم را خلاصه کن.\n\n"
                                + ctx[:5500]
                            ),
                        })
                        try:
                            self.after(0, lambda: self._log_chat("system", "منابع وب + RAG برای پاسخ نهایی آماده شد."))
                        except Exception:
                            pass
            except Exception:
                pass
            # Dual router: optional small model suggests tool JSON first
            if self.agent_mode and getattr(self, "router", None) and self.router.enabled():
                try:
                    from agent_tools import tools_schema_for_prompt
                    err = self.router.ensure_tool_model(
                        n_ctx=int(get_cpu_profile().get('n_ctx') or 2048),

                        n_gpu_layers=_safe_int(get_cpu_profile().get("n_gpu_layers", self.cfg.get("n_gpu_layers", 0)), 0, -1, 999),
                        n_threads=_safe_int(self.cfg.get("threads", 4), 4, 1, 64),
                    )
                    if not err:
                        plan = self.router.plan_tools(self.messages[-8:], tools_schema_for_prompt(include_osint=True))
                        parsed = extract_tool_json(plan)
                        if parsed:
                            self.after(0, lambda: self._log_chat("system", "[Router] tool=" + str(parsed.get("tool"))))
                            self.after(0, lambda p=json.dumps(parsed, ensure_ascii=False): self._maybe_tool(p))
                            # still continue main model for user-facing answer
                except Exception:
                    pass
            from runtime_metrics import GenTimer
            _timer = GenTimer(str(getattr(self.engine, "model_path", "") or ""))
            _timer.start()
            msgs = self._build_messages()
            # Speed-tuned defaults: shorter completions feel snappier
            temp = _safe_float(
                self.cfg.get("gen_temperature") or self.cfg.get("temperature", 0.65),
                0.65, 0, 2,
            )
            mx = _safe_int(
                self.cfg.get("gen_max_tokens") or self.cfg.get("max_tokens", 512),
                512, 16, 8192,
            )
            # Fast mode from preset: keep replies tight
            try:
                if str(self.cfg.get("response_speed") or "").lower() in ("fast", "سریع"):
                    mx = min(mx, 384)
                    temp = min(temp, 0.55)
            except Exception:
                pass
            reply = ""
            use_cloud = bool(getattr(self, "chat_use_cloud", False))
            if not use_cloud:
                try:
                    from cloud_llm import is_cloud_active
                    if is_cloud_active() and not getattr(self.engine, "llm", None):
                        use_cloud = True
                except Exception:
                    pass
            if use_cloud:
                try:
                    from cloud_llm import chat_cloud, load_cloud_cfg
                    cfg = load_cloud_cfg()
                    if not (cfg.get("active") or cfg.get("enabled")):
                        raise RuntimeError("ابر فعال نیست — صفحه API → تست و فعال‌سازی")
                    self.after(0, lambda: self.set_status("☁ در حال تولید با API ابری…"))
                    r = chat_cloud(msgs, temperature=temp, max_tokens=mx)
                    if not r.get("ok"):
                        raise RuntimeError(r.get("error") or "cloud error")
                    reply = (r.get("text") or "").strip()
                    if reply:
                        self.after(0, lambda t=reply: self._append_token(t))
                    try:
                        self.after(0, lambda: self.set_status(f"☁ {r.get('model') or cfg.get('model')}"))
                    except Exception:
                        pass
                except Exception as e:
                    self.after(0, lambda: self._log_chat("system", f"خطا ابر: {e}"))
                    reply = ""
            else:
                stream = self.engine.chat(
                    msgs,
                    temperature=temp,
                    max_tokens=mx,
                    top_p=_safe_float(self.cfg.get("top_p", 0.88), 0.88, 0, 1),
                    top_k=_safe_int(self.cfg.get("top_k", 30), 30, 0, 100),
                    repeat_penalty=_safe_float(self.cfg.get("repeat_penalty", 1.06), 1.06, 1.0, 1.5),
                    stream=True,
                )
                full = []
                for chunk in stream:
                    if not self.busy:
                        break
                    try:
                        choices = chunk.get("choices") or [{}]
                        delta = (choices[0] or {}).get("delta") or {}
                        token = delta.get("content") or ""
                    except Exception:
                        token = ""
                    if token:
                        full.append(token)
                        try:
                            _timer.on_token()
                        except Exception:
                            pass
                        self.after(0, lambda t=token: self._append_token(t))
                reply = "".join(full).strip()
            try:
                m = _timer.finish(backend=getattr(self.engine, "backend", None))
                self._last_token_stats = m
                self.after(0, lambda: self.set_status(
                    f"⚡ {m.get('tokens_per_s')} tok/s | TTFT {m.get('ttft_s')}s | ~{m.get('tokens') or m.get('n_tokens') or len(full)} tok"
                ))
                try:
                    if hasattr(self, "chat_status"):
                        self.after(0, lambda: self.chat_status.configure(
                            text=f"⚡ {m.get('tokens_per_s')} tok/s"
                        ))
                except Exception:
                    pass
            except Exception:
                pass
            try:
                self.after(0, self._flush_tokens)
            except Exception:
                pass
            self._asst_started = False
            if reply:
                self.messages.append({"role": "assistant", "content": reply})
                try:
                    if hasattr(self, "_scan_reply_for_artifacts"):
                        self.after(0, lambda r=reply: self._scan_reply_for_artifacts(r))
                except Exception:
                    pass
                try:
                    if getattr(self, "osint_mode", False) or getattr(self, "web_search_mode", False):
                        self.after(0, self._show_web_citations)
                except Exception:
                    pass
                try:
                    from continuous_learn import learn_from_chat
                    _u = ""
                    for _m in reversed(self.messages):
                        if _m.get("role") == "user":
                            _u = str(_m.get("content") or "")
                            break
                    learn_from_chat(_u, reply)
                except Exception:
                    pass
                try:
                    from session_store import session_prefs
                    cap = int(session_prefs().get("max_messages_display") or 400)
                except Exception:
                    cap = 400
                if len(self.messages) > cap:
                    self.messages = self.messages[-(cap * 2 // 3):]
                try:
                    self.after(0, self._autosave_session)
                except Exception:
                    pass
                if self.engine.llm or self.agent_mode or self.osint_mode:
                    self.after(0, lambda: self._maybe_tool(reply))
        except Exception as e:
            err = f"Error: {e}\n{traceback.format_exc()[:400]}"
            self.after(0, lambda: self._log_chat("system", err))
        finally:
            def _done():
                try:
                    name = self.engine.model_path.name if self.engine.model_path else "—"
                    self._set_chat_busy(False, f"آماده | مدل: {name}")
                    self._refresh_chat_status()
                except Exception:
                    self.busy = False
                    try:
                        self.send_btn.configure(state="normal")
                    except Exception:
                        pass
            try:
                self.after(0, _done)
            except Exception:
                _done()

    def _export_chat(self):
        if not self.messages:
            messagebox.showinfo("خروجی", "پیامی برای خروجی نیست")
            return
        dest = filedialog.asksaveasfilename(
            defaultextension=".md",
            filetypes=[("Markdown", "*.md"), ("JSON", "*.json")],
            initialfile=f"chat_{self.session_id}.md",
        )
        if not dest:
            return
        path = Path(dest)
        try:
            if path.suffix.lower() == ".json":
                path.write_text(json.dumps(self.messages, ensure_ascii=False, indent=2), encoding="utf-8")
            else:
                lines = [f"# Chat {self.session_id}", ""]
                for m in self.messages:
                    lines.append(f"## {m.get('role')}\n\n{m.get('content', '')}\n")
                path.write_text("\n".join(lines), encoding="utf-8")
            messagebox.showinfo("خروجی", f"ذخیره شد:\n{path}")
        except Exception as e:
            messagebox.showerror("خطا", str(e))


    def _clear_chat_view(self):
        self.chat_box.configure(state="normal")
        self.chat_box.delete("1.0", "end")
        self.chat_box.configure(state="disabled")




    def _copy_chat_all(self):
        try:
            self.chat_box.configure(state="normal")
            text = self.chat_box.get("1.0", "end-1c")
            self.chat_box.configure(state="disabled")
            self.clipboard_clear()
            self.clipboard_append(text)
            self.set_status("متن چت در کلیپ‌بورد کپی شد")
        except Exception as e:
            self.set_status(f"کپی ناموفق: {e}")


    def _append_token(self, token: str):
        if not hasattr(self, "_token_buf") or self._token_buf is None:
            self._token_buf = []
        self._token_buf.append(token)
        if getattr(self, "_token_flush_id", None) is None:
            self._token_flush_id = self.after(32, self._flush_tokens)


    def _flush_tokens(self):
        self._token_flush_id = None
        buf = getattr(self, "_token_buf", None) or []
        self._token_buf = []
        if not buf:
            return
        chunk = "".join(buf)
        try:
            self.chat_box.configure(state="normal")
            if not self._asst_started:
                self.chat_box.insert("end", "\n╭─  دستیار\n│  ")
                self._asst_started = True
            self.chat_box.insert("end", chunk)
            # scroll at most ~12 times/sec effective via batch already
            self.chat_box.see("end")
            self.chat_box.configure(state="disabled")
        except Exception:
            pass


    def _build_messages(self):
        base = (self.system_prompt or "").strip()
        if not base:
            base = (
                "You are Elf Ranr, a precise bilingual (Persian/English) desktop assistant. "
                "Answer clearly, structure long answers with short headings, and say when you are unsure. "
                "Prefer Persian when the user writes in Persian."
            )
        sys_content = base + identity_system_suffix()
        # Tools schema only when agent/osint — keeps pure chat prompts short & fast
        if self.agent_mode or self.osint_mode:
            try:
                sys_content += "\n\n" + tools_schema_for_prompt(include_osint=True)
            except Exception:
                pass
            try:
                sys_content += "\n" + persian_tool_examples()
            except Exception:
                pass
            sys_content += (
                "\n--- tool policy ---\n"
                "کاربر اغلب فارسی می‌نویسد. اگر کار واقعی (فایل، شبکه، اسکن، سند) لازم است "
                "فقط یک JSON ابزار معتبر بده، بدون توضیح قبل از JSON.\n"
                "کد: make_code_file با arguments.code و language.\n"
                "سند: make_document fmt=docx|pdf.\n"
                "اگر فقط گفتگو است، مستقیم پاسخ بده و JSON ابزار نساز."
            )
        if self.osint_mode:
            sys_content += (
                "\nOSINT mode: فقط منابع عمومی؛ داده خصوصی را حدس نزن؛ "
                "اگر ابزاری شکست خورد صادقانه بگو."
            )
        if getattr(self, "web_search_mode", False) and not self.osint_mode:
            sys_content += "\nحالت وب+دانش فعال است: اگر بلوک [منابع برای پاسخ نهایی] آمد، حتماً پاسخ کامل و یکپارچه از وب+RAG+دانش خودت بساز؛ فقط نقل‌قول نکن."
        out = [{"role": "system", "content": sys_content}]
        # Keep last turns; summarize older for long sessions
        msgs = self.messages[-16:]  # speed: tighter context window
        if len(self.messages) > 24:
            try:
                from session_memory import extractive_summary
                summ = extractive_summary(self.messages[:-20], max_chars=900)
                if summ:
                    out.append({"role": "system", "content": "[خلاصه گفتگوی قبلی]\n" + summ})
            except Exception:
                pass
        # drop empty / pure noise
        for m in msgs:
            if not isinstance(m, dict):
                continue
            content = str(m.get("content") or "").strip()
            if not content:
                continue
            role = m.get("role") or "user"
            out.append({"role": role, "content": content})
        return out


    def _gather_augment_context(self, query: str, use_web: bool = False, use_rag: bool = True) -> str:
        """Build fused context: Google/web engines + local RAG books + light OSINT for final answer."""
        parts: list[str] = []
        q = (query or "").strip()
        if not q:
            return ""

        # RAG / books
        if use_rag:
            try:
                from agent_tools import execute_tool
                rag = execute_tool("rag_search", {"query": q, "top_k": 6})
                if isinstance(rag, dict) and rag.get("ok"):
                    hits = rag.get("hits") or rag.get("results") or rag.get("items") or []
                    if hits:
                        lines = ["## دانش محلی (کتاب/اسناد)"]
                        for i, h in enumerate(hits[:4], 1):
                            if isinstance(h, dict):
                                lines.append(f"{i}. {h.get('text') or h.get('content') or h.get('snippet') or h}")
                            else:
                                lines.append(f"{i}. {h}")
                        parts.append("\n".join(str(x)[:800] for x in lines))
            except Exception:
                pass

        # Real web + OSINT
        want_web = bool(use_web or getattr(self, "osint_mode", False) or getattr(self, "web_search_mode", False))
        if want_web:
            web_lines = ["## نتایج وب واقعی (Google + Bing + DDG + …)"]
            data = None
            self._last_web_citations = []

            # Primary: multi-engine web_search_opt (Google/Bing/DDG/Wiki/Brave)
            try:
                from web_search_opt import web_search as _ws_opt
                _ws = _ws_opt(q, max_results=10)
                if isinstance(_ws, dict) and (_ws.get("results") or _ws.get("ok")):
                    data = _ws.get("results") or _ws
                    eng = _ws.get("engines") or _ws.get("engine") or ""
                    web_lines.append(f"(موتورها: {eng})")
            except Exception:
                pass
            try:
                from agent_tools import execute_tool
                # ordered fallbacks for real search
                for tool_name, args in (
                    ("web_search", {"query": q, "max_results": 10}),
                    ("osint_search", {"query": q, "max_results": 8}),
                    ("osint_duckduckgo", {"query": q, "max_results": 8}),
                ):
                    try:
                        res = execute_tool(tool_name, args)
                        if not isinstance(res, dict):
                            continue
                        if res.get("ok") is False and not (res.get("results") or res.get("items")):
                            continue
                        data = res.get("results") or res.get("items") or res.get("data") or res
                        if data:
                            web_lines.append(f"(منبع: {tool_name})")
                            break
                    except Exception:
                        continue

                if data:
                    if isinstance(data, list):
                        for i, item in enumerate(data[:8], 1):
                            if isinstance(item, dict):
                                title = item.get("title") or item.get("name") or ""
                                url = item.get("url") or item.get("href") or item.get("link") or ""
                                snip = item.get("snippet") or item.get("body") or item.get("text") or item.get("description") or ""
                                web_lines.append(f"{i}. [{i}] {title}\n   {url}\n   {str(snip)[:500]}")
                                try:
                                    self._last_web_citations.append({"i": i, "title": title, "url": url})
                                except Exception:
                                    pass
                            else:
                                web_lines.append(f"{i}. {str(item)[:500]}")
                    elif isinstance(data, dict):
                        if data.get("results"):
                            for i, item in enumerate(data["results"][:8], 1):
                                web_lines.append(f"{i}. {item}")
                        else:
                            # avoid dumping whole error dict as "results"
                            if data.get("error") and not data.get("ok"):
                                web_lines.append(f"(خطا: {data.get('error')})")
                            else:
                                web_lines.append(str({k: data.get(k) for k in list(data)[:12]})[:1500])
                    else:
                        web_lines.append(str(data)[:1500])
                else:
                    web_lines.append("(جستجو ناموفق یا بدون اینترنت — فقط دانش مدل/کتاب)")

                # Light OSINT when query looks like domain / email / phone / username
                extra = []
                ql = q.lower()
                tokens = q.replace(",", " ").split()
                last = tokens[-1] if tokens else q
                # domain
                if any(x in ql for x in (".com", ".org", ".net", ".ir", "www.", "http", "دامنه", "domain")) or (
                    "." in last and "@" not in last and len(last) > 3
                ):
                    for tool, args in (
                        ("osint_dns", {"domain": last.replace("https://", "").replace("http://", "").split("/")[0]}),
                        ("osint_whois", {"domain": last.replace("https://", "").replace("http://", "").split("/")[0]}),
                    ):
                        try:
                            r2 = execute_tool(tool, args)
                            if isinstance(r2, dict) and (r2.get("ok") or r2.get("summary_fa") or r2.get("records")):
                                extra.append(r2)
                        except Exception:
                            pass
                # email
                if "@" in q or "ایمیل" in ql or "email" in ql:
                    em = last if "@" in last else next((t for t in tokens if "@" in t), "")
                    if em:
                        try:
                            r2 = execute_tool("email_full", {"email": em})
                            if isinstance(r2, dict):
                                extra.append(r2)
                        except Exception:
                            try:
                                r2 = execute_tool("osint_email", {"email": em})
                                if isinstance(r2, dict):
                                    extra.append(r2)
                            except Exception:
                                pass
                # phone-ish
                digits = "".join(c for c in q if c.isdigit())
                if len(digits) >= 10 or "تلفن" in ql or "phone" in ql:
                    try:
                        r2 = execute_tool("osint_phone_basic", {"phone": digits or q})
                        if isinstance(r2, dict):
                            extra.append(r2)
                    except Exception:
                        pass
                # username / social
                if any(x in ql for x in ("@", "یوزر", "username", "اینستا", "تلگرام", "github", "twitter", "x.com")):
                    user = last.lstrip("@")
                    try:
                        r2 = execute_tool("osint_social_footprint", {"username": user})
                        if isinstance(r2, dict) and (r2.get("ok") or r2.get("summary_fa")):
                            extra.append(r2)
                    except Exception:
                        try:
                            r2 = execute_tool("osint_username", {"username": user})
                            if isinstance(r2, dict):
                                extra.append(r2)
                        except Exception:
                            pass

                if extra:
                    web_lines.append("## اوسینت تکمیلی")
                    for ex in extra[:5]:
                        if isinstance(ex, dict):
                            if ex.get("summary_fa"):
                                web_lines.append(str(ex.get("summary_fa"))[:1200])
                            else:
                                keys = ("ok", "domain", "email", "phone", "records", "provider", "summary", "error")
                                web_lines.append(str({k: ex.get(k) for k in keys if k in ex})[:900])
                        else:
                            web_lines.append(str(ex)[:500])
                parts.append("\n".join(web_lines))
            except Exception as e:
                parts.append(f"## نتایج وب\nخطا: {e}")

        if not parts:
            return ""
        header = (
            "فقط بر اساس منابع زیر و دانش خود پاسخ بده. "
            "منابع را جمع‌بندی کن؛ اگر منبعی نیست صریح بگو.\n"
        )
        return header + "\n".join(parts)



    def _show_web_citations(self) -> None:
        cites = getattr(self, "_last_web_citations", None) or []
        if not cites:
            return
        lines = ["📚 منابع این پاسخ:"]
        for c in cites[:8]:
            if isinstance(c, dict):
                lines.append("[%s] %s — %s" % (c.get("i"), c.get("title") or "", c.get("url") or ""))
            else:
                lines.append(str(c))
        try:
            self._log_chat("system", "\n".join(lines))
        except Exception:
            pass

    def _show_chat_empty_hint(self) -> None:
        try:
            if getattr(self, "messages", None):
                return
            self._log_chat(
                "system",
                "شروع گفتگو:\n"
                "• سؤال بپرسید یا فایل پیوست کنید\n"
                "• «وب + دانش» را برای پاسخ با گوگل+RAG روشن کنید\n"
                "• ایجنت را برای اجرای ابزار (با تأیید) روشن کنید\n"
                "• Ctrl+N گفتگوی جدید · توقف برای قطع تولید",
            )
        except Exception:
            pass


    def _show_token_stats(self) -> None:
        m = getattr(self, "_last_token_stats", None) or {}
        if not m:
            try:
                self.set_status("هنوز آماری از تولید نیست")
            except Exception:
                pass
            return
        msg = (
            "آمار آخرین پاسخ:\n"
            f"سرعت: {m.get('tokens_per_s')} tok/s\n"
            f"TTFT: {m.get('ttft_s')}s\n"
            f"جزئیات: {m}"
        )
        try:
            from tkinter import messagebox
            messagebox.showinfo("آمار توکن", str(msg)[:800])
        except Exception:
            self._log_chat("system", str(msg)[:500])

    def _regenerate_last(self) -> None:

        """Drop last assistant reply and generate again from current history."""
        if self.busy:
            return
        msgs = list(getattr(self, "messages", []) or [])
        if not msgs:
            try:
                self.set_status("پیامی برای تولید مجدد نیست")
            except Exception:
                pass
            return
        # remove trailing assistant / system citation noise after last user
        while msgs and msgs[-1].get("role") in ("assistant",):
            msgs.pop()
        # also strip trailing system resource blocks injected for last turn
        while msgs and msgs[-1].get("role") == "system" and str(msgs[-1].get("content") or "").startswith("[منابع"):
            msgs.pop()
        self.messages = msgs
        try:
            self._clear_chat_view()
            for m in self.messages:
                role = m.get("role") or "user"
                content = str(m.get("content") or "")
                if role == "system" and content.startswith("["):
                    continue
                self._log_chat(role if role != "assistant" else "assistant", content)
        except Exception:
            pass
        try:
            self._log_chat("system", "↻ تولید مجدد پاسخ…")
        except Exception:
            pass
        try:
            self._generate()
        except Exception as e:
            try:
                self._log_chat("system", f"تولید مجدد ناموفق: {e}")
            except Exception:
                pass

    def _edit_last_user(self) -> None:
        """Load last user message into input; remove it and following replies so user can re-send."""
        if self.busy:
            return
        msgs = list(getattr(self, "messages", []) or [])
        last_user = None
        idx = None
        for i in range(len(msgs) - 1, -1, -1):
            if msgs[i].get("role") == "user" and not str(msgs[i].get("content") or "").startswith("[tool"):
                last_user = str(msgs[i].get("content") or "")
                idx = i
                break
        if not last_user or idx is None:
            try:
                self.set_status("سؤال قبلی پیدا نشد")
            except Exception:
                pass
            return
        self.messages = msgs[:idx]
        try:
            self.input.delete("1.0", "end")
            self.input.insert("1.0", last_user)
        except Exception:
            try:
                self.input.delete(0, "end")
                self.input.insert(0, last_user)
            except Exception:
                pass
        try:
            self._clear_chat_view()
            for m in self.messages:
                role = m.get("role") or "user"
                content = str(m.get("content") or "")
                if role == "system" and str(content).startswith("["):
                    continue
                self._log_chat("assistant" if role == "assistant" else role, content)
            self._log_chat("system", "سؤال در کادر است — ویرایش کنید و ارسال را بزنید.")
        except Exception:
            pass


    def _on_stop(self):
        self.busy = False
        try:
            self._set_chat_busy(False, "متوقف شد")
        except Exception:
            try:
                self.send_btn.configure(state="normal")
            except Exception:
                pass
            try:
                self.send_btn.configure(state="normal")
            except Exception:
                pass
        try:
            self._asst_started = False
            self._flush_tokens()
        except Exception:
            pass
        try:
            self._log_chat("system", "تولید پاسخ متوقف شد.")
        except Exception:
            pass
        try:
            self._refresh_chat_status()
        except Exception:
            pass



    def _get_input_text(self) -> str:
        try:
            return (self.input.get("1.0", "end") or "").strip()
        except Exception:
            try:
                return (self.input.get() or "").strip()
            except Exception:
                return ""


    def _clear_input(self):
        try:
            self.input.delete("1.0", "end")
        except Exception:
            try:
                self.input.delete(0, "end")
            except Exception:
                pass


    def _toggle_agent(self):
        self.agent_mode = bool(self.agent_sw.get())
        self._refresh_topbar()
        self._log_chat("system", "Agent روشن" if self.agent_mode else "Agent خاموش")


    def _toggle_osint(self):
        self.osint_mode = bool(self.osint_sw.get())
        self.web_search_mode = bool(self.osint_mode)
        try:
            self._refresh_topbar()
        except Exception:
            pass
        if self.osint_mode:
            self._log_chat(
                "system",
                "✓ وب + دانش روشن شد: Google/Bing/DDG + RAG + دانش مدل → پاسخ نهایی یکپارچه.\n"
                "پیام بعدی: نتایج وب (DuckDuckGo/جستجو) + در صورت تشخیص دامنه/ایمیل، DNS/WHOIS/ایمیل.",
            )
            try:
                self.chat_status.configure(text="وب+اوسینت ●")
            except Exception:
                pass
        else:
            self._log_chat("system", "جستجوی وب / اوسینت خاموش")
            try:
                self.chat_status.configure(text="")
            except Exception:
                pass




    def _rate_last(self, rating: int):
        try:
            user = asst = ""
            for m in reversed(getattr(self, "messages", []) or []):
                if not asst and m.get("role") == "assistant":
                    asst = str(m.get("content") or "")
                elif not user and m.get("role") == "user":
                    user = str(m.get("content") or "")
                if user and asst:
                    break
            from feedback_loop import submit_feedback
            r = submit_feedback(user, asst, int(rating))
            messagebox.showinfo("بازخورد", f"ثبت شد. ارتقا به دیتاست={r.get('promoted_to_dataset')}")
        except Exception as e:
            messagebox.showerror("بازخورد", str(e))


    def _on_chat_source_change(self, choice=None) -> None:
        try:
            v = (choice or self._chat_source_var.get() or "").strip()
        except Exception:
            v = "محلی"
        self.chat_use_cloud = v.startswith("☁") or v.startswith("ابر") or "cloud" in v.lower()
        try:
            if self.chat_use_cloud:
                from cloud_llm import load_cloud_cfg
                cfg = load_cloud_cfg()
                self.model_label.configure(
                    text=f"ابر: {cfg.get('provider') or '?'} / {cfg.get('model') or '?'}"
                )
                self.chat_status.configure(text="API ابری")
            else:
                name = "—"
                try:
                    if getattr(self, "engine", None) and getattr(self.engine, "path", None):
                        name = Path(self.engine.path).name
                    elif getattr(self.engine, "meta", None):
                        name = str((self.engine.meta or {}).get("name") or "—")
                except Exception:
                    pass
                self.model_label.configure(text=f"مدل: {name}")
                self.chat_status.configure(text="")
        except Exception:
            pass

    def _refresh_chat_source_menu(self) -> None:
        try:
            from cloud_llm import is_cloud_active, load_cloud_cfg
            cfg = load_cloud_cfg()
            cloud_lbl = f"☁ ابر ({cfg.get('provider') or 'api'})"
            vals = ["محلی", cloud_lbl]
            self._chat_source_menu.configure(values=vals)
            if is_cloud_active() and getattr(self, "chat_use_cloud", False):
                self._chat_source_var.set(cloud_lbl)
            self._on_chat_source_change(self._chat_source_var.get())
        except Exception:
            pass


    def _reply_with_best_backend(self, messages, temperature=0.7, max_tokens=1024):
        """Local engine or active cloud API based on chat source selector."""
        use_cloud = bool(getattr(self, "chat_use_cloud", False))
        if not use_cloud:
            try:
                from cloud_llm import is_cloud_active
                # auto if no local llm and cloud active
                if is_cloud_active() and not (getattr(self, "engine", None) and getattr(self.engine, "llm", None)):
                    use_cloud = True
            except Exception:
                pass
        if use_cloud:
            try:
                from cloud_llm import chat_cloud, load_cloud_cfg
                cfg = load_cloud_cfg()
                if not (cfg.get("active") or cfg.get("enabled")):
                    return {"ok": False, "text": "ابر فعال نیست. از صفحه API → تست و فعال‌سازی.", "error": "cloud inactive"}
                r = chat_cloud(messages, temperature=temperature, max_tokens=max_tokens)
                if r.get("ok"):
                    return {"ok": True, "text": r.get("text") or "", "backend": "cloud", "model": r.get("model")}
                return {"ok": False, "text": "", "error": r.get("error") or "cloud error"}
            except Exception as e:
                return {"ok": False, "text": "", "error": str(e)}
        # local
        try:
            if not getattr(self, "engine", None) or not getattr(self.engine, "llm", None):
                return {"ok": False, "text": "", "error": "no_local_model"}
            out = self.engine.chat(messages, temperature=temperature, max_tokens=max_tokens)
            if isinstance(out, dict):
                return {"ok": True, "text": out.get("content") or out.get("text") or str(out), "backend": "local"}
            return {"ok": True, "text": str(out), "backend": "local"}
        except Exception as e:
            return {"ok": False, "text": "", "error": str(e)}

    def _cloud_reply(self):
        try:
            self.chat_use_cloud = True
            self._refresh_chat_source_menu()
        except Exception:
            pass
        user = ""
        for m in reversed(getattr(self, "messages", []) or []):
            if m.get("role") == "user":
                user = str(m.get("content") or "")
                break
        if not user:
            messagebox.showinfo("ابری", "پیام کاربر یافت نشد")
            return
        def work():
            try:
                from cloud_llm import chat_cloud
                msgs = [{"role": m.get("role"), "content": str(m.get("content") or "")} for m in (self.messages or [])[-8:]]
                if not msgs:
                    msgs = [{"role": "user", "content": user}]
                r = chat_cloud(msgs)
                text = r.get("text") if r.get("ok") else str(r)
                def done():
                    self.messages.append({"role": "assistant", "content": text})
                    self._log_chat("assistant", text)
                    try:
                        from continuous_learn import learn_from_chat
                        learn_from_chat(user, text)
                    except Exception:
                        pass
                self.after(0, done)
            except Exception as e:
                self.after(0, lambda: messagebox.showerror("ابری", str(e)))
        __import__("threading").Thread(target=work, daemon=True).start()
