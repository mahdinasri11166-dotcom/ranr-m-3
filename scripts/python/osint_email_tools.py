# -*- coding: utf-8 -*-
"""
Email OSINT / analysis tools (infrastructure & public signals).

What this does:
  - Validate format, provider, disposable/role heuristics
  - MX / SPF / DMARC / DKIM selectors via DNS
  - Gravatar presence
  - Domain registration (RDAP) for the mail domain
  - Parse raw email headers (Received path) for forensics you already have

What this does NOT do:
  - Secret open-tracking of third-party mailboxes
  - Unauthorized mailbox access / interception
  - Commercial breach-dump lookup without your own API key
"""
from __future__ import annotations

import hashlib
import re
import socket
from typing import Any
from urllib.parse import quote
from urllib.request import Request, urlopen

UA = "Elf-Ranr-EmailOSINT/1.0"
TIMEOUT = 12

PROVIDERS = {
    "gmail.com": "Google Gmail",
    "googlemail.com": "Google Gmail",
    "yahoo.com": "Yahoo",
    "yahoo.fr": "Yahoo",
    "outlook.com": "Microsoft Outlook",
    "hotmail.com": "Microsoft Hotmail",
    "live.com": "Microsoft Live",
    "msn.com": "Microsoft",
    "icloud.com": "Apple iCloud",
    "me.com": "Apple",
    "mac.com": "Apple",
    "proton.me": "Proton Mail",
    "protonmail.com": "Proton Mail",
    "yandex.ru": "Yandex",
    "yandex.com": "Yandex",
    "mail.ru": "Mail.ru",
    "aol.com": "AOL",
    "zoho.com": "Zoho",
    "gmx.com": "GMX",
    "gmx.de": "GMX",
    "fastmail.com": "Fastmail",
    "tutanota.com": "Tutanota",
    "tuta.com": "Tutanota",
}

DISPOSABLE = {
    "mailinator.com", "guerrillamail.com", "tempmail.com", "10minutemail.com",
    "trashmail.com", "yopmail.com", "temp-mail.org", "sharklasers.com",
    "getnada.com", "maildrop.cc", "discard.email", "mailnesia.com",
}

ROLE_LOCALS = {
    "admin", "info", "support", "sales", "contact", "noreply", "no-reply",
    "postmaster", "abuse", "webmaster", "security", "help", "office", "hr",
}


def _http_status(url: str, timeout: int = TIMEOUT) -> int:
    try:
        req = Request(url, headers={"User-Agent": UA}, method="HEAD")
        with urlopen(req, timeout=timeout) as r:
            return int(getattr(r, "status", None) or r.getcode() or 0)
    except Exception as e:
        return int(getattr(e, "code", 0) or 0)


def _doh_records(domain: str, rtype: str) -> list[str]:
    """DNS-over-HTTPS (Cloudflare) — works without dig/dnspython."""
    import json as _json
    url = f"https://cloudflare-dns.com/dns-query?name={quote(domain)}&type={quote(rtype)}"
    try:
        req = Request(url, headers={"User-Agent": UA, "Accept": "application/dns-json"})
        with urlopen(req, timeout=TIMEOUT) as resp:
            data = _json.loads(resp.read(200_000).decode("utf-8", errors="replace"))
        out = []
        for ans in data.get("Answer") or []:
            d = str(ans.get("data") or "").strip().strip('"')
            if d:
                out.append(d)
        return out
    except Exception:
        return []


def _dns_txt_mx(domain: str) -> dict[str, Any]:
    out: dict[str, Any] = {"MX": [], "TXT": [], "NS": []}
    try:
        import dns.resolver  # type: ignore
        for rtype in ("MX", "TXT", "NS"):
            try:
                ans = dns.resolver.resolve(domain, rtype)
                out[rtype] = [str(r).strip() for r in ans]
            except Exception:
                out[rtype] = []
        if any(out.values()):
            return out
    except Exception:
        pass
    import shutil, subprocess
    dig = shutil.which("dig")
    if dig:
        for rtype in ("MX", "TXT", "NS"):
            try:
                p = subprocess.run([dig, "+short", domain, rtype], capture_output=True, text=True, timeout=10)
                lines = [ln.strip().strip('"') for ln in (p.stdout or "").splitlines() if ln.strip()]
                out[rtype] = lines
            except Exception:
                pass
    # DoH fill empty
    for rtype in ("MX", "TXT", "NS"):
        if not out.get(rtype):
            out[rtype] = _doh_records(domain, rtype)
    return out


