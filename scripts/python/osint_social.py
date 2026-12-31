# -*- coding: utf-8 -*-
"""
Social network OSINT — public presence & footprint analysis.
Passive checks only (HTTP HEAD/GET public pages + public APIs).
"""
from __future__ import annotations

import concurrent.futures
import json
import re
import time
from typing import Any
from urllib.parse import quote
from urllib.request import Request, urlopen

UA = "Elf-Ranr-SocialOSINT/1.0 (+research; public profiles)"
TIMEOUT = 10

# platform -> (url template, soft-404 substrings, category)
PLATFORMS: dict[str, tuple[str, list[str], str]] = {
    "github": ("https://github.com/{u}", ["not found", "404"], "dev"),
    "gitlab": ("https://gitlab.com/{u}", ["not found", "404"], "dev"),
    "bitbucket": ("https://bitbucket.org/{u}/", ["not found", "404"], "dev"),
    "stackoverflow": ("https://stackoverflow.com/users/{u}", ["page not found", "404"], "dev"),
    "devto": ("https://dev.to/{u}", ["not found", "404"], "dev"),
    "hackernews": ("https://news.ycombinator.com/user?id={u}", ["no such user", "404"], "dev"),
    "keybase": ("https://keybase.io/{u}", ["not found", "404"], "dev"),
    "x": ("https://x.com/{u}", ["doesn't exist", "not found page"], "social"),
    "twitter": ("https://twitter.com/{u}", ["doesn't exist", "not found"], "social"),
    "instagram": ("https://www.instagram.com/{u}/", ["isn't available", "page isn't available"], "social"),
    "facebook": ("https://www.facebook.com/{u}", ["content isn't available", "page not found"], "social"),
    "reddit": ("https://www.reddit.com/user/{u}", ["page not found", "nobody"], "social"),
    "youtube": ("https://www.youtube.com/@{u}", ["404", "this page isn't available"], "social"),
    "tiktok": ("https://www.tiktok.com/@{u}", ["couldn't find", "page not available"], "social"),
    "telegram": ("https://t.me/{u}", ["if you have telegram", "tgme_page_description"], "social"),
    "linkedin": ("https://www.linkedin.com/in/{u}", ["page not found", "404"], "professional"),
    "medium": ("https://medium.com/@{u}", ["404", "page not found"], "content"),
    "pinterest": ("https://www.pinterest.com/{u}/", ["sorry", "not found"], "content"),
    "twitch": ("https://www.twitch.tv/{u}", ["sorry", "404"], "gaming"),
    "steam": ("https://steamcommunity.com/id/{u}", ["error", "could not be found"], "gaming"),
    "aboutme": ("https://about.me/{u}", ["404", "not found"], "identity"),
    "linktree": ("https://linktr.ee/{u}", ["page not found", "couldn't find"], "identity"),
}


def _http(url: str, timeout: int = TIMEOUT) -> tuple[int, str]:
    req = Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/json"})
    try:
        with urlopen(req, timeout=timeout) as r:
            body = r.read(120_000).decode("utf-8", errors="replace")
            return int(getattr(r, "status", None) or r.getcode() or 200), body
    except Exception as e:
        code = int(getattr(e, "code", 0) or 0)
        body = ""
        try:
            if hasattr(e, "read"):
                body = e.read(40_000).decode("utf-8", errors="replace")
        except Exception:
            body = str(e)
        return code, body


def _check_platform(platform: str, username: str) -> dict[str, Any]:
    tpl, soft404, cat = PLATFORMS[platform]
    url = tpl.format(u=quote(username, safe=""))
    code, body = _http(url)
    low = (body or "").lower()
    exists: bool | None
    confidence = 0.0
    if code == 404:
        exists, confidence = False, 0.9
    elif code == 0:
        exists, confidence = None, 0.0
    elif any(s in low for s in soft404):
        exists, confidence = False, 0.75
    elif 200 <= code < 300:
        exists, confidence = True, 0.7
        # boost if username visible
        if username.lower() in low:
            confidence = 0.85
    elif code in (301, 302, 303, 307, 308):
        exists, confidence = True, 0.55
    else:
        exists, confidence = None, 0.3
    return {
        "platform": platform,
        "category": cat,
        "url": url,
        "http_status": code,
        "exists": exists,
        "confidence": round(confidence, 2),
    }


