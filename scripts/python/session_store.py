# -*- coding: utf-8 -*-
"""Chat sessions: list / search / topic / limits / export."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config_loader import ROOT, sessions_dir, workspace_dir, load_ini, save_ini

DEFAULT_PREFS = {
    "max_sessions": 80,
    "max_messages_display": 400,
    "search_in_content": True,
    "default_topic": "عمومی",
}


def session_prefs() -> dict[str, Any]:
    cfg = load_ini() or {}
    out = dict(DEFAULT_PREFS)
    for k, v in DEFAULT_PREFS.items():
        if k in cfg:
            try:
                if isinstance(v, bool):
                    out[k] = str(cfg[k]).lower() in ("1", "true", "yes")
                elif isinstance(v, int):
                    out[k] = int(cfg[k])
                else:
                    out[k] = cfg[k]
            except Exception:
                pass
    return out


def save_session_prefs(prefs: dict[str, Any]) -> None:
    cfg = load_ini() or {}
    for k in DEFAULT_PREFS:
        if k in prefs:
            cfg[k] = prefs[k]
    save_ini(cfg)


def _read_session(p: Path) -> dict[str, Any] | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def session_list(limit: int | None = None, topic: str | None = None, query: str | None = None) -> dict[str, Any]:
    try:
        sessions_dir().mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    prefs = session_prefs()
    lim = int(limit if limit is not None else prefs.get("max_sessions") or 80)
    d = sessions_dir()
    files = sorted(d.glob("session_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    items = []
    q = (query or "").strip().lower()
    topic_f = (topic or "").strip().lower()
    for p in files:
        data = _read_session(p)
        if not data:
            items.append({"file": p.name, "error": "read_fail"})
            continue
        tpc = str(data.get("topic") or data.get("category") or "عمومی")
        title = str(data.get("title") or data.get("id") or p.stem)
        msgs = data.get("messages") or []
        blob = title + " " + tpc + " " + str(data.get("model") or "")
        if prefs.get("search_in_content") and q:
            for m in msgs[:200]:
                blob += " " + str(m.get("content") or "")[:2000]
        if topic_f and topic_f not in tpc.lower() and topic_f != "all":
            continue
        if q and q not in blob.lower():
            continue
        items.append({
            "file": p.name,
            "path": str(p),
            "id": data.get("id"),
            "title": title,
            "topic": tpc,
            "model": data.get("model"),
            "profile": data.get("profile"),
            "messages": len(msgs),
            "saved_at": data.get("saved_at"),
            "pinned": bool(data.get("pinned")),
            "message_count": int(data.get("message_count") or len(msgs)),
        })
    # pinned first, then mtime order already in files
    items.sort(key=lambda x: (0 if x.get("pinned") else 1, 0))
    items = items[:lim]
    return {"ok": True, "sessions": items, "count": len(items), "limit": lim}


def enforce_session_limit(max_keep: int | None = None) -> dict[str, Any]:
    """Delete oldest sessions beyond max_keep."""
    prefs = session_prefs()
    keep = int(max_keep if max_keep is not None else prefs.get("max_sessions") or 80)
    d = sessions_dir()
    files = sorted(d.glob("session_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    removed = []
    for p in files[keep:]:
        try:
            data = _read_session(p) or {}
            if data.get("pinned"):
                continue
            p.unlink()
            removed.append(p.name)
        except Exception:
            pass
    return {"ok": True, "removed": removed, "kept": min(keep, len(files))}


def session_set_topic(file_name: str, topic: str) -> dict[str, Any]:
    name = Path(file_name).name
    p = sessions_dir() / name
    if not p.exists():
        return {"ok": False, "error": "not found"}
    data = _read_session(p) or {}
    data["topic"] = (topic or "عمومی").strip() or "عمومی"
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "topic": data["topic"]}


def session_load(file_name: str) -> dict[str, Any]:
    name = Path(file_name).name
    if not name.startswith("session_") or not name.endswith(".json"):
        return {"ok": False, "error": "invalid session file name"}
    p = sessions_dir() / name
    if not p.exists():
        return {"ok": False, "error": "not found"}
    data = _read_session(p)
    if not data:
        return {"ok": False, "error": "corrupt"}
    return {"ok": True, "session": data, "file": name}


def session_delete(file_name: str) -> dict[str, Any]:
    name = Path(file_name).name
    p = sessions_dir() / name
    if not p.exists():
        return {"ok": False, "error": "not found"}
    p.unlink()
    return {"ok": True, "deleted": name}


def session_export_md(file_name: str, out_name: str | None = None) -> dict[str, Any]:
    loaded = session_load(file_name)
    if not loaded.get("ok"):
        return loaded
    sess = loaded["session"]
    lines = [
        f"# Session {sess.get('id', file_name)}",
        f"- title: {sess.get('title')}",
        f"- topic: {sess.get('topic', 'عمومی')}",
        f"- model: {sess.get('model')}",
        f"- profile: {sess.get('profile')}",
        f"- saved_at: {sess.get('saved_at')}",
        "",
    ]
    for m in sess.get("messages") or []:
        role = m.get("role", "?")
        content = str(m.get("content") or "")
        lines.append(f"## {role}\n\n{content}\n")
    out_dir = workspace_dir() / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / (out_name or Path(file_name).stem + ".md")
    out.write_text("\n".join(lines), encoding="utf-8")
    return {"ok": True, "path": str(out)}


def list_topics() -> list[str]:
    topics = set()
    for p in sessions_dir().glob("session_*.json"):
        data = _read_session(p)
        if data:
            topics.add(str(data.get("topic") or "عمومی"))
    return sorted(topics) or ["عمومی"]


def session_rename(file_name: str, title: str) -> dict[str, Any]:
    name = Path(file_name).name
    p = sessions_dir() / name
    if not p.exists():
        return {"ok": False, "error": "not found"}
    data = _read_session(p) or {}
    data["title"] = (title or "").strip() or data.get("title") or name
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "title": data["title"], "file": name}


def session_pin(file_name: str, pinned: bool | None = None) -> dict[str, Any]:
    name = Path(file_name).name
    p = sessions_dir() / name
    if not p.exists():
        return {"ok": False, "error": "not found"}
    data = _read_session(p) or {}
    if pinned is None:
        pinned = not bool(data.get("pinned"))
    data["pinned"] = bool(pinned)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "pinned": data["pinned"], "file": name}


def session_duplicate(file_name: str) -> dict[str, Any]:
    name = Path(file_name).name
    p = sessions_dir() / name
    if not p.exists():
        return {"ok": False, "error": "not found"}
    data = _read_session(p) or {}
    from datetime import datetime, timezone
    new_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    data["id"] = new_id
    data["session_id"] = new_id
    data["title"] = (str(data.get("title") or "گفتگو") + " (کپی)")
    data["pinned"] = False
    data["saved_at"] = datetime.now(timezone.utc).isoformat()
    out = sessions_dir() / f"session_{new_id}.json"
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "file": out.name, "title": data["title"]}
