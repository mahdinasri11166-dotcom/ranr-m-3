# -*- coding: utf-8 -*-
"""
Weight growth / specialization for Elf Ranr.

Important (honest):
  - You cannot safely "hand-edit" binary GGUF neural weights byte-by-byte.
  - Real specialization = collect knowledge → training pairs (JSONL) → LoRA/QLoRA
    → merge/export GGUF → reload model in the app.
  - Until a train job finishes, the app still gets smarter via RAG + continuous_learn notes.

This module is the control plane for that loop:
  chat / search / books / YouTube → dataset + knowledge bank → LoRA prepare → status.
"""
from __future__ import annotations

import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config_loader import ROOT, workspace_dir, load_ini, save_ini


def _ws() -> Path:
    d = workspace_dir() / "weight_grow"
    d.mkdir(parents=True, exist_ok=True)
    (d / "notes").mkdir(exist_ok=True)
    return d


def _state_path() -> Path:
    return _ws() / "state.json"


def _dataset_path() -> Path:
    # shared with continuous_learn / auto_learn
    p = workspace_dir() / "auto_learn" / "train_dataset.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _load_state() -> dict[str, Any]:
    p = _state_path()
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "expertise": {},          # topic → score
        "pairs_total": 0,
        "last_grow": None,
        "last_lora": None,
        "enabled": True,
        "specialist_tags": [],
    }


def _save_state(st: dict[str, Any]) -> None:
    _state_path().write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")


def _count_pairs() -> int:
    p = _dataset_path()
    if not p.is_file():
        return 0
    n = 0
    try:
        with p.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    n += 1
    except Exception:
        pass
    return n


