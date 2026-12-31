# -*- coding: utf-8 -*-
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shell_sandbox import run_sandboxed

def test_deny():
    r = run_sandboxed("rm -rf /", confirm=True)
    assert r.get("ok") is False

def test_need_confirm():
    r = run_sandboxed("echo hi", confirm=False)
    assert r.get("ok") is False

if __name__ == "__main__":
    test_deny(); test_need_confirm()
    print("test_shell_sandbox OK")
