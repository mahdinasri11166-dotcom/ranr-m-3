# -*- coding: utf-8 -*-
"""Session list / load / save"""
from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime

try:
    from tkinter import messagebox
except Exception:
    messagebox = None  # type: ignore

try:
    import customtkinter as ctk
except Exception:
    ctk = None  # type: ignore

UI = {}
ui_font = lambda *a, **k: None

class SessionsFlowMixin:

    def _schedule_session_filter(self):
        try:
            if self._session_filter_after:
                self.after_cancel(self._session_filter_after)
        except Exception:
            pass
        self._session_filter_after = self.after(200, lambda: self._refresh_sessions_ui(force=False))

    def _clear_session_filter(self):
        try:
            self.session_search.delete(0, "end")
        except Exception:
            pass
        self._refresh_sessions_ui(force=True)

    def _enforce_session_limit_ui(self):
        try:
            from session_store import enforce_session_limit, session_prefs
            r = enforce_session_limit()
            (messagebox.showinfo if messagebox else lambda *a, **k: None)("سشن‌ها", f"نگه‌داری تا {session_prefs().get('max_sessions')} مورد.\nحذف‌شده: {len(r.get('removed') or [])}")
            self._refresh_sessions_ui(force=True)
        except Exception as e:
            (messagebox.showerror if messagebox else lambda *a, **k: None)("سشن‌ها", str(e))

    def _apply_current_topic(self):
        topic = ""
        try:
            topic = (self.session_topic_edit.get() or "").strip()
        except Exception:
            pass
        if not topic:
            (messagebox.showinfo if messagebox else lambda *a, **k: None)("موضوع", "موضوع را بنویسید")
            return
        self.session_topic_name = topic
        try:
            from config_loader import sessions_dir
            path = sessions_dir() / f"session_{self.session_id}.json"
            if path.exists():
                from session_store import session_set_topic
                session_set_topic(path.name, topic)
            (messagebox.showinfo if messagebox else lambda *a, **k: None)("موضوع", f"موضوع سشن: {topic}")
            self._refresh_sessions_ui(force=True)
        except Exception as e:
            (messagebox.showerror if messagebox else lambda *a, **k: None)("موضوع", str(e))

    def _refresh_sessions_ui(self, force: bool = True):
        try:
            global UI, ui_font, ctk, messagebox
            try:
                from ui.pages import hub_pages as _hp
                if getattr(_hp, "UI", None):
                    UI = _hp.UI
                if getattr(_hp, "ui_font", None):
                    ui_font = _hp.ui_font
            except Exception:
                pass
            if ctk is None:
                import customtkinter as ctk  # type: ignore
            from session_store import session_list, list_topics
            from config_loader import sessions_dir
            q = ""
            try:
                q = (self.session_search.get() or "").strip()
            except Exception:
                pass
            topic = "all"
            try:
                topic = self.session_topic.get()
            except Exception:
                pass
            try:
                tops = ["all"] + list_topics()
                self.session_topic.configure(values=tops)
            except Exception:
                pass
            res = session_list(query=q or None, topic=None if topic == "all" else topic)
            items = res.get("sessions") or []
            for w in self.sessions_list.winfo_children():
                w.destroy()
            if not items:
                ctk.CTkLabel(
                    self.sessions_list,
                    text="هنوز گفتگویی در تاریخچه نیست.\nبا «گفتگوی جدید» شروع کنید؛ گفتگوها خودکار ذخیره می‌شوند.",
                    text_color=UI.get("muted", "#94a3b8"),
                    justify="right",
                ).pack(pady=24, padx=12, anchor="e")
                return
            for it in items:
                if it.get("error"):
                    continue
                path = Path(it.get("path") or (sessions_dir() / it["file"]))
                pinned = bool(it.get("pinned"))
                row = ctk.CTkFrame(
                    self.sessions_list,
                    fg_color=UI.get("card", "#151c2c"),
                    corner_radius=12,
                    border_width=1,
                    border_color=UI.get("accent", "#a3e635") if pinned else UI.get("border_soft", "#1e293b"),
                )
                row.pack(fill="x", pady=5, padx=6)

                head = ctk.CTkFrame(row, fg_color="transparent")
                head.pack(fill="x", padx=10, pady=(10, 2))
                pin_mark = "📌 " if pinned else ""
                title = pin_mark + str(it.get("title") or it.get("file") or "بدون عنوان")
                ctk.CTkLabel(head, text=title, font=ui_font(14, "bold"), anchor="e").pack(side="right")
                try:
                    saved = str(it.get("saved_at") or "")[:19].replace("T", " ")
                except Exception:
                    saved = ""
                meta = (
                    f"{it.get('topic', 'عمومی')}  ·  {it.get('messages') or it.get('message_count') or 0} پیام  ·  "
                    f"{it.get('model') or 'بدون مدل'}"
                    + (f"  ·  {saved}" if saved else "")
                )
                ctk.CTkLabel(row, text=meta, text_color=UI.get("muted", "#94a3b8"), font=ui_font(11), anchor="e").pack(
                    anchor="e", padx=10
                )

                btns = ctk.CTkFrame(row, fg_color="transparent")
                btns.pack(fill="x", padx=8, pady=(8, 10))
                # primary
                ctk.CTkButton(
                    btns, text="ادامه گفتگو", width=110, height=30,
                    fg_color=UI.get("accent", "#a3e635"), text_color="#052e16",
                    command=lambda p=path: self._load_session(p),
                ).pack(side="right", padx=3)
                ctk.CTkButton(
                    btns, text="ویرایش نام", width=90, height=30,
                    fg_color=UI.get("panel2", "#1e293b"),
                    command=lambda p=path: self._rename_session(p),
                ).pack(side="right", padx=3)
                ctk.CTkButton(
                    btns, text="موضوع", width=70, height=30,
                    fg_color=UI.get("panel2", "#1e293b"),
                    command=lambda p=path: self._rename_session_topic(p),
                ).pack(side="right", padx=3)
                ctk.CTkButton(
                    btns, text=("برداشتن سنجاق" if pinned else "سنجاق"), width=100, height=30,
                    fg_color=UI.get("accent3", "#c084fc") if not pinned else UI.get("panel2", "#1e293b"),
                    command=lambda p=path: self._pin_session(p),
                ).pack(side="left", padx=2)
                ctk.CTkButton(
                    btns, text="کپی", width=55, height=30,
                    fg_color=UI.get("panel2", "#1e293b"),
                    command=lambda p=path: self._duplicate_session(p),
                ).pack(side="left", padx=2)
                ctk.CTkButton(
                    btns, text="خروجی", width=60, height=30,
                    fg_color=UI.get("panel2", "#1e293b"),
                    command=lambda p=path: self._export_session_item(p),
                ).pack(side="left", padx=2)
                ctk.CTkButton(
                    btns, text="حذف", width=55, height=30,
                    fg_color=UI.get("danger", "#fb7185"), text_color="#1a0a0a",
                    command=lambda p=path: self._delete_session(p),
                ).pack(side="left", padx=2)
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("سشن", str(e))
            except Exception:
                pass

    def _rename_session_topic(self, path: Path):
        try:
            from tkinter import simpledialog
            data = json.loads(path.read_text(encoding="utf-8"))
            cur = str(data.get("topic") or "عمومی")
            topic = simpledialog.askstring("موضوع گفتگو", "موضوع جدید:", initialvalue=cur)
            if topic is None:
                return
            topic = (topic or "عمومی").strip() or "عمومی"
            from session_store import session_set_topic
            session_set_topic(path.name, topic)
            self._refresh_sessions_ui(force=True)
            try:
                self.set_status(f"موضوع → {topic}")
            except Exception:
                pass
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("موضوع", str(e))
            except Exception:
                pass

    def _rename_session(self, path: Path):
        try:
            from tkinter import simpledialog
            data = json.loads(path.read_text(encoding="utf-8"))
            cur = str(data.get("title") or path.stem)
            new = simpledialog.askstring("ویرایش نام گفتگو", "نام جدید گفتگو:", initialvalue=cur)
            if new is None:
                return
            new = new.strip()
            if not new:
                return
            from session_store import session_rename
            r = session_rename(path.name, new)
            if not r.get("ok"):
                # fallback write
                data["title"] = new
                path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            # if this is the active session, sync title
            try:
                sid = str(data.get("id") or path.stem.replace("session_", ""))
                if str(getattr(self, "session_id", "")) == sid:
                    self.session_title = new
            except Exception:
                pass
            self._refresh_sessions_ui(force=True)
            try:
                self.set_status(f"نام گفتگو: {new}")
            except Exception:
                pass
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("ویرایش نام", str(e))
            except Exception:
                pass

    def _pin_session(self, path: Path):
        try:
            from session_store import session_pin
            r = session_pin(path.name)
            self._refresh_sessions_ui(force=True)
            try:
                self.set_status("سنجاق شد" if r.get("pinned") else "سنجاق برداشته شد")
            except Exception:
                pass
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("سنجاق", str(e))
            except Exception:
                pass

    def _duplicate_session(self, path: Path):
        try:
            from session_store import session_duplicate
            r = session_duplicate(path.name)
            if not r.get("ok"):
                (messagebox.showerror if messagebox else lambda *a, **k: None)("کپی", r.get("error") or "ناموفق")
                return
            self._refresh_sessions_ui(force=True)
            try:
                self.set_status(f"کپی ساخته شد: {r.get('title')}")
            except Exception:
                pass
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("کپی", str(e))
            except Exception:
                pass

    def _export_session_item(self, path: Path):
        try:
            from session_store import session_export_md
            r = session_export_md(path.name)
            if r.get("ok"):
                try:
                    (messagebox.showinfo if messagebox else lambda *a, **k: None)("خروجی", f"ذخیره شد:\n{r.get('path')}")
                except Exception:
                    pass
            else:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("خروجی", r.get("error") or "ناموفق")
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("خروجی", str(e))
            except Exception:
                pass

    def _load_session(self, path: Path):
        """Load a saved chat from history and continue on the chat page."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.messages = list(data.get("messages") or [])
            sid = data.get("id") or data.get("session_id") or path.stem.replace("session_", "")
            self.session_id = str(sid)
            self.session_title = (data.get("title") or f"گفتگو {self.session_id}")
            self.session_topic_name = data.get("topic") or "عمومی"
            try:
                if hasattr(self, "session_topic_edit"):
                    self.session_topic_edit.delete(0, "end")
                    self.session_topic_edit.insert(0, self.session_topic_name)
            except Exception:
                pass
            # redraw transcript
            try:
                self.chat_box.configure(state="normal")
                self.chat_box.delete("1.0", "end")
                self.chat_box.configure(state="disabled")
            except Exception:
                pass
            self._asst_started = False
            shown = 0
            for msg in self.messages:
                role = msg.get("role") or "assistant"
                content = str(msg.get("content") or "")
                if not content:
                    continue
                # skip pure internal tool dumps for cleaner history view
                if role == "system" and content.startswith("[Context for this answer"):
                    continue
                try:
                    self._log_chat(role, content[:8000])
                except Exception:
                    try:
                        self._log(role, content[:4000])
                    except Exception:
                        pass
                shown += 1
            try:
                self.show_page("chat")
            except Exception:
                pass
            self.set_status(f"ادامه از تاریخچه: {self.session_title} ({shown} پیام)")
            try:
                self._refresh_topbar()
            except Exception:
                pass
            try:
                self._log_chat("system", f"سشن «{self.session_title}» بارگذاری شد — می‌توانید ادامه دهید.")
            except Exception:
                pass
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("سشن", str(e))
            except Exception:
                pass

    def _delete_session(self, path: Path):
        try:
            if not (messagebox.askyesno if messagebox else lambda *a, **k: True)("حذف", f"حذف شود؟\n{path.name}"):
                return
        except Exception:
            return
        try:
            path.unlink()
            self._refresh_sessions_ui(force=True)
        except Exception as e:
            try:
                (messagebox.showerror if messagebox else lambda *a, **k: None)("خطا", str(e))
            except Exception:
                pass

    def _title_from_messages(self, messages=None) -> str:
        msgs = messages if messages is not None else getattr(self, "messages", None) or []
        for m in msgs:
            if isinstance(m, dict) and m.get("role") == "user":
                text = str(m.get("content") or "").strip().splitlines()[0]
                if text:
                    return (text[:56] + ("…" if len(text) > 56 else ""))
        sid = getattr(self, "session_id", None) or datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"گفتگوی {sid}"

    def _new_session(self):
        """Start a fresh chat; previous conversation is saved into history."""
        try:
            if getattr(self, "messages", None):
                # update title from content before save
                try:
                    self.session_title = self._title_from_messages()
                except Exception:
                    pass
                self._autosave_session()
        except Exception:
            pass
        try:
            from datetime import datetime
            self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        except Exception:
            import time
            self.session_id = str(int(time.time()))
        self.messages = []
        try:
            self._session_tool_allow = set()
        except Exception:
            pass
        self.session_title = f"گفتگوی {self.session_id}"
        self.session_topic_name = getattr(self, "session_topic_name", None) or "عمومی"
        self._asst_started = False
        try:
            self.chat_box.configure(state="normal")
            self.chat_box.delete("1.0", "end")
            self.chat_box.configure(state="disabled")
        except Exception:
            pass
        # create history entry immediately so it appears under «گفتگوها»
        try:
            self._autosave_session()
        except Exception:
            pass
        try:
            self._log_chat(
                "system",
                f"گفتگوی جدید «{self.session_title}»\n"
                "در تاریخچه ذخیره می‌شود. پس از خاموشی سیستم از صفحه «گفتگوها» ادامه دهید.",
            )
        except Exception:
            try:
                self._log_system("New session")
            except Exception:
                pass
        try:
            self.set_status(f"گفتگوی جدید: {self.session_id}")
        except Exception:
            pass
        try:
            self.show_page("chat")
        except Exception:
            pass
        try:
            self._refresh_sessions_ui(force=True)
        except Exception:
            pass
        try:
            self._refresh_topbar()
        except Exception:
            pass

    def _autosave_session(self):
        """Persist current chat to sessions/ so it survives reboot."""
        try:
            from datetime import datetime, timezone
            from session_store import enforce_session_limit
            from config_loader import sessions_dir
            from pathlib import Path
            import json
            if not getattr(self, "session_id", None):
                self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
            msgs = list(getattr(self, "messages", []) or [])
            # derive title if still generic
            title = getattr(self, "session_title", None) or ""
            if not title or title.startswith("Chat ") or title.startswith("گفتگوی "):
                title = self._title_from_messages(msgs)
                self.session_title = title
            path = sessions_dir() / f"session_{self.session_id}.json"
            model_name = None
            try:
                mp = getattr(getattr(self, "engine", None), "model_path", None)
                if mp:
                    model_name = Path(str(mp)).name
            except Exception:
                pass
            data = {
                "id": self.session_id,
                "session_id": self.session_id,
                "title": title,
                "topic": getattr(self, "session_topic_name", None) or "عمومی",
                "model": model_name,
                "profile": getattr(self, "profile_name", "default"),
                "messages": msgs,
                "saved_at": datetime.now(timezone.utc).isoformat(),
                "message_count": len(msgs),
            }
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            try:
                enforce_session_limit()
            except Exception:
                pass
            # mark last session pointer for soft restore
            try:
                marker = sessions_dir() / "_last_session.txt"
                marker.write_text(path.name, encoding="utf-8")
            except Exception:
                pass
            return True
        except Exception:
            return False

    def _restore_last_session_soft(self):
        """On startup: restore last chat if the window is empty."""
        try:
            if getattr(self, "_restored_session", False):
                return
            self._restored_session = True
            if getattr(self, "messages", None):
                return
            from config_loader import sessions_dir
            from pathlib import Path
            import json
            # prefer explicit marker
            name = None
            try:
                marker = sessions_dir() / "_last_session.txt"
                if marker.is_file():
                    name = marker.read_text(encoding="utf-8").strip()
            except Exception:
                pass
            path = None
            if name:
                cand = sessions_dir() / name
                if cand.is_file():
                    path = cand
            if path is None:
                files = sorted(
                    sessions_dir().glob("session_*.json"),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                path = files[0] if files else None
            if not path:
                return
            data = json.loads(path.read_text(encoding="utf-8"))
            msgs = data.get("messages") or []
            if not msgs:
                return
            self.messages = list(msgs)
            self.session_id = str(data.get("id") or data.get("session_id") or path.stem.replace("session_", ""))
            self.session_title = data.get("title") or f"گفتگو {self.session_id}"
            self.session_topic_name = data.get("topic") or "عمومی"
            for m in self.messages[-40:]:
                role = m.get("role") or "user"
                content = str(m.get("content") or "")
                if content and not (role == "system" and content.startswith("[Context for this answer")):
                    try:
                        self._log_chat(role, content[:1500])
                    except Exception:
                        pass
            try:
                self.set_status(f"آخرین گفتگو بازیابی شد: {self.session_title}")
            except Exception:
                pass
        except Exception:
            pass

    def _backup_sessions(self):
        res = execute_tool("backup_sessions", {})
        (messagebox.showinfo if messagebox else lambda *a, **k: None)("پشتیبان", json.dumps(res, ensure_ascii=False, indent=2)[:1500])
