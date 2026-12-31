# -*- coding: utf-8 -*-
"""One-shot structured OSINT report: DNS + WHOIS + SSL + crt.sh + HTTP + Mermaid."""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from config_loader import ROOT


def _safe_call(fn: Callable, **kw) -> dict[str, Any]:
    try:
        r = fn(**kw)
        return r if isinstance(r, dict) else {"ok": True, "data": r}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _host_from_target(target: str) -> str:
    t = (target or "").strip()
    t = re.sub(r"^https?://", "", t, flags=re.I)
    t = t.split("/")[0].split(":")[0]
    return t


def build_unified_osint_report(target: str) -> dict[str, Any]:
    """Collect public-source OSINT into one structured report + markdown + mermaid."""
    host = _host_from_target(target)
    if not host:
        return {"ok": False, "error": "target required"}

    sections: dict[str, Any] = {}
    t0 = time.time()

    # Import tools lazily
    try:
        from osint_plus import (
            osint_dns_all, osint_whois_text, osint_ssl_cert, osint_http_probe, osint_robots,
        )
    except Exception as e:
        osint_dns_all = osint_whois_text = osint_ssl_cert = osint_http_probe = osint_robots = None
        sections["import_plus"] = str(e)

    try:
        from osint_advanced import osint_crtsh
    except Exception:
        osint_crtsh = None

    if osint_dns_all:
        sections["dns"] = _safe_call(osint_dns_all, domain=host)
    if osint_whois_text:
        sections["whois"] = _safe_call(osint_whois_text, domain=host)
    if osint_ssl_cert:
        sections["ssl"] = _safe_call(osint_ssl_cert, host=host, port=443)
    if osint_crtsh:
        sections["crtsh"] = _safe_call(osint_crtsh, domain=host)
    if osint_http_probe:
        url = target if target.startswith("http") else f"https://{host}"
        sections["http"] = _safe_call(osint_http_probe, url=url)
    if osint_robots:
        sections["robots"] = _safe_call(osint_robots, domain=host)

    # mermaid relation sketch
    subs = []
    crt = sections.get("crtsh") or {}
    for key in ("subdomains", "hosts", "names", "results"):
        val = crt.get(key)
        if isinstance(val, list):
            subs = [str(x) for x in val[:12]]
            break
    mermaid_lines = ["graph LR", f'  T["{host}"]']
    for i, s in enumerate(subs[:10]):
        node = re.sub(r"[^a-zA-Z0-9]", "_", s)[:24] or f"s{i}"
        mermaid_lines.append(f'  T --> {node}["{s[:40]}"]')
    if sections.get("ssl", {}).get("ok"):
        mermaid_lines.append('  T --> SSL["TLS cert"]')
    if sections.get("dns", {}).get("ok"):
        mermaid_lines.append('  T --> DNS["DNS records"]')
    mermaid = "\n".join(mermaid_lines)

    # Persian summary bullets
    summary = [f"هدف: {host}", f"زمان: {datetime.now().isoformat(timespec='seconds')}"]
    for name, ok_label in (
        ("dns", "DNS"),
        ("whois", "WHOIS"),
        ("ssl", "SSL"),
        ("crtsh", "crt.sh"),
        ("http", "HTTP"),
        ("robots", "robots.txt"),
    ):
        sec = sections.get(name) or {}
        if not sec:
            summary.append(f"· {ok_label}: اجرا نشد")
        elif sec.get("ok"):
            summary.append(f"✓ {ok_label}: موفق")
        else:
            summary.append(f"· {ok_label}: {str(sec.get('error') or 'ناموفق')[:80]}")

    md_parts = [
        f"# گزارش OSINT — {host}",
        "",
        "## خلاصه",
        *[f"- {x}" for x in summary],
        "",
        "## نمودار روابط (Mermaid)",
        "```mermaid",
        mermaid,
        "```",
        "",
        "## جزئیات JSON",
        "```json",
        json.dumps(sections, ensure_ascii=False, indent=2)[:60000],
        "```",
        "",
    ]
    md = "\n".join(md_parts)

    out_dir = ROOT / "workspace" / "osint"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe = re.sub(r"[^\w.-]+", "_", host)[:80]
    md_path = out_dir / f"{safe}_{stamp}.md"
    js_path = out_dir / f"{safe}_{stamp}.json"
    md_path.write_text(md, encoding="utf-8")
    payload = {
        "ok": True,
        "target": host,
        "seconds": round(time.time() - t0, 2),
        "summary": summary,
        "mermaid": mermaid,
        "sections": sections,
        "saved_md": str(md_path),
        "saved_json": str(js_path),
    }
    js_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    try:
        from session_context import record_event
        record_event("osint_unified", target=host, tool="osint_unified_report", summary="; ".join(summary[:4]))
    except Exception:
        pass
    try:
        from learn_local import learn_success
        learn_success("osint_unified", target=host, summary="; ".join(summary[:4]), data={"sections": list(sections.keys())})
    except Exception:
        pass

    return payload