def osint_social_footprint(username: str, max_workers: int = 10) -> dict[str, Any]:
    """Scan public platforms for the same username — social footprint."""
    u = (username or "").strip().lstrip("@")
    if not u or len(u) < 2 or len(u) > 40:
        return {"ok": False, "error": "username 2-40 chars required", "summary_fa": "یوزرنیم نامعتبر است."}
    if not re.match(r"^[\w.-]+$", u):
        return {"ok": False, "error": "invalid username chars", "summary_fa": "کاراکتر یوزرنیم نامعتبر."}

    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(2, min(int(max_workers or 10), 16))) as ex:
        futs = {ex.submit(_check_platform, p, u): p for p in PLATFORMS}
        for fut in concurrent.futures.as_completed(futs):
            try:
                results.append(fut.result())
            except Exception as e:
                results.append({"platform": futs[fut], "exists": None, "error": str(e)})

    found = [r for r in results if r.get("exists") is True]
    not_found = [r for r in results if r.get("exists") is False]
    unknown = [r for r in results if r.get("exists") is None]
    by_cat: dict[str, list[str]] = {}
    for r in found:
        by_cat.setdefault(r.get("category") or "other", []).append(r["platform"])

    # simple presence graph (username hub -> platforms)
    graph = {
        "nodes": [{"id": "user:" + u, "type": "username"}] + [
            {"id": "plat:" + r["platform"], "type": "platform", "category": r.get("category")} for r in found
        ],
        "edges": [{"source": "user:" + u, "target": "plat:" + r["platform"], "rel": "present"} for r in found],
    }

    summary_fa = (
        f"یوزرنیم: {u} | یافت‌شده: {len(found)}/{len(results)} | "
        f"دسته‌ها: {', '.join(f'{k}={len(v)}' for k, v in by_cat.items()) or '—'} | "
        f"نامشخص: {len(unknown)}"
    )
    return {
        "ok": True,
        "username": u,
        "found_count": len(found),
        "not_found_count": len(not_found),
        "unknown_count": len(unknown),
        "found": sorted(found, key=lambda x: (-(x.get("confidence") or 0), x.get("platform") or "")),
        "not_found": not_found,
        "unknown": unknown,
        "by_category": by_cat,
        "graph": graph,
        "summary_fa": summary_fa,
        "hint_fa": "نتایج بر اساس صفحات عمومی است؛ بعضی سایت‌ها با ضدربات نتیجه را نامشخص می‌گذارند.",
    }


def osint_github_network(username: str) -> dict[str, Any]:
    """Public GitHub profile + repo/follower counts (API)."""
    u = (username or "").strip().lstrip("@")
    if not u:
        return {"ok": False, "error": "username required"}
    code, body = _http(f"https://api.github.com/users/{quote(u)}", timeout=15)
    if code == 404:
        return {"ok": False, "error": "github user not found", "username": u, "summary_fa": f"گیت‌هاب: {u} یافت نشد."}
    if code != 200:
        return {"ok": False, "error": f"github api status={code}", "preview": body[:200]}
    try:
        data = json.loads(body)
    except Exception as e:
        return {"ok": False, "error": f"json: {e}"}
    profile = {
        "login": data.get("login"),
        "name": data.get("name"),
        "bio": data.get("bio"),
        "company": data.get("company"),
        "blog": data.get("blog"),
        "location": data.get("location"),
        "email": data.get("email"),
        "twitter": data.get("twitter_username"),
        "public_repos": data.get("public_repos"),
        "public_gists": data.get("public_gists"),
        "followers": data.get("followers"),
        "following": data.get("following"),
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
        "html_url": data.get("html_url"),
        "type": data.get("type"),
    }
    # top repos
    code2, body2 = _http(f"https://api.github.com/users/{quote(u)}/repos?sort=updated&per_page=8", timeout=15)
    repos = []
    if code2 == 200:
        try:
            for r in json.loads(body2)[:8]:
                repos.append({
                    "name": r.get("name"),
                    "stars": r.get("stargazers_count"),
                    "language": r.get("language"),
                    "url": r.get("html_url"),
                    "fork": r.get("fork"),
                })
        except Exception:
            pass
    summary_fa = (
        f"GitHub: {profile.get('login')} | followers={profile.get('followers')} "
        f"following={profile.get('following')} repos={profile.get('public_repos')} | "
        f"{profile.get('name') or ''} | {profile.get('location') or ''}"
    )
    return {
        "ok": True,
        "username": u,
        "profile": profile,
        "repos": repos,
        "summary_fa": summary_fa,
    }


