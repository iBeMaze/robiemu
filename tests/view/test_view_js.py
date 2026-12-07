"""Führt die Node-Unit-Tests der View aus (``node --test``), falls Node verfügbar ist (test_strategy §5)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

TEST_DIR = Path(__file__).parent


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js nicht installiert (JS-Unit-Tests optional)")
def test_view_javascript_unit_tests() -> None:
    files = sorted(str(path) for path in TEST_DIR.glob("*.test.mjs"))
    result = subprocess.run(["node", "--test", *files], capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "# fail 0" in result.stdout, result.stdout
