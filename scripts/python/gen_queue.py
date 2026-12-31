# -*- coding: utf-8 -*-
"""Simple generation queue with cancel flag."""
from __future__ import annotations

import threading
from collections import deque
from typing import Any, Callable


class GenQueue:
    def __init__(self):
        self._q: deque = deque()
        self._lock = threading.Lock()
        self._busy = False
        self._cancel = threading.Event()

    def enqueue(self, item: dict[str, Any]) -> int:
        with self._lock:
            self._q.append(item)
            return len(self._q)

    def cancel(self) -> None:
        self._cancel.set()

    def clear_cancel(self) -> None:
        self._cancel.clear()

    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def pop(self) -> dict[str, Any] | None:
        with self._lock:
            if not self._q:
                return None
            return self._q.popleft()

    def size(self) -> int:
        with self._lock:
            return len(self._q)

    def status(self) -> dict[str, Any]:
        return {"busy": self._busy, "queued": self.size(), "cancelled": self.cancelled()}


GLOBAL_GEN_QUEUE = GenQueue()


def queue_status() -> dict[str, Any]:
    return {"ok": True, **GLOBAL_GEN_QUEUE.status()}


def queue_cancel() -> dict[str, Any]:
    GLOBAL_GEN_QUEUE.cancel()
    return {"ok": True, "cancelled": True}
