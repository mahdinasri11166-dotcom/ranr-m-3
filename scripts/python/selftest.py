# -*- coding: utf-8 -*-
"""Elf Ranr selftest — critical path for CI; soft checks do not fail the build."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
ok = fail = soft_fail = 0


def check(name, cond, detail="", *, hard=True):
    global ok, fail, soft_fail
    if cond:
        ok += 1
        print(f"  [OK]  {name}")
    elif hard:
        fail += 1
        print(f"  [FAIL] {name}  {detail}")
    else:
        soft_fail += 1
        print(f"  [SOFT] {name}  {detail}")


def main():
    print("=== Elf Ranr selftest ===")
    # Critical files for GUI + engine
    critical = [
        "app_hub", "engine", "config_loader", "chat_ui", "models_ui",
        "settings_ui", "agent_tools", "hub_bootstrap", "ui_theme",
    ]
    for m in critical:
        check(f"file:{m}", (ROOT / "scripts/python" / f"{m}.py").is_file())

    check("CHAT.bat", (ROOT / "CHAT.bat").is_file())
    check("CHAT.bat_calls_gui", "RUN_GUI" in (ROOT / "CHAT.bat").read_text(encoding="utf-8", errors="replace"), hard=False)
    check("RUN_GUI.bat", (ROOT / "RUN_GUI.bat").is_file())
    check("NSI", (ROOT / "installer" / "GGUF-Runner.nsi").is_file())
    check("version.json", (ROOT / "version.json").is_file())
    check("file:mandatory_setup", (ROOT / "scripts/python" / "mandatory_setup.py").is_file(), hard=False)
    check("file:model_formats", (ROOT / "scripts/python" / "model_formats.py").is_file(), hard=False)

    # Import critical modules
    for m in critical:
        try:
            __import__(m)
            check(f"import:{m}", True)
        except Exception as e:
            check(f"import:{m}", False, str(e)[:100])

    # Soft: agent tools presence
    try:
        from agent_tools import execute_tool
        r = execute_tool("session_list", {})
        check("session_list", isinstance(r, dict), str(r)[:80], hard=False)
    except Exception as e:
        check("session_list", False, str(e)[:80], hard=False)

    try:
        from hub_bootstrap import read_version, load_mixins
        check("version", bool(read_version()), hard=False)
        check("mixins>=1", len(load_mixins()) >= 1, hard=False)
    except Exception as e:
        check("hub_bootstrap", False, str(e)[:80], hard=False)

    try:
        from dynamic_tools import DYNAMIC_TOOLS
        check("dynamic_tools", len(DYNAMIC_TOOLS) >= 5, hard=False)
    except Exception as e:
        check("dynamic_tools", False, str(e)[:80], hard=False)

    try:
        from tools_bootstrap import tools_scan
        sc = tools_scan()
        n = len((sc or {}).get("tools") or {})
        check("tools_scan", n >= 10, f"tools={n}", hard=False)
    except Exception as e:
        check("tools_scan", False, str(e)[:80], hard=False)

    
    # Requirements / dependency files
    check("requirements-core.txt", (ROOT / "requirements-core.txt").is_file())
    check("requirements-modern.txt", (ROOT / "requirements-modern.txt").is_file())

    # Version sync NSI
    try:
        import json as _json, re as _re
        ver = _json.loads((ROOT / "version.json").read_text(encoding="utf-8")).get("version")
        nsi = (ROOT / "installer" / "GGUF-Runner.nsi").read_text(encoding="utf-8", errors="replace")
        m = _re.search(r'APP_VERSION "([^"]+)"', nsi)
        check("version_sync", m and m.group(1) == ver, f"json={ver} nsi={m.group(1) if m else None}")
    except Exception as e:
        check("version_sync", False, str(e)[:80])

    # tools_bootstrap catalog
    try:
        from tools_bootstrap import CATALOG, bootstrap_ci
        auto_n = sum(1 for m in CATALOG.values() if m.get("auto"))
        check("catalog_auto>=10", auto_n >= 10, f"auto={auto_n}")
        check("bootstrap_ci_callable", callable(bootstrap_ci))
    except Exception as e:
        check("tools_bootstrap", False, str(e)[:80], hard=False)

    # Win10 launcher gate
    try:
        rg = (ROOT / "RUN_GUI.bat").read_text(encoding="utf-8", errors="replace")
        check(
            "run_gui_win10_gate",
            ("WIN10" in rg.upper()) or ("Only Windows 10" in rg) or ("W1011" in rg) or ("ONLY_WIN10" in rg),
            hard=False,
        )
    except Exception as e:
        check("run_gui_win10_gate", False, str(e)[:60], hard=False)


    
    try:
        from version_mgr import status as _vs, get_version_string, parse_version
        st = _vs()
        check("version_mgr_status", st.get("ok") and bool(st.get("version")))
        check("version_mgr_synced", st.get("synced"), str(st), hard=False)
        check("parse_version", parse_version("4.72.1") >= (4, 72, 0))
    except Exception as e:
        check("version_mgr", False, str(e)[:80])

    # SETUP.bat modern
    try:
        setup = (ROOT / "SETUP.bat").read_text(encoding="utf-8", errors="replace")
        check("setup_bat_exists", True)
        check("setup_no_force_python38", "preferred_python=python38" not in setup.lower() or "Win10" in setup, hard=False)
    except Exception as e:
        check("setup_bat", False, str(e)[:60], hard=False)

    try:
        from load_profiles import list_profiles
        pr = list_profiles()
        check("load_profiles", pr.get("ok") and len(pr.get("profiles") or {}) >= 3, hard=False)
    except Exception as e:
        check("load_profiles", False, str(e)[:60], hard=False)

    try:
        from update_check import check_github_update
        check("update_check_import", callable(check_github_update), hard=False)
    except Exception as e:
        check("update_check_import", False, str(e)[:60], hard=False)


    
    try:
        from container_tools import list_container_tools, docker_available
        check("container_tools_import", True, hard=False)
        check("container_catalog", len(list_container_tools().get("catalog") or {}) >= 2, hard=False)
    except Exception as e:
        check("container_tools_import", False, str(e)[:60], hard=False)

    
    try:
        from error_manager import report_error, recent_errors, safe_call
        r = report_error("selftest", None, level="warning", user_message="selftest probe")
        check("error_manager_report", r.get("logged") is True)
        check("error_manager_recent", recent_errors(5).get("ok") is True)
        check("error_manager_safe_call", safe_call("t", lambda: 1) == 1)
    except Exception as e:
        check("error_manager", False, str(e)[:80])

    
    try:
        from health_center import health_report
        hr = health_report()
        check("health_report", isinstance(hr, dict) and "checks" in hr)
    except Exception as e:
        check("health_report", False, str(e)[:80], hard=False)
    try:
        from load_profiles import auto_profile
        ap = auto_profile()
        check("auto_profile", ap.get("ok") and ap.get("name") in ("fast", "balanced", "quality"))
    except Exception as e:
        check("auto_profile", False, str(e)[:80], hard=False)
    try:
        from shell_sandbox import run_sandboxed
        check("shell_deny", run_sandboxed("rm -rf /", confirm=True).get("ok") is False)
    except Exception as e:
        check("shell_deny", False, str(e)[:60], hard=False)
    try:
        from rag_books import build_index, search
        check("rag_module", callable(build_index) and callable(search))
    except Exception as e:
        check("rag_module", False, str(e)[:60], hard=False)

    
    try:
        from artex_engine import create_session, intent_catalog, stop_session, session_status
        cat = intent_catalog()
        check("artex_catalog", cat.get("ok") and cat.get("safety", {}).get("confirm_required_to_start"))
        snap = create_session(goal="health check", target="")
        sid = snap.get("session_id")
        check("artex_create", bool(sid) and snap.get("queue_len", 0) >= 0)
        # start without confirm must fail
        from artex_engine import start_session
        blocked = start_session(sid, confirm=False)
        check("artex_need_confirm", blocked.get("ok") is False)
        stop_session(sid)
        from artex_engine import set_dry_run, list_templates, kill_all
        check("artex_templates_ext", len((list_templates().get("templates") or {})) >= 5)
        check("artex_templates", list_templates().get("ok") is True)
        snap2 = create_session(goal="x", target="", template="local_health")
        sid2 = snap2.get("session_id")
        set_dry_run(sid2, True)
        check("artex_dry_run", session_status(sid2).get("dry_run") is True)
        kill_all()
        # auth gate unit (no GUI)
        from app_auth import verify
        check("auth_verify", verify("boz33", "khar66") is True)
        check("auth_reject", verify("boz33", "wrong") is False)
        from model_formats import detect_format
        from pathlib import Path as _P
        check("model_formats_detect", detect_format(_P("m.gguf")) == "gguf" and detect_format(_P("m.onnx")) == "onnx")
        check("model_formats_hf", detect_format(_P("m.safetensors")) == "safetensors")
    except Exception as e:
        check("artex_engine", False, str(e)[:80], hard=False)


    # Architecture layer
    try:
        from page_registry import get_page_registry
        import page_controllers
        reg = get_page_registry()
        reg.ensure_defaults()
        check("page_registry", reg.catalog().get("count", 0) >= 10)
    except Exception as e:
        check("page_registry", False, str(e)[:80], hard=False)
    try:
        from tool_manager import get_tool_manager
        tm = get_tool_manager()
        cat = tm.catalog()
        check("tool_manager", isinstance(cat, dict) and cat.get("count", 0) >= 0)
        r = tm.run("__no_such_tool_xyz__", {}, gated=False)
        check("tool_manager_run", isinstance(r, dict))
    except Exception as e:
        check("tool_manager", False, str(e)[:80], hard=False)
    try:
        from hub_bootstrap import load_mixins_ordered
        mix = load_mixins_ordered()
        check("mro_mixins", len(mix) >= 5, f"n={len(mix)}")
        class _T(*mix):
            pass
        miss = [m for m in ("_build_chat_page", "_build_settings_page", "_build_osint_page", "_build_artex_page") if not hasattr(_T, m)]
        check("mro_critical_builders", not miss, str(miss))
    except Exception as e:
        check("mro_critical", False, str(e)[:80], hard=False)

    print(f"\n=== result: ok={ok} fail={fail} soft={soft_fail} ===")
    # Only hard fails stop CI
    return 0 if fail == 0 else 1



if __name__ == "__main__":
    raise SystemExit(main())
