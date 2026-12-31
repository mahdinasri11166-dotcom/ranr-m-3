# -*- coding: utf-8 -*-
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from version_mgr import parse_version, compare, get_version_string

def test_parse():
    assert parse_version("4.74.5") >= (4, 74, 0)

def test_compare():
    assert compare("4.75.0", "4.74.0") > 0
    assert compare("1.0.0", "1.0.0") == 0

def test_version_string():
    assert isinstance(get_version_string(), str)

if __name__ == "__main__":
    test_parse(); test_compare(); test_version_string()
    print("test_version_mgr OK")
