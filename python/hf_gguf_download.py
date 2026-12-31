# -*- coding: utf-8 -*-
"""Download GGUF from Hugging Face into models/ with:
- progress (fraction, message)
- HTTP Range resume (.part)
- auto-retry on disconnect until done or cancel
- list .gguf files in a repo via HF API
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from config_loader import models_dir

ProgressCb = Callable[..., None]
UA = "Elf-Ranr-HF-Downloader/4.90"
CHUNK = 256 * 1024


def _report(progress: ProgressCb | None, frac: float, msg: str) -> None:
    if not progress:
        return
    try:
        progress(frac, msg)
    except TypeError:
        try:
            progress(msg)
        except Exception:
            pass
    except Exception:
        pass


def _hf_url(repo_id: str, filename: str, revision: str = "main") -> str:
    parts = [p for p in filename.replace("\\", "/").split("/") if p]
    enc = "/".join(p.replace(" ", "%20") for p in parts)
    return f"https://huggingface.co/{repo_id.strip().strip('/')}/resolve/{revision}/{enc}"


def list_repo_gguf(repo_id: str, revision: str = "main", timeout: int = 30) -> dict[str, Any]:
    """List .gguf files in a Hugging Face repo (and nested paths)."""
    repo_id = (repo_id or "").strip().strip("/")
    if not repo_id or "/" not in repo_id:
        return {"ok": False, "error": "repo_id باید شبیه org/name باشد", "files": []}
    rev = revision or "main"
    url = f"https://huggingface.co/api/models/{repo_id}/tree/{rev}?recursive=1"
    try:
        req = Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        with urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        if not isinstance(data, list):
            # try non-recursive
            url2 = f"https://huggingface.co/api/models/{repo_id}/tree/{rev}"
            req2 = Request(url2, headers={"User-Agent": UA, "Accept": "application/json"})
            with urlopen(req2, timeout=timeout) as resp2:
                data = json.loads(resp2.read().decode("utf-8", errors="replace"))
        files = []
        for item in data if isinstance(data, list) else []:
            path = item.get("path") or item.get("rfilename") or ""
            if not str(path).lower().endswith(".gguf"):
                continue
            size = item.get("size") or item.get("lfs", {}).get("size") if isinstance(item.get("lfs"), dict) else item.get("size")
            files.append({
                "path": path,
                "name": Path(path).name,
                "size": int(size or 0),
                "size_mb": round(int(size or 0) / (1024 * 1024), 1),
            })
        files.sort(key=lambda x: (x.get("size") or 0, x.get("name") or ""))
        return {"ok": True, "repo": repo_id, "revision": rev, "files": files, "count": len(files)}
    except Exception as e:
        return {"ok": False, "error": str(e), "files": []}


def partial_download_info(filename: str, dest_dir: str | Path | None = None) -> dict[str, Any]:
    """If a .part exists for this filename, return resume info."""
    out_dir = Path(dest_dir) if dest_dir else models_dir()
    name = Path(filename or "").name
    if not name:
        return {"ok": False, "has_partial": False}
    dest = out_dir / name
    part = dest.with_suffix(dest.suffix + ".part")
    meta_path = dest.with_suffix(dest.suffix + ".part.meta.json")
    if not part.exists():
        return {"ok": True, "has_partial": False, "dest": str(dest)}
    size = part.stat().st_size
    total = 0
    if meta_path.exists():
        try:
            total = int(json.loads(meta_path.read_text(encoding="utf-8")).get("total") or 0)
        except Exception:
            pass
    return {
        "ok": True,
        "has_partial": True,
        "part_path": str(part),
        "bytes": size,
        "total": total,
        "percent": round(100.0 * size / total, 1) if total else None,
        "dest": str(dest),
    }


def download_gguf(
    repo_id: str,
    filename: str,
    *,
    progress: ProgressCb | None = None,
    revision: str = "main",
    dest_dir: str | Path | None = None,
    cancel_flag: dict | None = None,
) -> dict[str, Any]:
    repo_id = (repo_id or "").strip().strip("/")
    filename = (filename or "").strip().lstrip("/")
    if not repo_id or not filename:
        return {"ok": False, "error": "repo_id و filename لازم است"}

    out_dir = Path(dest_dir) if dest_dir else models_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / Path(filename).name
    part = dest.with_suffix(dest.suffix + ".part")
    meta_path = dest.with_suffix(dest.suffix + ".part.meta.json")

    if dest.exists() and dest.stat().st_size > 1_000_000:
        _report(progress, 1.0, f"قبلاً موجود است: {dest.name}")
        return {"ok": True, "path": str(dest), "bytes": dest.stat().st_size, "cached": True}

    url = _hf_url(repo_id, filename, revision=revision or "main")
    _report(progress, 0.0, f"شروع از Hugging Face…\n{repo_id} / {filename}")

    attempts = 0
    total = 0
    if meta_path.exists():
        try:
            total = int(json.loads(meta_path.read_text(encoding="utf-8")).get("total") or 0)
        except Exception:
            pass

    while True:
        if cancel_flag and cancel_flag.get("cancel"):
            _report(progress, 0.0, "لغو شد — فایل .part برای ادامه نگه داشته شد")
            return {"ok": False, "error": "cancelled", "path": str(part) if part.exists() else None, "partial": True}

        existing = part.stat().st_size if part.exists() else 0
        headers = {"User-Agent": UA, "Accept": "*/*"}
        if existing > 0:
            headers["Range"] = f"bytes={existing}-"
            frac0 = (existing / total) if total else 0.0
            _report(progress, frac0, f"▶ ادامه از {existing / (1024 * 1024):.1f} MB (resume)")

        attempts += 1
        try:
            req = Request(url, headers=headers)
            with urlopen(req, timeout=90) as resp:
                status = getattr(resp, "status", None) or resp.getcode()
                if existing > 0 and status == 200:
                    existing = 0
                    try:
                        part.unlink(missing_ok=True)
                    except Exception:
                        pass

                cl = resp.headers.get("Content-Length")
                if status == 206 and cl and str(cl).isdigit():
                    total = existing + int(cl)
                elif status == 200 and cl and str(cl).isdigit():
                    total = int(cl)
                elif cl and str(cl).isdigit() and not total:
                    total = existing + int(cl)

                mode = "ab" if existing > 0 and status == 206 else "wb"
                if mode == "wb":
                    existing = 0

                try:
                    meta_path.write_text(
                        json.dumps(
                            {"url": url, "total": total, "repo": repo_id, "file": filename, "revision": revision},
                            ensure_ascii=False,
                        ),
                        encoding="utf-8",
                    )
                except Exception:
                    pass

                t0 = time.time()
                last_report = 0.0
                read = existing
                with open(part, mode) as out:
                    while True:
                        if cancel_flag and cancel_flag.get("cancel"):
                            _report(progress, (read / total) if total else 0.0, "لغو شد — .part ذخیره شد")
                            return {"ok": False, "error": "cancelled", "path": str(part), "bytes": read, "partial": True}
                        buf = resp.read(CHUNK)
                        if not buf:
                            break
                        out.write(buf)
                        read += len(buf)
                        now = time.time()
                        if now - last_report >= 0.2:
                            last_report = now
                            elapsed = max(0.001, now - t0)
                            speed = (read - existing) / elapsed
                            if total > 0:
                                frac = min(0.999, read / total)
                                remain = max(0, total - read)
                                eta = int(remain / speed) if speed > 0 else 0
                                eta_s = f"{eta // 60}m{eta % 60:02d}s" if eta >= 60 else f"{eta}s"
                                msg = (
                                    f"{read / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB  "
                                    f"({frac * 100:.1f}%)  {speed / (1024 * 1024):.2f} MB/s  ETA {eta_s}"
                                )
                            else:
                                frac = 0.5
                                msg = f"{read / (1024 * 1024):.1f} MB  {speed / (1024 * 1024):.2f} MB/s"
                            _report(progress, frac, msg)

                final_size = part.stat().st_size
                if total and final_size < total * 0.98:
                    _report(progress, final_size / total, f"ناقص {final_size}/{total} — تلاش مجدد…")
                    time.sleep(2)
                    continue

                if dest.exists():
                    try:
                        dest.unlink()
                    except Exception:
                        pass
                part.rename(dest)
                try:
                    meta_path.unlink(missing_ok=True)
                except Exception:
                    pass
                sz = dest.stat().st_size
                if sz < 100_000 and filename.lower().endswith(".gguf"):
                    dest.unlink(missing_ok=True)
                    return {"ok": False, "error": f"فایل خیلی کوچک ({sz} B) — نام/ریپو را بررسی کنید"}
                _report(progress, 1.0, f"✓ تمام — {sz / (1024 * 1024):.1f} MB → {dest.name}")
                return {"ok": True, "path": str(dest), "bytes": sz, "url": url, "attempts": attempts}

        except (HTTPError, URLError, TimeoutError, ConnectionError, OSError) as e:
            wait = min(25, 4 + attempts)
            ex = part.stat().st_size if part.exists() else 0
            frac = (ex / total) if total else 0.0
            _report(
                progress,
                frac,
                f"⚠ نت قطع شد — {ex / (1024 * 1024):.1f} MB ذخیره شد — ادامه تا {wait}ث…\n{e}",
            )
            for _ in range(wait * 2):
                if cancel_flag and cancel_flag.get("cancel"):
                    return {"ok": False, "error": "cancelled", "partial": True, "path": str(part) if part.exists() else None}
                time.sleep(0.5)
            continue
        except Exception as e:
            return {"ok": False, "error": str(e), "attempts": attempts}


def download_gguf_url(
    url: str,
    filename: str = "",
    *,
    progress: ProgressCb | None = None,
    dest_dir: str | Path | None = None,
    cancel_flag: dict | None = None,
) -> dict[str, Any]:
    url = (url or "").strip()
    if not url.startswith("http"):
        return {"ok": False, "error": "آدرس http(s) لازم است"}
    if "huggingface.co/" in url and "/resolve/" in url:
        try:
            after = url.split("huggingface.co/", 1)[1]
            repo_part, _, rest = after.partition("/resolve/")
            rev_file = rest.split("/", 1)
            revision = rev_file[0] if rev_file else "main"
            fname = rev_file[1] if len(rev_file) > 1 else (filename or "")
            if "?" in fname:
                fname = fname.split("?", 1)[0]
            return download_gguf(
                repo_part, fname or filename, progress=progress, revision=revision,
                dest_dir=dest_dir, cancel_flag=cancel_flag,
            )
        except Exception:
            pass
    try:
        from downloader import download_start, download_status, download_resume, download_cancel
        from config_loader import models_dir as _md
        out = str(Path(dest_dir) if dest_dir else _md())
        name = (filename or "").strip() or Path(url.split("?", 1)[0]).name or "model.bin"
        job = download_start(url, filename=name, dest_dir=out, use_proxy=False)
        if not job.get("ok"):
            return job
        jid = job.get("id")
        while True:
            if cancel_flag and cancel_flag.get("cancel"):
                try:
                    download_cancel(jid)
                except Exception:
                    pass
                return {"ok": False, "error": "cancelled"}
            st = download_status(jid)
            pct = float(st.get("percent") or 0) / 100.0
            _report(progress, pct, st.get("message") or st.get("progress_bar") or "")
            if st.get("status") == "done":
                return {"ok": True, "path": st.get("path"), "bytes": st.get("downloaded")}
            if st.get("status") in ("error", "cancelled"):
                return {"ok": False, "error": st.get("error") or st.get("status")}
            if st.get("status") in ("paused", "retrying"):
                download_resume(jid)
            time.sleep(0.4)
    except Exception as e:
        return {"ok": False, "error": str(e)}
