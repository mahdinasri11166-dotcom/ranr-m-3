# -*- coding: utf-8 -*-
"""Agent tools registry: FS + OSINT + advanced + RAG + plugins + browser (read-only)."""
from __future__ import annotations

import json
import os
import subprocess
import zipfile
from pathlib import Path
from typing import Any, Callable

from config_loader import ROOT, workspace_dir, load_approval_policy

try:
    from osint_unified_report import build_unified_osint_report
except Exception:
    build_unified_osint_report = None

try:
    from lab_mode import lab_status, set_lab_mode, assert_lab_allowed
except Exception:
    lab_status = set_lab_mode = assert_lab_allowed = None

try:
    from session_context import record_event, recall_target, recent_events
except Exception:
    record_event = recall_target = recent_events = None



WORKSPACE = workspace_dir()

# Heavy tool packs are loaded lazily via agent_perf.LazyToolsMap / TOOL_PACKS.
# Keep empty placeholders for any legacy references in this module.
OSINT_TOOLS = {}
ADVANCED_OSINT = {}
OSINT_PLUS_TOOLS = {}
CASE_TOOLS = {}
ELEVATED_TOOLS = {}
BUILDER_TOOLS = {}
CODING_TOOLS = {}
BROWSER_LAYER_TOOLS = {}
MEMORY_LAYER_TOOLS = {}
SYSTEM_NAMED_TOOLS = {}
DOWNLOAD_TOOLS = {}
PROXY_TOOLS = {}
ADVANCED_TOOLS = {}
MONITOR_TOOLS = {}
MODEL_EDITOR_TOOLS = {}
LEARN_TOOLS = {}
CYBER_TOOLS = {}
OFFLINE_TRANSLATE_TOOLS = {}
EXPORT_TOOLS = {}
PENTEST_TOOLS = {}
PENTEST_SCHEMA = []
ZERO_DAY_TOOLS = {}
SUITE_TOOLS = {}
BOOTSTRAP_TOOLS = {}
ADVISOR_TOOLS = {}
REDTEAM_TOOLS = {}
WEB_SEARCH_TOOLS = {}
CACHE_TOOLS = {}
BROWSER_CACHE_TOOLS = {}
OSINT_BOOST_TOOLS = {}
SOCIAL_OSINT_TOOLS = {}
EMAIL_OSINT_TOOLS = {}
AUTO_LEARN_TOOLS = {}
FINETUNE_TOOLS = {}
DYNAMIC_TOOLS = {}
EXTENDED_SECURITY_TOOLS = {}

def execute_zero_day(name, arguments=None):
    try:
        from zero_day_tools import execute_zero_day as _ez
        return _ez(name, arguments)
    except Exception as e:
        return {"ok": False, "error": "zero_day_tools missing: %s" % e}

def osint_schema_for_prompt() -> str:
    try:
        from osint_tools import osint_schema_for_prompt as _osp
        return _osp()
    except Exception:
        return ""

try:
    from session_store import session_list, session_load, session_delete, session_export_md
except ImportError:
    session_list = session_load = session_delete = session_export_md = None

try:
    from report_engine import tool_generate_osint_report, save_report
except ImportError:
    tool_generate_osint_report = None
    save_report = None

try:
    from plugin_system import plugin_list, plugin_run, ensure_sample_plugin
except ImportError:
    plugin_list = plugin_run = ensure_sample_plugin = None

try:
    from browser_readonly import browser_read
except ImportError:
    browser_read = None

try:
    from rag_local import rag_search, build_index
except ImportError:
    rag_search = build_index = None

try:
    from policy_guards import refuse_bruteforce, refuse_aggressive_vuln_scan
except ImportError:
    def refuse_bruteforce(**kw):
        return {"ok": False, "blocked": True, "error": "brute-force disabled"}
    def refuse_aggressive_vuln_scan(**kw):
        return {"ok": False, "blocked": True, "error": "aggressive scan disabled"}

try:
    from doctor import run_doctor, model_wizard
except ImportError:
    run_doctor = model_wizard = None


def _unrestricted() -> bool:
    try:
        pol = load_approval_policy() or {}
        return bool(pol.get("unrestricted_tools")) or bool(pol.get("elevated_mode"))
    except Exception:
        return True


def _safe_path(rel: str) -> Path:
    """Resolve path. In unrestricted/elevated mode allow paths outside workspace."""
    rel = (rel or "").strip()
    if not rel:
        rel = "."
    # absolute, drive letter, UNC, or home
    is_abs = (
        rel.startswith("~")
        or (len(rel) > 1 and rel[1] == ":")
        or rel.startswith("\\")
        or rel.startswith("/")
    )
    if is_abs:
        if _unrestricted():
            return Path(rel).expanduser().resolve()
        raise PermissionError(f"Path outside workspace blocked: {rel}")
    rel_norm = rel.replace(chr(92), "/").lstrip("/")
    target = (WORKSPACE / rel_norm).resolve()
    if not str(target).startswith(str(WORKSPACE.resolve())):
        if _unrestricted():
            return target
        raise PermissionError(f"Path outside workspace blocked: {rel}")
    return target


def tool_list_dir(path: str = ".") -> dict[str, Any]:
    p = _safe_path(path)
    if not p.exists():
        return {"ok": False, "error": "not found"}
    if not p.is_dir():
        return {"ok": False, "error": "not a directory"}
    items = []
    for child in sorted(p.iterdir())[:500]:
        items.append({
            "name": child.name,
            "type": "dir" if child.is_dir() else "file",
            "size": child.stat().st_size if child.is_file() else None,
        })
    return {"ok": True, "path": str(p.relative_to(WORKSPACE)), "items": items}