def osint_reddit_user(username: str) -> dict[str, Any]:
    """Public Reddit user about.json."""
    u = (username or "").strip().lstrip("@")
    if not u:
        return {"ok": False, "error": "username required"}
    code, body = _http(f"https://www.reddit.com/user/{quote(u)}/about.json", timeout=15)
    if code == 404:
        return {"ok": False, "username": u, "error": "not found", "summary_fa": f"ردیت: {u} یافت نشد."}
    if code != 200:
        return {"ok": False, "error": f"status={code}", "preview": body[:200]}
    try:
        data = (json.loads(body) or {}).get("data") or {}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    info = {
        "name": data.get("name"),
        "title": data.get("subreddit", {}).get("title") if isinstance(data.get("subreddit"), dict) else None,
        "karma_link": data.get("link_karma"),
        "karma_comment": data.get("comment_karma"),
        "created_utc": data.get("created_utc"),
        "icon": data.get("icon_img"),
    }
    summary_fa = (
        f"Reddit: {info.get('name')} | link_karma={info.get('karma_link')} "
        f"comment_karma={info.get('karma_comment')}"
    )
    return {"ok": True, "username": u, "profile": info, "summary_fa": summary_fa}


def osint_social_graph(username: str) -> dict[str, Any]:
    """Footprint + GitHub + Reddit merged into one social graph report."""
    u = (username or "").strip().lstrip("@")
    if not u:
        return {"ok": False, "error": "username required"}
    fp = osint_social_footprint(u)
    gh = osint_github_network(u)
    rd = osint_reddit_user(u)
    nodes = list((fp.get("graph") or {}).get("nodes") or [])
    edges = list((fp.get("graph") or {}).get("edges") or [])
    if gh.get("ok"):
        nodes.append({"id": "github_profile", "type": "profile", "data": gh.get("profile")})
        edges.append({"source": "user:" + u, "target": "github_profile", "rel": "github"})
        for repo in (gh.get("repos") or [])[:5]:
            rid = "repo:" + str(repo.get("name"))
            nodes.append({"id": rid, "type": "repo", "stars": repo.get("stars")})
            edges.append({"source": "github_profile", "target": rid, "rel": "owns"})
    if rd.get("ok"):
        nodes.append({"id": "reddit_profile", "type": "profile", "data": rd.get("profile")})
        edges.append({"source": "user:" + u, "target": "reddit_profile", "rel": "reddit"})
    summary_fa = (
        f"گراف اجتماعی {u}: footprint={fp.get('found_count', 0)} پلتفرم | "
        f"GitHub={'✓' if gh.get('ok') else '✗'} | Reddit={'✓' if rd.get('ok') else '✗'}"
    )
    return {
        "ok": True,
        "username": u,
        "footprint": fp,
        "github": gh,
        "reddit": rd,
        "graph": {"nodes": nodes, "edges": edges},
        "summary_fa": summary_fa,
    }


SOCIAL_OSINT_TOOLS = {
    "osint_social_footprint": osint_social_footprint,
    "osint_github_network": osint_github_network,
    "osint_reddit_user": osint_reddit_user,
    "osint_social_graph": osint_social_graph,
}
