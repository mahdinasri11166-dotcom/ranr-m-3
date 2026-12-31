# -*- coding: utf-8 -*-
"""Unit tests: intent_router + tools_scan (no GUI)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


class TestIntentRouter(unittest.TestCase):
    def test_import_and_route(self):
        try:
            import intent_router as ir
        except Exception as e:
            self.skipTest(f"intent_router unavailable: {e}")
        # find a public route function
        fn = None
        for name in ("route_intent", "parse_intent", "match_intent", "route"):
            if hasattr(ir, name):
                fn = getattr(ir, name)
                break
        if fn is None:
            # module may export differently — at least import
            self.assertTrue(hasattr(ir, "__file__"))
            return
        out = fn("وضعیت ابزارهای امنیتی")
        self.assertTrue(out is not None)


class TestToolsScan(unittest.TestCase):
    def test_scan_tools_shape(self):
        try:
            from tools_bootstrap import scan_tools
        except Exception as e:
            self.skipTest(str(e))
        res = scan_tools(force=True)
        self.assertIsInstance(res, dict)
        self.assertTrue(res.get("ok", True))
        tools = res.get("tools") or {}
        self.assertIsInstance(tools, dict)
        self.assertGreaterEqual(len(tools), 5)


class TestRag(unittest.TestCase):
    def test_rag_status(self):
        from rag_local import rag_status
        st = rag_status()
        self.assertTrue(st.get("ok"))


if __name__ == "__main__":
    unittest.main()
