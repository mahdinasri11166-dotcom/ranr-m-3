# -*- coding: utf-8 -*-
"""
ToolManager — thin façade over agent_tools TOOLS + tool_gate + schema.

Prefer ToolManager.run(...) from UI / ARTEX / chat instead of scattering
execute_tool / run_tool_gated imports.
"""
from __future__ import annotations

from typing import Any, Callable, Optional


class ToolManager:
    def __init__(self) -> None:
        self._approve_fn: Optional[Callable[[str, dict], bool]] = None

    def set_approval_fn(self, fn: Optional[Callable[[str, dict], bool]]) -> None:
        """Alias kept for callers; stores approve_fn for tool_gate."""
        self._approve_fn = fn

    def set_approve_fn(self, fn: Optional[Callable[[str, dict], bool]]) -> None:
        self._approve_fn = fn

    def list_tools(self) -> dict[str, Any]:
        try:
            from tool_gate import list_callable_tools
            return list_callable_tools()
        except Exception:
            try:
                from agent_tools import TOOLS
                return {"ok": True, "count": len(TOOLS), "names": sorted(TOOLS.keys())}
            except Exception as e:
                return {"ok": False, "error": str(e), "count": 0, "names": []}

    def schema_for_prompt(self) -> str:
        try:
            from agent_tools import tools_schema_for_prompt
            return tools_schema_for_prompt() or ""
        except Exception:
            return ""

    def has(self, name: str) -> bool:
        try:
            from agent_tools import TOOLS
            return (name or "") in TOOLS
        except Exception:
            return False

    def needs_approval(self, name: str) -> bool:
        try:
            from agent_tools import needs_approval
            return bool(needs_approval(name))
        except Exception:
            return False

    def run(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        *,
        gated: bool = True,
        skip_approval: bool = False,
        approve_fn: Optional[Callable[[str, dict], bool]] = None,
        approval_fn: Optional[Callable[[str, dict], bool]] = None,  # alias
    ) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            return {"ok": False, "error": "tool name required"}
        arguments = dict(arguments or {}) if not isinstance(arguments, dict) else dict(arguments)
        fn = approve_fn or approval_fn or self._approve_fn
        if gated:
            try:
                from tool_gate import run_tool_gated
                try:
                    return run_tool_gated(
                        name,
                        arguments,
                        approve_fn=fn,
                        skip_approval=skip_approval,
                    )
                except TypeError:
                    # older signature without kwargs
                    return run_tool_gated(name, arguments)
            except Exception as e:
                return {"ok": False, "error": f"gate: {e}", "tool": name}
        try:
            from agent_tools import execute_tool
            r = execute_tool(name, arguments)
            if isinstance(r, dict):
                r.setdefault("tool", name)
                return r
            return {"ok": True, "result": r, "tool": name}
        except Exception as e:
            return {"ok": False, "error": str(e), "tool": name}

    def catalog(self) -> dict[str, Any]:
        info = self.list_tools()
        names = list(info.get("names") or [])
        return {
            "ok": bool(info.get("ok", True)),
            "count": int(info.get("count", len(names)) or 0),
            "names": names,
            "whitelist_tools": info.get("whitelist_tools"),
            "schema_chars": len(self.schema_for_prompt()),
        }


_TM: ToolManager | None = None


def get_tool_manager() -> ToolManager:
    global _TM
    if _TM is None:
        _TM = ToolManager()
    return _TM


def run_tool(name: str, arguments: dict[str, Any] | None = None, **kw: Any) -> dict[str, Any]:
    return get_tool_manager().run(name, arguments, **kw)
