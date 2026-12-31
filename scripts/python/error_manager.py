# -*- coding: utf-8 -*-
"""Centralized Python error handling for Elf Ranr."""
from __future__ import annotations

import logging
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from config_loader import ROOT

LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
ERROR_LOG = LOG_DIR / "errors.log"
APP_LOG = LOG_DIR / "app.log"

_logger: Optional[logging.Logger] = None
_ui_hook: Optional[Callable[[str], None]] = None


def get_logger() -> logging.Logger:
    global _logger
    if _logger is not None:
        return _logger
    log = logging.getLogger("elf_ranr")
    if not log.handlers:
        log.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
        try:
            fh = logging.FileHandler(APP_LOG, encoding="utf-8")
            fh.setFormatter(fmt)
            log.addHandler(fh)
        except Exception:
            pass
        sh = logging.StreamHandler(sys.stderr)
        sh.setFormatter(fmt)
        log.addHandler(sh)
    _logger = log
    return log


def set_ui_error_hook(fn: Optional[Callable[[str], None]]) -> None:
    """Optional callback to surface errors in GUI status/chat."""
    global _ui_hook
    _ui_hook = fn


def _append_error_file(text: str) -> None:
    try:
        with open(ERROR_LOG, "a", encoding="utf-8") as f:
            f.write(text)
            if not text.endswith("\n"):
                f.write("\n")
    except Exception:
        pass


def format_exc(exc: BaseException | None = None, limit: int = 12) -> str:
    if exc is not None:
        return "".join(traceback.format_exception(type(exc), exc, exc.__traceback__, limit=limit))
    return traceback.format_exc(limit=limit)


def report_error(
    where: str,
    exc: BaseException | None = None,
    *,
    level: str = "error",
    user_message: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Log + persist error; optionally notify UI hook.
    Returns a structured dict safe for agent/tools JSON.
    """
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    msg = user_message or (str(exc) if exc else "unknown error")
    tb = format_exc(exc) if exc else ""
    line = f"[{ts}] [{level.upper()}] {where}: {msg}\n"
    if tb:
        line += tb + "\n"
    if extra:
        try:
            line += f"extra={extra}\n"
        except Exception:
            pass
    _append_error_file(line)
    log = get_logger()
    try:
        if level == "warning":
            log.warning("%s: %s", where, msg)
        else:
            log.error("%s: %s", where, msg)
    except Exception:
        pass
    if _ui_hook:
        try:
            _ui_hook(f"{where}: {msg}"[:300])
        except Exception:
            pass
    return {
        "ok": False,
        "error": msg,
        "where": where,
        "type": type(exc).__name__ if exc else None,
        "logged": True,
    }


def safe_call(where: str, fn: Callable, *args, default: Any = None, **kwargs) -> Any:
    """Run callable; on failure report_error and return default."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        report_error(where, e)
        return default


def install_sys_hooks() -> None:
    """Capture uncaught exceptions (main thread)."""
    def _hook(exc_type, exc, tb):
        try:
            report_error("uncaught", exc if isinstance(exc, BaseException) else None)
        except Exception:
            pass
        try:
            sys.__excepthook__(exc_type, exc, tb)
        except Exception:
            pass
    sys.excepthook = _hook


def recent_errors(n: int = 20) -> dict[str, Any]:
    if not ERROR_LOG.is_file():
        return {"ok": True, "lines": [], "path": str(ERROR_LOG)}
    try:
        lines = ERROR_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        return {"ok": True, "lines": lines[-max(1, n):], "path": str(ERROR_LOG)}
    except Exception as e:
        return {"ok": False, "error": str(e)}
