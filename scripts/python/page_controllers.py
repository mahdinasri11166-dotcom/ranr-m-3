# -*- coding: utf-8 -*-
"""
Thin page controllers — register pages into PageRegistry without owning widgets.

Heavy UI still lives in mixins; controllers only declare identity + builder name.
"""
from __future__ import annotations

from page_registry import register_page, get_page_registry, DEFAULT_PAGES


def register_core_pages() -> dict:
    reg = get_page_registry()
    reg.ensure_defaults()
    # richer titles
    titles = {
        "home": "خانه",
        "chat": "چت",
        "models": "مدل‌ها",
        "sessions": "سشن‌ها",
        "term": "ترمینال",
        "agent": "ایجنت",
        "artex": "ARTEX",
        "osint": "اوسینت",
        "git": "گیت",
        "rag": "دانش / RAG",
        "plugins": "افزونه‌ها",
        "settings": "تنظیمات",
        "doctor": "Doctor",
        "api": "API",
        "about": "درباره",
        "tools": "ابزارها",
        "toolbox": "جعبه ابزار",
    }
    groups = {
        "home": "nav",
        "chat": "core",
        "models": "core",
        "settings": "core",
        "osint": "intel",
        "artex": "agent",
        "agent": "agent",
        "tools": "tools",
        "toolbox": "tools",
        "doctor": "system",
        "term": "system",
    }
    for key, builder in DEFAULT_PAGES.items():
        register_page(
            key,
            builder,
            title_fa=titles.get(key, key),
            group=groups.get(key, "core"),
            replace=True,
        )
    return reg.catalog()


# auto on import
try:
    register_core_pages()
except Exception:
    pass
