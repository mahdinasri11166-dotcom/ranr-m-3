# -*- coding: utf-8 -*-
"""
ARTEX-inspired harness (advanced product features).

Keeps existing human gates (confirm start, per-tool approval, stop/pause, whitelist via tool_gate).
Adds: relational graph, multi-layer planner, evidence, multi-worker, reports, dry-run, templates.
Does not add new "hard safety policy" beyond what already exists.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from config_loader import ROOT

SESSIONS = ROOT / "workspace" / "artex_sessions"
REPORTS = ROOT / "workspace" / "artex_reports"
EVIDENCE = ROOT / "workspace" / "artex_evidence"
SESSIONS.mkdir(parents=True, exist_ok=True)
REPORTS.mkdir(parents=True, exist_ok=True)
EVIDENCE.mkdir(parents=True, exist_ok=True)

_SESS: dict[str, "ArtexSession"] = {}

INTENT_KINDS = {
    "recon_dns": {"label": "شناسایی DNS/دامنه", "tool": "run_amass", "worker": "recon", "risk": "med", "args_key": "domain"},
    "recon_ports": {"label": "اسکن پورت (nmap)", "tool": "run_nmap", "worker": "recon", "risk": "med", "args_key": "target"},
    "recon_web": {"label": "OSINT سریع", "tool": "osint_quick", "worker": "web", "risk": "low", "args_key": "query"},
    "recon_http": {"label": "جستجوی وب", "tool": "web_search", "worker": "web", "risk": "low", "args_key": "query"},
    "scan_nuclei": {"label": "اسکن nuclei", "tool": "run_nuclei", "worker": "web", "risk": "med", "args_key": "target"},
    "scan_nikto": {"label": "اسکن nikto", "tool": "run_nikto", "worker": "web", "risk": "med", "args_key": "target"},
    "health": {"label": "سلامت محلی", "tool": "monitor_system", "worker": "report", "risk": "low", "args_key": None},
    "sys_disk": {"label": "سلامت کامل", "tool": "health_report", "worker": "report", "risk": "low", "args_key": None},
    "rag_hint": {"label": "دانش محلی RAG", "tool": "rag_search", "worker": "report", "risk": "low", "args_key": "query"},
    # advanced OSINT / intel intents
    "osint_email": {"label": "تحلیل ایمیل", "tool": "email_full", "worker": "intel", "risk": "low", "args_key": "email"},
    "osint_phone": {"label": "تحلیل تلفن", "tool": "osint_phone_basic", "worker": "intel", "risk": "low", "args_key": "phone"},
    "osint_social": {"label": "شبکه اجتماعی", "tool": "social_osint", "worker": "intel", "risk": "low", "args_key": "username"},
    "osint_whois": {"label": "WHOIS دامنه", "tool": "whois_text", "worker": "intel", "risk": "low", "args_key": "domain"},
    "osint_dns": {"label": "رکورد DNS", "tool": "dns_cli_records", "worker": "intel", "risk": "low", "args_key": "domain"},
    "header_parse": {"label": "تحلیل هدر ایمیل", "tool": "header_parse", "worker": "intel", "risk": "low", "args_key": "raw"},
}

TEMPLATES = {
    "web_lab": {
        "title": "وب lab",
        "goal": "شناسایی و بررسی وب در محدوده مجاز",
        "allowed_kinds": ["recon_web", "recon_http", "scan_nuclei", "scan_nikto", "rag_hint"],
        "max_intents": 16,
    },
    "network_lab": {
        "title": "شبکه lab",
        "goal": "شناسایی پورت و سرویس در محدوده مجاز",
        "allowed_kinds": ["recon_ports", "recon_dns", "recon_web", "health"],
        "max_intents": 16,
    },
    "osint_only": {
        "title": "فقط OSINT",
        "goal": "جمع‌آوری اطلاعات باز",
        "allowed_kinds": ["recon_web", "recon_http", "rag_hint"],
        "max_intents": 12,
    },
    "local_health": {
        "title": "سلامت سیستم",
        "goal": "health monitor",
        "allowed_kinds": ["health", "sys_disk"],
        "max_intents": 4,
    },
    "full_lab": {
        "title": "لاب کامل (مرحله‌ای)",
        "goal": "شناسایی چندلایه: سلامت، شبکه، وب، دانش",
        "allowed_kinds": [
            "health", "sys_disk", "recon_ports", "recon_dns",
            "recon_web", "recon_http", "scan_nuclei", "scan_nikto", "rag_hint",
        ],
        "max_intents": 28,
    },
    "rag_research": {
        "title": "پژوهش دانش",
        "goal": "جستجو و خلاصه‌سازی از دانش محلی و وب",
        "allowed_kinds": ["rag_hint", "recon_web", "recon_http"],
        "max_intents": 10,
    },
    "dns_focus": {
        "title": "تمرکز DNS",
        "goal": "شناسایی دامنه و رکوردها",
        "allowed_kinds": ["recon_dns", "recon_web", "health"],
        "max_intents": 8,
    },
    "threat_intel": {
        "title": "اطلاعات تهدید (سبک)",
        "goal": "ترکیب OSINT وب + DNS + دانش محلی",
        "allowed_kinds": ["recon_web", "recon_http", "recon_dns", "osint_dns", "osint_whois", "rag_hint", "health"],
        "max_intents": 16,
    },
    "quick_recon": {
        "title": "شناسایی سریع",
        "goal": "پورت/DNS/وب با حداقل intent",
        "allowed_kinds": ["recon_ports", "recon_dns", "recon_web", "health"],
        "max_intents": 10,
    },
    "intel_osint": {
        "title": "OSINT پیشرفته",
        "goal": "ایمیل، تلفن، شبکه اجتماعی، DNS، WHOIS",
        "allowed_kinds": ["osint_email", "osint_phone", "osint_social", "osint_dns", "osint_whois", "recon_web", "recon_http", "rag_hint"],
        "max_intents": 18,
    },
    "adaptive_lab": {
        "title": "لاب تطبیقی",
        "goal": "بر اساس نوع هدف (IP/دامنه/ایمیل) مسیر را انتخاب می‌کند",
        "allowed_kinds": list(INTENT_KINDS.keys()),
        "max_intents": 20,
    },
    "api_surface": {
        "title": "سطح API / HTTP",
        "goal": "نقشه‌برداری سطح HTTP و مسیرهای عمومی (محدوده مجاز)",
        "allowed_kinds": ["recon_http", "recon_web", "scan_nuclei", "rag_hint", "health"],
        "max_intents": 14,
    },
    "passive_recon": {
        "title": "شناسایی غیرفعال",
        "goal": "DNS/WHOIS/وب بدون اسکن تهاجمی",
        "allowed_kinds": ["recon_dns", "osint_dns", "osint_whois", "recon_web", "recon_http", "rag_hint"],
        "max_intents": 12,
    },
    "email_intel": {
        "title": "اطلاعات ایمیل",
        "goal": "تحلیل ایمیل و دامنه مرتبط (OSINT)",
        "allowed_kinds": ["osint_email", "osint_dns", "osint_whois", "recon_web", "rag_hint"],
        "max_intents": 12,
    },
    "ops_hardening": {
        "title": "سخت‌سازی عملیات",
        "goal": "سلامت سیستم + دیسک + نکات دانش محلی",
        "allowed_kinds": ["health", "sys_disk", "rag_hint"],
        "max_intents": 8,
    },
}

DEFAULT_SCOPE = {
    "max_intents": 24,
    "max_workers": 2,
    "allowed_kinds": list(INTENT_KINDS.keys()),
    "require_approval_each_tool": True,
    "require_whitelist": True,
    "auto_refill": True,
    "delay_between_intents_sec": 0.12,
    "token_budget": 0,
    "dry_run": False,
    "template": None,
    "max_runtime_sec": 0,  # 0 = unlimited
    "priority_high_risk_last": True,
    "adaptive_planning": True,
    "critic_every_n": 3,
    "retry_failed": True,
    "max_retries": 1,
    "score_findings": True,
}


def classify_target(target: str) -> str:
    t = (target or "").strip()
    if not t:
        return "none"
    if "@" in t and "." in t.split("@")[-1]:
        return "email"
    if re.fullmatch(r"\+?\d[\d\s\-]{6,}", t.replace(" ", "")):
        return "phone"
    if re.fullmatch(r"(?:\d{1,3}\.){3}\d{1,3}", t):
        return "ip"
    if re.fullmatch(r"[A-Za-z0-9._-]{2,32}", t) and "." not in t:
        return "username"
    if "." in t and " " not in t:
        return "domain"
    return "query"


def goal_keywords(goal: str) -> set[str]:
    g = (goal or "").lower()
    keys = set()
    mapping = {
        "dns": ["dns", "دامنه", "whois", "رکورد"],
        "port": ["port", "nmap", "پورت", "اسکن"],
        "web": ["web", "وب", "http", "سایت"],
        "osint": ["osint", "اطلاعات", "شناسایی"],
        "email": ["email", "ایمیل", "mail"],
        "phone": ["phone", "تلفن", "موبایل"],
        "social": ["social", "اینستا", "توییتر", "یوزر", "username"],
        "health": ["health", "سلامت", "سیستم", "monitor"],
        "rag": ["rag", "دانش", "کتاب", "learn"],
        "vuln": ["nuclei", "nikto", "آسیب", "vuln", "scan"],
    }
    for k, words in mapping.items():
        if any(w in g for w in words):
            keys.add(k)
    return keys or {"osint"}


def build_args_for_kind(kind: str, target: str, goal: str) -> dict[str, Any]:
    info = INTENT_KINDS.get(kind) or {}
    key = info.get("args_key")
    t = (target or goal or "").strip()
    ttype = classify_target(target)
    args: dict[str, Any] = {}
    if not key:
        return args
    if key == "domain":
        args["domain"] = target if ttype in ("domain", "ip") else (target or "example.com")
    elif key == "target":
        args["target"] = target or "127.0.0.1"
        if kind == "recon_ports":
            args.setdefault("ports", "1-1024")
    elif key == "query":
        args["query"] = target or goal or "security"
        if kind == "recon_http":
            args["max_results"] = 8
    elif key == "email":
        args["email"] = target if ttype == "email" else (target if "@" in (target or "") else "user@example.com")
    elif key == "phone":
        args["phone"] = target if ttype == "phone" else (target or "+98912")
    elif key == "username":
        args["username"] = target if ttype == "username" else (target or "example")
    elif key == "raw":
        args["raw"] = target or ""
    else:
        args[key] = target or goal
    return args


def score_result(kind: str, result: dict[str, Any]) -> float:
    """Heuristic value 0..1 for critic / ranking."""
    if not isinstance(result, dict):
        return 0.1
    if result.get("dry_run"):
        return 0.35
    if result.get("ok") is False:
        return 0.05
    text = json.dumps(result, ensure_ascii=False)[:4000].lower()
    score = 0.4
    if any(k in text for k in ("open", "port", "mx", "spf", "dmarc", "http", "title", "asn")):
        score += 0.2
    if any(k in text for k in ("critical", "high", "vulnerable", "cve")):
        score += 0.25
    if len(text) > 200:
        score += 0.1
    return min(1.0, score)



def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sid() -> str:
    return uuid.uuid4().hex[:12]


def _intent_hash(kind: str, args: dict[str, Any]) -> str:
    raw = kind + "|" + json.dumps(args or {}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:16]


def _summarize(result: Any, limit: int = 1500) -> str:
    try:
        if isinstance(result, dict):
            return json.dumps(result, ensure_ascii=False, default=str)[:limit]
        return str(result)[:limit]
    except Exception:
        return str(result)[:limit]


class ArtexSession:
    def __init__(self, goal: str, target: str, *, scope: dict | None = None, session_id: str | None = None):
        self.session_id = session_id or _sid()
        self.goal = (goal or "").strip()
        self.target = (target or "").strip()
        self.scope = {**DEFAULT_SCOPE, **(scope or {})}
        if not self.scope.get("allowed_kinds"):
            self.scope["allowed_kinds"] = list(INTENT_KINDS.keys())

        self.asset_graph: dict[str, Any] = {
            "nodes": [],  # {id, type, value}
            "edges": [],  # {from, to, rel}
        }
        self._ensure_target_node()

        self.exploration: dict[str, Any] = {
            "goal": self.goal,
            "phases": [],          # strategic phases
            "intents": [],
            "facts": [],
            "findings": [],        # with status observed|needs_review|operator_confirmed|rejected
            "evidence": [],        # ids
            "hints": [],
            "coverage": {},        # kind -> state
            "port_coverage": {},   # port -> seen
            "critic": [],
        }
        self.queue: list[dict[str, Any]] = []
        self.history: list[dict[str, Any]] = []
        self.status = "created"
        self.executed_count = 0
        self.stop_flag = threading.Event()
        self.pause_flag = threading.Event()
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self.approval_fn: Optional[Callable[[str, dict], bool]] = None
        self.observe_fn: Optional[Callable[[dict], None]] = None
        self.judge_fn: Optional[Callable[[dict], dict]] = None
        self.path = SESSIONS / f"{self.session_id}.json"
        self._save()

    def _ensure_target_node(self) -> None:
        if not self.target:
            return
        ntype = "ip" if re.match(r"^(\d{1,3}\.){3}\d{1,3}$", self.target) else "domain"
        nid = f"{ntype}:{self.target}"
        if not any(n.get("id") == nid for n in self.asset_graph["nodes"]):
            self.asset_graph["nodes"].append({"id": nid, "type": ntype, "value": self.target})

    def _add_node(self, ntype: str, value: str) -> str:
        value = (value or "").strip()
        if not value:
            return ""
        nid = f"{ntype}:{value}"
        if not any(n.get("id") == nid for n in self.asset_graph["nodes"]):
            self.asset_graph["nodes"].append({"id": nid, "type": ntype, "value": value})
        return nid

    def _add_edge(self, src: str, dst: str, rel: str) -> None:
        if not src or not dst:
            return
        edge = {"from": src, "to": dst, "rel": rel}
        if edge not in self.asset_graph["edges"]:
            self.asset_graph["edges"].append(edge)

    def _emit(self, event: str, **payload) -> None:
        row = {"ts": _now(), "event": event, **payload}
        with self._lock:
            self.history.append(row)
            if len(self.history) > 1000:
                self.history = self.history[-1000:]
        if self.observe_fn:
            try:
                self.observe_fn(row)
            except Exception:
                pass
        self._save()

    def _save(self) -> None:
        data = {
            "session_id": self.session_id,
            "goal": self.goal,
            "target": self.target,
            "scope": self.scope,
            "status": self.status,
            "phase_summary": self.phase_summary(),
            "executed_count": self.executed_count,
            "asset_graph": self.asset_graph,
            "exploration": self.exploration,
            "queue": self.queue,
            "history": self.history[-200:],
            "updated": _now(),
        }
        try:
            self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def phase_summary(self) -> list[dict[str, Any]]:
        try:
            phases = self.strategic_plan()
            done_kinds = set()
            for it in (self.exploration.get("intents") or []):
                if it.get("state") in ("done", "ok", "executed", "finished"):
                    done_kinds.add(str(it.get("kind")))
            for h in (self.history or []):
                if h.get("event") in ("intent_done", "tool_ok", "executed"):
                    if h.get("kind"):
                        done_kinds.add(str(h.get("kind")))
            out = []
            for ph in phases:
                kinds = list(ph.get("kinds") or [])
                hit = sum(1 for k in kinds if k in done_kinds)
                out.append({
                    "id": ph.get("id"),
                    "name": ph.get("name"),
                    "kinds": kinds,
                    "done": hit,
                    "total": len(kinds),
                })
            return out
        except Exception:
            return []

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            try:
                risk = self.risk_summary()
            except Exception:
                risk = dict(self.exploration.get("risk_summary") or {})
            try:
                tl = self.timeline(30)
            except Exception:
                tl = []
            return {
                "ok": True,
                "session_id": self.session_id,
                "goal": self.goal,
                "target": self.target,
                "status": self.status,
                "phase_summary": self.phase_summary(),
                "executed_count": self.executed_count,
                "queue_len": len(self.queue),
                "queue": list(self.queue),
                "scope": dict(self.scope),
                "risk_summary": risk,
                "timeline": tl,
                "asset_graph": {
                    "nodes": list(self.asset_graph.get("nodes") or []),
                    "edges": list(self.asset_graph.get("edges") or []),
                    "node_count": len(self.asset_graph.get("nodes") or []),
                    "edge_count": len(self.asset_graph.get("edges") or []),
                },
                "exploration": {
                    "goal": self.exploration["goal"],
                    "phases": list(self.exploration.get("phases") or []),
                    "intents_count": len(self.exploration["intents"]),
                    "facts_count": len(self.exploration["facts"]),
                    "findings_count": len(self.exploration["findings"]),
                    "evidence_count": len(self.exploration.get("evidence") or []),
                    "coverage": dict(self.exploration.get("coverage") or {}),
                    "port_coverage": dict(self.exploration.get("port_coverage") or {}),
                    "risk_summary": risk,
                    "critic": list(self.exploration.get("critic") or [])[-10:],
                    "intents": list(self.exploration["intents"][-40:]),
                    "facts": list(self.exploration["facts"][-25:]),
                    "findings": list(self.exploration["findings"][-25:]),
                    "hints": list(self.exploration.get("hints") or [])[-15:],
                },
                "history_tail": list(self.history[-25:]),
                "path": str(self.path),
                "dry_run": bool(self.scope.get("dry_run")),
            }

    # controls
    def request_stop(self) -> dict[str, Any]:
        self.stop_flag.set()
        self.status = "stopped"
        self._emit("stopped_by_operator")
        return {"ok": True, "status": self.status, "session_id": self.session_id}

    def pause(self) -> dict[str, Any]:
        self.pause_flag.set()
        self.status = "paused"
        self._emit("paused_by_operator")
        return {"ok": True, "status": self.status}

    def resume(self, *, confirm: bool = False) -> dict[str, Any]:
        if not confirm:
            return {"ok": False, "error": "confirm=true required to resume"}
        self.pause_flag.clear()
        if not self.stop_flag.is_set() and self.status == "paused":
            self.status = "running"
            self._emit("resumed_by_operator")
        return {"ok": True, "status": self.status}

    def _wait_if_paused(self) -> bool:
        while self.pause_flag.is_set():
            if self.stop_flag.is_set():
                return False
            time.sleep(0.15)
        return not self.stop_flag.is_set()

    # --- multi-layer planner ---
    def strategic_plan(self) -> list[dict[str, Any]]:
        g = (self.goal or "").lower()
        phases = []
        if any(x in g for x in ("سلامت", "health", "monitor")):
            phases.append({"id": "p_health", "name": "local_health", "kinds": ["health", "sys_disk"]})
        if self.target or any(x in g for x in ("شناسایی", "recon", "map")):
            phases.append({"id": "p_recon", "name": "recon", "kinds": ["recon_ports", "recon_dns", "recon_web", "recon_http"]})
        if any(x in g for x in ("وب", "web", "http", "api", "nuclei", "nikto", "vuln")):
            phases.append({"id": "p_web", "name": "web_map", "kinds": ["scan_nuclei", "scan_nikto", "recon_http"]})
        if any(x in g for x in ("دانش", "rag", "کتاب")):
            phases.append({"id": "p_knowledge", "name": "knowledge", "kinds": ["rag_hint"]})
        # Template-driven phases (advanced)
        tpl = self.scope.get("template")
        if tpl == "full_lab" or (not phases and tpl in ("web_lab", "network_lab", "osint_only", "local_health", "rag_research", "dns_focus")):
            allowed = list(self.scope.get("allowed_kinds") or [])
            grouped = []
            buckets = [
                ("local", ["health", "sys_disk"]),
                ("network", ["recon_ports", "recon_dns"]),
                ("web", ["recon_web", "recon_http", "scan_nuclei", "scan_nikto"]),
                ("knowledge", ["rag_hint"]),
            ]
            for name, kinds in buckets:
                ks = [k for k in kinds if k in allowed]
                if ks:
                    grouped.append({"id": f"p_{name}", "name": name, "kinds": ks})
            if grouped:
                phases = grouped
        if not phases:
            phases = [
                {"id": "p_recon", "name": "recon", "kinds": ["recon_web", "recon_ports", "health"]},
            ]
        self.exploration["phases"] = phases
        return phases

    def tactical_intents_for_phase(self, phase: dict[str, Any]) -> list[dict[str, Any]]:
        """Goal/target-aware intent builder with adaptive kinds and scoring hooks."""
        kinds = list(phase.get("kinds") or [])
        allowed = set(self.scope.get("allowed_kinds") or INTENT_KINDS.keys())
        kinds = [k for k in kinds if k in allowed and k in INTENT_KINDS]
        ttype = classify_target(self.target)
        gkeys = goal_keywords(self.goal)

        # Adaptive injection based on target type
        if self.scope.get("adaptive_planning", True):
            extra: list[str] = []
            if ttype == "domain":
                extra += ["osint_dns", "osint_whois", "recon_web", "recon_http"]
            elif ttype == "ip":
                extra += ["recon_ports", "health", "recon_web"]
            elif ttype == "email":
                extra += ["osint_email", "recon_http"]
            elif ttype == "phone":
                extra += ["osint_phone"]
            elif ttype == "username":
                extra += ["osint_social", "recon_http"]
            if "vuln" in gkeys:
                extra += ["scan_nuclei", "scan_nikto"]
            if "rag" in gkeys or "osint" in gkeys:
                extra += ["rag_hint"]
            if "health" in gkeys:
                extra += ["health", "sys_disk"]
            for e in extra:
                if e in allowed and e in INTENT_KINDS and e not in kinds:
                    kinds.append(e)

        # Deduplicate keep order
        seen = set()
        ordered = []
        for k in kinds:
            if k not in seen:
                seen.add(k)
                ordered.append(k)
        kinds = ordered

        # Risk ordering: low first if priority_high_risk_last
        if self.scope.get("priority_high_risk_last", True):
            kinds.sort(key=lambda k: {"low": 0, "med": 1, "high": 2}.get((INTENT_KINDS.get(k) or {}).get("risk") or "med", 1))

        intents: list[dict[str, Any]] = []

        def add(kind: str, args: dict[str, Any], reason: str) -> None:
            meta = INTENT_KINDS.get(kind) or {}
            tool = meta.get("tool") or kind
            h = _intent_hash(kind, args)
            intents.append({
                "id": str(uuid.uuid4())[:10],
                "kind": kind,
                "tool": tool,
                "args": args,
                "reason": reason,
                "worker": meta.get("worker") or "recon",
                "risk": meta.get("risk") or "med",
                "state": "queued",
                "hash": h,
                "retries": 0,
                "score": 0.0,
            })

        for kind in kinds:
            args = build_args_for_kind(kind, self.target, self.goal)
            reason = f"phase={phase.get('name') or phase.get('id')} ttype={ttype} keys={','.join(sorted(gkeys))}"
            add(kind, args, reason)

        return intents


    def plan_intents(self) -> list[dict[str, Any]]:
        phases = self.strategic_plan()
        planned: list[dict[str, Any]] = []
        max_n = int(self.scope.get("max_intents") or 24)
        for ph in phases:
            for it in self.tactical_intents_for_phase(ph):
                if len(planned) >= max_n:
                    break
                planned.append(it)
            if len(planned) >= max_n:
                break
        if not planned and "health" in (self.scope.get("allowed_kinds") or []):
            planned = self.tactical_intents_for_phase({"id": "p_fallback", "name": "fallback", "kinds": ["health"]})
        return planned[:max_n]

    def critic_coverage(self) -> dict[str, Any]:
        """Coverage map + gap analysis + suggested refill kinds."""
        covered = set()
        failed = set()
        scores: list[float] = []
        for it in self.queue:
            st = it.get("state")
            if st == "done":
                covered.add(it.get("kind"))
                try:
                    scores.append(float(it.get("score") or 0))
                except Exception:
                    pass
            elif st == "failed":
                failed.add(it.get("kind"))
        planned = set()
        for ph in self.exploration.get("phases") or []:
            for k in ph.get("kinds") or []:
                planned.add(k)
        if not planned:
            planned = set(self.scope.get("allowed_kinds") or INTENT_KINDS.keys())
        gaps = sorted(planned - covered - failed)
        ttype = classify_target(self.target)
        suggest = list(gaps)
        if ttype == "domain" and "osint_dns" not in covered:
            suggest.append("osint_dns")
        if ttype == "email" and "osint_email" not in covered:
            suggest.append("osint_email")
        avg = sum(scores) / len(scores) if scores else 0.0
        cov = {
            "covered": sorted(covered),
            "failed": sorted(failed),
            "gaps": gaps,
            "suggest_refill": sorted(set(suggest))[:12],
            "avg_score": round(avg, 3),
            "executed": self.executed_count,
            "target_type": ttype,
        }
        self.exploration["coverage"] = cov
        self._emit("critic", covered=len(covered), gaps=len(gaps), avg_score=avg)
        return cov

    def risk_summary(self) -> dict[str, Any]:
        """Aggregate operational risk from queue + findings for UI dashboards."""
        risk_counts = {"low": 0, "med": 0, "high": 0, "unknown": 0}
        for it in self.queue:
            r = (it.get("risk") or "unknown").lower()
            if r not in risk_counts:
                r = "unknown"
            risk_counts[r] = risk_counts.get(r, 0) + 1
        findings = list((self.exploration or {}).get("findings") or [])
        high_findings = 0
        for f in findings:
            if not isinstance(f, dict):
                continue
            sc = float(f.get("score") or 0)
            summary = str(f.get("summary") or "").lower()
            if sc >= 0.7 or any(w in summary for w in ("critical", "high", "cve", "vulnerab", "exposed")):
                high_findings += 1
        cov = (self.exploration or {}).get("coverage") or {}
        planned = len(cov.get("covered") or []) + len(cov.get("gaps") or []) + len(cov.get("failed") or [])
        covered_n = len(cov.get("covered") or [])
        coverage_pct = round(100.0 * covered_n / planned, 1) if planned else 0.0
        # overall posture
        if risk_counts.get("high", 0) >= 3 or high_findings >= 2:
            posture = "elevated"
        elif risk_counts.get("high", 0) or high_findings:
            posture = "watch"
        elif self.scope.get("dry_run"):
            posture = "dry-run"
        else:
            posture = "nominal"
        out = {
            "queue_risk": risk_counts,
            "high_findings": high_findings,
            "findings_total": len(findings),
            "coverage_pct": coverage_pct,
            "posture": posture,
            "dry_run": bool(self.scope.get("dry_run")),
            "executed": self.executed_count,
            "queue_len": len(self.queue),
        }
        self.exploration["risk_summary"] = out
        return out

    def timeline(self, limit: int = 40) -> list[dict[str, Any]]:
        """Recent history events for console timeline tab."""
        rows = []
        for h in (self.history or [])[-limit:]:
            if isinstance(h, dict):
                rows.append({
                    "ts": h.get("ts") or h.get("time") or "",
                    "event": h.get("event") or h.get("type") or "event",
                    "detail": {k: v for k, v in h.items() if k not in ("ts", "time", "event", "type")},
                })
            else:
                rows.append({"ts": "", "event": str(h), "detail": {}})
        return rows

    def seed_queue(self) -> int:
        planned = self.plan_intents()
        with self._lock:
            self.queue = list(planned)
            self.exploration["intents"] = list(planned)
            for it in planned:
                self.exploration["coverage"][it["kind"]] = "queued"
        self._emit("queue_seeded", count=len(planned), phases=len(self.exploration.get("phases") or []))
        return len(planned)

    def refill_queue(self) -> int:
        """Refill from remaining phases + critic gap suggestions."""
        max_i = int(self.scope.get("max_intents") or 24)
        if len([x for x in self.queue if x.get("state") == "queued"]) >= max_i:
            return 0
        existing_hashes = {x.get("hash") for x in self.queue}
        added = 0
        # from phases not fully done
        for ph in self.exploration.get("phases") or []:
            for it in self.tactical_intents_for_phase(ph):
                if it.get("hash") in existing_hashes:
                    continue
                if len(self.queue) >= max_i * 2:
                    break
                self.queue.append(it)
                existing_hashes.add(it.get("hash"))
                added += 1
        # critic suggestions
        cov = self.exploration.get("coverage") or self.critic_coverage()
        for kind in cov.get("suggest_refill") or []:
            if kind not in INTENT_KINDS:
                continue
            args = build_args_for_kind(kind, self.target, self.goal)
            h = _intent_hash(kind, args)
            if h in existing_hashes:
                continue
            meta = INTENT_KINDS[kind]
            self.queue.append({
                "id": str(uuid.uuid4())[:10],
                "kind": kind,
                "tool": meta.get("tool"),
                "args": args,
                "reason": "critic_gap",
                "worker": meta.get("worker"),
                "risk": meta.get("risk"),
                "state": "queued",
                "hash": h,
                "retries": 0,
                "score": 0.0,
            })
            existing_hashes.add(h)
            added += 1
        if added:
            self._emit("queue_refilled", added=added)
        return added


    def _approve(self, tool: str, args: dict[str, Any]) -> bool:
        if not self.scope.get("require_approval_each_tool", True):
            return False
        if self.approval_fn:
            try:
                return bool(self.approval_fn(tool, args))
            except Exception:
                return False
        return False

    def _store_evidence(self, intent: dict[str, Any], result: dict[str, Any]) -> str:
        eid = _sid()
        body = {
            "id": eid,
            "session_id": self.session_id,
            "intent_id": intent.get("id"),
            "tool": intent.get("tool"),
            "args": intent.get("args"),
            "ok": result.get("ok"),
            "summary": _summarize(result, 8000),
            "ts": _now(),
        }
        path = EVIDENCE / f"{self.session_id}_{eid}.json"
        try:
            path.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
        self.exploration.setdefault("evidence", []).append(eid)
        return eid

    def _update_graph(self, tool: str, result: dict[str, Any], evidence_id: str) -> None:
        """Populate asset graph from structured tool results."""
        if not isinstance(result, dict):
            return
        root = self.target or "session"
        rid = self._add_node("target", root)
        # generic extraction
        blob = json.dumps(result, ensure_ascii=False)[:8000]
        for m in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,}", blob):
            nid = self._add_node("email", m)
            self._add_edge(rid, nid, "mentions")
        for m in re.findall(r"(?:\\d{1,3}\\.){3}\\d{1,3}", blob):
            nid = self._add_node("ip", m)
            self._add_edge(rid, nid, "resolves")
        for m in re.findall(r"\\b(?:[a-z0-9-]+\\.)+[a-z]{2,}\\b", blob.lower()):
            if m in ("example.com", "www.w3.org"):
                continue
            nid = self._add_node("domain", m)
            self._add_edge(rid, nid, "related")
        # structured fields
        for key in ("domain", "email", "phone", "username", "ip", "host"):
            if result.get(key):
                nid = self._add_node(key, str(result.get(key)))
                self._add_edge(rid, nid, "has")
        if result.get("records"):
            nid = self._add_node("dns", str(result.get("domain") or root))
            self._add_edge(rid, nid, "dns")
        if evidence_id:
            eid = self._add_node("evidence", evidence_id)
            self._add_edge(rid, eid, "evidence")


    def _run_one(self, intent: dict[str, Any]) -> dict[str, Any]:
        tool = intent.get("tool") or ""
        args = dict(intent.get("args") or {})
        kind = intent.get("kind") or ""
        intent["state"] = "running"
        intent["started_at"] = _now()
        self._emit("intent_start", kind=kind, tool=tool, intent_id=intent.get("id"))
        t0 = time.time()
        try:
            if self.scope.get("dry_run"):
                result = {
                    "ok": True,
                    "dry_run": True,
                    "tool": tool,
                    "args": args,
                    "message": "simulated — no live tool execution",
                }
            else:
                if not self._approve(tool, args):
                    intent["state"] = "denied"
                    self._emit("intent_denied", tool=tool)
                    return {"ok": False, "error": "denied_by_operator", "tool": tool}
                # Prefer tool_manager then agent_tools
                result = None
                try:
                    from tool_manager import get_tool_manager
                    result = get_tool_manager().run(tool, args, gated=True, skip_approval=True)
                except Exception as e1:
                    try:
                        from agent_tools import execute_tool
                        result = execute_tool(tool, args)
                    except Exception as e2:
                        result = {"ok": False, "error": f"{e1}; {e2}"}
                if not isinstance(result, dict):
                    result = {"ok": True, "raw": result}
            elapsed = round(time.time() - t0, 3)
            result = dict(result)
            result["_elapsed_s"] = elapsed
            sc = score_result(kind, result)
            intent["score"] = sc
            intent["elapsed_s"] = elapsed
            evidence_id = self._store_evidence(intent, result)
            self._update_graph(tool, result, evidence_id)
            # findings
            if self.scope.get("score_findings", True) and result.get("ok") is not False and not result.get("dry_run"):
                finding = {
                    "id": str(uuid.uuid4())[:8],
                    "kind": kind,
                    "tool": tool,
                    "score": sc,
                    "status": "observed",
                    "summary": _summarize(result, 240),
                    "evidence_id": evidence_id,
                    "ts": _now(),
                }
                self.exploration.setdefault("findings", []).append(finding)
                self.exploration["findings_count"] = len(self.exploration["findings"])
            ok = result.get("ok", True) is not False
            intent["state"] = "done" if ok else "failed"
            intent["finished_at"] = _now()
            if ok:
                self.executed_count += 1
            elif self.scope.get("retry_failed") and int(intent.get("retries") or 0) < int(self.scope.get("max_retries") or 0):
                intent["retries"] = int(intent.get("retries") or 0) + 1
                intent["state"] = "queued"
                self.queue.append(dict(intent, state="queued"))
            self._emit(
                "intent_done",
                kind=kind,
                tool=tool,
                ok=ok,
                score=sc,
                elapsed=elapsed,
                summary=_summarize(result, 180),
            )
            # periodic critic
            every = int(self.scope.get("critic_every_n") or 0)
            if every and self.executed_count and self.executed_count % every == 0:
                self.critic_coverage()
            return result
        except Exception as e:
            intent["state"] = "failed"
            intent["finished_at"] = _now()
            self._emit("intent_error", kind=kind, error=str(e))
            return {"ok": False, "error": str(e)}


    def _worker_loop_batch(self, intents: list[dict[str, Any]]) -> None:
        """Run intents sequentially inside one worker thread (approval is modal-friendly)."""
        for intent in intents:
            if self.stop_flag.is_set():
                break
            if not self._wait_if_paused():
                break
            intent["state"] = "running"
            self.exploration["coverage"][intent.get("kind")] = "running"
            self._run_one(intent)
            time.sleep(max(0.05, float(self.scope.get("delay_between_intents_sec") or 0.15)))

    def _loop(self) -> None:
        self.status = "running"
        self._emit("run_started", dry_run=bool(self.scope.get("dry_run")))
        budget = int(self.scope.get("token_budget") or 0)
        max_workers = max(1, min(int(self.scope.get("max_workers") or 1), 3))
        try:
            while not self.stop_flag.is_set():
                if not self._wait_if_paused():
                    break
                if budget and self.executed_count >= budget:
                    self._emit("budget_exhausted", executed=self.executed_count)
                    break
                with self._lock:
                    if not self.queue:
                        batch = []
                    else:
                        # take up to max_workers items; group by worker type for reporting
                        batch = [self.queue.pop(0) for _ in range(min(max_workers, len(self.queue)))]
                if not batch:
                    if self.refill_queue() == 0:
                        self.critic_coverage()
                        break
                    continue
                # Even with max_workers>1, execute batch sequentially for safe UI approval.
                # Parallel only for dry_run.
                if self.scope.get("dry_run") and max_workers > 1:
                    with ThreadPoolExecutor(max_workers=max_workers) as ex:
                        futs = [ex.submit(self._run_one, it) for it in batch]
                        for _ in as_completed(futs):
                            pass
                else:
                    self._worker_loop_batch(batch)
            if self.stop_flag.is_set():
                self.status = "stopped"
            elif self.status != "paused":
                self.status = "done"
            self.critic_coverage()
            self._emit("run_finished", status=self.status, executed=self.executed_count)
        except Exception as e:
            self.status = "error"
            self._emit("run_error", error=str(e))
        finally:
            self._save()

    def start(self, *, confirm: bool = False, approval_fn=None, observe_fn=None, judge_fn=None) -> dict[str, Any]:
        if not confirm:
            self.status = "awaiting_start"
            self._emit("start_blocked_need_confirm")
            return {
                "ok": False,
                "error": "confirm=true required",
                "session_id": self.session_id,
                "queue_preview": self.queue[:12],
                "phases": self.exploration.get("phases"),
            }
        if not self.goal and not self.target:
            return {"ok": False, "error": "goal or target required"}
        if self._thread and self._thread.is_alive():
            return {"ok": False, "error": "already running", "session_id": self.session_id}
        if approval_fn is not None:
            self.approval_fn = approval_fn
        if observe_fn is not None:
            self.observe_fn = observe_fn
        if judge_fn is not None:
            self.judge_fn = judge_fn
        # optional preflight doctor/health
        try:
            from health_center import health_report
            hr = health_report()
            self.exploration["hints"].append("preflight health_ok=" + str(hr.get("ok")))
            self._emit("preflight_health", ok=hr.get("ok"))
        except Exception:
            pass
        self.stop_flag.clear()
        self.pause_flag.clear()
        if not self.queue:
            self.seed_queue()
        self._thread = threading.Thread(target=self._loop, daemon=True, name=f"artex-{self.session_id}")
        self._thread.start()
        return {
            "ok": True,
            "session_id": self.session_id,
            "status": "running",
            "queued": len(self.queue),
            "dry_run": bool(self.scope.get("dry_run")),
            "max_workers": self.scope.get("max_workers"),
        }

    def set_finding_status(self, finding_id: str, status: str) -> dict[str, Any]:
        allowed = {"observed", "needs_review", "operator_confirmed", "rejected"}
        if status not in allowed:
            return {"ok": False, "error": "bad status", "allowed": sorted(allowed)}
        for f in self.exploration.get("findings") or []:
            if f.get("id") == finding_id:
                f["status"] = status
                f["reviewed_at"] = _now()
                self._emit("finding_status", finding_id=finding_id, status=status)
                return {"ok": True, "finding": f}
        return {"ok": False, "error": "finding not found"}

    def export_report(self) -> dict[str, Any]:
        """Write JSON + Markdown + simple HTML executive report."""
        self.critic_coverage()
        snap = self.snapshot()
        sid = self.session_id
        REPORTS.mkdir(parents=True, exist_ok=True)
        jpath = REPORTS / f"{sid}.json"
        mpath = REPORTS / f"{sid}.md"
        hpath = REPORTS / f"{sid}.html"
        jpath.write_text(json.dumps(snap, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        cov = self.exploration.get("coverage") or {}
        findings = self.exploration.get("findings") or []
        lines = [
            f"# ARTEX Report — {sid}",
            "",
            f"- **Goal:** {self.goal}",
            f"- **Target:** {self.target}",
            f"- **Status:** {self.status}",
            f"- **Executed:** {self.executed_count}",
            f"- **Dry-run:** {self.scope.get('dry_run')}",
            f"- **Target type:** {classify_target(self.target)}",
            f"- **Coverage avg score:** {cov.get('avg_score')}",
            f"- **Gaps:** {', '.join(cov.get('gaps') or []) or '—'}",
            "",
            "## Phases",
        ]
        for ph in self.phase_summary():
            lines.append(f"- {ph.get('name')}: {ph.get('done')}/{ph.get('total')} — {ph.get('kinds')}")
        lines.append("")
        lines.append("## Findings")
        if not findings:
            lines.append("_No findings yet._")
        for f in findings:
            lines.append(f"- `{f.get('id')}` score={f.get('score')} · {f.get('kind')} · {f.get('summary')}")
        lines.append("")
        lines.append("## Queue summary")
        for it in self.queue[:40]:
            lines.append(
                f"- [{it.get('state')}] {it.get('kind')} → {it.get('tool')} "
                f"score={it.get('score')} t={it.get('elapsed_s')}s"
            )
        lines.append("")
        lines.append("## Asset graph")
        ag = self.asset_graph
        lines.append(f"nodes={len(ag.get('nodes') or [])} edges={len(ag.get('edges') or [])}")
        for n in (ag.get("nodes") or [])[:30]:
            lines.append(f"- [{n.get('type')}] {n.get('value')}")
        mpath.write_text("\n".join(lines), encoding="utf-8")
        # minimal HTML
        html = [
            "<!DOCTYPE html><html><head><meta charset='utf-8'><title>ARTEX %s</title>" % sid,
            "<style>body{font-family:system-ui;background:#0b1220;color:#e2e8f0;padding:24px}"
            "code,pre{background:#1e293b;padding:2px 6px;border-radius:6px}h1{color:#a3e635}"
            ".card{background:#151c2c;border-radius:12px;padding:16px;margin:12px 0}</style></head><body>",
            f"<h1>ARTEX Report</h1><div class='card'><b>{self.goal}</b><br>Target: {self.target}<br>"
            f"Status: {self.status} · Executed: {self.executed_count} · Dry-run: {self.scope.get('dry_run')}</div>",
            "<div class='card'><h2>Findings</h2><ul>",
        ]
        for f in findings[:40]:
            html.append(f"<li><code>{f.get('id')}</code> score={f.get('score')} — {f.get('summary')}</li>")
        if not findings:
            html.append("<li>No findings</li>")
        html.append("</ul></div><div class='card'><h2>Coverage</h2><pre>")
        html.append(json.dumps(cov, ensure_ascii=False, indent=2))
        html.append("</pre></div></body></html>")
        hpath.write_text("\n".join(html), encoding="utf-8")
        self._emit("report_exported", json=str(jpath), md=str(mpath), html=str(hpath))
        return {
            "ok": True,
            "session_id": sid,
            "path": str(jpath),
            "json_path": str(jpath),
            "md_path": str(mpath),
            "html_path": str(hpath),
            "findings_count": len(findings),
            "coverage": cov,
            "status": self.status,
        }


def list_templates() -> dict[str, Any]:
    return {"ok": True, "templates": {k: {"title": v["title"], "goal": v["goal"], "allowed_kinds": v["allowed_kinds"]} for k, v in TEMPLATES.items()}}


def create_session(goal: str, target: str = "", scope: dict | None = None, template: str | None = None) -> dict[str, Any]:
    sc = dict(scope or {})
    if template and template in TEMPLATES:
        tpl = TEMPLATES[template]
        sc.setdefault("allowed_kinds", tpl["allowed_kinds"])
        sc.setdefault("max_intents", tpl.get("max_intents", 16))
        sc["template"] = template
        if not goal:
            goal = tpl["goal"]
    s = ArtexSession(goal=goal, target=target, scope=sc)
    _SESS[s.session_id] = s
    s.seed_queue()
    return s.snapshot()


def get_session(session_id: str) -> Optional[ArtexSession]:
    if session_id in _SESS:
        return _SESS[session_id]
    path = SESSIONS / f"{session_id}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        s = ArtexSession(goal=data.get("goal") or "", target=data.get("target") or "", scope=data.get("scope"), session_id=session_id)
        s.asset_graph = data.get("asset_graph") or s.asset_graph
        s.exploration = data.get("exploration") or s.exploration
        s.queue = data.get("queue") or []
        s.history = data.get("history") or []
        s.status = data.get("status") or "created"
        s.executed_count = int(data.get("executed_count") or 0)
        _SESS[session_id] = s
        return s
    except Exception:
        return None


def merge_sessions(session_ids: list[str]) -> dict[str, Any]:
    """Merge graphs/findings from multiple sessions into a new session."""
    nodes, edges, findings, facts = [], [], [], []
    seen_n, seen_e = set(), set()
    goals = []
    for sid in session_ids or []:
        s = get_session(sid)
        if not s:
            continue
        goals.append(s.goal)
        for n in s.asset_graph.get("nodes") or []:
            if n.get("id") not in seen_n:
                seen_n.add(n["id"])
                nodes.append(n)
        for e in s.asset_graph.get("edges") or []:
            key = json.dumps(e, sort_keys=True)
            if key not in seen_e:
                seen_e.add(key)
                edges.append(e)
        findings.extend(s.exploration.get("findings") or [])
        facts.extend(s.exploration.get("facts") or [])
    merged = create_session(goal=" | ".join(g for g in goals if g) or "merged", target="")
    s = get_session(merged["session_id"])
    if not s:
        return {"ok": False, "error": "merge failed"}
    s.asset_graph = {"nodes": nodes, "edges": edges}
    s.exploration["findings"] = findings
    s.exploration["facts"] = facts
    s.exploration["hints"].append(f"merged from {session_ids}")
    s.status = "merged"
    s._save()
    return s.snapshot()


def start_session(session_id: str, confirm: bool = False) -> dict[str, Any]:
    s = get_session(session_id)
    if not s:
        return {"ok": False, "error": "session not found"}

    def _approval(tool: str, args: dict) -> bool:
        return (ROOT / "profiles" / "artex_auto_approve.flag").is_file()

    return s.start(confirm=confirm, approval_fn=s.approval_fn or _approval, observe_fn=s.observe_fn)


def stop_session(session_id: str) -> dict[str, Any]:
    s = get_session(session_id)
    return s.request_stop() if s else {"ok": False, "error": "session not found"}


def pause_session(session_id: str) -> dict[str, Any]:
    s = get_session(session_id)
    return s.pause() if s else {"ok": False, "error": "session not found"}


def resume_session(session_id: str, confirm: bool = False) -> dict[str, Any]:
    s = get_session(session_id)
    return s.resume(confirm=confirm) if s else {"ok": False, "error": "session not found"}


def kill_all() -> dict[str, Any]:
    """Global kill switch for all in-memory sessions."""
    stopped = []
    for sid, s in list(_SESS.items()):
        try:
            s.request_stop()
            stopped.append(sid)
        except Exception:
            pass
    return {"ok": True, "stopped": stopped}


def session_status(session_id: str) -> dict[str, Any]:
    s = get_session(session_id)
    return s.snapshot() if s else {"ok": False, "error": "session not found"}


def list_sessions() -> dict[str, Any]:
    items = []
    for p in sorted(SESSIONS.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:50]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            items.append({
                "session_id": d.get("session_id"),
                "goal": d.get("goal"),
                "target": d.get("target"),
                "status": d.get("status"),
                "executed_count": d.get("executed_count"),
                "updated": d.get("updated"),
            })
        except Exception:
            continue
    return {"ok": True, "sessions": items}


def export_session_report(session_id: str) -> dict[str, Any]:
    s = get_session(session_id)
    return s.export_report() if s else {"ok": False, "error": "session not found"}


def set_finding_status(session_id: str, finding_id: str, status: str) -> dict[str, Any]:
    s = get_session(session_id)
    return s.set_finding_status(finding_id, status) if s else {"ok": False, "error": "session not found"}


def intent_catalog() -> dict[str, Any]:
    return {
        "ok": True,
        "kinds": {k: {"label": v["label"], "tool": v["tool"], "worker": v.get("worker"), "risk": v.get("risk")} for k, v in INTENT_KINDS.items()},
        "templates": {k: v["title"] for k, v in TEMPLATES.items()},
        "default_scope": DEFAULT_SCOPE,
        "features": [
            "strategic_tactical_critic_planner",
            "relational_asset_graph",
            "evidence_store",
            "finding_review_states",
            "multi_worker_batch",
            "dry_run",
            "templates",
            "html_md_json_reports",
            "merge_sessions",
            "kill_all",
            "preflight_health",
        ],
        "safety": {
            "confirm_required_to_start": True,
            "approval_each_tool": True,
            "operator_can_stop": True,
            "whitelist_via_tool_gate": True,
        },
    }


def update_scope(session_id: str, scope: dict[str, Any]) -> dict[str, Any]:
    s = get_session(session_id)
    if not s:
        return {"ok": False, "error": "session not found"}
    if s.status == "running":
        return {"ok": False, "error": "pause/stop before scope change"}
    for k, v in (scope or {}).items():
        s.scope[k] = v
    s._emit("scope_updated", scope=s.scope)
    s.seed_queue()
    return s.snapshot()


def set_dry_run(session_id: str, enabled: bool = True) -> dict[str, Any]:
    return update_scope(session_id, {"dry_run": bool(enabled)})
