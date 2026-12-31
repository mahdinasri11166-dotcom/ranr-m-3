# -*- coding: utf-8 -*-
"""
PageRegistry — central map of page_key → builder method name / callable.

AppHub uses this instead of a hard-coded dict so pages can register themselves
and controllers stay thin.
"""
from __future__ import annotations

from typing import Any, Callable, Optional

# Default catalog: key → method name on the hub instance
DEFAULT_PAGES: dict[str, str] = {
    "home": "_build_home_page",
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
}

# Critical methods that must exist somewhere in AppHub MRO (for selftest)
CRITICAL_METHODS: tuple[str, ...] = (
    "_build_chat_page",
    "_build_settings_page",
    "_build_osint_page",
    "_build_artex_page",
    "_build_models_page",
    "_build_home_page",
    "show_page",
    "_ensure_page",
    "set_status",
)


class PageRegistry:
    """Singleton-ish registry of UI pages."""

    def __init__(self) -> None:
        self._builders: dict[str, str | Callable[..., Any]] = dict(DEFAULT_PAGES)
        self._meta: dict[str, dict[str, Any]] = {
            k: {"title_fa": k, "group": "core"} for k in DEFAULT_PAGES
        }

    def register(
        self,
        key: str,
        builder: str | Callable[..., Any],
        *,
        title_fa: str = "",
        group: str = "extra",
        replace: bool = True,
    ) -> None:
        key = (key or "").strip().lower()
        if not key:
            raise ValueError("page key empty")
        if key in self._builders and not replace:
            return
        self._builders[key] = builder
        self._meta[key] = {"title_fa": title_fa or key, "group": group}

    def unregister(self, key: str) -> bool:
        key = (key or "").strip().lower()
        if key in self._builders:
            del self._builders[key]
            self._meta.pop(key, None)
            return True
        return False

    def get_builder(self, key: str) -> Optional[str | Callable[..., Any]]:
        return self._builders.get((key or "").strip().lower())

    def resolve(self, hub: Any, key: str) -> Optional[Callable[..., Any]]:
        """Return a callable builder bound to hub, or None."""
        b = self.get_builder(key)
        if b is None:
            return None
        if callable(b) and not isinstance(b, str):
            return b
        meth = getattr(hub, str(b), None)
        return meth if callable(meth) else None

    def keys(self) -> list[str]:
        return sorted(self._builders.keys())

    def catalog(self) -> dict[str, Any]:
        return {
            "ok": True,
            "pages": [
                {"key": k, "builder": str(self._builders[k]), **self._meta.get(k, {})}
                for k in self.keys()
            ],
            "count": len(self._builders),
        }

    def ensure_on_hub(self, hub: Any) -> list[str]:
        """Return page keys whose builder is missing on hub (for diagnostics)."""
        missing = []
        for key, b in self._builders.items():
            if callable(b) and not isinstance(b, str):
                continue
            if not callable(getattr(hub, str(b), None)):
                missing.append(key)
        return missing

    def ensure_defaults(self) -> None:
        for k, v in DEFAULT_PAGES.items():
            self._builders.setdefault(k, v)
            self._meta.setdefault(k, {"title_fa": k, "group": "core"})


_REGISTRY: PageRegistry | None = None


def get_page_registry() -> PageRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = PageRegistry()
    return _REGISTRY


def register_page(key: str, builder: str | Callable[..., Any], **kw: Any) -> None:
    get_page_registry().register(key, builder, **kw)
