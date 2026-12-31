# -*- coding: utf-8 -*-
"""Precise, human-readable OSINT report formatting (FA + structured)."""
from __future__ import annotations

import json
from typing import Any


def _s(v: Any, n: int = 200) -> str:
    if v is None:
        return "—"
    if isinstance(v, (list, tuple)):
        if not v:
            return "—"
        return ", ".join(_s(x, 80) for x in v[:12])
    if isinstance(v, dict):
        return json.dumps(v, ensure_ascii=False, default=str)[:n]
    t = str(v).strip()
    return t if t else "—"


def _rdap_summary(rdap: dict[str, Any] | None) -> list[str]:
    lines = []
    if not isinstance(rdap, dict):
        return lines
    sm = rdap.get("summary") if isinstance(rdap.get("summary"), dict) else {}
    raw = rdap.get("data") if isinstance(rdap.get("data"), dict) else {}
    # merge useful fields
    name = sm.get("ldhName") or sm.get("handle") or raw.get("ldhName") or rdap.get("target")
    if name:
        lines.append(f"نام: {name}")
    status = sm.get("status") or raw.get("status")
    if status:
        lines.append(f"وضعیت: {_s(status, 120)}")
    # entities / registrar
    ents = raw.get("entities") or []
    roles = []
    for ent in ents if isinstance(ents, list) else []:
        if not isinstance(ent, dict):
            continue
        role = ",".join(ent.get("roles") or [])
        vcard = ent.get("vcardArray")
        fn = ""
        if isinstance(vcard, list) and len(vcard) > 1:
            for item in vcard[1]:
                if isinstance(item, list) and item and item[0] == "fn":
                    fn = item[-1]
        if role or fn:
            roles.append(f"{role or 'entity'}: {fn or ent.get('handle') or ''}")
    if roles:
        lines.append("نهادها: " + " | ".join(roles[:6]))
    events = raw.get("events") or sm.get("events") or []
    for ev in events if isinstance(events, list) else []:
        if isinstance(ev, dict) and ev.get("eventAction") and ev.get("eventDate"):
            lines.append(f"{ev['eventAction']}: {str(ev['eventDate'])[:19]}")
    if rdap.get("source"):
        lines.append(f"منبع: {rdap.get('source')}")
    return lines


