# -*- coding: utf-8 -*-
"""Non-blocking toast-style notifications for CustomTkinter."""
from __future__ import annotations

from typing import Any, Optional


def toast(parent, message: str, *, ms: int = 3500, title: str = "اطلاع") -> dict[str, Any]:
    """Show a temporary top-level toast; does not block main loop."""
    try:
        import customtkinter as ctk
    except Exception as e:
        return {"ok": False, "error": str(e)}
    try:
        win = ctk.CTkToplevel(parent)
        win.title(title)
        win.geometry("360x80")
        win.attributes("-topmost", True)
        try:
            win.overrideredirect(True)
        except Exception:
            pass
        ctk.CTkLabel(win, text=message, wraplength=340).pack(expand=True, padx=12, pady=12)
        def _close():
            try:
                win.destroy()
            except Exception:
                pass
        win.after(max(800, int(ms)), _close)
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def notify_status(app, message: str) -> None:
    """Prefer status bar; fallback toast."""
    try:
        if hasattr(app, "set_status"):
            app.set_status(str(message)[:200])
            return
    except Exception:
        pass
    try:
        toast(app, message)
    except Exception:
        pass
