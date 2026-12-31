# -*- coding: utf-8 -*-
"""Agent tool execution flow — works with or without a loaded model."""
from __future__ import annotations

import json
import re
import threading
from typing import Any
from pathlib import Path


class AgentToolFlowMixin:
    def _run_tool_safe(self, name, args, approve=True):
        """Unified tool execution via ToolManager → tool_gate."""
        try:
            from tool_manager import get_tool_manager
            tm = get_tool_manager()
            fn = None
            if approve and hasattr(self, "_ask_tool_approval"):
                fn = lambda n, a: self._ask_tool_approval(n, a)
            return tm.run(name, args or {}, gated=True, approve_fn=fn)
        except Exception:
            try:
                from tool_gate import run_tool_gated
                if approve and hasattr(self, "_ask_tool_approval"):
                    return run_tool_gated(name, args or {}, approve_fn=lambda n, a: self._ask_tool_approval(n, a))
                return run_tool_gated(name, args or {}, approve_fn=(lambda n, a: self._ask_tool_approval(n, a)) if approve else None, skip_approval=False)
            except Exception as e:
                try:
                    from agent_tools import execute_tool
                    return execute_tool(name, args or {})
                except Exception as e2:
                    return {"ok": False, "error": str(e2) or str(e)}

    """Slash commands, intent→tool, gated execute, multi-step tool use."""

    def _handle_slash(self, text: str) -> bool:
        raw = (text or "").strip()
        if not raw.startswith("/"):
            return False
        parts = raw[1:].split(None, 1)
        cmd = (parts[0] or "").lower()
        arg = parts[1] if len(parts) > 1 else ""
        if cmd in ("new", "clear"):
            # Prefer SessionsFlowMixin._new_session (history + autosave)
            if cmd == "new" and hasattr(self, "_new_session"):
                try:
                    self._new_session()
                    return True
                except Exception:
                    pass
            try:
                if getattr(self, "messages", None) and hasattr(self, "_autosave_session"):
                    self._autosave_session()
            except Exception:
                pass
            self.messages = []
            try:
                self._clear_chat_view()
            except Exception:
                pass
            self.session_id = __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M%S")
            try:
                if hasattr(self, "_autosave_session"):
                    self._autosave_session()
            except Exception:
                pass
            self._log_chat("system", "گفتگوی جدید")
            return True
        if cmd in ("save",):
            try:
                self._autosave_session()
                self._log_chat("system", "ذخیره شد")
            except Exception as e:
                self._log_chat("system", f"ذخیره ناموفق: {e}")
            return True
        if cmd in ("tools", "ابزارها"):
            try:
                from agent_tools import TOOLS
                names = sorted(TOOLS.keys())
                self._log_chat("system", "ابزارها (" + str(len(names)) + "):\n" + ", ".join(names[:80]))
            except Exception as e:
                self._log_chat("system", str(e))
            return True
        if cmd in ("help", "?"):
            self._log_chat(
                "system",
                "دستورات: /new /save /tools /help\n"
                "بدون مدل: اسکن، OSINT، جستجو با زبان طبیعی کار می‌کند.\n"
                "با مدل: Agent روشن → مدل می‌تواند پشت‌سرهم ابزار صدا بزند.\nابزار پویا: install_tool_code / reload_user_tools / shell_run / http_get / write_project_file",
            )
            return True
        if cmd in ("scan", "nmap") and arg:
            return self._run_routed_tool({
                "tool": "run_nmap",
                "arguments": {"target": arg.strip(), "ports": "1-1000"},
                "reason": "slash scan",
            })
        self._log_chat("system", f"دستور ناشناخته: /{cmd}")
        return True

    def _ask_tool_approval(self, name: str, arguments: dict) -> bool:
        """Confirm tool with risk level; optional allow-for-session on low risk."""
        try:
            allow = getattr(self, "_session_tool_allow", None)
            if isinstance(allow, set) and name in allow:
                try:
                    from audit_log import audit_tool
                    from tool_risk import tool_risk
                    audit_tool(name, approved=True, risk=tool_risk(name), arguments=arguments)
                except Exception:
                    pass
                return True
        except Exception:
            pass
        try:
            from tkinter import messagebox
            from tool_risk import format_approval_body, RISK_READ
            title, body, level = format_approval_body(name, arguments)
            ok = bool(messagebox.askyesno(title, body))
            if ok and level == RISK_READ:
                try:
                    if messagebox.askyesno(
                        "مجوز جلسه",
                        "این ابزار کم‌خطر است.\nتا پایان این گفتگو دوباره نپرسم؟",
                    ):
                        s = getattr(self, "_session_tool_allow", None)
                        if not isinstance(s, set):
                            s = set()
                            self._session_tool_allow = s
                        s.add(name)
                except Exception:
                    pass
            try:
                from audit_log import audit_tool
                audit_tool(name, approved=ok, risk=level, arguments=arguments)
            except Exception:
                pass
            return ok
        except Exception:
            return False

    def _run_routed_tool(self, routed: dict[str, Any] | None) -> bool:
        """Execute one intent-routed tool via gate. Returns True if handled."""
        if not routed or not isinstance(routed, dict):
            return False
        name = routed.get("tool") or routed.get("name")
        if not name:
            return False
        args = routed.get("arguments") or routed.get("args") or {}
        if not isinstance(args, dict):
            args = {}
        reason = routed.get("reason") or ""
        try:
            self._log_chat("system", f"🔧 ابزار: {name}" + (f" — {reason}" if reason else ""))
        except Exception:
            pass
        try:
            from tool_gate import run_tool_gated
            res = run_tool_gated(
                name,
                args,
                approve_fn=lambda n, a: self._ask_tool_approval(n, a),
            )
        except Exception as e:
            try:
                from agent_tools import execute_tool
                res = execute_tool(name, args)
            except Exception as e2:
                res = {"ok": False, "error": str(e2) or str(e)}
        # Human-friendly summary + download cards for generated files
        try:
            self._present_tool_result(name, res)
        except Exception:
            text = json.dumps(res, ensure_ascii=False, indent=2, default=str)
            if len(text) > 6000:
                text = text[:6000] + "\n…"
            try:
                self._log_chat("assistant", text)
                self.messages.append({"role": "assistant", "content": text})
            except Exception:
                pass
        # chain alternatives if present and first failed soft
        alts = routed.get("alternatives") or []
        if isinstance(alts, list) and res and res.get("ok") is False:
            for alt in alts[:2]:
                tname = alt.get("tool") if isinstance(alt, dict) else None
                if not tname:
                    continue
                try:
                    from tool_gate import run_tool_gated
                    r2 = run_tool_gated(tname, args, approve_fn=lambda n, a: self._ask_tool_approval(n, a))
                    self._log_chat("assistant", json.dumps(r2, ensure_ascii=False, indent=2, default=str)[:4000])
                except Exception:
                    pass
        return True

    def _maybe_tool(self, reply: str) -> None:
        """Parse model output for tool JSON and run tools in sequence (agent mode)."""
        if not getattr(self, "agent_mode", True):
            return
        text = reply or ""
        # find JSON objects with "tool"
        chunks = []
        try:
            from model_router import extract_tool_json
            one = extract_tool_json(text)
            if one:
                chunks.append(one)
        except Exception:
            pass
        if not chunks:
            # naive scan for {"tool":
            import re
            for m in re.finditer(r"\{[^{}]*\"tool\"\s*:\s*\"[^\"]+\"[^{}]*\}", text):
                try:
                    chunks.append(json.loads(m.group(0)))
                except Exception:
                    continue
        if not chunks:
            return

        def work(items):
            for item in items[:5]:
                if not isinstance(item, dict):
                    continue
                name = item.get("tool") or item.get("name")
                args = item.get("arguments") or item.get("args") or {}
                if not name:
                    continue
                try:
                    self.after(0, lambda n=name: self._log_chat("system", f"🤖 مدل درخواست ابزار: {n}"))
                except Exception:
                    pass
                routed = {"tool": name, "arguments": args if isinstance(args, dict) else {}, "reason": "model"}
                try:
                    self.after(0, lambda r=routed: self._run_routed_tool(r))
                except Exception:
                    self._run_routed_tool(routed)

        threading.Thread(target=work, args=(chunks,), daemon=True).start()

    def _run_multi_intent(self, text: str) -> bool:
        """If message asks for several actions, run up to 3 routed tools in order."""
        try:
            from intent_router import route_intent
        except Exception:
            return False
        # split on و / then / بعد
        parts = re.split(r"\s*(?:و بعد|سپس|بعدش|؛|;|\n)\s*", text or "")
        if len(parts) < 2:
            return False
        ran = 0
        for part in parts[:3]:
            part = part.strip()
            if len(part) < 3:
                continue
            try:
                routed = route_intent(part)
            except Exception:
                routed = None
            if routed:
                self._run_routed_tool(routed)
                ran += 1
        return ran > 0

    def _run_tool_chain(self, chain_id: str, target: str) -> dict[str, Any]:
        try:
            from tool_chain import run_chain
            from tool_gate import run_tool_gated
            return run_chain(
                chain_id,
                target,
                execute_fn=lambda n, a: run_tool_gated(
                    n, a, approve_fn=lambda x, y: self._ask_tool_approval(x, y)
                ),
            )
        except Exception as e:
            return {"ok": False, "error": str(e)}


    # ----- Professional file delivery (download cards) -----

    def _collect_result_paths(self, res: Any) -> list[Path]:
        """Extract existing file paths from a tool result dict."""
        found: list[Path] = []
        seen: set[str] = set()

        def add(p: Any) -> None:
            try:
                path = Path(str(p))
                if not path.is_file():
                    return
                key = str(path.resolve())
                if key in seen:
                    return
                seen.add(key)
                found.append(path)
            except Exception:
                pass

        if not isinstance(res, dict):
            return found
        for key in (
            "path", "file", "filepath", "out", "output", "zip_path", "zip",
            "docx_path", "pdf_path", "save_path", "dest", "filename",
            "artifact", "export_path", "saved_as",
        ):
            if key in res and res.get(key):
                v = res.get(key)
                # filename alone may be relative to exports
                if key == "filename" and not Path(str(v)).is_file():
                    try:
                        from config_loader import workspace_dir
                        add(workspace_dir() / "exports" / str(v))
                    except Exception:
                        pass
                else:
                    add(v)
        for key in ("paths", "files", "outputs", "artifacts"):
            val = res.get(key)
            if isinstance(val, (list, tuple)):
                for item in val:
                    if isinstance(item, dict):
                        add(item.get("path") or item.get("file"))
                    else:
                        add(item)
        # nested data
        data = res.get("data")
        if isinstance(data, dict):
            found.extend(self._collect_result_paths(data))
        return found

    def _present_tool_result(self, tool_name: str, res: dict | None) -> None:
        res = res if isinstance(res, dict) else {"ok": False, "error": str(res)}
        paths = self._collect_result_paths(res)
        lines = []
        if res.get("ok") is False:
            lines.append(f"❌ ابزار «{tool_name}» ناموفق: {res.get('error') or res}")
        else:
            lines.append(f"✅ ابزار «{tool_name}» انجام شد.")
            if res.get("filename"):
                lines.append(f"فایل: {res.get('filename')}")
            if res.get("bytes"):
                try:
                    b = int(res.get("bytes") or 0)
                    if b >= 1024 * 1024:
                        lines.append(f"حجم: {b / (1024*1024):.1f} MB")
                    elif b >= 1024:
                        lines.append(f"حجم: {b / 1024:.1f} KB")
                    else:
                        lines.append(f"حجم: {b} بایت")
                except Exception:
                    pass
            if paths:
                lines.append("از کارت‌های دانلود زیر پیام استفاده کنید.")
            else:
                # short json preview when no files
                preview = {k: res.get(k) for k in list(res)[:12]}
                lines.append(json.dumps(preview, ensure_ascii=False, indent=2, default=str)[:2500])
        msg = "\n".join(lines)
        try:
            self._log_chat("assistant", msg)
            self.messages.append({"role": "assistant", "content": msg})
        except Exception:
            pass
        for path in paths[:8]:
            try:
                self.after(0, lambda p=path: self._offer_file_download(p))
            except Exception:
                try:
                    self._offer_file_download(path)
                except Exception:
                    pass

    def _offer_file_download(self, path: Path | str, title: str | None = None) -> None:
        """Show a professional download card for a generated file (zip/docx/pdf/...)."""
        path = Path(path)
        if not path.is_file():
            return
        # ensure tray exists
        try:
            self._ensure_download_tray()
        except Exception:
            pass
        tray = getattr(self, "_download_tray", None)
        try:
            empty = getattr(self, "_download_empty", None)
            if empty is not None:
                empty.destroy()
                self._download_empty = None
        except Exception:
            pass
        if tray is None:
            # fallback: message + status with path
            try:
                self._log_chat("system", f"📁 فایل آماده: {path}\nاز دکمه «دانلود» در نوار فایل‌ها ذخیره کنید.")
            except Exception:
                pass
            return
        try:
            import customtkinter as ctk
        except Exception:
            return
        try:
            from ui_theme import ui as theme_ui
        except Exception:
            theme_ui = lambda k, d=None: d or "#151c2c"

        size = path.stat().st_size
        if size >= 1024 * 1024:
            size_s = f"{size / (1024*1024):.1f} MB"
        elif size >= 1024:
            size_s = f"{size / 1024:.1f} KB"
        else:
            size_s = f"{size} B"
        ext = path.suffix.lower()
        icon = {
            ".zip": "📦", ".docx": "📄", ".doc": "📄", ".pdf": "📕",
            ".xlsx": "📊", ".csv": "📊", ".json": "🧾", ".md": "📝",
            ".py": "🐍", ".txt": "📝", ".png": "🖼", ".jpg": "🖼",
        }.get(ext, "📁")
        label = title or path.name

        card = ctk.CTkFrame(
            tray,
            fg_color=theme_ui("card", "#151c2c"),
            corner_radius=12,
            border_width=1,
            border_color=theme_ui("border_soft", "#1e293b"),
        )
        card.pack(fill="x", pady=4, padx=4)
        left = ctk.CTkFrame(card, fg_color="transparent")
        left.pack(side="right", fill="x", expand=True, padx=10, pady=8)
        ctk.CTkLabel(
            left, text=f"{icon}  {label}",
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="e",
        ).pack(anchor="e")
        ctk.CTkLabel(
            left, text=f"{ext or 'file'} · {size_s} · {path.parent.name}/",
            text_color=theme_ui("muted", "#94a3b8"),
            font=ctk.CTkFont(size=11),
            anchor="e",
        ).pack(anchor="e")

        def do_download(p=path):
            try:
                from tkinter import filedialog
                import shutil
                dest = filedialog.asksaveasfilename(
                    title="ذخیره فایل",
                    initialfile=p.name,
                    defaultextension=p.suffix,
                    filetypes=[
                        ("همین نوع", f"*{p.suffix}")] + ([("ZIP", "*.zip")] if p.suffix.lower() != ".zip" else []) + [
                        ("همه فایل‌ها", "*.*"),
                    ],
                )
                if not dest:
                    return
                shutil.copy2(str(p), dest)
                try:
                    self.set_status(f"دانلود شد: {dest}")
                except Exception:
                    pass
                try:
                    self._log_chat("system", f"✅ ذخیره شد:\n{dest}")
                except Exception:
                    pass
            except Exception as e:
                try:
                    from tkinter import messagebox
                    messagebox.showerror("دانلود", str(e))
                except Exception:
                    pass

        def do_open(p=path):
            import os, sys, subprocess
            try:
                if hasattr(os, "startfile"):
                    os.startfile(str(p))
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", str(p)])
                else:
                    subprocess.Popen(["xdg-open", str(p)])
            except Exception as e:
                try:
                    self.set_status(f"باز کردن ناموفق: {e}")
                except Exception:
                    pass

        def do_folder(p=path):
            import os, sys, subprocess
            folder = str(p.parent)
            try:
                if hasattr(os, "startfile"):
                    os.startfile(folder)
                elif sys.platform == "darwin":
                    subprocess.Popen(["open", folder])
                else:
                    subprocess.Popen(["xdg-open", folder])
            except Exception as e:
                try:
                    self.set_status(str(e))
                except Exception:
                    pass

        btns = ctk.CTkFrame(card, fg_color="transparent")
        btns.pack(side="left", padx=8, pady=8)
        ctk.CTkButton(
            btns, text="⬇ دانلود", width=90, height=30,
            fg_color=theme_ui("accent", "#a3e635"), text_color="#052e16",
            command=do_download,
        ).pack(side="left", padx=2)
        ctk.CTkButton(
            btns, text="باز کردن", width=80, height=30,
            fg_color=theme_ui("panel2", "#1e293b"),
            command=do_open,
        ).pack(side="left", padx=2)
        ctk.CTkButton(
            btns, text="پوشه", width=60, height=30,
            fg_color=theme_ui("panel2", "#1e293b"),
            command=do_folder,
        ).pack(side="left", padx=2)
        try:
            self.set_status(f"فایل آماده دانلود: {path.name}")
        except Exception:
            pass

    def _ensure_download_tray(self) -> None:
        """Create download tray under chat if missing."""
        if getattr(self, "_download_tray", None) is not None:
            return
        try:
            import customtkinter as ctk
        except Exception:
            return
        parent = getattr(self, "pages", {}).get("chat") or getattr(self, "main", None)
        if parent is None:
            return
        try:
            from ui_theme import ui as theme_ui
        except Exception:
            theme_ui = lambda k, d=None: d or "#0b1220"
        wrap = ctk.CTkFrame(parent, fg_color="transparent")
        # place above bottom if grid used — pack at bottom of page
        try:
            wrap.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        except Exception:
            try:
                wrap.pack(fill="x", pady=4)
            except Exception:
                return
        head = ctk.CTkFrame(wrap, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(
            head, text="فایل‌های آماده‌ی دانلود",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=theme_ui("accent2", "#38bdf8"),
        ).pack(side="right", padx=4)
        ctk.CTkButton(
            head, text="پاک کردن کارت‌ها", width=110, height=26,
            fg_color=theme_ui("panel2", "#1e293b"),
            command=self._clear_download_tray,
        ).pack(side="left", padx=4)
        self._download_tray = ctk.CTkScrollableFrame(wrap, height=110, fg_color=theme_ui("panel", "#0b1220"))
        self._download_tray.pack(fill="x", padx=2, pady=4)

    def _clear_download_tray(self) -> None:
        tray = getattr(self, "_download_tray", None)
        if not tray:
            return
        try:
            for w in tray.winfo_children():
                w.destroy()
        except Exception:
            pass

    def _offer_text_as_download(self, content: str, filename: str = "artifact.txt", title: str | None = None) -> None:
        """Write arbitrary chat content into exports and show download card."""
        try:
            from export_tools import make_file
            res = make_file(content=content or "", filename=filename, fmt=Path(filename).suffix.lstrip("."))
            paths = self._collect_result_paths(res)
            for path in paths[:1]:
                try:
                    self.after(0, lambda p=path, ti=title or filename: self._offer_file_download(p, title=ti))
                except Exception:
                    self._offer_file_download(path, title=title or filename)
            if not paths and res.get("path"):
                self._offer_file_download(res["path"], title=title or filename)
        except Exception as e:
            try:
                self._log_chat("system", f"ذخیره فایل ناموفق: {e}")
            except Exception:
                pass

    def _scan_reply_for_artifacts(self, reply: str) -> None:
        """If model pasted a big code block or a path, surface download cards."""
        import re
        text = reply or ""
        pat = r"(?:[A-Za-z]:)?(?:[/\\][\w.\-]+)+\.(?:zip|docx|pdf|json|csv|py|js|ts|html|md|txt|xlsx|png|jpg)"
        for m in re.finditer(pat, text, flags=re.IGNORECASE):
            try:
                path = Path(m.group(0))
                if path.is_file():
                    self._offer_file_download(path)
            except Exception:
                pass
        fences = list(re.finditer(r"```(\w+)?\n([\s\S]*?)```", text))
        if not fences:
            return
        lang_ext = {
            "python": ".py", "py": ".py", "javascript": ".js", "js": ".js",
            "typescript": ".ts", "html": ".html", "css": ".css", "json": ".json",
            "bash": ".sh", "shell": ".sh", "sql": ".sql", "csv": ".csv",
            "xml": ".xml", "yaml": ".yml", "markdown": ".md", "md": ".md",
        }
        for i, m in enumerate(fences[:3]):
            lang = (m.group(1) or "txt").lower()
            body = m.group(2) or ""
            if len(body.strip()) < 40:
                continue
            ext = lang_ext.get(lang, ".txt")
            fname = "chat_snippet_%d%s" % (i + 1, ext)
            try:
                self._offer_text_as_download(body, filename=fname, title="قطعه کد (%s)" % lang)
            except Exception:
                pass
