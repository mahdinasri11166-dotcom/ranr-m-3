# -*- coding: utf-8 -*-
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools_bootstrap import CATALOG, scan_tools

def test_catalog():
    assert isinstance(CATALOG, dict)
    assert any(m.get("auto") for m in CATALOG.values())

def test_scan():
    sc = scan_tools(force=True)
    assert sc.get("ok") is True
    assert "tools" in sc

if __name__ == "__main__":
    test_catalog(); test_scan()
    print("test_tools_bootstrap OK")
