# -*- coding: utf-8 -*-
"""Application + installer shared credential gate (client-side)."""
from __future__ import annotations

import base64
import hashlib
import time
from pathlib import Path
from typing import Any

try:
    from config_loader import ROOT
except Exception:
    ROOT = Path(__file__).resolve().parents[2]

# Obfuscated credential blob (still recoverable — intentional local gate)
_BLOB = "Ym96MzM6a2hhcjY2"
SESSION_FLAG = Path(ROOT) / "profiles" / "auth_ok.session"
_FAIL_FILE = Path(ROOT) / "profiles" / "auth_fail.json"
_MAX_TRIES = 5
_LOCK_SECONDS = 60


def _expected() -> tuple[str, str]:
    try:
        s = base64.b64decode(_BLOB.encode("ascii")).decode("utf-8")
        u, p = s.split(":", 1)
        return u, p
    except Exception:
        return "boz33", "khar66"


def _fail_state() -> dict:
    try:
        import json
        if _FAIL_FILE.is_file():
            return json.loads(_FAIL_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"n": 0, "until": 0.0}


def _save_fail(state: dict) -> None:
    try:
        import json
        _FAIL_FILE.parent.mkdir(parents=True, exist_ok=True)
        _FAIL_FILE.write_text(json.dumps(state), encoding="utf-8")
    except Exception:
        pass


def is_locked() -> tuple[bool, float]:
    st = _fail_state()
    until = float(st.get("until") or 0)
    now = time.time()
    if until > now:
        return True, until - now
    return False, 0.0


def verify(username: str, password: str) -> bool:
    locked, _ = is_locked()
    if locked:
        return False
    eu, ep = _expected()
    u = (username or "").strip()
    p = password or ""
    ok = (u == eu and p == ep)
    if ok:
        _save_fail({"n": 0, "until": 0.0})
        return True
    st = _fail_state()
    st["n"] = int(st.get("n") or 0) + 1
    if st["n"] >= _MAX_TRIES:
        st["until"] = time.time() + _LOCK_SECONDS
        st["n"] = 0
    _save_fail(st)
    return False


def mark_session() -> None:
    SESSION_FLAG.parent.mkdir(parents=True, exist_ok=True)
    SESSION_FLAG.write_text(str(int(time.time())), encoding="utf-8")


def clear_session() -> None:
    try:
        if SESSION_FLAG.is_file():
            SESSION_FLAG.unlink()
    except Exception:
        pass


def login_dialog(parent=None) -> dict[str, Any]:
    try:
        import customtkinter as ctk
    except Exception as e:
        return {"ok": False, "error": str(e)}

    locked, rem = is_locked()
    result = {"ok": False}
    win = ctk.CTkToplevel(parent) if parent is not None else ctk.CTk()
    win.title("ورود — Elf Ranr")
    win.geometry("400x300")
    win.resizable(False, False)
    try:
        win.grab_set()
        win.attributes("-topmost", True)
        win.lift()
    except Exception:
        pass

    ctk.CTkLabel(win, text="ورود به Elf Ranr", font=ctk.CTkFont(size=18, weight="bold")).pack(pady=(18, 6))
    ctk.CTkLabel(win, text="برای اجرای برنامه یوزر و پسورد لازم است", text_color="#94a3b8").pack(pady=(0, 8))

    user = ctk.CTkEntry(win, width=280, placeholder_text="Username")
    user.pack(pady=6)
    pw = ctk.CTkEntry(win, width=280, placeholder_text="Password", show="*")
    pw.pack(pady=6)
    msg = ctk.CTkLabel(win, text="", text_color="#fb7185")
    msg.pack(pady=4)

    if locked:
        msg.configure(text=f"قفل موقت — {int(rem)} ثانیه صبر کنید")
        user.configure(state="disabled")
        pw.configure(state="disabled")

    def do_login():
        locked2, rem2 = is_locked()
        if locked2:
            msg.configure(text=f"قفل موقت — {int(rem2)} ثانیه")
            return
        if verify(user.get(), pw.get()):
            result["ok"] = True
            mark_session()
            try:
                win.destroy()
            except Exception:
                pass
            return
        st = _fail_state()
        msg.configure(text="نام کاربری یا رمز اشتباه است")
        locked3, rem3 = is_locked()
        if locked3:
            msg.configure(text=f"۵ تلاش ناموفق — قفل {int(rem3)} ثانیه")
            user.configure(state="disabled")
            pw.configure(state="disabled")

    def on_close():
        result["ok"] = False
        try:
            win.destroy()
        except Exception:
            pass

    btn = ctk.CTkButton(win, text="ورود", width=220, height=36, command=do_login)
    btn.pack(pady=14)
    if locked:
        btn.configure(state="disabled")
    try:
        win.protocol("WM_DELETE_WINDOW", on_close)
        pw.bind("<Return>", lambda e: do_login())
        user.bind("<Return>", lambda e: pw.focus_set())
    except Exception:
        pass
    try:
        user.focus_set()
    except Exception:
        pass
    if parent is None:
        win.mainloop()
    else:
        win.wait_window()
    return result


def require_login(parent=None) -> bool:
    import os
    if os.environ.get("ELF_SKIP_AUTH", "").strip() in ("1", "true", "yes"):
        # CI / automated tests only
        return True
    return bool(login_dialog(parent).get("ok"))
