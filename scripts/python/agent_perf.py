# -*- coding: utf-8 -*-
"""Agent performance helpers: lazy tool packs, schema cache, execute timing."""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Iterable, Iterator

# (module_name, attribute_name) — loaded on first miss
TOOL_PACKS: tuple[tuple[str, str], ...] = (
    ("osint_tools", "OSINT_TOOLS"),
    ("osint_advanced", "ADVANCED_OSINT"),
    ("osint_plus", "OSINT_PLUS_TOOLS"),
    ("case_manager", "CASE_TOOLS"),
    ("elevated_tools", "ELEVATED_TOOLS"),
    ("builder_tools", "BUILDER_TOOLS"),
    ("coding_tools", "CODING_TOOLS"),
    ("browser_tools", "BROWSER_LAYER_TOOLS"),
    ("agent_memory", "MEMORY_LAYER_TOOLS"),
    ("system_named_tools", "SYSTEM_NAMED_TOOLS"),
    ("downloader", "DOWNLOAD_TOOLS"),
    ("proxy_pool", "PROXY_TOOLS"),
    ("advanced_tools", "ADVANCED_TOOLS"),
    ("monitor_tools", "MONITOR_TOOLS"),
    ("model_editor", "MODEL_EDITOR_TOOLS"),
    ("learn_tools", "LEARN_TOOLS"),
    ("cyber_tools", "CYBER_TOOLS"),
    ("offline_translate", "OFFLINE_TRANSLATE_TOOLS"),
    ("export_tools", "EXPORT_TOOLS"),
    ("pentest_tools", "PENTEST_TOOLS"),
    ("zero_day_tools", "ZERO_DAY_TOOLS"),
    ("security_suite_tools", "SUITE_TOOLS"),
    ("tools_bootstrap", "BOOTSTRAP_TOOLS"),
    ("load_advisor", "ADVISOR_TOOLS"),
    ("redteam_lab_tools", "REDTEAM_TOOLS"),
    ("search_cache", "CACHE_TOOLS"),
    ("browser_cache_mgr", "BROWSER_CACHE_TOOLS"),
    ("osint_boost", "OSINT_BOOST_TOOLS"),
    ("osint_social", "SOCIAL_OSINT_TOOLS"),
    ("osint_email_tools", "EMAIL_OSINT_TOOLS"),
    ("auto_learn", "AUTO_LEARN_TOOLS"),
    ("finetune_pipeline", "FINETUNE_TOOLS"),
    ("dynamic_tools", "DYNAMIC_TOOLS"),
    ("extended_security_tools", "EXTENDED_SECURITY_TOOLS"),
)


class LazyToolsMap:
    """Dict-like registry: core tools eager, packs loaded on demand."""

    __slots__ = ("_data", "_loaded_packs", "_all_loaded", "_lock", "_pack_errors")

    def __init__(self, core: dict[str, Callable[..., Any]] | None = None) -> None:
        self._data: dict[str, Callable[..., Any]] = dict(core or {})
        self._loaded_packs: set[str] = set()
        self._all_loaded = False
        self._lock = threading.RLock()
        self._pack_errors: dict[str, str] = {}

    def _load_pack(self, mod_name: str, attr: str) -> None:
        key = mod_name + ":" + attr
        if key in self._loaded_packs:
            return
        self._loaded_packs.add(key)
        try:
            m = __import__(mod_name, fromlist=[attr])
            d = getattr(m, attr, None)
            if isinstance(d, dict):
                self._data.update(d)
        except Exception as e:
            self._pack_errors[key] = str(e)[:120]

    def _load_web_search(self) -> None:
        key = "web_search_opt"
        if key in self._loaded_packs:
            return
        self._loaded_packs.add(key)
        try:
            from web_search_opt import web_search as _ws
            self._data["web_search"] = _ws
            self._data["osint_search"] = _ws
        except Exception as e:
            self._pack_errors[key] = str(e)[:120]

    def ensure_all(self) -> None:
        with self._lock:
            if self._all_loaded:
                return
            for mod, attr in TOOL_PACKS:
                self._load_pack(mod, attr)
            self._load_web_search()
            # soft extras
            try:
                from tools_bootstrap import BOOTSTRAP_TOOLS as _b
                if isinstance(_b, dict):
                    self._data.update(_b)
            except Exception:
                pass
            self._all_loaded = True

    def _ensure_name(self, name: str) -> None:
        if name in self._data:
            return
        with self._lock:
            if name in self._data:
                return
            # load packs until found or exhausted
            for mod, attr in TOOL_PACKS:
                key = mod + ":" + attr
                if key not in self._loaded_packs:
                    self._load_pack(mod, attr)
                    if name in self._data:
                        return
            self._load_web_search()

    def __contains__(self, name: object) -> bool:
        if not isinstance(name, str):
            return False
        if name in self._data:
            return True
        self._ensure_name(name)
        return name in self._data

    def __getitem__(self, name: str) -> Callable[..., Any]:
        if name in self._data:
            return self._data[name]
        self._ensure_name(name)
        return self._data[name]

    def get(self, name: str, default: Any = None) -> Any:
        try:
            return self[name]
        except KeyError:
            return default

    def keys(self) -> Iterable[str]:
        self.ensure_all()
        return self._data.keys()

    def values(self) -> Iterable[Any]:
        self.ensure_all()
        return self._data.values()

    def items(self) -> Iterable[tuple[str, Any]]:
        self.ensure_all()
        return self._data.items()

    def __iter__(self) -> Iterator[str]:
        self.ensure_all()
        return iter(self._data)

    def __len__(self) -> int:
        self.ensure_all()
        return len(self._data)

    def update(self, other: dict | None = None, **kwargs: Any) -> None:
        with self._lock:
            if other:
                self._data.update(other)
            if kwargs:
                self._data.update(kwargs)

    def setdefault(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.setdefault(key, default)

    def __setitem__(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value

    def stats(self) -> dict[str, Any]:
        return {
            "loaded_tools": len(self._data),
            "loaded_packs": len(self._loaded_packs),
            "all_loaded": self._all_loaded,
            "pack_errors": dict(self._pack_errors),
        }


# Schema cache
_schema_cache: str | None = None
_schema_lock = threading.Lock()


def get_cached_schema(builder: Callable[[], str], force: bool = False) -> str:
    global _schema_cache
    with _schema_lock:
        if _schema_cache is not None and not force:
            return _schema_cache
        _schema_cache = builder() or ""
        return _schema_cache


def invalidate_schema_cache() -> None:
    global _schema_cache
    with _schema_lock:
        _schema_cache = None


# Execute metrics
_metrics: dict[str, Any] = {
    "calls": 0,
    "errors": 0,
    "total_ms": 0.0,
    "last_tool": "",
    "last_ms": 0.0,
}
_metrics_lock = threading.Lock()


def record_execute(name: str, ms: float, ok: bool) -> None:
    with _metrics_lock:
        _metrics["calls"] += 1
        if not ok:
            _metrics["errors"] += 1
        _metrics["total_ms"] += ms
        _metrics["last_tool"] = name
        _metrics["last_ms"] = ms


def metrics_snapshot() -> dict[str, Any]:
    with _metrics_lock:
        d = dict(_metrics)
    calls = d["calls"] or 1
    d["avg_ms"] = round(d["total_ms"] / calls, 2)
    return d


def timed_call(name: str, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    t0 = time.perf_counter()
    ok = True
    try:
        return fn(*args, **kwargs)
    except Exception:
        ok = False
        raise
    finally:
        ms = (time.perf_counter() - t0) * 1000.0
        record_execute(name, ms, ok)