def _parse_spf_dmarc(txts: list[str]) -> dict[str, Any]:
    spf = [t for t in txts if t.lower().startswith("v=spf1")]
    dmarc = []
    return {"spf": spf, "spf_present": bool(spf)}


def osint_email_analyze(email: str) -> dict[str, Any]:
    """Full public email analysis (format + DNS + provider + gravatar + domain)."""
    email = (email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return {"ok": False, "error": "invalid email", "summary_fa": "فرمت ایمیل نامعتبر است."}
    local, domain = email.split("@", 1)

    provider = PROVIDERS.get(domain)
    disposable = domain in DISPOSABLE
    role = local in ROLE_LOCALS or local.startswith("noreply") or local.startswith("no-reply")

    dns = _dns_txt_mx(domain)
    mx = dns.get("MX") or []
    txts = dns.get("TXT") or []
    spf = [t for t in txts if isinstance(t, str) and t.lower().startswith("v=spf1")]
    # DMARC on _dmarc.domain
    dmarc_txt = _dns_txt_mx(f"_dmarc.{domain}").get("TXT") or []
    dmarc = [t for t in dmarc_txt if isinstance(t, str) and "dmarc" in t.lower()]

    # common DKIM selectors presence (selector._domainkey)
    dkim_selectors = []
    for sel in ("default", "google", "selector1", "selector2", "k1", "s1", "s2", "fm1", "proton"):
        rec = _dns_txt_mx(f"{sel}._domainkey.{domain}").get("TXT") or []
        if rec:
            dkim_selectors.append({"selector": sel, "records": rec[:2]})

    # A records for domain
    a_recs = []
    try:
        a_recs = sorted({ai[4][0] for ai in socket.getaddrinfo(domain, None, socket.AF_INET)})
    except Exception:
        pass

    ghash = hashlib.md5(email.encode("utf-8")).hexdigest()
    gravatar_url = f"https://www.gravatar.com/avatar/{ghash}?d=404"
    gravatar_exists = _http_status(gravatar_url) == 200

    # domain RDAP (optional)
    rdap_summary = None
    try:
        from osint_plus import osint_rdap
        rd = osint_rdap(domain)
        if rd.get("ok"):
            rdap_summary = rd.get("summary") or rd.get("summary_fa")
    except Exception:
        pass

    risk = []
    if disposable:
        risk.append("disposable_domain")
    if not mx:
        risk.append("no_mx")
    if not spf:
        risk.append("no_spf")
    if not dmarc:
        risk.append("no_dmarc")
    if role:
        risk.append("role_account")

    parts = [
        f"ایمیل: {email}",
        f"دامنه: {domain}",
        f"ارائه‌دهنده: {provider or 'اختصاصی/سازمانی'}",
    ]
    if disposable:
        parts.append("⚠ ایمیل موقت")
    if role:
        parts.append("آدرس نقش")
    parts.append(f"MX: {len(mx)} رکورد")
    parts.append(f"SPF: {'بله' if spf else 'خیر'}")
    parts.append(f"DMARC: {'بله' if dmarc else 'خیر'}")
    parts.append(f"DKIM selectors: {len(dkim_selectors)}")
    parts.append(f"Gravatar: {'دارد' if gravatar_exists else 'ندارد'}")
    if risk:
        parts.append("ریسک: " + ", ".join(risk))

    return {
        "ok": True,
        "email": email,
        "local": local,
        "domain": domain,
        "provider_guess": provider,
        "disposable": disposable,
        "role_account": role,
        "mx": mx[:10],
        "spf": spf[:5],
        "dmarc": dmarc[:5],
        "dkim_selectors": dkim_selectors,
        "ns": (dns.get("NS") or [])[:8],
        "a_records": a_recs[:8],
        "gravatar": {"url": gravatar_url, "exists": gravatar_exists, "hash": ghash},
        "domain_rdap": rdap_summary,
        "risk_flags": risk,
        "summary_fa": " | ".join(parts),
        "hint_fa": "تحلیل زیرساخت ایمیل و سیگنال‌های عمومی است؛ دسترسی به صندوق پستی دیگران انجام نمی‌شود.",
    }


def osint_email_headers(raw_headers: str) -> dict[str, Any]:
    """Parse raw email headers (paste from client) — Received path & auth results."""
    raw = (raw_headers or "").strip()
    if not raw or len(raw) < 20:
        return {"ok": False, "error": "paste full headers text", "summary_fa": "متن هدر ایمیل را بچسبانید."}

    # unfold headers
    unfolded = re.sub(r"\r\n[ \t]+", " ", raw.replace("\r\n", "\n"))
    headers: dict[str, list[str]] = {}
    for line in unfolded.split("\n"):
        if ":" in line and not line.startswith((" ", "\t")):
            k, v = line.split(":", 1)
            headers.setdefault(k.strip().lower(), []).append(v.strip())

    received = headers.get("received") or []
    hops = []
    for i, r in enumerate(received):
        hops.append({"index": i, "line": r[:300]})

    auth = headers.get("authentication-results") or headers.get("arc-authentication-results") or []
    spf_h = headers.get("received-spf") or []
    dkim = headers.get("dkim-signature") or []
    from_h = (headers.get("from") or [""])[0]
    to_h = (headers.get("to") or [""])[0]
    subject = (headers.get("subject") or [""])[0]
    msg_id = (headers.get("message-id") or [""])[0]
    date = (headers.get("date") or [""])[0]
    return_path = (headers.get("return-path") or [""])[0]
    x_mailer = (headers.get("x-mailer") or headers.get("user-agent") or [""])[0]

    # extract IPs from Received
    ips = []
    for r in received:
        for m in re.finditer(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", r):
            ip = m.group(1)
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)

    summary_fa = (
        f"From: {from_h[:60]} | To: {to_h[:40]} | hops={len(hops)} | "
        f"Auth-results={len(auth)} DKIM-sig={len(dkim)} | IPs={len(ips)}"
    )
    return {
        "ok": True,
        "from": from_h,
        "to": to_h,
        "subject": subject,
        "date": date,
        "message_id": msg_id,
        "return_path": return_path,
        "x_mailer": x_mailer,
        "received_hops": hops[:20],
        "authentication_results": auth[:5],
        "received_spf": spf_h[:3],
        "dkim_signatures": len(dkim),
        "relay_ips": ips[:20],
        "summary_fa": summary_fa,
        "hint_fa": "مسیر Received از هدرهای خودتان استخراج شده؛ برای هر IP می‌توانید IP Geo بزنید.",
    }


def osint_email_domain(domain_or_email: str) -> dict[str, Any]:
    """Analyze mail domain only (MX/SPF/DMARC) — accepts email or domain."""
    t = (domain_or_email or "").strip().lower()
    if "@" in t:
        t = t.split("@", 1)[-1]
    t = t.strip(".")
    if not t or "." not in t:
        return {"ok": False, "error": "domain required"}
    dns = _dns_txt_mx(t)
    dmarc = _dns_txt_mx(f"_dmarc.{t}").get("TXT") or []
    spf = [x for x in (dns.get("TXT") or []) if str(x).lower().startswith("v=spf1")]
    dmarc_ok = [x for x in dmarc if "dmarc" in str(x).lower()]
    summary_fa = (
        f"دامنه میل: {t} | MX={len(dns.get('MX') or [])} | "
        f"SPF={'بله' if spf else 'خیر'} | DMARC={'بله' if dmarc_ok else 'خیر'}"
    )
    return {
        "ok": True,
        "domain": t,
        "mx": (dns.get("MX") or [])[:15],
        "spf": spf[:5],
        "dmarc": dmarc_ok[:5],
        "ns": (dns.get("NS") or [])[:10],
        "summary_fa": summary_fa,
    }


EMAIL_OSINT_TOOLS = {
    "osint_email_analyze": osint_email_analyze,
    "osint_email_headers": osint_email_headers,
    "osint_email_domain": osint_email_domain,
    # aliases
    "osint_email_trace": osint_email_analyze,
}