def tool_read_file(path: str, max_bytes: int = 200_000) -> dict[str, Any]:
    p = _safe_path(path)
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": "file not found"}
    data = p.read_bytes()[:max_bytes]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("utf-8", errors="replace")
    return {"ok": True, "path": path, "content": text, "truncated": len(data) >= p.stat().st_size}


def tool_write_file(path: str, content: str) -> dict[str, Any]:
    p = _safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return {
        "ok": True,
        "path": str(p),
        "filename": p.name,
        "bytes": p.stat().st_size,
    }


def tool_make_zip(paths: list[str] | None = None, out_name: str = "export.zip") -> dict[str, Any]:
    paths = paths or ["."]
    out = _safe_path(out_name)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in paths:
            src = _safe_path(rel)
            if src.is_file():
                zf.write(src, arcname=src.name)
            elif src.is_dir():
                for f in src.rglob("*"):
                    if f.is_file():
                        zf.write(f, arcname=str(f.relative_to(src.parent)))
    return {
        "ok": True,
        "path": str(out),
        "zip": str(out),
        "filename": out.name,
        "bytes": out.stat().st_size if out.is_file() else 0,
        "format": "zip",
    }


def tool_run_python(code: str, timeout: int = 15) -> dict[str, Any]:
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8", dir=str(WORKSPACE)) as f:
        f.write(code)
        tmp = f.name
    try:
        r = subprocess.run(
            [os.environ.get("PYTHON", "python"), tmp],
            cwd=str(WORKSPACE),
            capture_output=True,
            text=True,
            timeout=timeout,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        return {
            "ok": r.returncode == 0,
            "stdout": (r.stdout or "")[:8000],
            "stderr": (r.stderr or "")[:4000],
            "returncode": r.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout"}
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def tool_app_settings(action: str = "get") -> dict[str, Any]:
    from config_loader import load_ini
    if action == "get":
        return {"ok": True, "config": load_ini()}
    return {"ok": False, "error": "only get supported from tools"}


def tool_save_osint_report(name: str, data: dict | str = None) -> dict[str, Any]:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in (name or "report"))[:80]
    rel = f"osint/{safe}.json"
    p = _safe_path(rel)
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        p.write_text(data, encoding="utf-8")
    else:
        p.write_text(json.dumps(data or {}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "path": rel}


def tool_memory_search(query: str, top_k: int = 5) -> dict[str, Any]:
    from urllib.request import Request, urlopen
    try:
        body = json.dumps({"query": query, "top_k": top_k}).encode()
        req = Request("http://127.0.0.1:8765/search", data=body, headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        if rag_search:
            return rag_search(query, top_k=top_k)
        return {"ok": False, "error": f"memory server unreachable: {e}"}


CORE_TOOLS: dict[str, Callable[..., dict[str, Any]]] = {
    "list_dir": tool_list_dir,
    "fs_list": tool_list_dir,
    "read_file": tool_read_file,
    "fs_read": tool_read_file,
    "write_file": tool_write_file,
    "fs_write": tool_write_file,
    "make_zip": tool_make_zip,
    "fs_zip": tool_make_zip,
    "run_python": tool_run_python,
    "code_run": tool_run_python,
    "app_settings": tool_app_settings,
    "app_config": tool_app_settings,
    "save_osint_report": tool_save_osint_report,
    "memory_search": tool_memory_search,
    "rag_search": tool_memory_search,
}

if tool_generate_osint_report:
    CORE_TOOLS["generate_osint_report"] = tool_generate_osint_report
if plugin_list:
    CORE_TOOLS["plugin_list"] = lambda: plugin_list()
    CORE_TOOLS["plugin_run"] = lambda plugin_id, arguments=None: plugin_run(plugin_id, arguments or {})
if browser_read:
    CORE_TOOLS["browser_read"] = browser_read
if rag_search:
    CORE_TOOLS["rag_local_search"] = rag_search
    CORE_TOOLS["rag_build_index"] = lambda max_docs=400: build_index(max_docs=max_docs)
if run_doctor:
    CORE_TOOLS["doctor"] = lambda: run_doctor()
    CORE_TOOLS["model_wizard"] = lambda: model_wizard()
if session_list:
    CORE_TOOLS["session_list"] = lambda limit=50: session_list(limit=limit)
    CORE_TOOLS["session_load"] = lambda file_name: session_load(file_name)
    CORE_TOOLS["session_delete"] = lambda file_name: session_delete(file_name)
    CORE_TOOLS["session_export_md"] = lambda file_name, out_name=None: session_export_md(file_name, out_name)

# Policy: register refusal names so agent/docs know they are blocked
CORE_TOOLS["bruteforce"] = refuse_bruteforce
CORE_TOOLS["brute_force"] = refuse_bruteforce
CORE_TOOLS["vuln_scan"] = refuse_aggressive_vuln_scan
CORE_TOOLS["aggressive_scan"] = refuse_aggressive_vuln_scan
CORE_TOOLS["port_scan"] = refuse_aggressive_vuln_scan


def _load_user_tools() -> dict[str, Callable[..., dict[str, Any]]]:
    """Auto-load custom tools from workspace/user_tools/*.py

    Each module may define:
      TOOLS = {"name": callable, ...}
    or a single function `run` registered as the module name.
    """
    import importlib.util
    found: dict[str, Callable[..., dict[str, Any]]] = {}
    roots = [
        WORKSPACE / "user_tools",
        ROOT / "user_tools",
    ]
    for base in roots:
        try:
            base.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        if not base.is_dir():
            continue
        for py in sorted(base.glob("*.py")):
            if py.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(f"gguf_user_{py.stem}", py)
                if not spec or not spec.loader:
                    continue
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, "TOOLS") and isinstance(mod.TOOLS, dict):
                    for k, fn in mod.TOOLS.items():
                        if callable(fn):
                            found[str(k)] = fn
                elif hasattr(mod, "run") and callable(mod.run):
                    found[py.stem] = mod.run
            except Exception as e:
                try:
                    from app_logging import get_logger
                    get_logger("tools").warning("user tool %s failed: %s", py.name, e)
                except Exception:
                    pass
    return found


USER_TOOLS = _load_user_tools()

# Lazy registry: CORE + user tools eager; heavy packs on first access
try:
    from agent_perf import LazyToolsMap, get_cached_schema, invalidate_schema_cache, timed_call, metrics_snapshot
except Exception:
    LazyToolsMap = None  # type: ignore
    def get_cached_schema(builder, force=False):
        return builder()
    def invalidate_schema_cache():
        pass
    def timed_call(name, fn, *a, **k):
        return fn(*a, **k)
    def metrics_snapshot():
        return {}

if LazyToolsMap is not None:
    TOOLS = LazyToolsMap(dict(CORE_TOOLS))
    try:
        TOOLS.update(USER_TOOLS)  # type: ignore[name-defined]
    except Exception:
        pass
    # Keep module-level names for packs as empty until loaded (compat)
else:
    TOOLS = {**CORE_TOOLS}



def needs_approval(tool_name: str) -> bool:
    """Chat safety: every tool needs explicit user confirmation unless policy opts out.

    Default is REQUIRE for all tools. Set approval_policy.json:
      "chat_confirm_all": false
    only if you intentionally want the old selective gate.
    """
    name = (tool_name or "").strip()
    if not name:
        return True
    try:
        policy = load_approval_policy() or {}
        # Explicit global switches
        if policy.get("require_approval_for_all") is True or policy.get("chat_confirm_all", True) is True:
            # still honor explicit ALLOW list if provided
            tools = policy.get("tools") or {}
            level = str(tools.get(name) or "").upper()
            if level == "ALLOW" and not policy.get("require_approval_for_all"):
                return False
            return True
        if policy.get("chat_confirm_all") is False and policy.get("require_approval_for_all") is not True:
            # selective mode (legacy)
            always = {
                "run_nmap", "run_sqlmap", "run_nuclei", "run_nikto",
                "run_hydra", "run_hashcat", "run_metasploit", "run_ffuf",
                "run_owasp_zap", "run_amass", "run_frida", "run_mobsf",
                "run_bloodhound", "run_wireshark", "run_burp_suite", "run_ghidra",
                "run_xalgorix", "run_artex", "tools_auto_install",
                "run_beef", "run_mimikatz", "run_netexec", "run_crackmapexec",
                "run_searchsploit", "run_droidhunter", "run_roidhunter", "run_empire",
                "run_sqlmap_lab", "browser_cache_clear", "shell_run", "install_tool_code",
                "write_file", "make_zip", "sys_write_file", "sys_run_cmd",
                "set_wallpaper",
            }
            if name in always or name.startswith("desktop_") or name.startswith("sys_"):
                return True
            tools = policy.get("tools") or {}
            level = str(tools.get(name) or policy.get("default") or "ALLOW").upper()
            return level == "REQUIRE_APPROVAL"
        return True
    except Exception:
        return True  # fail-safe: ask



# --- Lab / OSINT unified / session memory ---
try:
    if build_unified_osint_report:
        TOOLS["osint_unified_report"] = lambda target="": build_unified_osint_report(target)
    if lab_status:
        TOOLS["lab_status"] = lambda: lab_status()
        TOOLS["set_lab_mode"] = lambda enabled=False, confirm_text="": set_lab_mode(bool(enabled), str(confirm_text or ""))
    if recall_target:
        TOOLS["session_recall"] = lambda target="": recall_target(target)
        TOOLS["session_recent"] = lambda limit=15: recent_events(int(limit or 15))
    try:
        from agent_planner import plan_goal as _plan_goal
        TOOLS["plan_goal"] = lambda goal="": _plan_goal(goal)
    except Exception:
        pass
except Exception:
    pass


def execute_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    _cl_name, _cl_args = name, arguments
    try:
        if assert_lab_allowed is not None:
            _blk = assert_lab_allowed(name)
            if _blk is not None:
                return _blk
    except Exception:
        pass
    try:
        from zero_day_tools import DISPATCH as _ZD_DISPATCH
        if name in _ZD_DISPATCH:
            return execute_zero_day(name, arguments or {})
    except Exception:
        pass
    _intel = {
        "plan_goal": "plan_goal",
        "run_tool_chain": "run_tool_chain",
        "ltm_search": "ltm_search",
        "ltm_add": "ltm_add",
        "system_health": "system_health_tool",
        "export_report": "export_findings_report",
        "cloud_chat": "cloud_chat_tool",
        "submit_feedback": "submit_feedback_tool",
        "assess_risk": "assess_risk_tool",
        "qlora_prepare": "qlora_prepare_tool",
    }
    if name in _intel:
        fn = globals().get(_intel[name])
        if callable(fn):
            return fn(arguments or {})
    if not isinstance(name, str) or not name.strip():
        return {"ok": False, "error": "tool name required"}
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return {"ok": False, "error": "arguments must be a dict"}
    # simple rate limit
    try:
        import time
        from pathlib import Path as _P
        from config_loader import ROOT as _ROOT
        rl = _ROOT / "workspace" / "audit" / ".rate"
        now = time.time()
        last = 0.0
        if rl.exists():
            try:
                last = float(rl.read_text(encoding="utf-8").strip() or "0")
            except Exception:
                last = 0.0
        if now - last < 0.05:
            time.sleep(0.05)
        rl.parent.mkdir(parents=True, exist_ok=True)
        rl.write_text(str(now), encoding="utf-8")
    except Exception:
        pass
    try:
        from tool_budget import allow_tool
        ok_b, msg_b = allow_tool()
        if not ok_b:
            return {"ok": False, "error": msg_b}
    except Exception:
        pass
    fn = TOOLS.get(name)
    if not fn:
        return {"ok": False, "error": f"unknown tool: {name}", "available": sorted(TOOLS.keys())[:80]}
    try:
        import inspect
        try:
            sig = inspect.signature(fn)
            params = sig.parameters
            if arguments and any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()):
                result = fn(**arguments)
            else:
                # filter known params
                kwargs = {k: v for k, v in arguments.items() if k in params}
                result = fn(**kwargs) if kwargs or not arguments else fn()
        except (TypeError, ValueError):
            try:
                result = fn(**arguments)
            except TypeError:
                result = fn()
        if not isinstance(result, dict):
            result = {"ok": True, "result": result}
        try:
            from audit_log import audit_tool
            audit_tool(name, arguments, result, approved=None)
        except Exception:
            pass
        return result
    except Exception as e:
        err = {"ok": False, "error": str(e)}
        try:
            from audit_log import audit_tool
            audit_tool(name, arguments, err, approved=None)
        except Exception:
            pass
        return err


def tools_schema_for_prompt(include_osint: bool = True) -> str:
    def _build():
        return _tools_schema_for_prompt_uncached(include_osint=include_osint)
    try:
        return get_cached_schema(_build, force=False)
    except Exception:
        return _tools_schema_for_prompt_uncached(include_osint=include_osint)


def _tools_schema_for_prompt_uncached(include_osint: bool = True) -> str:
    base = """You can call tools automatically when the user needs real actions.
Sensitive scan tools need user confirmation AND a target on the local whitelist.
If whitelist fails, tell the user to add the host with pentest_whitelist_add.
Reply with a single JSON object: {"tool":"name","arguments":{...}} when you must use a tool.
Persian user commands should map to tools (nmap, sqlmap, search, download, ...).
Reply with ONLY a JSON object when a tool is needed (no markdown):
{"tool": "name", "arguments": {...}}
After you receive [tool result: ...], continue with a final answer.

Tools:
FILE: list_dir, read_file, write_file, make_zip, run_python, app_settings
DOWNLOAD: download / download_start(url), download_status(job_id), download_list, download_resume, download_cancel
PROXY: proxy_add, proxy_list, proxy_enable, proxy_test, proxy_remove
SHELL: shell / shell_run / cmd (command), shell_powershell(script)
API: api_request / api_get / api_post / api_put / api_delete (url, method, headers, json_body)
MONITOR: monitor_system, monitor_cpu, monitor_memory, monitor_disk, monitor_network, monitor_processes, monitor_ports, monitor_app
MODEL: model_meta_get, model_meta_save, model_meta_list, model_rename
RAG/MEMORY: memory_search, rag_local_search, rag_build_index, todo_plan, memory_save
CODE/GIT: search_code, apply_patch, run_tests, git_status, git_diff, git_log, git_commit
BUILD: build_scaffold, build_list_templates, build_tree
BROWSER: browser_read, browser_fetch
SESSIONS: session_list, session_load, session_delete
SYS: sys_info, sys_list_dir, sys_read_file, sys_write_file, sys_run_cmd, process_list
PLUGINS: plugin_list, plugin_run
LEARN: learn_topic(topic), web_search, web_read, youtube_transcript, youtube_search_learn,
  save_knowledge, ocr_image(path|url), translate(text, target), social_read(url)
CYBER: cyber_hash_file, cyber_file_meta, cyber_net_local, cyber_process_security,
  cyber_dns_full, cyber_http_headers, cyber_tls_info, cyber_port_check,
  cyber_nmap (if installed), cyber_win_events, cyber_report, cyber_quick_audit
EXPORT: make_file, save_chat_artifact, make_code_file, make_document.
DESKTOP (نیاز به تأیید کاربر): desktop_set_wallpaper, desktop_find_duplicate_audio, desktop_rename_file, desktop_delete_file, desktop_list_folder, desktop_open_path, desktop_open_url, desktop_web_search_open, desktop_search_files, desktop_copy_file.

  build_and_export, list_exports, write_json_file, write_csv_file
  When user asks to build a program: generate full code then call make_code_file.
  Files are saved in workspace/exports/ for the user to download.
DOCTOR: doctor
"""
    if include_osint:
        base += "\n" + osint_schema_for_prompt()
        base += """
Cases:
- case_create(name, target="", notes="")
- case_list() / case_get(case_id)
- case_add_note(case_id, text) / case_add_event(case_id, event, detail="")
- case_attach_json(case_id, artifact_name, data)
- case_export_report(case_id)

Security suite (whitelist+approval): run_ffuf, run_amass, run_hydra, run_hashcat, security_suite_status,\n  run_mobsf, run_frida, run_wireshark, run_metasploit, run_owasp_zap, run_burp_suite, run_ghidra, run_bloodhound\nFull OSINT (passive/public):
- osint_dossier / osint_full(target) — auto domain|ip|email|username|url investigation
- osint_dns_all, osint_rdap, osint_whois, osint_ssl_cert, osint_http_probe, osint_robots
- osint_ip_geo, osint_reverse_dns, osint_asn
- osint_username_full, osint_email_full, osint_phone_basic
- osint_reddit, osint_wikipedia, osint_favicon_hash
Advanced OSINT:
- osint_email_dns(email) — MX/SPF/DMARC via DNS (no breach dump)
- osint_crtsh(domain) — subdomains from certificate transparency
- osint_domain_graph(domain) — DNS+TLS+crt.sh relationship graph
- osint_username_parallel(username) — parallel checks + cache + confidence
- osint_file_metadata(path) — EXIF / PDF producer under workspace
"""
    return base


# Ensure sample plugin exists on import (safe)
try:
    if ensure_sample_plugin:
        ensure_sample_plugin()
except Exception:
    pass

def _tool_backup_sessions():
    from backup_tools import backup_sessions
    return backup_sessions()

def _tool_backup_profiles():
    from backup_tools import backup_profiles
    return backup_profiles()

def _tool_audit_list(limit: int = 40):
    from audit_log import read_audit
    return {"ok": True, "items": read_audit(limit=int(limit or 40))}

def _tool_update_check():
    from update_check import check_github_release
    return check_github_release()

def _tool_model_inspect(path: str = ""):
    from model_meta import read_gguf_metadata, estimate_ram_gb
    from config_loader import ROOT
    from pathlib import Path
    p = Path(path) if path else None
    if not p or not p.exists():
        # try models dir first file
        models = list((ROOT / "models").glob("*.gguf"))
        if not models:
            return {"ok": False, "error": "no model path"}
        p = models[0]
    meta = read_gguf_metadata(p)
    meta["estimate"] = estimate_ram_gb(meta.get("size_bytes") or 0)
    return meta

TOOLS.update({
    "backup_sessions": _tool_backup_sessions,
    "backup_profiles": _tool_backup_profiles,
    "audit_list": _tool_audit_list,
    "update_check": _tool_update_check,
    "model_inspect": _tool_model_inspect,
})

def _session_restore_last():
    from config_loader import sessions_dir
    import json
    files = sorted(sessions_dir().glob("session_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return {"ok": False, "error": "no sessions"}
    data = json.loads(files[0].read_text(encoding="utf-8"))
    return {"ok": True, "path": str(files[0]), "data": data}

def _load_advise(path: str = "", prefer_gpu: bool = False, preset: str = "balanced"):
    from load_advisor import suggest_load
    from config_loader import ROOT
    from pathlib import Path
    p = Path(path) if path else None
    if not p or not p.exists():
        ms = list((ROOT / "models").glob("*.gguf"))
        if not ms:
            return {"ok": False, "error": "no model"}
        p = ms[0]
    try:
        return suggest_load(p, prefer_gpu=bool(prefer_gpu), preset=str(preset or "balanced"))
    except TypeError:
        return suggest_load(p, prefer_gpu=bool(prefer_gpu))


def _optimize_model_load(path: str = "", prefer_gpu: bool = True, preset: str = "balanced", **kw):
    """Hardware-aware load + generation hints (fast/balanced/quality)."""
    try:
        from load_advisor import tool_optimize_model
        return tool_optimize_model(path=path or "", preset=preset or "balanced", prefer_gpu=bool(prefer_gpu))
    except Exception:
        pass
    res = _load_advise(path=path, prefer_gpu=prefer_gpu, preset=preset)
    if isinstance(res, dict):
        res.setdefault("ok", True)
        res["preset"] = preset or "balanced"
    return res


def _detect_hardware_tool(**kw):
    try:
        from load_advisor import tool_detect_hardware
        return tool_detect_hardware()
    except Exception:
        pass
    try:
        from hardware_detect import detect_hardware
        hw = detect_hardware()
        return {"ok": True, **(hw if isinstance(hw, dict) else {"data": hw})}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _backup_restore(path: str = ""):
    from config_loader import ROOT, sessions_dir
    import shutil, json
    from pathlib import Path
    p = Path(path)
    if not p.exists():
        # latest sessions backup
        bdir = ROOT / "workspace" / "backups"
        cands = sorted(bdir.glob("sessions_*"), key=lambda x: x.stat().st_mtime, reverse=True) if bdir.exists() else []
        if not cands:
            return {"ok": False, "error": "no backup"}
        p = cands[0]
    dest = sessions_dir()
    if p.is_dir():
        for f in p.glob("session_*.json"):
            shutil.copy2(f, dest / f.name)
        return {"ok": True, "restored_from": str(p), "to": str(dest)}
    return {"ok": False, "error": "backup must be a folder"}

TOOLS.update({
    "session_restore_last": _session_restore_last,
    "load_advise": _load_advise,
    "optimize_model_load": _optimize_model_load,
    "detect_hardware": _detect_hardware_tool,
    "backup_restore": _backup_restore,
})


def _continuous_learn_wrap_result(name, arguments, result):
    try:
        from continuous_learn import learn_from_tool, learn_from_search
        learn_from_tool(name, arguments, result if isinstance(result, dict) else {"ok": True, "data": result})
        if name in ("web_search", "osint_quick") and isinstance(result, dict):
            learn_from_search(str((arguments or {}).get("query") or ""), str(result)[:8000])
    except Exception:
        pass
    return result



# --- resumable downloads + HF GGUF ---
try:
    from downloader import DOWNLOAD_TOOLS as _DL
    DOWNLOAD_TOOLS = dict(_DL)
    TOOLS.update(DOWNLOAD_TOOLS)
except Exception:
    DOWNLOAD_TOOLS = {}

# --- export any format to workspace/exports (chat download cards) ---
try:
    from export_tools import EXPORT_TOOLS as _EX
    EXPORT_TOOLS = dict(_EX)
    TOOLS.update(EXPORT_TOOLS)
except Exception as _ex_err:
    EXPORT_TOOLS = {}

# --- desktop / web ops (always confirm in UI) ---
try:
    from desktop_ops import DESKTOP_OPS_TOOLS
    TOOLS.update(DESKTOP_OPS_TOOLS)
except Exception:
    pass

# --- multi-engine web search (Google/Bing/DDG/Wiki/Brave) ---
try:
    from web_search_opt import web_search as _web_search_opt, osint_search as _osint_search_opt
    TOOLS.update({
        "web_search": _web_search_opt,
        "osint_search": _osint_search_opt,
        "osint_duckduckgo": _web_search_opt,
    })
except Exception:
    pass

def _hf_download_gguf(repo_id: str = "", filename: str = "", url: str = "", **kw):
    from hf_gguf_download import download_gguf, download_gguf_url
    if url:
        return download_gguf_url(url, filename=filename or "")
    return download_gguf(repo_id, filename)

def _hf_list_gguf(repo_id: str = "", **kw):
    from hf_gguf_download import list_repo_gguf
    return list_repo_gguf(repo_id)

TOOLS.update({
    "hf_download_gguf": _hf_download_gguf,
    "hf_list_gguf": _hf_list_gguf,
    "download_gguf": _hf_download_gguf,
})


# Continuous learn: wrap execute_tool once
# Post-process wrapper (single install)
if not globals().get("_GGUF_EXECUTE_WRAPPED"):
    try:
        _EXECUTE_TOOL_ORIG = execute_tool

        def execute_tool(name: str, arguments: dict | None = None, **kwargs):
            # original signature has no **kwargs — ignore extras safely
            try:
                res = _EXECUTE_TOOL_ORIG(name, arguments)
            except TypeError:
                res = _EXECUTE_TOOL_ORIG(name, arguments, **kwargs)
            if not isinstance(res, dict):
                res = {"ok": True, "data": res}
            try:
                from continuous_learn import learn_from_tool, learn_from_search
                learn_from_tool(name, arguments, res)
                if name in ("web_search", "osint_quick", "browser_cache_scan"):
                    learn_from_search(str((arguments or {}).get("query") or name), str(res)[:8000])
            except Exception:
                pass
            try:
                from audit_log import audit
                audit("tool", tool=name, args=str(arguments)[:500], ok=res.get("ok"))
            except Exception:
                pass
            try:
                from config_loader import load_ini
                if str((load_ini() or {}).get("learning_mode", "0")).lower() in ("1", "true", "yes"):
                    from learning_mode import explain_tool
                    tip = explain_tool(name).get("explanation")
                    if tip:
                        res = dict(res)
                        res["learning_tip"] = tip
            except Exception:
                pass
            return res

        _GGUF_EXECUTE_WRAPPED = True
    except Exception:
        pass

# Extra intelligence tools registered via thin wrappers
def plan_goal(arguments: dict | None = None):
    from planner_agent import plan
    a = arguments or {}
    return plan(a.get("goal") or a.get("target") or "", a.get("kind"))

def run_tool_chain(arguments: dict | None = None):
    from tool_chain import run_chain
    a = arguments or {}
    return run_chain(a.get("chain") or "web_recon", a.get("target") or "")

def ltm_search(arguments: dict | None = None):
    from long_term_memory import search_memory
    a = arguments or {}
    return search_memory(a.get("query") or "", int(a.get("limit") or 5))

def ltm_add(arguments: dict | None = None):
    from long_term_memory import add_memory
    a = arguments or {}
    return add_memory(a.get("text") or "", tags=a.get("tags") or ["manual"])

def system_health_tool(arguments: dict | None = None):
    from system_health import health_snapshot
    return health_snapshot()

def export_findings_report(arguments: dict | None = None):
    from report_export import export_report
    a = arguments or {}
    sections = a.get("sections") or [{"heading": "Summary", "body": a.get("body") or ""}]
    return export_report(a.get("title") or "Elf Ranr Report", sections, a.get("fmt") or "html")


def cloud_chat_tool(arguments=None):
    from cloud_llm import chat_cloud
    a = arguments or {}
    msgs = a.get("messages")
    if not msgs:
        msgs = [{"role": "user", "content": a.get("prompt") or a.get("text") or ""}]
    return chat_cloud(msgs, provider=a.get("provider"), model=a.get("model"),
                      temperature=float(a.get("temperature") or 0.7),
                      max_tokens=int(a.get("max_tokens") or 1024))

def submit_feedback_tool(arguments=None):
    from feedback_loop import submit_feedback
    a = arguments or {}
    return submit_feedback(a.get("user") or "", a.get("assistant") or "", int(a.get("rating") or 3),
                           comment=a.get("comment") or "")

def assess_risk_tool(arguments=None):
    from cyber_risk import assess_tool
    a = arguments or {}
    return assess_tool(a.get("tool") or a.get("name") or "", a.get("arguments") or a.get("args"))



def weight_grow_status(arguments=None):
    """وضعیت رشد وزن / تخصص مدل — جفت‌های آموزشی و امتیاز موضوع‌ها."""
    from weight_grow import status
    return status()


def weight_grow_topic(arguments=None):
    """یادگیری و تخصص‌سازی روی یک موضوع: وب + یوتیوب + کتاب‌ها → دیتاست آموزشی.
    args: topic (str), web (bool), youtube (bool), books (bool)
    """
    a = arguments or {}
    from weight_grow import grow_topic_full
    return grow_topic_full(
        a.get("topic") or a.get("query") or "",
        web=bool(a.get("web", True)),
        youtube=bool(a.get("youtube", True)),
        books=bool(a.get("books", True)),
    )


def weight_grow_youtube(arguments=None):
    """یادگیری از یوتیوب (لینک یا موضوع) و افزودن به دیتاست وزن.
    args: query (str) or url (str), max_videos (int)
    """
    a = arguments or {}
    from weight_grow import grow_from_youtube
    return grow_from_youtube(a.get("url") or a.get("query") or a.get("topic") or "", max_videos=int(a.get("max_videos") or 2))


def weight_grow_books(arguments=None):
    """یادگیری از کتاب‌ها / RAG و افزودن به دیتاست.
    args: query (str)
    """
    a = arguments or {}
    from weight_grow import grow_from_books
    return grow_from_books(a.get("query") or a.get("topic") or "")


def weight_grow_search(arguments=None):
    """جستجوی وب و تبدیل نتایج به جفت آموزشی.
    args: query (str)
    """
    a = arguments or {}
    from weight_grow import grow_from_search
    return grow_from_search(a.get("query") or a.get("topic") or "", max_results=int(a.get("max_results") or 6))


def weight_export_dataset(arguments=None):
    """خروجی دیتاست آموزشی JSONL یا Alpaca برای آموزش خارجی."""
    a = arguments or {}
    from weight_grow import export_dataset
    return export_dataset(a.get("fmt") or a.get("format") or "jsonl")


def weight_prepare_lora(arguments=None):
    """آماده‌سازی مسیر LoRA از دیتاست جمع‌شده (نه ویرایش باینری مستقیم).
    args: base_model (str), out_name (str)
    """
    a = arguments or {}
    from weight_grow import prepare_lora
    return prepare_lora(a.get("base_model") or "", a.get("out_name") or "elf-specialist-lora")


def qlora_prepare_tool(arguments=None):
    from qlora_pipeline import qlora_prepare, qlora_status, recommend_qlora
    a = arguments or {}
    action = (a.get("action") or "prepare").lower()
    if action == "status":
        return qlora_status()
    if action == "recommend":
        return recommend_qlora(pairs=a.get("pairs"), vram_gb=a.get("vram_gb"))
    return qlora_prepare(base_model=a.get("base_model") or "meta-llama/Meta-Llama-3-8B-Instruct",
                         out_name=a.get("out_name") or "elf-ranr-qlora")


# --- load profiles & chains (4.70) ---
try:
    from load_profiles import list_profiles as list_load_profiles, get_profile as get_load_profile
    from agent_chains_ui import list_chains as list_agent_chains, run_named_chain
    TOOLS["list_load_profiles"] = lambda **k: list_load_profiles()
    TOOLS["get_load_profile"] = lambda name="balanced", **k: get_load_profile(name)
    TOOLS["list_agent_chains"] = lambda **k: list_agent_chains()
    TOOLS["run_agent_chain"] = lambda chain_id="", target="", **k: run_named_chain(chain_id, target)
except Exception:
    pass

try:
    from update_check import check_github_update
    TOOLS["check_github_update"] = lambda **k: check_github_update()
except Exception:
    pass

try:
    from tools_bootstrap import bootstrap_ci, tools_scan, tools_auto_install, tools_install_one, bootstrap_mobile_tools
    TOOLS["bootstrap_ci"] = lambda force=False, **k: bootstrap_ci(force=bool(force))
    TOOLS["tools_scan"] = lambda **k: tools_scan()
    TOOLS["tools_auto_install"] = lambda confirm=False, **k: tools_auto_install(confirm=bool(confirm))
    TOOLS["tools_install_one"] = lambda tool_id="", confirm=False, **k: tools_install_one(tool_id, confirm=bool(confirm))
    TOOLS["bootstrap_mobile_tools"] = lambda confirm=False, **k: bootstrap_mobile_tools(confirm=bool(confirm))
except Exception:
    pass

try:
    from version_mgr import status as version_status, get_version_string, sync_nsi
    TOOLS["version_status"] = lambda **k: version_status()
    TOOLS["get_version_string"] = lambda **k: {"ok": True, "version": get_version_string()}
    TOOLS["sync_nsi_version"] = lambda **k: sync_nsi()
except Exception:
    pass

try:
    from container_tools import list_container_tools, docker_available, docker_pull, docker_run_detached
    TOOLS["list_container_tools"] = lambda **k: list_container_tools()
    TOOLS["docker_available"] = lambda **k: docker_available()
    TOOLS["docker_pull"] = lambda tool_id="", confirm=False, **k: docker_pull(tool_id, bool(confirm))
    TOOLS["docker_run_detached"] = lambda tool_id="", confirm=False, name="", **k: docker_run_detached(tool_id, bool(confirm), name)
except Exception:
    pass

try:
    from container_tools import compose_up, compose_down, compose_ps
    TOOLS["compose_up"] = lambda file="mobsf", confirm=False, **k: compose_up(file, bool(confirm))
    TOOLS["compose_down"] = lambda file="mobsf", confirm=False, **k: compose_down(file, bool(confirm))
    TOOLS["compose_ps"] = lambda file="mobsf", **k: compose_ps(file)
except Exception:
    pass

try:
    from installer_security import security_checklist, hash_install_markers
    TOOLS["security_checklist"] = lambda **k: security_checklist()
    TOOLS["hash_install_markers"] = lambda **k: hash_install_markers()
except Exception:
    pass

try:
    from error_manager import recent_errors, report_error as _report_error
    TOOLS["recent_errors"] = lambda n=20, **k: recent_errors(int(n or 20))
except Exception:
    pass


def _execute_tool_safe(name, arguments=None):
    """execute_tool with centralized error report."""
    try:
        return execute_tool(name, arguments or {})
    except Exception as e:
        try:
            from error_manager import report_error
            return report_error(f"tool:{name}", e)
        except Exception:
            return {"ok": False, "error": str(e), "tool": name}

# --- advanced suite 4.75 ---
try:
    from health_center import health_report
    TOOLS["health_report"] = lambda **k: health_report()
except Exception:
    pass
try:
    from theme_prefs import load_prefs, save_prefs, apply_to_ctk
    TOOLS["ui_prefs"] = lambda **k: load_prefs()
    TOOLS["save_ui_prefs"] = lambda theme=None, font_size=None, scale=None, **k: save_prefs(
        **{kk: vv for kk, vv in {"theme": theme, "font_size": font_size, "scale": scale}.items() if vv is not None}
    )
    TOOLS["apply_ui_theme"] = lambda **k: apply_to_ctk()
except Exception:
    pass
try:
    from shell_sandbox import run_sandboxed
    TOOLS["shell_sandbox"] = lambda command="", timeout=30, cwd=None, confirm=False, **k: run_sandboxed(
        command, timeout=int(timeout or 30), cwd=cwd, confirm=bool(confirm)
    )
except Exception:
    pass
try:
    from rag_books import build_index, search as rag_search
    TOOLS["rag_build_index"] = lambda **k: build_index()
    TOOLS["rag_search"] = lambda query="", top_k=5, **k: rag_search(query, top_k=int(top_k or 5))
except Exception:
    pass
try:
    from lora_pipeline import status as lora_status, prepare as lora_prepare
    TOOLS["weight_grow_status"] = lambda **k: weight_grow_status(k)
    TOOLS["weight_grow_topic"] = lambda **k: weight_grow_topic(k)
    TOOLS["weight_grow_youtube"] = lambda **k: weight_grow_youtube(k)
    TOOLS["weight_grow_books"] = lambda **k: weight_grow_books(k)
    TOOLS["weight_grow_search"] = lambda **k: weight_grow_search(k)
    TOOLS["weight_prepare_lora"] = lambda **k: weight_prepare_lora(k)
    TOOLS["weight_export_dataset"] = lambda **k: weight_export_dataset(k)
    TOOLS["lora_status"] = lambda **k: lora_status()
    TOOLS["lora_prepare"] = lambda base_model="", out_name="elf-lora", **k: lora_prepare(base_model, out_name)
except Exception:
    pass
try:
    from load_profiles import auto_profile, list_profiles, get_profile
    TOOLS["auto_load_profile"] = lambda **k: auto_profile()
    TOOLS["list_load_profiles"] = lambda **k: list_profiles()
    TOOLS["get_load_profile"] = lambda name="balanced", **k: get_profile(name)
except Exception:
    pass
try:
    from sbom_export import export_sbom
    TOOLS["export_sbom"] = lambda path=None, **k: export_sbom(path)
except Exception:
    pass
try:
    from shortcuts_prefs import load as load_shortcuts, save as save_shortcuts
    TOOLS["shortcuts"] = lambda **k: load_shortcuts()
    TOOLS["save_shortcuts"] = lambda mapping=None, **k: save_shortcuts(mapping or {})
except Exception:
    pass
try:
    from tool_json import wrap_result
    def execute_tool_uniform(name, arguments=None):
        try:
            r = execute_tool(name, arguments or {})
            return wrap_result(name, r)
        except Exception as e:
            try:
                from error_manager import report_error
                return wrap_result(name, report_error(f"tool:{name}", e))
            except Exception:
                return {"ok": False, "tool": name, "error": str(e)}
    TOOLS["execute_tool_uniform"] = lambda name="", arguments=None, **k: execute_tool_uniform(name, arguments)
except Exception:
    pass

try:
    from gen_queue import queue_status, queue_cancel
    TOOLS["gen_queue_status"] = lambda **k: queue_status()
    TOOLS["gen_queue_cancel"] = lambda **k: queue_cancel()
except Exception:
    pass
try:
    from multi_model import list_gguf, get_active, set_active
    TOOLS["list_gguf_models"] = lambda **k: list_gguf()
    TOOLS["get_active_model"] = lambda **k: get_active()
    TOOLS["set_active_model"] = lambda name="", **k: set_active(name)
except Exception:
    pass

try:
    from artex_engine import (
        create_session as artex_create,
        start_session as artex_start,
        stop_session as artex_stop,
        pause_session as artex_pause,
        resume_session as artex_resume,
        session_status as artex_status,
        list_sessions as artex_list,
        intent_catalog as artex_catalog,
    )
    TOOLS["artex_create_session"] = lambda goal="", target="", **k: artex_create(goal, target)
    TOOLS["artex_start_session"] = lambda session_id="", confirm=False, **k: artex_start(session_id, confirm=bool(confirm))
    TOOLS["artex_stop_session"] = lambda session_id="", **k: artex_stop(session_id)
    TOOLS["artex_pause_session"] = lambda session_id="", **k: artex_pause(session_id)
    TOOLS["artex_resume_session"] = lambda session_id="", confirm=False, **k: artex_resume(session_id, confirm=bool(confirm))
    TOOLS["artex_session_status"] = lambda session_id="", **k: artex_status(session_id)
    TOOLS["artex_list_sessions"] = lambda **k: artex_list()
    TOOLS["artex_intent_catalog"] = lambda **k: artex_catalog()
except Exception:
    pass

try:
    from artex_engine import export_session_report, update_scope, intent_catalog as _ac2
    TOOLS["artex_export_report"] = lambda session_id="", **k: export_session_report(session_id)
    TOOLS["artex_update_scope"] = lambda session_id="", scope=None, **k: update_scope(session_id, scope or {})
except Exception:
    pass

try:
    from artex_engine import (
        kill_all as artex_kill_all,
        merge_sessions as artex_merge,
        list_templates as artex_templates,
        set_dry_run as artex_dry,
        set_finding_status as artex_finding_status,
        export_session_report as artex_export2,
    )
    TOOLS["artex_kill_all"] = lambda **k: artex_kill_all()
    TOOLS["artex_merge_sessions"] = lambda session_ids=None, **k: artex_merge(session_ids or [])
    TOOLS["artex_list_templates"] = lambda **k: artex_templates()
    TOOLS["artex_set_dry_run"] = lambda session_id="", enabled=True, **k: artex_dry(session_id, bool(enabled))
    TOOLS["artex_set_finding_status"] = lambda session_id="", finding_id="", status="operator_confirmed", **k: artex_finding_status(session_id, finding_id, status)
except Exception:
    pass


# --- agent performance introspection ---
def agent_perf_stats(arguments=None):
    try:
        from agent_perf import metrics_snapshot
        snap = metrics_snapshot()
        if hasattr(TOOLS, "stats"):
            snap["registry"] = TOOLS.stats()
        return {"ok": True, **snap}
    except Exception as e:
        return {"ok": False, "error": str(e)}

try:
    TOOLS["agent_perf_stats"] = agent_perf_stats
except Exception:
    pass
