# -*- coding: utf-8 -*-
"""RAG over books/ with simple progress and on-disk index."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable

from config_loader import ROOT

BOOKS = ROOT / "books"
INDEX = ROOT / "workspace" / "rag_index.json"


def _chunks(text: str, size: int = 800) -> list[str]:
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return []
    return [text[i : i + size] for i in range(0, len(text), size)]


def build_index(progress: Callable[[str, float], None] | None = None) -> dict[str, Any]:
    BOOKS.mkdir(parents=True, exist_ok=True)
    files = [p for p in BOOKS.rglob("*") if p.is_file() and p.suffix.lower() in {".txt", ".md", ".pdf", ".html"}]
    items = []
    total = max(len(files), 1)
    for i, f in enumerate(files):
        if progress:
            try:
                progress(f.name, (i + 1) / total)
            except Exception:
                pass
        try:
            if f.suffix.lower() == ".pdf":
                try:
                    from pypdf import PdfReader
                    text = "\n".join((p.extract_text() or "") for p in PdfReader(str(f)).pages)
                except Exception:
                    text = ""
            else:
                text = f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            text = ""
        for j, ch in enumerate(_chunks(text)):
            h = hashlib.sha1(f"{f}:{j}:{ch[:40]}".encode("utf-8", errors="ignore")).hexdigest()[:12]
            items.append({"id": h, "source": str(f.relative_to(ROOT)), "text": ch})
    INDEX.parent.mkdir(parents=True, exist_ok=True)
    INDEX.write_text(json.dumps({"ok": True, "items": items, "count": len(items)}, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "files": len(files), "chunks": len(items), "index": str(INDEX)}


def search(query: str, top_k: int = 5) -> dict[str, Any]:
    if not INDEX.is_file():
        return {"ok": False, "error": "index missing — call build_index first"}
    try:
        data = json.loads(INDEX.read_text(encoding="utf-8"))
    except Exception as e:
        return {"ok": False, "error": str(e)}
    q = (query or "").lower().split()
    scored = []
    for it in data.get("items") or []:
        t = (it.get("text") or "").lower()
        score = sum(1 for w in q if w in t)
        if score:
            scored.append({**it, "score": score})
    scored.sort(key=lambda x: -x["score"])
    return {"ok": True, "hits": scored[: max(1, int(top_k))], "query": query}
