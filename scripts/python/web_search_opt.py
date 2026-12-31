# -*- coding: utf-8 -*-
"""
Optimized multi-source web search for Elf Ranr (no API key).

Sources (parallel + fallback):
  1) DuckDuckGo HTML
  2) DuckDuckGo Lite
  3) Bing HTML
  4) Wikipedia OpenSearch (fa priority when query is Persian)
  5) Brave Search HTML (extra fallback)

Features: proxy_pool integration, short timeouts, retry, URL normalize,
domain dedupe, score ranking, search_cache TTL.
"""
from __future__ import annotations

import re
import time
from typing import Any
from urllib.parse import parse_qs, quote_plus, unquote, urlencode, urlparse
from urllib.request import Request, urlopen

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def _is_persian(text: str) -> bool:
    if not text:
        return False
    n = sum(1 for c in text if "\u0600" <= c <= "\u06FF")
    return n >= max(2, len(text) // 6)


def _http_get(url: str, timeout: float = 12.0) -> tuple[int, str]:
    """GET via proxy_pool when enabled, else direct urllib."""
    # Prefer rotating proxy pool
    try:
        from proxy_pool import load_config, http_get as proxy_http_get
        cfg = load_config() or {}
        if cfg.get("enabled") and (cfg.get("proxies") or []):
            code, text, _meta, _proxy = proxy_http_get(
                url,
                headers={"User-Agent": UA, "Accept-Language": "fa,en-US;q=0.9,en;q=0.8"},
                timeout=int(timeout),
                retries=2,
            )
            if code and int(code) > 0:
                return int(code), text or ""
    except Exception:
        pass

    last_err = ""
    for attempt in range(2):
        try:
            req = Request(
                url,
                headers={
                    "User-Agent": UA,
                    "Accept-Language": "fa-IR,fa;q=0.9,en-US;q=0.8,en;q=0.7",
                    "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                },
            )
            with urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                code = getattr(resp, "status", 200) or 200
                try:
                    text = raw.decode("utf-8", errors="replace")
                except Exception:
                    text = raw.decode("latin-1", errors="replace")
                return int(code), text
        except Exception as e:
            last_err = str(e)
            time.sleep(0.3 * (attempt + 1))
    return 0, last_err


def _strip_html(s: str) -> str:
    s = re.sub(r"(?is)<script[^>]*>.*?</script>", " ", s or "")
    s = re.sub(r"(?is)<style[^>]*>.*?</style>", " ", s)
    s = re.sub(r"(?is)<[^>]+>", " ", s)
    s = re.sub(r"&nbsp;", " ", s)
    s = re.sub(r"&\w+;", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _unwrap_ddg(href: str) -> str:
    href = (href or "").replace("&amp;", "&")
    if "uddg=" in href:
        try:
            qs = parse_qs(urlparse(href).query)
            href = unquote(qs.get("uddg", [href])[0])
        except Exception:
            pass
    return href


def _domain(url: str) -> str:
    try:
        return (urlparse(url).netloc or "").lower().removeprefix("www.")
    except Exception:
        return ""


def _score(item: dict[str, Any], query: str) -> float:
    q = (query or "").lower()
    # keep Persian tokens too
    tokens = [t for t in re.split(r"[\W_]+", q, flags=re.UNICODE) if len(t) > 1]
    title = (item.get("title") or "").lower()
    snip = (item.get("snippet") or "").lower()
    url = (item.get("url") or "").lower()
    s = 0.0
    for t in tokens:
        if t in title:
            s += 3.0
        if t in snip:
            s += 1.5
        if t in url:
            s += 0.5
    if item.get("snippet"):
        s += 0.8
    dom = _domain(url)
    if dom.endswith(".edu") or dom.endswith(".gov") or "wikipedia.org" in dom:
        s += 1.2
    if item.get("source") == "wikipedia":
        s += 1.0
    if item.get("source") == "wikipedia_fa":
        s += 1.4
    if _is_persian(query) and re.search(r"[\u0600-\u06FF]", title + snip):
        s += 1.5
    return s


def _dedupe(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen_url = set()
    seen_dom: dict[str, int] = {}
    out = []
    for r in results:
        url = (r.get("url") or "").strip()
        if not url.startswith("http"):
            continue
        key = url.rstrip("/").lower()
        if key in seen_url:
            continue
        dom = _domain(url)
        if seen_dom.get(dom, 0) >= 2:
            continue
        seen_url.add(key)
        seen_dom[dom] = seen_dom.get(dom, 0) + 1
        out.append(r)
    return out


def _parse_ddg_html(body: str, max_results: int) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    patterns = [
        r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</',
        r'href="([^"]+)"[^>]*class="result__a"[^>]*>(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</',
        r'data-testid="result-title-a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
    ]
    for pat in patterns:
        for m in re.finditer(pat, body or "", re.I | re.S):
            href = _unwrap_ddg(m.group(1))
            title = _strip_html(m.group(2))[:200]
            snip = _strip_html(m.group(3))[:400] if m.lastindex and m.lastindex >= 3 else ""
            if "duckduckgo.com" in href or not title:
                continue
            results.append({"title": title, "url": href, "snippet": snip, "source": "ddg"})
            if len(results) >= max_results:
                return results
        if results:
            return results
    # title-only fallback
    for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', body or "", re.I | re.S):
        href = _unwrap_ddg(m.group(1))
        title = _strip_html(m.group(2))[:200]
        if "duckduckgo.com" in href or not title:
            continue
        results.append({"title": title, "url": href, "snippet": "", "source": "ddg"})
        if len(results) >= max_results:
            break
    snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</', body or "", re.I | re.S)
    for i, sn in enumerate(snippets[: len(results)]):
        if not results[i].get("snippet"):
            results[i]["snippet"] = _strip_html(sn)[:400]
    return results


def _search_ddg(query: str, max_results: int) -> list[dict[str, Any]]:
    url = "https://html.duckduckgo.com/html/?" + urlencode({"q": query})
    code, body = _http_get(url, timeout=11)
    if code <= 0 or not body or len(body) < 200:
        return []
    return _parse_ddg_html(body, max_results)


def _search_ddg_lite(query: str, max_results: int) -> list[dict[str, Any]]:
    url = "https://lite.duckduckgo.com/lite/?" + urlencode({"q": query})
    code, body = _http_get(url, timeout=10)
    if code <= 0 or not body:
        return []
    results = []
    for m in re.finditer(r' rel="nofollow" href="(https?://[^"]+)"[^>]*>(.*?)</a>', body, re.I | re.S):
        href, title = m.group(1), _strip_html(m.group(2))[:200]
        if any(x in href for x in ("duckduckgo.com", "javascript:")):
            continue
        results.append({"title": title or href, "url": href, "snippet": "", "source": "ddg_lite"})
        if len(results) >= max_results:
            break
    return results


def _search_bing(query: str, max_results: int) -> list[dict[str, Any]]:
    # language bias
    params = {"q": query, "setLang": "fa" if _is_persian(query) else "en-US"}
    if _is_persian(query):
        params["mkt"] = "fa-IR"
    url = "https://www.bing.com/search?" + urlencode(params)
    code, body = _http_get(url, timeout=12)
    if code <= 0 or not body:
        return []
    results = []
    for m in re.finditer(
        r'<li class="b_algo".*?<a href="(https?://[^"]+)"[^>]*>(.*?)</a>.*?<p>(.*?)</p>',
        body,
        re.I | re.S,
    ):
        href = m.group(1)
        title = _strip_html(m.group(2))[:200]
        snip = _strip_html(m.group(3))[:400]
        if not title:
            continue
        results.append({"title": title, "url": href, "snippet": snip, "source": "bing"})
        if len(results) >= max_results:
            break
    if results:
        return results
    # looser pattern
    for m in re.finditer(r'<h2[^>]*>\s*<a href="(https?://[^"]+)"[^>]*>(.*?)</a>', body, re.I | re.S):
        href, title = m.group(1), _strip_html(m.group(2))[:200]
        if "microsoft.com" in href and "bing" in href:
            continue
        results.append({"title": title, "url": href, "snippet": "", "source": "bing"})
        if len(results) >= max_results:
            break
    return results


def _wiki_opensearch(lang: str, query: str, max_results: int) -> list[dict[str, Any]]:
    api = (
        f"https://{lang}.wikipedia.org/w/api.php?"
        + urlencode(
            {
                "action": "opensearch",
                "search": query,
                "limit": str(max(1, min(max_results, 5))),
                "namespace": "0",
                "format": "json",
            }
        )
    )
    code, body = _http_get(api, timeout=8)
    if code <= 0 or not body.startswith("["):
        return []
    try:
        import json
        data = json.loads(body)
        titles, descs, links = data[1], data[2], data[3]
        out = []
        src = "wikipedia_fa" if lang == "fa" else "wikipedia"
        for i, title in enumerate(titles):
            out.append(
                {
                    "title": title,
                    "url": links[i] if i < len(links) else "",
                    "snippet": descs[i] if i < len(descs) else "",
                    "source": src,
                }
            )
        return [r for r in out if r.get("url")]
    except Exception:
        return []


def _search_wikipedia(query: str, max_results: int = 3) -> list[dict[str, Any]]:
    if _is_persian(query):
        got = _wiki_opensearch("fa", query, max_results)
        if got:
            return got
        return _wiki_opensearch("en", query, max_results)
    got = _wiki_opensearch("en", query, max_results)
    if got:
        return got
    # secondary fa for mixed queries
    return _wiki_opensearch("fa", query, max_results)



def _search_google(query: str, max_results: int) -> list[dict[str, Any]]:
    """Best-effort Google HTML scrape (no API key). May be empty if blocked."""
    params = {"q": query, "hl": "fa" if _is_persian(query) else "en", "num": str(min(max_results, 10))}
    url = "https://www.google.com/search?" + urlencode(params)
    code, body = _http_get(url, timeout=12.0)
    if code != 200 or not body:
        return []
    results: list[dict[str, Any]] = []
    # Classic result blocks
    for m in re.finditer(
        r'<a href="(/url\?q=([^"&]+)[^"]*|https?://[^"]+)"[^>]*>(?:<[^>]+>)*([^<]{5,120})',
        body,
        re.I,
    ):
        href = m.group(2) or m.group(1) or ""
        href = unquote(href)
        if href.startswith("/url?q="):
            href = href[7:]
        if "google." in href or not href.startswith("http"):
            continue
        title = _strip_html(m.group(3) or "")
        if not title or len(title) < 3:
            continue
        results.append({"title": title, "url": href.split("&")[0], "snippet": "", "source": "google"})
        if len(results) >= max_results:
            break
    if not results:
        for m in re.finditer(r'<a[^>]+href="(https?://[^"]+)"[^>]*><h3[^>]*>(.*?)</h3>', body, re.I | re.S):
            href = m.group(1)
            if "google." in href:
                continue
            title = _strip_html(m.group(2) or "")
            if title:
                results.append({"title": title, "url": href, "snippet": "", "source": "google"})
            if len(results) >= max_results:
                break
    return results[:max_results]


def _search_brave(query: str, max_results: int) -> list[dict[str, Any]]:
    url = "https://search.brave.com/search?" + urlencode({"q": query})
    code, body = _http_get(url, timeout=11)
    if code <= 0 or not body:
        return []
    results = []
    for m in re.finditer(
        r'<a[^>]+href="(https?://[^"]+)"[^>]*class="[^"]*result-title[^"]*"[^>]*>(.*?)</a>',
        body,
        re.I | re.S,
    ):
        href, title = m.group(1), _strip_html(m.group(2))[:200]
        if "brave.com" in href:
            continue
        results.append({"title": title or href, "url": href, "snippet": "", "source": "brave"})
        if len(results) >= max_results:
            break
    if results:
        return results
    for m in re.finditer(r'<a href="(https?://[^"]+)"[^>]*>(.*?)</a>', body, re.I | re.S):
        href, title = m.group(1), _strip_html(m.group(2))[:200]
        if any(x in href for x in ("brave.com", "javascript:", "chrome://")):
            continue
        if len(title) < 4:
            continue
        results.append({"title": title, "url": href, "snippet": "", "source": "brave"})
        if len(results) >= max_results:
            break
    return results


def web_search(query: str, max_results: int = 8, use_cache: bool = True) -> dict[str, Any]:
    """
    Optimized public web search. Returns ranked, deduped results.
    use_cache: read/write workspace search_cache (TTL).
    """
    q = (query or "").strip()
    if not q:
        return {"ok": False, "error": "query required", "results": []}
    max_results = max(1, min(int(max_results or 8), 15))
    if use_cache:
        try:
            from search_cache import cache_get
            hit = cache_get(q, max_results)
            if hit and hit.get("results"):
                hit = dict(hit)
                hit["from_cache"] = True
                hit["ok"] = True
                return hit
        except Exception:
            pass

    t0 = time.time()
    collected: list[dict[str, Any]] = []
    engines_ok: list[str] = []
    errors: dict[str, str] = {}

    engines = (
        ("google", lambda: _search_google(q, max_results)),
        ("ddg", lambda: _search_ddg(q, max_results)),
        ("ddg_lite", lambda: _search_ddg_lite(q, max_results)),
        ("bing", lambda: _search_bing(q, max_results)),
        ("wikipedia", lambda: _search_wikipedia(q, min(4, max_results))),
        ("brave", lambda: _search_brave(q, max_results)),
    )

    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        with ThreadPoolExecutor(max_workers=6) as pool:
            futs = {pool.submit(fn): name for name, fn in engines}
            for fut in as_completed(futs, timeout=28):
                name = futs[fut]
                try:
                    batch = fut.result() or []
                    if batch:
                        engines_ok.append(name)
                        collected.extend(batch)
                except Exception as e:
                    errors[name] = str(e)[:120]
    except Exception:
        for name, fn in engines:
            try:
                batch = fn() or []
                if batch:
                    engines_ok.append(name)
                    collected.extend(batch)
            except Exception as e:
                errors[name] = str(e)[:120]

    ranked = _dedupe(collected)
    ranked.sort(key=lambda r: _score(r, q), reverse=True)
    ranked = ranked[:max_results]
    out: dict[str, Any] = {
        "ok": bool(ranked),
        "query": q,
        "count": len(ranked),
        "results": ranked,
        "engines": engines_ok,
        "seconds": round(time.time() - t0, 2),
        "engine": "+".join(engines_ok) if engines_ok else "none",
        "from_cache": False,
        "persian_query": _is_persian(q),
    }
    if not ranked:
        out["error"] = "no results (network blocked or parsers empty)"
        if errors:
            out["engine_errors"] = errors
    if use_cache and out["ok"]:
        try:
            from search_cache import cache_put
            cache_put(q, max_results, out)
        except Exception:
            pass
    return out


# Alias used by some OSINT paths
def osint_search(query: str, max_results: int = 8, **kwargs: Any) -> dict[str, Any]:
    return web_search(query, max_results=max_results, use_cache=kwargs.get("use_cache", True))