def _append_pair(instruction: str, output: str, source: str, topic: str = "") -> None:
    instruction = (instruction or "").strip()
    output = (output or "").strip()
    if len(instruction) < 3 or len(output) < 8:
        return
    row = {
        "instruction": instruction[:6000],
        "input": topic[:500] if topic else "",
        "output": output[:10000],
        "source": source,
        "topic": topic,
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    with _dataset_path().open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    # also continuous_learn if available
    try:
        from continuous_learn import add_training_pair
        add_training_pair(instruction, output, source)
    except Exception:
        pass


def _bump_expertise(topic: str, amount: float = 1.0) -> float:
    st = _load_state()
    topic = (topic or "general").strip().lower()[:80]
    exp = st.setdefault("expertise", {})
    exp[topic] = round(float(exp.get(topic) or 0) + amount, 2)
    st["pairs_total"] = _count_pairs()
    st["last_grow"] = datetime.now(timezone.utc).isoformat()
    if topic not in st.get("specialist_tags", []):
        tags = list(st.get("specialist_tags") or [])
        tags.append(topic)
        st["specialist_tags"] = tags[-40:]
    _save_state(st)
    return float(exp[topic])


def status() -> dict[str, Any]:
    st = _load_state()
    pairs = _count_pairs()
    st["pairs_total"] = pairs
    # top expertise
    exp = st.get("expertise") or {}
    top = sorted(exp.items(), key=lambda x: -float(x[1]))[:15]
    # lora state
    lora = {}
    try:
        from lora_pipeline import status as lora_status
        lora = lora_status()
    except Exception as e:
        lora = {"ok": False, "error": str(e)}
    # estimate "growth stage"
    if pairs < 20:
        stage = "seed"
    elif pairs < 100:
        stage = "learning"
    elif pairs < 500:
        stage = "specializing"
    else:
        stage = "ready_for_lora"
    return {
        "ok": True,
        "enabled": bool(st.get("enabled", True)),
        "pairs_total": pairs,
        "stage": stage,
        "expertise_top": [{"topic": k, "score": v} for k, v in top],
        "specialist_tags": st.get("specialist_tags") or [],
        "last_grow": st.get("last_grow"),
        "last_lora": st.get("last_lora"),
        "dataset_path": str(_dataset_path()),
        "lora": lora,
        "note_fa": (
            "وزن باینری GGUF را دستی تغییر نمی‌دهیم. "
            "با جمع‌آوری دانش + LoRA تخصص واقعی ساخته می‌شود. "
            f"اکنون {pairs} جفت آموزشی و مرحلهٔ «{stage}»."
        ),
    }


def set_enabled(on: bool) -> dict[str, Any]:
    st = _load_state()
    st["enabled"] = bool(on)
    _save_state(st)
    try:
        from continuous_learn import set_enabled as cl_set
        cl_set(bool(on))
    except Exception:
        pass
    return {"ok": True, "enabled": bool(on)}


def grow_from_text(topic: str, content: str, *, source: str = "manual") -> dict[str, Any]:
    """Turn raw text into training pairs + knowledge note."""
    topic = (topic or "general").strip()
    content = (content or "").strip()
    if len(content) < 40:
        return {"ok": False, "error": "content too short"}
    # split into chunks → pairs
    chunks = []
    step = 1200
    for i in range(0, min(len(content), 20000), step):
        chunks.append(content[i : i + step])
    n = 0
    for i, ch in enumerate(chunks[:12]):
        instr = f"درباره «{topic}» توضیح بده (بخش {i+1}). از دانش ذخیره‌شده استفاده کن."
        _append_pair(instr, ch, source=source, topic=topic)
        n += 1
    # summary pair
    _append_pair(
        f"خلاصه تخصصی موضوع «{topic}» را بگو.",
        content[:2500],
        source=source,
        topic=topic,
    )
    n += 1
    # knowledge file
    note = _ws() / "notes" / f"{hashlib.sha1(topic.encode()).hexdigest()[:10]}_{source}.md"
    note.write_text(f"# {topic}\n\nsource: {source}\n\n{content[:15000]}", encoding="utf-8")
    score = _bump_expertise(topic, 0.5 * n)
    # RAG optional
    try:
        from continuous_learn import refresh_rag
        refresh_rag()
    except Exception:
        pass
    return {"ok": True, "pairs_added": n, "topic": topic, "expertise_score": score, "note": str(note)}


def grow_from_chat(user: str, assistant: str, topic: str = "") -> dict[str, Any]:
    if not (_load_state().get("enabled", True)):
        return {"ok": False, "error": "weight_grow disabled"}
    _append_pair(user or "", assistant or "", source="chat", topic=topic or "chat")
    score = _bump_expertise(topic or "chat", 0.3)
    try:
        from continuous_learn import learn_from_chat
        learn_from_chat(user, assistant)
    except Exception:
        pass
    return {"ok": True, "expertise_score": score, "pairs_total": _count_pairs()}


def grow_from_search(query: str, max_results: int = 6) -> dict[str, Any]:
    query = (query or "").strip()
    if not query:
        return {"ok": False, "error": "empty query"}
    text_parts = []
    try:
        from web_search_opt import web_search
        r = web_search(query, max_results=max_results)
        for item in (r.get("results") or [])[:max_results]:
            if isinstance(item, dict):
                text_parts.append(
                    f"{item.get('title') or ''}\n{item.get('snippet') or item.get('body') or ''}\n{item.get('url') or ''}"
                )
            else:
                text_parts.append(str(item))
    except Exception:
        try:
            from learn_tools import web_search
            r = web_search(query, max_results=max_results)
            for item in (r.get("results") or [])[:max_results]:
                if isinstance(item, dict):
                    text_parts.append(f"{item.get('title')}\n{item.get('snippet')}\n{item.get('url')}")
        except Exception as e:
            return {"ok": False, "error": f"search failed: {e}"}
    blob = "\n\n".join(text_parts)
    if len(blob) < 40:
        return {"ok": False, "error": "no search content", "query": query}
    return grow_from_text(query, blob, source="web_search")


def grow_from_youtube(query_or_url: str, max_videos: int = 2) -> dict[str, Any]:
    q = (query_or_url or "").strip()
    if not q:
        return {"ok": False, "error": "empty"}
    try:
        from learn_tools import youtube_transcript, youtube_search_learn, learn_topic
    except Exception as e:
        return {"ok": False, "error": f"learn_tools: {e}"}
    parts = []
    meta = {}
    if "youtube.com" in q or "youtu.be" in q:
        tr = youtube_transcript(q)
        meta["transcript"] = tr.get("ok")
        if tr.get("ok"):
            parts.append(tr.get("text") or tr.get("transcript") or "")
        else:
            return {"ok": False, "error": tr.get("error") or "no transcript", "detail": tr}
    else:
        yt = youtube_search_learn(q, max_videos=max_videos)
        meta["youtube"] = yt
        # learn_topic also pulls web
        for item in (yt.get("items") or yt.get("videos") or [])[:max_videos]:
            if isinstance(item, dict):
                parts.append(str(item.get("text") or item.get("transcript") or item.get("title") or ""))
        if not parts and yt.get("ok"):
            parts.append(json.dumps(yt, ensure_ascii=False)[:8000])
    blob = "\n\n".join(p for p in parts if p).strip()
    if len(blob) < 40:
        # fallback full learn_topic
        try:
            from learn_tools import learn_topic as lt
            r = lt(q, max_pages=2, include_youtube=True)
            blob = json.dumps(r, ensure_ascii=False)[:12000]
            meta["learn_topic"] = r.get("ok")
        except Exception as e:
            return {"ok": False, "error": f"youtube empty: {e}", "meta": meta}
    out = grow_from_text(q[:80], blob, source="youtube")
    out["meta"] = meta
    return out


def grow_from_books(query: str, max_hits: int = 8) -> dict[str, Any]:
    query = (query or "").strip()
    if not query:
        return {"ok": False, "error": "empty query"}
    text = ""
    try:
        # try RAG search
        from agent_tools import execute_tool
        r = execute_tool("rag_search", {"query": query, "top_k": max_hits})
        if isinstance(r, dict):
            text = json.dumps(r, ensure_ascii=False)[:15000]
            if r.get("results"):
                chunks = []
                for item in r.get("results") or []:
                    if isinstance(item, dict):
                        chunks.append(str(item.get("text") or item.get("content") or item))
                    else:
                        chunks.append(str(item))
                text = "\n\n".join(chunks)[:15000]
    except Exception:
        pass
    if len(text) < 40:
        # read books folder
        books = ROOT / "books"
        if not books.is_dir():
            books = workspace_dir() / "books"
        hits = []
        if books.is_dir():
            for p in books.rglob("*"):
                if p.suffix.lower() in (".txt", ".md", ".pdf", ".html") and p.is_file():
                    if query.lower() in p.name.lower():
                        try:
                            if p.suffix.lower() in (".txt", ".md", ".html"):
                                hits.append(p.read_text(encoding="utf-8", errors="replace")[:4000])
                        except Exception:
                            pass
                if len(hits) >= max_hits:
                    break
        text = "\n\n".join(hits)
    if len(text) < 40:
        return {"ok": False, "error": "no book/RAG content found", "query": query}
    return grow_from_text(query, text, source="books")


def grow_topic_full(topic: str, *, web: bool = True, youtube: bool = True, books: bool = True) -> dict[str, Any]:
    """One-shot specialization pipeline for a topic."""
    topic = (topic or "").strip()
    if not topic:
        return {"ok": False, "error": "empty topic"}
    results = {}
    pairs_before = _count_pairs()
    if web:
        results["web"] = grow_from_search(topic)
    if youtube:
        results["youtube"] = grow_from_youtube(topic, max_videos=2)
    if books:
        results["books"] = grow_from_books(topic)
    # learn_tools learn_topic as bonus
    try:
        from learn_tools import learn_topic
        results["learn_topic"] = learn_topic(topic, max_pages=3, include_youtube=youtube)
        if results["learn_topic"].get("ok"):
            grow_from_text(topic, json.dumps(results["learn_topic"], ensure_ascii=False)[:8000], source="learn_topic")
    except Exception as e:
        results["learn_topic"] = {"ok": False, "error": str(e)}
    pairs_after = _count_pairs()
    score = _bump_expertise(topic, 2.0)
    return {
        "ok": True,
        "topic": topic,
        "pairs_added": pairs_after - pairs_before,
        "pairs_total": pairs_after,
        "expertise_score": score,
        "results": {k: {"ok": (v or {}).get("ok"), "error": (v or {}).get("error")} for k, v in results.items()},
        "next": "وقتی pairs کافی شد، weight_prepare_lora را اجرا کنید و پس از آموزش GGUF جدید را در مدل‌ها بارگذاری کنید.",
    }


def prepare_lora(base_model: str = "", out_name: str = "elf-specialist-lora") -> dict[str, Any]:
    """Prepare LoRA training job from accumulated dataset."""
    pairs = _count_pairs()
    # copy/link dataset into dataset/
    ds = ROOT / "dataset"
    ds.mkdir(parents=True, exist_ok=True)
    src = _dataset_path()
    dest = ds / "train_dataset.jsonl"
    if src.is_file():
        dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    try:
        from lora_pipeline import prepare as lora_prepare
        r = lora_prepare(base_model or "", out_name)
    except Exception as e:
        r = {"ok": False, "error": str(e)}
    try:
        from qlora_pipeline import qlora_prepare
        q = qlora_prepare(base_model=base_model or "meta-llama/Meta-Llama-3-8B-Instruct", out_name=out_name)
    except Exception as e:
        q = {"ok": False, "error": str(e)}
    st = _load_state()
    st["last_lora"] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "pairs": pairs,
        "out_name": out_name,
        "base_model": base_model,
    }
    _save_state(st)
    # write train script hint
    hint = _ws() / "TRAIN_HINT.txt"
    hint.write_text(
        "\n".join([
            "Elf Ranr — Weight growth / LoRA",
            f"pairs: {pairs}",
            f"dataset: {dest}",
            "1) Install unsloth or use llama.cpp finetune on a GPU machine",
            "2) Train LoRA on train_dataset.jsonl",
            "3) Merge adapter into base and export GGUF",
            "4) Copy GGUF to models/ and load in Elf Ranr",
            "",
            "Until then: RAG + continuous_learn already use the collected knowledge.",
        ]),
        encoding="utf-8",
    )
    return {
        "ok": True,
        "pairs": pairs,
        "dataset": str(dest),
        "lora": r,
        "qlora": q,
        "hint": str(hint),
        "note_fa": "آماده‌سازی انجام شد. آموزش واقعی نیاز به GPU/ابزار خارجی دارد؛ بعد از ساخت GGUF جدید آن را از بخش مدل‌ها بارگذاری کنید.",
    }


