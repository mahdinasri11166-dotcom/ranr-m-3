# -*- coding: utf-8 -*-
"""Local RAG: bag-of-words + source citations. No GPU required."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from config_loader import ROOT, workspace_dir

try:
    import numpy as np
except ImportError:
    np = None  # type: ignore

INDEX_PATH = workspace_dir() / "rag" / "rag_index.json"
DOCS_DIRS = [
    ROOT / "books",
    ROOT / "memory",
    workspace_dir() / "rag_docs",
    workspace_dir() / "osint" / "cases",
    workspace_dir() / "exports",
]


def _tokenize(text: str) -> list[str]:
    text = (text or "").lower()
    return re.findall(r"[a-z0-9\u0600-\u06ff]{2,}", text)


def _embed(tokens: list[str], vocab: dict[str, int]) -> list[float]:
    v = [0.0] * max(1, len(vocab))
    if not tokens or not vocab:
        return v
    for t in tokens:
        if t in vocab:
            v[vocab[t]] += 1.0
    s = sum(x * x for x in v) ** 0.5
    if s > 0:
        v = [x / s for x in v]
    return v


def _read_file(p: Path) -> str:
    try:
        if p.suffix.lower() == ".pdf":
            try:
                from pypdf import PdfReader
                r = PdfReader(str(p))
                return "\n".join((pg.extract_text() or "") for pg in r.pages[:80])
            except Exception:
                return ""
        return p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def build_index(max_docs: int = 600, chunk_size: int = 700) -> dict[str, Any]:
    chunks: list[dict[str, Any]] = []
    sources_seen: set[str] = set()
    for folder in DOCS_DIRS:
        if not folder.exists():
            continue
        for p in sorted(folder.rglob("*")):
            if not p.is_file():
                continue
            if p.suffix.lower() not in (".txt", ".md", ".json", ".jsonl", ".csv", ".pdf", ".log"):
                continue
            text = _read_file(p)
            if len(text) < 40:
                continue
            rel = str(p)
            try:
                rel = str(p.relative_to(ROOT))
            except Exception:
                pass
            sources_seen.add(rel)
            for i in range(0, len(text), chunk_size):
                piece = text[i : i + chunk_size].strip()
                if len(piece) < 40:
                    continue
                chunks.append({
                    "id": f"{p.name}:{i}",
                    "source": rel,
                    "source_name": p.name,
                    "offset": i,
                    "text": piece,
                })
                if len(chunks) >= max_docs:
                    break
            if len(chunks) >= max_docs:
                break
        if len(chunks) >= max_docs:
            break

    df: dict[str, int] = {}
    for c in chunks:
        for t in set(_tokenize(c["text"])):
            df[t] = df.get(t, 0) + 1
    terms = [t for t, n in sorted(df.items(), key=lambda x: -x[1]) if 1 <= n < max(2, len(chunks) * 0.95)]
    terms = terms[:2500]
    vocab = {t: i for i, t in enumerate(terms)}
    vectors = [_embed(_tokenize(c["text"]), vocab) for c in chunks]
    # store lighter chunks without huge duplication
    payload = {
        "version": 2,
        "vocab": vocab,
        "chunks": chunks,
        "vectors": vectors,
        "sources": sorted(sources_seen),
        "chunk_count": len(chunks),
    }
    INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)
    INDEX_PATH.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return {
        "ok": True,
        "chunks": len(chunks),
        "vocab_size": len(vocab),
        "sources": len(sources_seen),
        "source_list": sorted(sources_seen)[:40],
        "path": str(INDEX_PATH),
    }


def _load_index() -> dict[str, Any] | None:
    if not INDEX_PATH.exists():
        return None
    try:
        return json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def rag_search(query: str, top_k: int = 5) -> dict[str, Any]:
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "query required"}
    top_k = max(1, min(int(top_k or 5), 20))
    idx = _load_index()
    if not idx or not idx.get("chunks"):
        built = build_index()
        if not built.get("ok"):
            return {"ok": False, "error": "index empty — add files to books/", "build": built}
        idx = _load_index()
    if not idx:
        return {"ok": False, "error": "cannot load index"}

    vocab = idx.get("vocab") or {}
    chunks = idx.get("chunks") or []
    vectors = idx.get("vectors") or []
    qv = _embed(_tokenize(q), vocab)

    scored: list[tuple[float, int]] = []
    for i, vec in enumerate(vectors):
        if not vec or len(vec) != len(qv):
            # fallback token overlap
            ct = set(_tokenize((chunks[i] or {}).get("text") or ""))
            qt = set(_tokenize(q))
            score = len(ct & qt) / max(1, len(qt))
        else:
            score = sum(a * b for a, b in zip(qv, vec))
        if score > 0:
            scored.append((float(score), i))
    scored.sort(reverse=True)
    hits = []
    for score, i in scored[:top_k]:
        c = chunks[i]
        hits.append({
            "score": round(score, 4),
            "source": c.get("source"),
            "source_name": c.get("source_name") or Path(str(c.get("source") or "")).name,
            "offset": c.get("offset"),
            "snippet": (c.get("text") or "")[:500],
            "citation": f"[{c.get('source_name') or 'doc'}]",
        })
    return {
        "ok": True,
        "query": q,
        "count": len(hits),
        "results": hits,
        "sources_used": sorted({h["source"] for h in hits if h.get("source")}),
        "index_chunks": len(chunks),
        "index_path": str(INDEX_PATH),
    }


def rag_status() -> dict[str, Any]:
    idx = _load_index()
    books = ROOT / "books"
    n_books = 0
    if books.exists():
        n_books = sum(1 for p in books.rglob("*") if p.is_file())
    if not idx:
        return {"ok": True, "indexed": False, "books_files": n_books, "path": str(INDEX_PATH)}
    return {
        "ok": True,
        "indexed": True,
        "chunks": idx.get("chunk_count") or len(idx.get("chunks") or []),
        "sources": len(idx.get("sources") or []),
        "source_list": (idx.get("sources") or [])[:30],
        "books_files": n_books,
        "path": str(INDEX_PATH),
    }
