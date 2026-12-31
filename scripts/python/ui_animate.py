# -*- coding: utf-8 -*-
"""Soft UI animations — performance-oriented (few after() jobs, cancel-by-key)."""
from __future__ import annotations

import time
from typing import Any, Callable


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = (h or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except Exception:
        return 0, 0, 0


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, int(r))):02x}{max(0, min(255, int(g))):02x}{max(0, min(255, int(b))):02x}"


def lerp_color(a: str, b: str, t: float) -> str:
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    ar, ag, ab = _hex_to_rgb(a)
    br, bg, bb = _hex_to_rgb(b)
    return _rgb_to_hex(ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t)


def ease_out_cubic(t: float) -> float:
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    u = 1 - t
    return 1 - u * u * u


class Animator:
    """
    Lightweight animator:
      - at most one job per key (cancels previous)
      - short step counts
      - skip no-ops / rapid repeats
    """

    # global soft limits
    MAX_FADE_STEPS = 5
    MAX_COUNT_STEPS = 6
    MIN_COUNT_INTERVAL_MS = 16

    def __init__(self, root: Any, *, enabled: bool = True):
        self.root = root
        self.enabled = enabled
        self._jobs: dict[str, Any] = {}  # key -> after id
        self._last_show = 0.0
        self._last_values: dict[int, str] = {}  # id(label) -> last text

    def cancel(self, key: str) -> None:
        jid = self._jobs.pop(key, None)
        if jid is not None:
            try:
                self.root.after_cancel(jid)
            except Exception:
                pass

    def cancel_all(self) -> None:
        for key in list(self._jobs.keys()):
            self.cancel(key)

    def _after(self, key: str, ms: int, fn: Callable) -> None:
        self.cancel(key)

        def runner():
            self._jobs.pop(key, None)
            try:
                fn()
            except Exception:
                pass

        try:
            self._jobs[key] = self.root.after(max(1, int(ms)), runner)
        except Exception:
            try:
                fn()
            except Exception:
                pass

    def fade_fg(
        self,
        widget: Any,
        start: str,
        end: str,
        *,
        steps: int = 4,
        interval: int = 20,
        attr: str = "fg_color",
        key: str | None = None,
    ) -> None:
        if widget is None:
            return
        if not self.enabled:
            try:
                widget.configure(**{attr: end})
            except Exception:
                pass
            return
        steps = max(2, min(int(steps), self.MAX_FADE_STEPS))
        interval = max(12, int(interval))
        tok = key or f"fade:{id(widget)}:{attr}"
        self.cancel(tok)

        def step(i: int = 0) -> None:
            t = ease_out_cubic(i / steps)
            try:
                widget.configure(**{attr: lerp_color(start, end, t)})
            except Exception:
                return
            if i < steps:
                self._after(tok, interval, lambda: step(i + 1))

        step(0)

    def pulse_once(self, widget: Any, base: str, flash: str, *, ms: int = 80, key: str | None = None) -> None:
        if not self.enabled or widget is None:
            return
        tok = key or f"pulse:{id(widget)}"
        self.cancel(tok)
        try:
            widget.configure(fg_color=flash)
        except Exception:
            return

        def restore() -> None:
            try:
                widget.configure(fg_color=base)
            except Exception:
                pass

        self._after(tok, max(40, int(ms)), restore)

    def count_up(self, label: Any, target: int | str, *, prefix: str = "", steps: int = 5) -> None:
        if label is None:
            return
        text_final = f"{prefix}{target}"
        lid = id(label)
        # skip if unchanged
        if self._last_values.get(lid) == text_final:
            return
        if not self.enabled:
            try:
                label.configure(text=text_final)
                self._last_values[lid] = text_final
            except Exception:
                pass
            return
        try:
            end = int(target)
        except Exception:
            try:
                label.configure(text=text_final)
                self._last_values[lid] = text_final
            except Exception:
                pass
            return

        # small numbers: set immediately
        if abs(end) <= 1:
            try:
                label.configure(text=text_final)
                self._last_values[lid] = text_final
            except Exception:
                pass
            return

        steps = max(2, min(int(steps), self.MAX_COUNT_STEPS))
        tok = f"count:{lid}"
        self.cancel(tok)

        def step(i: int = 0) -> None:
            t = ease_out_cubic(i / steps)
            val = int(end * t)
            try:
                label.configure(text=f"{prefix}{val}")
            except Exception:
                return
            if i < steps:
                self._after(tok, self.MIN_COUNT_INTERVAL_MS, lambda: step(i + 1))
            else:
                try:
                    label.configure(text=text_final)
                    self._last_values[lid] = text_final
                except Exception:
                    pass

        step(0)

    def soft_show_frame(self, frame: Any, **_kwargs) -> None:
        """Single border flash; debounced so rapid nav is cheap."""
        if not self.enabled or frame is None:
            return
        now = time.monotonic()
        if now - self._last_show < 0.18:
            return
        self._last_show = now
        tok = "page_flash"
        self.cancel(tok)
        prev = None
        try:
            prev = frame.cget("border_color")
        except Exception:
            prev = "#1e293b"
        try:
            frame.configure(border_color="#a3e635")
        except Exception:
            return

        def restore() -> None:
            try:
                frame.configure(border_color=prev or "#1e293b")
            except Exception:
                pass

        self._after(tok, 120, restore)


_global_anim: Animator | None = None


def get_animator(root: Any | None = None) -> Animator:
    global _global_anim
    if _global_anim is None and root is not None:
        _global_anim = Animator(root, enabled=True)
    if _global_anim is None:
        class _Dummy:
            enabled = False
            def cancel(self, *a, **k): pass
            def cancel_all(self): pass
            def fade_fg(self, *a, **k): pass
            def pulse_once(self, *a, **k): pass
            def count_up(self, *a, **k): pass
            def soft_show_frame(self, *a, **k): pass
        return _Dummy()  # type: ignore
    # re-bind root if provided and different
    if root is not None and getattr(_global_anim, "root", None) is not root:
        try:
            _global_anim.root = root
        except Exception:
            pass
    return _global_anim


def set_animations_enabled(on: bool) -> None:
    a = get_animator()
    if hasattr(a, "enabled"):
        a.enabled = bool(on)
    if not on and hasattr(a, "cancel_all"):
        try:
            a.cancel_all()
        except Exception:
            pass