def list_notes(limit: int = 30) -> dict[str, Any]:
    notes = sorted((_ws() / "notes").glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)
    items = []
    for p in notes[:limit]:
        items.append({"name": p.name, "path": str(p), "size": p.stat().st_size})
    return {"ok": True, "count": len(items), "notes": items}



def export_dataset(fmt: str = "jsonl") -> dict[str, Any]:
    """Export training pairs for external trainers."""
    src = _dataset_path()
    if not src.is_file():
        return {"ok": False, "error": "no dataset yet"}
    out_dir = _ws() / "export"
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    if fmt == "alpaca":
        rows = []
        with src.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                rows.append({
                    "instruction": o.get("instruction") or "",
                    "input": o.get("input") or "",
                    "output": o.get("output") or "",
                })
        dest = out_dir / f"alpaca_{ts}.json"
        dest.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "path": str(dest), "count": len(rows), "format": "alpaca"}
    dest = out_dir / f"train_{ts}.jsonl"
    dest.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return {"ok": True, "path": str(dest), "count": _count_pairs(), "format": "jsonl"}


def TOOL_SCHEMAS() -> list[dict[str, Any]]:
    """OpenAI-style tool schemas for agent."""
    return [
        {"name": "weight_grow_status", "description": "وضعیت رشد وزن و تخصص مدل", "parameters": {"type": "object", "properties": {}}},
        {"name": "weight_grow_topic", "description": "یادگیری کامل موضوع از وب+یوتیوب+کتاب و افزودن به دیتاست وزن",
         "parameters": {"type": "object", "properties": {
             "topic": {"type": "string"}, "web": {"type": "boolean"}, "youtube": {"type": "boolean"}, "books": {"type": "boolean"},
         }, "required": ["topic"]}},
        {"name": "weight_grow_youtube", "description": "یادگیری از یوتیوب",
         "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "url": {"type": "string"}, "max_videos": {"type": "integer"}}}},
        {"name": "weight_grow_books", "description": "یادگیری از کتاب/RAG",
         "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
        {"name": "weight_grow_search", "description": "یادگیری از جستجوی وب",
         "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
        {"name": "weight_prepare_lora", "description": "آماده‌سازی آموزش LoRA از دیتاست",
         "parameters": {"type": "object", "properties": {"base_model": {"type": "string"}, "out_name": {"type": "string"}}}},
    ]