def format_osint_result(res: dict, *, include_json: bool = True, json_limit: int = 12000) -> str:
    """Main UI formatter — accurate FA report first, optional compact JSON."""
    if not isinstance(res, dict):
        return str(res)

    lines: list[str] = []
    lines.append("════════════════════════════")
    lines.append("  گزارش OSINT")
    lines.append("════════════════════════════")

    if res.get("error") and not res.get("ok"):
        lines.append(f"✗ خطا: {res.get('error')}")
    if res.get("summary_fa"):
        lines.append("")
        lines.append("▸ خلاصه")
        lines.append(str(res["summary_fa"]))
    if res.get("hint_fa"):
        lines.append(f"راهنما: {res['hint_fa']}")

    # dossier
    if isinstance(res.get("modules"), dict):
        lines.append("")
        lines.append(f"هدف: {res.get('target') or '—'}   |   نوع: {res.get('type') or '—'}")
        if res.get("generated_at"):
            lines.append(f"زمان: {res.get('generated_at')}")
        lines.append("")
        for name, mod in res["modules"].items():
            lines.append(f"── {name.upper()} ──")
            if not isinstance(mod, dict):
                lines.append(_s(mod, 300))
                lines.append("")
                continue
            if mod.get("ok") is False:
                lines.append(f"✗ {mod.get('error') or 'ناموفق'}")
                lines.append("")
                continue
            if mod.get("summary_fa"):
                lines.append(mod["summary_fa"])
            # typed detail
            if "records" in mod:
                rec = mod.get("records") or {}
                for k in ("A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"):
                    v = rec.get(k)
                    if isinstance(v, list) and v:
                        lines.append(f"  {k}: {_s(v, 300)}")
                    elif isinstance(v, str) and v and not v.startswith("("):
                        lines.append(f"  {k}: {v}")
            if name in ("whois", "rdap") or mod.get("rdap") or mod.get("whois_text"):
                rd = mod.get("rdap") if isinstance(mod.get("rdap"), dict) else mod
                for ln in _rdap_summary(rd):
                    lines.append(f"  {ln}")
                wt = mod.get("whois_text")
                if isinstance(wt, str) and wt.strip():
                    # key lines only
                    for key in ("Registrar:", "Creation Date:", "Updated Date:", "Registry Expiry", "Name Server:", "Registrant", "Org:"):
                        for line in wt.splitlines():
                            if key.lower() in line.lower():
                                lines.append(f"  {line.strip()[:160]}")
            if mod.get("email"):
                lines.append(f"  ایمیل: {mod.get('email')}")
                lines.append(f"  دامنه: {mod.get('domain')}  |  ارائه‌دهنده: {mod.get('provider_guess') or '—'}")
                lines.append(f"  Gravatar: {'بله' if (mod.get('gravatar') or {}).get('exists') else 'خیر'}")
                lines.append(f"  MX: {'بله' if mod.get('has_mx_guess') else 'نامشخص/خیر'}")
            if mod.get("digits") or name == "phone":
                lines.append(f"  E.164: {mod.get('possible_e164') or '—'}")
                lines.append(f"  کشور: {mod.get('region_guess') or mod.get('country_guess') or '—'}")
                lines.append(f"  اپراتور (حدس): {mod.get('operator_guess') or '—'}")
            if name == "http" or mod.get("status"):
                if mod.get("url"):
                    lines.append(f"  URL: {mod.get('url')}")
                if mod.get("status") is not None:
                    lines.append(f"  HTTP: {mod.get('status')}")
                if mod.get("title"):
                    lines.append(f"  Title: {mod.get('title')}")
                sh = mod.get("security_headers") or {}
                if isinstance(sh, dict) and sh:
                    lines.append(f"  Security-Headers: {_s(list(sh.keys()), 120)}")
            if name == "ssl" or mod.get("subject"):
                lines.append(f"  TLS: {mod.get('tls') or '—'}")
                lines.append(f"  Subject: {_s(mod.get('subject'), 160)}")
                lines.append(f"  Issuer: {_s(mod.get('issuer'), 160)}")
            if mod.get("hostname"):
                lines.append(f"  Hostname: {mod.get('hostname')}")
            lines.append("")

    # single-tool DNS
    if "records" in res and not res.get("modules"):
        lines.append("")
        lines.append(f"دامنه: {res.get('domain') or '—'}")
        rec = res.get("records") or {}
        for k in ("A", "AAAA", "MX", "NS", "TXT", "CNAME", "SOA"):
            v = rec.get(k)
            if isinstance(v, list) and v:
                lines.append(f"{k}: {_s(v, 400)}")

    if res.get("risk_flags") is not None and res.get("email"):
        lines.append("")
        lines.append(f"MX ({len(res.get('mx') or [])}): {_s(res.get('mx'), 250)}")
        if res.get("spf"):
            lines.append(f"SPF: {_s(res.get('spf'), 200)}")
        if res.get("dmarc"):
            lines.append(f"DMARC: {_s(res.get('dmarc'), 200)}")
        if res.get("dkim_selectors"):
            lines.append(f"DKIM selectors: {[d.get('selector') for d in res.get('dkim_selectors') or []]}")
        if res.get("risk_flags"):
            risk_str = ", ".join(res.get("risk_flags") or [])
            lines.append(f"پرچم ریسک: {risk_str}")
    if res.get("received_hops"):
        lines.append("")
        lines.append(f"مسیر Received ({len(res['received_hops'])} hop):")
        for h in res["received_hops"][:12]:
            lines.append(f"  [{h.get('index')}] {str(h.get('line') or '')[:200]}")
        if res.get("relay_ips"):
            lines.append(f"IPهای رله: {_s(res.get('relay_ips'), 200)}")

    # email single
    if res.get("email") and not res.get("modules"):
        lines.append("")
        lines.append(f"ایمیل: {res.get('email')}")
        lines.append(f"Local: {res.get('local')}  Domain: {res.get('domain')}")
        lines.append(f"ارائه‌دهنده: {res.get('provider_guess') or '—'}")
        if res.get("disposable_guess"):
            lines.append("⚠ دامنه مشکوک به ایمیل موقت")
        if res.get("role_account"):
            lines.append("آدرس نقش (admin/info/…)")
        g = res.get("gravatar") or {}
        lines.append(f"Gravatar: {'دارد' if g.get('exists') else 'ندارد'}")
        dns = res.get("dns") or {}
        if isinstance(dns, dict) and dns.get("records"):
            rec = dns["records"]
            if rec.get("A"):
                lines.append(f"DNS A: {_s(rec.get('A'), 200)}")
            if isinstance(rec.get("MX"), list) and rec.get("MX"):
                lines.append(f"MX: {_s(rec.get('MX'), 200)}")

    # search hits
    results = res.get("results")
    if isinstance(results, list) and results:
        lines.append("")
        lines.append(f"نتایج جستجو ({len(results)}):")
        for i, it in enumerate(results[:15], 1):
            if isinstance(it, dict):
                title = it.get("title") or it.get("name") or ""
                url = it.get("url") or it.get("link") or ""
                snip = it.get("snippet") or it.get("description") or ""
                lines.append(f"  {i}. {title}")
                if url:
                    lines.append(f"     {url}")
                if snip:
                    lines.append(f"     {str(snip)[:180]}")
            else:
                lines.append(f"  {i}. {it}")

    # social footprint categories
    if isinstance(res.get("by_category"), dict) and res.get("by_category"):
        lines.append("")
        lines.append("دسته‌بندی حضور:")
        for cat, plats in res["by_category"].items():
            plats_str = ", ".join(plats)
            lines.append(f"  {cat}: {plats_str}")
    if isinstance(res.get("graph"), dict) and res["graph"].get("edges"):
        lines.append(f"یال‌های گراف: {len(res['graph'].get('edges') or [])} | گره‌ها: {len(res['graph'].get('nodes') or [])}")
    if isinstance(res.get("profile"), dict):
        lines.append("")
        lines.append("پروفایل:")
        for k, v in list(res["profile"].items())[:14]:
            if v is not None and v != "":
                lines.append(f"  {k}: {v}")
    if isinstance(res.get("repos"), list) and res["repos"]:
        lines.append("ریپوها:")
        for r in res["repos"][:8]:
            if isinstance(r, dict):
                lines.append(f"  • {r.get('name')} ★{r.get('stars')} {r.get('language') or ''}")

    # username
    if res.get("username") and (res.get("found") is not None or res.get("found_count") is not None):
        lines.append("")
        lines.append(f"یوزرنیم: {res.get('username')}")
        found = res.get("found") or []
        lines.append(f"یافت‌شده: {res.get('found_count', len(found))}")
        for it in found[:20]:
            if isinstance(it, dict):
                lines.append(f"  ✓ {it.get('platform') or it.get('site')}: {it.get('url')}")
            else:
                lines.append(f"  ✓ {it}")
        nf = res.get("not_found") or []
        if nf:
            lines.append(f"یافت‌نشده (نمونه): {_s([x.get('platform', x) if isinstance(x, dict) else x for x in nf[:8]], 200)}")

    # meta
    meta = res.get("_meta")
    if isinstance(meta, dict) and meta.get("seconds") is not None:
        lines.append("")
        lines.append(f"زمان اجرا: {meta.get('seconds')}s | ابزار: {meta.get('tool') or '—'}")

    text = "\n".join(lines).rstrip() + "\n"
    if include_json:
        # compact: drop huge nested raw if present
        slim = dict(res)
        if isinstance(slim.get("modules"), dict):
            slim_mods = {}
            for k, v in slim["modules"].items():
                if isinstance(v, dict):
                    vv = {kk: vv for kk, vv in v.items() if kk not in ("raw", "body", "body_preview") and not (kk == "whois_text" and isinstance(vv, str) and len(vv) > 500)}
                    if isinstance(v.get("whois_text"), str) and len(v["whois_text"]) > 500:
                        vv["whois_text_preview"] = v["whois_text"][:500] + "…"
                    slim_mods[k] = vv
                else:
                    slim_mods[k] = v
            slim["modules"] = slim_mods
        body = json.dumps(slim, ensure_ascii=False, indent=2, default=str)
        if len(body) > json_limit:
            body = body[:json_limit] + "\n… (truncated)"
        text += "\n── JSON فشرده ──\n" + body + "\n"
    return text
