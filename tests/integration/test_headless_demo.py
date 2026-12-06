"""Führt das Headless-Demo wie ein Benutzer aus (``python examples/headless_demo.py``)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parents[2] / "examples" / "headless_demo.py"


def test_headless_demo_runs_and_stops_at_wall() -> None:
    result = subprocess.run([sys.executable, str(DEMO)], capture_output=True, text=True, timeout=60, check=False)
    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "Ergebnis: Stopp an der Wand bei x = 0.8498 m (erwartet 0.8498 m)" in out
    forward = re.findall(r"vorwärts\s+t=\s*([\d.]+)s\s+x=([\d.]+)", out)
    blocked = [x for t, x in forward if float(t) >= 6.0]
    assert len(blocked) == 3 and len(set(blocked)) == 1                       # Stopp bei weiterlaufender Zeit
    assert re.search(r"nach Reset\s+t= 0\.00s\s+x=0\.3000", out)
